"""Importar ponto eletrônico (competência ABERTA) e gerar remessa bancária (competência FECHADA)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select

from common.auth import Contexto, exige_perfil
from common.config import carregar_config
from common.erros import Conflito, ErroNegocio, ErroValidacao, NaoEncontrado
from common.modelos import Integracao, RemessaBancaria, linha_para_dict
from common.tempo import hoje

from .. import base, ponto, remessa

router = APIRouter()
ANALISTA = exige_perfil("ANALISTA")
FUNC_PONTO = base.FUNC["PONTO"]
TAM_MAX_CSV = 2 * 1024 * 1024


# ----------------------------------------------------------------------------------------------- ponto
def _concluir_ponto(ctx: Contexto, c, origem: str, linhas: list[list[str]], simular_falha: bool) -> dict:
    if simular_falha:
        i = base.registrar(ctx, c, "PONTO", True, "")
        # Funcionalidade diferente: a falha NÃO alterou eventos, então não deve exigir recálculo na validação.
        ctx.log_e_commit(FUNC_PONTO + " (falha)", f"Importação de ponto de {c.mes_ano} falhou: sistema de ponto indisponível", None,
                         {"id_competencia": c.id_competencia, "status": i.status, "mensagem": i.mensagem})
        return {**base.dict_integracao(i, ctx.usuario.nome), "resumo": None, "reenvio_liberado": True}
    res = ponto.importar(ctx.sessao, c, linhas)
    ids = res.pop("ids_eventos")
    msg = f"{res['eventos_criados']} evento(s) criado(s) a partir de {res['linhas_lidas']} linha(s); {res['duplicados_ignorados']} duplicado(s) ignorado(s); {len(res['inconsistencias'])} inconsistência(s)."
    i = base.registrar(ctx, c, "PONTO", False, msg)
    ctx.log(FUNC_PONTO, f"Importou ponto eletrônico de {c.mes_ano} ({origem}): {res['eventos_criados']} evento(s)", None,
            {"id_competencia": c.id_competencia, "origem": origem, "protocolo": i.protocolo, **res, "ids_eventos": ids})
    ctx.commit()
    return {**base.dict_integracao(i, ctx.usuario.nome), "resumo": res, "reenvio_liberado": False}


@router.post("/competencias/{id_}/ponto/csv", status_code=201)
async def ponto_csv(id_: int, arquivo: UploadFile | None = File(default=None), simular_falha: bool = False, ctx: Contexto = Depends(ANALISTA)):
    c = base.competencia(ctx, id_, travar=True)
    base.exigir_aberta(c)
    linhas: list[list[str]] = []
    if not simular_falha:
        conteudo = await arquivo.read(TAM_MAX_CSV + 1) if arquivo else b""
        nome = (arquivo.filename or "") if arquivo else ""
        if not conteudo:
            raise ErroValidacao("Anexe o arquivo CSV do ponto.", campos={"arquivo": "Arquivo obrigatório (CSV)."})
        if not nome.lower().endswith((".csv", ".txt")):
            raise ErroValidacao("Formato não aceito. Envie um arquivo CSV (matricula_ou_cpf;data;he50;he100;faltas;adicional_noturno).", campos={"arquivo": "Use um arquivo .csv."})
        if len(conteudo) > TAM_MAX_CSV:
            raise ErroValidacao("O arquivo é maior que 2 MB.", campos={"arquivo": "Arquivo maior que 2 MB."})
        linhas = ponto.ler_csv(conteudo)
        if not linhas:
            raise ErroValidacao("O arquivo não tem nenhuma linha de dados.", campos={"arquivo": "Arquivo vazio."})
    return _concluir_ponto(ctx, c, "CSV", linhas, simular_falha)


@router.post("/competencias/{id_}/ponto/buscar", status_code=201)
def ponto_buscar(id_: int, simular_falha: bool = False, ctx: Contexto = Depends(ANALISTA)):
    """Modo 2: "buscar do sistema de ponto" (dados mockados e determinísticos)."""
    c = base.competencia(ctx, id_, travar=True)
    base.exigir_aberta(c)
    linhas = [] if simular_falha else ponto.mock_do_sistema_de_ponto(ctx.sessao, c)
    return _concluir_ponto(ctx, c, "sistema de ponto (mock)", linhas, simular_falha)


# --------------------------------------------------------------------------------------------- remessa
class RemessaIn(BaseModel):
    padrao: str = "CNAB"
    excluir_sem_dados: bool = False
    data_pagamento: date | None = None


def _rem(ctx: Contexto, id_: int) -> RemessaBancaria | None:
    return ctx.sessao.scalar(select(RemessaBancaria).where(RemessaBancaria.id_competencia == id_))


@router.get("/competencias/{id_}/remessa")
def obter_remessa(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = base.competencia(ctx, id_)
    r = _rem(ctx, id_)
    sem = {p: [{"id_colaborador": x.id_colaborador, "nome": x.nome_completo} for x in remessa.pagamentos(ctx.sessao, c, p)[1]] for p in ("CNAB", "PIX")}
    return {"remessa": linha_para_dict(r) if r else None, "sem_dados_bancarios": sem}


@router.post("/competencias/{id_}/remessa", status_code=201)
def gerar_remessa(id_: int, d: RemessaIn, simular_falha: bool = False, ctx: Contexto = Depends(ANALISTA)):
    if d.padrao not in ("CNAB", "PIX"):
        raise ErroValidacao("Padrão inválido. Use CNAB ou PIX.", campos={"padrao": "Escolha CNAB ou PIX."})
    c = base.competencia(ctx, id_, travar=True)
    base.exigir_fechada(c, "a remessa bancária")
    if _rem(ctx, id_) is not None:
        raise Conflito(f"A competência {c.mes_ano} já possui remessa bancária (no máximo uma por competência).", codigo="envio_duplicado")
    base.exigir_sem_aceito(ctx.sessao, c, "BANCARIO")
    ok, faltando = remessa.pagamentos(ctx.sessao, c, d.padrao)
    lista_faltando = [{"id_colaborador": x.id_colaborador, "nome": x.nome_completo} for x in faltando]
    if faltando and not d.excluir_sem_dados:
        raise Conflito(f"{len(faltando)} colaborador(es) sem dados bancários ({', '.join(x['nome'] for x in lista_faltando)}). Corrija os cadastros ou gere a remessa excluindo-os.",
                       codigo="sem_dados_bancarios", detalhes={"colaboradores": lista_faltando, "padrao": d.padrao})
    if not ok:
        raise ErroNegocio("Nenhum colaborador com dados bancários e líquido positivo para a remessa.")
    total = sum((v for _, v in ok), Decimal("0"))
    if simular_falha:
        i = base.registrar(ctx, c, "BANCARIO", True, "")
        ctx.log_e_commit(base.FUNC["BANCARIO"], f"Remessa bancária de {c.mes_ano} falhou (simulado)", None, {"id_competencia": id_, "status": i.status, "mensagem": i.mensagem})
        return {**base.dict_integracao(i, ctx.usuario.nome), "remessa": None, "reenvio_liberado": True}
    mes, ano = (int(x) for x in c.mes_ano.split("/"))
    pagamento = d.data_pagamento or date(ano + (mes == 12), 1 if mes == 12 else mes + 1, 5)
    r = RemessaBancaria(id_competencia=id_, padrao=d.padrao, valor_total=total, data_pagamento=pagamento)
    ctx.sessao.add(r)
    ctx.sessao.flush()
    texto = remessa.gerar_arquivo(ctx.sessao, c, d.padrao, ok)
    caminho = remessa.salvar(r.id_remessa, c, texto)
    excl = f" Excluídos por falta de dados bancários: {', '.join(x['nome'] for x in lista_faltando)}." if faltando else ""
    i = base.registrar(ctx, c, "BANCARIO", False, f"Remessa {d.padrao} gerada: {len(ok)} pagamento(s), total R$ {total}.{excl}"[:500])
    ctx.log(base.FUNC["BANCARIO"], f"Gerou a remessa {d.padrao} de {c.mes_ano}: {len(ok)} pagamento(s), R$ {total}", None,
            {**linha_para_dict(r), "arquivo": caminho, "pagamentos": len(ok), "excluidos": lista_faltando, "protocolo": i.protocolo})
    ctx.commit()
    return {**base.dict_integracao(i, ctx.usuario.nome), "remessa": linha_para_dict(r), "pagamentos": len(ok), "excluidos": lista_faltando, "reenvio_liberado": False}


@router.get("/competencias/{id_}/remessa/arquivo")
def baixar_remessa(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = base.competencia(ctx, id_)
    r = _rem(ctx, id_)
    if r is None:
        raise NaoEncontrado("A competência ainda não possui remessa bancária.")
    nome = f"remessa_{c.mes_ano.replace('/', '-')}_{r.id_remessa}.txt"
    caminho = carregar_config().storage_dir / "remessas" / nome
    if not caminho.is_file():
        raise NaoEncontrado("Arquivo da remessa não encontrado no armazenamento.")
    ctx.log_e_commit(base.FUNC["BANCARIO"], f"Baixou o arquivo da remessa de {c.mes_ano} (contém dados bancários)", None, {"id_competencia": id_, "id_remessa": r.id_remessa})
    return FileResponse(caminho, media_type="text/plain; charset=ascii", headers={"Content-Disposition": f'attachment; filename="{nome}"'})
