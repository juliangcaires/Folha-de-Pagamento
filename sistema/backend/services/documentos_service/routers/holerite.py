"""Holerite em PDF: o colaborador baixa o PRÓPRIO; o Analista emite o de qualquer colaborador (competência FECHADA)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import Response

from common.auth import Contexto, exige_colaborador, exige_perfil
from common.erros import NaoEncontrado
from common.modelos import Colaborador, Competencia

from .. import holerite_pdf as hp

router = APIRouter()


def _resposta(pdf: bytes, nome: str) -> Response:
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{nome}"'})


@router.get("/meu-holerite/{id_competencia}/pdf")
def meu_holerite(id_competencia: int, ctx: Contexto = Depends(exige_colaborador())):
    """O id do colaborador vem do usuário autenticado, nunca da URL: não há como pedir o holerite de outra pessoa."""
    comp = ctx.sessao.get(Competencia, id_competencia)
    if comp is None or comp.status != "FECHADA":
        raise NaoEncontrado("Não há holerite disponível para esta competência.", codigo="sem_holerite")
    comp, h = hp.carregar(ctx.sessao, id_competencia, ctx.usuario.id_colaborador)
    return _resposta(hp.gerar(ctx.sessao, comp, h), f"holerite_{comp.mes_ano.replace('/', '-')}.pdf")


@router.get("/competencias/{id_competencia}/holerites/{id_colaborador}/pdf")
def holerite_do_colaborador(id_competencia: int, id_colaborador: int, ctx: Contexto = Depends(exige_perfil("ANALISTA"))):
    comp, h = hp.carregar(ctx.sessao, id_competencia, id_colaborador)
    hp.exigir_fechada(comp)
    col = ctx.sessao.get(Colaborador, id_colaborador)
    ctx.log_e_commit("Emitir holerite e documentos legais", f"Emitiu o holerite de '{col.nome_completo}' ({comp.mes_ano}) em PDF (dado sigiloso)", None,
                     {"id_competencia": id_competencia, "id_colaborador": id_colaborador})
    return _resposta(hp.gerar(ctx.sessao, comp, h), f"holerite_{comp.mes_ano.replace('/', '-')}_{id_colaborador}.pdf")
