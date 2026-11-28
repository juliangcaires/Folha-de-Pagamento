"""Competência: listar, abrir, detalhe, opções dos formulários e indicadores do dashboard."""
from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from common.auth import Contexto, exige_perfil
from common.erros import Conflito, ErroNegocio, NaoEncontrado
from common.modelos import (Colaborador, Competencia, Empresa, EventoFolha, Holerite, Rubrica, SolicitacaoAutoatendimento, linha_para_dict)

from .. import config as cfg
from .. import dados, validacao
from ..schemas.folha import CompetenciaIn

router = APIRouter()
ANALISTA = exige_perfil("ANALISTA")


def obter_competencia(ctx: Contexto, id_: int, travar: bool = False) -> Competencia:
    q = select(Competencia).where(Competencia.id_competencia == id_)
    if travar:
        q = q.with_for_update()
    comp = ctx.sessao.scalar(q)
    if comp is None:
        raise NaoEncontrado("Competência não encontrada.")
    return comp


def exigir_aberta(comp: Competencia, acao: str = "alterar a folha") -> None:
    if comp.status == "FECHADA":
        raise ErroNegocio(f"Competência fechada: não é possível {acao}.", codigo="competencia_fechada")


def _resumo(c: Competencia, empresa: str) -> dict:
    return {**linha_para_dict(c), "empresa": empresa}


@router.get("/competencias")
def listar(ctx: Contexto = Depends(ANALISTA)):
    q = select(Competencia, Empresa.nome_empresa).join(Empresa, Empresa.id_empresa == Competencia.id_empresa).order_by(Competencia.id_competencia)
    return [_resumo(c, e) for c, e in ctx.sessao.execute(q)]


@router.post("/competencias", status_code=201)
def abrir(d: CompetenciaIn, ctx: Contexto = Depends(ANALISTA)):
    emp = ctx.sessao.get(Empresa, d.id_empresa)
    if emp is None or not emp.ativo:
        raise ErroNegocio("Empresa inexistente ou inativa.", campos={"id_empresa": "Selecione uma empresa ativa."})
    if ctx.sessao.scalar(select(Competencia.id_competencia).where(Competencia.id_empresa == d.id_empresa, Competencia.mes_ano == d.mes_ano)):
        raise Conflito(f"A competência {d.mes_ano} já foi aberta para {emp.nome_empresa}.", campos={"mes_ano": "Competência já aberta para a empresa."},
                       codigo="duplicidade")
    c = Competencia(id_empresa=d.id_empresa, mes_ano=d.mes_ano, status="ABERTA")
    ctx.sessao.add(c)
    ctx.sessao.flush()
    ctx.log("Abrir competência", f"Abriu a competência {d.mes_ano} de '{emp.nome_empresa}'", None, linha_para_dict(c))
    ctx.commit()
    return _resumo(c, emp.nome_empresa)


