import io
import re
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from common.config import carregar_config
from common.cripto import descriptografar
from common.modelos import CertificadoDigital, Colaborador, Competencia, EventoFolha, Holerite, Integracao, LogAuditoria, RemessaBancaria, Rubrica
from conftest import fazer_login
from folha_service.main import app as app_folha
from integracao_service.main import app

BASE = "/api/integracao"
FOLHA = "/api/folha"


@pytest.fixture(scope="module")
def client(banco):
    return TestClient(app)


@pytest.fixture(scope="module")
def folha(banco):
    return TestClient(app_folha)


@pytest.fixture(scope="module")
def h(client):
    return fazer_login(client, "marina.costa", "analista123")


@pytest.fixture(scope="module")
def adm(client):
    return fazer_login(client, "admin", "admin123")


def _n(sessao, modelo, *f):
    sessao.rollback()
    return sessao.scalar(select(func.count()).select_from(modelo).where(*f))


def _abrir(folha, h, mes, evento_comissao=False, fechar=True):
    """Competência da 2ª empresa: abre, (opcional) lança comissão, calcula e fecha, tudo pela API da folha."""
    cid = folha.post(f"{FOLHA}/competencias", headers=h, json={"id_empresa": 2, "mes_ano": mes}).json()["id_competencia"]
    if evento_comissao:
        opc = folha.get(f"{FOLHA}/competencias/{cid}/opcoes", headers=h).json()
        rub = next(r["id_rubrica"] for r in opc["rubricas"] if r["codigo"] == "005")
        ano, m = mes[3:], mes[:2]
        folha.post(f"{FOLHA}/competencias/{cid}/eventos", headers=h, json={"id_colaborador": opc["colaboradores"][0]["id_colaborador"], "id_rubrica": rub,
                                                                           "data_evento": f"{ano}-{m}-10", "valor": 400, "status": "APROVADO"})
    if fechar:
        assert folha.post(f"{FOLHA}/competencias/{cid}/calcular", headers=h).status_code == 200
        assert folha.post(f"{FOLHA}/competencias/{cid}/fechar", headers=h).status_code == 200, "fechamento falhou"
    return cid


@pytest.fixture(scope="module")
def comp_a(folha, h):          # 10/2027 FECHADA, sem comissão
    return _abrir(folha, h, "10/2027")


@pytest.fixture(scope="module")
def comp_b(folha, h):          # 11/2027 FECHADA, com comissão (rubrica 005, sem conta contábil)
    return _abrir(folha, h, "11/2027", evento_comissao=True)


@pytest.fixture(scope="module")
def comp_c(folha, h):          # 12/2027 ABERTA
    return _abrir(folha, h, "12/2027", fechar=False)


def _certificado(client, adm, validade="2028-12-31", nome="certificado.pfx", conteudo=b"PFX-MOCK", senha="segredo123", tipo="A1", empresa=2):
    return client.post(f"{BASE}/certificados", headers=adm, data={"id_empresa": empresa, "tipo": tipo, "validade": validade, "senha": senha},
                       files={"arquivo": (nome, conteudo, "application/x-pkcs12")} if nome else None)


# ------------------------------------------------------------------------------------ acesso e seed
def test_perfis(client, h, adm):
    bruno = fazer_login(client, "bruno.martins", "colab123")
    assert client.get(f"{BASE}/competencias/1/status").status_code == 401
    assert client.get(f"{BASE}/competencias/1/status", headers=bruno).status_code == 403
    assert client.get(f"{BASE}/competencias/1/status", headers=adm).status_code == 403        # Transmissões é do Analista
    assert client.get(f"{BASE}/certificados", headers=h).status_code == 403                  # certificado é do Administrador
    assert client.post(f"{BASE}/competencias/1/remessa", headers=adm, json={}).status_code == 403
    assert client.get(f"{BASE}/certificado/status?id_empresa=1", headers=h).status_code == 200   # leitura liberada ao Analista


