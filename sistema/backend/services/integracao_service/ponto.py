"""Importar ponto eletrônico: CSV ``matricula_ou_cpf;data;he50;he100;faltas;adicional_noturno`` ou busca mockada."""
from __future__ import annotations

import csv
import io
import calendar
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from common.modelos import Colaborador, Competencia, EventoFolha, Rubrica
from common.validadores import apenas_digitos

from folha_service.calculo.motor import elegivel

# coluna do arquivo -> código da rubrica do evento gerado
COLUNAS = {"he50": "002", "he100": "003", "faltas": "101", "adicional_noturno": "004"}
CABECALHO = ["matricula_ou_cpf", "data", *COLUNAS]


def _dec(texto: str) -> Decimal:
    t = (texto or "").strip().replace(",", ".")
    if t == "":
        return Decimal("0")
    v = Decimal(t)
    if v < 0:
        raise InvalidOperation
    return v


def _indices(sessao: Session, comp: Competencia) -> tuple[dict, dict, dict]:
    cols = list(sessao.scalars(select(Colaborador).where(Colaborador.id_empresa == comp.id_empresa)))
    por_mat = {c.matricula.strip().upper(): c for c in cols if c.matricula}
    por_cpf = {c.cpf: c for c in cols}
    rub = {r.codigo: r for r in sessao.scalars(select(Rubrica).where(Rubrica.id_empresa == comp.id_empresa))}
    return por_mat, por_cpf, rub


def ler_csv(conteudo: bytes) -> list[list[str]]:
    texto = conteudo.decode("utf-8-sig", errors="replace")
    amostra = texto.splitlines()[0] if texto.strip() else ""
    delim = ";" if ";" in amostra else ","
    return [[c.strip() for c in linha] for linha in csv.reader(io.StringIO(texto), delimiter=delim) if any(c.strip() for c in linha)]


def mock_do_sistema_de_ponto(sessao: Session, comp: Competencia) -> list[list[str]]:
    """Dados DETERMINÍSTICOS (mesmo resultado em toda chamada) para quem está na folha da competência."""
    mes, ano = (int(x) for x in comp.mes_ano.split("/"))
    primeiro, ultimo = date(ano, mes, 1), date(ano, mes, calendar.monthrange(ano, mes)[1])
    linhas = []
    cols = [c for c in sessao.scalars(select(Colaborador).where(Colaborador.id_empresa == comp.id_empresa).order_by(Colaborador.id_colaborador))
            if elegivel(c.situacao, c.data_admissao, c.data_demissao, primeiro, ultimo)]
    for c in cols:
        ident = c.matricula or c.cpf
        d1 = max(primeiro.replace(day=3 + c.id_colaborador % 20), c.data_admissao)
        if d1 > min(ultimo, date(ano, mes, 28)):
            continue
        linhas.append([ident, d1.isoformat(), str(1 + (c.id_colaborador * 7) % 5), "0", "0", "0"])
        if c.id_colaborador % 6 == 0:
            linhas.append([ident, d1.replace(day=min(28, d1.day + 1)).isoformat(), "0", "2", "0", "0"])
        if c.id_colaborador % 5 == 0:
            linhas.append([ident, d1.replace(day=min(28, d1.day + 2)).isoformat(), "0", "0", "0", "6"])
        if c.id_colaborador % 4 == 0:
            linhas.append([ident, d1.replace(day=min(28, d1.day + 3)).isoformat(), "0", "0", "1", "0"])
    return linhas


def importar(sessao: Session, comp: Competencia, linhas: list[list[str]]) -> dict:
    """Converte as linhas em eventos (origem PONTO, status PENDENTE) sem duplicar (colaborador, competência, rubrica, data)."""
    por_mat, por_cpf, rub = _indices(sessao, comp)
    mes, ano = (int(x) for x in comp.mes_ano.split("/"))
    primeiro = date(ano, mes, 1)
    ultimo_dia = date(ano, mes, calendar.monthrange(ano, mes)[1])
    inconsist: list[dict] = []
    criados, duplicados, lidas, ids = 0, 0, 0, []
    if linhas and [c.lower() for c in linhas[0][:2]] == CABECALHO[:2]:
        linhas = linhas[1:]
        base_n = 2
    else:
        base_n = 1
    for n, l in enumerate(linhas, start=base_n):
        lidas += 1
        if len(l) < 3:
            inconsist.append({"linha": n, "mensagem": "Linha com poucas colunas (esperado: matricula_ou_cpf;data;he50;he100;faltas;adicional_noturno)."})
            continue
        ident = l[0].strip()
        colab = por_mat.get(ident.upper()) or por_cpf.get(apenas_digitos(ident))
        if colab is None:
            inconsist.append({"linha": n, "mensagem": f"Matrícula ou CPF não encontrado: '{ident}'."})
            continue
        try:
            data = date.fromisoformat(l[1].strip()) if "-" in l[1] else date(int(l[1][6:10]), int(l[1][3:5]), int(l[1][0:2]))
        except (ValueError, IndexError):
            inconsist.append({"linha": n, "mensagem": f"Data inválida: '{l[1]}' (use aaaa-mm-dd ou dd/mm/aaaa)."})
            continue
        if not (primeiro <= data <= ultimo_dia):
            inconsist.append({"linha": n, "mensagem": f"Data {data:%d/%m/%Y} fora da competência {comp.mes_ano}."})
            continue
        if not elegivel(colab.situacao, colab.data_admissao, colab.data_demissao, primeiro, ultimo_dia):
            inconsist.append({"linha": n, "mensagem": f"{colab.nome_completo} não tem vínculo ativo na competência."})
            continue
        for i, (coluna, codigo) in enumerate(COLUNAS.items(), start=2):
            try:
                valor = _dec(l[i]) if i < len(l) else Decimal("0")
            except (InvalidOperation, ValueError):
                inconsist.append({"linha": n, "mensagem": f"Valor inválido na coluna {coluna}: '{l[i]}'."})
                continue
            if valor == 0:
                continue
            r = rub.get(codigo)
            if r is None or not r.ativa:
                inconsist.append({"linha": n, "mensagem": f"Rubrica {codigo} ({coluna}) inexistente ou inativa na empresa."})
                continue
            if sessao.scalar(select(EventoFolha.id_evento).where(EventoFolha.id_colaborador == colab.id_colaborador, EventoFolha.id_competencia == comp.id_competencia,
                                                                 EventoFolha.id_rubrica == r.id_rubrica, EventoFolha.data_evento == data)):
                duplicados += 1
                continue
            e = EventoFolha(id_colaborador=colab.id_colaborador, id_competencia=comp.id_competencia, id_rubrica=r.id_rubrica, data_evento=data, quantidade=valor,
                            status="PENDENTE", origem="PONTO", observacao="Importado do ponto eletrônico")
            sessao.add(e)
            sessao.flush()
            ids.append(e.id_evento)
            criados += 1
    return {"linhas_lidas": lidas, "eventos_criados": criados, "duplicados_ignorados": duplicados, "inconsistencias": inconsist, "ids_eventos": ids}
