import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from cadastro_service import routers
from cadastro_service.main import app
from common.modelos import Colaborador, LogAuditoria, Usuario
from common.validadores import gerar_cnpj, gerar_cpf
from conftest import fazer_login


@pytest.fixture(scope="module")
def client(banco):
    return TestClient(app)


@pytest.fixture(scope="module")
def h(client):
    return fazer_login(client, "marina.costa", "analista123")


def _n_logs(sessao):
    sessao.rollback()  # encerra o snapshot (REPEATABLE READ) para enxergar o que a API gravou
    sessao.expire_all()
    return sessao.scalar(select(func.count()).select_from(LogAuditoria))


def _col(i, **extra):
    base = {"id_empresa": 1, "id_cargo": 1, "id_cct": 2, "cpf": gerar_cpf(5000 + i), "nome_completo": f"Teste Pessoa {i}",
            "data_nascimento": "1990-01-01", "data_admissao": "2026-11-03", "salario": 3000, "criar_usuario": False}
    return {**base, **extra}


def test_acesso_por_perfil(client):
    assert client.get("/api/cadastro/cargos").status_code == 401
    for login, senha in (("bruno.martins", "colab123"), ("admin", "admin123")):
        assert client.get("/api/cadastro/cargos", headers=fazer_login(client, login, senha)).status_code == 403


def test_cargo_crud_duplicidade_inativar_e_log(client, h, sessao):
    antes = _n_logs(sessao)
    r = client.post("/api/cadastro/cargos", headers=h, json={"codigo": "T-001", "nome_cargo": "Cargo de Teste", "departamento": "QA", "faixa_salarial": 1000})
    assert r.status_code == 201, r.text
    id_ = r.json()["id_cargo"]
    assert _n_logs(sessao) == antes + 1
    d1 = client.post("/api/cadastro/cargos", headers=h, json={"codigo": "T-001", "nome_cargo": "Outro nome"})
    assert d1.status_code == 409 and "codigo" in d1.json()["campos"] and "código" in d1.json()["mensagem"]
    d2 = client.post("/api/cadastro/cargos", headers=h, json={"codigo": "T-002", "nome_cargo": "Cargo de Teste"})
    assert d2.status_code == 409 and "nome_cargo" in d2.json()["campos"]
    assert _n_logs(sessao) == antes + 1  # duplicidade não grava log
    assert client.put(f"/api/cadastro/cargos/{id_}", headers=h, json={"codigo": "T-001", "nome_cargo": "Cargo de Teste 2"}).status_code == 200
    assert client.post(f"/api/cadastro/cargos/{id_}/inativar", headers=h).json()["ativo"] is False
    assert client.delete(f"/api/cadastro/cargos/{id_}", headers=h).status_code == 405  # não existe exclusão física
    assert _n_logs(sessao) == antes + 3
    assert client.post("/api/cadastro/cargos", headers=h, json={"codigo": "", "nome_cargo": ""}).status_code == 422


def test_empresa_cnpj_valido_e_unico(client, h):
    r = client.post("/api/cadastro/empresas", headers=h, json={"cnpj": "11.222.333/0001-80", "nome_empresa": "X"})
    assert r.status_code == 422 and "cnpj" in r.json()["campos"]
    cnpj = gerar_cnpj(777)
    ok = client.post("/api/cadastro/empresas", headers=h, json={"cnpj": cnpj, "nome_empresa": "Empresa Nova", "categoria": "101 - Empregado - Geral", "copiar_rubricas_de": 1})
    assert ok.status_code == 201 and ok.json()["rubricas_copiadas"] == 16
    dup = client.post("/api/cadastro/empresas", headers=h, json={"cnpj": cnpj, "nome_empresa": "Repetida"})
    assert dup.status_code == 409 and "cnpj" in dup.json()["campos"]
    cat = client.post("/api/cadastro/empresas", headers=h, json={"cnpj": gerar_cnpj(778), "nome_empresa": "Z", "categoria": "999 - Inventada"})
    assert cat.status_code == 422 and "categoria" in cat.json()["campos"]
    # empresa com colaboradores ativos não pode ser inativada
    assert client.post("/api/cadastro/empresas/1/inativar", headers=h).status_code == 400


