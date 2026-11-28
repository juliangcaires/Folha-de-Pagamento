"""Erros padronizados: corpo ``{ "erro": "<codigo>", "mensagem": "<texto>", "campos": {...} }``."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("folha")


class ErroApp(Exception):
    status = 400
    codigo = "regra_negocio"

    def __init__(self, mensagem: str, *, campos: dict[str, str] | None = None, codigo: str | None = None,
                 detalhes: Any = None):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.campos = campos or {}
        if codigo:
            self.codigo = codigo
        self.detalhes = detalhes


class ErroNegocio(ErroApp):
    status, codigo = 400, "regra_negocio"


class NaoAutenticado(ErroApp):
    status, codigo = 401, "nao_autenticado"


class SemPermissao(ErroApp):
    status, codigo = 403, "sem_permissao"


class NaoEncontrado(ErroApp):
    status, codigo = 404, "nao_encontrado"


class Conflito(ErroApp):
    status, codigo = 409, "conflito"


class ErroValidacao(ErroApp):
    status, codigo = 422, "validacao"


def corpo(erro: str, mensagem: str, campos: dict | None = None, detalhes: Any = None) -> dict:
    c: dict[str, Any] = {"erro": erro, "mensagem": mensagem, "campos": campos or {}}
    if detalhes is not None:
        c["detalhes"] = detalhes
    return c


_MSG_TIPOS = {
    "missing": "Campo obrigatório.",
    "string_too_short": "Campo obrigatório.",
    "string_too_long": "Texto maior que o permitido.",
    "int_parsing": "Informe um número inteiro.",
    "int_type": "Informe um número inteiro.",
    "decimal_parsing": "Informe um valor numérico.",
    "decimal_type": "Informe um valor numérico.",
    "float_parsing": "Informe um valor numérico.",
    "date_from_datetime_parsing": "Informe uma data válida.",
    "date_parsing": "Informe uma data válida (aaaa-mm-dd).",
    "date_type": "Informe uma data válida.",
    "bool_parsing": "Informe verdadeiro ou falso.",
    "greater_than": "O valor deve ser maior que o mínimo permitido.",
    "greater_than_equal": "O valor deve ser maior ou igual ao mínimo permitido.",
    "less_than_equal": "O valor deve ser menor ou igual ao máximo permitido.",
    "enum": "Valor inválido.",
    "literal_error": "Valor inválido.",
    "decimal_max_places": "Use no máximo 2 casas decimais.",
}


def _campos_pydantic(erros: list[dict]) -> dict[str, str]:
    campos: dict[str, str] = {}
    for e in erros:
        loc = [str(p) for p in e.get("loc", []) if p not in ("body", "query", "path")]
        nome = ".".join(loc) or "corpo"
        tipo = e.get("type", "")
        if tipo == "value_error":
            msg = str(e.get("msg", "")).removeprefix("Value error, ")
        else:
            msg = _MSG_TIPOS.get(tipo, "Valor inválido.")
        campos.setdefault(nome, msg)
    return campos


_UNIQUES = {
    "uq_empresa_cnpj": ("cnpj", "Já existe uma empresa com este CNPJ."),
    "uq_cargo_codigo": ("codigo", "Já existe um cargo com este código."),
    "uq_cargo_nome": ("nome_cargo", "Já existe um cargo com esta descrição."),
    "uq_rubrica_empresa_codigo": ("codigo", "Já existe uma rubrica com este código na empresa."),
    "uq_competencia_empresa_mes": ("mes_ano", "Esta competência já foi aberta para a empresa."),
    "uq_colaborador_cpf": ("cpf", "Já existe um colaborador com este CPF."),
    "uq_colaborador_empresa_matricula": ("matricula", "Já existe um colaborador com esta matrícula na empresa."),
    "uq_usuario_login": ("login", "Este login já está em uso."),
    "uq_usuario_colaborador": ("id_colaborador", "Este colaborador já possui usuário."),
    "uq_pensao_colaborador": ("id_colaborador", "O colaborador já possui pensão alimentícia (no máximo uma)."),
    "uq_remessa_competencia": ("id_competencia", "A competência já possui remessa bancária."),
    "uq_holerite_colab_comp": ("id_colaborador", "Já existe holerite deste colaborador na competência."),
}


def traduzir_integridade(exc: IntegrityError) -> ErroApp:
    texto = str(getattr(exc, "orig", exc))
    for chave, (campo, msg) in _UNIQUES.items():
        if chave in texto:
            return Conflito(msg, campos={campo: msg}, codigo="duplicidade")
    if "foreign key" in texto.lower():
        return Conflito("Operação não permitida: o registro está em uso ou referencia um registro inexistente.",
                        codigo="registro_em_uso")
    if "Duplicate entry" in texto:
        return Conflito("Já existe um registro com estes dados.", codigo="duplicidade")
    return ErroNegocio("Os dados informados violam uma restrição do banco de dados.")


def instalar_handlers(app: FastAPI) -> None:
    @app.exception_handler(ErroApp)
    async def _erro_app(_: Request, exc: ErroApp):
        return JSONResponse(jsonable_encoder(corpo(exc.codigo, exc.mensagem, exc.campos, exc.detalhes)), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validacao(_: Request, exc: RequestValidationError):
        campos = _campos_pydantic(list(exc.errors()))
        return JSONResponse(corpo("validacao", "Há campos obrigatórios não informados ou inválidos.", campos),
                            status_code=422)

    @app.exception_handler(IntegrityError)
    async def _integridade(_: Request, exc: IntegrityError):
        e = traduzir_integridade(exc)
        return JSONResponse(corpo(e.codigo, e.mensagem, e.campos), status_code=e.status)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        mapa = {401: "nao_autenticado", 403: "sem_permissao", 404: "nao_encontrado", 405: "metodo_nao_permitido"}
        msg = {404: "Recurso não encontrado.", 405: "Método não permitido."}.get(exc.status_code, str(exc.detail))
        return JSONResponse(corpo(mapa.get(exc.status_code, "erro"), msg), status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def _inesperado(_: Request, exc: Exception):
        log.exception("Erro inesperado", exc_info=exc)
        return JSONResponse(corpo("erro_interno", "Ocorreu um erro interno. Tente novamente."), status_code=500)
