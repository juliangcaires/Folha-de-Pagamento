from decimal import Decimal

from common.dinheiro import D, arredondar, formatar_brl, percentual, soma


def test_arredonda_meio_para_cima():
    assert arredondar("2.675") == Decimal("2.68")  # float daria 2.67
    assert arredondar("0.005") == Decimal("0.01")
    assert arredondar("1.004") == Decimal("1.00")
    assert arredondar("-1.005") == Decimal("-1.01")


def test_float_entra_pelo_str():
    assert D(0.1) + D(0.2) == Decimal("0.3")


def test_percentual():
    assert percentual("1518.00", "7.5") == Decimal("113.85")
    assert percentual("100", "8") == Decimal("8.00")


def test_soma_exata():
    assert soma(["0.10", "0.20", "0.30"]) == Decimal("0.60")


def test_formatar_brl():
    assert formatar_brl("1234.5") == "R$ 1.234,50"
    assert formatar_brl(0) == "R$ 0,00"
    assert formatar_brl("-10") == "-R$ 10,00"
