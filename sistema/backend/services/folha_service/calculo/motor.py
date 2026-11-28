"""Motor de cálculo da folha (plano, seção 3.5). Funções PURAS: recebem dados e devolvem o resultado.

O mesmo código atende o Calcular (que grava) e o Simular (que não grava).
Dinheiro sempre em ``Decimal`` com ROUND_HALF_UP; o INSS é arredondado só no final.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from common.dinheiro import arredondar

from .. import config as cfg
from .modelos import (AfastamentoIn, ColaboradorIn, ContextoCalculo, FaixaTabela, ItemResultado, ResultadoColaborador,
                      RubricaInfo)

ZERO = Decimal("0")


# ------------------------------------------------------------------------------ utilidades
def horas_mensais(jornada: str | None) -> Decimal:
    """Lê "220 h/mês" (ou "180 horas mensais"). Sem número reconhecível, usa o padrão (220)."""
    if jornada:
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:h|horas?)\s*(?:/\s*m[eê]s|mensais)", jornada, re.IGNORECASE)
        if m:
            v = Decimal(m.group(1).replace(",", "."))
            if v > 0:
                return v
    return cfg.HORAS_MENSAIS_PADRAO


def elegivel(situacao: str, admissao: date, demissao: date | None, primeiro: date, ultimo: date) -> bool:
    """Quem entra na folha do mês: ATIVOS já admitidos e DESLIGADOS dentro do próprio mês."""
    if admissao > ultimo:
        return False
    if situacao == "ATIVO":
        return demissao is None or demissao >= primeiro
    if situacao == "DESLIGADO":
        return demissao is not None and primeiro <= demissao <= ultimo
    return False


def _dias_sobrepostos(a: AfastamentoIn, primeiro: date, ultimo: date) -> int:
    ini = max(a.data_inicio, primeiro)
    fim = min(a.data_fim or ultimo, ultimo)
    return max(0, (fim - ini).days + 1)


def inss_progressivo(base: Decimal, faixas: list[FaixaTabela]) -> Decimal:
    """Aplica cada faixa só sobre a parte da base que cai nela, até o teto. Arredonda só no final."""
    total = ZERO
    inferior = ZERO
    for f in sorted(faixas, key=lambda x: x.faixa_inicial):
        limite = f.faixa_final if f.faixa_final is not None else base
        parcela = min(base, limite) - inferior
        if parcela > 0:
            total += parcela * f.aliquota / Decimal(100)
        inferior = limite
        if base <= limite:
            break
    return arredondar(total)


def faixa_irrf(base: Decimal, faixas: list[FaixaTabela]) -> FaixaTabela | None:
    for f in sorted(faixas, key=lambda x: x.faixa_inicial):
        if f.faixa_final is None or base <= f.faixa_final:
            return f
    return None


def irrf_valor(base: Decimal, faixas: list[FaixaTabela]) -> Decimal:
    f = faixa_irrf(base, faixas)
    if f is None or base <= 0:
        return ZERO
    return max(ZERO, arredondar(base * f.aliquota / Decimal(100) - f.deducao))


def valor_do_evento(codigo: str, quantidade: Decimal | None, valor: Decimal | None, salario: Decimal,
                    jornada: str | None) -> Decimal | None:
    """Valor (R$) de um evento. Rubricas com regra (002, 003, 004, 101) e quantidade: calcula;
    senão, usa o valor informado (comissão, bônus...). ``None`` = faltou informação."""
    if quantidade is not None and (codigo in cfg.MULTIPLICADOR_HORA or codigo == cfg.FALTAS):
        if codigo == cfg.FALTAS:
            return arredondar(quantidade * salario / Decimal(cfg.DIAS_BASE))
        return arredondar(quantidade * (salario / horas_mensais(jornada)) * cfg.MULTIPLICADOR_HORA[codigo])
    if valor is not None:
        return arredondar(valor)
    return None


# ---------------------------------------------------------------------------------- cálculo
def calcular_colaborador(c: ColaboradorIn, ctx: ContextoCalculo) -> ResultadoColaborador:
    inconsistencias: list[str] = []
    primeiro, ultimo = ctx.primeiro, ctx.ultimo
    salario = c.salario
    salario_dia = salario / Decimal(cfg.DIAS_BASE)

    # 1. Dias e base (mês comercial de 30 dias; admissão/demissão no mês => proporcional).
    ini = max(c.data_admissao, primeiro)
    fim = min(c.data_demissao or ultimo, ultimo)
    dia_ini = 1 if ini <= primeiro else min(ini.day, cfg.DIAS_BASE)
    dia_fim = cfg.DIAS_BASE if fim >= ultimo else min(fim.day, cfg.DIAS_BASE)
    dias_trab = max(0, dia_fim - dia_ini + 1)

    # 2. Férias e licença não remunerada (outros afastamentos não alteram o cálculo: simplificação documentada).
    dias_ferias = min(dias_trab, sum(_dias_sobrepostos(a, ini, fim) for a in c.afastamentos if a.tipo == "FERIAS"))
    dias_licenca = min(dias_trab - dias_ferias,
                       sum(_dias_sobrepostos(a, ini, fim) for a in c.afastamentos if a.tipo == "LICENCA_NAO_REMUNERADA"))
    dias_salario = max(0, dias_trab - dias_ferias - dias_licenca)

    proventos: list[tuple[RubricaInfo, Decimal | None, Decimal]] = []
    descontos: list[tuple[RubricaInfo, Decimal | None, Decimal]] = []

    def rubrica(codigo: str) -> RubricaInfo | None:
        r = ctx.rubricas.get(codigo)
        if r is None:
            inconsistencias.append(f"Rubrica {codigo} não cadastrada para a empresa: o item foi ignorado.")
        return r

    r = rubrica(cfg.SALARIO)
    if r:
        proventos.append((r, Decimal(dias_salario), arredondar(salario_dia * dias_salario)))
    if dias_ferias:
        r7, r8 = rubrica(cfg.FERIAS), rubrica(cfg.TERCO_FERIAS)
        v7 = arredondar(salario_dia * dias_ferias)
        if r7:
            proventos.append((r7, Decimal(dias_ferias), v7))
        if r8:
            proventos.append((r8, None, arredondar(v7 / Decimal(3))))

    # 3. Eventos da competência (um item por rubrica; REVISAR entra no cálculo mas bloqueia o fechamento).
    por_rubrica: dict[int, list] = {}
    for e in c.eventos:
        por_rubrica.setdefault(e.id_rubrica, []).append(e)
    por_id = {ri.id_rubrica: ri for ri in ctx.rubricas.values()}
    for id_rubrica, evs in por_rubrica.items():
        ri = por_id.get(id_rubrica)
        if ri is None:
            inconsistencias.append(f"Evento com rubrica inexistente (id {id_rubrica}).")
            continue
        if not ri.ativa:
            inconsistencias.append(f"Evento com rubrica inativa: {ri.codigo} - {ri.nome}.")
        if ri.natureza == "INFORMATIVA" or ri.codigo in cfg.RUBRICAS_AUTOMATICAS:
            inconsistencias.append(f"A rubrica {ri.codigo} - {ri.nome} é calculada automaticamente e o lançamento foi ignorado.")
            continue
        quantidade = sum((e.quantidade for e in evs if e.quantidade is not None), ZERO) if any(e.quantidade is not None for e in evs) else None
        total = ZERO
        for e in evs:
            v = valor_do_evento(ri.codigo, e.quantidade, e.valor, salario, c.jornada_texto)
            if v is None:
                inconsistencias.append(f"Evento sem valor para a rubrica {ri.codigo} - {ri.nome}.")
            else:
                total += v
        (proventos if ri.natureza == "PROVENTO" else descontos).append((ri, quantidade, arredondar(total)))

    # 4. Bases de incidência: proventos menos descontos que têm incidência marcada.
    def base(attr: str) -> Decimal:
        b = sum((v for ri, _, v in proventos if getattr(ri, attr)), ZERO) - sum((v for ri, _, v in descontos if getattr(ri, attr)), ZERO)
        return arredondar(max(ZERO, b))

    base_inss, base_irrf_bruta, base_fgts = base("incide_inss"), base("incide_irrf"), base("incide_fgts")
    total_proventos = arredondar(sum((v for _, _, v in proventos), ZERO))

    # 5. INSS progressivo.
    valor_inss = inss_progressivo(base_inss, ctx.inss) if base_inss > 0 else ZERO
    ri = ctx.rubricas.get(cfg.INSS)
    if valor_inss > 0:
        if ri:
            descontos.append((ri, None, valor_inss))
        else:
            inconsistencias.append("Rubrica 102 (INSS) não cadastrada para a empresa: o item foi ignorado.")

    # 6. Pensão alimentícia (ativa e vigente na competência).
    valor_pensao = ZERO
    p = c.pensao
    if p and p.ativo and p.data_inicio <= ultimo and (p.data_fim is None or p.data_fim >= primeiro):
        if p.tipo_calculo == "PERCENTUAL":
            valor_pensao = arredondar((total_proventos - valor_inss) * p.valor / Decimal(100))
            ref = p.valor
        else:
            valor_pensao = arredondar(p.valor)
            ref = None
        if valor_pensao > 0:
            rp = rubrica(cfg.PENSAO)
            if rp:
                descontos.append((rp, ref, valor_pensao))

    # 7. IRRF: base = bruta − INSS − dependentes × dedução − pensão.
    deducao_dependentes = arredondar(ctx.deducao_dependente * c.dependentes_irrf)
    base_irrf = arredondar(max(ZERO, base_irrf_bruta - valor_inss - deducao_dependentes - valor_pensao))
    valor_irrf = irrf_valor(base_irrf, ctx.irrf)
    if valor_irrf > 0:
        fx = faixa_irrf(base_irrf, ctx.irrf)
        rr = rubrica(cfg.IRRF)
        if rr:
            descontos.append((rr, fx.aliquota if fx else None, valor_irrf))

    # 8. Benefícios ativos e vigentes na competência.
    salario_base_item = next((v for ri, _, v in proventos if ri.codigo == cfg.SALARIO), ZERO)
    for b in c.beneficios:
        if not (b.data_inicio <= ultimo and (b.data_fim is None or b.data_fim >= primeiro)):
            continue
        codigo = cfg.MAPA_BENEFICIO_RUBRICA.get(b.tipo)
        valor = arredondar(salario_base_item * b.valor / Decimal(100)) if b.forma_calculo == "PERCENTUAL" else arredondar(b.valor)
        if valor <= 0:
            continue
        if codigo is None:
            inconsistencias.append(f"Benefício '{b.nome}' ({b.tipo}) sem rubrica de desconto mapeada: ignorado.")
            continue
        rb = rubrica(codigo)
        if rb:
            descontos.append((rb, b.valor if b.forma_calculo == "PERCENTUAL" else None, valor))

    # 9. FGTS (informativa: encargo do empregador, não desconta do colaborador).
    valor_fgts = arredondar(base_fgts * ctx.aliquota_fgts / Decimal(100))

    total_descontos = arredondar(sum((v for _, _, v in descontos), ZERO))
    liquido = arredondar(total_proventos - total_descontos)
    if liquido < 0:
        inconsistencias.append(f"Valor líquido negativo ({liquido}).")

    # 10. Itens do holerite = memória de cálculo por rubrica (um por rubrica).
    def item(ri: RubricaInfo, ref: Decimal | None, valor: Decimal) -> ItemResultado:
        return ItemResultado(ri.codigo, ri.id_rubrica, ri.nome, ri.natureza, ref, valor)

    itens = [item(*t) for t in proventos + descontos]
    rf = ctx.rubricas.get(cfg.FGTS)
    if rf and valor_fgts > 0:
        itens.append(item(rf, ctx.aliquota_fgts, valor_fgts))
    itens.sort(key=lambda i: i.codigo)

    return ResultadoColaborador(
        id_colaborador=c.id_colaborador, nome=c.nome, itens=itens, total_proventos=total_proventos,
        total_descontos=total_descontos, base_inss=base_inss, valor_inss=valor_inss, base_irrf=base_irrf, valor_irrf=valor_irrf,
        base_fgts=base_fgts, valor_fgts=valor_fgts, valor_liquido=liquido, dias_trabalhados=dias_trab, inconsistencias=inconsistencias)


def calcular_folha(colaboradores: list[ColaboradorIn], ctx: ContextoCalculo) -> list[ResultadoColaborador]:
    """Calcula todos os colaboradores elegíveis da lista (a elegibilidade é checada aqui também)."""
    return [calcular_colaborador(c, ctx) for c in colaboradores
            if elegivel(c.situacao, c.data_admissao, c.data_demissao, ctx.primeiro, ctx.ultimo)]
