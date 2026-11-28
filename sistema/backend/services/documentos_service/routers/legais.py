"""Emitir holerite e documentos legais (Analista): recibo de férias, termo de rescisão e informe de rendimentos."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy import func, select

from common.auth import Contexto, exige_perfil
from common.erros import ErroNegocio, NaoEncontrado
from common.modelos import Afastamento, Colaborador, Competencia, Holerite

from .. import holerite_pdf as hp
from .. import legais

router = APIRouter()
ANALISTA = exige_perfil("ANALISTA")
FUNC = "Emitir holerite e documentos legais"


def _pdf(conteudo: bytes, nome: str) -> Response:
    return Response(conteudo, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{nome}"'})


def _colab(ctx: Contexto, id_: int) -> Colaborador:
    c = ctx.sessao.get(Colaborador, id_)
    if c is None:
        raise NaoEncontrado("Colaborador não encontrado.")
    return c


@router.get("/competencias/{id_competencia}/colaboradores")
def colaboradores_da_competencia(id_competencia: int, ctx: Contexto = Depends(ANALISTA)):
    """Colaboradores com holerite na competência (alimenta os seletores da tela de documentos)."""
    comp = ctx.sessao.get(Competencia, id_competencia)
    if comp is None:
        raise NaoEncontrado("Competência não encontrada.")
    q = select(Colaborador).join(Holerite, Holerite.id_colaborador == Colaborador.id_colaborador).where(Holerite.id_competencia == id_competencia).order_by(Colaborador.nome_completo)
    ferias = set(ctx.sessao.scalars(select(Afastamento.id_colaborador).where(Afastamento.tipo == "FERIAS")))
    return [{"id_colaborador": c.id_colaborador, "nome": c.nome_completo, "matricula": c.matricula, "situacao": c.situacao, "tem_ferias": c.id_colaborador in ferias} for c in ctx.sessao.scalars(q)]


@router.get("/competencias/{id_competencia}/recibo-ferias/{id_colaborador}/pdf")
def recibo_ferias(id_competencia: int, id_colaborador: int, ctx: Contexto = Depends(ANALISTA)):
    comp, h = hp.carregar(ctx.sessao, id_competencia, id_colaborador)
    hp.exigir_fechada(comp)
    pdf = legais.recibo_ferias(ctx.sessao, comp, h)
    c = _colab(ctx, id_colaborador)
    ctx.log_e_commit(FUNC, f"Emitiu o recibo de férias de '{c.nome_completo}' ({comp.mes_ano})", None, {"id_competencia": id_competencia, "id_colaborador": id_colaborador})
    return _pdf(pdf, f"recibo_ferias_{comp.mes_ano.replace('/', '-')}_{id_colaborador}.pdf")


@router.get("/colaboradores/{id_colaborador}/trct/pdf")
def termo_rescisao(id_colaborador: int, ctx: Contexto = Depends(ANALISTA)):
    c = _colab(ctx, id_colaborador)
    pdf = legais.trct(ctx.sessao, c)
    ctx.log_e_commit(FUNC, f"Emitiu o termo de rescisão de '{c.nome_completo}'", None, {"id_colaborador": id_colaborador})
    return _pdf(pdf, f"trct_{id_colaborador}.pdf")


@router.get("/colaboradores/{id_colaborador}/informe-rendimentos/pdf")
def informe_rendimentos(id_colaborador: int, ano: int, ctx: Contexto = Depends(ANALISTA)):
    if not 2000 <= ano <= 2100:
        raise ErroNegocio("Ano inválido.", campos={"ano": "Informe um ano entre 2000 e 2100."})
    c = _colab(ctx, id_colaborador)
    pdf = legais.informe(ctx.sessao, c, ano)
    ctx.log_e_commit(FUNC, f"Emitiu o informe de rendimentos {ano} de '{c.nome_completo}'", None, {"id_colaborador": id_colaborador, "ano": ano})
    return _pdf(pdf, f"informe_rendimentos_{ano}_{id_colaborador}.pdf")
