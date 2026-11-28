"""Gerar guia de recolhimento (só com a folha FECHADA; os valores vêm dos holerites)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select

from common.auth import Contexto, exige_perfil
from common.erros import Conflito, ErroNegocio, NaoEncontrado
from common.modelos import Competencia, GuiaRecolhimento, Holerite, linha_para_dict

from .. import guias as g

router = APIRouter()
ANALISTA = exige_perfil("ANALISTA")
FUNC = "Gerar guia de recolhimento"


class GuiaIn(BaseModel):
    id_competencia: int
    tipo: str


def _comp(ctx: Contexto, id_: int) -> Competencia:
    c = ctx.sessao.get(Competencia, id_)
    if c is None:
        raise NaoEncontrado("Competência não encontrada.")
    return c


@router.get("/guias")
def listar(id_competencia: int, ctx: Contexto = Depends(ANALISTA)):
    _comp(ctx, id_competencia)
    q = select(GuiaRecolhimento).where(GuiaRecolhimento.id_competencia == id_competencia).order_by(GuiaRecolhimento.tipo)
    return [{**linha_para_dict(x), "descricao": g.NOMES[x.tipo]} for x in ctx.sessao.scalars(q)]


@router.post("/guias", status_code=201)
def gerar(d: GuiaIn, ctx: Contexto = Depends(ANALISTA)):
    if d.tipo not in g.TIPOS:
        raise ErroNegocio("Tipo de guia inválido. Use INSS, FGTS ou IRRF.", campos={"tipo": "Tipo inválido."})
    comp = _comp(ctx, d.id_competencia)
    if comp.status != "FECHADA":
        raise ErroNegocio("A guia só pode ser gerada para competência com a folha fechada.", codigo="competencia_aberta")
    if not ctx.sessao.scalar(select(Holerite.id_holerite).where(Holerite.id_competencia == comp.id_competencia).limit(1)):
        raise ErroNegocio("A competência não possui holerites calculados.")
    if ctx.sessao.scalar(select(GuiaRecolhimento.id_guia).where(GuiaRecolhimento.id_competencia == comp.id_competencia, GuiaRecolhimento.tipo == d.tipo)):
        raise Conflito(f"A guia de {d.tipo} da competência {comp.mes_ano} já foi gerada. Baixe o PDF dela.", codigo="duplicidade")
    valor, composicao = g.apurar(ctx.sessao, comp, d.tipo)
    guia = GuiaRecolhimento(id_competencia=comp.id_competencia, tipo=d.tipo, valor=valor, vencimento=g.vencimento(comp.mes_ano))
    ctx.sessao.add(guia)
    ctx.sessao.flush()
    ctx.log(FUNC, f"Gerou a guia de {d.tipo} da competência {comp.mes_ano}: R$ {valor}", None, {**linha_para_dict(guia), "composicao": composicao})
    ctx.commit()
    return {**linha_para_dict(guia), "descricao": g.NOMES[d.tipo], "composicao": composicao}


@router.get("/guias/{id_guia}/pdf")
def baixar(id_guia: int, ctx: Contexto = Depends(ANALISTA)):
    guia = ctx.sessao.get(GuiaRecolhimento, id_guia)
    if guia is None:
        raise NaoEncontrado("Guia não encontrada.")
    comp = ctx.sessao.get(Competencia, guia.id_competencia)
    return Response(g.pdf(ctx.sessao, guia, comp), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="guia_{guia.tipo.lower()}_{comp.mes_ano.replace("/", "-")}.pdf"'})
