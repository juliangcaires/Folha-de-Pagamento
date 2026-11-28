import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from auth_service.main import app
from common.auth import decodificar_token
from common.modelos import LogAuditoria, Usuario


@pytest.fixture(scope="module")
def client(banco):
    return TestClient(app)


def _login(client, login, senha):
    return client.post("/api/auth/login", json={"login": login, "senha": senha})


def _h(client, login, senha):
    return {"Authorization": f"Bearer {_login(client, login, senha).json()['token']}"}


def test_saude(client):
    assert client.get("/saude").json()["status"] == "ok"


@pytest.mark.parametrize("login,senha,perfil", [("admin", "admin123", "ADMINISTRADOR"),
                                                ("marina.costa", "analista123", "ANALISTA"),
                                                ("bruno.martins", "colab123", "COLABORADOR")])
def test_login_dos_tres_perfis(client, login, senha, perfil):
    r = _login(client, login, senha)
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["usuario"]["perfil"] == perfil
    assert "senha" not in str(corpo)
    assert decodificar_token(corpo["token"])["perfil"] == perfil
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {corpo['token']}"}).json()
    assert me["login"] == login and me["colaborador"]["empresa"] == "Nexo Tecnologia Ltda"


def test_senha_errada_e_login_inexistente(client):
    r = _login(client, "admin", "errada")
    assert r.status_code == 401 and r.json()["erro"] == "nao_autenticado" and "inválidos" in r.json()["mensagem"]
    assert _login(client, "fantasma", "x").status_code == 401


def test_usuario_inativo_nao_entra(client):
    r = _login(client, "usuario.inativo", "colab123")
    assert r.status_code == 401 and r.json()["erro"] == "usuario_inativo"


def test_senha_guardada_com_hash_bcrypt(banco, sessao):
    senhas = sessao.scalars(select(Usuario.senha)).all()
    assert senhas and all(s.startswith("$2") and len(s) == 60 for s in senhas)


def test_sem_token_ou_token_ruim(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer lixo"}).status_code == 401


def test_mapa_de_acesso_usuarios_so_administrador(client):
    assert client.get("/api/auth/usuarios", headers=_h(client, "marina.costa", "analista123")).status_code == 403
    assert client.get("/api/auth/usuarios", headers=_h(client, "bruno.martins", "colab123")).status_code == 403
    r = client.get("/api/auth/usuarios", headers=_h(client, "admin", "admin123"))
    assert r.status_code == 200 and r.json()["total"] == 5
    assert all("senha" not in u for u in r.json()["itens"])


def test_crud_de_usuario_com_log_e_sem_senha_no_log(client, sessao):
    h = _h(client, "admin", "admin123")
    corpo = {"login": "Novo.Analista", "nome_usuario": "Novo Analista", "senha": "senha123", "perfil_acesso": "ANALISTA"}
    r = client.post("/api/auth/usuarios", json=corpo, headers=h)
    assert r.status_code == 201 and r.json()["login"] == "novo.analista"
    uid = r.json()["id_usuario"]
    # login único (409)
    r2 = client.post("/api/auth/usuarios", json=corpo, headers=h)
    assert r2.status_code == 409 and r2.json()["campos"]["login"]
    # o novo usuário consegue entrar
    assert _login(client, "novo.analista", "senha123").status_code == 200
    # alterar + redefinir senha
    r3 = client.put(f"/api/auth/usuarios/{uid}", headers=h, json={"nome_usuario": "Novo Analista 2", "perfil_acesso": "ANALISTA",
                                                                  "ativo": True, "nova_senha": "outrasenha"})
    assert r3.status_code == 200 and _login(client, "novo.analista", "outrasenha").status_code == 200
    # inativar: perde o acesso na hora, mesmo com token ainda válido
    token_antigo = _h(client, "novo.analista", "outrasenha")
    assert client.get("/api/auth/me", headers=token_antigo).status_code == 200
    assert client.post(f"/api/auth/usuarios/{uid}/inativar", headers=h).status_code == 200
    assert client.get("/api/auth/me", headers=token_antigo).status_code == 401
    assert _login(client, "novo.analista", "outrasenha").json()["erro"] == "usuario_inativo"
    # cada escrita bem-sucedida gerou log (criar, alterar, inativar = 3); o 409 não gerou nenhum; a senha nunca aparece
    sessao.rollback()
    sessao.expire_all()
    logs = sessao.scalars(select(LogAuditoria).where(LogAuditoria.funcionalidade == "Manter Usuário e Perfil de Acesso")).all()
    assert len(logs) == 3
    texto = " ".join(str(l.dados_novos) + str(l.dados_anteriores) for l in logs)
    assert "senha123" not in texto and "outrasenha" not in texto and "$2b$" not in texto
    assert any((l.dados_novos or {}).get("senha") == "***" for l in logs)


def test_validacoes(client):
    h = _h(client, "admin", "admin123")
    r = client.post("/api/auth/usuarios", headers=h, json={"login": "ab", "nome_usuario": "", "senha": "123", "perfil_acesso": "X"})
    assert r.status_code == 422 and {"login", "nome_usuario", "senha", "perfil_acesso"} <= set(r.json()["campos"])
    r = client.post("/api/auth/usuarios", headers=h, json={"login": "semcolab", "nome_usuario": "S", "senha": "123456",
                                                            "perfil_acesso": "COLABORADOR"})
    assert r.status_code == 422 and "id_colaborador" in r.json()["campos"]
    # colaborador que já tem usuário (Ana Souza) -> 409
    r = client.post("/api/auth/usuarios", headers=h, json={"login": "outra.ana", "nome_usuario": "Ana", "senha": "123456",
                                                            "perfil_acesso": "COLABORADOR", "id_colaborador": 3})
    assert r.status_code == 409


def test_admin_nao_pode_inativar_a_si_mesmo(client):
    h = _h(client, "admin", "admin123")
    uid = client.get("/api/auth/me", headers=h).json()["id_usuario"]
    assert client.post(f"/api/auth/usuarios/{uid}/inativar", headers=h).status_code == 400
