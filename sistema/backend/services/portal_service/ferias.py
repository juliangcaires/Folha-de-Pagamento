"""Regras de férias (plano, seção 3.6) como funções PURAS, testáveis sem banco.

- Direito adquirido: 12 meses desde a admissão. Cada período aquisitivo completo dá 30 dias.
- Saldo do período = 30 − dias já aprovados (gozo + abono) − dias pendentes de análise.
- Fracionamento em até 3 períodos, um com 14 dias ou mais e os demais com 5 dias ou mais.
- Abono pecuniário: converte 10 dias do saldo em dinheiro.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta

DIAS_POR_PERIODO = 30
ABONO_DIAS = 10
MAX_FRACOES = 3
MIN_FRACAO = 5
MIN_FRACAO_LONGA = 14


def somar_meses(d: date, meses: int) -> date:
    m = d.month - 1 + meses
    ano, mes = d.year + m // 12, m % 12 + 1
    return date(ano, mes, min(d.day, calendar.monthrange(ano, mes)[1]))


def dias(inicio: date, fim: date) -> int:
    return (fim - inicio).days + 1


def sobrepoe(i1: date, f1: date | None, i2: date, f2: date | None) -> bool:
    return i1 <= (f2 or date.max) and i2 <= (f1 or date.max)


@dataclass
class Periodo:
    inicio: date
    fim: date  # último dia do período aquisitivo

    @property
    def concessivo_ate(self) -> date:
        """Prazo para gozar: 12 meses depois do fim do período aquisitivo."""
        return somar_meses(self.fim, 12)


def periodos_completos(admissao: date, hoje: date) -> list[Periodo]:
    out, n = [], 1
    while somar_meses(admissao, 12 * n) <= hoje:
        out.append(Periodo(somar_meses(admissao, 12 * (n - 1)), somar_meses(admissao, 12 * n) - timedelta(days=1)))
        n += 1
    return out


@dataclass
class Saldo:
    direito: bool
    motivo: str | None
    periodo: Periodo | None
    saldo_dias: int = 0           # disponível para novos pedidos (já descontados os pendentes)
    dias_aprovados: int = 0       # gozo + abono já aprovados no período
    dias_pendentes: int = 0
    periodos_usados: int = 0      # fracionamentos já aprovados/pendentes no período
    dias_das_fracoes: list[int] = field(default_factory=list)
    periodos_completos: int = 0


def calcular_saldo(admissao: date, hoje: date, ferias_aprovadas: list[tuple[date, date]], abonos_aprovados: int,
                   ferias_pendentes: list[tuple[date, date, bool]], ativo: bool = True) -> Saldo:
    """``ferias_aprovadas``: afastamentos de férias; ``abonos_aprovados``: nº de solicitações aprovadas com abono;
    ``ferias_pendentes``: (início, fim, abono) ainda em análise."""
    if not ativo:
        return Saldo(False, "Somente colaboradores com vínculo ativo podem solicitar férias.", None)
    comp = periodos_completos(admissao, hoje)
    if not comp:
        liberado = somar_meses(admissao, 12)
        return Saldo(False, f"Você ainda não completou o período aquisitivo de 12 meses (disponível a partir de {liberado:%d/%m/%Y}).", None)
    consumido = sum(dias(i, f) for i, f in ferias_aprovadas) + ABONO_DIAS * abonos_aprovados
    # FIFO: os dias aprovados abatem do período mais antigo primeiro.
    idx = next((k for k, _ in enumerate(comp) if consumido < DIAS_POR_PERIODO * (k + 1)), len(comp) - 1)
    periodo = comp[idx]
    usados_no_periodo = max(0, min(DIAS_POR_PERIODO, consumido - DIAS_POR_PERIODO * idx))
    pend = sum(dias(i, f) + (ABONO_DIAS if ab else 0) for i, f, ab in ferias_pendentes)
    fracoes = [dias(i, f) for i, f in ferias_aprovadas if i >= periodo.inicio] + [dias(i, f) for i, f, _ in ferias_pendentes if i >= periodo.inicio]
    saldo = max(0, DIAS_POR_PERIODO - usados_no_periodo - pend)
    return Saldo(True, None, periodo, saldo, usados_no_periodo, pend, len(fracoes), fracoes, len(comp))


class PedidoInvalido(Exception):
    def __init__(self, mensagem: str, campo: str = "data_inicio"):
        super().__init__(mensagem)
        self.mensagem, self.campo = mensagem, campo


def validar_pedido(s: Saldo, inicio: date, fim: date, abono: bool, hoje: date,
                   ocupados: list[tuple[date, date | None]]) -> int:
    """Valida o pedido contra as regras de concessão. Devolve os dias solicitados ou levanta ``PedidoInvalido``."""
    if not s.direito:
        raise PedidoInvalido(s.motivo or "Você não tem direito a férias no momento.")
    if fim < inicio:
        raise PedidoInvalido("O fim das férias não pode ser anterior ao início.", "data_fim")
    if inicio < hoje:
        raise PedidoInvalido("O início das férias deve ser hoje ou uma data futura.")
    n = dias(inicio, fim)
    if n < MIN_FRACAO:
        raise PedidoInvalido(f"Cada período de férias deve ter no mínimo {MIN_FRACAO} dias (você pediu {n}).", "data_fim")
    if n > DIAS_POR_PERIODO:
        raise PedidoInvalido(f"O período não pode passar de {DIAS_POR_PERIODO} dias.", "data_fim")
    necessario = n + (ABONO_DIAS if abono else 0)
    if necessario > s.saldo_dias:
        extra = f" (incluindo {ABONO_DIAS} dias de abono)" if abono else ""
        raise PedidoInvalido(f"Saldo insuficiente: você pediu {necessario} dias{extra} e tem {s.saldo_dias} disponível(is).", "data_fim")
    for i, f in ocupados:
        if sobrepoe(inicio, fim, i, f):
            raise PedidoInvalido("O período solicitado coincide com afastamento, licença, férias ou outra solicitação já registrados.")
    fracoes = s.dias_das_fracoes + [n]
    if len(fracoes) > MAX_FRACOES:
        raise PedidoInvalido(f"As férias podem ser fracionadas em no máximo {MAX_FRACOES} períodos por período aquisitivo.")
    restante = s.saldo_dias - necessario
    if not any(x >= MIN_FRACAO_LONGA for x in fracoes) and (len(fracoes) == MAX_FRACOES or restante < MIN_FRACAO_LONGA):
        raise PedidoInvalido(f"No fracionamento, um dos períodos deve ter {MIN_FRACAO_LONGA} dias ou mais.", "data_fim")
    return n