def test_seed_de_outubro(client, h, sessao):
    out = sessao.scalar(select(Competencia.id_competencia).where(Competencia.id_empresa == 1, Competencia.mes_ano == "10/2026"))
    sessao.rollback()
    st = client.get(f"{BASE}/competencias/{out}/status", headers=h).json()
    assert {k for k, v in st["integracoes"].items() if v["aceito"]} == {"ESOCIAL", "DCTFWEB", "FGTS_DIGITAL", "BANCARIO"}
    assert st["integracoes"]["CONTABIL"]["ultimo"]["status"] == "REJEITADO" and not st["integracoes"]["CONTABIL"]["aceito"]
    assert re.fullmatch(r"ESO-202610-\d{6}", st["integracoes"]["ESOCIAL"]["ultimo"]["protocolo"])
    assert st["remessa"]["padrao"] == "CNAB" and st["certificado"]["valido"] and st["certificado"]["validade"] == "2027-02-28"
    # envio duplicado bloqueado (409) e remessa única por competência (RN6)
    dup = client.post(f"{BASE}/competencias/{out}/transmitir/esocial", headers=h)
    assert dup.status_code == 409 and dup.json()["erro"] == "envio_duplicado" and "ESO-202610" in dup.json()["mensagem"]
    assert client.post(f"{BASE}/competencias/{out}/remessa", headers=h, json={"padrao": "PIX"}).status_code == 409
    nov = sessao.scalar(select(Competencia.id_competencia).where(Competencia.id_empresa == 1, Competencia.mes_ano == "11/2026"))
    sessao.rollback()
    ab = client.post(f"{BASE}/competencias/{nov}/transmitir/esocial", headers=h)
    assert ab.status_code == 400 and ab.json()["erro"] == "competencia_aberta"
    assert client.post(f"{BASE}/competencias/{nov}/financeiro", headers=h).status_code == 400
    assert client.post(f"{BASE}/competencias/{nov}/remessa", headers=h, json={}).status_code == 400


# ---------------------------------------------------------------------------------- certificado
def test_transmissao_sem_certificado_e_manutencao_do_certificado(client, h, adm, sessao, comp_a):
    r = client.post(f"{BASE}/competencias/{comp_a}/transmitir/esocial", headers=h)
    assert r.status_code == 400 and r.json()["mensagem"] == "Certificado digital ausente ou vencido." and r.json()["erro"] == "certificado_invalido"
    assert _n(sessao, Integracao, Integracao.id_competencia == comp_a) == 0               # nada gravado
    # inválidos: arquivo, vencido, senha
    assert _certificado(client, adm, nome="certificado.txt").status_code == 422
    assert _certificado(client, adm, nome=None).status_code == 422
    assert _certificado(client, adm, senha="12").status_code == 422
    venc = _certificado(client, adm, validade="2020-01-01")
    assert venc.status_code == 400 and venc.json()["erro"] == "certificado_vencido" and "campos" in venc.json()
    assert _n(sessao, CertificadoDigital, CertificadoDigital.id_empresa == 2) == 0         # inválido/vencido não é armazenado
    n_log = _n(sessao, LogAuditoria)
    ok = _certificado(client, adm)
    assert ok.status_code == 201 and ok.json()["situacao"] == "VIGENTE" and "senha_criptografada" not in ok.json()
    assert _n(sessao, LogAuditoria) == n_log + 1
    # a senha fica criptografada (Fernet) e nunca vai para o log
    cert = sessao.scalar(select(CertificadoDigital).where(CertificadoDigital.id_empresa == 2))
    assert cert.senha_criptografada != "segredo123" and descriptografar(cert.senha_criptografada) == "segredo123"
    log = sessao.scalars(select(LogAuditoria).where(LogAuditoria.funcionalidade == "Manter Certificado Digital").order_by(LogAuditoria.id_log.desc())).first()
    assert "segredo123" not in str(log.dados_novos) and log.dados_novos["senha_criptografada"] == "***"
    assert (carregar_config().storage_dir / "certificados" / cert.nome_arquivo).read_bytes() == b"PFX-MOCK"
    # substituir mantém o histórico
    novo = _certificado(client, adm, validade="2029-06-30", tipo="A3")
    assert novo.status_code == 201
    hist = client.get(f"{BASE}/certificados?id_empresa=2", headers=adm).json()
    assert [x["situacao"] for x in hist] == ["VIGENTE", "SUBSTITUIDO"] and hist[0]["validade"] == "2029-06-30"
    assert client.get(f"{BASE}/certificado/status?id_empresa=2", headers=h).json()["tipo"] == "A3"


