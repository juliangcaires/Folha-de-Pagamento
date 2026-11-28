"""Consolidações da folha FECHADA usadas pelas integrações (eSocial, DCTFWeb, FGTS, financeiro e contábil)."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from common.dinheiro import arredondar
from common.modelos import Competencia, Holerite, HoleriteItem, Rubrica

PATRONAL = Decimal("20")
CONTA_SALARIOS_A_PAGAR = "2.1.01.001"  # contrapartida do líquido (mockada)


def totais(sessao: Session, comp: Competencia) -> dict:
    hs = list(sessao.scalars(select(Holerite).where(Holerite.id_competencia == comp.id_competencia)))
    soma = lambda a: arredondar(sum((Decimal(getattr(h, a)) for h in hs), Decimal("0")))  # noqa: E731
    base_inss = soma("base_inss")
    return {"trabalhadores": len(hs), "total_proventos": soma("total_proventos"), "total_descontos": soma("total_descontos"), "liquido": soma("valor_liquido"),
            "base_inss": base_inss, "inss_retido": soma("valor_inss"), "inss_patronal": arredondar(base_inss * PATRONAL / 100), "base_irrf": soma("base_irrf"),
            "irrf": soma("valor_irrf"), "base_fgts": soma("base_fgts"), "fgts": soma("valor_fgts")}


def resumo_governamental(sessao: Session, comp: Competencia, tipo: str) -> dict:
    t = totais(sessao, comp)
    if t["trabalhadores"] == 0:
        return t
    if tipo == "ESOCIAL":
        return {"trabalhadores": t["trabalhadores"], "eventos": {"S-1200 (Remuneração)": t["trabalhadores"], "S-1210 (Pagamento)": t["trabalhadores"]},
                "remuneracao_total": t["total_proventos"], "base_inss": t["base_inss"]}
    if tipo == "DCTFWEB":
        return {"trabalhadores": t["trabalhadores"], "contribuicao_previdenciaria": arredondar(t["inss_retido"] + t["inss_patronal"]), "irrf_retido": t["irrf"], "base_inss": t["base_inss"]}
    return {"trabalhadores": t["trabalhadores"], "base_fgts": t["base_fgts"], "fgts_a_recolher": t["fgts"]}


def financeiro(sessao: Session, comp: Competencia) -> dict:
    """Valores a pagar: líquido, encargos e benefícios (rubricas 105 a 107 dos holerites)."""
    t = totais(sessao, comp)
    ids = list(sessao.scalars(select(Holerite.id_holerite).where(Holerite.id_competencia == comp.id_competencia)))
    ben = Decimal("0")
    if ids:
        q = select(HoleriteItem.valor).join(Rubrica, Rubrica.id_rubrica == HoleriteItem.id_rubrica).where(HoleriteItem.id_holerite.in_(ids), Rubrica.codigo.in_(("105", "106", "107")))
        ben = arredondar(sum((Decimal(v) for v in sessao.scalars(q)), Decimal("0")))
    encargos = {"inss_retido": t["inss_retido"], "inss_patronal": t["inss_patronal"], "fgts": t["fgts"], "irrf": t["irrf"]}
    total_encargos = arredondar(sum(encargos.values(), Decimal("0")))
    return {"liquido_total": t["liquido"], "encargos": encargos, "total_encargos": total_encargos, "beneficios": ben, "total_a_pagar": arredondar(t["liquido"] + total_encargos + ben),
            "trabalhadores": t["trabalhadores"]}


def contabil(sessao: Session, comp: Competencia) -> tuple[list[dict], list[dict], dict]:
    """Gera os lançamentos (débito dos proventos, crédito dos descontos e do líquido a pagar).
    Devolve ``(lancamentos, pendencias, totais)``; ``pendencias`` = rubricas usadas sem conta contábil."""
    q = (select(Rubrica.codigo, Rubrica.nome_rubrica, Rubrica.natureza, Rubrica.conta_contabil, HoleriteItem.valor)
         .join(HoleriteItem, HoleriteItem.id_rubrica == Rubrica.id_rubrica).join(Holerite, Holerite.id_holerite == HoleriteItem.id_holerite)
         .where(Holerite.id_competencia == comp.id_competencia, Rubrica.natureza != "INFORMATIVA").order_by(Rubrica.codigo))
    por: dict[str, dict] = {}
    for cod, nome, nat, conta, valor in sessao.execute(q):
        r = por.setdefault(cod, {"codigo": cod, "rubrica": nome, "natureza": nat, "conta": conta, "valor": Decimal("0")})
        r["valor"] += Decimal(valor)
    pend = [{"codigo": r["codigo"], "rubrica": r["rubrica"]} for r in por.values() if not r["conta"]]
    lanc = [{"conta": r["conta"], "historico": f"{r['codigo']} - {r['rubrica']}", "tipo": "D" if r["natureza"] == "PROVENTO" else "C", "valor": arredondar(r["valor"])} for r in por.values()]
    t = totais(sessao, comp)
    lanc.append({"conta": CONTA_SALARIOS_A_PAGAR, "historico": "Salários líquidos a pagar", "tipo": "C", "valor": t["liquido"]})
    deb = arredondar(sum((l["valor"] for l in lanc if l["tipo"] == "D"), Decimal("0")))
    cred = arredondar(sum((l["valor"] for l in lanc if l["tipo"] == "C"), Decimal("0")))
    return lanc, pend, {"debitos": deb, "creditos": cred, "balanceado": deb == cred}
