from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from auditoria_service.main import app
from cadastro_service.main import app as app_cadastro
from common.modelos import Colaborador, LogAuditoria
from conftest import fazer_login

BASE = "/api/auditoria"


@pytest.fixture(scope="module")
def client(banco):
    return TestClient(app)


@pytest.fixture(scope="module")
def adm(client):
    return fazer_login(client, "admin", "admin123")


@pytest.fixture(scope="module")
def marina(client):
    return fazer_login(client, "marina.costa", "analista123")


def test_perfis(client, adm, marina):
    assert client.get(f"{BASE}/logs").status_code == 401
    assert client.get(f"{BASE}/logs", headers=marina).status_code == 403                       # log é do Administrador
    assert client.get(f"{BASE}/logs", headers=fazer_login(client, "bruno.martins", "colab123")).status_code == 403
    assert client.get(f"{BASE}/logs", headers=adm).status_code == 200
    assert client.get(f"{BASE}/colaboradores/1/historico", headers=adm).status_code == 403    # histórico cadastral é do Analista
    assert client.get(f"{BASE}/colaboradores/1/historico", headers=marina).status_code == 200


def test_filtros_do_log(client, adm):
    f = client.get(f"{BASE}/logs/filtros", headers=adm).json()
    assert any(u["login"] == "admin" for u in f["usuarios"]) and "Carga inicial" in f["funcionalidades"]
    todos = client.get(f"{BASE}/logs?tamanho=5", headers=adm).json()
    assert todos["total"] >= 5 and len(todos["itens"]) == 5 and todos["itens"][0]["id_log"] > todos["itens"][1]["id_log"]     # mais recentes primeiro
    carga = client.get(f"{BASE}/logs?funcionalidade=Carga inicial", headers=adm).json()
    assert carga["total"] >= 5 and all(i["funcionalidade"] == "Carga inicial" and i["login"] == "admin" for i in carga["itens"])
    admin_id = next(u["id_usuario"] for u in f["usuarios"] if u["login"] == "admin")
    assert client.get(f"{BASE}/logs?id_usuario={admin_id}&funcionalidade=Carga inicial", headers=adm).json()["total"] == carga["total"]
    assert client.get(f"{BASE}/logs?data_inicio=2999-01-01", headers=adm).json()["total"] == 0
    vazio = client.get(f"{BASE}/logs?busca=texto-que-nao-existe-xyz", headers=adm).json()
    assert vazio["total"] == 0 and "Nenhum registro" in vazio["mensagem"]
    hoje = date.today().isoformat()
    assert client.get(f"{BASE}/logs?data_inicio={hoje}&data_fim={hoje}", headers=adm).json()["total"] >= 5


def test_detalhe_com_antes_e_depois_e_historico_cadastral(client, adm, marina, sessao):
    cad = TestClient(app_cadastro)
    h = fazer_login(client, "marina.costa", "analista123")
    cid = sessao.scalar(select(Colaborador.id_colaborador).where(Colaborador.nome_completo == "Fernanda Rocha"))
    sessao.rollback()
    c = cad.get(f"/api/cadastro/colaboradores/{cid}", headers=h).json()
    corpo = {k: c[k] for k in ("id_empresa", "id_cargo", "id_cct", "matricula", "cpf", "nome_completo", "rg", "data_nascimento", "endereco", "telefone", "email",
                                "data_admissao", "salario", "jornada_trabalho", "banco", "agencia", "conta", "chave_pix")}
    antes_tel = corpo["telefone"]
    corpo.update(telefone="(11) 90000-1234", salario=3100)
    assert cad.put(f"/api/cadastro/colaboradores/{cid}", headers=h, json=corpo).status_code == 200
    # histórico cadastral do colaborador (Analista): a alteração aparece com antes → depois
    hist = client.get(f"{BASE}/colaboradores/{cid}/historico", headers=marina).json()
    assert hist["total"] >= 1
    ult = hist["itens"][0]
    assert ult["funcionalidade"] == "Manter Colaborador" and ult["usuario"] == "Marina Costa" and ult["tipo"] == "ALTERACAO"
    mudou = {x["campo"]: x for x in ult["alteracoes"]}
    assert set(mudou) == {"telefone", "salario"}
    assert mudou["telefone"]["antes"] == antes_tel and mudou["telefone"]["depois"] == "(11) 90000-1234"
    assert float(mudou["salario"]["antes"]) == 3000.0 and float(mudou["salario"]["depois"]) == 3100.0
    # detalhe no log do Administrador (JSON antes/depois completos)
    d = client.get(f"{BASE}/logs/{ult['id_log']}", headers=adm).json()
    assert d["dados_anteriores"]["telefone"] == antes_tel and d["dados_novos"]["telefone"] == "(11) 90000-1234" and d["ip"] is not None
    assert {x["campo"] for x in d["alteracoes"]} == {"telefone", "salario"}
    assert client.get(f"{BASE}/logs/99999999", headers=adm).status_code == 404
    # não mistura o histórico de outro colaborador, e leituras ("Consultou...") não entram no histórico cadastral
    outro = sessao.scalar(select(Colaborador.id_colaborador).where(Colaborador.nome_completo == "Camila Duarte"))
    sessao.rollback()
    assert all(i["id_log"] != ult["id_log"] for i in client.get(f"{BASE}/colaboradores/{outro}/historico", headers=marina).json()["itens"])
    assert client.get(f"{BASE}/colaboradores/99999/historico", headers=marina).status_code == 404


