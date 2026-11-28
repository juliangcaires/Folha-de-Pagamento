"""Paginação padrão das listagens: ``?pagina=1&tamanho=20``."""
from __future__ import annotations

from math import ceil
from typing import Any

from fastapi import Query
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session


class Pagina:
    def __init__(self, pagina: int = Query(1, ge=1), tamanho: int = Query(20, ge=1, le=500)):
        self.pagina, self.tamanho = pagina, tamanho

    def aplicar(self, sessao: Session, consulta: Select, converter=None) -> dict[str, Any]:
        total = sessao.scalar(select(func.count()).select_from(consulta.order_by(None).subquery())) or 0
        linhas = sessao.execute(consulta.limit(self.tamanho).offset((self.pagina - 1) * self.tamanho)).all()
        itens = [converter(*l) if converter else l for l in linhas]
        return {"itens": itens, "pagina": self.pagina, "tamanho": self.tamanho, "total": total,
                "paginas": max(1, ceil(total / self.tamanho))}
