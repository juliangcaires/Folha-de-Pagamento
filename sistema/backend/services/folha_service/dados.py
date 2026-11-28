"""Ponte entre o banco e o motor puro: carrega entradas, grava holerites e monta as respostas da API."""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from common.dinheiro import D
from common.erros import ErroNegocio
from common.modelos import (Afastamento, Beneficio, Colaborador, ColaboradorBeneficio, Competencia, Dependente, EventoFolha, Holerite,
                            HoleriteItem, PensaoAlimenticia, Rubrica, TabelaLegal)
from common.tempo import agora

from . import config as cfg
from .calculo.memoria import memoria, unidade
from .calculo.modelos import (AfastamentoIn, BeneficioIn, ColaboradorIn, ContextoCalculo, EventoIn, FaixaTabela, ItemResultado, PensaoIn,
                              ResultadoColaborador, RubricaInfo)
from .calculo.motor import calcular_folha, elegivel


def periodo(comp: Competencia) -> tuple[int, int]:
    mes, ano = comp.mes_ano.split("/")
    return int(ano), int(mes)


def _faixas(sessao: Session, tipo: str, primeiro: date) -> list[FaixaTabela]:
    q = select(TabelaLegal).where(TabelaLegal.tipo == tipo, TabelaLegal.vigencia_inicio <= primeiro,
                                  or_(TabelaLegal.vigencia_fim.is_(None), TabelaLegal.vigencia_fim >= primeiro))
    return [FaixaTabela(t.faixa_inicial, t.faixa_final, t.aliquota, t.deducao) for t in sessao.scalars(q)]


def carregar_contexto(sessao: Session, comp: Competencia) -> ContextoCalculo:
    ano, mes = periodo(comp)
    primeiro = date(ano, mes, 1)
    rubricas = {r.codigo: RubricaInfo(r.id_rubrica, r.codigo, r.nome_rubrica, r.natureza, r.incide_inss, r.incide_irrf, r.incide_fgts, r.ativa)
                for r in sessao.scalars(select(Rubrica).where(Rubrica.id_empresa == comp.id_empresa))}
    inss, irrf = _faixas(sessao, "INSS", primeiro), _faixas(sessao, "IRRF", primeiro)
    if not inss or not irrf:
        raise ErroNegocio("Não há tabelas legais de INSS/IRRF vigentes para esta competência. Cadastre-as em Tabelas legais.")
    return ContextoCalculo(ano, mes, rubricas, inss, irrf, cfg.DEDUCAO_DEPENDENTE_IRRF, cfg.ALIQUOTA_FGTS)


def carregar_colaboradores(sessao: Session, comp: Competencia, ctx: ContextoCalculo, ids: list[int] | None = None) -> list[ColaboradorIn]:
    cols = [c for c in sessao.scalars(select(Colaborador).where(Colaborador.id_empresa == comp.id_empresa).order_by(Colaborador.nome_completo))
            if elegivel(c.situacao, c.data_admissao, c.data_demissao, ctx.primeiro, ctx.ultimo) and (not ids or c.id_colaborador in ids)]
    if not cols:
        return []
    cid = [c.id_colaborador for c in cols]
    eventos: dict[int, list[EventoIn]] = defaultdict(list)
    for e in sessao.scalars(select(EventoFolha).where(EventoFolha.id_competencia == comp.id_competencia, EventoFolha.id_colaborador.in_(cid))):
        eventos[e.id_colaborador].append(EventoIn(e.id_rubrica, e.quantidade, e.valor))
    afast: dict[int, list[AfastamentoIn]] = defaultdict(list)
    for a in sessao.scalars(select(Afastamento).where(Afastamento.id_colaborador.in_(cid), Afastamento.data_inicio <= ctx.ultimo,
                                                      or_(Afastamento.data_fim.is_(None), Afastamento.data_fim >= ctx.primeiro))):
        afast[a.id_colaborador].append(AfastamentoIn(a.tipo, a.data_inicio, a.data_fim))
    pensoes = {p.id_colaborador: PensaoIn(p.tipo_calculo, p.valor, p.data_inicio, p.data_fim, p.ativo)
               for p in sessao.scalars(select(PensaoAlimenticia).where(PensaoAlimenticia.id_colaborador.in_(cid)))}
    bens: dict[int, list[BeneficioIn]] = defaultdict(list)
    for v, b in sessao.execute(select(ColaboradorBeneficio, Beneficio).join(Beneficio, Beneficio.id_beneficio == ColaboradorBeneficio.id_beneficio)
                               .where(ColaboradorBeneficio.id_colaborador.in_(cid), Beneficio.ativo.is_(True))):
        bens[v.id_colaborador].append(BeneficioIn(b.tipo, b.nome, b.forma_calculo, b.valor, v.data_inicio, v.data_fim))
    deps: dict[int, int] = defaultdict(int)
    for d in sessao.scalars(select(Dependente).where(Dependente.id_colaborador.in_(cid), Dependente.ativo.is_(True), Dependente.dependente_irrf.is_(True))):
        deps[d.id_colaborador] += 1
    return [ColaboradorIn(c.id_colaborador, c.nome_completo, c.salario, c.jornada_trabalho, c.data_admissao, c.data_demissao, c.situacao,
                          deps[c.id_colaborador], eventos[c.id_colaborador], afast[c.id_colaborador], pensoes.get(c.id_colaborador),
                          bens[c.id_colaborador]) for c in cols]


