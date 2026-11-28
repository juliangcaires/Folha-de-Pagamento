"""Configuração lida do arquivo ``sistema/.env`` (ou das variáveis de ambiente)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

# sistema/backend/common/common/config.py -> parents[3] == sistema/
RAIZ_SISTEMA = Path(__file__).resolve().parents[3]
RAIZ_REPOSITORIO = RAIZ_SISTEMA.parent

load_dotenv(RAIZ_SISTEMA / ".env")

FUSO = ZoneInfo("America/Sao_Paulo")

# Portas dos serviços (plano, seção 3.2).
PORTAS = {
    "auth": 8001,
    "cadastro": 8002,
    "folha": 8003,
    "portal": 8004,
    "documentos": 8005,
    "integracao": 8006,
    "auditoria": 8007,
}


@dataclass(frozen=True)
class Config:
    db_host: str
    db_port: int
    db_user: str
    db_password: str
    db_name: str
    jwt_secret: str
    jwt_expira_horas: int
    fernet_key: str
    storage_dir: Path
    bcrypt_rounds: int

    @property
    def sql_dir(self) -> Path:
        return RAIZ_REPOSITORIO / "Parte Banco de dados"

    @property
    def ajustes_sql(self) -> Path:
        return RAIZ_SISTEMA / "database" / "02_ajustes_v2_1.sql"


def _pasta(valor: str) -> Path:
    p = Path(valor)
    return p if p.is_absolute() else (RAIZ_SISTEMA / p).resolve()


def carregar_config() -> Config:
    """Lê as variáveis a cada chamada (permite os testes trocarem ``DB_NAME``)."""
    return Config(
        db_host=os.getenv("DB_HOST", "127.0.0.1"),
        db_port=int(os.getenv("DB_PORT", "3306")),
        db_user=os.getenv("DB_USER", "root"),
        db_password=os.getenv("DB_PASSWORD", ""),
        db_name=os.getenv("DB_NAME", "folha_pagamento"),
        jwt_secret=os.getenv("JWT_SECRET", "segredo-de-desenvolvimento-nao-usar-em-producao"),
        jwt_expira_horas=int(os.getenv("JWT_EXPIRA_HORAS", "8")),
        fernet_key=os.getenv("FERNET_KEY", ""),
        storage_dir=_pasta(os.getenv("STORAGE_DIR", "./backend/storage")),
        bcrypt_rounds=int(os.getenv("BCRYPT_ROUNDS", "12")),
    )


def configuracao() -> Config:
    return carregar_config()
