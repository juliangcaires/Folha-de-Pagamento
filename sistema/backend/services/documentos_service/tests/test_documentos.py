import csv
import io
import json
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy import func, select

from common.modelos import Colaborador, Competencia, GuiaRecolhimento, Holerite, LogAuditoria, Relatorio
from conftest import fazer_login
from documentos_service.main import app

BASE = "/api/documentos"


@pytest.fixture(scope="module")
def client(banco):
    return TestClient(app)


@pytest.fixture(scope="module")
def h(client):
    return fazer_login(client, "marina.costa", "analista123")


def _comp(sessao, mes, empresa=1):
    sessao.rollback()
    return sessao.scalar(select(Competencia).where(Competencia.id_empresa == empresa, Competencia.mes_ano == mes))


def _texto(pdf: bytes) -> str:
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)


def _br(v) -> str:
    return f"{Decimal(str(v)):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def test_permissoes(client):
    assert client.get(f"{BASE}/guias?id_competencia=1").status_code == 401
    for login, senha in (("bruno.martins", "colab123"), ("admin", "admin123")):
        hh = fazer_login(client, login, senha)
        assert client.get(f"{BASE}/guias?id_competencia=1", headers=hh).status_code == 403
        assert client.get(f"{BASE}/relatorios/tipos", headers=hh).status_code == 403


# ------------------------------------------------------------------------------------ guias
def test_guias_do_seed_batem_com_a_soma_dos_holerites(client, h, sessao):
    out = _comp(sessao, "10/2026")
    hs = list(sessao.scalars(select(Holerite).where(Holerite.id_competencia == out.id_competencia)))
    soma = lambda a: sum((Decimal(getattr(x, a)) for x in hs), Decimal("0"))  # noqa: E731
    esperado = {"INSS": (soma("valor_inss") + soma("base_inss") * Decimal("0.20")).quantize(Decimal("0.01"), rounding="ROUND_HALF_UP"),
                "FGTS": soma("valor_fgts"), "IRRF": soma("valor_irrf")}
    guias = {g["tipo"]: g for g in client.get(f"{BASE}/guias?id_competencia={out.id_competencia}", headers=h).json()}
    assert set(guias) == {"INSS", "FGTS", "IRRF"}
    for tipo, valor in esperado.items():
        assert Decimal(str(guias[tipo]["valor"])) == valor, tipo               # guia = Σ holerites
        assert guias[tipo]["vencimento"] == "2026-11-20"                       # dia 20 do mês seguinte
    pdf = client.get(f"{BASE}/guias/{guias['INSS']['id_guia']}/pdf", headers=h)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    texto = _texto(pdf.content)
    assert f"R$ {_br(esperado['INSS'])}" in texto and "20/11/2026" in texto and "INSS patronal" in texto


def test_gerar_guia_regras(client, h, sessao):
    nov = _comp(sessao, "11/2026")
    r = client.post(f"{BASE}/guias", headers=h, json={"id_competencia": nov.id_competencia, "tipo": "INSS"})
    assert r.status_code == 400 and "folha fechada" in r.json()["mensagem"]               # competência aberta
    out = _comp(sessao, "10/2026").id_competencia
    dup = client.post(f"{BASE}/guias", headers=h, json={"id_competencia": out, "tipo": "FGTS"})
    assert dup.status_code == 409 and "já foi gerada" in dup.json()["mensagem"]
    assert client.post(f"{BASE}/guias", headers=h, json={"id_competencia": out, "tipo": "XYZ"}).status_code == 400
    assert client.post(f"{BASE}/guias", headers=h, json={"id_competencia": 99999, "tipo": "INSS"}).status_code == 404


