"""Data e hora no fuso de Brasília (sem tzinfo, como o MySQL guarda)."""
from __future__ import annotations

from datetime import date, datetime

from .config import FUSO


def agora() -> datetime:
    return datetime.now(FUSO).replace(tzinfo=None, microsecond=0)


def hoje() -> date:
    return agora().date()
