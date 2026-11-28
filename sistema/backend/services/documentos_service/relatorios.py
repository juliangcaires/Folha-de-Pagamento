"""Relatórios gerenciais (5 tipos) e exportação em PDF, XLSX, CSV e JSON."""
from __future__ import annotations

import csv
import io
import json
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from common.dinheiro import arredondar
from common.erros import ErroNegocio
from common.modelos import Cargo, Colaborador, Competencia, Empresa, Holerite, HoleriteItem, Rubrica
from common.tempo import agora

from .pdf_base import H1, SUB, Paragraph, Spacer, brl, mm, montar, num, tabela

PATRONAL = Decimal("20")  # INSS patronal: 20% sobre a base de INSS (referência mockada)

TIPOS = {
    "RESUMO_FOLHA": "Resumo da folha",
    "TOTAIS_RUBRICA": "Totais por rubrica",
    "LIQUIDO_COLABORADOR": "Líquido por colaborador",
    "ENCARGOS": "Encargos por colaborador (INSS, FGTS e IRRF)",
    "TOTAIS_CARGO": "Totais por cargo/departamento",
}
FORMATOS = ("PDF", "XLSX", "CSV", "JSON")


def _col(chave: str, titulo: str, tipo: str = "texto") -> dict:
    return {"chave": chave, "titulo": titulo, "tipo": tipo}  # tipo: texto | dinheiro | inteiro


def _linhas_base(sessao: Session, comp: Competencia, id_cargo: int | None, departamento: str | None):
    q = (select(Holerite, Colaborador, Cargo).join(Colaborador, Colaborador.id_colaborador == Holerite.id_colaborador)
         .join(Cargo, Cargo.id_cargo == Colaborador.id_cargo).where(Holerite.id_competencia == comp.id_competencia)
         .order_by(Colaborador.nome_completo))
    if id_cargo:
        q = q.where(Cargo.id_cargo == id_cargo)
    if departamento:
        q = q.where(Cargo.departamento == departamento)
    return sessao.execute(q).all()


def _soma(valores) -> Decimal:
    return arredondar(sum((Decimal(v) for v in valores), Decimal("0")))