def test_gerar_guias_depois_de_fechar_e_com_log(client, h, sessao):
    """Fecha uma competência da 2ª empresa pela API da folha e gera as 3 guias."""
    from folha_service.main import app as app_folha
    folha = TestClient(app_folha)
    comp = folha.post("/api/folha/competencias", headers=h, json={"id_empresa": 2, "mes_ano": "08/2027"}).json()
    cid = comp["id_competencia"]
    assert folha.post(f"/api/folha/competencias/{cid}/calcular", headers=h).status_code == 200
    # sem fechar a guia é recusada; depois de fechar, é gerada com os valores dos holerites
    assert client.post(f"{BASE}/guias", headers=h, json={"id_competencia": cid, "tipo": "INSS"}).status_code == 400
    f = folha.post(f"/api/folha/competencias/{cid}/fechar", headers=h)
    assert f.status_code == 200, f.text
    sessao.rollback()
    n = sessao.scalar(select(func.count()).select_from(LogAuditoria))
    for tipo in ("INSS", "FGTS", "IRRF"):
        g = client.post(f"{BASE}/guias", headers=h, json={"id_competencia": cid, "tipo": tipo})
        assert g.status_code == 201 and g.json()["vencimento"] == "2027-09-20"          # agosto: vence em setembro
    sessao.rollback()
    assert sessao.scalar(select(func.count()).select_from(LogAuditoria)) == n + 3
    hs = list(sessao.scalars(select(Holerite).where(Holerite.id_competencia == cid)))
    fgts = next(x for x in client.get(f"{BASE}/guias?id_competencia={cid}", headers=h).json() if x["tipo"] == "FGTS")
    assert Decimal(str(fgts["valor"])) == sum((x.valor_fgts for x in hs), Decimal("0"))


# --------------------------------------------------------------------------------- relatórios
@pytest.mark.parametrize("tipo", ["RESUMO_FOLHA", "TOTAIS_RUBRICA", "LIQUIDO_COLABORADOR", "ENCARGOS", "TOTAIS_CARGO"])
def test_cinco_relatorios_e_historico(client, h, sessao, tipo):
    out = _comp(sessao, "10/2026").id_competencia
    n = sessao.scalar(select(func.count()).select_from(Relatorio))
    r = client.post(f"{BASE}/relatorios", headers=h, json={"id_competencia": out, "tipo": tipo})
    assert r.status_code == 201, r.text
    ds = r.json()
    assert ds["vazio"] is False and ds["linhas"] and ds["colunas"] and ds["id_relatorio"]
    sessao.rollback()
    assert sessao.scalar(select(func.count()).select_from(Relatorio)) == n + 1             # cada geração grava uma linha
    hs = list(sessao.scalars(select(Holerite).where(Holerite.id_competencia == out)))
    liquido = sum((x.valor_liquido for x in hs), Decimal("0"))
    if tipo == "RESUMO_FOLHA":
        v = {l["indicador"]: l["valor"] for l in ds["linhas"]}
        assert v["Colaboradores na folha"] == 12 and Decimal(str(v["Valor líquido"])) == liquido
        assert Decimal(str(v["Total de proventos"])) - Decimal(str(v["Total de descontos"])) == liquido
    if tipo == "LIQUIDO_COLABORADOR":
        assert len(ds["linhas"]) == 12 and Decimal(str(ds["totais"]["liquido"])) == liquido
    if tipo == "ENCARGOS":
        assert Decimal(str(ds["totais"]["fgts"])) == sum((x.valor_fgts for x in hs), Decimal("0"))
    if tipo == "TOTAIS_RUBRICA":
        assert Decimal(str(ds["totais"]["proventos"])) - Decimal(str(ds["totais"]["descontos"])) == liquido
    if tipo == "TOTAIS_CARGO":
        assert ds["totais"]["colaboradores"] == 12
    hist = client.get(f"{BASE}/relatorios?id_competencia={out}", headers=h).json()
    assert hist[0]["id_relatorio"] == ds["id_relatorio"] and hist[0]["tipo"] == tipo


