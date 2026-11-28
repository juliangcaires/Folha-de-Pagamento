"""Regras comuns das integrações simuladas (plano, seção 3.7)."""
from __future__ import annotations

import hashlib
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from common.auth import Contexto
from common.erros import Conflito, ErroNegocio, NaoEncontrado
from common.modelos import CertificadoDigital, Competencia, Integracao
from common.tempo import agora, hoje

ROTULO = {"ESOCIAL": "eSocial", "DCTFWEB": "DCTFWeb", "FGTS_DIGITAL": "FGTS Digital", "PONTO": "Ponto eletrônico", "FINANCEIRO": "Sistema Financeiro",
          "CONTABIL": "Sistema Contábil", "BANCARIO": "Sistema Bancário"}
PREFIXO = {"ESOCIAL": "ESO", "DCTFWEB": "DCT", "FGTS_DIGITAL": "FGT", "PONTO": "PTO", "FINANCEIRO": "FIN", "CONTABIL": "CTB", "BANCARIO": "BCO"}
FUNC = {"ESOCIAL": "Transmitir eSocial", "DCTFWEB": "Transmitir DCTFWeb", "FGTS_DIGITAL": "Transmitir FGTS Digital", "PONTO": "Importar ponto eletrônico",
        "FINANCEIRO": "Integrar dados financeiros", "CONTABIL": "Integrar dados contábeis", "BANCARIO": "Gerar remessa bancária"}
GOVERNAMENTAIS = ("ESOCIAL", "DCTFWEB", "FGTS_DIGITAL")
# Críticas mockadas devolvidas quando se simula falha (o envio fica disponível para reenvio).
CRITICAS = {
    "ESOCIAL": ("REJEITADO", "Crítica 1234: o CPF de um trabalhador diverge da base do CPF (simulado). Corrija e reenvie."),
    "DCTFWEB": ("REJEITADO", "Crítica 5021: valor de contribuição previdenciária divergente do apurado (simulado). Corrija e reenvie."),
    "FGTS_DIGITAL": ("REJEITADO", "Crítica 7003: base de cálculo do FGTS inconsistente (simulado). Corrija e reenvie."),
    "PONTO": ("FALHA", "Sistema de Ponto Eletrônico indisponível (simulado). Tente novamente em instantes."),
    "FINANCEIRO": ("FALHA", "Sistema Financeiro indisponível (simulado). Novo envio liberado."),
    "CONTABIL": ("FALHA", "Sistema Contábil recusou o lote (simulado). Novo envio liberado."),
    "BANCARIO": ("FALHA", "Sistema Bancário indisponível (simulado). Nova geração liberada."),
}


def competencia(ctx: Contexto, id_: int, travar: bool = False) -> Competencia:
    q = select(Competencia).where(Competencia.id_competencia == id_)
    c = ctx.sessao.scalar(q.with_for_update() if travar else q)
    if c is None:
        raise NaoEncontrado("Competência não encontrada.")
    return c


def exigir_fechada(c: Competencia, o_que: str) -> None:
    if c.status != "FECHADA":
        raise ErroNegocio(f"Competência aberta: {o_que} só é permitido(a) com a folha fechada.", codigo="competencia_aberta")


def exigir_aberta(c: Competencia, o_que: str = "a importação de ponto") -> None:
    if c.status == "FECHADA":
        raise ErroNegocio(f"Competência fechada: {o_que} só é permitida em competência aberta.", codigo="competencia_fechada")


def certificado_atual(sessao: Session, id_empresa: int) -> CertificadoDigital | None:
    """O certificado vigente é o cadastrado por último (as substituições ficam no histórico)."""
    return sessao.scalar(select(CertificadoDigital).where(CertificadoDigital.id_empresa == id_empresa).order_by(CertificadoDigital.id_certificado.desc()))


def exigir_certificado_valido(sessao: Session, id_empresa: int) -> CertificadoDigital:
    cert = certificado_atual(sessao, id_empresa)
    if cert is None or cert.validade < hoje():
        raise ErroNegocio("Certificado digital ausente ou vencido.", codigo="certificado_invalido")
    return cert


def exigir_sem_aceito(sessao: Session, c: Competencia, tipo: str) -> None:
    ok = sessao.scalar(select(Integracao).where(Integracao.id_competencia == c.id_competencia, Integracao.tipo == tipo, Integracao.status == "ACEITO"))
    if ok is not None:
        raise Conflito(f"Duplicidade: já existe envio ACEITO de {ROTULO[tipo]} para a competência {c.mes_ano} (protocolo {ok.protocolo}). Não é possível reenviar.",
                       codigo="envio_duplicado", detalhes={"protocolo": ok.protocolo})


def assinatura(texto: str) -> str:
    """Assinatura digital SIMULADA (hash do conteúdo): nada é assinado de verdade."""
    return hashlib.sha256(texto.encode()).hexdigest()[:24].upper()


def registrar(ctx: Contexto, c: Competencia, tipo: str, simular_falha: bool, mensagem_ok: str) -> Integracao:
    """Grava o retorno mockado em ``integracao`` (ACEITO com protocolo, ou REJEITADO/FALHA com crítica) na transação atual."""
    status, critica = CRITICAS[tipo] if simular_falha else ("ACEITO", mensagem_ok)
    i = Integracao(id_competencia=c.id_competencia, id_usuario=ctx.usuario.id_usuario, tipo=tipo, data_hora=agora(), status=status, mensagem=critica[:500])
    ctx.sessao.add(i)
    ctx.sessao.flush()
    if status == "ACEITO":
        i.protocolo = f"{PREFIXO[tipo]}-{c.mes_ano[3:]}{c.mes_ano[:2]}-{i.id_integracao:06d}"
        ctx.sessao.flush()
    return i


def dict_integracao(i: Integracao, usuario: str | None = None) -> dict:
    return {"id_integracao": i.id_integracao, "id_competencia": i.id_competencia, "tipo": i.tipo, "rotulo": ROTULO[i.tipo], "data_hora": i.data_hora, "status": i.status,
            "protocolo": i.protocolo, "mensagem": i.mensagem, "usuario": usuario}
