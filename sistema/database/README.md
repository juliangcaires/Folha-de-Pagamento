# Banco de dados

Ordem de execução dos scripts (o `criar_banco.ps1` faz tudo isso):

1. `Parte Banco de dados/Folha_pagamento.sql`: schema `folha_pagamento` v2 (24 tabelas). **Não editar.**
2. `sistema/database/02_ajustes_v2_1.sql`: ajustes v2.1 (4 colunas, abaixo).
3. `sistema/backend/scripts/seed.py`: dados mockados. O seed refaz os passos 1 e 2 sozinho (idempotente).

## Ajustes v2.1

| Tabela | Coluna | Motivo |
|---|---|---|
| `evento_folha` | `status` (PENDENTE/APROVADO/REVISAR) | decisão 5 do plano: o protótipo mostra a situação do lançamento |
| `evento_folha` | `observacao` | idem (observação obrigatória ao marcar REVISAR) |
| `evento_folha` | `origem` (MANUAL/PONTO) | distingue eventos lançados à mão dos importados do ponto |
| `colaborador` | `matricula` + UNIQUE (`id_empresa`, `matricula`) | caso de uso "Importar ponto eletrônico" identifica o colaborador por matrícula ou CPF |

> **Atenção (documentação):** o DER v2 e o MER v2 **não mostram essas 4 colunas**. Os diagramas
> precisam ser atualizados na próxima revisão da documentação (o sistema não altera os arquivos de diagrama).
