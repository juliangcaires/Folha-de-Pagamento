"""RN7: toda escrita grava log de auditoria. Guarda estática: nenhum endpoint de escrita pode esquecer o log."""
import ast
from pathlib import Path

SERVICOS = Path(__file__).resolve().parents[2] / "services"
# Funções auxiliares que gravam o log por dentro (gravar_novo/gravar_alteracao do cadastro etc.).
AUXILIARES_COM_LOG = {"gravar_novo", "gravar_alteracao", "gravar_novo_com_rubricas", "_definir_ativo", "_concluir_ponto", "executar_calculo"}
# Endpoints de escrita que, POR REGRA, não gravam log.
ISENTOS = {
    ("auth_service", "login"),       # autenticação: não altera dados
    ("folha_service", "simular"),    # "simular nunca grava nada, nem log" (plano 3.5)
}
CHAMADAS_DE_LOG = {"log", "log_e_commit", "registrar_log"}


def _endpoints_de_escrita():
    for arq in sorted(SERVICOS.glob("*_service/routers/*.py")):
        arvore = ast.parse(arq.read_text(encoding="utf-8"))
        for no in ast.walk(arvore):
            if not isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in no.decorator_list:
                if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) and dec.func.attr in ("post", "put", "patch", "delete") \
                        and isinstance(dec.func.value, ast.Name) and dec.func.value.id == "router":
                    yield arq.parent.parent.name, no


def _grava_log(no) -> bool:
    for x in ast.walk(no):
        if isinstance(x, ast.Call):
            f = x.func
            nome = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if nome in CHAMADAS_DE_LOG or nome in AUXILIARES_COM_LOG:
                return True
    return False


def test_todo_endpoint_de_escrita_grava_log():
    sem_log = [f"{servico}.{no.name}" for servico, no in _endpoints_de_escrita() if (servico, no.name) not in ISENTOS and not _grava_log(no)]
    assert not sem_log, f"Endpoints de escrita sem log de auditoria (RN7): {sem_log}"


def test_a_guarda_enxerga_os_endpoints():
    nomes = {f"{s}.{n.name}" for s, n in _endpoints_de_escrita()}
    assert len(nomes) > 60 and "cadastro_service.admitir" in nomes and "folha_service.fechar" in nomes and "integracao_service.transmitir" in nomes
