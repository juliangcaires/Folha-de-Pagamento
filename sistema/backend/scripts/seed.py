"""Dados mockados do sistema (plano, seção 3.4).

Idempotente: APAGA e RECRIA o schema pelos scripts SQL do repositório e depois insere os dados.
Os CPFs e CNPJs são gerados válidos (dígitos verificadores calculados), de forma determinística.

Uso:  python scripts/seed.py
"""
from __future__ import annotations

import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

# Permite rodar como script (python scripts/seed.py) sem instalar os serviços.
_BACKEND = Path(__file__).resolve().parents[1]
for _p in (_BACKEND / "services", _BACKEND / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from common.auth import gerar_hash  # noqa: E402
from common.config import carregar_config  # noqa: E402
from common.cripto import criptografar  # noqa: E402
from common.db import nova_sessao  # noqa: E402
from common.modelos import (  # noqa: E402
    Afastamento, Beneficio, Cargo, CertificadoDigital, Colaborador, ColaboradorBeneficio, Competencia,
    ConvencaoColetiva, Dependente, Empresa, EstabilidadeProvisoria, EventoFolha, PensaoAlimenticia, Rubrica,
    SolicitacaoAutoatendimento, TabelaLegal, Usuario,
)
from common.sqlrunner import recriar_banco  # noqa: E402
from common.tempo import agora  # noqa: E402
from common.validadores import gerar_cnpj, gerar_cpf  # noqa: E402

D = Decimal

# --------------------------------------------------------------------------- dados-base
# Rubricas: (codigo, nome, natureza, regra, incide_inss, incide_irrf, incide_fgts, conta_contabil)
# TODAS têm conta contábil, EXCETO a 005 (Comissão): demonstra o fluxo alternativo da integração contábil.
RUBRICAS = [
    ("001", "Salário base", "PROVENTO", "Salário ÷ 30 × dias trabalhados", 1, 1, 1, "3.1.01.001"),
    ("002", "Horas extras 50%", "PROVENTO", "Horas × valor-hora × 1,5", 1, 1, 1, "3.1.01.002"),
    ("003", "Horas extras 100%", "PROVENTO", "Horas × valor-hora × 2", 1, 1, 1, "3.1.01.003"),
    ("004", "Adicional noturno 20%", "PROVENTO", "Horas × valor-hora × 0,2", 1, 1, 1, "3.1.01.004"),
    ("005", "Comissão", "PROVENTO", "Valor informado no lançamento", 1, 1, 1, None),
    ("006", "Bônus", "PROVENTO", "Valor informado no lançamento", 1, 1, 1, "3.1.01.006"),
    ("007", "Férias", "PROVENTO", "Dias de férias × salário ÷ 30", 1, 1, 1, "3.1.01.007"),
    ("008", "1/3 de férias", "PROVENTO", "1/3 da rubrica 007", 1, 1, 1, "3.1.01.008"),
    ("101", "Faltas (dias)", "DESCONTO", "Dias × salário ÷ 30", 1, 1, 1, "3.1.02.001"),
    ("102", "INSS", "DESCONTO", "Tabela progressiva", 0, 0, 0, "2.1.03.001"),
    ("103", "IRRF", "DESCONTO", "Tabela com dedução", 0, 0, 0, "2.1.03.002"),
    ("104", "Pensão alimentícia", "DESCONTO", "Percentual ou valor fixo", 0, 0, 0, "2.1.03.003"),
    ("105", "Vale-transporte", "DESCONTO", "6% do salário base", 0, 0, 0, "2.1.04.001"),
    ("106", "Vale-refeição", "DESCONTO", "Valor fixo do benefício", 0, 0, 0, "2.1.04.002"),
    ("107", "Plano de saúde", "DESCONTO", "Valor fixo do benefício", 0, 0, 0, "2.1.04.003"),
    ("201", "FGTS", "INFORMATIVA", "8% da base do FGTS", 0, 0, 0, "2.1.03.004"),
]

CARGOS = [
    ("CAR-001", "Analista de Sistemas", "Tecnologia", "6500.00"),
    ("CAR-002", "Analista de Marketing", "Marketing", "5000.00"),
    ("CAR-003", "Coordenador de Marketing", "Marketing", "9500.00"),
    ("CAR-004", "Assistente Administrativo", "Administrativo", "2500.00"),
    ("CAR-005", "Executivo de Contas", "Comercial", "4000.00"),
    ("CAR-006", "Analista de Folha de Pagamento", "Recursos Humanos", "6200.00"),
]

# INSS e IRRF de referência (2025): mockados, editáveis, vigência a partir de 01/01/2025.
INSS = [("0.00", "1518.00", "7.50", "0.00"), ("1518.01", "2793.88", "9.00", "0.00"),
        ("2793.89", "4190.83", "12.00", "0.00"), ("4190.84", "8157.41", "14.00", "0.00")]
IRRF = [("0.00", "2428.80", "0.00", "0.00"), ("2428.81", "2826.65", "7.50", "182.16"),
        ("2826.66", "3751.05", "15.00", "394.16"), ("3751.06", "4664.68", "22.50", "675.49"),
        ("4664.69", None, "27.50", "908.73")]

BENEFICIOS = [("Vale-transporte", "VT", "PERCENTUAL", "6.00"), ("Vale-refeição", "VR", "VALOR", "120.00"),
              ("Vale-alimentação", "VA", "VALOR", "0.00"), ("Plano de saúde", "SAUDE", "VALOR", "150.00")]

# (matricula, nome, cargo, salario, admissao, nascimento, jornada, situacao, beneficios, banco?)
# Cobertura exigida pelo plano: 1 desligado, 1 inativo, 1 com pensão, 3 com dependentes, 1 sem dados
# bancários, 1 com estabilidade, 1 com afastamento em 11/2026 e salários em todas as faixas de INSS e IRRF.
COLABORADORES = [
    ("COL-0035", "Marina Costa", "CAR-006", "6200.00", "2022-08-15", "1990-04-12", "220 h/mês", "ATIVO", ("VT", "VR", "SAUDE"), True),
    ("COL-0021", "Bruno Martins", "CAR-003", "9500.00", "2022-02-08", "1985-09-30", "220 h/mês", "ATIVO", ("VT", "VR", "SAUDE"), True),
    ("COL-0042", "Ana Souza", "CAR-002", "5000.00", "2024-03-04", "1993-08-15", "220 h/mês", "ATIVO", ("VT", "VR", "SAUDE"), True),
    ("COL-0076", "Carlos Almeida", "CAR-001", "7200.00", "2023-07-17", "1988-01-22", "220 h/mês", "ATIVO", ("VT", "VR"), True),
    ("COL-0118", "Beatriz Lima", "CAR-004", "2200.00", "2025-05-12", "1996-11-03", "220 h/mês", "ATIVO", ("VT", "VR"), True),
    ("COL-0248", "Gabriel Santos", "CAR-004", "1518.00", "2026-11-03", "2002-02-17", "220 h/mês", "ATIVO", ("VT",), False),
    ("COL-0065", "Júlia Pereira", "CAR-005", "4500.00", "2023-01-09", "1994-06-25", "220 h/mês", "ATIVO", ("VT", "VR"), True),
    ("COL-0052", "Rafael Souza", "CAR-001", "3200.00", "2021-03-01", "1991-12-09", "220 h/mês", "DESLIGADO", ("VT", "VR"), True),
    ("COL-0033", "Fernanda Rocha", "CAR-004", "3000.00", "2021-09-20", "1989-05-05", "220 h/mês", "INATIVO", ("VR",), True),
    ("COL-0088", "Lucas Ferreira", "CAR-001", "12000.00", "2020-06-01", "1983-10-18", "220 h/mês", "ATIVO", ("VR", "SAUDE"), True),
    ("COL-0095", "Patrícia Gomes", "CAR-005", "2600.00", "2024-10-14", "1997-03-08", "220 h/mês", "ATIVO", ("VT", "VR"), True),
    ("COL-0101", "Diego Nunes", "CAR-004", "1800.00", "2025-02-03", "2000-07-21", "180 h/mês", "ATIVO", ("VT",), True),
    ("COL-0110", "Camila Duarte", "CAR-002", "3800.00", "2024-04-22", "1995-09-14", "220 h/mês", "ATIVO", ("VT", "VR"), True),
    ("COL-0007", "Henrique Prado", "CAR-001", "8400.00", "2019-11-11", "1980-02-27", "220 h/mês", "ATIVO", ("VR", "SAUDE"), True),
]

# Empresa 2 (pequena): serve para provar o UNIQUE (id_empresa, mes_ano).
COLABORADORES_EMPRESA2 = [
    ("PQ-001", "Sônia Martins", "CAR-004", "2100.00", "2024-05-06", "1987-03-19", "220 h/mês"),
    ("PQ-002", "Tiago Pires", "CAR-005", "2900.00", "2025-08-18", "1992-12-02", "220 h/mês"),
]

SENHA_CERTIFICADO = "certificado123"


def _slug(texto: str) -> str:
    import unicodedata

    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def _d(s: str | None):
    return date.fromisoformat(s) if s else None


# ------------------------------------------------------------------------------ inserções
class _Carga:
    """Guarda as linhas criadas e acumula os logs da carga inicial."""

    def __init__(self, sessao):
        self.s = sessao
        self.empresa1 = self.empresa2 = None
        self.cct = self.cct_antiga = None
        self.cargos: dict[str, Cargo] = {}
        self.benef: dict[str, Beneficio] = {}
        self.rubricas: dict[str, Rubrica] = {}
        self.colab: dict[str, Colaborador] = {}  # por nome
        self.usuarios: dict[str, Usuario] = {}
        self.logs: list[tuple[str, dict]] = []

    def registrar(self, acao: str, dados: dict):
        self.logs.append((acao, dados))


def _empresas(c: _Carga):
    s = c.s
    c.empresa1 = Empresa(cnpj=gerar_cnpj(1), nome_empresa="Nexo Tecnologia Ltda", categoria="101 - Empregado - Geral", ativo=True)
    c.empresa2 = Empresa(cnpj=gerar_cnpj(2), nome_empresa="Padaria Pão Quente Ltda", categoria="101 - Empregado - Geral", ativo=True)
    s.add_all([c.empresa1, c.empresa2])
    c.cct_antiga = ConvencaoColetiva(
        sindicato="SINDPD - Sindicato dos Trabalhadores em Processamento de Dados", vigencia_inicio=date(2025, 5, 1),
        vigencia_fim=date(2026, 4, 30), data_base=date(2025, 5, 1), piso_salarial=D("1518.00"),
        regras_jornada="44 horas semanais", perc_reajuste=D("4.50"), ativo=True)
    c.cct = ConvencaoColetiva(
        sindicato="SINDPD - Sindicato dos Trabalhadores em Processamento de Dados", vigencia_inicio=date(2026, 5, 1),
        vigencia_fim=date(2027, 4, 30), data_base=date(2026, 5, 1), piso_salarial=D("1518.00"),
        regras_jornada="44 horas semanais", perc_reajuste=D("5.00"), ativo=True)
    s.add_all([c.cct_antiga, c.cct])
    for cod, nome, dep, faixa in CARGOS:
        cg = Cargo(codigo=cod, nome_cargo=nome, departamento=dep, faixa_salarial=D(faixa), ativo=True)
        c.cargos[cod] = cg
        s.add(cg)
    for tipo, linhas in (("INSS", INSS), ("IRRF", IRRF)):
        for ini, fim, aliq, ded in linhas:
            s.add(TabelaLegal(tipo=tipo, vigencia_inicio=date(2025, 1, 1), vigencia_fim=None, faixa_inicial=D(ini),
                              faixa_final=D(fim) if fim else None, aliquota=D(aliq), deducao=D(ded)))
    for nome, tipo, forma, valor in BENEFICIOS:
        b = Beneficio(nome=nome, tipo=tipo, forma_calculo=forma, valor=D(valor), ativo=True)
        c.benef[tipo] = b
        s.add(b)
    s.flush()
    for emp in (c.empresa1, c.empresa2):
        for cod, nome, nat, regra, i, r, f, conta in RUBRICAS:
            rb = Rubrica(id_empresa=emp.id_empresa, codigo=cod, nome_rubrica=nome, natureza=nat, regra_calculo=regra,
                         incide_inss=bool(i), incide_irrf=bool(r), incide_fgts=bool(f), conta_contabil=conta, ativa=True)
            s.add(rb)
            if emp is c.empresa1:
                c.rubricas[cod] = rb
    s.flush()
    c.registrar("Carga inicial: empresas, CCT, cargos, rubricas, benefícios e tabelas legais",
                {"empresas": 2, "convencoes": 2, "cargos": len(CARGOS), "rubricas_por_empresa": len(RUBRICAS),
                 "beneficios": len(BENEFICIOS), "faixas_inss": len(INSS), "faixas_irrf": len(IRRF)})


def _colaboradores(c: _Carga):
    s = c.s
    for i, (mat, nome, cargo, sal, adm, nasc, jornada, sit, benef, banco) in enumerate(COLABORADORES, start=1):
        primeiro = _slug(nome.split()[0])
        col = Colaborador(
            id_empresa=c.empresa1.id_empresa, id_cargo=c.cargos[cargo].id_cargo, id_cct=c.cct.id_cct, matricula=mat,
            cpf=gerar_cpf(100 + i), nome_completo=nome, rg=f"{10 + i}.{300 + i * 7}.{100 + i * 3}-{i % 10}",
            data_nascimento=_d(nasc), endereco=f"Rua das Acácias, {100 + i * 10} - São Paulo/SP",
            telefone=f"(11) 9{8000 + i * 37:04d}-{1000 + i * 91:04d}",
            email=f"{primeiro}.{_slug(nome.split()[-1])}@nexotecnologia.example",
            data_admissao=_d(adm), salario=D(sal), jornada_trabalho=jornada, situacao=sit,
            banco="341" if banco else None, agencia="1234" if banco else None,
            conta=f"{10000 + i * 111}-{i % 10}" if banco else None, chave_pix=gerar_cpf(100 + i) if banco else None)
        if sit == "DESLIGADO":
            col.data_demissao = date(2026, 10, 15)
            col.motivo_demissao = "Pedido de demissão"
        c.colab[nome] = col
        s.add(col)
    for i, (mat, nome, cargo, sal, adm, nasc, jornada) in enumerate(COLABORADORES_EMPRESA2, start=1):
        s.add(Colaborador(
            id_empresa=c.empresa2.id_empresa, id_cargo=c.cargos[cargo].id_cargo, id_cct=c.cct.id_cct, matricula=mat,
            cpf=gerar_cpf(300 + i), nome_completo=nome, data_nascimento=_d(nasc), data_admissao=_d(adm),
            salario=D(sal), jornada_trabalho=jornada, banco="001", agencia="4321", conta=f"{50000 + i}-1",
            chave_pix=gerar_cpf(300 + i), situacao="ATIVO"))
    s.flush()

    # Benefícios ativos desde a admissão (ou desde 2026-01-01 para quem entrou antes).
    for (mat, nome, cargo, sal, adm, nasc, jornada, sit, benef, banco) in COLABORADORES:
        inicio = max(_d(adm), date(2026, 1, 1))
        for tipo in benef:
            fim = date(2026, 10, 15) if sit == "DESLIGADO" else None
            s.add(ColaboradorBeneficio(id_colaborador=c.colab[nome].id_colaborador, id_beneficio=c.benef[tipo].id_beneficio,
                                       data_inicio=inicio, data_fim=fim))

    # 3 colaboradores com dependentes: 1 dependente de IRRF e 1 de salário-família.
    s.add_all([
        Dependente(id_colaborador=c.colab["Lucas Ferreira"].id_colaborador, nome="Helena Ferreira",
                   data_nascimento=date(2015, 3, 10), grau_parentesco="Filho(a)", dependente_irrf=True, salario_familia=False),
        Dependente(id_colaborador=c.colab["Beatriz Lima"].id_colaborador, nome="Davi Lima",
                   data_nascimento=date(2020, 5, 22), grau_parentesco="Filho(a)", dependente_irrf=False, salario_familia=True),
        Dependente(id_colaborador=c.colab["Bruno Martins"].id_colaborador, nome="Maria Martins",
                   data_nascimento=date(1958, 9, 22), grau_parentesco="Mãe", dependente_irrf=False, salario_familia=False),
    ])
    # Pensão alimentícia (percentual) para Carlos Almeida.
    s.add(PensaoAlimenticia(id_colaborador=c.colab["Carlos Almeida"].id_colaborador, beneficiario="Renata Almeida",
                            tipo_calculo="PERCENTUAL", valor=D("20.00"), data_inicio=date(2025, 1, 1), banco="237",
                            agencia="0987", conta="45678-9", chave_pix=gerar_cpf(900), ativo=True))
    # Estabilidade vigente (alerta na demissão): Patrícia Gomes (gestante) até 2027-03-31.
    s.add(EstabilidadeProvisoria(id_colaborador=c.colab["Patrícia Gomes"].id_colaborador, tipo="Gestante",
                                 data_inicio=date(2026, 7, 1), prazo_vigencia=date(2027, 3, 31)))
    # Afastamento em 11/2026: férias da Júlia Pereira (a solicitação aprovada abaixo gerou este registro).
    s.add(Afastamento(id_colaborador=c.colab["Júlia Pereira"].id_colaborador, tipo="FERIAS",
                      data_inicio=date(2026, 11, 10), data_fim=date(2026, 11, 19), motivo="Férias (solicitação aprovada)"))
    # Férias da Beatriz Lima em 10/2026 (10 dias): o holerite de outubro, calculado pelo motor, traz as rubricas 007 e 008
    # e dá base real ao "recibo de férias".
    s.add(Afastamento(id_colaborador=c.colab["Beatriz Lima"].id_colaborador, tipo="FERIAS", data_inicio=date(2026, 10, 5),
                      data_fim=date(2026, 10, 14), motivo="Férias"))
    s.flush()
    c.registrar("Carga inicial: colaboradores e vínculos",
                {"colaboradores": len(COLABORADORES) + len(COLABORADORES_EMPRESA2), "dependentes": 3, "pensoes": 1,
                 "estabilidades": 1, "afastamentos": 2})


def _usuarios(c: _Carga):
    s = c.s
    definicoes = [
        ("admin", "Henrique Prado", "admin123", "ADMINISTRADOR", "Henrique Prado", True),
        ("marina.costa", "Marina Costa", "analista123", "ANALISTA", "Marina Costa", True),
        ("bruno.martins", "Bruno Martins", "colab123", "COLABORADOR", "Bruno Martins", True),
        ("ana.souza", "Ana Souza", "colab123", "COLABORADOR", "Ana Souza", True),
        ("usuario.inativo", "Fernanda Rocha", "colab123", "COLABORADOR", "Fernanda Rocha", False),
    ]
    for login, nome, senha, perfil, colab, ativo in definicoes:
        u = Usuario(id_colaborador=c.colab[colab].id_colaborador, login=login, nome_usuario=nome,
                    senha=gerar_hash(senha), perfil_acesso=perfil, ativo=ativo)
        c.usuarios[login] = u
        s.add(u)
    s.flush()
    c.registrar("Carga inicial: usuários", {"usuarios": [d[0] for d in definicoes]})


def _certificado_e_solicitacoes(c: _Carga):
    s = c.s
    cfg = carregar_config()
    pasta_cert = cfg.storage_dir / "certificados"
    pasta_atest = cfg.storage_dir / "atestados"
    pasta_cert.mkdir(parents=True, exist_ok=True)
    pasta_atest.mkdir(parents=True, exist_ok=True)

    arquivo_cert = "certificado_nexo_a1.pfx"
    (pasta_cert / arquivo_cert).write_bytes(b"CERTIFICADO MOCKADO (nao e um certificado real)")
    s.add(CertificadoDigital(id_empresa=c.empresa1.id_empresa, tipo="A1", nome_arquivo=arquivo_cert,
                             senha_criptografada=criptografar(SENHA_CERTIFICADO), validade=date(2027, 2, 28)))

    arquivo_atestado = "atestado_exemplo_carlos.pdf"
    _gerar_pdf_exemplo(pasta_atest / arquivo_atestado, "ATESTADO MÉDICO (exemplo mockado)",
                       ["Paciente: Carlos Almeida", "Afastamento de 03/11/2026 a 04/11/2026 (2 dias)",
                        "Documento fictício gerado pela carga inicial."])
    marina = c.usuarios["marina.costa"]
    hoje = date(2026, 11, 5)
    S = SolicitacaoAutoatendimento
    s.add_all([
        S(id_colaborador=c.colab["Ana Souza"].id_colaborador, tipo="FERIAS", data_solicitacao=hoje,
          data_inicio=date(2026, 12, 15), data_fim=date(2027, 1, 3), abono_pecuniario=False, status="PENDENTE"),
        S(id_colaborador=c.colab["Camila Duarte"].id_colaborador, tipo="FERIAS", data_solicitacao=hoje,
          data_inicio=date(2027, 1, 11), data_fim=date(2027, 1, 25), abono_pecuniario=False, status="PENDENTE"),
        S(id_colaborador=c.colab["Carlos Almeida"].id_colaborador, tipo="ATESTADO", data_solicitacao=hoje,
          data_inicio=date(2026, 11, 3), data_fim=date(2026, 11, 4), arquivo=f"atestados/{arquivo_atestado}",
          observacao="Consulta e repouso.", status="PENDENTE"),
        S(id_colaborador=c.colab["Júlia Pereira"].id_colaborador, tipo="FERIAS", data_solicitacao=date(2026, 10, 20),
          data_inicio=date(2026, 11, 10), data_fim=date(2026, 11, 19), status="APROVADA",
          id_usuario_analise=marina.id_usuario, data_analise=datetime(2026, 10, 22, 14, 30)),
        S(id_colaborador=c.colab["Lucas Ferreira"].id_colaborador, tipo="FERIAS", data_solicitacao=date(2026, 10, 28),
          data_inicio=date(2026, 11, 23), data_fim=date(2026, 12, 12), status="REPROVADA",
          observacao="Período coincide com o fechamento da folha; reenvie a partir de janeiro.",
          id_usuario_analise=marina.id_usuario, data_analise=datetime(2026, 10, 30, 9, 5)),
    ])
    s.flush()
    c.registrar("Carga inicial: certificado digital e solicitações do portal",
                {"certificado": {"tipo": "A1", "validade": "2027-02-28"}, "solicitacoes": 5})


def _gerar_pdf_exemplo(caminho: Path, titulo: str, linhas: list[str]) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    pdf = canvas.Canvas(str(caminho), pagesize=A4)
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(60, 780, titulo)
    pdf.setFont("Helvetica", 11)
    y = 740
    for linha in linhas:
        pdf.drawString(60, y, linha)
        y -= 20
    pdf.save()


# Eventos da competência 11/2026 (empresa principal): (colaborador, rubrica, dia, quantidade, valor, status, obs)
EVENTOS_NOV = [
    ("Ana Souza", "002", 10, "10.00", None, "PENDENTE", "Apoio à campanha de novembro. Solicitado pelo gestor de Marketing."),
    ("Carlos Almeida", "004", 12, "22.00", None, "APROVADO", None),
    ("Júlia Pereira", "005", 6, None, "850.00", "APROVADO", "Comissão de vendas de outubro."),
    ("Beatriz Lima", "101", 9, "2.00", None, "REVISAR", "Conferir se há atestado que justifique as faltas."),
    ("Lucas Ferreira", "003", 8, "6.00", None, "APROVADO", None),
    ("Patrícia Gomes", "005", 13, None, "1200.00", "PENDENTE", "Meta trimestral."),
    ("Diego Nunes", "002", 11, "8.00", None, "APROVADO", None),
    ("Camila Duarte", "101", 17, "1.00", None, "APROVADO", None),
    ("Henrique Prado", "002", 5, "4.00", None, "PENDENTE", None),
]


def _competencia_novembro(c: _Carga):
    s = c.s
    comp = Competencia(id_empresa=c.empresa1.id_empresa, mes_ano="11/2026", status="ABERTA")
    s.add(comp)
    s.flush()
    for nome, rub, dia, qtd, valor, status, obs in EVENTOS_NOV:
        s.add(EventoFolha(id_colaborador=c.colab[nome].id_colaborador, id_competencia=comp.id_competencia,
                          id_rubrica=c.rubricas[rub].id_rubrica, data_evento=date(2026, 11, dia),
                          quantidade=D(qtd) if qtd else None, valor=D(valor) if valor else None,
                          status=status, observacao=obs, origem="MANUAL"))
    s.flush()
    c.comp_nov = comp
    c.registrar("Carga inicial: competência 11/2026 (ABERTA) e lançamentos",
                {"competencia": "11/2026", "status": "ABERTA", "eventos": len(EVENTOS_NOV)})


def _competencia_outubro(c: _Carga):
    """Competência 10/2026 FECHADA, calculada pelo motor de cálculo (completada na Fase 4)."""
    try:
        from seed_outubro import gerar_outubro  # type: ignore
    except ImportError:
        return
    gerar_outubro(c)


def _gravar_logs(c: _Carga):
    from common.auditoria import registrar_log

    admin = c.usuarios["admin"]
    for acao, dados in c.logs:
        registrar_log(c.s, admin, "127.0.0.1", "Carga inicial", acao, None, dados)


def semear(schema: str | None = None, recriar: bool = True) -> dict[str, int]:
    """Recria o schema pelos scripts SQL (se ``recriar``) e insere os dados mockados."""
    if recriar:
        recriar_banco(schema)
    sessao = nova_sessao()
    try:
        c = _Carga(sessao)
        _empresas(c)
        _colaboradores(c)
        _usuarios(c)
        _certificado_e_solicitacoes(c)
        _competencia_novembro(c)
        _competencia_outubro(c)
        _gravar_logs(c)
        sessao.commit()
        return contagens(sessao)
    except Exception:
        sessao.rollback()
        raise
    finally:
        sessao.close()


def contagens(sessao) -> dict[str, int]:
    from sqlalchemy import func, select

    from common.modelos import Base

    return {nome: sessao.scalar(select(func.count()).select_from(t)) for nome, t in Base.metadata.tables.items()}


if __name__ == "__main__":
    cfg = carregar_config()
    print(f"Recriando '{cfg.db_name}' em {cfg.db_host}:{cfg.db_port} e carregando os dados mockados ...")
    import pymysql

    try:
        res = semear()
    except pymysql.err.OperationalError as e:
        print(f"\nNão foi possível conectar ao MySQL em {cfg.db_host}:{cfg.db_port} com o usuário '{cfg.db_user}': {e}\n"
              "Verifique se o MySQL está em execução e se DB_HOST, DB_PORT, DB_USER e DB_PASSWORD estão corretos em sistema\\.env.")
        sys.exit(1)
    print("Concluído. Linhas por tabela:")
    for nome, qtd in res.items():
        if qtd:
            print(f"  {nome:<28}{qtd:>5}")
    print("\nUsuários de demonstração: admin/admin123, marina.costa/analista123, bruno.martins/colab123, "
          "ana.souza/colab123, usuario.inativo/colab123 (inativo)")
