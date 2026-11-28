"""Texto da memória de cálculo de cada rubrica, montado a partir do que está gravado em ``holerite_item``.

Serve tanto para o resultado recém-calculado quanto para holerites já gravados (mesmas regras, mesma redação).
"""
from __future__ import annotations

from decimal import Decimal

from common.dinheiro import D

from .. import config as cfg
from .modelos import FaixaTabela
from .motor import faixa_irrf


def br(v: Decimal | float | int | str | None, casas: int = 2) -> str:
    if v is None:
        return "—"
    n = D(v)
    return f"{n:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def sem_zeros(v: Decimal | float | int | str | None) -> str:
    """10.00 -> '10'; 7.50 -> '7,5'."""
    if v is None:
        return "—"
    n = D(v).normalize()
    casas = max(0, -n.as_tuple().exponent)
    return br(n, casas)


def unidade(codigo: str, referencia) -> str | None:
    if referencia is None:
        return None
    if codigo in ("001", "007", "101"):
        return "dias"
    if codigo in cfg.MULTIPLICADOR_HORA:
        return "h"
    if codigo in ("103", "104", "105", "201"):
        return "%"
    return None


def memoria(codigo: str, referencia, valor, h: dict, irrf: list[FaixaTabela]) -> dict:
    """``h`` = bases do holerite (base_inss, base_irrf, base_fgts, total_proventos, valor_inss). Devolve {formula, nota}."""
    ref = D(referencia) if referencia is not None else None
    v = D(valor)
    if codigo == "001":
        return {"formula": f"Salário ÷ 30 × {sem_zeros(ref)} dias", "nota": "Valor contratual proporcional aos dias trabalhados."}
    if codigo in cfg.MULTIPLICADOR_HORA and ref:
        mult = cfg.MULTIPLICADOR_HORA[codigo]
        hora = v / (ref * mult)
        return {"formula": f"valor-hora R$ {br(hora)} × {sem_zeros(mult)} × {sem_zeros(ref)} h",
                "nota": "Adicional aplicado sobre a hora normal (salário ÷ horas mensais)."}
    if codigo == "007":
        return {"formula": f"Salário ÷ 30 × {sem_zeros(ref)} dias de férias", "nota": "Dias de férias saem do salário base."}
    if codigo == "008":
        return {"formula": "1/3 da rubrica 007 (Férias)", "nota": "Adicional constitucional de férias."}
    if codigo == "101" and ref:
        return {"formula": f"Salário ÷ 30 × {sem_zeros(ref)} dia(s) de falta", "nota": "Desconto proporcional; reduz as bases de INSS, IRRF e FGTS."}
    if codigo == "102":
        return {"formula": f"Σ (base por faixa × alíquota da faixa) · base R$ {br(h.get('base_inss'))}",
                "nota": "Tabela progressiva: cada faixa incide só sobre a parte da base que cai nela, até o teto."}
    if codigo == "103":
        base = D(h.get("base_irrf"))
        fx = faixa_irrf(base, irrf)
        if fx:
            return {"formula": f"{br(base)} × {sem_zeros(fx.aliquota)}% − {br(fx.deducao)}",
                    "nota": f"Base: bruta − INSS − dependentes − pensão = R$ {br(base)}."}
        return {"formula": f"Base R$ {br(base)}", "nota": None}
    if codigo == "104":
        if ref is not None:
            return {"formula": f"(proventos − INSS) × {sem_zeros(ref)}%", "nota": "Pensão alimentícia percentual; reduz a base do IRRF."}
        return {"formula": "Valor fixo da pensão", "nota": "Reduz a base do IRRF."}
    if codigo == "105" and ref is not None:
        return {"formula": f"{sem_zeros(ref)}% do salário base", "nota": "Vale-transporte."}
    if codigo in ("106", "107"):
        return {"formula": "Valor fixo do benefício", "nota": None}
    if codigo == "201":
        return {"formula": f"{br(h.get('base_fgts'))} × {sem_zeros(ref or cfg.ALIQUOTA_FGTS)}%", "nota": "Encargo patronal, sem efeito no líquido."}
    return {"formula": "Valor informado no lançamento" if ref is None else f"Lançamento · referência {sem_zeros(ref)}", "nota": None}
