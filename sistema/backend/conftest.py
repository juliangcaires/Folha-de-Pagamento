"""Configuração comum dos testes: usa o schema ``folha_pagamento_teste`` (nunca o de desenvolvimento)."""
import os

# Precisa ser definido antes de qualquer import de ``common`` que abra conexão.
os.environ["DB_NAME"] = "folha_pagamento_teste"
os.environ.setdefault("BCRYPT_ROUNDS", "4")  # senhas mais rápidas nos testes

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def banco():
    """Schema de teste recriado UMA vez por sessão pelos scripts SQL do repositório
    (e, quando o seed existir, populado por ele)."""
    from common.sqlrunner import recriar_banco

    recriar_banco("folha_pagamento_teste")
    try:
        from seed import semear  # type: ignore
    except ImportError:  # fases iniciais: ainda não há seed
        semear = None
    if semear:
        semear("folha_pagamento_teste", recriar=False)
    return "folha_pagamento_teste"


@pytest.fixture()
def sessao(banco):
    from common.db import nova_sessao

    s = nova_sessao()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


def fazer_login(client, login: str, senha: str) -> dict:
    """Faz login pelo auth_service e devolve os cabeçalhos com o JWT."""
    from auth_service.main import app as app_auth
    from fastapi.testclient import TestClient

    r = TestClient(app_auth).post("/api/auth/login", json={"login": login, "senha": senha})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
