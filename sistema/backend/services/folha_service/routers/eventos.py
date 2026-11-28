"""Lançar eventos da competência (só em competência ABERTA)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import or_, select

from common.auth import Contexto, exige_perfil
from common.erros import ErroNegocio, NaoEncontrado
from common.modelos import Colaborador, EventoFolha, Rubrica, linha_para_dict
from common.paginacao import Pagina

from .. import config as cfg
from .. import dados
from ..calculo.motor import elegivel, valor_do_evento
from ..schemas.folha import EventoIn, StatusEventoIn
from .competencias import exigir_aberta, obter_competencia

router = APIRouter()
ANALISTA = exige_perfil("ANALISTA")
FUNC = "Lançar eventos da competência"


def _linha(e: EventoFolha, nome: str, matricula: str | None, r: Rubrica, c: Colaborador) -> dict:
    valor_calc = valor_do_evento(r.codigo, e.quantidade, e.valor, c.salario, c.jornada_trabalho)
    return {**linha_para_dict(e), "colaborador": nome, "matricula": matricula, "rubrica_codigo": r.codigo, "rubrica": r.nome_rubrica,
            "natureza": r.natureza, "valor_calculado": valor_calc}


def _validar(ctx: Contexto, comp, d: EventoIn) -> tuple[Colaborador, Rubrica]:
    cx = dados.carregar_contexto(ctx.sessao, comp)
    c = ctx.sessao.get(Colaborador, d.id_colaborador)
    if c is None or c.id_empresa != comp.id_empresa:
        raise ErroNegocio("Colaborador não pertence à empresa da competência.", campos={"id_colaborador": "Colaborador inválido para esta competência."})
    if not elegivel(c.situacao, c.data_admissao, c.data_demissao, cx.primeiro, cx.ultimo):
        raise ErroNegocio("O colaborador não tem vínculo ativo nesta competência.", campos={"id_colaborador": "Colaborador sem vínculo ativo no mês."})
    r = ctx.sessao.get(Rubrica, d.id_rubrica)
    if r is None or r.id_empresa != comp.id_empresa:
        raise ErroNegocio("Rubrica não pertence à empresa da competência.", campos={"id_rubrica": "Rubrica inválida."})
    if not r.ativa:
        raise ErroNegocio("A rubrica informada está inativa.", campos={"id_rubrica": "Rubrica inativa."})
    if r.natureza == "INFORMATIVA" or r.codigo in cfg.RUBRICAS_AUTOMATICAS:
        raise ErroNegocio(f"A rubrica {r.codigo} - {r.nome_rubrica} é calculada automaticamente e não aceita lançamento.",
                          campos={"id_rubrica": "Rubrica calculada automaticamente."})
    if not (cx.primeiro <= d.data_evento <= cx.ultimo):
        raise ErroNegocio(f"A data do evento deve estar dentro da competência {comp.mes_ano}.", campos={"data_evento": "Data fora da competência."})
    return c, r


def _evento_da_competencia(ctx: Contexto, id_comp: int, id_evento: int) -> EventoFolha:
    e = ctx.sessao.get(EventoFolha, id_evento)
    if e is None or e.id_competencia != id_comp:
        raise NaoEncontrado("Evento não encontrado nesta competência.")
    return e


@router.get("/competencias/{id_}/eventos")
def listar(id_: int, busca: str | None = None, status: str | None = None, id_colaborador: int | None = None,
           pag: Pagina = Depends(), ctx: Contexto = Depends(ANALISTA)):
    obter_competencia(ctx, id_)
    q = (select(EventoFolha, Colaborador.nome_completo, Colaborador.matricula, Rubrica, Colaborador)
         .join(Colaborador, Colaborador.id_colaborador == EventoFolha.id_colaborador).join(Rubrica, Rubrica.id_rubrica == EventoFolha.id_rubrica)
         .where(EventoFolha.id_competencia == id_).order_by(EventoFolha.id_evento.desc()))
    if busca:
        q = q.where(or_(Colaborador.nome_completo.like(f"%{busca}%"), Rubrica.nome_rubrica.like(f"%{busca}%"), Rubrica.codigo.like(f"%{busca}%")))
    if status:
        q = q.where(EventoFolha.status == status)
    if id_colaborador:
        q = q.where(EventoFolha.id_colaborador == id_colaborador)
    return pag.aplicar(ctx.sessao, q, _linha)


@router.post("/competencias/{id_}/eventos", status_code=201)
def criar(id_: int, d: EventoIn, ctx: Contexto = Depends(ANALISTA)):
    comp = obter_competencia(ctx, id_, travar=True)
    exigir_aberta(comp, "lançar eventos")
    c, r = _validar(ctx, comp, d)
    e = EventoFolha(id_competencia=id_, origem="MANUAL", **d.model_dump())
    ctx.sessao.add(e)
    ctx.sessao.flush()
    ctx.log(FUNC, f"Lançou evento {r.codigo} - {r.nome_rubrica} para '{c.nome_completo}' ({comp.mes_ano})", None, linha_para_dict(e))
    ctx.commit()
    return _linha(e, c.nome_completo, c.matricula, r, c)


@router.put("/competencias/{id_}/eventos/{id_evento}")
def alterar(id_: int, id_evento: int, d: EventoIn, ctx: Contexto = Depends(ANALISTA)):
    comp = obter_competencia(ctx, id_, travar=True)
    exigir_aberta(comp, "alterar eventos")
    e = _evento_da_competencia(ctx, id_, id_evento)
    c, r = _validar(ctx, comp, d)
    antes = linha_para_dict(e)
    for k, v in d.model_dump().items():
        setattr(e, k, v)
    ctx.sessao.flush()
    ctx.log(FUNC, f"Alterou evento {r.codigo} - {r.nome_rubrica} de '{c.nome_completo}' ({comp.mes_ano})", antes, linha_para_dict(e))
    ctx.commit()
    return _linha(e, c.nome_completo, c.matricula, r, c)


@router.post("/competencias/{id_}/eventos/{id_evento}/status")
def mudar_status(id_: int, id_evento: int, d: StatusEventoIn, ctx: Contexto = Depends(ANALISTA)):
    comp = obter_competencia(ctx, id_, travar=True)
    exigir_aberta(comp, "alterar eventos")
    e = _evento_da_competencia(ctx, id_, id_evento)
    antes = linha_para_dict(e)
    e.status = d.status
    if d.observacao is not None or d.status == "REVISAR":
        e.observacao = d.observacao
    ctx.sessao.flush()
    c, r = ctx.sessao.get(Colaborador, e.id_colaborador), ctx.sessao.get(Rubrica, e.id_rubrica)
    ctx.log(FUNC, f"Marcou o evento {r.codigo} de '{c.nome_completo}' como {d.status}", antes, linha_para_dict(e))
    ctx.commit()
    return _linha(e, c.nome_completo, c.matricula, r, c)


@router.post("/competencias/{id_}/eventos/aprovar-pendentes")
def aprovar_pendentes(id_: int, ctx: Contexto = Depends(ANALISTA)):
    """Aprova todos os lançamentos PENDENTE da competência (os marcados REVISAR continuam bloqueando o fechamento)."""
    comp = obter_competencia(ctx, id_, travar=True)
    exigir_aberta(comp, "alterar eventos")
    evs = list(ctx.sessao.scalars(select(EventoFolha).where(EventoFolha.id_competencia == id_, EventoFolha.status == "PENDENTE")))
    for e in evs:
        e.status = "APROVADO"
    ctx.sessao.flush()
    ctx.log(FUNC, f"Aprovou {len(evs)} lançamento(s) pendente(s) da competência {comp.mes_ano}",
            {"id_competencia": id_, "pendentes": len(evs)}, {"id_competencia": id_, "aprovados": [e.id_evento for e in evs]})
    ctx.commit()
    return {"aprovados": len(evs)}


@router.delete("/competencias/{id_}/eventos/{id_evento}")
def excluir(id_: int, id_evento: int, ctx: Contexto = Depends(ANALISTA)):
    """Exclusão física: o evento ainda não foi usado em folha fechada (a competência precisa estar ABERTA)."""
    comp = obter_competencia(ctx, id_, travar=True)
    exigir_aberta(comp, "excluir eventos")
    e = _evento_da_competencia(ctx, id_, id_evento)
    antes = linha_para_dict(e)
    ctx.sessao.delete(e)
    ctx.log(FUNC, f"Excluiu o evento #{id_evento} da competência {comp.mes_ano}", antes, None)
    ctx.commit()
    return {"excluido": True}
