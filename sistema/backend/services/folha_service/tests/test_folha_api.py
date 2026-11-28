import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from common.modelos import Colaborador, Competencia, EventoFolha, Holerite, LogAuditoria, Rubrica
from conftest import fazer_login
from folha_service.main import app

BASE = "/api/folha"


@pytest.fixture(scope="module")
def client(banco):
    return TestClient(app)


@pytest.fixture(scope="module")
def h(client):
    return fazer_login(client, "marina.costa", "analista123")


def _comp(client, h, mes_ano, empresa=1):
    return next(c for c in client.get(f"{BASE}/competencias", headers=h).json() if c["mes_ano"] == mes_ano and c["id_empresa"] == empresa)


def _n(sessao, modelo, *f):
    sessao.rollback()
    return sessao.scalar(select(func.count()).select_from(modelo).where(*f))


def _ativos_nov(sessao) -> int:
    """Colaboradores da empresa 1 que entram na folha de 11/2026 (outros testes podem ter admitido gente na mesma base)."""
    sessao.rollback()
    return sessao.scalar(select(func.count()).select_from(Colaborador).where(
        Colaborador.id_empresa == 1, Colaborador.situacao == "ATIVO", Colaborador.data_admissao <= "2026-11-30"))


def _opcoes(client, h, id_comp):
    return client.get(f"{BASE}/competencias/{id_comp}/opcoes", headers=h).json()


def test_permissoes(client):
    assert client.get(f"{BASE}/competencias").status_code == 401
    assert client.get(f"{BASE}/competencias", headers=fazer_login(client, "bruno.martins", "colab123")).status_code == 403
    assert client.get(f"{BASE}/competencias", headers=fazer_login(client, "admin", "admin123")).status_code == 403


def test_listar_e_abrir_competencia(client, h):
    nomes = {(c["mes_ano"], c["status"]) for c in client.get(f"{BASE}/competencias", headers=h).json()}
    assert {("10/2026", "FECHADA"), ("11/2026", "ABERTA")} <= nomes   # (outros testes podem ter aberto competências de teste)
    dup = client.post(f"{BASE}/competencias", headers=h, json={"id_empresa": 1, "mes_ano": "11/2026"})
    assert dup.status_code == 409 and "já foi aberta" in dup.json()["mensagem"]
    assert client.post(f"{BASE}/competencias", headers=h, json={"id_empresa": 1, "mes_ano": "13/2026"}).status_code == 422
    assert client.post(f"{BASE}/competencias", headers=h, json={"id_empresa": 1, "mes_ano": "2026-12"}).status_code == 422
    # o UNIQUE é por empresa+mês: a 2ª empresa pode abrir o mesmo mês
    ok = client.post(f"{BASE}/competencias", headers=h, json={"id_empresa": 2, "mes_ano": "11/2026"})
    assert ok.status_code == 201 and ok.json()["status"] == "ABERTA"
    assert client.post(f"{BASE}/competencias", headers=h, json={"id_empresa": 2, "mes_ano": "11/2026"}).status_code == 409


def test_seed_de_outubro_fechado_e_calculado(client, h):
    out = _comp(client, h, "10/2026")
    hol = client.get(f"{BASE}/competencias/{out['id_competencia']}/holerites", headers=h).json()
    assert len(hol) == 12
    nomes = {x["nome"] for x in hol}
    assert "Rafael Souza" in nomes and "Gabriel Santos" not in nomes and "Fernanda Rocha" not in nomes  # desligado no mês entra; inativo/admitido depois não
    for x in hol:  # totais fecham
        assert round(x["total_proventos"] - x["total_descontos"], 2) == round(x["valor_liquido"], 2)
    d = client.get(f"{BASE}/competencias/{out['id_competencia']}", headers=h).json()
    assert d["calculada"] and d["status"] == "FECHADA" and d["etapas"][3]["situacao"] == "Concluído"


def test_competencia_fechada_bloqueia_tudo(client, h, sessao):
    out = _comp(client, h, "10/2026")["id_competencia"]
    opc = _opcoes(client, h, out)
    ev = {"id_colaborador": opc["colaboradores"][0]["id_colaborador"], "id_rubrica": opc["rubricas"][0]["id_rubrica"], "data_evento": "2026-10-10", "quantidade": 1}
    n = _n(sessao, LogAuditoria)
    for r in (client.post(f"{BASE}/competencias/{out}/eventos", headers=h, json=ev),
              client.post(f"{BASE}/competencias/{out}/calcular", headers=h),
              client.post(f"{BASE}/competencias/{out}/fechar", headers=h),
              client.post(f"{BASE}/competencias/{out}/eventos/aprovar-pendentes", headers=h)):
        assert r.status_code == 400 and r.json()["erro"] == "competencia_fechada" and "fechada" in r.json()["mensagem"].lower()
    assert _n(sessao, LogAuditoria) == n
    assert client.delete(f"{BASE}/competencias/{out}/eventos/1", headers=h).status_code in (400, 404)


