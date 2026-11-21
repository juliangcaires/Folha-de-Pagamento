-- Projeto Folha de Pagamento
DROP SCHEMA IF EXISTS folha_pagamento;
CREATE SCHEMA folha_pagamento DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE folha_pagamento;

SET FOREIGN_KEY_CHECKS = 0; --


CREATE TABLE empresa (
  id_empresa     INT NOT NULL AUTO_INCREMENT,
  cnpj           VARCHAR(14)  NOT NULL,
  nome_empresa   VARCHAR(150) NOT NULL,
  categoria      VARCHAR(50)  NULL,
  PRIMARY KEY (id_empresa),
  UNIQUE KEY uq_empresa_cnpj (cnpj)
);

CREATE TABLE cargo (
  id_cargo       INT NOT NULL AUTO_INCREMENT,
  nome_cargo     VARCHAR(100) NOT NULL,
  departamento   VARCHAR(100) NULL,
  faixa_salarial DECIMAL(10,2) NULL,
  PRIMARY KEY (id_cargo)
);

CREATE TABLE convencao_coletiva (
  id_cct         INT NOT NULL AUTO_INCREMENT,
  sindicato      VARCHAR(150) NOT NULL,
  vigencia       DATE NULL,
  regras_jornada VARCHAR(200) NULL,
  perc_reajuste  DECIMAL(5,2) NULL,
  PRIMARY KEY (id_cct)
);

CREATE TABLE usuario (
  id_usuario     INT NOT NULL AUTO_INCREMENT,
  login          VARCHAR(50)  NOT NULL,
  nome_usuario   VARCHAR(150) NOT NULL,
  senha          VARCHAR(255) NOT NULL COMMENT 'Armazenar hash, nunca texto puro',
  perfil_acesso  VARCHAR(50)  NOT NULL,
  PRIMARY KEY (id_usuario),
  UNIQUE KEY uq_usuario_login (login)
);

CREATE TABLE competencia (
  id_competencia   INT NOT NULL AUTO_INCREMENT,
  mes_ano          VARCHAR(7)  NOT NULL COMMENT 'Formato MM/AAAA',
  status           VARCHAR(20) NOT NULL,
  data_fechamento  DATE NULL,
  responsavel      VARCHAR(150) NULL,
  PRIMARY KEY (id_competencia),
  UNIQUE KEY uq_competencia_mes_ano (mes_ano)
);

-- Dependentes de Empresa

