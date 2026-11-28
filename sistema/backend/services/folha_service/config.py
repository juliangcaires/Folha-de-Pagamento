"""Parâmetros do cálculo da folha (valores de referência, mockados e documentados)."""
from decimal import Decimal

# Dedução mensal por dependente no IRRF. Valor de referência de 2025 (R$ 189,59), mockado: pode ser trocado aqui.
DEDUCAO_DEPENDENTE_IRRF = Decimal("189.59")

# FGTS: 8% da base do FGTS (encargo do empregador, rubrica 201 informativa: não desconta do colaborador).
ALIQUOTA_FGTS = Decimal("8")

# Horas mensais usadas no valor-hora quando a jornada do colaborador não informa "NNN h/mês".
HORAS_MENSAIS_PADRAO = Decimal("220")

# Mês comercial de 30 dias: salário-dia = salário ÷ 30 (proporcionalidade de admissão/demissão, faltas e férias).
DIAS_BASE = 30

# Rubricas "de sistema" (códigos do seed/plano, seção 3.4).
SALARIO = "001"
HE_50, HE_100, ADICIONAL_NOTURNO = "002", "003", "004"
FERIAS, TERCO_FERIAS = "007", "008"
FALTAS = "101"
INSS, IRRF, PENSAO = "102", "103", "104"
FGTS = "201"

# Multiplicadores de hora por rubrica de evento.
MULTIPLICADOR_HORA = {HE_50: Decimal("1.5"), HE_100: Decimal("2"), ADICIONAL_NOTURNO: Decimal("0.2")}

# Rubricas que o motor calcula sozinho: não podem receber lançamento manual (evitaria contar duas vezes).
RUBRICAS_AUTOMATICAS = {"001", "007", "008", "102", "103", "104", "105", "106", "107", "201"}

# Ligação entre o TIPO do benefício e a rubrica de desconto onde ele aparece no holerite.
# VA tem valor R$ 0,00 no seed e não possui rubrica de desconto.
MAPA_BENEFICIO_RUBRICA = {"VT": "105", "VR": "106", "SAUDE": "107"}
