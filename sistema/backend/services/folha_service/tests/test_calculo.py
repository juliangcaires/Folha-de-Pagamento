"""Testes do motor de cálculo com valores conferidos à mão (comentados em cada teste).

Tabelas de referência 2025 (as mesmas do seed):
  INSS  0–1.518,00 7,5% · –2.793,88 9% · –4.190,83 12% · –8.157,41 14% (teto)
  IRRF  até 2.428,80 isento · –2.826,65 7,5% (ded. 182,16) · –3.751,05 15% (394,16) · –4.664,68 22,5% (675,49) · acima 27,5% (908,73)
  Dedução por dependente 189,59 · FGTS 8% · horas mensais 220 · salário-dia = salário ÷ 30
"""
from datetime import date
from decimal import Decimal as D

import pytest

from folha_service.calculo.memoria import memoria
from folha_service.calculo.modelos import (AfastamentoIn, BeneficioIn, ColaboradorIn, ContextoCalculo, EventoIn, FaixaTabela, PensaoIn,
                                           RubricaInfo)
from folha_service.calculo.motor import (calcular_colaborador, calcular_folha, elegivel, horas_mensais, inss_progressivo, irrf_valor,
                                         valor_do_evento)

INSS = [FaixaTabela(D("0"), D("1518.00"), D("7.5")), FaixaTabela(D("1518.01"), D("2793.88"), D("9")),
        FaixaTabela(D("2793.89"), D("4190.83"), D("12")), FaixaTabela(D("4190.84"), D("8157.41"), D("14"))]
IRRF = [FaixaTabela(D("0"), D("2428.80"), D("0"), D("0")), FaixaTabela(D("2428.81"), D("2826.65"), D("7.5"), D("182.16")),
        FaixaTabela(D("2826.66"), D("3751.05"), D("15"), D("394.16")), FaixaTabela(D("3751.06"), D("4664.68"), D("22.5"), D("675.49")),
        FaixaTabela(D("4664.69"), None, D("27.5"), D("908.73"))]

# (codigo, nome, natureza, incide inss/irrf/fgts)
_R = [("001", "Salário base", "PROVENTO", 1, 1, 1), ("002", "Horas extras 50%", "PROVENTO", 1, 1, 1), ("003", "Horas extras 100%", "PROVENTO", 1, 1, 1),
      ("004", "Adicional noturno", "PROVENTO", 1, 1, 1), ("005", "Comissão", "PROVENTO", 1, 1, 1), ("007", "Férias", "PROVENTO", 1, 1, 1),
      ("008", "1/3 de férias", "PROVENTO", 1, 1, 1), ("101", "Faltas", "DESCONTO", 1, 1, 1), ("102", "INSS", "DESCONTO", 0, 0, 0),
      ("103", "IRRF", "DESCONTO", 0, 0, 0), ("104", "Pensão", "DESCONTO", 0, 0, 0), ("105", "VT", "DESCONTO", 0, 0, 0),
      ("106", "VR", "DESCONTO", 0, 0, 0), ("107", "Saúde", "DESCONTO", 0, 0, 0), ("201", "FGTS", "INFORMATIVA", 0, 0, 0)]
RUB = {c: RubricaInfo(i + 1, c, n, nat, bool(a), bool(b), bool(f)) for i, (c, n, nat, a, b, f) in enumerate(_R)}


def ctx(mes=11, ano=2026):
    return ContextoCalculo(ano=ano, mes=mes, rubricas=RUB, inss=INSS, irrf=IRRF, deducao_dependente=D("189.59"), aliquota_fgts=D("8"))


def colab(salario, **kw):
    base = dict(id_colaborador=1, nome="Fulano", salario=D(str(salario)), jornada_texto="220 h/mês", data_admissao=date(2020, 1, 1),
                data_demissao=None, situacao="ATIVO")
    base.update(kw)
    return ColaboradorIn(**base)


def evento(codigo, qtd=None, valor=None):
    return EventoIn(RUB[codigo].id_rubrica, D(str(qtd)) if qtd is not None else None, D(str(valor)) if valor is not None else None)


def item(res, codigo):
    return next((i for i in res.itens if i.codigo == codigo), None)


