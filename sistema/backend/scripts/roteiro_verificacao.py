"""Roteiro de verificação final (plano, seção 3.10): percorre a demonstração inteira pelos endpoints dos 7 serviços,
os mesmos que a interface usa, sem tocar no banco.

Pré-requisitos: banco recém-semeado (``python scripts/seed.py``) e os 7 serviços no ar (``iniciar_backend.ps1``).
Uso:  python scripts/roteiro_verificacao.py
Sai com código 1 se algum passo falhar.
"""
from __future__ import annotations

import io
import sys
from datetime import date, timedelta

import httpx

from common.config import PORTAS
from common.validadores import gerar_cpf

HOJE = date.today()
PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
RESULTADOS: list[tuple[str, str, bool, str]] = []
_cliente = httpx.Client(timeout=30)


class Sessao:
    """Cliente autenticado de um perfil."""

    def __init__(self, login: str, senha: str):
        r = _cliente.post(url("auth", "/login"), json={"login": login, "senha": senha})
        r.raise_for_status()
        self.cab = {"Authorization": f"Bearer {r.json()['token']}"}
        self.perfil = r.json()["usuario"]["perfil"]

    def req(self, metodo: str, servico: str, caminho: str, **kw) -> httpx.Response:
        return _cliente.request(metodo, url(servico, caminho), headers=self.cab, **kw)

    def get(self, servico, caminho, **kw):
        return self.req("GET", servico, caminho, **kw)

    def post(self, servico, caminho, **kw):
        return self.req("POST", servico, caminho, **kw)


def url(servico: str, caminho: str) -> str:
    return f"http://127.0.0.1:{PORTAS[servico]}/api/{servico}{caminho}"


def passo(papel: str, descricao: str):
    """Decorador: executa o passo, captura falhas e registra o resultado."""
    def deco(fn):
        try:
            detalhe = fn() or "ok"
            RESULTADOS.append((papel, descricao, True, str(detalhe)))
        except Exception as e:  # noqa: BLE001
            RESULTADOS.append((papel, descricao, False, f"{type(e).__name__}: {e}"))
        ultimo = RESULTADOS[-1]
        print(f"  [{'OK' if ultimo[2] else 'FALHA'}] {papel} · {descricao}\n         {ultimo[3]}")
        return fn
    return deco


def esperar(r: httpx.Response, status: int, trecho: str | None = None):
    assert r.status_code == status, f"esperado HTTP {status}, veio {r.status_code}: {r.text[:300]}"
    if trecho:
        assert trecho in r.text, f"resposta não contém '{trecho}': {r.text[:300]}"
    return r


