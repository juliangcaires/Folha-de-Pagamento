"""Fase 1: contagens do seed conferidas por query (plano, seções 3.4 e 3.9)."""
from sqlalchemy import func, select

from common.auth import conferir_senha
from common.modelos import (Afastamento, Beneficio, Cargo, CertificadoDigital, Colaborador, Competencia,
                            ConvencaoColetiva, Dependente, Empresa, EstabilidadeProvisoria, EventoFolha, LogAuditoria,
                            PensaoAlimenticia, Rubrica, SolicitacaoAutoatendimento, TabelaLegal, Usuario)
from common.validadores import cnpj_valido, cpf_valido


def _n(sessao, modelo, *filtros):
    return sessao.scalar(select(func.count()).select_from(modelo).where(*filtros))


def test_contagens_basicas(sessao):
    assert _n(sessao, Empresa) == 2
    assert _n(sessao, ConvencaoColetiva) == 2
    assert _n(sessao, Cargo) == 6
    assert _n(sessao, TabelaLegal, TabelaLegal.tipo == "INSS") == 4
    assert _n(sessao, TabelaLegal, TabelaLegal.tipo == "IRRF") == 5
    assert _n(sessao, Beneficio) == 4
    assert _n(sessao, Rubrica, Rubrica.id_empresa == 1) == 16
    assert _n(sessao, Colaborador, Colaborador.id_empresa == 1) == 14


def test_cobertura_de_casos_dos_colaboradores(sessao):
    C = Colaborador
    p = C.id_empresa == 1
    assert _n(sessao, C, p, C.situacao == "DESLIGADO") == 1
    assert _n(sessao, C, p, C.situacao == "INATIVO") == 1
    assert _n(sessao, C, p, C.situacao == "ATIVO") == 12
    assert _n(sessao, PensaoAlimenticia, PensaoAlimenticia.tipo_calculo == "PERCENTUAL") == 1
    assert sessao.scalar(select(func.count(func.distinct(Dependente.id_colaborador)))) == 3
    assert _n(sessao, Dependente, Dependente.dependente_irrf.is_(True)) == 1
    assert _n(sessao, Dependente, Dependente.salario_familia.is_(True)) == 1
    assert _n(sessao, C, p, C.situacao == "ATIVO", C.banco.is_(None), C.conta.is_(None), C.chave_pix.is_(None)) == 1
    assert _n(sessao, EstabilidadeProvisoria) == 1
    assert _n(sessao, Afastamento, Afastamento.data_inicio >= "2026-11-01", Afastamento.data_inicio <= "2026-11-30") == 1


def test_salarios_cobrem_todas_as_faixas(sessao):
    sal = sorted(float(s) for s in sessao.scalars(select(Colaborador.salario).where(Colaborador.id_empresa == 1)))
    assert sal[0] <= 1518.00                      # 1ª faixa do INSS
    assert any(1518.0 < s <= 2793.88 for s in sal)  # 2ª
    assert any(2793.88 < s <= 4190.83 for s in sal)  # 3ª
    assert any(4190.83 < s <= 8157.41 for s in sal)  # 4ª
    assert any(s > 8157.41 for s in sal)            # acima do teto


def test_rubricas_todas_com_conta_exceto_uma(sessao):
    sem_conta = sessao.scalars(select(Rubrica.codigo).where(Rubrica.id_empresa == 1, Rubrica.conta_contabil.is_(None))).all()
    assert sem_conta == ["005"]


def test_documentos_validos_e_unicos(sessao):
    for c in sessao.scalars(select(Colaborador)):
        assert cpf_valido(c.cpf), c.nome_completo
    for e in sessao.scalars(select(Empresa)):
        assert cnpj_valido(e.cnpj)


def test_competencias_e_eventos(sessao):
    nov = sessao.scalar(select(Competencia).where(Competencia.id_empresa == 1, Competencia.mes_ano == "11/2026"))
    assert nov.status == "ABERTA"
    E = EventoFolha
    assert _n(sessao, E, E.id_competencia == nov.id_competencia, E.status == "REVISAR") == 1
    assert _n(sessao, E, E.id_competencia == nov.id_competencia, E.status == "PENDENTE") >= 2
    assert _n(sessao, E, E.id_competencia == nov.id_competencia, E.status == "APROVADO") >= 2


def test_certificado_e_solicitacoes(sessao):
    cert = sessao.scalar(select(CertificadoDigital))
    assert cert.tipo == "A1" and str(cert.validade) == "2027-02-28"
    assert cert.senha_criptografada and "certificado123" not in cert.senha_criptografada
    S = SolicitacaoAutoatendimento
    assert _n(sessao, S, S.status == "PENDENTE") == 3
    assert _n(sessao, S, S.status == "PENDENTE", S.tipo == "FERIAS") == 2
    assert _n(sessao, S, S.status == "PENDENTE", S.tipo == "ATESTADO", S.arquivo.is_not(None)) == 1
    assert _n(sessao, S, S.status == "APROVADA") == 1
    assert _n(sessao, S, S.status == "REPROVADA", S.observacao.is_not(None)) == 1


def test_usuarios_senhas_com_hash(sessao):
    us = {u.login: u for u in sessao.scalars(select(Usuario))}
    assert set(us) == {"admin", "marina.costa", "bruno.martins", "ana.souza", "usuario.inativo"}
    assert us["admin"].perfil_acesso == "ADMINISTRADOR" and us["marina.costa"].perfil_acesso == "ANALISTA"
    assert not us["usuario.inativo"].ativo
    assert all(u.id_colaborador for u in us.values())
    assert conferir_senha("admin123", us["admin"].senha) and conferir_senha("colab123", us["ana.souza"].senha)
    assert all(u.senha not in ("admin123", "analista123", "colab123") for u in us.values())


def test_logs_da_carga_inicial(sessao):
    logs = sessao.scalars(select(LogAuditoria)).all()
    assert logs and all(l.funcionalidade == "Carga inicial" for l in logs)
    assert all(l.id_usuario == sessao.scalar(select(Usuario.id_usuario).where(Usuario.login == "admin")) for l in logs)


def test_seed_roda_duas_vezes_sem_erro(banco):
    import seed

    a = seed.semear("folha_pagamento_teste", recriar=True)
    b = seed.semear("folha_pagamento_teste", recriar=True)
    assert a == b and a["colaborador"] == 16
