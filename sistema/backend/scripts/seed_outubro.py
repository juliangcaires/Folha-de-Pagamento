"""Competência 10/2026 FECHADA, gerada CHAMANDO o motor de cálculo (não com números fixos).

Completada por fase: Fase 4 = competência, eventos, holerites e fechamento; Fase 6 = guias; Fase 7 = integrações e remessa.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from common.modelos import Competencia, EventoFolha

D = Decimal

# (colaborador, rubrica, dia, quantidade, valor)
EVENTOS_OUT = [
    ("Ana Souza", "002", 9, "8.00", None),
    ("Carlos Almeida", "003", 17, "4.00", None),
    ("Júlia Pereira", "005", 6, None, "1500.00"),
    ("Lucas Ferreira", "002", 14, "10.00", None),
    ("Diego Nunes", "101", 22, "1.00", None),
    ("Beatriz Lima", "004", 28, "10.00", None),
    ("Henrique Prado", "006", 30, None, "2000.00"),
]


def gerar_outubro(c) -> None:
    from folha_service.dados import executar_calculo

    s = c.s
    comp = Competencia(id_empresa=c.empresa1.id_empresa, mes_ano="10/2026", status="ABERTA")
    s.add(comp)
    s.flush()
    for nome, rub, dia, qtd, valor in EVENTOS_OUT:
        s.add(EventoFolha(id_colaborador=c.colab[nome].id_colaborador, id_competencia=comp.id_competencia,
                          id_rubrica=c.rubricas[rub].id_rubrica, data_evento=date(2026, 10, dia),
                          quantidade=D(qtd) if qtd else None, valor=D(valor) if valor else None, status="APROVADO", origem="MANUAL"))
    s.flush()
    resumo = executar_calculo(s, comp)  # o mesmo motor da tela "Calcular"
    comp.status, comp.data_fechamento, comp.responsavel = "FECHADA", date(2026, 11, 5), "Marina Costa"
    s.flush()
    c.comp_out = comp
    c.registrar("Carga inicial: competência 10/2026 calculada pelo motor e FECHADA",
                {"id_competencia": comp.id_competencia, "competencia": "10/2026", "status": "FECHADA", "holerites": resumo["colaboradores"],
                 "total_proventos": resumo["total_proventos"], "total_liquido": resumo["total_liquido"], "inconsistencias": len(resumo["inconsistencias"])})
    _fase6(c)
    _fase7(c)


def _fase6(c) -> None:
    """Guias de INSS, FGTS e IRRF de 10/2026, apuradas dos holerites pela MESMA função da tela (vencimento dia 20/11)."""
    from common.modelos import GuiaRecolhimento
    from documentos_service import guias

    s, comp = c.s, c.comp_out
    resumo = {}
    for tipo in guias.TIPOS:
        valor, _ = guias.apurar(s, comp, tipo)
        s.add(GuiaRecolhimento(id_competencia=comp.id_competencia, tipo=tipo, valor=valor, vencimento=guias.vencimento(comp.mes_ano)))
        resumo[tipo] = valor
    s.flush()
    c.registrar("Carga inicial: guias de recolhimento de 10/2026", {"id_competencia": comp.id_competencia, "guias": resumo})


def _fase7(c) -> None:
    """Integrações de 10/2026: eSocial, DCTFWeb e FGTS Digital ACEITAS, 1 contábil REJEITADA e a remessa bancária gerada."""
    from datetime import datetime

    from sqlalchemy import select

    from common.modelos import Holerite, Integracao, RemessaBancaria
    from integracao_service import base, remessa

    s, comp, marina = c.s, c.comp_out, c.usuarios["marina.costa"]
    aaaamm = f"{comp.mes_ano[3:]}{comp.mes_ano[:2]}"

    def integra(tipo, status, minuto, mensagem):
        i = Integracao(id_competencia=comp.id_competencia, id_usuario=marina.id_usuario, tipo=tipo, data_hora=datetime(2026, 11, 5, 10, minuto), status=status, mensagem=mensagem)
        s.add(i)
        s.flush()
        if status == "ACEITO":
            i.protocolo = f"{base.PREFIXO[tipo]}-{aaaamm}-{i.id_integracao:06d}"
        return i

    n = len(list(s.scalars(select(Holerite.id_holerite).where(Holerite.id_competencia == comp.id_competencia))))
    integra("ESOCIAL", "ACEITO", 10, f"Recibo aceito. {n} trabalhador(es) transmitido(s). Assinatura simulada.")
    integra("DCTFWEB", "ACEITO", 14, f"Recibo aceito. {n} trabalhador(es) transmitido(s). Assinatura simulada.")
    integra("FGTS_DIGITAL", "ACEITO", 18, f"Recibo aceito. {n} trabalhador(es) transmitido(s). Assinatura simulada.")
    integra("CONTABIL", "REJEITADO", 25, "Sistema Contábil recusou o lote: conta contábil não mapeada para a rubrica 005 - Comissão (simulado). Novo envio liberado.")
    itens, faltando = remessa.pagamentos(s, comp, "CNAB")
    total = sum((v for _, v in itens), D("0"))
    rem = RemessaBancaria(id_competencia=comp.id_competencia, padrao="CNAB", valor_total=total, data_pagamento=date(2026, 11, 5))
    s.add(rem)
    s.flush()
    remessa.salvar(rem.id_remessa, comp, remessa.gerar_arquivo(s, comp, "CNAB", itens))
    integra("BANCARIO", "ACEITO", 30, f"Remessa CNAB gerada: {len(itens)} pagamento(s), total R$ {total}.")
    s.flush()
    c.registrar("Carga inicial: integrações e remessa bancária de 10/2026",
                {"id_competencia": comp.id_competencia, "aceitas": ["ESOCIAL", "DCTFWEB", "FGTS_DIGITAL", "BANCARIO"], "rejeitadas": ["CONTABIL"], "remessa": {"pagamentos": len(itens), "valor_total": total}})
