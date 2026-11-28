"""Manter Certificado Digital (Administrador). A senha é guardada CRIPTOGRAFADA (Fernet) e nunca vai para o log."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy import select

from common.auth import Contexto, exige_perfil
from common.config import carregar_config
from common.cripto import criptografar
from common.erros import ErroNegocio, ErroValidacao
from common.modelos import CertificadoDigital, Empresa, linha_para_dict
from common.tempo import hoje

from ..routers.transmissoes import _certificado_dict

router = APIRouter()
ADMIN = exige_perfil("ADMINISTRADOR")
TAM_MAX = 2 * 1024 * 1024


def _linha(c: CertificadoDigital, atual_id: int | None, emp: str | None = None) -> dict:
    d = linha_para_dict(c, excluir=("senha_criptografada",))
    dias = (c.validade - hoje()).days
    return {**d, "empresa": emp, "situacao": "VIGENTE" if c.id_certificado == atual_id else "SUBSTITUIDO", "valido": dias >= 0, "dias_restantes": dias}


@router.get("/empresas")
def empresas(ctx: Contexto = Depends(ADMIN)):
    return [{"id_empresa": e.id_empresa, "nome_empresa": e.nome_empresa} for e in ctx.sessao.scalars(select(Empresa).where(Empresa.ativo.is_(True)).order_by(Empresa.nome_empresa))]


@router.get("/certificado/status")
def status(id_empresa: int, ctx: Contexto = Depends(exige_perfil("ANALISTA", "ADMINISTRADOR"))):
    """Situação do certificado da empresa (leitura: usada também pela Central de transmissões do Analista)."""
    e = ctx.sessao.get(Empresa, id_empresa)
    return {**_certificado_dict(ctx.sessao, id_empresa), "empresa": e.nome_empresa if e else None}


@router.get("/certificados")
def listar(id_empresa: int | None = None, ctx: Contexto = Depends(ADMIN)):
    q = select(CertificadoDigital, Empresa.nome_empresa).join(Empresa, Empresa.id_empresa == CertificadoDigital.id_empresa).order_by(CertificadoDigital.id_certificado.desc())
    if id_empresa:
        q = q.where(CertificadoDigital.id_empresa == id_empresa)
    linhas = ctx.sessao.execute(q).all()
    atual: dict[int, int] = {}
    for c, _ in linhas:  # primeiro de cada empresa (id mais alto) = vigente
        atual.setdefault(c.id_empresa, c.id_certificado)
    return [_linha(c, atual[c.id_empresa], e) for c, e in linhas]


@router.post("/certificados", status_code=201)
async def cadastrar(id_empresa: int = Form(...), tipo: str = Form(...), validade: date = Form(...), senha: str = Form(default=""),
                    arquivo: UploadFile | None = File(default=None), ctx: Contexto = Depends(ADMIN)):
    emp = ctx.sessao.get(Empresa, id_empresa)
    if emp is None:
        raise ErroValidacao("Empresa não encontrada.", campos={"id_empresa": "Selecione a empresa."})
    if tipo not in ("A1", "A3"):
        raise ErroValidacao("Tipo inválido. Use A1 ou A3.", campos={"tipo": "Escolha A1 ou A3."})
    conteudo = await arquivo.read(TAM_MAX + 1) if arquivo else b""
    nome = (arquivo.filename or "") if arquivo else ""
    if not conteudo:
        raise ErroValidacao("Anexe o arquivo do certificado digital (.pfx ou .p12).", campos={"arquivo": "Arquivo obrigatório."})
    if not nome.lower().endswith((".pfx", ".p12")) or len(conteudo) > TAM_MAX:
        raise ErroValidacao("O arquivo informado não é um certificado digital válido (.pfx ou .p12, até 2 MB).", campos={"arquivo": "Certificado inválido (.pfx ou .p12, até 2 MB)."})
    if len(senha) < 4:
        raise ErroValidacao("Informe a senha do certificado (mínimo de 4 caracteres).", campos={"senha": "Senha obrigatória."})
    if validade < hoje():
        raise ErroNegocio("Certificado vencido: informe um certificado dentro do prazo de validade. Nada foi armazenado.", campos={"validade": "Certificado vencido."}, codigo="certificado_vencido")
    anterior = ctx.sessao.scalar(select(CertificadoDigital).where(CertificadoDigital.id_empresa == id_empresa).order_by(CertificadoDigital.id_certificado.desc()))
    cert = CertificadoDigital(id_empresa=id_empresa, tipo=tipo, nome_arquivo="pendente", senha_criptografada=criptografar(senha), validade=validade)
    ctx.sessao.add(cert)
    ctx.sessao.flush()
    seguro = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in nome)[:120]
    cert.nome_arquivo = f"cert_{cert.id_certificado}_{seguro}"
    pasta = carregar_config().storage_dir / "certificados"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / cert.nome_arquivo).write_bytes(conteudo)
    ctx.sessao.flush()
    acao = f"{'Substituiu' if anterior else 'Cadastrou'} o certificado digital {tipo} de '{emp.nome_empresa}' (validade {validade:%d/%m/%Y})"
    ctx.log("Manter Certificado Digital", acao, linha_para_dict(anterior) if anterior else None, linha_para_dict(cert))
    ctx.commit()
    return _linha(cert, cert.id_certificado, emp.nome_empresa)
