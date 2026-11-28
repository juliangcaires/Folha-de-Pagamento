"""PDF do holerite (recibo de pagamento) a partir de um holerite FECHADO."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from common.erros import ErroNegocio, NaoEncontrado
from common.modelos import Cargo, Colaborador, Competencia, Empresa, Holerite
from common.validadores import formatar_cnpj, formatar_cpf

from folha_service import dados as dados_folha

from .pdf_base import H1, NEG, SUB, TXT, Paragraph, Spacer, brl, d_br, ficha, mm, montar, num, tabela


def carregar(sessao: Session, id_competencia: int, id_colaborador: int) -> tuple[Competencia, Holerite]:
    comp = sessao.get(Competencia, id_competencia)
    if comp is None:
        raise NaoEncontrado("Competência não encontrada.")
    h = sessao.scalar(select(Holerite).where(Holerite.id_competencia == id_competencia, Holerite.id_colaborador == id_colaborador))
    if h is None:
        raise NaoEncontrado("Não há holerite disponível para esta competência.", codigo="sem_holerite")
    return comp, h


def exigir_fechada(comp: Competencia) -> None:
    if comp.status != "FECHADA":
        raise ErroNegocio("A emissão de holerites só é permitida para competências com a folha fechada.", codigo="competencia_aberta")


def gerar(sessao: Session, comp: Competencia, h: Holerite) -> bytes:
    col = sessao.get(Colaborador, h.id_colaborador)
    emp, cargo = sessao.get(Empresa, comp.id_empresa), sessao.get(Cargo, col.id_cargo)
    det = dados_folha.holerite_api(sessao, h, dados_folha.faixas_irrf_da_competencia(sessao, comp))
    el = [Paragraph(emp.nome_empresa.upper(), H1), Paragraph(f"CNPJ {formatar_cnpj(emp.cnpj)} · Recibo de pagamento de salário · Competência {comp.mes_ano}", SUB), Spacer(1, 5 * mm)]
    el.append(ficha([("Colaborador", f"<b>{col.nome_completo}</b>"), ("Matrícula", col.matricula or "—"), ("CPF", formatar_cpf(col.cpf)), ("Cargo", cargo.nome_cargo),
                     ("Admissão", d_br(col.data_admissao)), ("Competência", comp.mes_ano)], 3))
    el.append(Spacer(1, 5 * mm))
    linhas = []
    for i in det["itens"]:
        if i["natureza"] == "INFORMATIVA":
            continue
        ref = "" if i["referencia"] is None else f"{num(i['referencia'], 0 if float(i['referencia']).is_integer() else 2)} {i['unidade'] or ''}".strip()
        linhas.append([i["codigo"], i["nome"], ref, num(i["provento"]) if i["provento"] is not None else "", num(i["desconto"]) if i["desconto"] is not None else ""])
    el.append(tabela(["Cód.", "Rubrica", "Ref.", "Proventos", "Descontos"], linhas, [14 * mm, 70 * mm, 24 * mm, 30 * mm, 30 * mm], (3, 4)))
    el.append(Spacer(1, 4 * mm))
    el.append(tabela(["Total de proventos", "Total de descontos", "Valor líquido"], [[brl(h.total_proventos), brl(h.total_descontos), brl(h.valor_liquido)]], [56 * mm] * 3, (0, 1, 2)))
    el.append(Spacer(1, 4 * mm))
    el.append(ficha([("Base INSS", brl(h.base_inss)), ("Base IRRF", brl(h.base_irrf)), ("Base FGTS", brl(h.base_fgts)), ("FGTS do mês (8%)", brl(h.valor_fgts))], 4))
    el.append(Spacer(1, 8 * mm))
    el.append(Paragraph(f"Valor líquido a receber: <b>{brl(h.valor_liquido)}</b>", NEG))
    el.append(Paragraph("Recibo gerado eletronicamente a partir da folha FECHADA da competência. Cálculo conforme tabelas de referência do sistema (mockadas).", TXT))
    return montar(f"Holerite {comp.mes_ano} - {col.nome_completo}", el)
