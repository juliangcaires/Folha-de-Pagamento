"""Remessa bancária (layout simplificado, mockado).

Arquivo texto de largura fixa, uma linha por registro:

  Cabeçalho (1 linha)  "0" + CNPJ(14) + nome da empresa(30) + data de geração AAAAMMDD(8) + padrão(4: CNAB/PIX_) + competência AAAAMM(6)
  Detalhe (N linhas)   "1" + sequência(5) + CPF(11) + nome(30) + banco(3) + agência(5) + conta(12) + valor em centavos(13)      [CNAB]
                       "1" + sequência(5) + CPF(11) + nome(30) + chave PIX(40) + valor em centavos(13)                         [PIX]
  Trailer (1 linha)    "9" + quantidade de pagamentos(5) + valor total em centavos(15)

Valores = líquido de cada holerite. Quem não tem dados bancários só entra se o analista pedir para excluí-lo.
"""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from common.config import carregar_config
from common.modelos import Colaborador, Competencia, Empresa, Holerite
from common.tempo import hoje

from .base import ROTULO  # noqa: F401


def _tem_dados(c: Colaborador, padrao: str) -> bool:
    if padrao == "PIX":
        return bool(c.chave_pix)
    return bool(c.banco and c.agencia and c.conta)


def pagamentos(sessao: Session, comp: Competencia, padrao: str) -> tuple[list[tuple[Colaborador, Decimal]], list[Colaborador]]:
    q = (select(Holerite, Colaborador).join(Colaborador, Colaborador.id_colaborador == Holerite.id_colaborador)
         .where(Holerite.id_competencia == comp.id_competencia, Holerite.valor_liquido > 0).order_by(Colaborador.nome_completo))
    ok, faltando = [], []
    for h, c in sessao.execute(q):
        if _tem_dados(c, padrao):
            ok.append((c, h.valor_liquido))
        else:
            faltando.append(c)
    return ok, faltando


def _txt(v: str, n: int) -> str:
    return (v or "")[:n].ljust(n)


def _num(v: str, n: int) -> str:
    return "".join(ch for ch in (v or "") if ch.isdigit())[-n:].rjust(n, "0")


def gerar_arquivo(sessao: Session, comp: Competencia, padrao: str, itens: list[tuple[Colaborador, Decimal]]) -> str:
    emp = sessao.get(Empresa, comp.id_empresa)
    linhas = ["0" + _num(emp.cnpj, 14) + _txt(emp.nome_empresa.upper(), 30) + f"{hoje():%Y%m%d}" + _txt("PIX" if padrao == "PIX" else "CNAB", 4)
              + comp.mes_ano[3:] + comp.mes_ano[:2]]
    total = Decimal("0")
    for i, (c, valor) in enumerate(itens, start=1):
        cent = int((Decimal(valor) * 100).to_integral_value())
        total += valor
        if padrao == "PIX":
            linhas.append("1" + _num(str(i), 5) + _num(c.cpf, 11) + _txt(c.nome_completo.upper(), 30) + _txt(c.chave_pix or "", 40) + _num(str(cent), 13))
        else:
            linhas.append("1" + _num(str(i), 5) + _num(c.cpf, 11) + _txt(c.nome_completo.upper(), 30) + _num(c.banco or "", 3) + _num(c.agencia or "", 5)
                          + _num(c.conta or "", 12) + _num(str(cent), 13))
    linhas.append("9" + _num(str(len(itens)), 5) + _num(str(int((total * 100).to_integral_value())), 15))
    return "\r\n".join(linhas) + "\r\n"


def salvar(id_remessa: int, comp: Competencia, texto: str) -> str:
    pasta = carregar_config().storage_dir / "remessas"
    pasta.mkdir(parents=True, exist_ok=True)
    nome = f"remessa_{comp.mes_ano.replace('/', '-')}_{id_remessa}.txt"
    (pasta / nome).write_text(texto, encoding="ascii", errors="replace")
    return f"remessas/{nome}"
