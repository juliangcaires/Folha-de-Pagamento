"""documentos_service (porta 8005): holerite e documentos legais em PDF, guias, relatórios e exportação."""
from common.app import criar_app

from .routers import guias, holerite, legais, relatorios

app = criar_app("documentos_service", "/api/documentos")
for r in (holerite.router, legais.router, guias.router, relatorios.router):
    app.include_router(r, prefix="/api/documentos", tags=["documentos"])
