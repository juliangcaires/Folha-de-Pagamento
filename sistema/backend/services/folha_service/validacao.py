"""Validar folha antes do fechamento (plano, seção 3.6): lista de {tipo, severidade, colaborador, mensagem}."""
from __future__ import annotations

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from common.modelos import Colaborador, Competencia, EventoFolha, Holerite, HoleriteItem, Rubrica

from . import dados
from .calculo.motor import elegivel

FUNC_EVENTOS = ("Lançar eventos da competência", "Importar ponto eletrônico")
FUNC_CALCULO = "Calcular folha de pagamento"


def _ultimo_log(sessao: Session, funcionalidades: tuple[str, ...], id_competencia: int) -> int:
    """Maior ``id_log`` das funcionalidades para a competência (o id cresce sempre: ordem exata, sem depender do relógio)."""
    marcas = ", ".join(f":f{i}" for i in range(len(funcionalidades)))
    params = {f"f{i}": f for i, f in enumerate(funcionalidades)} | {"c": id_competencia}
    sql = text(f"SELECT COALESCE(MAX(id_log), 0) FROM log_auditoria WHERE funcionalidade IN ({marcas}) "
               "AND (JSON_EXTRACT(dados_novos, '$.id_competencia') = :c OR JSON_EXTRACT(dados_anteriores, '$.id_competencia') = :c)")
    return int(sessao.execute(sql, params).scalar() or 0)


def validar(sessao: Session, comp: Competencia) -> list[dict]:
    itens: list[dict] = []
    ano, mes = dados.periodo(comp)
    ctx = dados.carregar_contexto(sessao, comp)
    holerites = {h.id_colaborador: h for h in sessao.scalars(select(Holerite).where(Holerite.id_competencia == comp.id_competencia))}
    colabs = [c for c in sessao.scalars(select(Colaborador).where(Colaborador.id_empresa == comp.id_empresa).order_by(Colaborador.nome_completo))
              if elegivel(c.situacao, c.data_admissao, c.data_demissao, ctx.primeiro, ctx.ultimo)]

    def add(tipo, sev, colab, msg):
        itens.append({"tipo": tipo, "severidade": sev, "colaborador": colab, "mensagem": msg})

    # IMPEDITIVAS ------------------------------------------------------------------------------
    for c in colabs:
        if c.id_colaborador not in holerites:
            add("SEM_CALCULO", "IMPEDITIVA", c.nome_completo, "Colaborador ativo sem holerite na competência. Calcule a folha.")
    for c in colabs:
        h = holerites.get(c.id_colaborador)
        if h is not None and h.valor_liquido < 0:
            add("LIQUIDO_NEGATIVO", "IMPEDITIVA", c.nome_completo,
                f"Valor líquido negativo (R$ {h.valor_liquido}). Revise descontos e pensão.")
    q = (select(EventoFolha, Colaborador.nome_completo, Rubrica).join(Colaborador, Colaborador.id_colaborador == EventoFolha.id_colaborador)
         .join(Rubrica, Rubrica.id_rubrica == EventoFolha.id_rubrica).where(EventoFolha.id_competencia == comp.id_competencia))
    for e, nome, r in sessao.execute(q):
        if not r.ativa:
            add("RUBRICA_INATIVA", "IMPEDITIVA", nome, f"Evento com rubrica inativa: {r.codigo} - {r.nome_rubrica}.")
        if e.status in ("PENDENTE", "REVISAR"):
            motivo = f" Observação: {e.observacao}" if e.observacao else ""
            add("EVENTO_" + e.status, "IMPEDITIVA", nome, f"Evento {e.status} ({r.codigo} - {r.nome_rubrica}): "
                + ("aprove o lançamento." if e.status == "PENDENTE" else "corrija e aprove o lançamento.") + motivo)
    if holerites:
        ultimo_evento = _ultimo_log(sessao, FUNC_EVENTOS, comp.id_competencia)
        ultimo_calculo = _ultimo_log(sessao, (FUNC_CALCULO,), comp.id_competencia)
        if ultimo_evento > ultimo_calculo:
            add("RECALCULAR", "IMPEDITIVA", None, "Há eventos incluídos, alterados ou excluídos depois do último cálculo. Recalcule a folha.")

    # ALERTAS ----------------------------------------------------------------------------------
    for c in colabs:
        if not c.chave_pix and not (c.banco and c.agencia and c.conta):
            add("SEM_DADOS_BANCARIOS", "ALERTA", c.nome_completo, "Sem dados bancários: ficará de fora da remessa bancária.")
    if holerites:
        sem_conta = sessao.execute(select(Rubrica.codigo, Rubrica.nome_rubrica).distinct().join(HoleriteItem, HoleriteItem.id_rubrica == Rubrica.id_rubrica)
                                   .join(Holerite, Holerite.id_holerite == HoleriteItem.id_holerite)
                                   .where(Holerite.id_competencia == comp.id_competencia, Rubrica.conta_contabil.is_(None))
                                   .order_by(Rubrica.codigo)).all()
        for cod, nome in sem_conta:
            add("RUBRICA_SEM_CONTA", "ALERTA", None, f"Rubrica {cod} - {nome} sem conta contábil: bloqueará a integração contábil.")
    return itens
