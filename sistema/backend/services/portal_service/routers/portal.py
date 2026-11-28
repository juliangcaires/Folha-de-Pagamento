"""Portal do colaborador: tudo filtrado pelo ``id_colaborador`` do usuário autenticado (nunca vem do cliente)."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select

from common.auth import Contexto, exige_colaborador, exige_perfil
from common.erros import ErroNegocio, ErroValidacao, NaoEncontrado, SemPermissao
from common.modelos import (Afastamento, Cargo, Colaborador, Competencia, Empresa, Holerite, SolicitacaoAutoatendimento, linha_para_dict)
from common.tempo import hoje

from .. import arquivos
from ..ferias import ABONO_DIAS, PedidoInvalido, calcular_saldo, dias, validar_pedido
from ..schemas.portal import FeriasIn

router = APIRouter()
S = SolicitacaoAutoatendimento
PORTAL = exige_colaborador()


def _col(ctx: Contexto) -> Colaborador:
    return ctx.sessao.get(Colaborador, ctx.usuario.id_colaborador)


def _saldo(ctx: Contexto, c: Colaborador):
    s = ctx.sessao
    afs = list(s.scalars(select(Afastamento).where(Afastamento.id_colaborador == c.id_colaborador, Afastamento.tipo == "FERIAS")))
    aprov = [(a.data_inicio, a.data_fim or a.data_inicio) for a in afs]
    abonos = s.scalar(select(func.count()).select_from(S).where(S.id_colaborador == c.id_colaborador, S.tipo == "FERIAS",
                                                                                         S.status == "APROVADA", S.abono_pecuniario.is_(True)))
    pend = [(x.data_inicio, x.data_fim, x.abono_pecuniario) for x in s.scalars(select(S).where(S.id_colaborador == c.id_colaborador, S.tipo == "FERIAS", S.status == "PENDENTE"))]
    return calcular_saldo(c.data_admissao, hoje(), aprov, abonos, pend, ativo=c.situacao == "ATIVO")


def _saldo_dict(sd) -> dict:
    return {"direito": sd.direito, "motivo": sd.motivo, "saldo_dias": sd.saldo_dias, "dias_aprovados": sd.dias_aprovados, "dias_pendentes": sd.dias_pendentes,
            "fracoes_usadas": sd.periodos_usados, "periodos_completos": sd.periodos_completos, "abono_dias": ABONO_DIAS,
            "periodo": ({"inicio": sd.periodo.inicio, "fim": sd.periodo.fim, "concessivo_ate": sd.periodo.concessivo_ate} if sd.periodo else None)}


def _sol_dict(x: SolicitacaoAutoatendimento) -> dict:
    return {**linha_para_dict(x), "dias": dias(x.data_inicio, x.data_fim), "tem_anexo": bool(x.arquivo)}


@router.get("/meus-dados")
def meus_dados(ctx: Contexto = Depends(PORTAL)):
    """Somente leitura. Para alterar os dados, o colaborador procura o RH."""
    s, c = ctx.sessao, _col(ctx)
    cargo, emp = s.get(Cargo, c.id_cargo), s.get(Empresa, c.id_empresa)
    return {"nome_completo": c.nome_completo, "cpf": c.cpf, "rg": c.rg, "data_nascimento": c.data_nascimento, "email": c.email, "telefone": c.telefone,
            "endereco": c.endereco, "matricula": c.matricula, "cargo": cargo.nome_cargo, "departamento": cargo.departamento, "empresa": emp.nome_empresa,
            "data_admissao": c.data_admissao, "jornada_trabalho": c.jornada_trabalho, "situacao": c.situacao}


@router.get("/resumo")
def resumo(ctx: Contexto = Depends(PORTAL)):
    s, c = ctx.sessao, _col(ctx)
    ult = s.execute(select(Holerite, Competencia).join(Competencia, Competencia.id_competencia == Holerite.id_competencia)
                    .where(Holerite.id_colaborador == c.id_colaborador, Competencia.status == "FECHADA")).all()
    ult = sorted(ult, key=lambda x: (x[1].mes_ano[3:], x[1].mes_ano[:2]), reverse=True)
    recentes = s.scalars(select(S).where(S.id_colaborador == c.id_colaborador).order_by(S.id_solicitacao.desc()).limit(5))
    return {"colaborador": {"nome": c.nome_completo, "primeiro_nome": c.nome_completo.split()[0]},
            "ultimo_holerite": ({"id_competencia": ult[0][1].id_competencia, "mes_ano": ult[0][1].mes_ano, "valor_liquido": ult[0][0].valor_liquido,
                                 "total_proventos": ult[0][0].total_proventos, "total_descontos": ult[0][0].total_descontos} if ult else None),
            "ferias": _saldo_dict(_saldo(ctx, c)), "solicitacoes_recentes": [_sol_dict(x) for x in recentes]}


@router.get("/minhas-ferias")
def minhas_ferias(ctx: Contexto = Depends(PORTAL)):
    c = _col(ctx)
    lista = ctx.sessao.scalars(select(S).where(S.id_colaborador == c.id_colaborador, S.tipo == "FERIAS").order_by(S.id_solicitacao.desc()))
    return {"saldo": _saldo_dict(_saldo(ctx, c)), "solicitacoes": [_sol_dict(x) for x in lista]}


@router.post("/minhas-ferias", status_code=201)
def solicitar_ferias(d: FeriasIn, ctx: Contexto = Depends(PORTAL)):
    s, c = ctx.sessao, _col(ctx)
    sd = _saldo(ctx, c)
    ocupados = [(a.data_inicio, a.data_fim) for a in s.scalars(select(Afastamento).where(Afastamento.id_colaborador == c.id_colaborador))]
    ocupados += [(x.data_inicio, x.data_fim) for x in s.scalars(select(S).where(S.id_colaborador == c.id_colaborador, S.status == "PENDENTE"))]
    try:
        n = validar_pedido(sd, d.data_inicio, d.data_fim, d.abono_pecuniario, hoje(), ocupados)
    except PedidoInvalido as e:
        raise ErroNegocio(e.mensagem, campos={e.campo: e.mensagem}, codigo="periodo_invalido") from None
    x = S(id_colaborador=c.id_colaborador, tipo="FERIAS", data_solicitacao=hoje(), data_inicio=d.data_inicio, data_fim=d.data_fim,
          abono_pecuniario=d.abono_pecuniario, status="PENDENTE")
    s.add(x)
    s.flush()
    ctx.log("Solicitar férias", f"Solicitou férias de {d.data_inicio:%d/%m/%Y} a {d.data_fim:%d/%m/%Y} ({n} dias)", None, linha_para_dict(x))
    ctx.commit()
    return _sol_dict(x)


@router.get("/meus-atestados")
def meus_atestados(ctx: Contexto = Depends(PORTAL)):
    q = select(S).where(S.id_colaborador == ctx.usuario.id_colaborador, S.tipo == "ATESTADO").order_by(S.id_solicitacao.desc())
    return [_sol_dict(x) for x in ctx.sessao.scalars(q)]


@router.post("/meus-atestados", status_code=201)
async def enviar_atestado(data_inicio: date = Form(...), data_fim: date = Form(...), observacao: str | None = Form(default=None),
                          arquivo: UploadFile | None = File(default=None), ctx: Contexto = Depends(PORTAL)):
    c = _col(ctx)
    if c.situacao != "ATIVO":
        raise ErroNegocio("Somente colaboradores com vínculo ativo podem enviar atestado.")
    if data_fim < data_inicio:
        raise ErroValidacao("A data final do afastamento não pode ser anterior à inicial.", campos={"data_fim": "Anterior ao início."})
    conteudo = await arquivo.read(arquivos.TAMANHO_MAX + 1) if arquivo else b""
    ext = arquivos.validar_arquivo(arquivo.filename if arquivo else None, conteudo)
    caminho = arquivos.salvar(ext, conteudo)
    x = S(id_colaborador=c.id_colaborador, tipo="ATESTADO", data_solicitacao=hoje(), data_inicio=data_inicio, data_fim=data_fim, arquivo=caminho,
          observacao=(observacao or "").strip()[:200] or None, status="PENDENTE")
    ctx.sessao.add(x)
    ctx.sessao.flush()
    ctx.log("Enviar atestado", f"Enviou atestado de {data_inicio:%d/%m/%Y} a {data_fim:%d/%m/%Y}", None, linha_para_dict(x))
    ctx.commit()
    return _sol_dict(x)


@router.get("/solicitacoes/{id_}/arquivo")
def baixar_anexo(id_: int, ctx: Contexto = Depends(exige_perfil("ANALISTA", "COLABORADOR", "ADMINISTRADOR"))):
    """Acesso restrito: o dono do atestado ou o Analista. Baixar o atestado de outra pessoa gera log (dado sigiloso)."""
    x = ctx.sessao.get(S, id_)
    if x is None:
        raise NaoEncontrado("Solicitação não encontrada.")
    dono = ctx.usuario.id_colaborador is not None and ctx.usuario.id_colaborador == x.id_colaborador
    if not dono and ctx.usuario.perfil != "ANALISTA":
        raise SemPermissao("Você não tem permissão para acessar este anexo.")
    caminho = arquivos.caminho_seguro(x.arquivo)
    if not dono:
        c = ctx.sessao.get(Colaborador, x.id_colaborador)
        ctx.log_e_commit("Analisar solicitação", f"Acessou o atestado de '{c.nome_completo}' (dado sigiloso)", None, {"id_solicitacao": id_})
    return FileResponse(caminho, media_type=arquivos.EXTENSOES.get(caminho.suffix.lower(), "application/octet-stream"),
                        headers={"Content-Disposition": f'inline; filename="atestado_{id_}{caminho.suffix.lower()}"'})
