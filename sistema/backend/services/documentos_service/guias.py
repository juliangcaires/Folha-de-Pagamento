"""Guias de recolhimento (INSS, FGTS e IRRF) apuradas a partir dos holerites da competência FECHADA."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from common.dinheiro import arredondar
from common.modelos import Competencia, Empresa, GuiaRecolhimento, Holerite
from common.validadores import formatar_cnpj

from .pdf_base import H1, SUB, TXT, Paragraph, Spacer, brl, d_br, ficha, mm, montar, num, tabela
from .relatorios import PATRONAL

TIPOS = ("INSS", "FGTS", "IRRF")
NOMES = {"INSS": "INSS (GPS simplificada)", "FGTS": "FGTS Digital (guia simplificada)", "IRRF": "IRRF (DARF simplificado)"}


def vencimento(mes_ano: str) -> date:
    """Dia 20 do mês seguinte à competência."""
    mes, ano = (int(x) for x in mes_ano.split("/"))
    return date(ano + (mes == 12), 1 if mes == 12 else mes + 1, 20)


def apurar(sessao: Session, comp: Competencia, tipo: str) -> tuple[Decimal, dict]:
    """Valor da guia e sua composição. INSS = Σ INSS retido + 20% patronal sobre Σ base de INSS."""
    hs = list(sessao.scalars(select(Holerite).where(Holerite.id_competencia == comp.id_competencia)))
    soma = lambda attr: sum((Decimal(getattr(h, attr)) for h in hs), Decimal("0"))  # noqa: E731
    if tipo == "INSS":
        retido, base = arredondar(soma("valor_inss")), arredondar(soma("base_inss"))
        patronal = arredondar(base * PATRONAL / 100)
        return arredondar(retido + patronal), {"inss_retido": retido, "base_inss": base, "inss_patronal": patronal, "colaboradores": len(hs)}
    if tipo == "FGTS":
        return arredondar(soma("valor_fgts")), {"base_fgts": arredondar(soma("base_fgts")), "colaboradores": len(hs)}
    return arredondar(soma("valor_irrf")), {"irrf_retido": arredondar(soma("valor_irrf")), "colaboradores": len(hs)}


def pdf(sessao: Session, g: GuiaRecolhimento, comp: Competencia) -> bytes:
    emp = sessao.get(Empresa, comp.id_empresa)
    valor, comp_ = apurar(sessao, comp, g.tipo)
    el = [Paragraph(f"Guia de recolhimento · {NOMES[g.tipo]}", H1), Paragraph(f"{emp.nome_empresa} · CNPJ {formatar_cnpj(emp.cnpj)}", SUB), Spacer(1, 5 * mm),
          ficha([("Competência", comp.mes_ano), ("Vencimento", d_br(g.vencimento)), ("Código de referência (mock)", f"GUIA-{g.tipo}-{comp.mes_ano[3:]}{comp.mes_ano[:2]}-{g.id_guia:04d}"),
                 ("Valor a recolher", f"<b>{brl(g.valor)}</b>")], 2), Spacer(1, 5 * mm)]
    if g.tipo == "INSS":
        linhas = [["INSS retido dos colaboradores (Σ dos holerites)", num(comp_["inss_retido"])], [f"INSS patronal ({PATRONAL}% sobre a base de R$ {num(comp_['base_inss'])})", num(comp_["inss_patronal"])]]
    elif g.tipo == "FGTS":
        linhas = [[f"FGTS (8% sobre a base de R$ {num(comp_['base_fgts'])})", num(g.valor)]]
    else:
        linhas = [["IRRF retido na fonte (Σ dos holerites)", num(comp_["irrf_retido"])]]
    linhas.append(["TOTAL", num(g.valor)])
    el.append(tabela(["Composição", "Valor (R$)"], linhas, [130 * mm, 44 * mm], (1,)))
    el.append(Spacer(1, 6 * mm))
    el.append(Paragraph(f"Apurada sobre {comp_['colaboradores']} holerite(s) da competência FECHADA. Guia simulada: não é válida para pagamento.", TXT))
    return montar(f"Guia {g.tipo} {comp.mes_ano}", el)