def test_convencao_sem_sobreposicao(client, h):
    base = {"sindicato": "SINDPD - Sindicato dos Trabalhadores em Processamento de Dados", "vigencia_inicio": "2027-01-01", "vigencia_fim": "2027-12-31"}
    r = client.post("/api/cadastro/convencoes", headers=h, json=base)
    assert r.status_code == 409 and r.json()["erro"] == "vigencia_sobreposta"  # coincide com a de 05/2026-04/2027
    ok = client.post("/api/cadastro/convencoes", headers=h, json={**base, "vigencia_inicio": "2027-05-01", "vigencia_fim": "2028-04-30"})
    assert ok.status_code == 201
    assert client.post("/api/cadastro/convencoes", headers=h, json={**base, "sindicato": "Outro sindicato"}).status_code == 201
    inv = client.post("/api/cadastro/convencoes", headers=h, json={**base, "vigencia_fim": "2026-12-31", "vigencia_inicio": "2027-01-01"})
    assert inv.status_code == 422 and "vigencia_fim" in inv.json()["campos"]


def test_rubrica_codigo_unico_por_empresa(client, h):
    corpo = {"id_empresa": 1, "codigo": "T99", "nome_rubrica": "Teste", "natureza": "PROVENTO", "incide_inss": True, "incide_irrf": True, "incide_fgts": False}
    assert client.post("/api/cadastro/rubricas", headers=h, json=corpo).status_code == 201
    d = client.post("/api/cadastro/rubricas", headers=h, json=corpo)
    assert d.status_code == 409 and "codigo" in d.json()["campos"]
    assert client.post("/api/cadastro/rubricas", headers=h, json={**corpo, "id_empresa": 2}).status_code == 201  # outra empresa pode
    falta = client.post("/api/cadastro/rubricas", headers=h, json={"id_empresa": 1, "codigo": "T98", "nome_rubrica": "x", "natureza": "PROVENTO"})
    assert falta.status_code == 422 and {"incide_inss", "incide_irrf", "incide_fgts"} <= set(falta.json()["campos"])


def test_beneficio_e_tabela_legal(client, h):
    assert client.post("/api/cadastro/beneficios", headers=h, json={"nome": "Gympass", "tipo": "gym", "forma_calculo": "VALOR", "valor": 99.9}).status_code == 201
    assert client.post("/api/cadastro/beneficios", headers=h, json={"nome": "X", "tipo": "x", "forma_calculo": "PERCENTUAL", "valor": 150}).status_code == 422
    r = client.post("/api/cadastro/tabelas-legais", headers=h, json={"tipo": "INSS", "vigencia_inicio": "2030-01-01", "faixa_inicial": 0, "faixa_final": 1000, "aliquota": 5})
    assert r.status_code == 201
    assert client.delete(f"/api/cadastro/tabelas-legais/{r.json()['id_tabela']}", headers=h).status_code == 200
    assert len(client.get("/api/cadastro/tabelas-legais?tipo=INSS", headers=h).json()) == 4


def test_admissao_validacoes_e_matricula(client, h, monkeypatch):
    chamadas = []
    monkeypatch.setattr(routers.colaboradores, "chamar", lambda *a, **k: (chamadas.append(a) or (True, {"login": "teste.pessoa", "senha_provisoria": "abc123", "inativado": True})))
    r = client.post("/api/cadastro/colaboradores", headers=h, json=_col(1, cpf="111.111.111-11"))
    assert r.status_code == 422 and "cpf" in r.json()["campos"]
    r = client.post("/api/cadastro/colaboradores", headers=h, json={"id_empresa": 1})
    assert r.status_code == 422 and {"cpf", "nome_completo", "salario", "data_admissao"} <= set(r.json()["campos"])
    ok = client.post("/api/cadastro/colaboradores", headers=h, json=_col(2, criar_usuario=True))
    assert ok.status_code == 201 and ok.json()["situacao"] == "ATIVO" and ok.json()["matricula"].startswith("COL-")
    assert ok.json()["usuario_criado"] and ok.json()["senha_provisoria"] == "abc123" and chamadas
    # mesmo CPF com vínculo ativo na mesma empresa
    d = client.post("/api/cadastro/colaboradores", headers=h, json=_col(2))
    assert d.status_code == 409 and d.json()["erro"] == "vinculo_ativo"
    # CPF formatado também é aceito e normalizado
    cpf = gerar_cpf(6000)
    f = f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"
    assert client.post("/api/cadastro/colaboradores", headers=h, json=_col(3, cpf=f)).json()["cpf"] == cpf


