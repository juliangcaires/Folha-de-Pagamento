"""Consultar log de auditoria (Administrador) e histórico cadastral do colaborador (Analista). Somente leitura."""
from __future__ import annotations

from datetime import date, datetime, time

from fastapi import APIRouter, Depends
from sqlalchemy import and_, func, or_, select, text

from common.auth import Contexto, exige_perfil
from common.erros import NaoEncontrado
from common.modelos import Colaborador, LogAuditoria, Usuario
from common.paginacao import Pagina

from .. import auditoria as a

router = APIRouter()
ADMIN = exige_perfil("ADMINISTRADOR")
ANALISTA = exige_perfil("ANALISTA")


@router.get("/logs/filtros")
def filtros(ctx: Contexto = Depends(ADMIN)):
    s = ctx.sessao
    return {"usuarios": [{"id_usuario": i, "nome": n, "login": l} for i, n, l in s.execute(select(Usuario.id_usuario, Usuario.nome_usuario, Usuario.login).order_by(Usuario.nome_usuario))],
            "funcionalidades": [f for f in s.scalars(select(LogAuditoria.funcionalidade).distinct().order_by(LogAuditoria.funcionalidade))]}


@router.get("/logs")
def listar(data_inicio: date | None = None, data_fim: date | None = None, id_usuario: int | None = None, funcionalidade: str | None = None, busca: str | None = None,
           pag: Pagina = Depends(), ctx: Contexto = Depends(ADMIN)):
    """Filtros do caso de uso: período, usuário e funcionalidade (mais busca livre na ação). Mais recentes primeiro."""
    q = (select(LogAuditoria, Usuario.nome_usuario, Usuario.login).join(Usuario, Usuario.id_usuario == LogAuditoria.id_usuario).order_by(LogAuditoria.id_log.desc()))
    if data_inicio:
        q = q.where(LogAuditoria.data_hora >= datetime.combine(data_inicio, time.min))
    if data_fim:
        q = q.where(LogAuditoria.data_hora <= datetime.combine(data_fim, time.max))
    if id_usuario:
        q = q.where(LogAuditoria.id_usuario == id_usuario)
    if funcionalidade:
        q = q.where(LogAuditoria.funcionalidade == funcionalidade)
    if busca:
        q = q.where(LogAuditoria.acao_realizada.like(f"%{busca}%"))
    res = pag.aplicar(ctx.sessao, q, lambda l, n, lg: a.linha(l, n, lg))
    res["mensagem"] = None if res["total"] else "Nenhum registro de auditoria encontrado para os filtros informados."
    return res


@router.get("/logs/{id_log}")
def obter(id_log: int, ctx: Contexto = Depends(ADMIN)):
    l = ctx.sessao.get(LogAuditoria, id_log)
    if l is None:
        raise NaoEncontrado("Registro de auditoria não encontrado.")
    u = ctx.sessao.get(Usuario, l.id_usuario)
    return a.detalhe(l, u.nome_usuario if u else None, u.login if u else None)


@router.get("/colaboradores/{id_colaborador}/historico")
def historico(id_colaborador: int, pag: Pagina = Depends(), ctx: Contexto = Depends(ANALISTA)):
    """Histórico cadastral = consulta filtrada do log_auditoria daquele colaborador (alterações, com antes → depois)."""
    if ctx.sessao.get(Colaborador, id_colaborador) is None:
        raise NaoEncontrado("Colaborador não encontrado.")
    ref = or_(text("JSON_EXTRACT(dados_novos, '$.id_colaborador') = :c").bindparams(c=id_colaborador),
              text("JSON_EXTRACT(dados_anteriores, '$.id_colaborador') = :c2").bindparams(c2=id_colaborador))
    q = (select(LogAuditoria, Usuario.nome_usuario, Usuario.login).join(Usuario, Usuario.id_usuario == LogAuditoria.id_usuario)
         .where(LogAuditoria.funcionalidade.in_(a.FUNC_CADASTRAIS), ~LogAuditoria.acao_realizada.like("Consultou%"), ref).order_by(LogAuditoria.id_log.desc()))
    return pag.aplicar(ctx.sessao, q, lambda l, n, lg: {**a.linha(l, n, lg), "alteracoes": a.comparar(l.dados_anteriores, l.dados_novos), "tipo": ("INCLUSAO" if not l.dados_anteriores else "ALTERACAO")})
