"""Executa os scripts SQL do repositório (inclui ``DELIMITER`` dos triggers) via PyMySQL.

Usado por ``criar_banco.py`` e pelo ``seed.py``: o schema vem SEMPRE dos scripts, não do ORM.
"""
from __future__ import annotations

import re
from pathlib import Path

import pymysql

from .config import carregar_config


def dividir_script(texto: str) -> list[str]:
    """Quebra um script em comandos respeitando ``DELIMITER`` e removendo comentários de linha."""
    delim = ";"
    comandos: list[str] = []
    atual: list[str] = []
    for linha in texto.splitlines():
        s = linha.strip()
        if s.upper().startswith("DELIMITER "):
            delim = s.split(None, 1)[1].strip()
            continue
        if not s or s.startswith("--"):
            continue
        atual.append(linha)
        if s.endswith(delim):
            cmd = "\n".join(atual).rstrip()
            cmd = cmd[: -len(delim)].rstrip()
            if cmd:
                comandos.append(cmd)
            atual = []
    resto = "\n".join(atual).strip()
    if resto:
        comandos.append(resto)
    return comandos


def conectar(*, com_banco: str | None = None) -> pymysql.connections.Connection:
    cfg = carregar_config()
    return pymysql.connect(host=cfg.db_host, port=cfg.db_port, user=cfg.db_user, password=cfg.db_password,
                           database=com_banco, charset="utf8mb4", autocommit=True)


def executar_script(caminho: Path, schema: str | None = None) -> int:
    """Roda o script. Se ``schema`` for informado, troca o nome padrão ``folha_pagamento`` (usado nos testes)."""
    texto = caminho.read_text(encoding="utf-8")
    if schema and schema != "folha_pagamento":
        texto = re.sub(r"\bfolha_pagamento\b", schema, texto)
    comandos = dividir_script(texto)
    con = conectar()
    try:
        with con.cursor() as cur:
            for cmd in comandos:
                cur.execute(cmd)
    finally:
        con.close()
    return len(comandos)


def recriar_banco(schema: str | None = None) -> None:
    """Apaga e recria o schema: ``Folha_pagamento.sql`` (v2) seguido de ``02_ajustes_v2_1.sql``."""
    cfg = carregar_config()
    schema = schema or cfg.db_name
    executar_script(cfg.sql_dir / "Folha_pagamento.sql", schema)
    executar_script(cfg.ajustes_sql, schema)