def test_lancar_eventos_validacoes_e_log(client, h, sessao):
    nov = _comp(client, h, "11/2026")["id_competencia"]
    opc = _opcoes(client, h, nov)
    cod = {r["codigo"]: r["id_rubrica"] for r in opc["rubricas"]}
    assert "001" not in cod and "102" not in cod and "201" not in cod      # calculadas automaticamente
    assert {"002", "005", "101"} <= set(cod)
    col = next(c for c in opc["colaboradores"] if c["nome"] == "Diego Nunes")["id_colaborador"]
    base = {"id_colaborador": col, "id_rubrica": cod["002"], "data_evento": "2026-11-12", "quantidade": 3}
    n = _n(sessao, LogAuditoria)
    r = client.post(f"{BASE}/competencias/{nov}/eventos", headers=h, json=base)
    assert r.status_code == 201 and r.json()["status"] == "PENDENTE"
    assert _n(sessao, LogAuditoria) == n + 1
    id_ev = r.json()["id_evento"]
    # valor calculado: Diego 1.800 ÷ 180 h = 10,00/h -> 3 h × 10 × 1,5 = 45,00
    assert r.json()["valor_calculado"] == 45.0
    assert client.post(f"{BASE}/competencias/{nov}/eventos", headers=h, json={**base, "quantidade": None}).status_code == 422
    assert client.post(f"{BASE}/competencias/{nov}/eventos", headers=h, json={**base, "status": "REVISAR"}).status_code == 422  # observação obrigatória
    auto = client.post(f"{BASE}/competencias/{nov}/eventos", headers=h, json={**base, "id_rubrica": sessao.scalar(select(Rubrica.id_rubrica).where(Rubrica.id_empresa == 1, Rubrica.codigo == "001"))})
    assert auto.status_code == 400 and "automaticamente" in auto.json()["mensagem"]
    assert client.post(f"{BASE}/competencias/{nov}/eventos", headers=h, json={**base, "data_evento": "2026-10-31"}).status_code == 400
    # colaborador de outra empresa / desligado
    outro = sessao.scalar(select(Colaborador.id_colaborador).where(Colaborador.id_empresa == 2))
    assert client.post(f"{BASE}/competencias/{nov}/eventos", headers=h, json={**base, "id_colaborador": outro}).status_code == 400
    desligado = sessao.scalar(select(Colaborador.id_colaborador).where(Colaborador.nome_completo == "Rafael Souza"))
    assert client.post(f"{BASE}/competencias/{nov}/eventos", headers=h, json={**base, "id_colaborador": desligado}).status_code == 400
    # alterar, marcar REVISAR com observação e excluir (físico)
    up = client.put(f"{BASE}/competencias/{nov}/eventos/{id_ev}", headers=h, json={**base, "quantidade": 4})
    assert up.status_code == 200 and up.json()["valor_calculado"] == 60.0
    st = client.post(f"{BASE}/competencias/{nov}/eventos/{id_ev}/status", headers=h, json={"status": "REVISAR", "observacao": "Conferir ponto"})
    assert st.json()["status"] == "REVISAR" and st.json()["observacao"] == "Conferir ponto"
    assert client.post(f"{BASE}/competencias/{nov}/eventos/{id_ev}/status", headers=h, json={"status": "REVISAR"}).status_code == 422
    assert client.delete(f"{BASE}/competencias/{nov}/eventos/{id_ev}", headers=h).status_code == 200
    assert _n(sessao, EventoFolha, EventoFolha.id_evento == id_ev) == 0
    assert _n(sessao, LogAuditoria) == n + 4   # criar, alterar, status, excluir
    lista = client.get(f"{BASE}/competencias/{nov}/eventos?status=REVISAR", headers=h).json()
    assert lista["total"] == 1 and lista["itens"][0]["colaborador"] == "Beatriz Lima"  # o do seed