def test_certificado_vencido_bloqueia_transmissao(client, h, adm, sessao, comp_a):
    if not client.get(f"{BASE}/certificados?id_empresa=2", headers=adm).json():
        assert _certificado(client, adm).status_code == 201
    cert = sessao.scalar(select(CertificadoDigital).where(CertificadoDigital.id_empresa == 2).order_by(CertificadoDigital.id_certificado.desc()))
    validade_original = cert.validade
    cert.validade = __import__("datetime").date(2020, 1, 1)
    sessao.commit()
    try:
        r = client.post(f"{BASE}/competencias/{comp_a}/transmitir/dctfweb", headers=h)
        assert r.status_code == 400 and r.json()["mensagem"] == "Certificado digital ausente ou vencido."
        assert client.get(f"{BASE}/certificado/status?id_empresa=2", headers=h).json()["valido"] is False
    finally:
        cert = sessao.get(CertificadoDigital, cert.id_certificado)
        cert.validade = validade_original
        sessao.commit()


# ------------------------------------------------------------------------------------ transmissões
def test_transmitir_duplicidade_falha_simulada_e_reenvio(client, h, adm, sessao, comp_a):
    if not client.get(f"{BASE}/certificados?id_empresa=2", headers=adm).json():
        assert _certificado(client, adm).status_code == 201
    n_log = _n(sessao, LogAuditoria)
    r = client.post(f"{BASE}/competencias/{comp_a}/transmitir/esocial", headers=h)
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["status"] == "ACEITO" and re.fullmatch(r"ESO-202710-\d{6}", corpo["protocolo"]) and corpo["resumo"]["trabalhadores"] == 2 and corpo["assinatura"]
    assert _n(sessao, LogAuditoria) == n_log + 1
    dup = client.post(f"{BASE}/competencias/{comp_a}/transmitir/esocial", headers=h)
    assert dup.status_code == 409 and dup.json()["erro"] == "envio_duplicado"
    assert _n(sessao, Integracao, Integracao.id_competencia == comp_a, Integracao.tipo == "ESOCIAL") == 1   # nada em duplicidade
    # DCTFWeb: falha simulada -> REJEITADO com crítica, reenvio liberado, depois ACEITO
    f = client.post(f"{BASE}/competencias/{comp_a}/transmitir/dctfweb?simular_falha=true", headers=h)
    assert f.status_code == 201 and f.json()["status"] == "REJEITADO" and f.json()["protocolo"] is None and "Crítica" in f.json()["mensagem"] and f.json()["reenvio_liberado"]
    re_ = client.post(f"{BASE}/competencias/{comp_a}/transmitir/dctfweb", headers=h)
    assert re_.status_code == 201 and re_.json()["status"] == "ACEITO"
    hist = client.get(f"{BASE}/competencias/{comp_a}/integracoes?tipo=DCTFWEB", headers=h).json()
    assert [x["status"] for x in hist] == ["ACEITO", "REJEITADO"] and hist[0]["usuario"] == "Marina Costa"
    fg = client.post(f"{BASE}/competencias/{comp_a}/transmitir/fgts", headers=h)
    assert fg.json()["resumo"]["fgts_a_recolher"] > 0 and fg.json()["protocolo"].startswith("FGT-202710-")
    assert client.post(f"{BASE}/competencias/{comp_a}/transmitir/xyz", headers=h).status_code == 400
    st = client.get(f"{BASE}/competencias/{comp_a}/status", headers=h).json()
    assert st["integracoes"]["DCTFWEB"]["tentativas"] == 2 and st["integracoes"]["ESOCIAL"]["aceito"]


