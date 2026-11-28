"""Entradas (validação) do cadastro_service. Mensagens em português."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from common.validadores import apenas_digitos, cnpj_valido, cpf_valido

Dinheiro = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]
DinheiroPos = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]

# Categorias de trabalhador (tabela de categorias do eSocial, simplificada).
CATEGORIAS = [
    "101 - Empregado - Geral", "103 - Empregado - Aprendiz", "104 - Empregado - Doméstico",
    "106 - Empregado - Contrato a prazo", "111 - Empregado - Intermitente", "301 - Servidor público",
    "701 - Contribuinte individual - Autônomo", "721 - Diretor não empregado",
]
TIPOS_AFASTAMENTO = ["FERIAS", "ATESTADO", "LICENCA_MATERNIDADE", "LICENCA_PATERNIDADE", "LICENCA_NAO_REMUNERADA", "AFASTAMENTO_INSS"]
ROTULO_AFASTAMENTO = {
    "FERIAS": "Férias", "ATESTADO": "Atestado médico", "LICENCA_MATERNIDADE": "Licença-maternidade",
    "LICENCA_PATERNIDADE": "Licença-paternidade", "LICENCA_NAO_REMUNERADA": "Licença não remunerada",
    "AFASTAMENTO_INSS": "Afastamento pelo INSS",
}


def _texto(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip()
    return v or None


class _Base(BaseModel):
    model_config = {"str_strip_whitespace": True}


class EmpresaIn(_Base):
    cnpj: str
    nome_empresa: str = Field(min_length=1, max_length=150)
    categoria: str | None = None
    ativo: bool = True
    copiar_rubricas_de: int | None = None  # só na criação: copia as rubricas de outra empresa

    @field_validator("cnpj")
    @classmethod
    def _cnpj(cls, v: str) -> str:
        if not cnpj_valido(v):
            raise ValueError("CNPJ inválido.")
        return apenas_digitos(v)

    @field_validator("categoria")
    @classmethod
    def _cat(cls, v: str | None) -> str | None:
        v = _texto(v)
        if v is not None and v not in CATEGORIAS:
            raise ValueError("Categoria fora da tabela de categorias de trabalhadores (obrigações acessórias).")
        return v


class CargoIn(_Base):
    codigo: str = Field(min_length=1, max_length=20)
    nome_cargo: str = Field(min_length=1, max_length=100)
    departamento: str | None = Field(default=None, max_length=100)
    faixa_salarial: Dinheiro | None = None
    ativo: bool = True


class ConvencaoIn(_Base):
    sindicato: str = Field(min_length=1, max_length=150)
    vigencia_inicio: date
    vigencia_fim: date
    data_base: date | None = None
    piso_salarial: Dinheiro | None = None
    regras_jornada: str | None = Field(default=None, max_length=200)
    perc_reajuste: Annotated[Decimal, Field(ge=0, le=100, max_digits=5, decimal_places=2)] | None = None
    ativo: bool = True

    @field_validator("vigencia_fim")
    @classmethod
    def _fim(cls, v: date, info) -> date:
        ini = info.data.get("vigencia_inicio")
        if ini and v < ini:
            raise ValueError("O fim da vigência não pode ser anterior ao início.")
        return v


class RubricaIn(_Base):
    id_empresa: int
    codigo: str = Field(min_length=1, max_length=20)
    nome_rubrica: str = Field(min_length=1, max_length=100)
    natureza: Literal["PROVENTO", "DESCONTO", "INFORMATIVA"]
    regra_calculo: str | None = Field(default=None, max_length=200)
    incide_inss: bool
    incide_irrf: bool
    incide_fgts: bool
    conta_contabil: str | None = Field(default=None, max_length=30)
    ativa: bool = True

    @field_validator("conta_contabil", "regra_calculo")
    @classmethod
    def _vazio(cls, v):
        return _texto(v)


class BeneficioIn(_Base):
    nome: str = Field(min_length=1, max_length=100)
    tipo: str = Field(min_length=1, max_length=30)
    forma_calculo: Literal["VALOR", "PERCENTUAL"]
    valor: Dinheiro
    ativo: bool = True

    @field_validator("tipo")
    @classmethod
    def _tipo(cls, v: str) -> str:
        return v.upper()

    @model_validator(mode="after")
    def _pct(self):
        if self.forma_calculo == "PERCENTUAL" and self.valor > 100:
            raise ValueError("O percentual não pode passar de 100.")
        return self


class TabelaLegalIn(_Base):
    tipo: Literal["INSS", "IRRF"]
    vigencia_inicio: date
    vigencia_fim: date | None = None
    faixa_inicial: Dinheiro
    faixa_final: Dinheiro | None = None
    aliquota: Annotated[Decimal, Field(ge=0, le=100, max_digits=5, decimal_places=2)]
    deducao: Dinheiro = Decimal("0")

    @field_validator("faixa_final")
    @classmethod
    def _ff(cls, v, info):
        ini = info.data.get("faixa_inicial")
        if v is not None and ini is not None and v <= ini:
            raise ValueError("A faixa final deve ser maior que a inicial.")
        return v

    @field_validator("vigencia_fim")
    @classmethod
    def _vf(cls, v, info):
        ini = info.data.get("vigencia_inicio")
        if v is not None and ini and v < ini:
            raise ValueError("O fim da vigência não pode ser anterior ao início.")
        return v


class _DadosBancarios(_Base):
    banco: str | None = Field(default=None, max_length=10)
    agencia: str | None = Field(default=None, max_length=10)
    conta: str | None = Field(default=None, max_length=20)
    chave_pix: str | None = Field(default=None, max_length=100)

    @field_validator("banco", "agencia", "conta", "chave_pix")
    @classmethod
    def _v(cls, v):
        return _texto(v)


class ColaboradorIn(_DadosBancarios):
    id_empresa: int
    id_cargo: int
    id_cct: int
    matricula: str | None = Field(default=None, max_length=20)
    cpf: str
    nome_completo: str = Field(min_length=1, max_length=150)
    rg: str | None = Field(default=None, max_length=20)
    data_nascimento: date
    endereco: str | None = Field(default=None, max_length=200)
    telefone: str | None = Field(default=None, max_length=20)
    email: str | None = Field(default=None, max_length=100)
    data_admissao: date
    salario: DinheiroPos
    jornada_trabalho: str | None = Field(default="220 h/mês", max_length=50)
    criar_usuario: bool = False  # só na admissão: cria o usuário do portal

    @field_validator("cpf")
    @classmethod
    def _cpf(cls, v: str) -> str:
        if not cpf_valido(v):
            raise ValueError("CPF inválido.")
        return apenas_digitos(v)

    @field_validator("matricula", "rg", "endereco", "telefone", "email", "jornada_trabalho")
    @classmethod
    def _vazio(cls, v):
        return _texto(v)

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        if v and ("@" not in v or v.startswith("@") or v.endswith("@")):
            raise ValueError("E-mail inválido.")
        return v

    @field_validator("data_nascimento")
    @classmethod
    def _nasc(cls, v: date) -> date:
        if v >= date.today():
            raise ValueError("A data de nascimento deve ser anterior a hoje.")
        return v


class DemissaoIn(_Base):
    data_demissao: date
    motivo_demissao: str = Field(min_length=1, max_length=200)
    confirmar_estabilidade: bool = False


class ReadmissaoIn(_Base):
    data_admissao: date
    id_cargo: int
    salario: DinheiroPos


class DependenteIn(_Base):
    nome: str = Field(min_length=1, max_length=150)
    data_nascimento: date
    grau_parentesco: str = Field(min_length=1, max_length=50)
    dependente_irrf: bool
    salario_familia: bool
    ativo: bool = True

    @field_validator("data_nascimento")
    @classmethod
    def _n(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("A data de nascimento não pode ser futura.")
        return v


class PensaoIn(_DadosBancarios):
    beneficiario: str = Field(min_length=1, max_length=150)
    tipo_calculo: Literal["PERCENTUAL", "VALOR"]
    valor: DinheiroPos
    data_inicio: date
    data_fim: date | None = None
    ativo: bool = True

    @field_validator("data_fim")
    @classmethod
    def _f(cls, v, info):
        ini = info.data.get("data_inicio")
        if v is not None and ini and v < ini:
            raise ValueError("O fim da vigência não pode ser anterior ao início.")
        return v

    @model_validator(mode="after")
    def _regras(self):
        if self.tipo_calculo == "PERCENTUAL" and self.valor > 100:
            raise ValueError("O percentual não pode passar de 100.")
        return self


class BeneficioColabIn(_Base):
    id_beneficio: int
    data_inicio: date
    data_fim: date | None = None

    @field_validator("data_fim")
    @classmethod
    def _f(cls, v, info):
        ini = info.data.get("data_inicio")
        if v is not None and ini and v < ini:
            raise ValueError("A data de término não pode ser anterior à data de início.")
        return v


class EncerrarIn(_Base):
    data_fim: date


class AfastamentoIn(_Base):
    tipo: Literal["FERIAS", "ATESTADO", "LICENCA_MATERNIDADE", "LICENCA_PATERNIDADE", "LICENCA_NAO_REMUNERADA", "AFASTAMENTO_INSS"]
    data_inicio: date
    data_fim: date | None = None
    motivo: str | None = Field(default=None, max_length=200)

    @field_validator("data_fim")
    @classmethod
    def _f(cls, v, info):
        ini = info.data.get("data_inicio")
        if v is not None and ini and v < ini:
            raise ValueError("A data de término não pode ser anterior à data de início.")
        return v

    @field_validator("motivo")
    @classmethod
    def _m(cls, v):
        return _texto(v)


class EstabilidadeIn(_Base):
    tipo: str = Field(min_length=1, max_length=50)
    data_inicio: date
    prazo_vigencia: date

    @field_validator("prazo_vigencia")
    @classmethod
    def _f(cls, v, info):
        ini = info.data.get("data_inicio")
        if ini and v < ini:
            raise ValueError("O término não pode ser anterior ao início.")
        return v