def test_calcular_novembro_e_memoria(client, h, sessao):
    nov = _comp(client, h, "11/2026")["id_competencia"]
    esperados = _ativos_nov(sessao)
    assert esperados >= 12
    n = _n(sessao, LogAuditoria)
    r = client.post(f"{BASE}/competencias/{nov}/calcular", headers=h)
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["resumo"]["colaboradores"] == esperados and len(corpo["holerites"]) == esperados
    assert _n(sessao, LogAuditoria) == n + 1
    log = sessao.scalars(select(LogAuditoria).where(LogAuditoria.funcionalidade == "Calcular folha de pagamento").order_by(LogAuditoria.id_log.desc())).first()
    assert log.dados_novos["holerites"] == esperados and "id_competencia" in log.dados_anteriores
    ids_antes = {x["id_holerite"] for x in corpo["holerites"]}
    # novo cálculo substitui o anterior
    corpo2 = client.post(f"{BASE}/competencias/{nov}/calcular", headers=h).json()
    assert len(corpo2["holerites"]) == esperados and not ids_antes & {x["id_holerite"] for x in corpo2["holerites"]}
    assert _n(sessao, Holerite, Holerite.id_competencia == nov) == esperados
    # Gabriel (admitido em 03/11): 28 dias · Júlia: 10 dias de férias + 1/3
    por_nome = {x["nome"]: x for x in corpo2["holerites"]}
    gab = client.get(f"{BASE}/competencias/{nov}/holerites/{por_nome['Gabriel Santos']['id_colaborador']}", headers=h).json()
    sal = next(i for i in gab["itens"] if i["codigo"] == "001")
    assert sal["valor"] == 1416.8 and sal["referencia"] == 28 and "28 dias" in sal["formula"]
    jul = client.get(f"{BASE}/competencias/{nov}/holerites/{por_nome['Júlia Pereira']['id_colaborador']}", headers=h).json()
    cods = {i["codigo"]: i for i in jul["itens"]}
    assert cods["001"]["valor"] == 3000.0 and cods["007"]["valor"] == 1500.0 and cods["008"]["valor"] == 500.0 and cods["005"]["valor"] == 850.0
    assert round(jul["total_proventos"] - jul["total_descontos"], 2) == round(jul["valor_liquido"], 2)
    carlos = client.get(f"{BASE}/competencias/{nov}/holerites/{por_nome['Carlos Almeida']['id_colaborador']}", headers=h).json()
    assert any(i["codigo"] == "104" and i["referencia"] == 20 for i in carlos["itens"])  # pensão 20%
    assert all(i["formula"] for i in carlos["itens"])
    # abrir o holerite de alguém gera log de leitura
    assert _n(sessao, LogAuditoria, LogAuditoria.funcionalidade == "Consultar holerite") >= 3


def test_simular_nao_altera_o_oficial(client, h, sessao):
    nov = _comp(client, h, "11/2026")["id_competencia"]
    client.post(f"{BASE}/competencias/{nov}/calcular", headers=h)
    sessao.rollback()
    antes = sorted((x.id_holerite, x.valor_liquido) for x in sessao.scalars(select(Holerite).where(Holerite.id_competencia == nov)))
    logs = _n(sessao, LogAuditoria)
    ev = _n(sessao, EventoFolha)
    r = client.post(f"{BASE}/competencias/{nov}/simular", headers=h, json={"reajuste_percentual": 5})
    assert r.status_code == 200 and r.json()["simulacao"] is True
    res = r.json()
    assert res["oficial"]["total_liquido"] < res["resumo"]["total_liquido"]
    ana = next(x for x in res["resultados"] if x["nome"] == "Ana Souza")
    sal = next(i for i in ana["itens"] if i["codigo"] == "001")
    assert sal["valor"] == 5250.0 and ana["variacao_liquido"] > 0 and ana["oficial"]["valor_liquido"] > 0   # 5.000 + 5%
    # cenário com evento extra e só alguns colaboradores
    uid = ana["id_colaborador"]
    rub = _opcoes(client, h, nov)["rubricas"]
    he = next(x["id_rubrica"] for x in rub if x["codigo"] == "002")
    r2 = client.post(f"{BASE}/competencias/{nov}/simular", headers=h, json={"colaboradores": [uid], "eventos_extras": [{"id_colaborador": uid, "id_rubrica": he, "quantidade": 10}]})
    assert len(r2.json()["resultados"]) == 1 and any(i["codigo"] == "002" for i in r2.json()["resultados"][0]["itens"])
    # nada mudou: nem holerites, nem eventos, nem logs
    sessao.rollback()
    assert antes == sorted((x.id_holerite, x.valor_liquido) for x in sessao.scalars(select(Holerite).where(Holerite.id_competencia == nov)))
    assert _n(sessao, LogAuditoria) == logs and _n(sessao, EventoFolha) == ev
    # simular também funciona na competência fechada (sem gravar)
    out = _comp(client, h, "10/2026")["id_competencia"]
    assert client.post(f"{BASE}/competencias/{out}/simular", headers=h, json={"reajuste_percentual": 10}).status_code == 200
    bad = client.post(f"{BASE}/competencias/{nov}/simular", headers=h, json={"eventos_extras": [{"id_colaborador": uid, "id_rubrica": 99999, "quantidade": 1}]})
    assert bad.status_code == 400