# ------------------------------------------------------------------------ financeiro e contábil
def test_financeiro(client, h, sessao, comp_a):
    hs = list(sessao.scalars(select(Holerite).where(Holerite.id_competencia == comp_a)))
    sessao.rollback()
    liquido = sum((x.valor_liquido for x in hs), Decimal("0"))
    f = client.post(f"{BASE}/competencias/{comp_a}/financeiro?simular_falha=true", headers=h)
    assert f.json()["status"] == "FALHA" and f.json()["reenvio_liberado"]
    ok = client.post(f"{BASE}/competencias/{comp_a}/financeiro", headers=h)
    d = ok.json()["dados"]
    assert ok.status_code == 201 and ok.json()["status"] == "ACEITO" and Decimal(str(d["liquido_total"])) == liquido and d["total_a_pagar"] >= d["liquido_total"]
    assert client.post(f"{BASE}/competencias/{comp_a}/financeiro", headers=h).status_code == 409


def test_contabil_para_na_rubrica_sem_conta(client, h, sessao, comp_b):
    antes = _n(sessao, Integracao, Integracao.id_competencia == comp_b)
    n_log = _n(sessao, LogAuditoria)
    r = client.post(f"{BASE}/competencias/{comp_b}/contabil", headers=h)
    assert r.status_code == 400 and r.json()["erro"] == "rubricas_sem_conta" and "005" in r.json()["mensagem"]
    assert [p["codigo"] for p in r.json()["detalhes"]["pendencias"]] == ["005"]
    assert _n(sessao, Integracao, Integracao.id_competencia == comp_b) == antes            # sem gravar ACEITO (nem nada)
    assert _n(sessao, LogAuditoria) == n_log + 1                                            # a tentativa interrompida fica no log
    prev = client.get(f"{BASE}/competencias/{comp_b}/contabil/previa", headers=h).json()
    assert prev["pendencias"] and prev["totais"]["balanceado"]
    # corrige o mapeamento e a integração passa, com débitos = créditos
    rub = sessao.scalar(select(Rubrica).where(Rubrica.id_empresa == 2, Rubrica.codigo == "005"))
    rub.conta_contabil = "3.1.01.005"
    sessao.commit()
    ok = client.post(f"{BASE}/competencias/{comp_b}/contabil", headers=h)
    assert ok.status_code == 201 and ok.json()["status"] == "ACEITO" and ok.json()["totais"]["balanceado"]
    assert Decimal(str(ok.json()["totais"]["debitos"])) == Decimal(str(ok.json()["totais"]["creditos"]))
    assert any(l["conta"] == "3.1.01.005" and l["tipo"] == "D" for l in ok.json()["lancamentos"])
    assert client.post(f"{BASE}/competencias/{comp_b}/contabil", headers=h).status_code == 409


def test_contabil_sem_pendencia_e_falha_simulada(client, h, comp_a):
    f = client.post(f"{BASE}/competencias/{comp_a}/contabil?simular_falha=true", headers=h)
    assert f.status_code == 201 and f.json()["status"] == "FALHA"
    ok = client.post(f"{BASE}/competencias/{comp_a}/contabil", headers=h)
    assert ok.json()["status"] == "ACEITO" and ok.json()["totais"]["balanceado"]


