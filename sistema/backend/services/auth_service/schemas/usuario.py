from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

Perfil = Literal["ADMINISTRADOR", "ANALISTA", "COLABORADOR"]


class LoginIn(BaseModel):
    login: str = Field(min_length=1, max_length=50)
    senha: str = Field(min_length=1, max_length=100)


def _senha_ok(v: str | None) -> str | None:
    if v is not None and len(v) < 6:
        raise ValueError("A senha deve ter no mínimo 6 caracteres.")
    return v


class UsuarioIn(BaseModel):
    login: str = Field(min_length=3, max_length=50)
    nome_usuario: str = Field(min_length=1, max_length=150)
    senha: str = Field(max_length=100)
    perfil_acesso: Perfil
    id_colaborador: int | None = None
    ativo: bool = True

    _v_senha = field_validator("senha")(_senha_ok)

    @field_validator("login")
    @classmethod
    def _login(cls, v: str) -> str:
        v = v.strip().lower()
        if " " in v:
            raise ValueError("O login não pode conter espaços.")
        return v


class UsuarioAtualiza(BaseModel):
    nome_usuario: str = Field(min_length=1, max_length=150)
    perfil_acesso: Perfil
    id_colaborador: int | None = None
    ativo: bool = True
    nova_senha: str | None = Field(default=None, max_length=100)

    _v_senha = field_validator("nova_senha")(_senha_ok)


class UsuarioColaboradorIn(BaseModel):
    """Criação do usuário COLABORADOR na admissão (usado pelo cadastro_service)."""
    id_colaborador: int
    login: str | None = Field(default=None, max_length=50)
