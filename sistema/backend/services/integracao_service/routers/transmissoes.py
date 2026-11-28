"""Transmitir eSocial, DCTFWeb e FGTS Digital; integrar dados financeiros e contábeis; status e histórico."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from common.auth import Contexto, exige_perfil
from common.erros import ErroNegocio
from common.modelos import Empresa, Integracao, RemessaBancaria, Usuario
from common.tempo import hoje

from .. import base, consolidacao

router = APIRouter()
ANALISTA = exige_perfil("ANALISTA")
TIPOS_URL = {"esocial": "ESOCIAL", "dctfweb": "DCTFWEB", "fgts": "FGTS_DIGITAL"}


def _certificado_dict(sessao, id_empresa: int) -> dict:
    cert = base.certificado_atual(sessao, id_empresa)
    if cert is None:
        return {"existe": False, "valido": False, "mensagem": "Certificado digital ausente."}
    dias = (cert.validade - hoje()).days
    return {"existe": True, "tipo": cert.tipo, "validade": cert.validade, "valido": dias >= 0, "dias_restantes": dias, "nome_arquivo": cert.nome_arquivo,
            "mensagem": "Certificado válido." if dias >= 0 else "Certificado vencido."}


@router.get("/competencias/{id_}/status")
def status(id_: int, ctx: Contexto = Depends(ANALISTA)):
    """Situação de cada integração da competência (cartões da Central de transmissões e da tela de integrações)."""
    c = base.competencia(ctx, id_)
    s = ctx.sessao
    saida = {}
    for tipo in base.ROTULO:
        ult = s.scalar(select(Integracao).where(Integracao.id_competencia == id_, Integracao.tipo == tipo).order_by(Integracao.id_integracao.desc()))
        aceito = s.scalar(select(func.count()).select_from(Integracao).where(Integracao.id_competencia == id_, Integracao.tipo == tipo, Integracao.status == "ACEITO")) > 0
        saida[tipo] = {"rotulo": base.ROTULO[tipo], "aceito": aceito, "ultimo": base.dict_integracao(ult) if ult else None,
                       "tentativas": s.scalar(select(func.count()).select_from(Integracao).where(Integracao.id_competencia == id_, Integracao.tipo == tipo))}
    t = consolidacao.totais(s, c)
    rem = s.scalar(select(RemessaBancaria).where(RemessaBancaria.id_competencia == id_))
    return {"competencia": c.mes_ano, "status_competencia": c.status, "integracoes": saida, "certificado": _certificado_dict(s, c.id_empresa),
            "trabalhadores": t["trabalhadores"], "remessa": ({"id_remessa": rem.id_remessa, "padrao": rem.padrao, "valor_total": rem.valor_total, "data_pagamento": rem.data_pagamento} if rem else None)}


@router.get("/competencias/{id_}/integracoes")
def historico(id_: int, tipo: str | None = None, ctx: Contexto = Depends(ANALISTA)):
    base.competencia(ctx, id_)
    q = select(Integracao, Usuario.nome_usuario).join(Usuario, Usuario.id_usuario == Integracao.id_usuario).where(Integracao.id_competencia == id_).order_by(Integracao.id_integracao.desc())
    if tipo:
        q = q.where(Integracao.tipo == tipo.upper())
    return [base.dict_integracao(i, u) for i, u in ctx.sessao.execute(q)]


@router.post("/competencias/{id_}/transmitir/{tipo_url}", status_code=201)
def transmitir(id_: int, tipo_url: str, simular_falha: bool = False, ctx: Contexto = Depends(ANALISTA)):
    tipo = TIPOS_URL.get(tipo_url)
    if tipo is None:
        raise ErroNegocio("Tipo de transmissão inválido. Use esocial, dctfweb ou fgts.")
    c = base.competencia(ctx, id_, travar=True)
    base.exigir_fechada(c, "a transmissão")
    cert = base.exigir_certificado_valido(ctx.sessao, c.id_empresa)
    base.exigir_sem_aceito(ctx.sessao, c, tipo)
    resumo = consolidacao.resumo_governamental(ctx.sessao, c, tipo)
    if not resumo.get("trabalhadores"):
        raise ErroNegocio("A competência não possui holerites para transmitir.")
    assin = base.assinatura(f"{tipo}|{c.mes_ano}|{cert.id_certificado}|{resumo}")
    i = base.registrar(ctx, c, tipo, simular_falha, f"Recibo aceito. {resumo['trabalhadores']} trabalhador(es) transmitido(s). Assinatura simulada {assin}.")
    ctx.log(base.FUNC[tipo], f"{base.FUNC[tipo]} da competência {c.mes_ano}: {i.status}" + (f" (protocolo {i.protocolo})" if i.protocolo else ""), None,
            {"id_competencia": id_, "tipo": tipo, "status": i.status, "protocolo": i.protocolo, "mensagem": i.mensagem, "resumo": resumo})
    ctx.commit()
    return {**base.dict_integracao(i, ctx.usuario.nome), "resumo": resumo, "assinatura": assin, "certificado": {"tipo": cert.tipo, "validade": cert.validade},
            "reenvio_liberado": i.status != "ACEITO"}


@router.get("/competencias/{id_}/financeiro/previa")
def previa_financeiro(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = base.competencia(ctx, id_)
    return consolidacao.financeiro(ctx.sessao, c)


@router.post("/competencias/{id_}/financeiro", status_code=201)
def integrar_financeiro(id_: int, simular_falha: bool = False, ctx: Contexto = Depends(ANALISTA)):
    c = base.competencia(ctx, id_, travar=True)
    base.exigir_fechada(c, "a integração financeira")
    base.exigir_sem_aceito(ctx.sessao, c, "FINANCEIRO")
    dados = consolidacao.financeiro(ctx.sessao, c)
    if not dados["trabalhadores"]:
        raise ErroNegocio("A competência não possui holerites.")
    i = base.registrar(ctx, c, "FINANCEIRO", simular_falha, f"Valores a pagar enviados: líquido R$ {dados['liquido_total']}, encargos R$ {dados['total_encargos']}, benefícios R$ {dados['beneficios']}.")
    ctx.log(base.FUNC["FINANCEIRO"], f"Integração financeira de {c.mes_ano}: {i.status}", None, {"id_competencia": id_, "status": i.status, "protocolo": i.protocolo, "dados": dados})
    ctx.commit()
    return {**base.dict_integracao(i, ctx.usuario.nome), "dados": dados, "reenvio_liberado": i.status != "ACEITO"}


@router.get("/competencias/{id_}/contabil/previa")
def previa_contabil(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = base.competencia(ctx, id_)
    lanc, pend, t = consolidacao.contabil(ctx.sessao, c)
    return {"lancamentos": lanc, "pendencias": pend, "totais": t}


@router.post("/competencias/{id_}/contabil", status_code=201)
def integrar_contabil(id_: int, simular_falha: bool = False, ctx: Contexto = Depends(ANALISTA)):
    c = base.competencia(ctx, id_, travar=True)
    base.exigir_fechada(c, "a integração contábil")
    base.exigir_sem_aceito(ctx.sessao, c, "CONTABIL")
    lanc, pend, tot = consolidacao.contabil(ctx.sessao, c)
    if pend:
        # Interrompe e lista as pendências, SEM gravar ACEITO. A tentativa interrompida fica só no log.
        ctx.log_e_commit(base.FUNC["CONTABIL"], f"Integração contábil de {c.mes_ano} interrompida: {len(pend)} rubrica(s) sem conta contábil", None,
                         {"id_competencia": id_, "pendencias": pend})
        nomes = ", ".join(f"{p['codigo']} - {p['rubrica']}" for p in pend)
        raise ErroNegocio(f"Integração interrompida: há rubricas sem conta contábil mapeada ({nomes}). Cadastre a conta em Rubricas e tente de novo.",
                          codigo="rubricas_sem_conta", detalhes={"pendencias": pend})
    i = base.registrar(ctx, c, "CONTABIL", simular_falha, f"{len(lanc)} lançamentos enviados. Débitos R$ {tot['debitos']} = créditos R$ {tot['creditos']}.")
    ctx.log(base.FUNC["CONTABIL"], f"Integração contábil de {c.mes_ano}: {i.status}", None, {"id_competencia": id_, "status": i.status, "protocolo": i.protocolo, "totais": tot, "lancamentos": len(lanc)})
    ctx.commit()
    return {**base.dict_integracao(i, ctx.usuario.nome), "lancamentos": lanc, "totais": tot, "reenvio_liberado": i.status != "ACEITO"}