def test_relatorio_filtros_vazio_e_competencia_nao_calculada(client, h, sessao):
    out = _comp(sessao, "10/2026").id_competencia
    vazio = client.post(f"{BASE}/relatorios", headers=h, json={"id_competencia": out, "tipo": "LIQUIDO_COLABORADOR", "departamento": "Departamento Inexistente"})
    assert vazio.status_code == 201 and vazio.json()["vazio"] is True and "Nenhum dado" in vazio.json()["mensagem"] and vazio.json()["id_relatorio"] is None
    filtrado = client.post(f"{BASE}/relatorios", headers=h, json={"id_competencia": out, "tipo": "LIQUIDO_COLABORADOR", "departamento": "Tecnologia"}).json()
    assert 0 < len(filtrado["linhas"]) < 12
    from folha_service.main import app as app_folha
    sem = TestClient(app_folha).post("/api/folha/competencias", headers=h, json={"id_empresa": 2, "mes_ano": "09/2027"}).json()["id_competencia"]  # aberta, sem cálculo
    r = client.post(f"{BASE}/relatorios", headers=h, json={"id_competencia": sem, "tipo": "RESUMO_FOLHA"})
    assert r.status_code == 400 and "calculadas" in r.json()["mensagem"]
    assert client.post(f"{BASE}/relatorios", headers=h, json={"id_competencia": out, "tipo": "NAO_EXISTE"}).status_code == 400


def test_exportar_nos_quatro_formatos(client, h, sessao):
    out = _comp(sessao, "10/2026").id_competencia
    rel = client.post(f"{BASE}/relatorios", headers=h, json={"id_competencia": out, "tipo": "LIQUIDO_COLABORADOR"}).json()
    rid, linhas = rel["id_relatorio"], rel["linhas"]
    total = Decimal(str(rel["totais"]["liquido"]))
    # XLSX: abre com o openpyxl, cabeçalho e valores numéricos
    x = client.get(f"{BASE}/relatorios/{rid}/exportar?formato=XLSX", headers=h)
    assert x.status_code == 200 and "spreadsheetml" in x.headers["content-type"] and x.headers["content-disposition"].endswith('.xlsx"')
    ws = load_workbook(io.BytesIO(x.content)).active
    assert ws["A1"].value == "Líquido por colaborador" and [c.value for c in ws[4]][:3] == ["Colaborador", "Matrícula", "Cargo"]
    assert isinstance(ws["F5"].value, float) and len([r for r in ws.iter_rows(min_row=5, values_only=True) if r[0] and r[5] is not None]) >= 12
    # CSV: separador ; e decimal com vírgula
    c = client.get(f"{BASE}/relatorios/{rid}/exportar?formato=csv", headers=h)
    assert c.status_code == 200 and c.content.startswith(b"\xef\xbb\xbf")
    linhas_csv = list(csv.reader(io.StringIO(c.content.decode("utf-8-sig")), delimiter=";"))
    assert linhas_csv[1] == ["Colaborador", "Matrícula", "Cargo", "Proventos", "Descontos", "Líquido"]
    assert len(linhas_csv[2:14]) == 12 and "," in linhas_csv[2][5]
    # JSON
    j = client.get(f"{BASE}/relatorios/{rid}/exportar?formato=JSON", headers=h)
    dados = json.loads(j.content)
    assert dados["competencia"] == "10/2026" and len(dados["linhas"]) == len(linhas) and Decimal(str(dados["totais"]["liquido"])) == total
    # PDF
    p = client.get(f"{BASE}/relatorios/{rid}/exportar?formato=PDF", headers=h)
    texto = _texto(p.content)
    assert p.content.startswith(b"%PDF") and "Líquido por colaborador" in texto and _br(total) in texto
    # formato não suportado
    bad = client.get(f"{BASE}/relatorios/{rid}/exportar?formato=DOCX", headers=h)
    assert bad.status_code == 422 and "PDF, XLSX, CSV ou JSON" in bad.json()["mensagem"]
    sessao.rollback()
    assert sessao.get(Relatorio, rid).formato_exportacao == "PDF"                          # última exportação registrada


