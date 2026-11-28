-- =====================================================================
-- Ajustes v2.1 sobre Folha_pagamento.sql (v2)
-- Rodar DEPOIS de "Parte Banco de dados/Folha_pagamento.sql".
-- Origem: decisão 5 da seção 2.1 do plano (status/observação do lançamento),
-- origem do evento (importação de ponto) e matrícula (caso de uso
-- "Importar ponto eletrônico": colaborador identificado por matrícula ou CPF).
-- =====================================================================
USE folha_pagamento;

ALTER TABLE evento_folha
  ADD COLUMN status ENUM('PENDENTE','APROVADO','REVISAR') NOT NULL DEFAULT 'PENDENTE' AFTER valor,
  ADD COLUMN observacao VARCHAR(200) NULL AFTER status,
  ADD COLUMN origem ENUM('MANUAL','PONTO') NOT NULL DEFAULT 'MANUAL' AFTER observacao;

ALTER TABLE colaborador
  ADD COLUMN matricula VARCHAR(20) NULL AFTER id_cct,
  ADD UNIQUE KEY uq_colaborador_empresa_matricula (id_empresa, matricula);
