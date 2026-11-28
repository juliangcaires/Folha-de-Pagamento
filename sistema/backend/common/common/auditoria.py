"""Auditoria (RN7): ``registrar_log`` grava na MESMA transação da escrita.

Se a escrita falhar, o log não é gravado; se o log falhar, a escrita é desfeita
(o ``commit`` é único). Senhas nunca vão para o log: no lugar grava-se ``"***"``.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from .modelos import LogAuditoria
from .tempo import agora

_SIGILOSAS = ("senha", "password", "token", "segredo")


def _serializar(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if isinstance(obj, (bytes, bytearray)):
        return "<binário>"
    if isinstance(obj, set):
        return sorted(obj)
    return str(obj)


def _mascarar(valor: Any) -> Any:
    if isinstance(valor, dict):
        return {k: ("***" if any(s in str(k).lower() for s in _SIGILOSAS) and v is not None else _mascarar(v))
                for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_mascarar(v) for v in valor]
    return valor


def para_json(valor: Any) -> Any:
    """Prepara um valor para a coluna JSON: mascara senhas e serializa ``Decimal``/datas."""
    if valor is None:
        return None
    return json.loads(json.dumps(_mascarar(valor), default=_serializar, ensure_ascii=False))


def registrar_log(sessao: Session, usuario, ip: str | None, funcionalidade: str, acao: str,
                  antes: Any = None, depois: Any = None) -> LogAuditoria:
    """Adiciona o log à sessão (sem ``commit``). ``usuario`` precisa ter ``id_usuario``."""
    log = LogAuditoria(
        id_usuario=usuario.id_usuario,
        data_hora=agora(),
        endereco_ip=(ip or "")[:45] or None,
        funcionalidade=funcionalidade[:100],
        acao_realizada=acao[:200],
        dados_anteriores=para_json(antes),
        dados_novos=para_json(depois),
    )
    sessao.add(log)
    return log
