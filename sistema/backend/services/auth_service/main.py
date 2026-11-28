"""auth_service (porta 8001): login, sessão e manutenção de usuários e perfis."""
from common.app import criar_app

from .routers import auth, usuarios

app = criar_app("auth_service", "/api/auth")
app.include_router(auth.router, prefix="/api/auth", tags=["autenticação"])
app.include_router(usuarios.router, prefix="/api/auth", tags=["usuários"])