def test_validacao_bloqueia_e_fechamento_depois_de_corrigir(client, h, sessao):
    """Fluxo completo em uma competência da 2ª empresa (não interfere nas demais)."""
    comp = _comp(client, h, "11/2026", empresa=2)["id_competencia"]
    opc = _opcoes(client, h, comp)
    cod = {r["codigo"]: r["id_rubrica"] for r in opc["rubricas"]}
    sonia, tiago = (next(c for c in opc["colaboradores"] if c["nome"] == n)["id_colaborador"] for n in ("Sônia Martins", "Tiago Pires"))
    # sem cálculo: impeditivo
    v = client.get(f"{BASE}/competencias/{comp}/validacao", headers=h).json()
    assert v["impeditivas"] >= 1 and not v["pode_fechar"]
    e1 = client.post(f"{BASE}/competencias/{comp}/eventos", headers=h, json={"id_colaborador": sonia, "id_rubrica": cod["002"], "data_evento": "2026-11-10", "quantidade": 5}).json()
    e2 = client.post(f"{BASE}/competencias/{comp}/eventos", headers=h, json={"id_colaborador": tiago, "id_rubrica": cod["005"], "data_evento": "2026-11-11", "valor": 300,
                                                                            "status": "REVISAR", "observacao": "Valor da comissão a confirmar"}).json()
    assert client.post(f"{BASE}/competencias/{comp}/calcular", headers=h).status_code == 200
    v = client.get(f"{BASE}/competencias/{comp}/validacao", headers=h).json()
    tipos = {i["tipo"] for i in v["itens"] if i["severidade"] == "IMPEDITIVA"}
    assert {"EVENTO_PENDENTE", "EVENTO_REVISAR"} <= tipos and not v["pode_fechar"]
    # fechar bloqueado com a lista de itens
    r = client.post(f"{BASE}/competencias/{comp}/fechar", headers=h)
    assert r.status_code == 400 and r.json()["erro"] == "fechamento_bloqueado" and r.json()["detalhes"]["itens"]
    assert _n(sessao, Competencia, Competencia.id_competencia == comp, Competencia.status == "FECHADA") == 0
    # corrige: aprova os pendentes e o evento REVISAR
    assert client.post(f"{BASE}/competencias/{comp}/eventos/aprovar-pendentes", headers=h).json()["aprovados"] == 1
    assert client.post(f"{BASE}/competencias/{comp}/eventos/{e2['id_evento']}/status", headers=h, json={"status": "APROVADO"}).status_code == 200
    # alterou eventos depois do cálculo: precisa recalcular
    v = client.get(f"{BASE}/competencias/{comp}/validacao", headers=h).json()
    assert {i["tipo"] for i in v["itens"] if i["severidade"] == "IMPEDITIVA"} == {"RECALCULAR"}
    assert client.post(f"{BASE}/competencias/{comp}/fechar", headers=h).status_code == 400
    client.post(f"{BASE}/competencias/{comp}/calcular", headers=h)
    v = client.get(f"{BASE}/competencias/{comp}/validacao", headers=h).json()
    assert v["impeditivas"] == 0 and v["pode_fechar"]
    assert "RUBRICA_SEM_CONTA" in {i["tipo"] for i in v["itens"]}  # alerta: 005 sem conta contábil
    n = _n(sessao, LogAuditoria)
    f = client.post(f"{BASE}/competencias/{comp}/fechar", headers=h)
    assert f.status_code == 200 and f.json()["status"] == "FECHADA" and f.json()["responsavel"] == "Marina Costa" and f.json()["data_fechamento"]
    assert _n(sessao, LogAuditoria) == n + 1
    # depois de fechada nada altera a competência
    ev = {"id_colaborador": sonia, "id_rubrica": cod["002"], "data_evento": "2026-11-12", "quantidade": 1}
    for r in (client.post(f"{BASE}/competencias/{comp}/eventos", headers=h, json=ev), client.put(f"{BASE}/competencias/{comp}/eventos/{e1['id_evento']}", headers=h, json=ev),
              client.delete(f"{BASE}/competencias/{comp}/eventos/{e1['id_evento']}", headers=h), client.post(f"{BASE}/competencias/{comp}/calcular", headers=h),
              client.post(f"{BASE}/competencias/{comp}/fechar", headers=h)):
        assert r.status_code == 400 and r.json()["erro"] == "competencia_fechada"