CREATE TABLE rubrica (
  id_rubrica     INT NOT NULL AUTO_INCREMENT,
  id_empresa     INT NOT NULL,
  nome_rubrica   VARCHAR(100) NOT NULL,
  tipo           VARCHAR(20)  NULL,
  regra_calculo  VARCHAR(200) NULL,
  incidencia     VARCHAR(50)  NULL,
  PRIMARY KEY (id_rubrica),
  KEY idx_rubrica_empresa (id_empresa),
  CONSTRAINT fk_rubrica_empresa FOREIGN KEY (id_empresa)
    REFERENCES empresa (id_empresa) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE certificado_digital (
  id_certificado INT NOT NULL AUTO_INCREMENT,
  id_empresa     INT NOT NULL,
  tipo           VARCHAR(10) NULL,
  validade       DATE NULL,
  PRIMARY KEY (id_certificado),
  KEY idx_certificado_empresa (id_empresa),
  CONSTRAINT fk_certificado_empresa FOREIGN KEY (id_empresa)
    REFERENCES empresa (id_empresa) ON DELETE RESTRICT ON UPDATE CASCADE
);


CREATE TABLE colaborador (
  id_colaborador   INT NOT NULL AUTO_INCREMENT,
  id_empresa       INT NOT NULL,
  id_cargo         INT NOT NULL,
  id_cct           INT NULL,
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
  dados_bancarios  VARCHAR(100) NULL,
  PRIMARY KEY (id_colaborador),
  UNIQUE KEY uq_colaborador_cpf (cpf),
  KEY idx_colaborador_empresa (id_empresa),
  KEY idx_colaborador_cargo (id_cargo),
  KEY idx_colaborador_cct (id_cct),
  CONSTRAINT fk_colaborador_empresa FOREIGN KEY (id_empresa)
    REFERENCES empresa (id_empresa) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_colaborador_cargo FOREIGN KEY (id_cargo)
    REFERENCES cargo (id_cargo) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_colaborador_cct FOREIGN KEY (id_cct)
    REFERENCES convencao_coletiva (id_cct) ON DELETE RESTRICT ON UPDATE CASCADE
);


CREATE TABLE dependente (
  id_dependente    INT NOT NULL AUTO_INCREMENT,
  id_colaborador   INT NOT NULL,
  nome             VARCHAR(150) NOT NULL,
  data_nascimento  DATE NULL,
  grau_parentesco  VARCHAR(50) NULL,
  tipo_dependencia VARCHAR(30) NULL,
  PRIMARY KEY (id_dependente),
  KEY idx_dependente_colaborador (id_colaborador),
  CONSTRAINT fk_dependente_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE CASCADE ON UPDATE CASCADE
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
  CONSTRAINT fk_afastamento_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE CASCADE ON UPDATE CASCADE
);

-- Relacionamento 1:1 opcional (RN3) -> UNIQUE em id_colaborador
CREATE TABLE pensao_alimenticia (
  id_pensao        INT NOT NULL AUTO_INCREMENT,
  id_colaborador   INT NOT NULL,
  beneficiario     VARCHAR(150) NOT NULL,
  percentual_valor DECIMAL(10,2) NOT NULL,
  conta_bancaria   VARCHAR(100) NULL,
  PRIMARY KEY (id_pensao),
  UNIQUE KEY uq_pensao_colaborador (id_colaborador),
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

CREATE TABLE simulacao_folha (
  id_simulacao       INT NOT NULL AUTO_INCREMENT,
  id_colaborador     INT NOT NULL,
  data_simulacao     DATE NOT NULL,
  valores_projetados DECIMAL(10,2) NULL,
  encargos           DECIMAL(10,2) NULL,
  PRIMARY KEY (id_simulacao),
  KEY idx_simulacao_colaborador (id_colaborador),
  CONSTRAINT fk_simulacao_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE solicitacao_autoatendimento (
  id_solicitacao   INT NOT NULL AUTO_INCREMENT,
  id_colaborador   INT NOT NULL,
  tipo             VARCHAR(20) NOT NULL,
  data_solicitacao DATE NOT NULL,
  status           VARCHAR(20) NOT NULL,
  PRIMARY KEY (id_solicitacao),
  KEY idx_solicitacao_colaborador (id_colaborador),
  CONSTRAINT fk_solicitacao_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE evento_folha (
  id_evento       INT NOT NULL AUTO_INCREMENT,
  id_colaborador  INT NOT NULL,
  id_competencia  INT NOT NULL,
  tipo_evento     VARCHAR(50) NOT NULL,
  data_evento     DATE NOT NULL,
  valor           DECIMAL(10,2) NOT NULL,
  PRIMARY KEY (id_evento),
  KEY idx_evento_colaborador (id_colaborador),
  KEY idx_evento_competencia (id_competencia),
  CONSTRAINT fk_evento_colaborador FOREIGN KEY (id_colaborador)
    REFERENCES colaborador (id_colaborador) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_evento_competencia FOREIGN KEY (id_competencia)
    REFERENCES competencia (id_competencia) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE guia_recolhimento (
  id_guia         INT NOT NULL AUTO_INCREMENT,
  id_competencia  INT NOT NULL,
  tipo            VARCHAR(20) NOT NULL,
  valor           DECIMAL(10,2) NOT NULL,
  vencimento      DATE NOT NULL,
  PRIMARY KEY (id_guia),
  KEY idx_guia_competencia (id_competencia),
  CONSTRAINT fk_guia_competencia FOREIGN KEY (id_competencia)
    REFERENCES competencia (id_competencia) ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE relatorio (
  id_relatorio       INT NOT NULL AUTO_INCREMENT,
  id_competencia     INT NOT NULL,
  tipo               VARCHAR(50) NOT NULL,
  periodo            VARCHAR(20) NULL,
  formato_exportacao VARCHAR(20) NULL,
  PRIMARY KEY (id_relatorio),
  KEY idx_relatorio_competencia (id_competencia),
  CONSTRAINT fk_relatorio_competencia FOREIGN KEY (id_competencia)
    REFERENCES competencia (id_competencia) ON DELETE CASCADE ON UPDATE CASCADE
);

-- Relacionamento 1:1 opcional (RN6) -> UNIQUE em id_competencia
CREATE TABLE remessa_bancaria (
  id_remessa      INT NOT NULL AUTO_INCREMENT,
  id_competencia  INT NOT NULL,
  padrao          VARCHAR(10) NOT NULL COMMENT 'CNAB / PIX',
  valor_total     DECIMAL(10,2) NOT NULL,
  data_pagamento  DATE NULL,
  PRIMARY KEY (id_remessa),
  UNIQUE KEY uq_remessa_competencia (id_competencia),
  CONSTRAINT fk_remessa_competencia FOREIGN KEY (id_competencia)
    REFERENCES competencia (id_competencia) ON DELETE CASCADE ON UPDATE CASCADE
);


CREATE TABLE log_auditoria (
  id_log          INT NOT NULL AUTO_INCREMENT,
  id_usuario      INT NOT NULL,
  data_hora       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  endereco_ip     VARCHAR(45) NULL COMMENT '45 caracteres comportam IPv6',
  acao_realizada  VARCHAR(200) NOT NULL,
  PRIMARY KEY (id_log),
  KEY idx_log_usuario (id_usuario),
  CONSTRAINT fk_log_usuario FOREIGN KEY (id_usuario)
    REFERENCES usuario (id_usuario) ON DELETE CASCADE ON UPDATE CASCADE
) ;

SET FOREIGN_KEY_CHECKS = 1;