def test_toda_acao_aparece_no_log_com_antes_e_depois(client, adm, sessao):
    cad = TestClient(app_cadastro)
    h = fazer_login(client, "marina.costa", "analista123")
    novo = cad.post("/api/cadastro/cargos", headers=h, json={"codigo": "AUD-1", "nome_cargo": "Cargo da Auditoria", "faixa_salarial": 1000}).json()
    cad.put(f"/api/cadastro/cargos/{novo['id_cargo']}", headers=h, json={"codigo": "AUD-1", "nome_cargo": "Cargo da Auditoria", "faixa_salarial": 2500})
    cad.post(f"/api/cadastro/cargos/{novo['id_cargo']}/inativar", headers=h)
    logs = client.get(f"{BASE}/logs?funcionalidade=Manter Cargo&tamanho=3", headers=adm).json()["itens"]
    por_acao = {i["acao"].split(" ")[0]: client.get(f"{BASE}/logs/{i['id_log']}", headers=adm).json() for i in logs}
    inc, alt, ina = por_acao["Incluiu"], por_acao["Alterou"], por_acao["Inativou"]
    assert inc["dados_anteriores"] is None and inc["dados_novos"]["codigo"] == "AUD-1"
    assert float(alt["dados_anteriores"]["faixa_salarial"]) == 1000 and float(alt["dados_novos"]["faixa_salarial"]) == 2500
    assert ina["dados_anteriores"]["ativo"] is True and ina["dados_novos"]["ativo"] is False


def test_log_e_imutavel_por_sql_e_pela_api(client, adm, sessao):
    sessao.rollback()
    with pytest.raises(DBAPIError, match="não podem ser alterados"):
        sessao.execute(text("UPDATE log_auditoria SET acao_realizada = 'adulterado' WHERE id_log = 1"))
    sessao.rollback()
    with pytest.raises(DBAPIError, match="não podem ser excluídos"):
        sessao.execute(text("DELETE FROM log_auditoria WHERE id_log = 1"))
    sessao.rollback()
    assert sessao.scalar(select(func.count()).select_from(LogAuditoria).where(LogAuditoria.id_log == 1)) == 1
    # o serviço só lê: não existe rota para alterar ou excluir
    for metodo in ("post", "put", "patch", "delete"):
        assert getattr(client, metodo)(f"{BASE}/logs/1", headers=adm).status_code == 405
    assert client.post(f"{BASE}/logs", headers=adm, json={}).status_code == 405


def test_comparar_ignora_diferenca_so_de_formato_numerico():
    from auditoria_service.auditoria import comparar

    antes = {"salario": "5000.00", "telefone": "1", "ativo": True, "nome": "A"}
    depois = {"salario": 5000, "telefone": "2", "ativo": False, "nome": "A", "novo": "x"}
    r = {x["campo"]: x for x in comparar(antes, depois)}
    assert set(r) == {"telefone", "ativo", "novo"} and r["novo"]["antes"] is None
    assert comparar(None, {"a": 1})[0]["antes"] is None                       # inclusão
    assert comparar({"a": 1}, None)[0]["depois"] is None                      # exclusão