def test_liquido_negativo_e_rubrica_inativa_bloqueiam(client, h, sessao):
    """Cria uma competência isolada (12/2026, 2ª empresa) com pensão que torna o líquido negativo."""
    from common.modelos import PensaoAlimenticia
    comp = client.post(f"{BASE}/competencias", headers=h, json={"id_empresa": 2, "mes_ano": "12/2026"}).json()["id_competencia"]
    sonia = sessao.scalar(select(Colaborador.id_colaborador).where(Colaborador.nome_completo == "Sônia Martins"))
    pensao = PensaoAlimenticia(id_colaborador=sonia, beneficiario="X", tipo_calculo="VALOR", valor=5000, data_inicio="2026-01-01", banco="1", agencia="1", conta="1", ativo=True)
    sessao.add(pensao)
    sessao.commit()
    try:
        client.post(f"{BASE}/competencias/{comp}/calcular", headers=h)
        v = client.get(f"{BASE}/competencias/{comp}/validacao", headers=h).json()
        assert "LIQUIDO_NEGATIVO" in {i["tipo"] for i in v["itens"]}
        r = client.post(f"{BASE}/competencias/{comp}/fechar", headers=h)
        assert r.status_code == 400 and any(i["tipo"] == "LIQUIDO_NEGATIVO" for i in r.json()["detalhes"]["itens"])
    finally:  # não deixa a pensão "vazar" para os testes dos outros serviços (que fecham competências da mesma empresa)
        sessao.rollback()
        sessao.delete(sessao.get(PensaoAlimenticia, pensao.id_pensao))
        sessao.commit()


def test_dashboard(client, h, sessao):
    nov = _comp(client, h, "11/2026")["id_competencia"]
    d = client.get(f"{BASE}/dashboard?id_competencia={nov}", headers=h).json()
    assert d["colaboradores_ativos"] == _ativos_nov(sessao) and d["aprovacoes_pendentes"]["solicitacoes"] == 3 and d["aprovacoes_pendentes"]["lancamentos"] >= 1
    assert d["alertas_validacao"]["impeditivas"] >= 1
    assert [e["mes_ano"] for e in d["evolucao"]][:1] == ["10/2026"] and d["evolucao"][0]["liquido"] > 0
    out = _comp(client, h, "10/2026")["id_competencia"]
    do = client.get(f"{BASE}/dashboard?id_competencia={out}", headers=h).json()
    assert do["valor_total_folha"] > 0 and do["alertas_validacao"]["total"] == 0


def test_portal_so_os_proprios_holerites_fechados(client):
    bruno = fazer_login(client, "bruno.martins", "colab123")
    lista = client.get(f"{BASE}/meus-holerites", headers=bruno).json()
    assert [x["mes_ano"] for x in lista] == ["10/2026"]      # 11/2026 está aberta: não aparece
    det = client.get(f"{BASE}/meus-holerites/{lista[0]['id_competencia']}", headers=bruno).json()
    assert det["colaborador"]["nome"] == "Bruno Martins" and det["itens"] and det["valor_liquido"] == lista[0]["valor_liquido"]
    # competência aberta e competência inexistente: mesma mensagem
    c = TestClient(app)
    marina = fazer_login(client, "marina.costa", "analista123")
    nov = next(x["id_competencia"] for x in c.get(f"{BASE}/competencias", headers=marina).json() if x["mes_ano"] == "11/2026" and x["id_empresa"] == 1)
    for id_ in (nov, 987654):
        r = client.get(f"{BASE}/meus-holerites/{id_}", headers=bruno)
        assert r.status_code == 404 and r.json()["mensagem"] == "Não há holerite disponível para esta competência."
    # a outra colaboradora não vê o holerite do Bruno: cada token só enxerga o próprio
    ana = fazer_login(client, "ana.souza", "colab123")
    ana_det = client.get(f"{BASE}/meus-holerites/{lista[0]['id_competencia']}", headers=ana).json()
    assert ana_det["colaborador"]["nome"] == "Ana Souza" and ana_det["valor_liquido"] != det["valor_liquido"]
