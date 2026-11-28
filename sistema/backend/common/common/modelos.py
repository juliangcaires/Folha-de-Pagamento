"""Modelos SQLAlchemy de TODAS as tabelas, mapeando exatamente o SQL do repositório.

O schema é criado pelos scripts SQL (``Folha_pagamento.sql`` + ``02_ajustes_v2_1.sql``).
O ORM só mapeia: ``create_all`` nunca é usado.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, Boolean, Date, DateTime, Enum, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def _dec(p: int = 10, s: int = 2):
    return Numeric(p, s, asdecimal=True)


class Empresa(Base):
    __tablename__ = "empresa"
    id_empresa: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cnpj: Mapped[str] = mapped_column(String(14))
    nome_empresa: Mapped[str] = mapped_column(String(150))
    categoria: Mapped[str | None] = mapped_column(String(50))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class Cargo(Base):
    __tablename__ = "cargo"
    id_cargo: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codigo: Mapped[str] = mapped_column(String(20))
    nome_cargo: Mapped[str] = mapped_column(String(100))
    departamento: Mapped[str | None] = mapped_column(String(100))
    faixa_salarial: Mapped[Decimal | None] = mapped_column(_dec())
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class ConvencaoColetiva(Base):
    __tablename__ = "convencao_coletiva"
    id_cct: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sindicato: Mapped[str] = mapped_column(String(150))
    vigencia_inicio: Mapped[date] = mapped_column(Date)
    vigencia_fim: Mapped[date] = mapped_column(Date)
    data_base: Mapped[date | None] = mapped_column(Date)
    piso_salarial: Mapped[Decimal | None] = mapped_column(_dec())
    regras_jornada: Mapped[str | None] = mapped_column(String(200))
    perc_reajuste: Mapped[Decimal | None] = mapped_column(_dec(5, 2))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class TabelaLegal(Base):
    __tablename__ = "tabela_legal"
    id_tabela: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tipo: Mapped[str] = mapped_column(Enum("INSS", "IRRF", name="tipo_tabela_legal"))
    vigencia_inicio: Mapped[date] = mapped_column(Date)
    vigencia_fim: Mapped[date | None] = mapped_column(Date)
    faixa_inicial: Mapped[Decimal] = mapped_column(_dec())
    faixa_final: Mapped[Decimal | None] = mapped_column(_dec())
    aliquota: Mapped[Decimal] = mapped_column(_dec(5, 2))
    deducao: Mapped[Decimal] = mapped_column(_dec(), default=Decimal("0"))


class Rubrica(Base):
    __tablename__ = "rubrica"
    id_rubrica: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_empresa: Mapped[int] = mapped_column(ForeignKey("empresa.id_empresa"))
    codigo: Mapped[str] = mapped_column(String(20))
    nome_rubrica: Mapped[str] = mapped_column(String(100))
    natureza: Mapped[str] = mapped_column(Enum("PROVENTO", "DESCONTO", "INFORMATIVA", name="natureza_rubrica"))
    regra_calculo: Mapped[str | None] = mapped_column(String(200))
    incide_inss: Mapped[bool] = mapped_column(Boolean, default=False)
    incide_irrf: Mapped[bool] = mapped_column(Boolean, default=False)
    incide_fgts: Mapped[bool] = mapped_column(Boolean, default=False)
    conta_contabil: Mapped[str | None] = mapped_column(String(30))
    ativa: Mapped[bool] = mapped_column(Boolean, default=True)


class CertificadoDigital(Base):
    __tablename__ = "certificado_digital"
    id_certificado: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_empresa: Mapped[int] = mapped_column(ForeignKey("empresa.id_empresa"))
    tipo: Mapped[str] = mapped_column(Enum("A1", "A3", name="tipo_certificado"))
    nome_arquivo: Mapped[str | None] = mapped_column(String(255))
    senha_criptografada: Mapped[str | None] = mapped_column(String(255))
    validade: Mapped[date] = mapped_column(Date)


class Beneficio(Base):
    __tablename__ = "beneficio"
    id_beneficio: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String(100))
    tipo: Mapped[str] = mapped_column(String(30))
    forma_calculo: Mapped[str] = mapped_column(Enum("VALOR", "PERCENTUAL", name="forma_beneficio"))
    valor: Mapped[Decimal] = mapped_column(_dec())
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class Competencia(Base):
    __tablename__ = "competencia"
    id_competencia: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_empresa: Mapped[int] = mapped_column(ForeignKey("empresa.id_empresa"))
    mes_ano: Mapped[str] = mapped_column(String(7))
    status: Mapped[str] = mapped_column(Enum("ABERTA", "FECHADA", name="status_competencia"), default="ABERTA")
    data_fechamento: Mapped[date | None] = mapped_column(Date)
    responsavel: Mapped[str | None] = mapped_column(String(150))


class Colaborador(Base):
    __tablename__ = "colaborador"
    id_colaborador: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_empresa: Mapped[int] = mapped_column(ForeignKey("empresa.id_empresa"))
    id_cargo: Mapped[int] = mapped_column(ForeignKey("cargo.id_cargo"))
    id_cct: Mapped[int] = mapped_column(ForeignKey("convencao_coletiva.id_cct"))
    matricula: Mapped[str | None] = mapped_column(String(20))  # ajuste v2.1
    cpf: Mapped[str] = mapped_column(String(11))
    nome_completo: Mapped[str] = mapped_column(String(150))
    rg: Mapped[str | None] = mapped_column(String(20))
    data_nascimento: Mapped[date | None] = mapped_column(Date)
    endereco: Mapped[str | None] = mapped_column(String(200))
    telefone: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(100))
    data_admissao: Mapped[date] = mapped_column(Date)
    salario: Mapped[Decimal] = mapped_column(_dec())
    jornada_trabalho: Mapped[str | None] = mapped_column(String(50))
    banco: Mapped[str | None] = mapped_column(String(10))
    agencia: Mapped[str | None] = mapped_column(String(10))
    conta: Mapped[str | None] = mapped_column(String(20))
    chave_pix: Mapped[str | None] = mapped_column(String(100))
    situacao: Mapped[str] = mapped_column(Enum("ATIVO", "INATIVO", "DESLIGADO", name="situacao_colaborador"), default="ATIVO")
    data_demissao: Mapped[date | None] = mapped_column(Date)
    motivo_demissao: Mapped[str | None] = mapped_column(String(200))


class Usuario(Base):
    __tablename__ = "usuario"
    id_usuario: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_colaborador: Mapped[int | None] = mapped_column(ForeignKey("colaborador.id_colaborador"))
    login: Mapped[str] = mapped_column(String(50))
    nome_usuario: Mapped[str] = mapped_column(String(150))
    senha: Mapped[str] = mapped_column(String(255))
    perfil_acesso: Mapped[str] = mapped_column(Enum("ADMINISTRADOR", "ANALISTA", "COLABORADOR", name="perfil_acesso"))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class Dependente(Base):
    __tablename__ = "dependente"
    id_dependente: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_colaborador: Mapped[int] = mapped_column(ForeignKey("colaborador.id_colaborador"))
    nome: Mapped[str] = mapped_column(String(150))
    data_nascimento: Mapped[date] = mapped_column(Date)
    grau_parentesco: Mapped[str] = mapped_column(String(50))
    dependente_irrf: Mapped[bool] = mapped_column(Boolean, default=False)
    salario_familia: Mapped[bool] = mapped_column(Boolean, default=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class ColaboradorBeneficio(Base):
    __tablename__ = "colaborador_beneficio"
    id_colaborador_beneficio: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_colaborador: Mapped[int] = mapped_column(ForeignKey("colaborador.id_colaborador"))
    id_beneficio: Mapped[int] = mapped_column(ForeignKey("beneficio.id_beneficio"))
    data_inicio: Mapped[date] = mapped_column(Date)
    data_fim: Mapped[date | None] = mapped_column(Date)


class Afastamento(Base):
    __tablename__ = "afastamento"
    id_afastamento: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_colaborador: Mapped[int] = mapped_column(ForeignKey("colaborador.id_colaborador"))
    tipo: Mapped[str] = mapped_column(String(50))
    data_inicio: Mapped[date] = mapped_column(Date)
    data_fim: Mapped[date | None] = mapped_column(Date)
    motivo: Mapped[str | None] = mapped_column(String(200))


class PensaoAlimenticia(Base):
    __tablename__ = "pensao_alimenticia"
    id_pensao: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_colaborador: Mapped[int] = mapped_column(ForeignKey("colaborador.id_colaborador"))
    beneficiario: Mapped[str] = mapped_column(String(150))
    tipo_calculo: Mapped[str] = mapped_column(Enum("PERCENTUAL", "VALOR", name="tipo_calculo_pensao"))
    valor: Mapped[Decimal] = mapped_column(_dec())
    data_inicio: Mapped[date] = mapped_column(Date)
    data_fim: Mapped[date | None] = mapped_column(Date)
    banco: Mapped[str | None] = mapped_column(String(10))
    agencia: Mapped[str | None] = mapped_column(String(10))
    conta: Mapped[str | None] = mapped_column(String(20))
    chave_pix: Mapped[str | None] = mapped_column(String(100))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class EstabilidadeProvisoria(Base):
    __tablename__ = "estabilidade_provisoria"
    id_estabilidade: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_colaborador: Mapped[int] = mapped_column(ForeignKey("colaborador.id_colaborador"))
    tipo: Mapped[str] = mapped_column(String(50))
    data_inicio: Mapped[date] = mapped_column(Date)
    prazo_vigencia: Mapped[date | None] = mapped_column(Date)


class SolicitacaoAutoatendimento(Base):
    __tablename__ = "solicitacao_autoatendimento"
    id_solicitacao: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_colaborador: Mapped[int] = mapped_column(ForeignKey("colaborador.id_colaborador"))
    tipo: Mapped[str] = mapped_column(Enum("FERIAS", "ATESTADO", name="tipo_solicitacao"))
    data_solicitacao: Mapped[date] = mapped_column(Date)
    data_inicio: Mapped[date] = mapped_column(Date)
    data_fim: Mapped[date] = mapped_column(Date)
    abono_pecuniario: Mapped[bool] = mapped_column(Boolean, default=False)
    arquivo: Mapped[str | None] = mapped_column(String(255))
    observacao: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(Enum("PENDENTE", "APROVADA", "REPROVADA", name="status_solicitacao"), default="PENDENTE")
    id_usuario_analise: Mapped[int | None] = mapped_column(ForeignKey("usuario.id_usuario"))
    data_analise: Mapped[datetime | None] = mapped_column(DateTime)


class EventoFolha(Base):
    __tablename__ = "evento_folha"
    id_evento: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_colaborador: Mapped[int] = mapped_column(ForeignKey("colaborador.id_colaborador"))
    id_competencia: Mapped[int] = mapped_column(ForeignKey("competencia.id_competencia"))
    id_rubrica: Mapped[int] = mapped_column(ForeignKey("rubrica.id_rubrica"))
    data_evento: Mapped[date] = mapped_column(Date)
    quantidade: Mapped[Decimal | None] = mapped_column(_dec())
    valor: Mapped[Decimal | None] = mapped_column(_dec())
    status: Mapped[str] = mapped_column(Enum("PENDENTE", "APROVADO", "REVISAR", name="status_evento"), default="PENDENTE")  # ajuste v2.1
    observacao: Mapped[str | None] = mapped_column(String(200))  # ajuste v2.1
    origem: Mapped[str] = mapped_column(Enum("MANUAL", "PONTO", name="origem_evento"), default="MANUAL")  # ajuste v2.1


class Holerite(Base):
    __tablename__ = "holerite"
    id_holerite: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_colaborador: Mapped[int] = mapped_column(ForeignKey("colaborador.id_colaborador"))
    id_competencia: Mapped[int] = mapped_column(ForeignKey("competencia.id_competencia"))
    total_proventos: Mapped[Decimal] = mapped_column(_dec(), default=Decimal("0"))
    total_descontos: Mapped[Decimal] = mapped_column(_dec(), default=Decimal("0"))
    base_inss: Mapped[Decimal] = mapped_column(_dec(), default=Decimal("0"))
    valor_inss: Mapped[Decimal] = mapped_column(_dec(), default=Decimal("0"))
    base_irrf: Mapped[Decimal] = mapped_column(_dec(), default=Decimal("0"))
    valor_irrf: Mapped[Decimal] = mapped_column(_dec(), default=Decimal("0"))
    base_fgts: Mapped[Decimal] = mapped_column(_dec(), default=Decimal("0"))
    valor_fgts: Mapped[Decimal] = mapped_column(_dec(), default=Decimal("0"))
    valor_liquido: Mapped[Decimal] = mapped_column(_dec(), default=Decimal("0"))
    data_calculo: Mapped[datetime] = mapped_column(DateTime)


class HoleriteItem(Base):
    __tablename__ = "holerite_item"
    id_item: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_holerite: Mapped[int] = mapped_column(ForeignKey("holerite.id_holerite"))
    id_rubrica: Mapped[int] = mapped_column(ForeignKey("rubrica.id_rubrica"))
    referencia: Mapped[Decimal | None] = mapped_column(_dec())
    valor: Mapped[Decimal] = mapped_column(_dec())


class GuiaRecolhimento(Base):
    __tablename__ = "guia_recolhimento"
    id_guia: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_competencia: Mapped[int] = mapped_column(ForeignKey("competencia.id_competencia"))
    tipo: Mapped[str] = mapped_column(Enum("INSS", "FGTS", "IRRF", name="tipo_guia"))
    valor: Mapped[Decimal] = mapped_column(_dec())
    vencimento: Mapped[date] = mapped_column(Date)


class Relatorio(Base):
    __tablename__ = "relatorio"
    id_relatorio: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_competencia: Mapped[int] = mapped_column(ForeignKey("competencia.id_competencia"))
    tipo: Mapped[str] = mapped_column(String(50))
    periodo: Mapped[str | None] = mapped_column(String(20))
    formato_exportacao: Mapped[str | None] = mapped_column(Enum("PDF", "XLSX", "CSV", "JSON", name="formato_exportacao"))


class RemessaBancaria(Base):
    __tablename__ = "remessa_bancaria"
    id_remessa: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_competencia: Mapped[int] = mapped_column(ForeignKey("competencia.id_competencia"))
    padrao: Mapped[str] = mapped_column(Enum("CNAB", "PIX", name="padrao_remessa"))
    valor_total: Mapped[Decimal] = mapped_column(_dec())
    data_pagamento: Mapped[date | None] = mapped_column(Date)


class Integracao(Base):
    __tablename__ = "integracao"
    id_integracao: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_competencia: Mapped[int] = mapped_column(ForeignKey("competencia.id_competencia"))
    id_usuario: Mapped[int] = mapped_column(ForeignKey("usuario.id_usuario"))
    tipo: Mapped[str] = mapped_column(
        Enum("ESOCIAL", "DCTFWEB", "FGTS_DIGITAL", "PONTO", "FINANCEIRO", "CONTABIL", "BANCARIO", name="tipo_integracao")
    )
    data_hora: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(Enum("ACEITO", "REJEITADO", "FALHA", name="status_integracao"))
    protocolo: Mapped[str | None] = mapped_column(String(50))
    mensagem: Mapped[str | None] = mapped_column(String(500))


class LogAuditoria(Base):
    __tablename__ = "log_auditoria"
    id_log: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_usuario: Mapped[int] = mapped_column(ForeignKey("usuario.id_usuario"))
    data_hora: Mapped[datetime] = mapped_column(DateTime)
    endereco_ip: Mapped[str | None] = mapped_column(String(45))
    funcionalidade: Mapped[str] = mapped_column(String(100))
    acao_realizada: Mapped[str] = mapped_column(String(200))
    dados_anteriores: Mapped[Any | None] = mapped_column(JSON)
    dados_novos: Mapped[Any | None] = mapped_column(JSON)


def linha_para_dict(obj: Base, excluir: tuple[str, ...] = ()) -> dict[str, Any]:
    """Converte uma linha ORM em ``dict`` com os valores das colunas (``Decimal``/datas preservados)."""
    return {c.key: getattr(obj, c.key) for c in obj.__mapper__.column_attrs if c.key not in excluir}
