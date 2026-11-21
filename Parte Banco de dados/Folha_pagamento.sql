-- =====================================================================
-- Projeto Folha de Pagamento - versão 2 (modelagem corrigida)
-- MySQL 8.0.16+ (necessário para CHECK constraints)
-- Versão anterior preservada em Folha_pagamento_original.sql
--
-- Principais mudanças em relação à versão 1:
--  * usuario ligado ao colaborador (portal só mostra os próprios dados)
--  * competencia ligada à empresa (UNIQUE empresa + mes_ano)
--  * evento_folha ligado à rubrica
--  * novas tabelas: holerite, holerite_item, beneficio,
--    colaborador_beneficio, integracao, tabela_legal
--  * simulacao_folha removida (simulação é calculada em memória e descartada)
--  * log_auditoria imutável (RESTRICT + triggers que bloqueiam UPDATE/DELETE)
--  * dados de folha protegidos com ON DELETE RESTRICT
--  * campos "ativo" nas tabelas que os casos de uso mandam inativar
-- =====================================================================

DROP SCHEMA IF EXISTS folha_pagamento;
CREATE SCHEMA folha_pagamento DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE folha_pagamento;

SET FOREIGN_KEY_CHECKS = 0;

-- ---------------------------------------------------------------------
-- Tabelas base
-- ---------------------------------------------------------------------

CREATE TABLE empresa (
  id_empresa     INT NOT NULL AUTO_INCREMENT,
  cnpj           VARCHAR(14)  NOT NULL,
  nome_empresa   VARCHAR(150) NOT NULL,
  categoria      VARCHAR(50)  NULL,
  ativo          BOOLEAN      NOT NULL DEFAULT TRUE,
  PRIMARY KEY (id_empresa),
  UNIQUE KEY uq_empresa_cnpj (cnpj)
);

CREATE TABLE cargo (
  id_cargo       INT NOT NULL AUTO_INCREMENT,
  codigo         VARCHAR(20)  NOT NULL,
  nome_cargo     VARCHAR(100) NOT NULL,
  departamento   VARCHAR(100) NULL,
  faixa_salarial DECIMAL(10,2) NULL,
  ativo          BOOLEAN      NOT NULL DEFAULT TRUE,
  PRIMARY KEY (id_cargo),
  UNIQUE KEY uq_cargo_codigo (codigo),
  UNIQUE KEY uq_cargo_nome (nome_cargo)
);

CREATE TABLE convencao_coletiva (
  id_cct          INT NOT NULL AUTO_INCREMENT,
  sindicato       VARCHAR(150) NOT NULL,
  vigencia_inicio DATE NOT NULL,
  vigencia_fim    DATE NOT NULL,
  data_base       DATE NULL,
  piso_salarial   DECIMAL(10,2) NULL,
  regras_jornada  VARCHAR(200) NULL,
  perc_reajuste   DECIMAL(5,2) NULL,
  ativo           BOOLEAN NOT NULL DEFAULT TRUE,
  PRIMARY KEY (id_cct),
  CONSTRAINT ck_cct_vigencia CHECK (vigencia_fim >= vigencia_inicio)
  -- A regra "vigências da mesma categoria não podem se sobrepor" é validada na aplicação.
);

-- Faixas de INSS e IRRF (dados mockados) usadas pelo cálculo
CREATE TABLE tabela_legal (
  id_tabela       INT NOT NULL AUTO_INCREMENT,
  tipo            ENUM('INSS','IRRF') NOT NULL,
  vigencia_inicio DATE NOT NULL,
  vigencia_fim    DATE NULL,
  faixa_inicial   DECIMAL(10,2) NOT NULL,
  faixa_final     DECIMAL(10,2) NULL COMMENT 'NULL = sem limite superior',
  aliquota        DECIMAL(5,2)  NOT NULL COMMENT 'Percentual',
  deducao         DECIMAL(10,2) NOT NULL DEFAULT 0,
  PRIMARY KEY (id_tabela),
  KEY idx_tabela_legal_tipo (tipo, vigencia_inicio)
);

