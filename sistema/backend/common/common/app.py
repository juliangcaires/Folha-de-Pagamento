"""Fábrica dos aplicativos FastAPI dos serviços (CORS, erros padronizados e ``/saude``)."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from .db import get_engine
from .erros import instalar_handlers


def criar_app(nome: str, prefixo: str) -> FastAPI:
    app = FastAPI(title=f"nexo RH & Folha · {nome}", docs_url=f"{prefixo}/docs", openapi_url=f"{prefixo}/openapi.json")
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                       allow_methods=["*"], allow_headers=["*"], allow_credentials=True)
    instalar_handlers(app)

    @app.get("/saude", tags=["saúde"])
    def saude():
        try:
            with get_engine().connect() as c:
                c.execute(text("SELECT 1"))
            banco = "ok"
        except Exception:  # noqa: BLE001
            banco = "indisponível"
        return {"servico": nome, "status": "ok", "banco": banco}

    return app
