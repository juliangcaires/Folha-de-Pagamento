"""Utilidades de PDF (reportlab) compartilhadas pelos documentos: estilos, cabeçalho e tabela de rubricas."""
from __future__ import annotations

import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from common.tempo import agora

NAVY = colors.HexColor("#14233a")
VERDE = colors.HexColor("#0b7a57")
CINZA = colors.HexColor("#6b7686")
LINHA = colors.HexColor("#e3e8ee")
FUNDO = colors.HexColor("#f4f6f9")

_ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=_ss["Heading1"], fontName="Helvetica-Bold", fontSize=15, textColor=NAVY, spaceAfter=2)
SUB = ParagraphStyle("sub", parent=_ss["Normal"], fontName="Helvetica", fontSize=9, textColor=CINZA)
TXT = ParagraphStyle("txt", parent=_ss["Normal"], fontName="Helvetica", fontSize=9.5, textColor=NAVY, leading=13)
NEG = ParagraphStyle("neg", parent=TXT, fontName="Helvetica-Bold")


def brl(v) -> str:
    n = float(v or 0)
    s = f"{abs(n):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'-' if n < 0 else ''}R$ {s}"


def num(v, casas: int = 2) -> str:
    return f"{float(v or 0):,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def d_br(v) -> str:
    if v is None:
        return "—"
    return v.strftime("%d/%m/%Y") if hasattr(v, "strftime") else str(v)


def documento(titulo: str):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm, title=titulo,
                            author="nexo RH & Folha")
    return buf, doc


def rodape(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(CINZA)
    canvas.drawString(18 * mm, 10 * mm, f"Documento gerado em {agora():%d/%m/%Y %H:%M} · nexo RH & Folha · projeto acadêmico, dados mockados")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Página {doc.page}")
    canvas.restoreState()


def ficha(pares: list[tuple[str, str]], colunas: int = 2) -> Table:
    """Quadro "rótulo / valor" em ``colunas`` colunas."""
    linhas, atual = [], []
    for r, v in pares:
        atual.append(Paragraph(f'<font size="7" color="#6b7686">{r.upper()}</font><br/>{v}', TXT))
        if len(atual) == colunas:
            linhas.append(atual)
            atual = []
    if atual:
        linhas.append(atual + [""] * (colunas - len(atual)))
    t = Table(linhas, hAlign="LEFT")
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, LINHA), ("INNERGRID", (0, 0), (-1, -1), 0.25, LINHA), ("BACKGROUND", (0, 0), (-1, -1), FUNDO),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return t


def tabela(cabecalho: list[str], linhas: list[list], larguras: list[float], alinhar_direita: tuple[int, ...] = ()) -> Table:
    t = Table([cabecalho] + linhas, colWidths=larguras, repeatRows=1)
    estilo = [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
              ("FONTSIZE", (0, 0), (-1, -1), 8.5), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FUNDO]), ("LINEBELOW", (0, 0), (-1, -1), 0.25, LINHA),
              ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    for c in alinhar_direita:
        estilo.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
    t.setStyle(TableStyle(estilo))
    return t


def montar(titulo: str, elementos: list) -> bytes:
    buf, doc = documento(titulo)
    doc.build(elementos, onFirstPage=rodape, onLaterPages=rodape)
    return buf.getvalue()


__all__ = ["H1", "SUB", "TXT", "NEG", "Spacer", "Paragraph", "brl", "num", "d_br", "ficha", "tabela", "montar", "mm", "datetime", "VERDE", "NAVY"]
