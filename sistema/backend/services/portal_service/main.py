"""portal_service (porta 8004): autoatendimento do colaborador e análise de solicitações pelo Analista."""
from common.app import criar_app

from .routers import analise, portal

app = criar_app("portal_service", "/api/portal")
for r in (portal.router, analise.router):
    app.include_router(r, prefix="/api/portal", tags=["portal"])