# ----------------------------------------------------------------------------- INSS
@pytest.mark.parametrize("base,esperado", [
    ("1000.00", "75.00"),     # 1ª faixa: 1.000 × 7,5% = 75,00
    ("1518.00", "113.85"),    # limite da 1ª faixa: 1.518 × 7,5% = 113,85
    ("2000.00", "157.23"),    # 113,85 + (2.000 − 1.518) × 9% = 113,85 + 43,38
    ("3500.00", "313.41"),    # 113,85 + 114,8292 + (3.500 − 2.793,88) × 12% = 84,7344 -> 313,4136
    ("5000.00", "509.60"),    # 113,85 + 114,8292 + 167,634 + (5.000 − 4.190,83) × 14% = 113,2838 -> 509,5970 (arredonda só no final)
    ("9000.00", "951.63"),    # acima do teto: 113,85 + 114,8292 + 167,634 + (8.157,41 − 4.190,83) × 14% = 555,3212 -> 951,6344
])
def test_inss_progressivo_por_faixa(base, esperado):
    assert inss_progressivo(D(base), INSS) == D(esperado)


def test_inss_nao_passa_do_teto():
    assert inss_progressivo(D("50000"), INSS) == inss_progressivo(D("8157.41"), INSS) == D("951.63")


# ----------------------------------------------------------------------------- IRRF
def test_irrf_isento():
    # Salário 2.000: INSS 157,23; base IRRF 1.842,77 <= 2.428,80 -> isento
    r = calcular_colaborador(colab(2000), ctx())
    assert r.valor_inss == D("157.23") and r.base_irrf == D("1842.77") and r.valor_irrf == D("0.00")
    assert item(r, "103") is None


def test_irrf_faixa_maxima():
    # Salário 10.000: INSS 951,63 (teto); base IRRF 9.048,37; × 27,5% = 2.488,30175 − 908,73 = 1.579,57175 -> 1.579,57
    r = calcular_colaborador(colab(10000), ctx())
    assert r.valor_inss == D("951.63") and r.base_irrf == D("9048.37") and r.valor_irrf == D("1579.57")


def test_irrf_prototipo_ana():
    # Print 03 do protótipo: 5.409,09 de proventos -> INSS 566,87; base 4.842,22 × 27,5% − 908,73 = 422,88
    assert inss_progressivo(D("5409.09"), INSS) == D("566.87")
    assert irrf_valor(D("4842.22"), IRRF) == D("422.88")


def test_irrf_com_dependentes_e_pensao():
    # Salário 5.000, 2 dependentes de IRRF, pensão 20%.
    # INSS 509,60 · pensão = (5.000 − 509,60) × 20% = 898,08 · dependentes = 2 × 189,59 = 379,18
    # base IRRF = 5.000 − 509,60 − 379,18 − 898,08 = 3.213,14 -> faixa 15%: 481,971 − 394,16 = 87,811 -> 87,81
    r = calcular_colaborador(colab(5000, dependentes_irrf=2,
                                   pensao=PensaoIn("PERCENTUAL", D("20"), date(2025, 1, 1), None)), ctx())
    assert item(r, "104").valor == D("898.08")
    assert r.base_irrf == D("3213.14") and r.valor_irrf == D("87.81")
    # líquido = 5.000 − (509,60 + 898,08 + 87,81) = 3.504,51
    assert r.total_descontos == D("1495.49") and r.valor_liquido == D("3504.51")


def test_pensao_valor_fixo_e_fora_da_vigencia():
    r = calcular_colaborador(colab(3000, pensao=PensaoIn("VALOR", D("500"), date(2025, 1, 1), None)), ctx())
    assert item(r, "104").valor == D("500.00") and item(r, "104").referencia is None
    fora = calcular_colaborador(colab(3000, pensao=PensaoIn("VALOR", D("500"), date(2025, 1, 1), date(2026, 10, 31))), ctx())
    inativa = calcular_colaborador(colab(3000, pensao=PensaoIn("VALOR", D("500"), date(2025, 1, 1), None, ativo=False)), ctx())
    assert item(fora, "104") is None and item(inativa, "104") is None


# ----------------------------------------------------------------------- eventos
def test_horas_extras_50_e_100():
    # Salário 2.200 -> valor-hora 2.200 ÷ 220 = 10,00. HE 50%: 10 h × 10 × 1,5 = 150,00. HE 100%: 4 h × 10 × 2 = 80,00
    r = calcular_colaborador(colab(2200, eventos=[evento("002", 10), evento("003", 4)]), ctx())
    assert item(r, "002").valor == D("150.00") and item(r, "002").referencia == D("10.00")
    assert item(r, "003").valor == D("80.00")
    assert r.total_proventos == D("2430.00")  # 2.200 + 150 + 80


