"""integracao_service (porta 8006): transmissões, ponto, financeiro, contábil, remessa bancária e certificado digital (simulados)."""
from common.app import criar_app

from .routers import certificado, ponto_remessa, transmissoes

app = criar_app("integracao_service", "/api/integracao")
for r in (transmissoes.router, ponto_remessa.router, certificado.router):
    app.include_router(r, prefix="/api/integracao", tags=["integração"])