@pytest.mark.parametrize("tipo", ["RESUMO_FOLHA", "TOTAIS_RUBRICA", "LIQUIDO_COLABORADOR", "ENCARGOS", "TOTAIS_CARGO"])
@pytest.mark.parametrize("formato", ["PDF", "XLSX", "CSV", "JSON"])
def test_todos_os_relatorios_exportam_em_todos_os_formatos(client, h, sessao, tipo, formato):
    """Regressão: o Resumo da folha (linhas com _tipo próprio) dava 500 ao exportar em XLSX, CSV e PDF."""
    out = _comp(sessao, "10/2026").id_competencia
    rid = client.post(f"{BASE}/relatorios", headers=h, json={"id_competencia": out, "tipo": tipo}).json()["id_relatorio"]
    r = client.get(f"{BASE}/relatorios/{rid}/exportar?formato={formato}", headers=h)
    assert r.status_code == 200, r.text


def test_resumo_da_folha_em_xlsx_mantem_o_nome_do_indicador(client, h, sessao):
    out = _comp(sessao, "10/2026").id_competencia
    rid = client.post(f"{BASE}/relatorios", headers=h, json={"id_competencia": out, "tipo": "RESUMO_FOLHA"}).json()["id_relatorio"]
    ws = load_workbook(io.BytesIO(client.get(f"{BASE}/relatorios/{rid}/exportar?formato=XLSX", headers=h).content)).active
    linhas = {r[0]: r[1] for r in ws.iter_rows(min_row=5, values_only=True) if r[0]}
    assert linhas["Colaboradores na folha"] == 12 and isinstance(linhas["Valor líquido"], float)


# ----------------------------------------------------------------------------- documentos legais
def _col(sessao, nome):
    sessao.rollback()
    return sessao.scalar(select(Colaborador).where(Colaborador.nome_completo == nome))


def test_recibo_de_ferias(client, h, sessao):
    out = _comp(sessao, "10/2026").id_competencia
    bea = _col(sessao, "Beatriz Lima")
    r = client.get(f"{BASE}/competencias/{out}/recibo-ferias/{bea.id_colaborador}/pdf", headers=h)
    assert r.status_code == 200
    t = _texto(r.content)
    # Beatriz: 2.200 -> 10 dias de férias = 2.200 ÷ 30 × 10 = 733,33; 1/3 = 244,44
    assert "Recibo de férias" in t and "733,33" in t and "244,44" in t and "05/10/2026 a 14/10/2026" in t
    ana = _col(sessao, "Ana Souza")
    sem = client.get(f"{BASE}/competencias/{out}/recibo-ferias/{ana.id_colaborador}/pdf", headers=h)
    assert sem.status_code == 404 and "Não há férias" in sem.json()["mensagem"]
    nov = _comp(sessao, "11/2026").id_competencia
    assert client.get(f"{BASE}/competencias/{nov}/recibo-ferias/{bea.id_colaborador}/pdf", headers=h).status_code in (400, 404)


def test_termo_de_rescisao_e_informe(client, h, sessao):
    rafael, ana = _col(sessao, "Rafael Souza"), _col(sessao, "Ana Souza")
    r = client.get(f"{BASE}/colaboradores/{rafael.id_colaborador}/trct/pdf", headers=h)
    assert r.status_code == 200
    t = _texto(r.content)
    assert "Termo de rescisão" in t and "Saldo de salário" in t and "15/10/2026" in t and "Pedido de demissão" in t and "1.600,00" in t   # 15 dias de 3.200
    e = client.get(f"{BASE}/colaboradores/{ana.id_colaborador}/trct/pdf", headers=h)
    assert e.status_code == 400 and "DESLIGADO" in e.json()["mensagem"]
    inf = client.get(f"{BASE}/colaboradores/{ana.id_colaborador}/informe-rendimentos/pdf?ano=2026", headers=h)
    ti = _texto(inf.content)
    assert inf.status_code == 200 and "ano-calendário 2026" in ti and "10/2026" in ti and "TOTAL DO ANO" in ti
    assert client.get(f"{BASE}/colaboradores/{ana.id_colaborador}/informe-rendimentos/pdf?ano=2019", headers=h).status_code == 404
    assert client.get(f"{BASE}/colaboradores/{ana.id_colaborador}/informe-rendimentos/pdf?ano=1800", headers=h).status_code == 400