@router.get("/competencias/{id_}")
def detalhe(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = obter_competencia(ctx, id_)
    s = ctx.sessao
    emp = s.get(Empresa, c.id_empresa)
    por_status = dict(s.execute(select(EventoFolha.status, func.count()).where(EventoFolha.id_competencia == id_).group_by(EventoFolha.status)).all())
    n_hol, data_calc, liquido, proventos = s.execute(
        select(func.count(), func.max(Holerite.data_calculo), func.coalesce(func.sum(Holerite.valor_liquido), 0),
               func.coalesce(func.sum(Holerite.total_proventos), 0)).where(Holerite.id_competencia == id_)).one()
    impeditivas = [i for i in validacao.validar(s, c) if i["severidade"] == "IMPEDITIVA"] if c.status == "ABERTA" else []
    calculada = n_hol > 0
    etapas = [
        {"numero": 1, "nome": "Abertura", "situacao": "Concluída"},
        {"numero": 2, "nome": "Lançamentos", "situacao": "Concluído" if c.status == "FECHADA" else "Em andamento"},
        {"numero": 3, "nome": "Cálculo", "situacao": "Concluído" if calculada else "Aguardando"},
        {"numero": 4, "nome": "Fechamento", "situacao": "Concluído" if c.status == "FECHADA" else ("Pendente" if calculada else "Bloqueado")},
    ]
    return {**_resumo(c, emp.nome_empresa), "eventos": {"total": sum(por_status.values()), "aprovados": por_status.get("APROVADO", 0),
                                                       "pendentes": por_status.get("PENDENTE", 0), "revisar": por_status.get("REVISAR", 0)},
            "calculada": calculada, "data_calculo": data_calc, "holerites": n_hol, "total_liquido": liquido, "total_proventos": proventos,
            "inconsistencias": len(impeditivas), "etapas": etapas}


@router.get("/competencias/{id_}/opcoes")
def opcoes(id_: int, ctx: Contexto = Depends(ANALISTA)):
    """Colaboradores elegíveis e rubricas que aceitam lançamento (ativas e não calculadas automaticamente)."""
    c = obter_competencia(ctx, id_)
    cx = dados.carregar_contexto(ctx.sessao, c)
    from ..calculo.motor import elegivel
    cols = [{"id_colaborador": x.id_colaborador, "nome": x.nome_completo, "matricula": x.matricula}
            for x in ctx.sessao.scalars(select(Colaborador).where(Colaborador.id_empresa == c.id_empresa).order_by(Colaborador.nome_completo))
            if elegivel(x.situacao, x.data_admissao, x.data_demissao, cx.primeiro, cx.ultimo)]
    rubricas = [{"id_rubrica": r.id_rubrica, "codigo": r.codigo, "nome": r.nome_rubrica, "natureza": r.natureza}
                for r in ctx.sessao.scalars(select(Rubrica).where(Rubrica.id_empresa == c.id_empresa, Rubrica.ativa.is_(True),
                                                                  Rubrica.natureza != "INFORMATIVA").order_by(Rubrica.codigo))
                if r.codigo not in cfg.RUBRICAS_AUTOMATICAS]
    return {"colaboradores": cols, "rubricas": rubricas, "mes": cx.mes, "ano": cx.ano}


@router.get("/dashboard")
def dashboard(id_competencia: int, ctx: Contexto = Depends(ANALISTA)):
    """Indicadores que o banco suporta (plano, 2.1): sem comparativo nem painel de pendências do protótipo."""
    c = obter_competencia(ctx, id_competencia)
    s = ctx.sessao
    cx = dados.carregar_contexto(s, c)
    from ..calculo.motor import elegivel
    ativos = sum(1 for x in s.scalars(select(Colaborador).where(Colaborador.id_empresa == c.id_empresa))
                 if elegivel(x.situacao, x.data_admissao, x.data_demissao, cx.primeiro, cx.ultimo))
    proventos, liquido, n_hol = s.execute(select(func.coalesce(func.sum(Holerite.total_proventos), 0), func.coalesce(func.sum(Holerite.valor_liquido), 0),
                                                 func.count()).where(Holerite.id_competencia == id_competencia)).one()
    ev_pend = s.scalar(select(func.count()).select_from(EventoFolha).where(EventoFolha.id_competencia == id_competencia,
                                                                           EventoFolha.status.in_(("PENDENTE", "REVISAR"))))
    sol_pend = s.scalar(select(func.count()).select_from(SolicitacaoAutoatendimento).join(
        Colaborador, Colaborador.id_colaborador == SolicitacaoAutoatendimento.id_colaborador)
        .where(SolicitacaoAutoatendimento.status == "PENDENTE", Colaborador.id_empresa == c.id_empresa))
    itens = validacao.validar(s, c) if c.status == "ABERTA" else []
    # Evolução: competências calculadas da empresa (cronológico, últimas 6).
    serie = s.execute(select(Competencia.mes_ano, func.sum(Holerite.total_proventos), func.sum(Holerite.valor_liquido))
                      .join(Holerite, Holerite.id_competencia == Competencia.id_competencia).where(Competencia.id_empresa == c.id_empresa)
                      .group_by(Competencia.id_competencia, Competencia.mes_ano)).all()
    serie = sorted(serie, key=lambda r: (r[0][3:], r[0][:2]))[-6:]
    anterior = None
    for i, (mes, prov, liq) in enumerate(serie):
        if mes == c.mes_ano and i > 0:
            anterior = serie[i - 1]
    variacao = None
    if anterior and n_hol and anterior[1]:
        variacao = {"mes_ano": anterior[0], "percentual": round((Decimal(proventos) - Decimal(anterior[1])) / Decimal(anterior[1]) * 100, 2)}
    return {"competencia": {**_resumo(c, s.get(Empresa, c.id_empresa).nome_empresa)}, "calculada": n_hol > 0,
            "valor_total_folha": proventos if n_hol else None, "valor_liquido": liquido if n_hol else None, "colaboradores_ativos": ativos,
            "aprovacoes_pendentes": {"total": ev_pend + sol_pend, "lancamentos": ev_pend, "solicitacoes": sol_pend},
            "alertas_validacao": {"total": len(itens), "impeditivas": sum(1 for i in itens if i["severidade"] == "IMPEDITIVA")},
            "variacao": variacao, "evolucao": [{"mes_ano": m, "proventos": p, "liquido": l} for m, p, l in serie]}
