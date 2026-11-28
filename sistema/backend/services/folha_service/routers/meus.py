"""Portal do colaborador: só os PRÓPRIOS holerites, só de competências FECHADAS (o id vem do usuário autenticado)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select

from common.auth import Contexto, exige_colaborador
from common.erros import NaoEncontrado
from common.modelos import Colaborador, Competencia, Holerite

from .. import dados

router = APIRouter()
SEM_HOLERITE = "Não há holerite disponível para esta competência."


@router.get("/meus-holerites")
def listar(ctx: Contexto = Depends(exige_colaborador())):
    q = (select(Holerite, Competencia).join(Competencia, Competencia.id_competencia == Holerite.id_competencia)
         .where(Holerite.id_colaborador == ctx.usuario.id_colaborador, Competencia.status == "FECHADA"))
    linhas = sorted(ctx.sessao.execute(q).all(), key=lambda x: (x[1].mes_ano[3:], x[1].mes_ano[:2]), reverse=True)
    return [{"id_competencia": c.id_competencia, "mes_ano": c.mes_ano, "data_fechamento": c.data_fechamento, "total_proventos": h.total_proventos,
             "total_descontos": h.total_descontos, "valor_liquido": h.valor_liquido} for h, c in linhas]


@router.get("/meus-holerites/{id_competencia}")
def detalhe(id_competencia: int, ctx: Contexto = Depends(exige_colaborador())):
    comp = ctx.sessao.get(Competencia, id_competencia)
    h = ctx.sessao.scalar(select(Holerite).where(Holerite.id_competencia == id_competencia,
                                                 Holerite.id_colaborador == ctx.usuario.id_colaborador))
    if comp is None or comp.status != "FECHADA" or h is None:
        raise NaoEncontrado(SEM_HOLERITE, codigo="sem_holerite")
    col = ctx.sessao.get(Colaborador, ctx.usuario.id_colaborador)
    return {**dados.holerite_api(ctx.sessao, h, dados.faixas_irrf_da_competencia(ctx.sessao, comp)), "competencia": comp.mes_ano,
            "colaborador": {"nome": col.nome_completo, "matricula": col.matricula}}
