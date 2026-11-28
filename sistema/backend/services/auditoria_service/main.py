"""auditoria_service (porta 8007): consulta ao log de auditoria e histórico cadastral. Só leitura: nunca escreve."""
from common.app import criar_app

from .routers import consulta

app = criar_app("auditoria_service", "/api/auditoria")
app.include_router(consulta.router, prefix="/api/auditoria", tags=["auditoria"])
