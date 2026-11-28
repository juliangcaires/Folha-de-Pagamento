"""Chamadas entre serviços (ex.: o cadastro_service pede ao auth_service para criar/inativar usuário)."""
from __future__ import annotations

from typing import Any

import httpx

from .config import PORTAS


def chamar(servico: str, metodo: str, caminho: str, token: str, json: Any = None, timeout: float = 5.0) -> tuple[bool, Any]:
    """Chama ``/api/<servico><caminho>`` repassando o JWT de quem fez a requisição.
    Devolve ``(ok, corpo)``; nunca levanta exceção (o serviço de destino pode estar fora do ar)."""
    try:
        r = httpx.request(metodo, f"http://127.0.0.1:{PORTAS[servico]}/api/{servico}{caminho}", json=json, timeout=timeout,
                          headers={"Authorization": f"Bearer {token}"})
    except httpx.HTTPError as e:
        return False, {"mensagem": f"Serviço '{servico}' indisponível ({type(e).__name__})."}
    try:
        corpo = r.json()
    except ValueError:
        corpo = {}
    return r.is_success, corpo
