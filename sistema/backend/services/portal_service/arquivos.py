"""Armazenamento e validação dos atestados (arquivos mockados em ``storage/atestados``)."""
from __future__ import annotations

import uuid
from pathlib import Path

from common.config import carregar_config
from common.erros import ErroValidacao, NaoEncontrado

TAMANHO_MAX = 5 * 1024 * 1024  # 5 MB
EXTENSOES = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}
_ASSINATURAS = {".pdf": (b"%PDF",), ".jpg": (b"\xff\xd8\xff",), ".jpeg": (b"\xff\xd8\xff",), ".png": (b"\x89PNG\r\n\x1a\n",)}


def validar_arquivo(nome: str | None, conteudo: bytes) -> str:
    """Valida formato (PDF, JPG ou PNG), tamanho (até 5 MB) e o conteúdo real do arquivo. Devolve a extensão."""
    if not nome or not conteudo:
        raise ErroValidacao("O arquivo do atestado é obrigatório.", campos={"arquivo": "Anexe o atestado (PDF, JPG ou PNG, até 5 MB)."})
    ext = Path(nome).suffix.lower()
    if ext not in EXTENSOES:
        raise ErroValidacao("Formato de arquivo não aceito. Envie PDF, JPG ou PNG.", campos={"arquivo": "Formato não aceito (use PDF, JPG ou PNG)."})
    if len(conteudo) > TAMANHO_MAX:
        raise ErroValidacao("O arquivo é maior que 5 MB. Envie um arquivo menor.", campos={"arquivo": "Arquivo maior que 5 MB."})
    if not any(conteudo.startswith(a) for a in _ASSINATURAS[ext]):
        raise ErroValidacao("O conteúdo do arquivo não corresponde ao formato informado.", campos={"arquivo": "Arquivo corrompido ou com extensão falsa."})
    return ext


def salvar(ext: str, conteudo: bytes) -> str:
    """Grava o arquivo e devolve o caminho relativo guardado em ``solicitacao_autoatendimento.arquivo``."""
    pasta = carregar_config().storage_dir / "atestados"
    pasta.mkdir(parents=True, exist_ok=True)
    nome = f"{uuid.uuid4().hex}{ext}"
    (pasta / nome).write_bytes(conteudo)
    return f"atestados/{nome}"


def caminho_seguro(relativo: str | None) -> Path:
    """Resolve o caminho dentro de ``storage`` (bloqueia ``..`` e caminhos absolutos)."""
    raiz = carregar_config().storage_dir.resolve()
    if not relativo:
        raise NaoEncontrado("Esta solicitação não possui anexo.")
    p = (raiz / relativo).resolve()
    if raiz not in p.parents or not p.is_file():
        raise NaoEncontrado("Arquivo não encontrado.")
    return p
