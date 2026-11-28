from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from common.config import carregar_config
from common.modelos import Afastamento, Colaborador, LogAuditoria, SolicitacaoAutoatendimento as S
from conftest import fazer_login
from portal_service.main import app

BASE = "/api/portal"
PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


@pytest.fixture(scope="module")
def client(banco):
    return TestClient(app)


@pytest.fixture(scope="module")
def bruno(client):
    return fazer_login(client, "bruno.martins", "colab123")


@pytest.fixture(scope="module")
def ana(client):
    return fazer_login(client, "ana.souza", "colab123")


@pytest.fixture(scope="module")
def marina(client):
    return fazer_login(client, "marina.costa", "analista123")


def _n(sessao, modelo, *f):
    sessao.rollback()
    return sessao.scalar(select(func.count()).select_from(modelo).where(*f))


def _futuro(dias_a_frente: int) -> str:
    return (date.today() + timedelta(days=dias_a_frente)).isoformat()


# ---------------------------------------------------------------------------- acesso
def test_somente_colaborador_vinculado_acessa_o_portal(client, bruno):
    assert client.get(f"{BASE}/meus-dados").status_code == 401
    r = client.get(f"{BASE}/meus-dados", headers=bruno)
    assert r.status_code == 200 and r.json()["nome_completo"] == "Bruno Martins" and r.json()["matricula"] == "COL-0021"
    # o analista também tem colaborador vinculado (herança do perfil): enxerga o PRÓPRIO portal
    marina = fazer_login(client, "marina.costa", "analista123")
    assert client.get(f"{BASE}/meus-dados", headers=marina).json()["nome_completo"] == "Marina Costa"


def test_resumo_do_portal(client, ana):
    r = client.get(f"{BASE}/resumo", headers=ana).json()
    assert r["colaborador"]["primeiro_nome"] == "Ana" and r["ultimo_holerite"]["mes_ano"] == "10/2026"
    assert r["ferias"]["direito"] and r["ferias"]["saldo_dias"] == 10          # 30 − 20 dias da solicitação pendente do seed
    assert r["ferias"]["periodo"]["inicio"] == "2024-03-04" and len(r["solicitacoes_recentes"]) == 1


# ---------------------------------------------------------------------------- férias
def test_ferias_periodo_invalido_e_valido(client, bruno, sessao):
    saldo = client.get(f"{BASE}/minhas-ferias", headers=bruno).json()["saldo"]
    assert saldo["direito"] and saldo["saldo_dias"] == 30
    casos = [({"data_inicio": _futuro(30), "data_fim": _futuro(20)}, 400, "anterior"),
             ({"data_inicio": "2026-01-10", "data_fim": "2026-01-25"}, 400, "futura"),
             ({"data_inicio": _futuro(30), "data_fim": _futuro(32)}, 400, "mínimo 5"),
             ({"data_inicio": _futuro(30), "data_fim": _futuro(80)}, 400, "30 dias"),
             ({"data_inicio": _futuro(30), "data_fim": _futuro(54), "abono_pecuniario": True}, 400, "Saldo insuficiente")]
    for corpo, status, trecho in casos:
        r = client.post(f"{BASE}/minhas-ferias", headers=bruno, json=corpo)
        assert r.status_code == status and trecho in r.json()["mensagem"], (corpo, r.text)
        assert r.json()["campos"]
    assert client.post(f"{BASE}/minhas-ferias", headers=bruno, json={"data_inicio": "x"}).status_code == 422
    n = _n(sessao, LogAuditoria)
    ok = client.post(f"{BASE}/minhas-ferias", headers=bruno, json={"data_inicio": _futuro(40), "data_fim": _futuro(53), "abono_pecuniario": False})
    assert ok.status_code == 201 and ok.json()["status"] == "PENDENTE" and ok.json()["dias"] == 14
    assert _n(sessao, LogAuditoria) == n + 1                      # só o pedido válido gera log
    # o pedido pendente reserva saldo e bloqueia períodos coincidentes
    assert client.get(f"{BASE}/minhas-ferias", headers=bruno).json()["saldo"]["saldo_dias"] == 16
    dup = client.post(f"{BASE}/minhas-ferias", headers=bruno, json={"data_inicio": _futuro(45), "data_fim": _futuro(60)})
    assert dup.status_code == 400 and "coincide" in dup.json()["mensagem"]


