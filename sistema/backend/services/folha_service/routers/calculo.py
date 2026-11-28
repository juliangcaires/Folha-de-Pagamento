"""Calcular, simular, validar, fechar e consultar holerites calculados."""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, or_, select

from common.auth import Contexto, exige_perfil
from common.dinheiro import arredondar
from common.erros import ErroNegocio, NaoEncontrado
from common.modelos import Cargo, Colaborador, Holerite, Rubrica, linha_para_dict
from common.tempo import hoje

from .. import dados, validacao
from ..calculo.modelos import EventoIn as EventoCalc
from ..calculo.motor import calcular_folha
from ..schemas.folha import SimulacaoIn
from .competencias import exigir_aberta, obter_competencia

router = APIRouter()
ANALISTA = exige_perfil("ANALISTA")


def _lista_holerites(ctx: Contexto, id_comp: int, busca: str | None = None) -> list[dict]:
    q = (select(Holerite, Colaborador.nome_completo, Colaborador.matricula, Cargo.nome_cargo)
         .join(Colaborador, Colaborador.id_colaborador == Holerite.id_colaborador).join(Cargo, Cargo.id_cargo == Colaborador.id_cargo)
         .where(Holerite.id_competencia == id_comp).order_by(Colaborador.nome_completo))
    if busca:
        q = q.where(or_(Colaborador.nome_completo.like(f"%{busca}%"), Colaborador.matricula.like(f"%{busca}%")))
    return [{"id_holerite": h.id_holerite, "id_colaborador": h.id_colaborador, "nome": nome, "matricula": mat, "cargo": cargo,
             "total_proventos": h.total_proventos, "total_descontos": h.total_descontos, "valor_inss": h.valor_inss, "valor_irrf": h.valor_irrf,
             "valor_fgts": h.valor_fgts, "valor_liquido": h.valor_liquido, "data_calculo": h.data_calculo}
            for h, nome, mat, cargo in ctx.sessao.execute(q)]


@router.post("/competencias/{id_}/calcular")
def calcular(id_: int, ctx: Contexto = Depends(ANALISTA)):
    comp = obter_competencia(ctx, id_, travar=True)
    exigir_aberta(comp, "calcular ou recalcular a folha")
    s = ctx.sessao
    antes_n, antes_liq = s.execute(select(func.count(), func.coalesce(func.sum(Holerite.valor_liquido), 0)).where(Holerite.id_competencia == id_)).one()
    resumo = dados.executar_calculo(s, comp)
    ctx.log("Calcular folha de pagamento", f"Calculou a folha {comp.mes_ano}: {resumo['colaboradores']} colaborador(es)",
            {"id_competencia": id_, "holerites": antes_n, "total_liquido": antes_liq},
            {"id_competencia": id_, "holerites": resumo["colaboradores"], "total_proventos": resumo["total_proventos"],
             "total_descontos": resumo["total_descontos"], "total_liquido": resumo["total_liquido"], "inconsistencias": len(resumo["inconsistencias"])})
    ctx.commit()
    return {"resumo": resumo, "holerites": _lista_holerites(ctx, id_)}


@router.post("/competencias/{id_}/simular")
def simular(id_: int, d: SimulacaoIn, ctx: Contexto = Depends(ANALISTA)):
    """Roda o MESMO motor em memória e descarta. Não grava nada: nem folha, nem log (simular não altera dados)."""
    comp = obter_competencia(ctx, id_)
    s = ctx.sessao
    cx = dados.carregar_contexto(s, comp)
    cols = dados.carregar_colaboradores(s, comp, cx, d.colaboradores or None)
    por_id = {r.id_rubrica: r for r in cx.rubricas.values()}
    por_colab = {c.id_colaborador: c for c in cols}
    for x in d.eventos_extras:
        if x.id_rubrica not in por_id:
            raise ErroNegocio("Rubrica do evento simulado não pertence à empresa da competência.", campos={"eventos_extras": "Rubrica inválida."})
        if x.id_colaborador not in por_colab:
            raise ErroNegocio("Colaborador do evento simulado não está na folha da competência.", campos={"eventos_extras": "Colaborador inválido."})
    simulados = deepcopy(cols)
    for c in simulados:
        if d.reajuste_percentual:
            c.salario = arredondar(c.salario * (Decimal(100) + d.reajuste_percentual) / Decimal(100))
    for x in d.eventos_extras:
        next(c for c in simulados if c.id_colaborador == x.id_colaborador).eventos.append(EventoCalc(x.id_rubrica, x.quantidade, x.valor))
    resultados = calcular_folha(simulados, cx)
    oficial = {h.id_colaborador: h for h in s.scalars(select(Holerite).where(Holerite.id_competencia == id_))}
    irrf = cx.irrf
    saida = []
    for r in resultados:
        o = oficial.get(r.id_colaborador)
        extra = {"oficial": ({"valor_liquido": o.valor_liquido, "total_proventos": o.total_proventos, "total_descontos": o.total_descontos} if o else None),
                 "variacao_liquido": (r.valor_liquido - o.valor_liquido) if o else None}
        saida.append(dados.resultado_api(r, irrf, extra))
    resumo = dados.resumo(resultados)
    tot_of = None
    if oficial:
        ids = {r.id_colaborador for r in resultados}
        sel = [h for i, h in oficial.items() if i in ids]
        tot_of = {"total_proventos": sum((h.total_proventos for h in sel), Decimal("0")), "total_descontos": sum((h.total_descontos for h in sel), Decimal("0")),
                  "total_liquido": sum((h.valor_liquido for h in sel), Decimal("0"))}
    return {"simulacao": True, "mensagem": "Simulação concluída, sem alterar a folha oficial.",
            "parametros": {"reajuste_percentual": d.reajuste_percentual, "eventos_extras": len(d.eventos_extras), "colaboradores": d.colaboradores},
            "resumo": resumo, "oficial": tot_of, "resultados": saida}