def test_demissao_com_estabilidade_e_regras(client, h, monkeypatch, sessao):
    monkeypatch.setattr(routers.colaboradores, "chamar", lambda *a, **k: (True, {"inativado": True}))
    novo = client.post("/api/cadastro/colaboradores", headers=h, json=_col(10)).json()
    cid = novo["id_colaborador"]
    # data anterior à admissão
    r = client.post(f"/api/cadastro/colaboradores/{cid}/demitir", headers=h, json={"data_demissao": "2026-10-01", "motivo_demissao": "x"})
    assert r.status_code == 400 and "data_demissao" in r.json()["campos"]
    assert client.post(f"/api/cadastro/colaboradores/{cid}/demitir", headers=h, json={"data_demissao": "2026-11-20"}).status_code == 422
    # benefício vigente + estabilidade vigente
    bv = client.post(f"/api/cadastro/colaboradores/{cid}/beneficios", headers=h, json={"id_beneficio": 1, "data_inicio": "2026-11-03"})
    assert bv.status_code == 201 and bv.json()["valor_mensal"] == 180.0  # 6% de 3000
    assert client.post(f"/api/cadastro/colaboradores/{cid}/estabilidades", headers=h, json={"tipo": "CIPA", "data_inicio": "2026-01-01", "prazo_vigencia": "2027-06-30"}).status_code == 201
    corpo = {"data_demissao": "2026-11-20", "motivo_demissao": "Sem justa causa"}
    r = client.post(f"/api/cadastro/colaboradores/{cid}/demitir", headers=h, json=corpo)
    assert r.status_code == 409 and r.json()["erro"] == "estabilidade_vigente" and "30/06/2027" in r.json()["mensagem"]
    sessao.rollback()
    sessao.expire_all()
    assert sessao.get(Colaborador, cid).situacao == "ATIVO"  # nada mudou
    r = client.post(f"/api/cadastro/colaboradores/{cid}/demitir", headers=h, json={**corpo, "confirmar_estabilidade": True})
    assert r.status_code == 200 and r.json()["situacao"] == "DESLIGADO" and r.json()["usuario_inativado"] is True
    ben = client.get(f"/api/cadastro/colaboradores/{cid}/beneficios", headers=h).json()
    assert ben[0]["data_fim"] == "2026-11-20"
    assert client.post(f"/api/cadastro/colaboradores/{cid}/demitir", headers=h, json=corpo).status_code == 400  # já desligado
    # readmissão
    r = client.post(f"/api/cadastro/colaboradores/{cid}/readmitir", headers=h, json={"data_admissao": "2026-12-01", "id_cargo": 1, "salario": 3500})
    assert r.status_code == 200 and r.json()["situacao"] == "ATIVO" and r.json()["data_demissao"] is None