def test_sem_direito_a_ferias_antes_de_12_meses(client, sessao):
    from common.auth import gerar_hash
    from common.modelos import Usuario
    from common.validadores import gerar_cpf

    c = Colaborador(id_empresa=1, id_cargo=1, id_cct=2, cpf=gerar_cpf(8800), nome_completo="Novato Teste", data_admissao=date(2026, 5, 12), salario=2000)
    sessao.add(c)
    sessao.flush()
    sessao.add(Usuario(id_colaborador=c.id_colaborador, login="novato.teste", nome_usuario="Novato Teste", senha=gerar_hash("colab123"), perfil_acesso="COLABORADOR"))
    sessao.commit()
    h = fazer_login(client, "novato.teste", "colab123")
    saldo = client.get(f"{BASE}/minhas-ferias", headers=h).json()["saldo"]
    assert saldo["direito"] is False and "12 meses" in saldo["motivo"] and saldo["saldo_dias"] == 0
    r = client.post(f"{BASE}/minhas-ferias", headers=h, json={"data_inicio": _futuro(30), "data_fim": _futuro(44)})
    assert r.status_code == 400 and "12 meses" in r.json()["mensagem"]


# ---------------------------------------------------------------------------- atestado
def _enviar(client, h, nome="atestado.pdf", conteudo=PDF, inicio="2026-11-18", fim="2026-11-19", tipo="application/pdf", **extra):
    arquivos = {"arquivo": (nome, conteudo, tipo)} if nome else None
    return client.post(f"{BASE}/meus-atestados", headers=h, data={"data_inicio": inicio, "data_fim": fim, **extra}, files=arquivos)


def test_atestado_arquivo_invalido_e_valido(client, bruno, sessao):
    n = _n(sessao, S)
    ruins = [(dict(nome="virus.exe", conteudo=b"MZ...", tipo="application/octet-stream"), "Formato"),
             (dict(nome="grande.pdf", conteudo=b"%PDF" + b"0" * (5 * 1024 * 1024 + 10)), "5 MB"),
             (dict(nome="falso.pdf", conteudo=b"isto nao e um pdf"), "não corresponde"),
             (dict(nome=None), "obrigatório")]
    for kw, trecho in ruins:
        r = _enviar(client, bruno, **kw)
        assert r.status_code == 422 and trecho in r.json()["mensagem"] and "arquivo" in r.json()["campos"], (kw, r.text)
    assert _enviar(client, bruno, inicio="2026-11-20", fim="2026-11-19").status_code == 422
    assert client.post(f"{BASE}/meus-atestados", headers=bruno, files={"arquivo": ("a.pdf", PDF, "application/pdf")}).status_code == 422  # sem período
    assert _n(sessao, S) == n                                    # nada foi gravado
    ok = _enviar(client, bruno, observacao="Consulta de rotina")
    assert ok.status_code == 201 and ok.json()["status"] == "PENDENTE" and ok.json()["tem_anexo"] and ok.json()["dias"] == 2
    assert (carregar_config().storage_dir / ok.json()["arquivo"]).read_bytes() == PDF
    png = _enviar(client, bruno, nome="foto.png", conteudo=b"\x89PNG\r\n\x1a\n" + b"0" * 20, tipo="image/png")
    assert png.status_code == 201
    lista = client.get(f"{BASE}/meus-atestados", headers=bruno).json()
    assert len(lista) == 2 and all(x["status"] == "PENDENTE" for x in lista)


def test_acesso_ao_anexo_restrito(client, bruno, ana, marina, sessao):
    x = sessao.scalar(select(S).where(S.tipo == "ATESTADO", S.arquivo.like("%carlos%")))
    sessao.rollback()
    url = f"{BASE}/solicitacoes/{x.id_solicitacao}/arquivo"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=bruno).status_code == 403        # outro colaborador
    assert client.get(url, headers=fazer_login(client, "admin", "admin123")).status_code == 403
    n = _n(sessao, LogAuditoria)
    r = client.get(url, headers=marina)
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and r.headers["content-type"] == "application/pdf"
    assert _n(sessao, LogAuditoria) == n + 1                        # acesso a dado sigiloso gera log
    # o dono acessa o próprio
    meu = client.get(f"{BASE}/meus-atestados", headers=bruno).json()[0]
    assert client.get(f"{BASE}/solicitacoes/{meu['id_solicitacao']}/arquivo", headers=bruno).status_code == 200
    assert client.get(f"{BASE}/solicitacoes/{meu['id_solicitacao']}/arquivo", headers=ana).status_code == 403