-- ---------------------------------------------------------------------
-- Dependentes de Empresa
-- ---------------------------------------------------------------------

CREATE TABLE rubrica (
  id_rubrica     INT NOT NULL AUTO_INCREMENT,
  id_empresa     INT NOT NULL,
  codigo         VARCHAR(20)  NOT NULL,
  nome_rubrica   VARCHAR(100) NOT NULL,
  natureza       ENUM('PROVENTO','DESCONTO','INFORMATIVA') NOT NULL,
  regra_calculo  VARCHAR(200) NULL,
  incide_inss    BOOLEAN NOT NULL DEFAULT FALSE,
  incide_irrf    BOOLEAN NOT NULL DEFAULT FALSE,
  incide_fgts    BOOLEAN NOT NULL DEFAULT FALSE,
  conta_contabil VARCHAR(30) NULL COMMENT 'Obrigatória para a integração contábil',
  ativa          BOOLEAN NOT NULL DEFAULT TRUE,
  PRIMARY KEY (id_rubrica),
  UNIQUE KEY uq_rubrica_empresa_codigo (id_empresa, codigo),
  CONSTRAINT fk_rubrica_empresa FOREIGN KEY (id_empresa)
    REFERENCES empresa (id_empresa) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE certificado_digital (
  id_certificado      INT NOT NULL AUTO_INCREMENT,
  id_empresa          INT NOT NULL,
  tipo                ENUM('A1','A3') NOT NULL,
  nome_arquivo        VARCHAR(255) NULL,
  senha_criptografada VARCHAR(255) NULL COMMENT 'Nunca em texto puro',
  validade            DATE NOT NULL,
  PRIMARY KEY (id_certificado),
  KEY idx_certificado_empresa (id_empresa),
  CONSTRAINT fk_certificado_empresa FOREIGN KEY (id_empresa)
    REFERENCES empresa (id_empresa) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE beneficio (
  id_beneficio   INT NOT NULL AUTO_INCREMENT,
  nome           VARCHAR(100) NOT NULL,
  tipo           VARCHAR(30)  NOT NULL COMMENT 'VA, VR, VT, plano de saúde...',
  forma_calculo  ENUM('VALOR','PERCENTUAL') NOT NULL,
  valor          DECIMAL(10,2) NOT NULL,
  ativo          BOOLEAN NOT NULL DEFAULT TRUE,
  PRIMARY KEY (id_beneficio)
);

CREATE TABLE competencia (
  id_competencia   INT NOT NULL AUTO_INCREMENT,
  id_empresa       INT NOT NULL,
  mes_ano          VARCHAR(7)  NOT NULL COMMENT 'Formato MM/AAAA',
  status           ENUM('ABERTA','FECHADA') NOT NULL DEFAULT 'ABERTA',
  data_fechamento  DATE NULL,
  responsavel      VARCHAR(150) NULL,
  PRIMARY KEY (id_competencia),
  UNIQUE KEY uq_competencia_empresa_mes (id_empresa, mes_ano),
  CONSTRAINT fk_competencia_empresa FOREIGN KEY (id_empresa)
    REFERENCES empresa (id_empresa) ON DELETE RESTRICT ON UPDATE CASCADE
);

-- ---------------------------------------------------------------------
-- Colaborador e dependentes dele
-- ---------------------------------------------------------------------

CREATE TABLE colaborador (
  id_colaborador   INT NOT NULL AUTO_INCREMENT,
  id_empresa       INT NOT NULL,
  id_cargo         INT NOT NULL,
  id_cct           INT NOT NULL,
  cpf              VARCHAR(11)  NOT NULL,
  nome_completo    VARCHAR(150) NOT NULL,
  rg               VARCHAR(20)  NULL,
  data_nascimento  DATE NULL,
  endereco         VARCHAR(200) NULL,
  telefone         VARCHAR(20)  NULL,
  email            VARCHAR(100) NULL,
  data_admissao    DATE NOT NULL,
  salario          DECIMAL(10,2) NOT NULL,
  jornada_trabalho VARCHAR(50)  NULL,
  banco            VARCHAR(10)  NULL,
  agencia          VARCHAR(10)  NULL,
  conta            VARCHAR(20)  NULL,
  chave_pix        VARCHAR(100) NULL,
  situacao         ENUM('ATIVO','INATIVO','DESLIGADO') NOT NULL DEFAULT 'ATIVO',
  data_demissao    DATE NULL,
  motivo_demissao  VARCHAR(200) NULL,
  PRIMARY KEY (id_colaborador),
  UNIQUE KEY uq_colaborador_cpf (cpf),
  KEY idx_colaborador_empresa (id_empresa),
  KEY idx_colaborador_cargo (id_cargo),
  KEY idx_colaborador_cct (id_cct),
  CONSTRAINT ck_colaborador_demissao CHECK (data_demissao IS NULL OR data_demissao >= data_admissao),
  CONSTRAINT fk_colaborador_empresa FOREIGN KEY (id_empresa)
    REFERENCES empresa (id_empresa) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_colaborador_cargo FOREIGN KEY (id_cargo)
    REFERENCES cargo (id_cargo) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_colaborador_cct FOREIGN KEY (id_cct)
    REFERENCES convencao_coletiva (id_cct) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE usuario (
  id_usuario     INT NOT NULL AUTO_INCREMENT,
  id_colaborador INT NULL COMMENT 'Preenchido para quem acessa o portal do colaborador',
  login          VARCHAR(50)  NOT NULL,
  nome_usuario   VARCHAR(150) NOT NULL,
  senha          VARCHAR(255) NOT NULL COMMENT 'Armazenar hash, nunca texto puro',
  perfil_acesso  ENUM('ADMINISTRADOR','ANALISTA','COLABORADOR') NOT NULL,
  ativo          BOOLEAN NOT NULL DEFAULT TRUE,
  PRIMARY KEY (id_usuario),
  UNIQUE KEY uq_usuario_login (login),
  UNIQUE KEY uq_usuario_colaborador (id_colaborador),
  CONSTRAINT fk_usuario_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE dependente (
  id_dependente    INT NOT NULL AUTO_INCREMENT,
  id_colaborador   INT NOT NULL,
  nome             VARCHAR(150) NOT NULL,
  data_nascimento  DATE NOT NULL,
  grau_parentesco  VARCHAR(50) NOT NULL,
  dependente_irrf  BOOLEAN NOT NULL DEFAULT FALSE,
  salario_familia  BOOLEAN NOT NULL DEFAULT FALSE,
  ativo            BOOLEAN NOT NULL DEFAULT TRUE,
  PRIMARY KEY (id_dependente),
  KEY idx_dependente_colaborador (id_colaborador),
  CONSTRAINT fk_dependente_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE colaborador_beneficio (
  id_colaborador_beneficio INT NOT NULL AUTO_INCREMENT,
  id_colaborador INT NOT NULL,
  id_beneficio   INT NOT NULL,
  data_inicio    DATE NOT NULL,
  data_fim       DATE NULL,
  PRIMARY KEY (id_colaborador_beneficio),
  KEY idx_colab_benef_colaborador (id_colaborador),
  KEY idx_colab_benef_beneficio (id_beneficio),
  CONSTRAINT ck_colab_benef_periodo CHECK (data_fim IS NULL OR data_fim >= data_inicio),
  CONSTRAINT fk_colab_benef_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_colab_benef_beneficio FOREIGN KEY (id_beneficio)
    REFERENCES beneficio (id_beneficio) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE afastamento (
  id_afastamento INT NOT NULL AUTO_INCREMENT,
  id_colaborador INT NOT NULL,
  tipo           VARCHAR(50) NOT NULL,
  data_inicio    DATE NOT NULL,
  data_fim       DATE NULL,
  motivo         VARCHAR(200) NULL,
  PRIMARY KEY (id_afastamento),
  KEY idx_afastamento_colaborador (id_colaborador),
  CONSTRAINT ck_afastamento_periodo CHECK (data_fim IS NULL OR data_fim >= data_inicio),
  CONSTRAINT fk_afastamento_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE CASCADE ON UPDATE CASCADE
);

-- Relacionamento 1:1 opcional (RN3) -> UNIQUE em id_colaborador
CREATE TABLE pensao_alimenticia (
  id_pensao        INT NOT NULL AUTO_INCREMENT,
  id_colaborador   INT NOT NULL,
  beneficiario     VARCHAR(150) NOT NULL,
  tipo_calculo     ENUM('PERCENTUAL','VALOR') NOT NULL,
  valor            DECIMAL(10,2) NOT NULL COMMENT 'Percentual ou valor fixo, conforme tipo_calculo',
  data_inicio      DATE NOT NULL,
  data_fim         DATE NULL,
  banco            VARCHAR(10)  NULL,
  agencia          VARCHAR(10)  NULL,
  conta            VARCHAR(20)  NULL,
  chave_pix        VARCHAR(100) NULL,
  ativo            BOOLEAN NOT NULL DEFAULT TRUE,
  PRIMARY KEY (id_pensao),
  UNIQUE KEY uq_pensao_colaborador (id_colaborador),
  CONSTRAINT ck_pensao_periodo CHECK (data_fim IS NULL OR data_fim >= data_inicio),
  CONSTRAINT fk_pensao_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE estabilidade_provisoria (
  id_estabilidade INT NOT NULL AUTO_INCREMENT,
  id_colaborador  INT NOT NULL,
  tipo            VARCHAR(50) NOT NULL,
  data_inicio     DATE NOT NULL,
  prazo_vigencia  DATE NULL,
  PRIMARY KEY (id_estabilidade),
  KEY idx_estabilidade_colaborador (id_colaborador),
  CONSTRAINT fk_estabilidade_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE solicitacao_autoatendimento (
  id_solicitacao     INT NOT NULL AUTO_INCREMENT,
  id_colaborador     INT NOT NULL,
  tipo               ENUM('FERIAS','ATESTADO') NOT NULL,
  data_solicitacao   DATE NOT NULL,
  data_inicio        DATE NOT NULL COMMENT 'Início das férias ou do afastamento do atestado',
  data_fim           DATE NOT NULL,
  abono_pecuniario   BOOLEAN NOT NULL DEFAULT FALSE COMMENT 'Só para férias',
  arquivo            VARCHAR(255) NULL COMMENT 'Caminho do atestado anexado',
  observacao         VARCHAR(200) NULL,
  status             ENUM('PENDENTE','APROVADA','REPROVADA') NOT NULL DEFAULT 'PENDENTE',
  id_usuario_analise INT NULL,
  data_analise       DATETIME NULL,
  PRIMARY KEY (id_solicitacao),
  KEY idx_solicitacao_colaborador (id_colaborador),
  CONSTRAINT ck_solicitacao_periodo CHECK (data_fim >= data_inicio),
  CONSTRAINT fk_solicitacao_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_solicitacao_usuario FOREIGN KEY (id_usuario_analise)
    REFERENCES usuario (id_usuario) ON DELETE RESTRICT ON UPDATE CASCADE
);

-- ---------------------------------------------------------------------
-- Folha da competência (dados protegidos com RESTRICT)
-- ---------------------------------------------------------------------

CREATE TABLE evento_folha (
  id_evento       INT NOT NULL AUTO_INCREMENT,
  id_colaborador  INT NOT NULL,
  id_competencia  INT NOT NULL,
  id_rubrica      INT NOT NULL,
  data_evento     DATE NOT NULL,
  quantidade      DECIMAL(10,2) NULL COMMENT 'Ex.: horas extras, dias de falta',
  valor           DECIMAL(10,2) NULL,
  PRIMARY KEY (id_evento),
  KEY idx_evento_colaborador (id_colaborador),
  KEY idx_evento_competencia (id_competencia),
  KEY idx_evento_rubrica (id_rubrica),
  CONSTRAINT ck_evento_qtd_valor CHECK (quantidade IS NOT NULL OR valor IS NOT NULL),
  CONSTRAINT fk_evento_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_evento_competencia FOREIGN KEY (id_competencia)
    REFERENCES competencia (id_competencia) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_evento_rubrica FOREIGN KEY (id_rubrica)
    REFERENCES rubrica (id_rubrica) ON DELETE RESTRICT ON UPDATE CASCADE
);

-- Resultado do cálculo: um holerite por colaborador por competência
CREATE TABLE holerite (
  id_holerite     INT NOT NULL AUTO_INCREMENT,
  id_colaborador  INT NOT NULL,
  id_competencia  INT NOT NULL,
  total_proventos DECIMAL(10,2) NOT NULL DEFAULT 0,
  total_descontos DECIMAL(10,2) NOT NULL DEFAULT 0,
  base_inss       DECIMAL(10,2) NOT NULL DEFAULT 0,
  valor_inss      DECIMAL(10,2) NOT NULL DEFAULT 0,
  base_irrf       DECIMAL(10,2) NOT NULL DEFAULT 0,
  valor_irrf      DECIMAL(10,2) NOT NULL DEFAULT 0,
  base_fgts       DECIMAL(10,2) NOT NULL DEFAULT 0,
  valor_fgts      DECIMAL(10,2) NOT NULL DEFAULT 0,
  valor_liquido   DECIMAL(10,2) NOT NULL DEFAULT 0,
  data_calculo    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id_holerite),
  UNIQUE KEY uq_holerite_colab_comp (id_colaborador, id_competencia),
  KEY idx_holerite_competencia (id_competencia),
  CONSTRAINT fk_holerite_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_holerite_competencia FOREIGN KEY (id_competencia)
    REFERENCES competencia (id_competencia) ON DELETE RESTRICT ON UPDATE CASCADE
);

-- Linhas do holerite (memória de cálculo por rubrica).
-- CASCADE: um novo cálculo apaga o holerite anterior junto com seus itens.
CREATE TABLE holerite_item (
  id_item      INT NOT NULL AUTO_INCREMENT,
  id_holerite  INT NOT NULL,
  id_rubrica   INT NOT NULL,
  referencia   DECIMAL(10,2) NULL COMMENT 'Ex.: 10 horas, 30 dias, 8%',
  valor        DECIMAL(10,2) NOT NULL,
  PRIMARY KEY (id_item),
  KEY idx_item_holerite (id_holerite),
  KEY idx_item_rubrica (id_rubrica),
  CONSTRAINT fk_item_holerite FOREIGN KEY (id_holerite)
    REFERENCES holerite (id_holerite) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_item_rubrica FOREIGN KEY (id_rubrica)
    REFERENCES rubrica (id_rubrica) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE guia_recolhimento (
  id_guia         INT NOT NULL AUTO_INCREMENT,
  id_competencia  INT NOT NULL,
  tipo            ENUM('INSS','FGTS','IRRF') NOT NULL,
  valor           DECIMAL(10,2) NOT NULL,
  vencimento      DATE NOT NULL,
  PRIMARY KEY (id_guia),
  KEY idx_guia_competencia (id_competencia),
  CONSTRAINT fk_guia_competencia FOREIGN KEY (id_competencia)
    REFERENCES competencia (id_competencia) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE relatorio (
  id_relatorio       INT NOT NULL AUTO_INCREMENT,
  id_competencia     INT NOT NULL,
  tipo               VARCHAR(50) NOT NULL,
  periodo            VARCHAR(20) NULL,
  formato_exportacao ENUM('PDF','XLSX','CSV','JSON') NULL,
  PRIMARY KEY (id_relatorio),
  KEY idx_relatorio_competencia (id_competencia),
  CONSTRAINT fk_relatorio_competencia FOREIGN KEY (id_competencia)
    REFERENCES competencia (id_competencia) ON DELETE RESTRICT ON UPDATE CASCADE
);

-- Relacionamento 1:1 opcional (RN6) -> UNIQUE em id_competencia
CREATE TABLE remessa_bancaria (
  id_remessa      INT NOT NULL AUTO_INCREMENT,
  id_competencia  INT NOT NULL,
  padrao          ENUM('CNAB','PIX') NOT NULL,
  valor_total     DECIMAL(10,2) NOT NULL,
  data_pagamento  DATE NULL,
  PRIMARY KEY (id_remessa),
  UNIQUE KEY uq_remessa_competencia (id_competencia),
  CONSTRAINT fk_remessa_competencia FOREIGN KEY (id_competencia)
    REFERENCES competencia (id_competencia) ON DELETE RESTRICT ON UPDATE CASCADE
);

-- Integrações fictícias (eSocial, DCTFWeb, FGTS Digital, ponto, financeiro,
-- contábil, banco): cada envio simulado grava aqui o retorno mockado.
-- A regra "não enviar em duplicidade" é verificada na aplicação: não reenviar
-- se já houver registro ACEITO do mesmo tipo para a mesma competência.
CREATE TABLE integracao (
  id_integracao   INT NOT NULL AUTO_INCREMENT,
  id_competencia  INT NOT NULL,
  id_usuario      INT NOT NULL,
  tipo            ENUM('ESOCIAL','DCTFWEB','FGTS_DIGITAL','PONTO','FINANCEIRO','CONTABIL','BANCARIO') NOT NULL,
  data_hora       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  status          ENUM('ACEITO','REJEITADO','FALHA') NOT NULL,
  protocolo       VARCHAR(50)  NULL COMMENT 'Recibo mockado',
  mensagem        VARCHAR(500) NULL COMMENT 'Críticas ou erro mockados',
  PRIMARY KEY (id_integracao),
  KEY idx_integracao_comp_tipo (id_competencia, tipo),
  CONSTRAINT fk_integracao_competencia FOREIGN KEY (id_competencia)
    REFERENCES competencia (id_competencia) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_integracao_usuario FOREIGN KEY (id_usuario)
    REFERENCES usuario (id_usuario) ON DELETE RESTRICT ON UPDATE CASCADE
);

-- ---------------------------------------------------------------------
-- Auditoria (imutável)
-- ---------------------------------------------------------------------

CREATE TABLE log_auditoria (
  id_log           INT NOT NULL AUTO_INCREMENT,
  id_usuario       INT NOT NULL,
  data_hora        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  endereco_ip      VARCHAR(45) NULL COMMENT '45 caracteres comportam IPv6',
  funcionalidade   VARCHAR(100) NOT NULL,
  acao_realizada   VARCHAR(200) NOT NULL,
  dados_anteriores JSON NULL,
  dados_novos      JSON NULL,
  PRIMARY KEY (id_log),
  KEY idx_log_usuario (id_usuario),
  KEY idx_log_data (data_hora),
  CONSTRAINT fk_log_usuario FOREIGN KEY (id_usuario)
    REFERENCES usuario (id_usuario) ON DELETE RESTRICT ON UPDATE CASCADE
);

SET FOREIGN_KEY_CHECKS = 1;

-- Bloqueia alteração e exclusão de registros de auditoria
DELIMITER $$

CREATE TRIGGER trg_log_auditoria_no_update
BEFORE UPDATE ON log_auditoria
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Registros de auditoria não podem ser alterados.';
END$$

CREATE TRIGGER trg_log_auditoria_no_delete
BEFORE DELETE ON log_auditoria
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Registros de auditoria não podem ser excluídos.';
END$$

DELIMITER ;