def gerar_dataset(sessao: Session, comp: Competencia, tipo: str, id_cargo: int | None = None, departamento: str | None = None) -> dict:
    """Consolida os dados da folha CALCULADA conforme o tipo e os filtros. ``vazio`` = nenhum dado para os filtros."""
    if tipo not in TIPOS:
        raise ErroNegocio("Tipo de relatório desconhecido.", campos={"tipo": "Tipo inválido."})
    base = _linhas_base(sessao, comp, id_cargo, departamento)
    emp = sessao.get(Empresa, comp.id_empresa)
    ds: dict[str, Any] = {"tipo": tipo, "titulo": TIPOS[tipo], "competencia": comp.mes_ano, "empresa": emp.nome_empresa, "status_competencia": comp.status,
                          "gerado_em": agora().isoformat(), "filtros": {"id_cargo": id_cargo, "departamento": departamento}}
    if not base:
        return {**ds, "vazio": True, "mensagem": "Nenhum dado encontrado para os filtros informados.", "colunas": [], "linhas": [], "totais": None}
    hs = [h for h, _, _ in base]
    if tipo == "RESUMO_FOLHA":
        patronal = arredondar(_soma(h.base_inss for h in hs) * PATRONAL / 100)
        itens = [("Colaboradores na folha", len(hs), "inteiro"), ("Total de proventos", _soma(h.total_proventos for h in hs), "dinheiro"),
                 ("Total de descontos", _soma(h.total_descontos for h in hs), "dinheiro"), ("Valor líquido", _soma(h.valor_liquido for h in hs), "dinheiro"),
                 ("INSS retido dos colaboradores", _soma(h.valor_inss for h in hs), "dinheiro"), ("INSS patronal (20% da base)", patronal, "dinheiro"),
                 ("FGTS (8% da base)", _soma(h.valor_fgts for h in hs), "dinheiro"), ("IRRF retido", _soma(h.valor_irrf for h in hs), "dinheiro")]
        ds["colunas"] = [_col("indicador", "Indicador"), _col("valor", "Valor", "dinheiro")]
        ds["linhas"] = [{"indicador": a, "valor": b, "_tipo": t} for a, b, t in itens]
        ds["totais"] = None
        ds["encargos_total"] = arredondar(itens[4][1] + patronal + itens[6][1] + itens[7][1])
    elif tipo == "TOTAIS_RUBRICA":
        ids = [h.id_holerite for h in hs]
        q = (select(Rubrica.codigo, Rubrica.nome_rubrica, Rubrica.natureza, HoleriteItem.valor, HoleriteItem.id_holerite)
             .join(HoleriteItem, HoleriteItem.id_rubrica == Rubrica.id_rubrica).where(HoleriteItem.id_holerite.in_(ids)).order_by(Rubrica.codigo))
        acc: dict[str, dict] = {}
        for cod, nome, nat, valor, idh in sessao.execute(q):
            a = acc.setdefault(cod, {"codigo": cod, "rubrica": nome, "natureza": nat, "colaboradores": set(), "total": Decimal("0")})
            a["colaboradores"].add(idh)
            a["total"] += Decimal(valor)
        ds["colunas"] = [_col("codigo", "Código"), _col("rubrica", "Rubrica"), _col("natureza", "Natureza"), _col("colaboradores", "Colaboradores", "inteiro"), _col("total", "Total (R$)", "dinheiro")]
        ds["linhas"] = [{**a, "colaboradores": len(a["colaboradores"]), "total": arredondar(a["total"])} for a in acc.values()]
        ds["totais"] = {"proventos": _soma(l["total"] for l in ds["linhas"] if l["natureza"] == "PROVENTO"), "descontos": _soma(l["total"] for l in ds["linhas"] if l["natureza"] == "DESCONTO")}
    elif tipo == "LIQUIDO_COLABORADOR":
        ds["colunas"] = [_col("colaborador", "Colaborador"), _col("matricula", "Matrícula"), _col("cargo", "Cargo"), _col("proventos", "Proventos", "dinheiro"),
                         _col("descontos", "Descontos", "dinheiro"), _col("liquido", "Líquido", "dinheiro")]
        ds["linhas"] = [{"colaborador": c.nome_completo, "matricula": c.matricula or "", "cargo": cg.nome_cargo, "proventos": h.total_proventos, "descontos": h.total_descontos,
                         "liquido": h.valor_liquido} for h, c, cg in base]
        ds["totais"] = {"proventos": _soma(h.total_proventos for h in hs), "descontos": _soma(h.total_descontos for h in hs), "liquido": _soma(h.valor_liquido for h in hs)}
    elif tipo == "ENCARGOS":
        ds["colunas"] = [_col("colaborador", "Colaborador"), _col("base_inss", "Base INSS", "dinheiro"), _col("inss", "INSS retido", "dinheiro"),
                         _col("inss_patronal", "INSS patronal (20%)", "dinheiro"), _col("fgts", "FGTS", "dinheiro"), _col("irrf", "IRRF", "dinheiro")]
        ds["linhas"] = [{"colaborador": c.nome_completo, "base_inss": h.base_inss, "inss": h.valor_inss, "inss_patronal": arredondar(h.base_inss * PATRONAL / 100),
                         "fgts": h.valor_fgts, "irrf": h.valor_irrf} for h, c, _ in base]
        ds["totais"] = {k: _soma(l[k] for l in ds["linhas"]) for k in ("base_inss", "inss", "inss_patronal", "fgts", "irrf")}
    else:  # TOTAIS_CARGO
        acc2: dict[tuple, dict] = {}
        for h, c, cg in base:
            a = acc2.setdefault((cg.nome_cargo, cg.departamento or "—"), {"cargo": cg.nome_cargo, "departamento": cg.departamento or "—", "colaboradores": 0,
                                                                         "proventos": Decimal("0"), "descontos": Decimal("0"), "liquido": Decimal("0")})
            a["colaboradores"] += 1
            a["proventos"] += h.total_proventos
            a["descontos"] += h.total_descontos
            a["liquido"] += h.valor_liquido
        ds["colunas"] = [_col("cargo", "Cargo"), _col("departamento", "Departamento"), _col("colaboradores", "Colaboradores", "inteiro"), _col("proventos", "Proventos", "dinheiro"),
                         _col("descontos", "Descontos", "dinheiro"), _col("liquido", "Líquido", "dinheiro")]
        ds["linhas"] = [{**a, **{k: arredondar(a[k]) for k in ("proventos", "descontos", "liquido")}} for a in sorted(acc2.values(), key=lambda x: (x["departamento"], x["cargo"]))]
        ds["totais"] = {"colaboradores": sum(l["colaboradores"] for l in ds["linhas"]), **{k: _soma(l[k] for l in ds["linhas"]) for k in ("proventos", "descontos", "liquido")}}
    ds["vazio"] = False
    return ds


# --------------------------------------------------------------------------------------- exportação
def _tipo_celula(col: dict, linha: dict | None) -> str:
    """Tipo efetivo da célula. O ``_tipo`` da linha (Resumo da folha) só vale para as colunas numéricas:
    a coluna de texto (ex.: "Indicador") continua texto."""
    if col["tipo"] == "texto":
        return "texto"
    return (linha or {}).get("_tipo") or col["tipo"]


