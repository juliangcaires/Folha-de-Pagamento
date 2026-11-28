"""Regras de férias (funções puras). Datas fixas: hoje = 21/11/2026."""
from datetime import date

import pytest

from portal_service.ferias import PedidoInvalido, calcular_saldo, periodos_completos, somar_meses, validar_pedido

HOJE = date(2026, 11, 21)


def saldo(adm="2024-03-04", aprov=(), abonos=0, pend=()):
    return calcular_saldo(date.fromisoformat(adm), HOJE, list(aprov), abonos, list(pend))


def d(s):
    return date.fromisoformat(s)


def test_soma_de_meses_respeita_fim_de_mes():
    assert somar_meses(date(2024, 1, 31), 1) == date(2024, 2, 29)
    assert somar_meses(date(2024, 2, 29), 12) == date(2025, 2, 28)


def test_direito_adquirido_exige_12_meses():
    s = saldo(adm="2026-05-12")
    assert not s.direito and "12 meses" in s.motivo and "12/05/2027" in s.motivo
    ok = saldo(adm="2025-11-21")  # completou 12 meses exatamente hoje
    assert ok.direito and ok.saldo_dias == 30
    assert not saldo(adm="2025-11-22").direito


def test_periodos_aquisitivos_da_ana():
    p = periodos_completos(date(2024, 3, 4), HOJE)
    assert [(x.inicio, x.fim) for x in p] == [(date(2024, 3, 4), date(2025, 3, 3)), (date(2025, 3, 4), date(2026, 3, 3))]
    assert p[1].concessivo_ate == date(2027, 3, 3)  # print 14: "Programe suas férias até 03/03/2027"


def test_saldo_abate_ferias_aprovadas_no_periodo_mais_antigo():
    s = saldo(aprov=[(d("2025-06-02"), d("2025-06-16"))])  # 15 dias
    assert s.saldo_dias == 15 and s.periodo.inicio == d("2024-03-04") and s.dias_aprovados == 15
    cheio = saldo(aprov=[(d("2025-06-02"), d("2025-07-01"))])  # 30 dias: fecha o 1º período, o 2º fica cheio
    assert cheio.periodo.inicio == d("2025-03-04") and cheio.saldo_dias == 30


def test_pendentes_reservam_saldo_e_abono_conta():
    s = saldo(pend=[(d("2026-12-15"), d("2027-01-03"), False)])  # 20 dias pendentes
    assert s.saldo_dias == 10 and s.dias_pendentes == 20
    com_abono = saldo(abonos=1)
    assert com_abono.saldo_dias == 20


def test_pedido_valido_e_saldo_depois():
    s = saldo()
    assert validar_pedido(s, d("2026-12-15"), d("2027-01-03"), False, HOJE, []) == 20   # prototype: 20 dias, saldo restante 10


def test_periodo_invalido_mensagens():
    s = saldo()
    casos = [
        (("2026-12-20", "2026-12-10", False), "anterior"),
        (("2026-11-01", "2026-11-20", False), "futura"),
        (("2026-12-01", "2026-12-04", False), "mínimo 5 dias"),
        (("2026-12-01", "2027-01-15", False), "não pode passar de 30"),
    ]
    for (i, f, ab), trecho in casos:
        with pytest.raises(PedidoInvalido, match=trecho):
            validar_pedido(s, d(i), d(f), ab, HOJE, [])


def test_saldo_insuficiente_com_abono():
    s = saldo()
    # 25 dias + 10 de abono = 35 > 30
    with pytest.raises(PedidoInvalido, match="Saldo insuficiente.*35 dias.*abono.*30"):
        validar_pedido(s, d("2026-12-01"), d("2026-12-25"), True, HOJE, [])
    # 20 dias + 10 de abono = 30 cabe exatamente
    assert validar_pedido(s, d("2026-12-01"), d("2026-12-20"), True, HOJE, []) == 20
    # com 20 dias pendentes só restam 10: pedir 15 estoura
    s2 = saldo(pend=[(d("2026-12-15"), d("2027-01-03"), False)])
    with pytest.raises(PedidoInvalido, match="Saldo insuficiente"):
        validar_pedido(s2, d("2027-02-01"), d("2027-02-15"), False, HOJE, [])


def test_periodo_nao_pode_coincidir_com_afastamento_ou_pendente():
    s = saldo()
    ocupados = [(d("2026-12-20"), d("2026-12-31"))]
    with pytest.raises(PedidoInvalido, match="coincide"):
        validar_pedido(s, d("2026-12-15"), d("2026-12-25"), False, HOJE, ocupados)
    assert validar_pedido(s, d("2026-12-01"), d("2026-12-19"), False, HOJE, ocupados) == 19
    # afastamento em aberto (sem término) bloqueia tudo depois do início
    with pytest.raises(PedidoInvalido, match="coincide"):
        validar_pedido(s, d("2027-03-01"), d("2027-03-10"), False, HOJE, [(d("2027-01-01"), None)])


def test_fracionamento_ate_3_periodos_um_com_14_dias():
    # 1ª fração de 10 dias: ok (restam 20, ainda dá para fazer uma de 14+)
    assert validar_pedido(saldo(), d("2026-12-01"), d("2026-12-10"), False, HOJE, []) == 10
    # já usou 10 e pede mais 10: restariam 10 e nenhum período teria 14 dias -> inválido
    s = saldo(aprov=[(d("2026-12-01"), d("2026-12-10"))])
    with pytest.raises(PedidoInvalido, match="14 dias ou mais"):
        validar_pedido(s, d("2027-02-01"), d("2027-02-10"), False, HOJE, [])
    # mas pedir 14+ resolve
    assert validar_pedido(s, d("2027-02-01"), d("2027-02-14"), False, HOJE, []) == 14
    # 3ª fração sem nenhuma de 14 dias é inválida; com 15 dias é válida
    s3 = saldo(aprov=[(d("2026-12-01"), d("2026-12-10")), (d("2027-01-04"), d("2027-01-08"))])  # 10 + 5
    with pytest.raises(PedidoInvalido, match="14 dias ou mais"):
        validar_pedido(s3, d("2027-03-01"), d("2027-03-05"), False, HOJE, [])
    assert validar_pedido(s3, d("2027-03-01"), d("2027-03-15"), False, HOJE, []) == 15
    # 4ª fração é recusada
    s4 = saldo(aprov=[(d("2026-12-01"), d("2026-12-14")), (d("2027-01-04"), d("2027-01-08")), (d("2027-02-01"), d("2027-02-05"))])  # 14+5+5, restam 6
    with pytest.raises(PedidoInvalido, match="no máximo 3"):
        validar_pedido(s4, d("2027-03-01"), d("2027-03-05"), False, HOJE, [])


def test_sem_direito_nao_pede():
    with pytest.raises(PedidoInvalido, match="12 meses"):
        validar_pedido(saldo(adm="2026-05-12"), d("2026-12-01"), d("2026-12-10"), False, HOJE, [])
