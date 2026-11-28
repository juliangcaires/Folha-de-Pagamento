"""Documentos legais em PDF: recibo de férias, termo de rescisão (simplificado) e informe de rendimentos."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from common.erros import ErroNegocio, NaoEncontrado
from common.modelos import Afastamento, Cargo, Colaborador, Competencia, Empresa, Holerite, HoleriteItem, Rubrica
from common.validadores import formatar_cnpj, formatar_cpf

from folha_service import dados as dados_folha

from .pdf_base import H1, NEG, SUB, TXT, Paragraph, Spacer, brl, d_br, ficha, mm, montar, num, tabela


def _cabecalho(emp: Empresa, titulo: str) -> list:
    return [Paragraph(emp.nome_empresa.upper(), H1), Paragraph(f"CNPJ {formatar_cnpj(emp.cnpj)} · {titulo}", SUB), Spacer(1, 5 * mm)]


def _dados_colab(col: Colaborador, cargo: Cargo, extra: list[tuple[str, str]] | None = None) -> object:
    return ficha([("Colaborador", f"<b>{col.nome_completo}</b>"), ("Matrícula", col.matricula or "—"), ("CPF", formatar_cpf(col.cpf)), ("Cargo", cargo.nome_cargo),
                  ("Admissão", d_br(col.data_admissao))] + (extra or []), 3)


def _itens(sessao: Session, h: Holerite) -> dict[str, dict]:
    q = select(Rubrica.codigo, Rubrica.nome_rubrica, Rubrica.natureza, HoleriteItem.referencia, HoleriteItem.valor).join(
        HoleriteItem, HoleriteItem.id_rubrica == Rubrica.id_rubrica).where(HoleriteItem.id_holerite == h.id_holerite)
    return {c: {"nome": n, "natureza": nat, "ref": r, "valor": v} for c, n, nat, r, v in sessao.execute(q)}


def recibo_ferias(sessao: Session, comp: Competencia, h: Holerite) -> bytes:
    col = sessao.get(Colaborador, h.id_colaborador)
    emp, cargo = sessao.get(Empresa, comp.id_empresa), sessao.get(Cargo, col.id_cargo)
    mes, ano = (int(x) for x in comp.mes_ano.split("/"))
    ini_mes, fim_mes = date(ano, mes, 1), date(ano + (mes == 12), 1 if mes == 12 else mes + 1, 1)
    af = sessao.scalar(select(Afastamento).where(Afastamento.id_colaborador == col.id_colaborador, Afastamento.tipo == "FERIAS", Afastamento.data_inicio < fim_mes,
                                                 (Afastamento.data_fim.is_(None)) | (Afastamento.data_fim >= ini_mes)).order_by(Afastamento.data_inicio))
    itens = _itens(sessao, h)
    if af is None or "007" not in itens:
        raise NaoEncontrado("Não há férias deste colaborador na competência.", codigo="sem_ferias")
    dias = (min(af.data_fim or fim_mes, fim_mes) - max(af.data_inicio, ini_mes)).days + 1
    v7, v8 = itens["007"]["valor"], itens.get("008", {}).get("valor", Decimal("0"))
    el = _cabecalho(emp, f"Recibo de férias · competência {comp.mes_ano}")
    el.append(_dados_colab(col, cargo, [("Período de gozo", f"{d_br(af.data_inicio)} a {d_br(af.data_fim)}"), ("Dias de férias na competência", str(dias))]))
    el += [Spacer(1, 5 * mm), tabela(["Rubrica", "Referência", "Valor (R$)"], [["007 · Férias", f"{dias} dias", num(v7)], ["008 · 1/3 constitucional de férias", "1/3", num(v8)],
                                                                          ["TOTAL BRUTO DE FÉRIAS", "", num(Decimal(v7) + Decimal(v8))]], [100 * mm, 34 * mm, 40 * mm], (2,)),
           Spacer(1, 6 * mm), Paragraph(f"Valores calculados pelo motor da folha e gravados no holerite de {comp.mes_ano}. INSS e IRRF incidentes são apurados na folha da competência.", TXT),
           Spacer(1, 14 * mm), Paragraph("_______________________________________<br/>Assinatura do colaborador", TXT)]
    return montar(f"Recibo de férias {comp.mes_ano} - {col.nome_completo}", el)


def trct(sessao: Session, col: Colaborador) -> bytes:
    if col.situacao != "DESLIGADO" or not col.data_demissao:
        raise ErroNegocio("O termo de rescisão só pode ser emitido para colaborador DESLIGADO.", codigo="nao_desligado")
    emp, cargo = sessao.get(Empresa, col.id_empresa), sessao.get(Cargo, col.id_cargo)
    mes_ano = f"{col.data_demissao.month:02d}/{col.data_demissao.year}"
    comp = sessao.scalar(select(Competencia).where(Competencia.id_empresa == col.id_empresa, Competencia.mes_ano == mes_ano))
    h = sessao.scalar(select(Holerite).where(Holerite.id_competencia == comp.id_competencia, Holerite.id_colaborador == col.id_colaborador)) if comp else None
    if comp is None or comp.status != "FECHADA" or h is None:
        raise ErroNegocio(f"A folha de {mes_ano}, mês do desligamento, precisa estar calculada e FECHADA para emitir o termo de rescisão.", codigo="competencia_aberta")
    itens = _itens(sessao, h)
    saldo = itens.get("001", {"valor": Decimal("0"), "ref": 0})
    el = _cabecalho(emp, "Termo de rescisão do contrato de trabalho (versão simplificada)")
    el.append(_dados_colab(col, cargo, [("Data de demissão", d_br(col.data_demissao)), ("Motivo", col.motivo_demissao or "—")]))
    linhas = [["Saldo de salário", f"{num(saldo['ref'], 0)} dias", num(saldo["valor"]), ""]]
    for c, i in sorted(itens.items()):
        if c == "001" or i["natureza"] == "INFORMATIVA":
            continue
        linhas.append([f"{i['nome']}", "", num(i["valor"]) if i["natureza"] == "PROVENTO" else "", num(i["valor"]) if i["natureza"] == "DESCONTO" else ""])
    el += [Spacer(1, 5 * mm), tabela(["Verba", "Referência", "Proventos", "Descontos"], linhas, [84 * mm, 30 * mm, 30 * mm, 30 * mm], (2, 3)), Spacer(1, 4 * mm),
           tabela(["Total de proventos", "Total de descontos", "Líquido da rescisão"], [[brl(h.total_proventos), brl(h.total_descontos), brl(h.valor_liquido)]], [58 * mm] * 3, (0, 1, 2)),
           Spacer(1, 6 * mm), Paragraph("Versão simplificada: considera o saldo de salário e as demais verbas do holerite do mês do desligamento. Não inclui aviso prévio, férias proporcionais, "
                                        "13º salário proporcional nem multa do FGTS (fora do escopo do sistema).", TXT)]
    return montar(f"Termo de rescisão - {col.nome_completo}", el)


def informe(sessao: Session, col: Colaborador, ano: int) -> bytes:
    emp, cargo = sessao.get(Empresa, col.id_empresa), sessao.get(Cargo, col.id_cargo)
    q = (select(Holerite, Competencia).join(Competencia, Competencia.id_competencia == Holerite.id_competencia)
         .where(Holerite.id_colaborador == col.id_colaborador, Competencia.status == "FECHADA", Competencia.mes_ano.like(f"%/{ano}")))
    linhas = sorted(sessao.execute(q).all(), key=lambda x: x[1].mes_ano[:2])
    if not linhas:
        raise NaoEncontrado(f"Não há holerites fechados de {ano} para este colaborador.", codigo="sem_holerite")
    tot = lambda f: sum((Decimal(f(h)) for h, _ in linhas), Decimal("0"))  # noqa: E731
    corpo = [[c.mes_ano, num(h.total_proventos), num(h.valor_inss), num(h.valor_irrf)] for h, c in linhas]
    corpo.append(["TOTAL DO ANO", num(tot(lambda h: h.total_proventos)), num(tot(lambda h: h.valor_inss)), num(tot(lambda h: h.valor_irrf))])
    el = _cabecalho(emp, f"Informe de rendimentos · ano-calendário {ano}")
    el += [_dados_colab(col, cargo), Spacer(1, 5 * mm), tabela(["Competência", "Rendimentos tributáveis", "INSS retido", "IRRF retido"], corpo, [40 * mm, 50 * mm, 42 * mm, 42 * mm], (1, 2, 3)),
           Spacer(1, 6 * mm), Paragraph("Soma dos holerites das competências FECHADAS do ano. Documento simulado para fins acadêmicos.", TXT)]
    return montar(f"Informe de rendimentos {ano} - {col.nome_completo}", el)