def test_hora_extra_arredondamento_do_prototipo():
    # Ana (print 03): 5.000 ÷ 220 × 1,5 × 10 h = 340,909090... -> 340,91
    assert valor_do_evento("002", D("10"), None, D("5000"), "220 h/mês") == D("340.91")


def test_adicional_noturno_e_comissao_valor_direto():
    # Adicional noturno: 22 h × 10 × 0,2 = 44,00 · Comissão: valor informado 850,00
    r = calcular_colaborador(colab(2200, eventos=[evento("004", 22), evento("005", valor=850)]), ctx())
    assert item(r, "004").valor == D("44.00") and item(r, "005").valor == D("850.00")


def test_jornada_de_180_horas_muda_o_valor_hora():
    # 1.800 ÷ 180 = 10,00 por hora (e não 1.800 ÷ 220)
    assert horas_mensais("180 h/mês") == D("180") and horas_mensais(None) == D("220") and horas_mensais("44 horas semanais") == D("220")
    assert valor_do_evento("002", D("10"), None, D("1800"), "180 h/mês") == D("150.00")


def test_faltas_descontam_e_reduzem_as_bases():
    # Salário 3.000: salário-dia 100. 2 faltas = 200,00 de desconto; base INSS = 3.000 − 200 = 2.800
    r = calcular_colaborador(colab(3000, eventos=[evento("101", 2)]), ctx())
    assert item(r, "101").valor == D("200.00")
    assert r.base_inss == D("2800.00") and r.base_fgts == D("2800.00")
    # INSS sobre 2.800: 113,85 + 114,8292 + (2.800 − 2.793,88) × 12% = 0,7344 -> 229,4136 -> 229,41
    assert r.valor_inss == D("229.41")


def test_eventos_da_mesma_rubrica_somam_em_um_item():
    r = calcular_colaborador(colab(2200, eventos=[evento("002", 3), evento("002", 2)]), ctx())
    assert len([i for i in r.itens if i.codigo == "002"]) == 1 and item(r, "002").valor == D("75.00") and item(r, "002").referencia == D("5.00")


def test_evento_sem_valor_vira_inconsistencia():
    r = calcular_colaborador(colab(2200, eventos=[evento("005")]), ctx())
    assert any("sem valor" in i for i in r.inconsistencias)


# ------------------------------------------------------------- proporcionalidade e férias
def test_admissao_no_meio_do_mes():
    # Admitido em 11/11/2026: 30 − 10 = 20 dias -> 3.000 ÷ 30 × 20 = 2.000,00
    r = calcular_colaborador(colab(3000, data_admissao=date(2026, 11, 11)), ctx())
    assert r.dias_trabalhados == 20 and item(r, "001").valor == D("2000.00") and item(r, "001").referencia == D("20")


def test_demissao_no_meio_do_mes():
    # Desligado em 15/10/2026: 15 dias -> 3.000 ÷ 30 × 15 = 1.500,00
    r = calcular_colaborador(colab(3000, situacao="DESLIGADO", data_demissao=date(2026, 10, 15)), ctx(mes=10))
    assert r.dias_trabalhados == 15 and item(r, "001").valor == D("1500.00")


def test_ferias_com_um_terco():
    # Salário 3.000, 10 dias de férias: salário base = 20 dias = 2.000 · 007 = 10 × 100 = 1.000 · 008 = 1.000 ÷ 3 = 333,33
    f = AfastamentoIn("FERIAS", date(2026, 11, 10), date(2026, 11, 19))
    r = calcular_colaborador(colab(3000, afastamentos=[f]), ctx())
    assert item(r, "001").valor == D("2000.00") and item(r, "007").valor == D("1000.00") and item(r, "008").valor == D("333.33")
    assert r.total_proventos == D("3333.33")


def test_licenca_nao_remunerada_desconta_dias_e_outros_afastamentos_nao_alteram():
    lic = AfastamentoIn("LICENCA_NAO_REMUNERADA", date(2026, 11, 1), date(2026, 11, 6))  # 6 dias -> 24 dias pagos = 2.400
    atestado = AfastamentoIn("ATESTADO", date(2026, 11, 20), date(2026, 11, 21))
    assert item(calcular_colaborador(colab(3000, afastamentos=[lic]), ctx()), "001").valor == D("2400.00")
    assert item(calcular_colaborador(colab(3000, afastamentos=[atestado]), ctx()), "001").valor == D("3000.00")