def test_dependentes_pensao_beneficio_afastamento(client, h, sessao):
    cid = client.post("/api/cadastro/colaboradores", headers=h, json=_col(20)).json()["id_colaborador"]
    antes = _n_logs(sessao)
    # dependente
    assert client.post(f"/api/cadastro/colaboradores/{cid}/dependentes", headers=h, json={"nome": "Filho", "data_nascimento": "2018-01-01"}).status_code == 422
    dep = client.post(f"/api/cadastro/colaboradores/{cid}/dependentes", headers=h,
                      json={"nome": "Filho", "data_nascimento": "2018-01-01", "grau_parentesco": "Filho(a)", "dependente_irrf": True, "salario_familia": False})
    assert dep.status_code == 201
    assert client.post(f"/api/cadastro/colaboradores/{cid}/dependentes/{dep.json()['id_dependente']}/inativar", headers=h).json()["ativo"] is False
    # pensão: dados bancários obrigatórios, única por colaborador, leitura gera log
    p = {"beneficiario": "Fulana", "tipo_calculo": "PERCENTUAL", "valor": 15, "data_inicio": "2026-11-01"}
    assert client.post(f"/api/cadastro/colaboradores/{cid}/pensao", headers=h, json=p).status_code == 422
    p2 = {**p, "banco": "341", "agencia": "1", "conta": "2-3"}
    assert client.post(f"/api/cadastro/colaboradores/{cid}/pensao", headers=h, json=p2).status_code == 201
    dup = client.post(f"/api/cadastro/colaboradores/{cid}/pensao", headers=h, json=p2)
    assert dup.status_code == 409 and "no máximo uma" in dup.json()["mensagem"]
    n = _n_logs(sessao)
    assert client.get(f"/api/cadastro/colaboradores/{cid}/pensao", headers=h).json()["beneficiario"] == "Fulana"
    assert _n_logs(sessao) == n + 1
    # benefício: sobreposição
    b = {"id_beneficio": 2, "data_inicio": "2026-11-03"}
    assert client.post(f"/api/cadastro/colaboradores/{cid}/beneficios", headers=h, json=b).status_code == 201
    assert client.post(f"/api/cadastro/colaboradores/{cid}/beneficios", headers=h, json=b).status_code == 409
    assert client.post(f"/api/cadastro/colaboradores/{cid}/beneficios", headers=h, json={"id_beneficio": 2}).status_code == 422
    # afastamento: sobreposição e término antes do início
    a = {"tipo": "FERIAS", "data_inicio": "2026-12-01", "data_fim": "2026-12-10"}
    af = client.post(f"/api/cadastro/colaboradores/{cid}/afastamentos", headers=h, json=a)
    assert af.status_code == 201
    r = client.post(f"/api/cadastro/colaboradores/{cid}/afastamentos", headers=h, json={"tipo": "ATESTADO", "data_inicio": "2026-12-05", "data_fim": "2026-12-06"})
    assert r.status_code == 409 and r.json()["erro"] == "periodo_sobreposto"
    assert client.post(f"/api/cadastro/colaboradores/{cid}/afastamentos", headers=h, json={**a, "data_fim": "2026-11-01"}).status_code == 422
    assert client.post(f"/api/cadastro/colaboradores/{cid}/afastamentos", headers=h, json={"tipo": "ATESTADO", "data_inicio": "2026-12-11", "data_fim": "2026-12-12"}).status_code == 201
    # estabilidade exige término
    assert client.post(f"/api/cadastro/colaboradores/{cid}/estabilidades", headers=h, json={"tipo": "CIPA", "data_inicio": "2026-01-01"}).status_code == 422
    # todas as escritas bem-sucedidas geraram log
    assert _n_logs(sessao) == antes + 7  # dependente(2) + pensão(2: criar e consultar) + benefício + afastamentos(2)
    # colaborador não é achado por outro id
    assert client.get("/api/cadastro/colaboradores/999999", headers=h).status_code == 404
    assert client.put(f"/api/cadastro/colaboradores/{cid}/dependentes/{dep.json()['id_dependente'] + 999}", headers=h,
                      json={"nome": "x", "data_nascimento": "2018-01-01", "grau_parentesco": "x", "dependente_irrf": False, "salario_familia": False}).status_code == 404


def test_listagem_busca_e_resumo(client, h):
    r = client.get("/api/cadastro/colaboradores?busca=Marina", headers=h).json()
    assert r["total"] == 1 and r["itens"][0]["cargo"] == "Analista de Folha de Pagamento"
    assert client.get("/api/cadastro/colaboradores?situacao=DESLIGADO&id_empresa=1", headers=h).json()["total"] >= 1
    assert client.get("/api/cadastro/colaboradores?tamanho=5&pagina=2", headers=h).json()["pagina"] == 2
    res = client.get("/api/cadastro/colaboradores/resumo", headers=h).json()
    assert res["ativos"] >= 12 and "Tecnologia" in res["departamentos"]
    assert client.get("/api/cadastro/opcoes", headers=h).json()["categorias"]
