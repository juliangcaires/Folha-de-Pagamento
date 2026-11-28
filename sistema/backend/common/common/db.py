"""Conexão com o MySQL (SQLAlchemy 2.0 + PyMySQL) e dependência de sessão do FastAPI."""
from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache
from urllib.parse import quote_plus

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import carregar_config


def url_conexao(banco: str | None = None, *, com_banco: bool = True) -> str:
    cfg = carregar_config()
    base = f"mysql+pymysql://{quote_plus(cfg.db_user)}:{quote_plus(cfg.db_password)}@{cfg.db_host}:{cfg.db_port}"
    if not com_banco:
        return base + "/?charset=utf8mb4"
    return f"{base}/{banco or cfg.db_name}?charset=utf8mb4"


@lru_cache(maxsize=4)
def _engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True, pool_recycle=3600, pool_size=5, max_overflow=10)


def get_engine() -> Engine:
    """Engine do schema configurado em ``DB_NAME`` (em cache por URL)."""
    return _engine(url_conexao())


def nova_sessao() -> Session:
    return sessionmaker(bind=get_engine(), autoflush=True, expire_on_commit=False)()


def get_sessao() -> Iterator[Session]:
    """Dependência do FastAPI. Quem escreve chama ``sessao.commit()`` explicitamente
    (escrita e log de auditoria ficam na mesma transação). Ao sair, qualquer pendência é desfeita."""
    sessao = nova_sessao()
    try:
        yield sessao
    finally:
        sessao.rollback()
        sessao.close()
