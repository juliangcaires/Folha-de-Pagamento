from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class FeriasIn(BaseModel):
    data_inicio: date
    data_fim: date
    abono_pecuniario: bool = False


class AnaliseIn(BaseModel):
    decisao: Literal["APROVAR", "REPROVAR"]
    observacao: str | None = Field(default=None, max_length=200)

    @field_validator("observacao")
    @classmethod
    def _obs(cls, v):
        return (v or "").strip() or None

    @model_validator(mode="after")
    def _regra(self):
        if self.decisao == "REPROVAR" and not self.observacao:
            raise ValueError("A reprovação exige uma observação com o motivo.")
        return self