@router.get("/competencias/{id_}/holerites")
def holerites(id_: int, busca: str | None = None, ctx: Contexto = Depends(ANALISTA)):
    obter_competencia(ctx, id_)
    return _lista_holerites(ctx, id_, busca)


@router.get("/competencias/{id_}/holerites/{id_colaborador}")
def holerite_do_colaborador(id_: int, id_colaborador: int, ctx: Contexto = Depends(ANALISTA)):
    """Holerite com a memória de cálculo. Abrir o holerite de uma pessoa é acesso a dado sigiloso: gera log."""
    comp = obter_competencia(ctx, id_)
    h = ctx.sessao.scalar(select(Holerite).where(Holerite.id_competencia == id_, Holerite.id_colaborador == id_colaborador))
    if h is None:
        raise NaoEncontrado("Não há holerite calculado deste colaborador na competência.")
    col = ctx.sessao.get(Colaborador, id_colaborador)
    cargo = ctx.sessao.get(Cargo, col.id_cargo)
    ctx.log_e_commit("Consultar holerite", f"Consultou o holerite de '{col.nome_completo}' ({comp.mes_ano}) (dado sigiloso)", None,
                     {"id_competencia": id_, "id_colaborador": id_colaborador})
    return {**dados.holerite_api(ctx.sessao, h, dados.faixas_irrf_da_competencia(ctx.sessao, comp)),
            "colaborador": {"nome": col.nome_completo, "matricula": col.matricula, "cargo": cargo.nome_cargo, "jornada": col.jornada_trabalho,
                            "salario": col.salario}, "competencia": comp.mes_ano, "status_competencia": comp.status}


@router.get("/competencias/{id_}/validacao")
def validar(id_: int, ctx: Contexto = Depends(ANALISTA)):
    comp = obter_competencia(ctx, id_)
    itens = validacao.validar(ctx.sessao, comp)
    imp = sum(1 for i in itens if i["severidade"] == "IMPEDITIVA")
    return {"competencia": comp.mes_ano, "status": comp.status, "itens": itens, "impeditivas": imp, "alertas": len(itens) - imp,
            "pode_fechar": imp == 0 and comp.status == "ABERTA"}


@router.post("/competencias/{id_}/fechar")
def fechar(id_: int, ctx: Contexto = Depends(ANALISTA)):
    comp = obter_competencia(ctx, id_, travar=True)
    if comp.status == "FECHADA":
        raise ErroNegocio("Competência fechada: a competência já está fechada.", codigo="competencia_fechada")
    itens = validacao.validar(ctx.sessao, comp)
    imp = [i for i in itens if i["severidade"] == "IMPEDITIVA"]
    if imp:
        raise ErroNegocio(f"A competência não pode ser fechada: há {len(imp)} inconsistência(s) impeditiva(s).", codigo="fechamento_bloqueado",
                          detalhes={"itens": itens, "impeditivas": len(imp)})
    antes = linha_para_dict(comp)
    comp.status, comp.data_fechamento, comp.responsavel = "FECHADA", hoje(), ctx.usuario.nome
    ctx.sessao.flush()
    ctx.log("Fechar folha de pagamento", f"Fechou a competência {comp.mes_ano}", antes, linha_para_dict(comp))
    ctx.commit()
    return {**linha_para_dict(comp), "alertas": [i for i in itens if i["severidade"] == "ALERTA"]}
