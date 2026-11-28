"""Consulta ao log de auditoria (somente leitura) e comparação antes → depois."""
from __future__ import annotations

from typing import Any

from common.modelos import LogAuditoria, Usuario

# Funcionalidades que compõem o histórico CADASTRAL de um colaborador (consulta filtrada do log).
FUNC_CADASTRAIS = ("Manter Colaborador", "Registrar admissão/demissão", "Manter Dependente", "Manter Pensão Alimentícia", "Manter Benefício",
                   "Manter Afastamento/Licença", "Manter Estabilidade Provisória")

ROTULO_CAMPO = {
    "nome_completo": "Nome completo", "cpf": "CPF", "rg": "Documento de identidade", "data_nascimento": "Data de nascimento", "endereco": "Endereço residencial",
    "telefone": "Telefone", "email": "E-mail", "data_admissao": "Data de admissão", "salario": "Salário", "jornada_trabalho": "Jornada", "banco": "Banco",
    "agencia": "Agência", "conta": "Conta", "chave_pix": "Chave PIX", "situacao": "Situação", "data_demissao": "Data de demissão", "motivo_demissao": "Motivo da demissão",
    "id_cargo": "Cargo (id)", "id_cct": "Convenção (id)", "id_empresa": "Empresa (id)", "matricula": "Matrícula",
}


def _igual(a: Any, b: Any) -> bool:
    """``"5000.00"`` (Decimal serializado) e ``5000`` são o mesmo valor: não é alteração."""
    if a == b:
        return True
    try:
        from decimal import Decimal
        return not isinstance(a, bool) and not isinstance(b, bool) and Decimal(str(a)) == Decimal(str(b))
    except Exception:  # noqa: BLE001
        return False


def comparar(antes: dict | None, depois: dict | None) -> list[dict[str, Any]]:
    """Lista de ``{campo, rotulo, antes, depois}`` só com o que mudou (inclusão: tudo vira "depois"; exclusão: tudo vira "antes")."""
    antes, depois = antes if isinstance(antes, dict) else {}, depois if isinstance(depois, dict) else {}
    saida = []
    for k in sorted(set(antes) | set(depois)):
        a, d = antes.get(k), depois.get(k)
        if not _igual(a, d) and not isinstance(a, (dict, list)) and not isinstance(d, (dict, list)):
            saida.append({"campo": k, "rotulo": ROTULO_CAMPO.get(k, k.replace("_", " ").capitalize()), "antes": a, "depois": d})
    return saida


def linha(l: LogAuditoria, usuario: str | None, login: str | None = None) -> dict:
    return {"id_log": l.id_log, "data_hora": l.data_hora, "usuario": usuario, "login": login, "id_usuario": l.id_usuario, "ip": l.endereco_ip,
            "funcionalidade": l.funcionalidade, "acao": l.acao_realizada}


def detalhe(l: LogAuditoria, usuario: str | None, login: str | None) -> dict:
    return {**linha(l, usuario, login), "dados_anteriores": l.dados_anteriores, "dados_novos": l.dados_novos, "alteracoes": comparar(l.dados_anteriores, l.dados_novos)}


__all__ = ["FUNC_CADASTRAIS", "comparar", "linha", "detalhe", "Usuario"]
