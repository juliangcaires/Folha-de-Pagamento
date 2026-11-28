from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Qtd = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
Valor = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]


class CompetenciaIn(BaseModel):
    id_empresa: int
    mes_ano: str

    @field_validator("mes_ano")
    @classmethod
    def _fmt(cls, v: str) -> str:
        v = v.strip()
        if not re.fullmatch(r"(0[1-9]|1[0-2])/(20\d{2})", v):
            raise ValueError("Use o formato MM/AAAA (ex.: 11/2026).")
        return v


class EventoIn(BaseModel):
    id_colaborador: int
    id_rubrica: int
    data_evento: date
    quantidade: Qtd | None = None
    valor: Valor | None = None
    observacao: str | None = Field(default=None, max_length=200)
    status: Literal["PENDENTE", "APROVADO", "REVISAR"] = "PENDENTE"

    @field_validator("observacao")
    @classmethod
    def _obs(cls, v):
        return (v or "").strip() or None

    @model_validator(mode="after")
    def _regras(self):
        if self.quantidade is None and self.valor is None:
            raise ValueError("Informe a quantidade ou o valor do evento.")
        if self.status == "REVISAR" and not self.observacao:
            raise ValueError("A observação é obrigatória ao marcar o lançamento como REVISAR.")
        return self


class StatusEventoIn(BaseModel):
    status: Literal["PENDENTE", "APROVADO", "REVISAR"]
    observacao: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _obs(self):
        self.observacao = (self.observacao or "").strip() or None
        if self.status == "REVISAR" and not self.observacao:
            raise ValueError("A observação é obrigatória ao marcar o lançamento como REVISAR.")
        return self


class EventoExtra(BaseModel):
    id_colaborador: int
    id_rubrica: int
    quantidade: Qtd | None = None
    valor: Valor | None = None

    @model_validator(mode="after")
    def _qv(self):
        if self.quantidade is None and self.valor is None:
            raise ValueError("Informe a quantidade ou o valor do evento.")
        return self


class SimulacaoIn(BaseModel):
    reajuste_percentual: Annotated[Decimal, Field(ge=-100, le=1000, max_digits=7, decimal_places=2)] | None = None
    eventos_extras: list[EventoExtra] = []
    colaboradores: list[int] = []
