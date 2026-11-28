from __future__ import annotations

from datetime import date
from typing import Any

from common.auth import Contexto
from common.erros import NaoEncontrado
from common.modelos import Base, linha_para_dict


def exigir(ctx: Contexto, modelo: type[Base], id_: int, rotulo: str) -> Any:
    obj = ctx.sessao.get(modelo, id_)
    if obj is None:
        raise NaoEncontrado(f"{rotulo} não encontrado(a).")
    return obj


def gravar_novo(ctx: Contexto, obj: Base, funcionalidade: str, acao: str) -> dict:
    """Insere + log de auditoria na MESMA transação e confirma."""
    ctx.sessao.add(obj)
    ctx.sessao.flush()
    dados = linha_para_dict(obj)
    ctx.log(funcionalidade, acao, None, dados)
    ctx.commit()
    return dados


def gravar_alteracao(ctx: Contexto, obj: Base, novos: dict[str, Any], funcionalidade: str, acao: str) -> dict:
    antes = linha_para_dict(obj)
    for k, v in novos.items():
        setattr(obj, k, v)
    ctx.sessao.flush()
    depois = linha_para_dict(obj)
    ctx.log(funcionalidade, acao, antes, depois)
    ctx.commit()
    return depois


def sobrepoe(ini1: date, fim1: date | None, ini2: date, fim2: date | None) -> bool:
    """Intervalos fechados; ``fim`` nulo = sem término."""
    return ini1 <= (fim2 or date.max) and ini2 <= (fim1 or date.max)
