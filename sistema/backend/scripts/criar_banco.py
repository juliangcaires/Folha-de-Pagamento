"""Cria o banco do zero: Folha_pagamento.sql (v2) + 02_ajustes_v2_1.sql.  Uso: python scripts/criar_banco.py"""
import sys

import pymysql

from common.config import carregar_config
from common.sqlrunner import recriar_banco

if __name__ == "__main__":
    cfg = carregar_config()
    print(f"Recriando o schema '{cfg.db_name}' em {cfg.db_host}:{cfg.db_port} ...")
    try:
        recriar_banco()
    except pymysql.err.OperationalError as e:
        print(f"\nNão foi possível conectar ao MySQL em {cfg.db_host}:{cfg.db_port} com o usuário '{cfg.db_user}': {e}\n"
              "Verifique se o MySQL está em execução e se DB_HOST, DB_PORT, DB_USER e DB_PASSWORD estão corretos em sistema\\.env.")
        sys.exit(1)
    print("Banco criado com sucesso (24 tabelas + ajustes v2.1).")
