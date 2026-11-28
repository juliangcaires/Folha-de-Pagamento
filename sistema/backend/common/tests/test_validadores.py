from common.validadores import apenas_digitos, cnpj_valido, cpf_valido, gerar_cnpj, gerar_cpf


def test_cpf_valido_conhecido():
    assert cpf_valido("529.982.247-25")
    assert cpf_valido("52998224725")


def test_cpf_invalido():
    assert not cpf_valido("529.982.247-24")  # dígito verificador errado
    assert not cpf_valido("111.111.111-11")  # sequência repetida
    assert not cpf_valido("123")
    assert not cpf_valido(None)


def test_cnpj_valido_conhecido():
    assert cnpj_valido("11.222.333/0001-81")
    assert cnpj_valido("11222333000181")


def test_cnpj_invalido():
    assert not cnpj_valido("11.222.333/0001-82")
    assert not cnpj_valido("00000000000000")
    assert not cnpj_valido("")


def test_geradores_geram_documentos_validos():
    for i in range(200):
        assert cpf_valido(gerar_cpf(i))
        assert cnpj_valido(gerar_cnpj(i))


def test_apenas_digitos():
    assert apenas_digitos("123.456.789-09") == "12345678909"