# --------------------------------------------------------------------------------------- remessa
def test_remessa_lista_quem_esta_sem_banco_e_exclui(client, h, sessao, comp_a):
    sonia = sessao.scalar(select(Colaborador).where(Colaborador.nome_completo == "Sônia Martins"))
    backup = (sonia.banco, sonia.agencia, sonia.conta, sonia.chave_pix)
    sonia.banco = sonia.agencia = sonia.conta = sonia.chave_pix = None
    sessao.commit()
    try:
        info = client.get(f"{BASE}/competencias/{comp_a}/remessa", headers=h).json()
        assert [x["nome"] for x in info["sem_dados_bancarios"]["CNAB"]] == ["Sônia Martins"] and info["remessa"] is None
        r = client.post(f"{BASE}/competencias/{comp_a}/remessa", headers=h, json={"padrao": "CNAB"})
        assert r.status_code == 409 and r.json()["erro"] == "sem_dados_bancarios" and r.json()["detalhes"]["colaboradores"][0]["nome"] == "Sônia Martins"
        assert _n(sessao, RemessaBancaria, RemessaBancaria.id_competencia == comp_a) == 0
        # falha simulada não cria remessa e libera nova geração
        f = client.post(f"{BASE}/competencias/{comp_a}/remessa?simular_falha=true", headers=h, json={"padrao": "CNAB", "excluir_sem_dados": True})
        assert f.json()["status"] == "FALHA" and f.json()["remessa"] is None
        assert _n(sessao, RemessaBancaria, RemessaBancaria.id_competencia == comp_a) == 0
        ok = client.post(f"{BASE}/competencias/{comp_a}/remessa", headers=h, json={"padrao": "CNAB", "excluir_sem_dados": True})
        assert ok.status_code == 201 and ok.json()["status"] == "ACEITO" and ok.json()["pagamentos"] == 1 and ok.json()["excluidos"][0]["nome"] == "Sônia Martins"
        assert "Sônia Martins" in ok.json()["mensagem"]
        # uma remessa por competência
        assert client.post(f"{BASE}/competencias/{comp_a}/remessa", headers=h, json={"padrao": "PIX", "excluir_sem_dados": True}).status_code == 409
        # arquivo: cabeçalho, 1 detalhe e trailer com o total em centavos
        arq = client.get(f"{BASE}/competencias/{comp_a}/remessa/arquivo", headers=h)
        linhas = arq.content.decode().split("\r\n")[:-1]
        assert arq.status_code == 200 and len(linhas) == 3 and linhas[0][0] == "0" and linhas[1][0] == "1" and linhas[2][0] == "9"
        total = Decimal(str(ok.json()["remessa"]["valor_total"]))
        assert int(linhas[2][6:21]) == int(total * 100) and "TIAGO PIRES" in linhas[1] and "SONIA" not in linhas[1]
        assert int(linhas[1][-13:]) == int(total * 100)
    finally:
        sonia = sessao.scalar(select(Colaborador).where(Colaborador.nome_completo == "Sônia Martins"))
        sonia.banco, sonia.agencia, sonia.conta, sonia.chave_pix = backup
        sessao.commit()


def test_remessa_pix_sem_chave(client, h, sessao, comp_b):
    tiago = sessao.scalar(select(Colaborador).where(Colaborador.nome_completo == "Tiago Pires"))
    chave = tiago.chave_pix
    tiago.chave_pix = None
    sessao.commit()
    try:
        r = client.post(f"{BASE}/competencias/{comp_b}/remessa", headers=h, json={"padrao": "PIX"})
        assert r.status_code == 409 and r.json()["detalhes"]["padrao"] == "PIX" and r.json()["detalhes"]["colaboradores"][0]["nome"] == "Tiago Pires"
    finally:
        sessao.get(Colaborador, tiago.id_colaborador).chave_pix = chave
        sessao.commit()
    ok = client.post(f"{BASE}/competencias/{comp_b}/remessa", headers=h, json={"padrao": "PIX"})
    assert ok.status_code == 201 and ok.json()["pagamentos"] == 2 and ok.json()["remessa"]["padrao"] == "PIX"
    assert client.post(f"{BASE}/competencias/{comp_b}/remessa", headers=h, json={"padrao": "XYZ"}).status_code == 422


# ------------------------------------------------------------------------------------------ ponto
def _csv(linhas, nome="ponto.csv"):
    return {"arquivo": (nome, ("\n".join(linhas) + "\n").encode(), "text/csv")}