def _texto_celula(col: dict, valor, linha: dict | None = None) -> str:
    t = _tipo_celula(col, linha)
    if t == "dinheiro":
        return num(valor)
    if t == "inteiro":
        return str(int(valor))
    return "" if valor is None else str(valor)


def _tabela_para_export(ds: dict) -> tuple[list[str], list[list[Any]]]:
    cab = [c["titulo"] for c in ds["colunas"]]
    linhas = [[l[c["chave"]] for c in ds["colunas"]] for l in ds["linhas"]]
    return cab, linhas


def exportar_json(ds: dict) -> bytes:
    def conv(o):
        if isinstance(o, Decimal):
            return float(o)
        return str(o)
    limpo = {**ds, "linhas": [{k: v for k, v in l.items() if k != "_tipo"} for l in ds["linhas"]]}
    return json.dumps(limpo, default=conv, ensure_ascii=False, indent=2).encode("utf-8")


def exportar_csv(ds: dict) -> bytes:
    """CSV para Excel em português: separador ``;``, decimal com vírgula e BOM UTF-8."""
    saida = io.StringIO()
    w = csv.writer(saida, delimiter=";", lineterminator="\r\n")
    w.writerow([ds["titulo"], f"Competência {ds['competencia']}", ds["empresa"]])
    cab, _ = _tabela_para_export(ds)
    w.writerow(cab)
    for l in ds["linhas"]:
        w.writerow([_csv_val(c, l) for c in ds["colunas"]])
    if ds.get("totais"):
        w.writerow([])
        for k, v in ds["totais"].items():
            w.writerow([f"Total {k}", num(v) if not isinstance(v, int) else v])
    return ("﻿" + saida.getvalue()).encode("utf-8")


def _csv_val(c: dict, l: dict):
    v = l[c["chave"]]
    t = _tipo_celula(c, l)
    if t == "dinheiro":
        return f"{Decimal(v):.2f}".replace(".", ",")
    return v


def exportar_xlsx(ds: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    # O Excel não aceita \ / ? * [ ] : no nome da aba (ex.: "Totais por cargo/departamento") e limita a 31 caracteres.
    ws.title = "".join("-" if ch in '\\/?*[]:' else ch for ch in ds["titulo"])[:31]
    ws.append([ds["titulo"]])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([f"Competência {ds['competencia']} · {ds['empresa']}"])
    ws.append([])
    ws.append([c["titulo"] for c in ds["colunas"]])
    for cel in ws[4]:
        cel.font, cel.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="14233A")
    for l in ds["linhas"]:
        ws.append([float(l[c["chave"]]) if _tipo_celula(c, l) == "dinheiro" else l[c["chave"]] for c in ds["colunas"]])
        for i, c in enumerate(ds["colunas"], start=1):
            if _tipo_celula(c, l) == "dinheiro":
                ws.cell(row=ws.max_row, column=i).number_format = '#,##0.00'
                ws.cell(row=ws.max_row, column=i).alignment = Alignment(horizontal="right")
    if ds.get("totais"):
        ws.append([])
        for k, v in ds["totais"].items():
            ws.append([f"Total {k}", float(v)])
            ws.cell(row=ws.max_row, column=2).number_format = '#,##0.00'
            ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
    for i, col in enumerate(ws.columns, start=1):
        ws.column_dimensions[col[0].column_letter].width = min(48, max(12, max(len(str(c.value or "")) for c in col) + 2))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def exportar_pdf(ds: dict) -> bytes:
    el = [Paragraph(ds["titulo"], H1), Paragraph(f"{ds['empresa']} · Competência {ds['competencia']} · gerado em {ds['gerado_em'][:16].replace('T', ' ')}", SUB), Spacer(1, 5 * mm)]
    n = len(ds["colunas"])
    larg = (174 * mm) / n
    dinheiro = tuple(i for i, c in enumerate(ds["colunas"]) if c["tipo"] in ("dinheiro", "inteiro"))
    linhas = [[_texto_celula(c, l[c["chave"]], l) for c in ds["colunas"]] for l in ds["linhas"]]
    if ds.get("totais"):
        tot = ["Totais"] + [""] * (n - 1)
        for k, v in ds["totais"].items():
            for i, c in enumerate(ds["colunas"]):
                if c["chave"] == k or c["chave"] + "s" == k:
                    tot[i] = num(v) if c["tipo"] == "dinheiro" else str(v)
        linhas.append(tot)
    el.append(tabela([c["titulo"] for c in ds["colunas"]], linhas, [larg] * n, dinheiro))
    return montar(ds["titulo"], el)


EXPORTADORES = {"PDF": (exportar_pdf, "application/pdf", "pdf"), "XLSX": (exportar_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
                "CSV": (exportar_csv, "text/csv; charset=utf-8", "csv"), "JSON": (exportar_json, "application/json", "json")}
