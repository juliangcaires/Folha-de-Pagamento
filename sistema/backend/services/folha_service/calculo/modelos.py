"""Estruturas de entrada e saída do motor de cálculo (sem acesso ao banco)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass
class RubricaInfo:
    id_rubrica: int
    codigo: str
    nome: str
    natureza: str  # PROVENTO | DESCONTO | INFORMATIVA
    incide_inss: bool
    incide_irrf: bool
    incide_fgts: bool
    ativa: bool = True


@dataclass
class EventoIn:
    id_rubrica: int
    quantidade: Decimal | None
    valor: Decimal | None


@dataclass
class AfastamentoIn:
    tipo: str
    data_inicio: date
    data_fim: date | None


@dataclass
class PensaoIn:
    tipo_calculo: str  # PERCENTUAL | VALOR
    valor: Decimal
    data_inicio: date
    data_fim: date | None
    ativo: bool = True


@dataclass
class BeneficioIn:
    tipo: str
    nome: str
    forma_calculo: str  # VALOR | PERCENTUAL
    valor: Decimal
    data_inicio: date
    data_fim: date | None


@dataclass
class FaixaTabela:
    faixa_inicial: Decimal
    faixa_final: Decimal | None
    aliquota: Decimal
    deducao: Decimal = Decimal("0")


@dataclass
class ColaboradorIn:
    id_colaborador: int
    nome: str
    salario: Decimal
    jornada_texto: str | None
    data_admissao: date
    data_demissao: date | None
    situacao: str
    dependentes_irrf: int = 0
    eventos: list[EventoIn] = field(default_factory=list)
    afastamentos: list[AfastamentoIn] = field(default_factory=list)
    pensao: PensaoIn | None = None
    beneficios: list[BeneficioIn] = field(default_factory=list)


@dataclass
class ContextoCalculo:
    ano: int
    mes: int
    rubricas: dict[str, RubricaInfo]  # por código
    inss: list[FaixaTabela]
    irrf: list[FaixaTabela]
    deducao_dependente: Decimal
    aliquota_fgts: Decimal

    @property
    def primeiro(self) -> date:
        return date(self.ano, self.mes, 1)

    @property
    def ultimo(self) -> date:
        from calendar import monthrange
        return date(self.ano, self.mes, monthrange(self.ano, self.mes)[1])


@dataclass
class ItemResultado:
    codigo: str
    id_rubrica: int
    nome: str
    natureza: str
    referencia: Decimal | None
    valor: Decimal


@dataclass
class ResultadoColaborador:
    id_colaborador: int
    nome: str
    itens: list[ItemResultado]
    total_proventos: Decimal
    total_descontos: Decimal
    base_inss: Decimal
    valor_inss: Decimal
    base_irrf: Decimal
    valor_irrf: Decimal
    base_fgts: Decimal
    valor_fgts: Decimal
    valor_liquido: Decimal
    dias_trabalhados: int
    inconsistencias: list[str] = field(default_factory=list)
