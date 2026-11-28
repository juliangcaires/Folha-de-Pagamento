from datetime import datetime, timedelta, timezone

import pytest

from common.auth import conferir_senha, criar_token, decodificar_token, gerar_hash
from common.erros import NaoAutenticado
from common.modelos import Usuario


def _usuario():
    return Usuario(id_usuario=7, login="fulano", nome_usuario="Fulano", senha="x", perfil_acesso="ANALISTA", ativo=True)


def test_hash_bcrypt_nao_guarda_texto_puro():
    h = gerar_hash("segredo123")
    assert h != "segredo123" and h.startswith("$2")
    assert conferir_senha("segredo123", h)
    assert not conferir_senha("outra", h)
    assert not conferir_senha("x", "hash-invalido")


def test_jwt_ida_e_volta():
    dados = decodificar_token(criar_token(_usuario()))
    assert dados["sub"] == "7" and dados["perfil"] == "ANALISTA" and dados["login"] == "fulano"


def test_jwt_expira_em_8_horas():
    dados = decodificar_token(criar_token(_usuario()))
    assert dados["exp"] - dados["iat"] == 8 * 3600


def test_jwt_expirado_e_rejeitado():
    antigo = datetime.now(timezone.utc) - timedelta(hours=9)
    with pytest.raises(NaoAutenticado):
        decodificar_token(criar_token(_usuario(), agora=antigo))


def test_jwt_adulterado_e_rejeitado():
    token = criar_token(_usuario())
    with pytest.raises(NaoAutenticado):
        decodificar_token(token[:-3] + "abc")
    with pytest.raises(NaoAutenticado):
        decodificar_token("lixo")
