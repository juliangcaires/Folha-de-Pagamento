"""folha_service (porta 8003): competência, eventos, motor de cálculo, simulação, validação e fechamento."""
from common.app import criar_app

from .routers import calculo, competencias, eventos, meus

app = criar_app("folha_service", "/api/folha")
for r in (competencias.router, eventos.router, calculo.router, meus.router):
    app.include_router(r, prefix="/api/folha", tags=["folha"])
