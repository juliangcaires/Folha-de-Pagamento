"""cadastro_service (porta 8002): todos os "Manter" do Analista + admissão e demissão."""
from common.app import criar_app

from .routers import base, colaboradores, vinculos

app = criar_app("cadastro_service", "/api/cadastro")
for r in (base.router, colaboradores.router, vinculos.router):
    app.include_router(r, prefix="/api/cadastro", tags=["cadastro"])