# ------------------------------------------------------------- benefícios, FGTS e totais
def test_vale_transporte_6_por_cento():
    # VT 6% de 2.000 = 120,00 (rubrica 105) · VR fixo 120,00 (106) · benefício encerrado antes da competência é ignorado
    bens = [BeneficioIn("VT", "Vale-transporte", "PERCENTUAL", D("6"), date(2026, 1, 1), None),
            BeneficioIn("VR", "Vale-refeição", "VALOR", D("120"), date(2026, 1, 1), None),
            BeneficioIn("SAUDE", "Plano de saúde", "VALOR", D("150"), date(2026, 1, 1), date(2026, 9, 30))]
    r = calcular_colaborador(colab(2000, beneficios=bens), ctx())
    assert item(r, "105").valor == D("120.00") and item(r, "105").referencia == D("6")
    assert item(r, "106").valor == D("120.00") and item(r, "107") is None


def test_fgts_oito_por_cento_nao_desconta():
    # Base FGTS 5.000 × 8% = 400,00; não entra nos descontos nem no líquido
    r = calcular_colaborador(colab(5000), ctx())
    assert r.base_fgts == D("5000.00") and r.valor_fgts == D("400.00") and item(r, "201").valor == D("400.00")
    assert r.total_descontos == D("509.60") + r.valor_irrf and r.valor_liquido == D("5000.00") - r.total_descontos


def test_liquido_negativo_e_detectado():
    # Salário 1.518 (INSS 113,85, sem IRRF) com pensão fixa de 2.000 -> líquido = 1.518 − 113,85 − 2.000 = −595,85
    r = calcular_colaborador(colab(1518, pensao=PensaoIn("VALOR", D("2000"), date(2025, 1, 1), None)), ctx())
    assert r.valor_liquido == D("-595.85")
    assert any("líquido negativo" in i for i in r.inconsistencias)


def test_totais_fecham_com_os_itens():
    bens = [BeneficioIn("VT", "VT", "PERCENTUAL", D("6"), date(2026, 1, 1), None)]
    r = calcular_colaborador(colab(4500, dependentes_irrf=1, eventos=[evento("002", 8), evento("101", 1)], beneficios=bens), ctx())
    prov = sum(i.valor for i in r.itens if i.natureza == "PROVENTO")
    desc = sum(i.valor for i in r.itens if i.natureza == "DESCONTO")
    assert r.total_proventos == prov and r.total_descontos == desc and r.valor_liquido == prov - desc


def test_rubrica_ausente_nao_derruba_o_calculo():
    sem = ContextoCalculo(2026, 11, {k: v for k, v in RUB.items() if k != "102"}, INSS, IRRF, D("189.59"), D("8"))
    r = calcular_colaborador(colab(3000), sem)
    assert any("102" in i for i in r.inconsistencias) and r.valor_inss > 0 and item(r, "102") is None


# ------------------------------------------------------------------- elegibilidade
def test_elegibilidade():
    p, u = date(2026, 11, 1), date(2026, 11, 30)
    assert elegivel("ATIVO", date(2020, 1, 1), None, p, u)
    assert elegivel("ATIVO", date(2026, 11, 30), None, p, u)          # admitido no último dia
    assert not elegivel("ATIVO", date(2026, 12, 1), None, p, u)       # admitido depois
    assert elegivel("DESLIGADO", date(2020, 1, 1), date(2026, 11, 15), p, u)   # desligado dentro do mês
    assert not elegivel("DESLIGADO", date(2020, 1, 1), date(2026, 10, 15), p, u)  # desligado antes
    assert not elegivel("INATIVO", date(2020, 1, 1), None, p, u)
    todos = [colab(1000, id_colaborador=1), colab(1000, id_colaborador=2, situacao="INATIVO")]
    assert [r.id_colaborador for r in calcular_folha(todos, ctx())] == [1]


# ------------------------------------------------------------------------ memória
def test_memoria_de_calculo_do_prototipo():
    r = calcular_colaborador(colab(5000, eventos=[evento("002", 10)]), ctx())
    h = {"base_inss": r.base_inss, "base_irrf": r.base_irrf, "base_fgts": r.base_fgts}
    m = memoria("002", item(r, "002").referencia, item(r, "002").valor, h, IRRF)
    assert m["formula"] == "valor-hora R$ 22,73 × 1,5 × 10 h"
    m103 = memoria("103", None, item(r, "103").valor, h, IRRF)
    assert "27,5%" in m103["formula"] and "908,73" in m103["formula"]
    assert memoria("201", D("8"), item(r, "201").valor, h, IRRF)["formula"].endswith("× 8%")
