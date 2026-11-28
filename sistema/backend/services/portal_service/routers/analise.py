"""Analisar solicitação (Analista): aprova ou reprova férias e atestados."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select

from common.auth import Contexto, exige_perfil
from common.erros import Conflito, ErroNegocio, NaoEncontrado
from common.modelos import Afastamento, Cargo, Colaborador, SolicitacaoAutoatendimento, Usuario, linha_para_dict
from common.paginacao import Pagina
from common.tempo import agora

from ..ferias import dias, sobrepoe
from ..schemas.portal import AnaliseIn

router = APIRouter()
S = SolicitacaoAutoatendimento
ANALISTA = exige_perfil("ANALISTA")
ROTULO = {"FERIAS": "Férias", "ATESTADO": "Atestado médico"}


def _linha(x: S, nome: str, matricula: str | None, cargo: str, analista: str | None) -> dict:
    return {**linha_para_dict(x), "colaborador": nome, "matricula": matricula, "cargo": cargo, "dias": dias(x.data_inicio, x.data_fim),
            "tem_anexo": bool(x.arquivo), "analista": analista, "tipo_rotulo": ROTULO[x.tipo]}


def _conflitos(ctx: Contexto, x: S) -> list[Afastamento]:
    return [a for a in ctx.sessao.scalars(select(Afastamento).where(Afastamento.id_colaborador == x.id_colaborador))
            if sobrepoe(x.data_inicio, x.data_fim, a.data_inicio, a.data_fim)]


@router.get("/solicitacoes")
def listar(status: str | None = None, tipo: str | None = None, pag: Pagina = Depends(), ctx: Contexto = Depends(ANALISTA)):
    q = (select(S, Colaborador.nome_completo, Colaborador.matricula, Cargo.nome_cargo, Usuario.nome_usuario)
         .join(Colaborador, Colaborador.id_colaborador == S.id_colaborador).join(Cargo, Cargo.id_cargo == Colaborador.id_cargo)
         .join(Usuario, Usuario.id_usuario == S.id_usuario_analise, isouter=True)
         .order_by((S.status == "PENDENTE").desc(), S.id_solicitacao.desc()))
    if status:
        q = q.where(S.status == status)
    if tipo:
        q = q.where(S.tipo == tipo)
    return pag.aplicar(ctx.sessao, q, _linha)


@router.get("/solicitacoes/{id_}")
def detalhe(id_: int, ctx: Contexto = Depends(ANALISTA)):
    x = ctx.sessao.get(S, id_)
    if x is None:
        raise NaoEncontrado("Solicitação não encontrada.")
    c = ctx.sessao.get(Colaborador, x.id_colaborador)
    cargo = ctx.sessao.get(Cargo, c.id_cargo)
    u = ctx.sessao.get(Usuario, x.id_usuario_analise) if x.id_usuario_analise else None
    conf = _conflitos(ctx, x) if x.status == "PENDENTE" else []
    return {**_linha(x, c.nome_completo, c.matricula, cargo.nome_cargo, u.nome_usuario if u else None),
            "conflitos": [{"tipo": a.tipo, "data_inicio": a.data_inicio, "data_fim": a.data_fim} for a in conf]}


@router.post("/solicitacoes/{id_}/analisar")
def analisar(id_: int, d: AnaliseIn, ctx: Contexto = Depends(ANALISTA)):
    x = ctx.sessao.scalar(select(S).where(S.id_solicitacao == id_).with_for_update())
    if x is None:
        raise NaoEncontrado("Solicitação não encontrada.")
    if x.status != "PENDENTE":
        raise ErroNegocio("Somente solicitações com situação \"Pendente\" podem ser analisadas.", codigo="solicitacao_ja_analisada")
    c = ctx.sessao.get(Colaborador, x.id_colaborador)
    antes = linha_para_dict(x)
    afastamento = None
    if d.decisao == "APROVAR":
        conf = _conflitos(ctx, x)
        if conf:
            a = conf[0]
            raise Conflito(f"O período coincide com {a.tipo.lower().replace('_', ' ')} já registrado ({a.data_inicio:%d/%m/%Y} a "
                           f"{a.data_fim:%d/%m/%Y}). A solicitação não pode ser aprovada; reprove informando o motivo." if a.data_fim else
                           "O período coincide com um afastamento em aberto. A solicitação não pode ser aprovada; reprove informando o motivo.",
                           codigo="periodo_sobreposto")
        afastamento = Afastamento(id_colaborador=x.id_colaborador, tipo=x.tipo, data_inicio=x.data_inicio, data_fim=x.data_fim,
                                  motivo=f"Solicitação #{x.id_solicitacao} aprovada" + (" (com abono pecuniário)" if x.abono_pecuniario else ""))
        ctx.sessao.add(afastamento)
    x.status = "APROVADA" if d.decisao == "APROVAR" else "REPROVADA"
    x.observacao = d.observacao if d.observacao is not None else x.observacao
    x.id_usuario_analise, x.data_analise = ctx.usuario.id_usuario, agora()
    ctx.sessao.flush()
    depois = {**linha_para_dict(x), "afastamento_criado": linha_para_dict(afastamento) if afastamento else None}
    ctx.log("Analisar solicitação", f"{'Aprovou' if d.decisao == 'APROVAR' else 'Reprovou'} {ROTULO[x.tipo].lower()} de '{c.nome_completo}' "
            f"({x.data_inicio:%d/%m/%Y} a {x.data_fim:%d/%m/%Y})", antes, depois)
    ctx.commit()
    cargo = ctx.sessao.get(Cargo, c.id_cargo)
    return {**_linha(x, c.nome_completo, c.matricula, cargo.nome_cargo, ctx.usuario.nome), "afastamento_criado": afastamento is not None}
