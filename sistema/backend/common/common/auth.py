"""Autenticação JWT (HS256), senhas com bcrypt e controle de acesso por perfil."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .auditoria import registrar_log
from .config import carregar_config
from .db import get_sessao
from .erros import NaoAutenticado, SemPermissao
from .modelos import Usuario

PERFIS = ("ADMINISTRADOR", "ANALISTA", "COLABORADOR")
_bearer = HTTPBearer(auto_error=False)


# ----------------------------------------------------------------- senhas
def gerar_hash(senha: str) -> str:
    return bcrypt.hashpw(senha.encode(), bcrypt.gensalt(rounds=carregar_config().bcrypt_rounds)).decode()


def conferir_senha(senha: str, hash_: str) -> bool:
    try:
        return bcrypt.checkpw(senha.encode(), hash_.encode())
    except ValueError:
        return False


# -------------------------------------------------------------------- JWT
def criar_token(usuario: Usuario, *, agora: datetime | None = None) -> str:
    cfg = carregar_config()
    emitido = agora or datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(usuario.id_usuario),
        "login": usuario.login,
        "perfil": usuario.perfil_acesso,
        "iat": emitido,
        "exp": emitido + timedelta(hours=cfg.jwt_expira_horas),
    }
    return jwt.encode(payload, cfg.jwt_secret, algorithm="HS256")


def decodificar_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, carregar_config().jwt_secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise NaoAutenticado("Sessão expirada. Entre novamente.") from None
    except jwt.PyJWTError:
        raise NaoAutenticado("Token inválido. Entre novamente.") from None


# ---------------------------------------------------------------- contexto
@dataclass
class UsuarioToken:
    id_usuario: int
    login: str
    nome: str
    perfil: str
    id_colaborador: int | None


@dataclass
class Contexto:
    """Sessão de banco + usuário autenticado + IP, entregues ao endpoint.

    ``log()`` adiciona o log de auditoria à mesma transação; ``commit()`` grava tudo.
    """
    sessao: Session
    usuario: UsuarioToken
    ip: str
    token: str = ""

    def log(self, funcionalidade: str, acao: str, antes: Any = None, depois: Any = None) -> None:
        registrar_log(self.sessao, self.usuario, self.ip, funcionalidade, acao, antes, depois)

    def commit(self) -> None:
        self.sessao.commit()

    def log_e_commit(self, funcionalidade: str, acao: str, antes: Any = None, depois: Any = None) -> None:
        self.log(funcionalidade, acao, antes, depois)
        self.commit()


def ip_cliente(request: Request) -> str:
    enc = request.headers.get("x-forwarded-for")
    if enc:
        return enc.split(",")[0].strip()
    return request.client.host if request.client else ""


def _usuario_do_token(cred: HTTPAuthorizationCredentials | None, sessao: Session) -> UsuarioToken:
    if cred is None or not cred.credentials:
        raise NaoAutenticado("Não autenticado. Entre no sistema.")
    dados = decodificar_token(cred.credentials)
    u = sessao.get(Usuario, int(dados["sub"]))
    # O banco manda: perfil e vínculo com o colaborador vêm da linha, não do token.
    if u is None or not u.ativo:
        raise NaoAutenticado("Usuário inexistente ou inativo.")
    return UsuarioToken(u.id_usuario, u.login, u.nome_usuario, u.perfil_acesso, u.id_colaborador)


def exige_perfil(*perfis: str):
    """Dependência: exige JWT válido e um dos perfis. Sem argumentos aceita qualquer perfil autenticado."""
    permitidos = set(perfis) or set(PERFIS)

    def dependencia(request: Request, cred: HTTPAuthorizationCredentials | None = Depends(_bearer),
                    sessao: Session = Depends(get_sessao)) -> Contexto:
        usuario = _usuario_do_token(cred, sessao)
        if usuario.perfil not in permitidos:
            raise SemPermissao("Você não tem permissão para acessar esta funcionalidade.")
        return Contexto(sessao, usuario, ip_cliente(request), cred.credentials)

    return dependencia


def exige_colaborador():
    """Portal: qualquer perfil, desde que o usuário esteja ligado a um colaborador.

    O ``id_colaborador`` usado nas consultas vem SEMPRE de ``ctx.usuario`` (nunca do cliente)."""

    def dependencia(request: Request, cred: HTTPAuthorizationCredentials | None = Depends(_bearer),
                    sessao: Session = Depends(get_sessao)) -> Contexto:
        usuario = _usuario_do_token(cred, sessao)
        if usuario.id_colaborador is None:
            raise SemPermissao("Seu usuário não está ligado a um colaborador. O portal não está disponível.")
        return Contexto(sessao, usuario, ip_cliente(request), cred.credentials)

    return dependencia
