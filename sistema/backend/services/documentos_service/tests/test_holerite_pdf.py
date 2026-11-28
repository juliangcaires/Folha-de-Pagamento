import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from common.modelos import Colaborador, Competencia, LogAuditoria
from conftest import fazer_login
from documentos_service.main import app

BASE = "/api/documentos"


@pytest.fixture(scope="module")
def client(banco):
    return TestClient(app)


def _comp(sessao, mes):
    sessao.rollback()
    return sessao.scalar(select(Competencia).where(Competencia.id_empresa == 1, Competencia.mes_ano == mes)).id_competencia


def test_colaborador_baixa_o_proprio_holerite_fechado(client, sessao):
    h = fazer_login(client, "bruno.martins", "colab123")
    out = _comp(sessao, "10/2026")
    r = client.get(f"{BASE}/meu-holerite/{out}/pdf", headers=h)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content.startswith(b"%PDF") and len(r.content) > 1500
    assert "holerite_10-2026" in r.headers["content-disposition"]
    # competência aberta e inexistente: mesma mensagem
    for id_ in (_comp(sessao, "11/2026"), 9999):
        e = client.get(f"{BASE}/meu-holerite/{id_}/pdf", headers=h)
        assert e.status_code == 404 and e.json()["mensagem"] == "Não há holerite disponível para esta competência."
    assert client.get(f"{BASE}/meu-holerite/{out}/pdf").status_code == 401


def test_pdf_do_colaborador_traz_os_valores_do_holerite(client, sessao):
    """Abre o PDF gerado e confere o conteúdo contra o banco."""
    import io

    from pypdf import PdfReader

    h = fazer_login(client, "ana.souza", "colab123")
    out = _comp(sessao, "10/2026")
    pdf = client.get(f"{BASE}/meu-holerite/{out}/pdf", headers=h).content
    texto = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)
    assert "NEXO TECNOLOGIA LTDA" in texto and "Ana Souza" in texto and "Salário base" in texto and "Competência 10/2026" in texto
    lista = TestClient(__import__("folha_service.main", fromlist=["app"]).app).get("/api/folha/meus-holerites", headers=h).json()
    liquido = next(x["valor_liquido"] for x in lista if x["mes_ano"] == "10/2026")
    br = f"{liquido:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    assert f"R$ {br}" in texto


def test_analista_emite_holerite_so_de_competencia_fechada_e_gera_log(client, sessao):
    h = fazer_login(client, "marina.costa", "analista123")
    out, nov = _comp(sessao, "10/2026"), _comp(sessao, "11/2026")
    bruno = sessao.scalar(select(Colaborador.id_colaborador).where(Colaborador.nome_completo == "Bruno Martins"))
    sessao.rollback()
    n = sessao.scalar(select(func.count()).select_from(LogAuditoria))
    r = client.get(f"{BASE}/competencias/{out}/holerites/{bruno}/pdf", headers=h)
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    sessao.rollback()
    assert sessao.scalar(select(func.count()).select_from(LogAuditoria)) == n + 1
    # competência aberta: bloqueada (e sem holerite calculado dá 404; calculamos antes)
    from folha_service.main import app as app_folha
    TestClient(app_folha).post(f"/api/folha/competencias/{nov}/calcular", headers=h)
    e = client.get(f"{BASE}/competencias/{nov}/holerites/{bruno}/pdf", headers=h)
    assert e.status_code == 400 and "folha fechada" in e.json()["mensagem"]
    # colaborador não usa a rota do analista
    assert client.get(f"{BASE}/competencias/{out}/holerites/{bruno}/pdf", headers=fazer_login(client, "bruno.martins", "colab123")).status_code == 403