def test_ponto_csv_dedup_e_inconsistencias(client, h, folha, sessao, comp_c):
    assert folha.post(f"{FOLHA}/competencias/{comp_c}/calcular", headers=h).status_code == 200
    linhas = ["matricula_ou_cpf;data;he50;he100;faltas;adicional_noturno",
              "PQ-001;2027-12-10;2;0;0;0",             # por matrícula: HE 50% = 1 evento
              "PQ-002;10/12/2027;1,5;3;0;0",            # data dd/mm/aaaa + decimal com vírgula: 2 eventos (HE 50% e 100%)
              "00000000191;2027-12-11;0;0;1;0",         # por CPF inexistente
              "PQ-999;2027-12-11;1;0;0;0",              # matrícula inexistente
              "PQ-001;2028-01-05;1;0;0;0",              # fora da competência
              "PQ-001;2027-12-12;abc;0;0;0"]            # valor inválido
    r = client.post(f"{BASE}/competencias/{comp_c}/ponto/csv", headers=h, files=_csv(linhas))
    assert r.status_code == 201, r.text
    res = r.json()["resumo"]
    assert r.json()["status"] == "ACEITO" and res["eventos_criados"] == 3 and res["linhas_lidas"] == 6 and res["duplicados_ignorados"] == 0
    msgs = " | ".join(i["mensagem"] for i in res["inconsistencias"])
    assert "não encontrado" in msgs and "fora da competência" in msgs and "Valor inválido" in msgs and len(res["inconsistencias"]) == 4
    evs = list(sessao.scalars(select(EventoFolha).where(EventoFolha.id_competencia == comp_c, EventoFolha.origem == "PONTO")))
    sessao.rollback()
    assert len(evs) == 3 and all(e.status == "PENDENTE" for e in evs)
    # reimportar o mesmo arquivo NÃO duplica eventos
    r2 = client.post(f"{BASE}/competencias/{comp_c}/ponto/csv", headers=h, files=_csv(linhas)).json()["resumo"]
    assert r2["eventos_criados"] == 0 and r2["duplicados_ignorados"] == 3
    assert _n(sessao, EventoFolha, EventoFolha.id_competencia == comp_c, EventoFolha.origem == "PONTO") == 3
    # importar ponto depois do cálculo exige recalcular (validação da folha)
    v = folha.get(f"{FOLHA}/competencias/{comp_c}/validacao", headers=h).json()
    assert "RECALCULAR" in {i["tipo"] for i in v["itens"]} and "EVENTO_PENDENTE" in {i["tipo"] for i in v["itens"]}


def test_ponto_arquivo_invalido_falha_simulada_e_buscar(client, h, folha, sessao, comp_c):
    assert client.post(f"{BASE}/competencias/{comp_c}/ponto/csv", headers=h).status_code == 422
    assert client.post(f"{BASE}/competencias/{comp_c}/ponto/csv", headers=h, files=_csv(["a"], nome="ponto.exe")).status_code == 422
    assert client.post(f"{BASE}/competencias/{comp_c}/ponto/csv", headers=h, files={"arquivo": ("vazio.csv", b"", "text/csv")}).status_code == 422
    # sistema de ponto indisponível: FALHA, nada importado, e NÃO conta como alteração de eventos
    eventos = _n(sessao, EventoFolha, EventoFolha.id_competencia == comp_c)
    folha.post(f"{FOLHA}/competencias/{comp_c}/calcular", headers=h)                      # zera o "precisa recalcular"
    f = client.post(f"{BASE}/competencias/{comp_c}/ponto/buscar?simular_falha=true", headers=h)
    assert f.status_code == 201 and f.json()["status"] == "FALHA" and "indisponível" in f.json()["mensagem"] and f.json()["resumo"] is None
    assert _n(sessao, EventoFolha, EventoFolha.id_competencia == comp_c) == eventos
    v = folha.get(f"{FOLHA}/competencias/{comp_c}/validacao", headers=h).json()
    assert "RECALCULAR" not in {i["tipo"] for i in v["itens"]}
    # "buscar do sistema de ponto": dados mockados determinísticos
    b1 = client.post(f"{BASE}/competencias/{comp_c}/ponto/buscar", headers=h).json()
    assert b1["status"] == "ACEITO" and b1["resumo"]["eventos_criados"] > 0 and re.fullmatch(r"PTO-202712-\d{6}", b1["protocolo"])
    b2 = client.post(f"{BASE}/competencias/{comp_c}/ponto/buscar", headers=h).json()
    assert b2["resumo"]["eventos_criados"] == 0 and b2["resumo"]["duplicados_ignorados"] >= b1["resumo"]["eventos_criados"]


def test_ponto_so_em_competencia_aberta(client, h, comp_a):
    r = client.post(f"{BASE}/competencias/{comp_a}/ponto/buscar", headers=h)
    assert r.status_code == 400 and r.json()["erro"] == "competencia_fechada"
    assert client.post(f"{BASE}/competencias/{comp_a}/ponto/csv", headers=h, files=_csv(["PQ-001;2027-10-10;1;0;0;0"])).status_code == 400
