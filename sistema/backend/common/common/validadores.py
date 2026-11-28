"""Validação e geração de CPF e CNPJ (dígitos verificadores)."""
from __future__ import annotations

import random
import re


def apenas_digitos(texto: str | None) -> str:
    return re.sub(r"\D", "", texto or "")


def _digito_cpf(digitos: str) -> str:
    soma = sum(int(d) * p for d, p in zip(digitos, range(len(digitos) + 1, 1, -1)))
    resto = (soma * 10) % 11
    return str(0 if resto == 10 else resto)


def cpf_valido(cpf: str | None) -> bool:
    c = apenas_digitos(cpf)
    if len(c) != 11 or c == c[0] * 11:
        return False
    d1 = _digito_cpf(c[:9])
    d2 = _digito_cpf(c[:9] + d1)
    return c[9:] == d1 + d2


def gerar_cpf(semente: int | None = None) -> str:
    rnd = random.Random(semente)
    while True:
        base = "".join(str(rnd.randint(0, 9)) for _ in range(9))
        if base == base[0] * 9:
            continue
        d1 = _digito_cpf(base)
        return base + d1 + _digito_cpf(base + d1)


_PESOS_CNPJ = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]


def _digito_cnpj(digitos: str) -> str:
    pesos = _PESOS_CNPJ[-len(digitos):]
    resto = sum(int(d) * p for d, p in zip(digitos, pesos)) % 11
    return str(0 if resto < 2 else 11 - resto)


def cnpj_valido(cnpj: str | None) -> bool:
    c = apenas_digitos(cnpj)
    if len(c) != 14 or c == c[0] * 14:
        return False
    d1 = _digito_cnpj(c[:12])
    d2 = _digito_cnpj(c[:12] + d1)
    return c[12:] == d1 + d2


def gerar_cnpj(semente: int | None = None) -> str:
    rnd = random.Random(semente)
    base = "".join(str(rnd.randint(0, 9)) for _ in range(8)) + "0001"
    d1 = _digito_cnpj(base)
    return base + d1 + _digito_cnpj(base + d1)


def formatar_cpf(cpf: str) -> str:
    c = apenas_digitos(cpf)
    return f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}" if len(c) == 11 else cpf


def formatar_cnpj(cnpj: str) -> str:
    c = apenas_digitos(cnpj)
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}" if len(c) == 14 else cnpj
