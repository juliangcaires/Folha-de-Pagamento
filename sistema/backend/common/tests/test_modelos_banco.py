"""Garante que o ORM mapeia exatamente as tabelas e colunas criadas pelos scripts SQL."""
from sqlalchemy import inspect

from common.db import get_engine
from common.modelos import Base


def test_24_tabelas_e_colunas_iguais_ao_sql(banco):
    insp = inspect(get_engine())
    tabelas_banco = set(insp.get_table_names())
    tabelas_orm = set(Base.metadata.tables)
    assert len(tabelas_orm) == 24
    assert tabelas_orm == tabelas_banco
    for nome, tabela in Base.metadata.tables.items():
        colunas_banco = {c["name"] for c in insp.get_columns(nome)}
        assert {c.name for c in tabela.columns} == colunas_banco, nome


def test_ajustes_v2_1_aplicados(banco):
    insp = inspect(get_engine())
    assert {"status", "observacao", "origem"} <= {c["name"] for c in insp.get_columns("evento_folha")}
    assert "matricula" in {c["name"] for c in insp.get_columns("colaborador")}


def test_log_auditoria_e_imutavel(banco, sessao):
    import pytest
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    sessao.execute(text("INSERT INTO usuario (login,nome_usuario,senha,perfil_acesso) VALUES ('t','T','h','ADMINISTRADOR')"))
    uid = sessao.execute(text("SELECT id_usuario FROM usuario WHERE login='t'")).scalar()
    sessao.execute(text("INSERT INTO log_auditoria (id_usuario, funcionalidade, acao_realizada) VALUES (:u,'t','t')"), {"u": uid})
    with pytest.raises(DBAPIError, match="não podem ser alterados"):
        sessao.execute(text("UPDATE log_auditoria SET acao_realizada='x'"))
    sessao.rollback()
    sessao.execute(text("INSERT INTO usuario (login,nome_usuario,senha,perfil_acesso) VALUES ('t2','T','h','ADMINISTRADOR')"))
    uid = sessao.execute(text("SELECT id_usuario FROM usuario WHERE login='t2'")).scalar()
    sessao.execute(text("INSERT INTO log_auditoria (id_usuario, funcionalidade, acao_realizada) VALUES (:u,'t','t')"), {"u": uid})
    with pytest.raises(DBAPIError, match="não podem ser excluídos"):
        sessao.execute(text("DELETE FROM log_auditoria"))
    sessao.rollback()