def gravar_holerites(sessao: Session, comp: Competencia, resultados: list[ResultadoColaborador]) -> None:
    """Um novo cálculo SUBSTITUI o anterior: apaga os holerites da competência (itens saem em cascata) e grava os novos."""
    sessao.execute(delete(Holerite).where(Holerite.id_competencia == comp.id_competencia))
    sessao.expire_all()
    agora_ = agora()
    for r in resultados:
        h = Holerite(id_colaborador=r.id_colaborador, id_competencia=comp.id_competencia, total_proventos=r.total_proventos,
                     total_descontos=r.total_descontos, base_inss=r.base_inss, valor_inss=r.valor_inss, base_irrf=r.base_irrf,
                     valor_irrf=r.valor_irrf, base_fgts=r.base_fgts, valor_fgts=r.valor_fgts, valor_liquido=r.valor_liquido,
                     data_calculo=agora_)
        sessao.add(h)
        sessao.flush()
        for i in r.itens:
            sessao.add(HoleriteItem(id_holerite=h.id_holerite, id_rubrica=i.id_rubrica, referencia=i.referencia, valor=i.valor))
    sessao.flush()


def executar_calculo(sessao: Session, comp: Competencia) -> dict:
    """Calcula e grava (sem log e sem commit: quem chama decide). Devolve resumo + inconsistências."""
    ctx = carregar_contexto(sessao, comp)
    resultados = calcular_folha(carregar_colaboradores(sessao, comp, ctx), ctx)
    gravar_holerites(sessao, comp, resultados)
    return resumo(resultados)


def resumo(resultados: list[ResultadoColaborador]) -> dict:
    return {
        "colaboradores": len(resultados),
        "total_proventos": sum((r.total_proventos for r in resultados), Decimal("0")),
        "total_descontos": sum((r.total_descontos for r in resultados), Decimal("0")),
        "total_liquido": sum((r.valor_liquido for r in resultados), Decimal("0")),
        "total_inss": sum((r.valor_inss for r in resultados), Decimal("0")),
        "total_irrf": sum((r.valor_irrf for r in resultados), Decimal("0")),
        "total_fgts": sum((r.valor_fgts for r in resultados), Decimal("0")),
        "inconsistencias": [{"colaborador": r.nome, "id_colaborador": r.id_colaborador, "mensagem": m}
                            for r in resultados for m in r.inconsistencias],
    }


# --------------------------------------------------------------------- respostas da API
def itens_api(itens: list[ItemResultado], bases: dict, irrf: list[FaixaTabela]) -> list[dict]:
    saida = []
    for i in sorted(itens, key=lambda x: x.codigo):
        m = memoria(i.codigo, i.referencia, i.valor, bases, irrf)
        saida.append({"codigo": i.codigo, "id_rubrica": i.id_rubrica, "nome": i.nome, "natureza": i.natureza, "referencia": i.referencia,
                      "unidade": unidade(i.codigo, i.referencia), "valor": i.valor,
                      "provento": i.valor if i.natureza == "PROVENTO" else None,
                      "desconto": i.valor if i.natureza == "DESCONTO" else None, "formula": m["formula"], "nota": m["nota"]})
    return saida


def resultado_api(r: ResultadoColaborador, irrf: list[FaixaTabela], extra: dict | None = None) -> dict:
    bases = {"base_inss": r.base_inss, "base_irrf": r.base_irrf, "base_fgts": r.base_fgts}
    return {"id_colaborador": r.id_colaborador, "nome": r.nome, "total_proventos": r.total_proventos, "total_descontos": r.total_descontos,
            "base_inss": r.base_inss, "valor_inss": r.valor_inss, "base_irrf": r.base_irrf, "valor_irrf": r.valor_irrf,
            "base_fgts": r.base_fgts, "valor_fgts": r.valor_fgts, "valor_liquido": r.valor_liquido, "dias_trabalhados": r.dias_trabalhados,
            "inconsistencias": r.inconsistencias, "itens": itens_api(r.itens, bases, irrf), **(extra or {})}


def holerite_api(sessao: Session, h: Holerite, irrf: list[FaixaTabela]) -> dict:
    """Holerite já gravado, com a memória de cálculo (itens + fórmula de cada rubrica)."""
    linhas = sessao.execute(select(HoleriteItem, Rubrica).join(Rubrica, Rubrica.id_rubrica == HoleriteItem.id_rubrica)
                            .where(HoleriteItem.id_holerite == h.id_holerite)).all()
    itens = [ItemResultado(r.codigo, r.id_rubrica, r.nome_rubrica, r.natureza, i.referencia, i.valor) for i, r in linhas]
    bases = {"base_inss": h.base_inss, "base_irrf": h.base_irrf, "base_fgts": h.base_fgts}
    return {"id_holerite": h.id_holerite, "id_colaborador": h.id_colaborador, "id_competencia": h.id_competencia,
            "total_proventos": h.total_proventos, "total_descontos": h.total_descontos, "base_inss": h.base_inss, "valor_inss": h.valor_inss,
            "base_irrf": h.base_irrf, "valor_irrf": h.valor_irrf, "base_fgts": h.base_fgts, "valor_fgts": h.valor_fgts,
            "valor_liquido": h.valor_liquido, "data_calculo": h.data_calculo, "itens": itens_api(itens, bases, irrf)}


def faixas_irrf_da_competencia(sessao: Session, comp: Competencia) -> list[FaixaTabela]:
    ano, mes = periodo(comp)
    return _faixas(sessao, "IRRF", date(ano, mes, 1))