# ---------------------------------------------------------------------------- análise
def test_analise_so_para_analista(client, bruno):
    assert client.get(f"{BASE}/solicitacoes", headers=bruno).status_code == 403
    assert client.post(f"{BASE}/solicitacoes/1/analisar", headers=bruno, json={"decisao": "APROVAR"}).status_code == 403


def test_fila_de_pendentes_e_aprovar_cria_afastamento(client, marina, sessao):
    fila = client.get(f"{BASE}/solicitacoes?status=PENDENTE", headers=marina).json()
    assert fila["total"] >= 3 and all(i["status"] == "PENDENTE" for i in fila["itens"])
    camila = next(i for i in fila["itens"] if i["colaborador"] == "Camila Duarte")
    n_af, n_log = _n(sessao, Afastamento), _n(sessao, LogAuditoria)
    r = client.post(f"{BASE}/solicitacoes/{camila['id_solicitacao']}/analisar", headers=marina, json={"decisao": "APROVAR"})
    assert r.status_code == 200 and r.json()["status"] == "APROVADA" and r.json()["afastamento_criado"] and r.json()["analista"] == "Marina Costa"
    assert _n(sessao, Afastamento) == n_af + 1 and _n(sessao, LogAuditoria) == n_log + 1
    af = sessao.scalar(select(Afastamento).where(Afastamento.id_colaborador == camila["id_colaborador"], Afastamento.tipo == "FERIAS",
                                                 Afastamento.data_inicio == date.fromisoformat(camila["data_inicio"])))
    assert af and str(af.data_fim) == camila["data_fim"]
    sol = sessao.get(S, camila["id_solicitacao"])
    sessao.refresh(sol)
    assert sol.id_usuario_analise and sol.data_analise
    # já analisada: não pode analisar de novo
    again = client.post(f"{BASE}/solicitacoes/{camila['id_solicitacao']}/analisar", headers=marina, json={"decisao": "REPROVAR", "observacao": "x"})
    assert again.status_code == 400 and "Pendente" in again.json()["mensagem"]


def test_reprovar_exige_motivo_e_conflito_impede_aprovacao(client, marina, sessao):
    fila = client.get(f"{BASE}/solicitacoes?status=PENDENTE&tipo=FERIAS", headers=marina).json()["itens"]
    ana_sol = next(i for i in fila if i["colaborador"] == "Ana Souza")
    sid = ana_sol["id_solicitacao"]
    assert client.post(f"{BASE}/solicitacoes/{sid}/analisar", headers=marina, json={"decisao": "REPROVAR"}).status_code == 422
    # cria um afastamento que coincide com o período pedido pela Ana
    sessao.add(Afastamento(id_colaborador=ana_sol["id_colaborador"], tipo="LICENCA_NAO_REMUNERADA", data_inicio=date(2026, 12, 20), data_fim=date(2027, 1, 5)))
    sessao.commit()
    det = client.get(f"{BASE}/solicitacoes/{sid}", headers=marina).json()
    assert det["conflitos"]
    r = client.post(f"{BASE}/solicitacoes/{sid}/analisar", headers=marina, json={"decisao": "APROVAR"})
    assert r.status_code == 409 and r.json()["erro"] == "periodo_sobreposto"
    sessao.rollback()
    assert sessao.get(S, sid).status == "PENDENTE"  # nada mudou na tentativa recusada
    # o analista pode reprovar informando o motivo
    ok = client.post(f"{BASE}/solicitacoes/{sid}/analisar", headers=marina, json={"decisao": "REPROVAR", "observacao": "Período coincide com licença"})
    assert ok.status_code == 200 and ok.json()["status"] == "REPROVADA" and ok.json()["observacao"] == "Período coincide com licença"
    assert ok.json()["afastamento_criado"] is False


def test_aprovar_atestado_cria_afastamento_do_tipo_atestado(client, marina, sessao):
    fila = client.get(f"{BASE}/solicitacoes?status=PENDENTE&tipo=ATESTADO", headers=marina).json()["itens"]
    carlos = next(i for i in fila if i["colaborador"] == "Carlos Almeida")
    assert client.post(f"{BASE}/solicitacoes/{carlos['id_solicitacao']}/analisar", headers=marina, json={"decisao": "APROVAR"}).status_code == 200
    sessao.rollback()
    assert sessao.scalar(select(func.count()).select_from(Afastamento).where(Afastamento.id_colaborador == carlos["id_colaborador"], Afastamento.tipo == "ATESTADO")) == 1
