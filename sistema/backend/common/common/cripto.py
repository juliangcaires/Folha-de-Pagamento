"""Criptografia reversível (Fernet) usada para a senha do certificado digital."""
from __future__ import annotations

from cryptography.fernet import Fernet

from .config import carregar_config


def _fernet() -> Fernet:
    chave = carregar_config().fernet_key
    if not chave:
        raise RuntimeError("FERNET_KEY não configurada no .env.")
    return Fernet(chave.encode())


def criptografar(texto: str) -> str:
    return _fernet().encrypt(texto.encode()).decode()


def descriptografar(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()
