"""Utilidades de dinheiro: sempre ``Decimal`` com ``ROUND_HALF_UP`` e 2 casas. Nunca ``float``."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any

ZERO = Decimal("0.00")
CENTAVO = Decimal("0.01")


def D(valor: Any) -> Decimal:
    """Converte para ``Decimal`` sem passar por ``float`` (``float`` entra pelo ``str``)."""
    if isinstance(valor, Decimal):
        return valor
    if valor is None or valor == "":
        return Decimal("0")
    return Decimal(str(valor))


def arredondar(valor: Any, casas: int = 2) -> Decimal:
    """Arredonda para ``casas`` decimais com ROUND_HALF_UP."""
    return D(valor).quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP)


def percentual(valor: Any, pct: Any) -> Decimal:
    """``valor × pct / 100`` arredondado (pct em pontos percentuais, ex.: 7.5)."""
    return arredondar(D(valor) * D(pct) / Decimal(100))


def soma(valores) -> Decimal:
    total = Decimal("0")
    for v in valores:
        total += D(v)
    return arredondar(total)


def formatar_brl(valor: Any) -> str:
    """``1234.5`` -> ``R$ 1.234,50``."""
    v = arredondar(valor)
    texto = f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'-' if v < 0 else ''}R$ {texto}"