def main() -> int:
    for s in PORTAS:
        r = _cliente.get(f"http://127.0.0.1:{PORTAS[s]}/saude")
        assert r.status_code == 200, f"serviço {s} fora do ar"
    admin, marina, bruno = Sessao("admin", "admin123"), Sessao("marina.costa", "analista123"), Sessao("bruno.martins", "colab123")
    est: dict = {}

    comps = {(c["mes_ano"], c["id_empresa"]): c["id_competencia"] for c in marina.get("folha", "/competencias").json()}
    nov = comps[("11/2026", 1)]
    est["nov"] = nov

    print("\n=== ADMINISTRADOR (admin) ===")

    @passo("Administrador", "1. Cria um usuário")
    def _():
        r = esperar(admin.post("auth", "/usuarios", json={"login": "roteiro.analista", "nome_usuario": "Analista do Roteiro", "senha": "roteiro123", "perfil_acesso": "ANALISTA"}), 201)
        assert Sessao("roteiro.analista", "roteiro123").perfil == "ANALISTA"
        return f"usuário '{r.json()['login']}' criado (id {r.json()['id_usuario']}) e já consegue entrar com o perfil ANALISTA"

    @passo("Administrador", "2. Confere que o certificado está válido")
    def _():
        c = esperar(admin.get("integracao", "/certificado/status", params={"id_empresa": 1}), 200).json()
        assert c["valido"] and c["tipo"] == "A1"
        return f"certificado {c['tipo']} válido até {c['validade']} ({c['dias_restantes']} dias restantes)"

    @passo("Administrador", "3. Abre o log de auditoria")
    def _():
        d = esperar(admin.get("auditoria", "/logs", params={"tamanho": 3}), 200).json()
        assert d["total"] > 0
        return f"{d['total']} registros; o mais recente: «{d['itens'][0]['acao']}» por {d['itens'][0]['login']}"

    print("\n=== ANALISTA (marina.costa) ===")
    opc = marina.get("cadastro", "/opcoes").json()
    cct = next(c["id_cct"] for c in opc["convencoes"] if c["vigencia_inicio"] <= HOJE.isoformat() <= c["vigencia_fim"])
    cargo = opc["cargos"][0]["id_cargo"]

    @passo("Analista", "1. Admite um colaborador")
    def _():
        r = esperar(marina.post("cadastro", "/colaboradores", json={
            "id_empresa": 1, "id_cargo": cargo, "id_cct": cct, "cpf": gerar_cpf(7777), "nome_completo": "Roberto Teste Silva", "data_nascimento": "1992-05-10",
            "data_admissao": "2026-11-16", "salario": 4200, "jornada_trabalho": "220 h/mês", "banco": "341", "agencia": "1111", "conta": "22222-2",
            "chave_pix": gerar_cpf(7777), "criar_usuario": True}), 201).json()
        est["colab"] = r["id_colaborador"]
        return f"matrícula {r['matricula']}, situação {r['situacao']}; usuário do portal '{r.get('login')}' criado com senha provisória"

    @passo("Analista", "2. Cadastra um dependente de IRRF e um benefício de VT")
    def _():
        c = est["colab"]
        d = esperar(marina.post("cadastro", f"/colaboradores/{c}/dependentes", json={"nome": "Filha do Roberto", "data_nascimento": "2018-03-03", "grau_parentesco": "Filho(a)",
                                                                                     "dependente_irrf": True, "salario_familia": False}), 201).json()
        vt = next(b["id_beneficio"] for b in opc["beneficios"] if b["tipo"] == "VT")
        v = esperar(marina.post("cadastro", f"/colaboradores/{c}/beneficios", json={"id_beneficio": vt, "data_inicio": "2026-11-16"}), 201).json()
        return f"dependente IRRF={d['dependente_irrf']}; VT {v['status']} (desconto mensal previsto R$ {v['valor_mensal']})"

    folha_opc = marina.get("folha", f"/competencias/{nov}/opcoes").json()
    rub = {r["codigo"]: r["id_rubrica"] for r in folha_opc["rubricas"]}

    @passo("Analista", "3. Em 11/2026, lança HE e importa ponto mockado")
    def _():
        he = esperar(marina.post("folha", f"/competencias/{nov}/eventos", json={"id_colaborador": est["colab"], "id_rubrica": rub["002"], "data_evento": "2026-11-20",
                                                                              "quantidade": 6}), 201).json()
        p = esperar(marina.post("integracao", f"/competencias/{nov}/ponto/buscar"), 201).json()
        return f"HE lançada (valor calculado R$ {he['valor_calculado']}); ponto {p['protocolo']}: {p['resumo']['eventos_criados']} evento(s) criado(s)"

    @passo("Analista", "4. Aprova os eventos")
    def _():
        r = esperar(marina.post("folha", f"/competencias/{nov}/eventos/aprovar-pendentes"), 200).json()
        rev = esperar(marina.get("folha", f"/competencias/{nov}/eventos", params={"status": "REVISAR"}), 200).json()
        est["revisar"] = rev["itens"][0]["id_evento"]
        return f"{r['aprovados']} lançamento(s) aprovado(s); permanece 1 evento REVISAR ({rev['itens'][0]['colaborador']}: «{rev['itens'][0]['observacao']}»)"

    @passo("Analista", "5. Simula um reajuste de 5% e confere que nada mudou no oficial")
    def _():
        n_hol = len(marina.get("folha", f"/competencias/{nov}/holerites").json())
        n_ev = marina.get("folha", f"/competencias/{nov}/eventos").json()["total"]
        n_log = admin.get("auditoria", "/logs").json()["total"]
        s = esperar(marina.post("folha", f"/competencias/{nov}/simular", json={"reajuste_percentual": 5}), 200).json()
        assert s["simulacao"] and s["resumo"]["colaboradores"] > 0
        assert len(marina.get("folha", f"/competencias/{nov}/holerites").json()) == n_hol
        assert marina.get("folha", f"/competencias/{nov}/eventos").json()["total"] == n_ev
        assert admin.get("auditoria", "/logs").json()["total"] == n_log
        return (f"simulou {s['resumo']['colaboradores']} colaboradores (líquido simulado R$ {s['resumo']['total_liquido']}); holerites oficiais: {n_hol} antes e depois; "
                f"eventos: {n_ev}; registros de log: {n_log} (nada gravado)")

    @passo("Analista", "6. Calcula e abre a memória de cálculo de um colaborador")
    def _():
        c = esperar(marina.post("folha", f"/competencias/{nov}/calcular"), 200).json()
        ana = next(h for h in c["holerites"] if h["nome"] == "Ana Souza")
        m = esperar(marina.get("folha", f"/competencias/{nov}/holerites/{ana['id_colaborador']}"), 200).json()
        he = next(i for i in m["itens"] if i["codigo"] == "002")
        return (f"{c['resumo']['colaboradores']} holerites; Ana Souza: {len(m['itens'])} rubricas, líquido R$ {m['valor_liquido']}; "
                f"HE 50% = {he['formula']} → R$ {he['valor']}")

    @passo("Analista", "7. Valida (bloqueio pelo evento REVISAR), corrige, recalcula, valida e fecha")
    def _():
        v1 = esperar(marina.get("folha", f"/competencias/{nov}/validacao"), 200).json()
        assert not v1["pode_fechar"] and any(i["tipo"] == "EVENTO_REVISAR" for i in v1["itens"])
        f1 = esperar(marina.post("folha", f"/competencias/{nov}/fechar"), 400)
        assert f1.json()["erro"] == "fechamento_bloqueado"
        esperar(marina.post("folha", f"/competencias/{nov}/eventos/{est['revisar']}/status", json={"status": "APROVADO"}), 200)
        v2 = marina.get("folha", f"/competencias/{nov}/validacao").json()
        assert any(i["tipo"] == "RECALCULAR" for i in v2["itens"])
        esperar(marina.post("folha", f"/competencias/{nov}/calcular"), 200)
        v3 = esperar(marina.get("folha", f"/competencias/{nov}/validacao"), 200).json()
        assert v3["pode_fechar"] and v3["impeditivas"] == 0
        f = esperar(marina.post("folha", f"/competencias/{nov}/fechar"), 200).json()
        return (f"1ª validação: {v1['impeditivas']} impeditiva(s) → fechar bloqueado; após corrigir pediu recálculo; 2ª validação: 0 impeditivas e {v3['alertas']} alerta(s); "
                f"competência {f['status']} por {f['responsavel']} em {f['data_fechamento']}")

    @passo("Analista", "8. Gera as guias, emite o holerite em PDF, gera e exporta um relatório em XLSX")
    def _():
        guias = [esperar(marina.post("documentos", "/guias", json={"id_competencia": nov, "tipo": t}), 201).json() for t in ("INSS", "FGTS", "IRRF")]
        ana = next(h for h in marina.get("folha", f"/competencias/{nov}/holerites").json() if h["nome"] == "Ana Souza")
        pdf = esperar(marina.get("documentos", f"/competencias/{nov}/holerites/{ana['id_colaborador']}/pdf"), 200)
        assert pdf.content.startswith(b"%PDF")
        rel = esperar(marina.post("documentos", "/relatorios", json={"id_competencia": nov, "tipo": "LIQUIDO_COLABORADOR"}), 201).json()
        xl = esperar(marina.get("documentos", f"/relatorios/{rel['id_relatorio']}/exportar", params={"formato": "XLSX"}), 200)
        from openpyxl import load_workbook
        ws = load_workbook(io.BytesIO(xl.content)).active
        return (f"guias: " + "; ".join(f"{g['tipo']} R$ {g['valor']} (vence {g['vencimento']})" for g in guias)
                + f". PDF do holerite: {len(pdf.content)} bytes. Relatório «{rel['titulo']}»: {len(rel['linhas'])} linhas, XLSX abre ({ws.max_row} linhas na planilha)")

    @passo("Analista", "9. Transmite o eSocial; ao tentar de novo, recebe o aviso de duplicidade")
    def _():
        r = esperar(marina.post("integracao", f"/competencias/{nov}/transmitir/esocial"), 201).json()
        assert r["status"] == "ACEITO"
        d = esperar(marina.post("integracao", f"/competencias/{nov}/transmitir/esocial"), 409).json()
        assert d["erro"] == "envio_duplicado"
        return f"1º envio ACEITO, protocolo {r['protocolo']}; 2º envio recusado (409): «{d['mensagem']}»"

    @passo("Analista", "10. Simula falha na DCTFWeb e reenvia")
    def _():
        f = esperar(marina.post("integracao", f"/competencias/{nov}/transmitir/dctfweb", params={"simular_falha": "true"}), 201).json()
        assert f["status"] == "REJEITADO" and f["reenvio_liberado"]
        r = esperar(marina.post("integracao", f"/competencias/{nov}/transmitir/dctfweb"), 201).json()
        assert r["status"] == "ACEITO"
        return f"falha simulada: {f['status']} («{f['mensagem']}»); reenvio: {r['status']}, protocolo {r['protocolo']}"

    @passo("Analista", "11. Na integração contábil, para na rubrica sem conta")
    def _():
        r = esperar(marina.post("integracao", f"/competencias/{nov}/contabil"), 400).json()
        assert r["erro"] == "rubricas_sem_conta"
        hist = marina.get("integracao", f"/competencias/{nov}/integracoes", params={"tipo": "CONTABIL"}).json()
        assert not any(h["status"] == "ACEITO" for h in hist)
        return f"interrompida: {r['mensagem']} (nenhum registro ACEITO gravado)"

    @passo("Analista", "12. Gera a remessa excluindo o colaborador sem dados bancários")
    def _():
        recusa = esperar(marina.post("integracao", f"/competencias/{nov}/remessa", json={"padrao": "CNAB"}), 409).json()
        assert recusa["erro"] == "sem_dados_bancarios"
        faltando = [c["nome"] for c in recusa["detalhes"]["colaboradores"]]
        ok = esperar(marina.post("integracao", f"/competencias/{nov}/remessa", json={"padrao": "CNAB", "excluir_sem_dados": True}), 201).json()
        arq = esperar(marina.get("integracao", f"/competencias/{nov}/remessa/arquivo"), 200)
        return (f"sem excluir: bloqueada, lista {faltando}; excluindo: {ok['status']}, {ok['pagamentos']} pagamento(s), total R$ {ok['remessa']['valor_total']}, "
                f"arquivo de {len(arq.content.splitlines())} linhas (cabeçalho + detalhes + trailer)")

    @passo("Analista", "13. Analisa as solicitações pendentes")
    def _():
        fila = esperar(marina.get("portal", "/solicitacoes", params={"status": "PENDENTE", "tamanho": 50}), 200).json()["itens"]
        por = {(i["colaborador"], i["tipo"]): i["id_solicitacao"] for i in fila}
        a = esperar(marina.post("portal", f"/solicitacoes/{por[('Camila Duarte', 'FERIAS')]}/analisar", json={"decisao": "APROVAR"}), 200).json()
        sem_motivo = marina.post("portal", f"/solicitacoes/{por[('Ana Souza', 'FERIAS')]}/analisar", json={"decisao": "REPROVAR"})
        assert sem_motivo.status_code == 422
        b = esperar(marina.post("portal", f"/solicitacoes/{por[('Ana Souza', 'FERIAS')]}/analisar", json={"decisao": "REPROVAR", "observacao": "Período coincide com a campanha de fim de ano"}), 200).json()
        c = esperar(marina.post("portal", f"/solicitacoes/{por[('Carlos Almeida', 'ATESTADO')]}/analisar", json={"decisao": "APROVAR"}), 200).json()
        return (f"{len(fila)} pendentes na fila; Camila (férias): {a['status']} e afastamento criado={a['afastamento_criado']}; Ana (férias): reprovar sem motivo → 422, com motivo → {b['status']}; "
                f"Carlos (atestado): {c['status']} e afastamento criado={c['afastamento_criado']}")

    @passo("Analista", "14. Tenta demitir o colaborador com estabilidade e recebe o alerta")
    def _():
        pat = next(c["id_colaborador"] for c in marina.get("cadastro", "/colaboradores", params={"busca": "Patrícia"}).json()["itens"])
        r = esperar(marina.post("cadastro", f"/colaboradores/{pat}/demitir", json={"data_demissao": "2026-11-30", "motivo_demissao": "Reestruturação"}), 409).json()
        assert r["erro"] == "estabilidade_vigente"
        situ = marina.get("cadastro", f"/colaboradores/{pat}").json()["situacao"]
        assert situ == "ATIVO"
        return f"alerta: «{r['mensagem']}» (colaboradora segue {situ}; só desliga ao reenviar com confirmar_estabilidade=true)"

    print("\n=== COLABORADOR (bruno.martins) ===")

    @passo("Colaborador", "1. Vê os holerites (só de competências fechadas) e baixa o PDF")
    def _():
        lista = esperar(bruno.get("folha", "/meus-holerites"), 200).json()
        status = {c["id_competencia"]: c["status"] for c in marina.get("folha", "/competencias").json()}
        assert lista and all(status[x["id_competencia"]] == "FECHADA" for x in lista)
        pdf = esperar(bruno.get("documentos", f"/meu-holerite/{lista[0]['id_competencia']}/pdf"), 200)
        assert pdf.content.startswith(b"%PDF")
        return f"competências visíveis: {[x['mes_ano'] for x in lista]} (todas FECHADAS); PDF de {lista[0]['mes_ano']} com {len(pdf.content)} bytes"

    @passo("Colaborador", "2. Pede férias, testando primeiro um período inválido")
    def _():
        ini = HOJE + timedelta(days=40)
        ruim = bruno.post("portal", "/minhas-ferias", json={"data_inicio": ini.isoformat(), "data_fim": (ini + timedelta(days=2)).isoformat()})
        assert ruim.status_code == 400
        ok = esperar(bruno.post("portal", "/minhas-ferias", json={"data_inicio": ini.isoformat(), "data_fim": (ini + timedelta(days=13)).isoformat()}), 201).json()
        saldo = bruno.get("portal", "/minhas-ferias").json()["saldo"]["saldo_dias"]
        return f"período de 3 dias recusado: «{ruim.json()['mensagem']}»; período de 14 dias: {ok['status']} (saldo agora {saldo} dias)"

    @passo("Colaborador", "3. Envia um atestado em PDF, testando primeiro um arquivo inválido")
    def _():
        ruim = bruno.post("portal", "/meus-atestados", data={"data_inicio": "2026-11-18", "data_fim": "2026-11-19"}, files={"arquivo": ("exame.exe", b"MZ...", "application/octet-stream")})
        assert ruim.status_code == 422
        ok = esperar(bruno.post("portal", "/meus-atestados", data={"data_inicio": "2026-11-18", "data_fim": "2026-11-19"}, files={"arquivo": ("atestado.pdf", PDF, "application/pdf")}), 201).json()
        return f"arquivo .exe recusado (422): «{ruim.json()['mensagem']}»; PDF aceito: {ok['status']} ({ok['dias']} dias)"

    @passo("Colaborador", "4. Vê 'Meus dados' em modo somente leitura")
    def _():
        d = esperar(bruno.get("portal", "/meus-dados"), 200).json()
        tentativas = [bruno.req(m, "portal", "/meus-dados", json={"telefone": "x"}).status_code for m in ("PUT", "POST", "PATCH")]
        assert all(t in (404, 405) for t in tentativas)
        return f"{d['nome_completo']} ({d['matricula']}, {d['cargo']}); tentativas de alterar (PUT/POST/PATCH) → HTTP {tentativas}"

    ok = sum(1 for r in RESULTADOS if r[2])
    print(f"\n=== RESULTADO: {ok}/{len(RESULTADOS)} passos OK ===")
    return 0 if ok == len(RESULTADOS) else 1


if __name__ == "__main__":
    sys.exit(main())
