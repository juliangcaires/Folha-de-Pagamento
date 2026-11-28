from datetime import date, datetime
from decimal import Decimal

from common.auditoria import para_json
from common.sqlrunner import dividir_script


def test_serializa_decimal_e_datas():
    r = para_json({"salario": Decimal("1234.50"), "dia": date(2026, 11, 5), "hora": datetime(2026, 11, 5, 9, 18)})
    assert r == {"salario": "1234.50", "dia": "2026-11-05", "hora": "2026-11-05T09:18:00"}


def test_senhas_nunca_vao_para_o_log():
    r = para_json({"login": "a", "senha": "abc", "aninhado": {"senha_criptografada": "zzz", "x": 1}})
    assert r["senha"] == "***" and r["aninhado"]["senha_criptografada"] == "***"
    assert r["login"] == "a" and r["aninhado"]["x"] == 1


def test_divide_script_com_delimiter():
    sql = "CREATE TABLE a (id INT);\nDELIMITER $$\nCREATE TRIGGER t BEFORE UPDATE ON a FOR EACH ROW\nBEGIN\n  SELECT 1;\nEND$$\nDELIMITER ;\nSELECT 2;\n"
    cmds = dividir_script(sql)
    assert len(cmds) == 3 and cmds[1].endswith("END") and "SELECT 1;" in cmds[1]
