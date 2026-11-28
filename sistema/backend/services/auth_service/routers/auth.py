from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from common.auth import Contexto, conferir_senha, criar_token, exige_perfil, ip_cliente
from common.db import get_sessao
from common.erros import NaoAutenticado
from common.modelos import Cargo, Colaborador, Empresa, Usuario

from ..schemas.usuario import LoginIn

router = APIRouter()

# Hash fictício para gastar o mesmo tempo quando o login não existe (evita descobrir logins pelo tempo).
_HASH_FALSO = "$2b$12$C6UzMDM.H6dfI/f/IZcEsO3bX3o0Wcbb3W9N8bP4NuNx1y4p7H8nS"


def _perfil_resposta(sessao: Session, u: Usuario) -> dict:
    dados = {"id_usuario": u.id_usuario, "login": u.login, "nome": u.nome_usuario, "perfil": u.perfil_acesso,
             "id_colaborador": u.id_colaborador, "colaborador": None}
    if u.id_colaborador:
        c = sessao.get(Colaborador, u.id_colaborador)
        if c:
            e = sessao.get(Empresa, c.id_empresa)
            cg = sessao.get(Cargo, c.id_cargo)
            dados["colaborador"] = {"id_colaborador": c.id_colaborador, "nome": c.nome_completo, "matricula": c.matricula,
                                    "id_empresa": c.id_empresa, "empresa": e.nome_empresa if e else None,
                                    "cargo": cg.nome_cargo if cg else None}
    return dados


@router.post("/login")
def login(dados: LoginIn, sessao: Session = Depends(get_sessao)):
    u = sessao.scalar(select(Usuario).where(Usuario.login == dados.login.strip().lower()))
    senha_ok = conferir_senha(dados.senha, u.senha if u else _HASH_FALSO)
    if u is None or not senha_ok:
        raise NaoAutenticado("Login ou senha inválidos.")
    if not u.ativo:
        raise NaoAutenticado("Usuário inativo. Procure o administrador do sistema.", codigo="usuario_inativo")
    return {"token": criar_token(u), "usuario": _perfil_resposta(sessao, u)}


@router.get("/me")
def me(ctx: Contexto = Depends(exige_perfil())):
    u = ctx.sessao.get(Usuario, ctx.usuario.id_usuario)
    return _perfil_resposta(ctx.sessao, u)
