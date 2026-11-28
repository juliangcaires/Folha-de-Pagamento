# Plano de implementação: Sistema de Folha de Pagamento ("nexo RH & Folha")

Este documento serve de base para implementar o sistema inteiro. Ele tem três partes:

1. **O que já foi feito.** Análise, modelagem e documentação, com a localização de cada artefato.
2. **As decisões que valem para a implementação.** Inclui as divergências do protótipo e o padrão assumido para cada uma.
3. **O plano de implementação.** Arquitetura, banco, microserviços, regras de cálculo, telas e fases com critérios de pronto.

Quem implementar deve ler este arquivo inteiro antes de escrever código. Tudo o que não estiver aqui ou nos documentos citados está **fora do escopo**.

---

## Parte 1: O que já foi feito

### 1.1 Contexto

- **Projeto:** projeto acadêmico individual (disciplina do prof. Eliandro): um sistema web de folha de pagamento.
- **Objetivo, tirado da entrevista com um profissional de Departamento Pessoal:** unir cálculo seguro, prevenção de erros e facilidade de operação, para o profissional gastar menos tempo digitando e corrigindo.
- **Stack definida:** front-end em **React**, back-end em **Python organizado em microserviços** e banco **MySQL 8**.
- **Integrações:** todas **simuladas**: eSocial, DCTFWeb, FGTS Digital, ponto eletrônico, sistema financeiro, sistema contábil e banco.
- **Dados:** **mockados** e editáveis pela própria interface.
- **Perfis:**
  - Administrador do Sistema.
  - Analista de Folha de Pagamento. No Figma aparece como "Analista de RH", mas o nome oficial é este.
  - Colaborador.
  - Analista e Administrador herdam do Colaborador (generalização UML), então também acessam o portal.
- **Unidade de trabalho:** a **competência** (mês/ano de uma empresa). Ela é aberta, recebe lançamentos, é calculada (quantas vezes for preciso), validada e **fechada**. Depois de fechada fica travada e libera holerites, guias, relatórios, transmissões e integrações.

### 1.2 Artefatos do repositório

| Etapa | Arquivo | Conteúdo / situação |
|---|---|---|
| 1. Entrevista | `Parte 1 Entrevista/roteiro_entrevista_folha_pagamento.docx` | Roteiro com 12 perguntas |
| 1. Entrevista | `Parte 1 Entrevista/Entrevista preenchida.pdf` | Respostas. **Pendente:** o cabeçalho (entrevistado, data, entrevistadores) está em branco |
| 2. Requisitos | `Parte 2 Requisitos/Requisitos - mandado.docx` | **RF01–RF32**, cada um com o caso de uso correspondente ou marcado "Fora do escopo". **RNF01–RNF08** |
| 2. Requisitos | `Parte 2 Requisitos/FUNÇÕES - mandado.docx` | Cerca de 100 funções em 8 grupos |
| 3. Diagramas | `Parte 3 Diagramas e documentação/Doc. Caso de Uso Folha de Pag.docx` | **Especificação dos 35 casos de uso**: fluxos, restrições e fluxos alternativos. **É a fonte de verdade das regras** |
| 3. Diagramas | `Parte 3 Diagramas e documentação/Caso de Uso v2.{png,svg,drawio}` | Diagrama de casos de uso v2 |
| 3. Diagramas | `Parte 3 Diagramas e documentação/Diagrama de Classe v2.{png,svg,drawio}` | Diagrama de classes v2, com as regras RN1–RN7 |
| 3. Diagramas | `... Corrigido (1).png` | Versões 1 dos diagramas, guardadas só como histórico |
| Banco | `Parte Banco de dados/Folha_pagamento.sql` | **Script MySQL v2: 24 tabelas, schema `folha_pagamento`. É a fonte de verdade do banco** |
| Banco | `Parte Banco de dados/Folha_pagamento_original.sql` | Versão 1 (19 tabelas), guardada como histórico |
| Banco | `Parte Banco de dados/DER v2.*`, `MER v2.*` | DER (lógico) e MER (conceitual) v2 |
| Protótipo | `prints_prototipo/*.jpg` | Protótipo Figma: 16 telas, cada uma em 2 prints (`_topo` e `_baixo`) |
| Microserviço | `Parte criação do microserviço/Arquivos de exemplo/` | Exemplo de CRUD em PHP dado pelo professor. **Serve só de referência de estilo:** não usar PHP, e não copiar o SQL concatenado, que é vulnerável a SQL injection |

### 1.3 Correções aplicadas na modelagem (versão 1 → versão 2)

Foram levantados 31 problemas. Os itens 1–30 foram aplicados. Os itens 23 e 31 são manuais e ficaram com o autor.

**Banco** (aplicados em `Folha_pagamento.sql`):

- `usuario`:
  - passou a se ligar ao `colaborador` (`id_colaborador`), para o portal mostrar só os próprios dados;
  - ganhou `ativo`;
  - `perfil_acesso` virou ENUM.
- `competencia`: ligada à `empresa`, com UNIQUE (`id_empresa`, `mes_ano`) e status `ABERTA`/`FECHADA`.
- `evento_folha`: ligado à `rubrica`, com `quantidade` e `valor`.
- Tabelas novas:
  - `holerite` e `holerite_item`, que guardam o resultado do cálculo e a memória por rubrica;
  - `beneficio` e `colaborador_beneficio`;
  - `integracao`, que guarda os retornos mockados das 7 integrações;
  - `tabela_legal`, com as faixas de INSS e IRRF.
- `colaborador`: ganhou `situacao` (ATIVO/INATIVO/DESLIGADO), `data_demissao`, `motivo_demissao` e dados bancários separados (`banco`, `agencia`, `conta`, `chave_pix`).
- `solicitacao_autoatendimento`:
  - ganhou período, `abono_pecuniario`, `arquivo` e `observacao`;
  - status PENDENTE/APROVADA/REPROVADA;
  - ganhou `id_usuario_analise` e `data_analise`.
- `rubrica`: ganhou `codigo` único por empresa, `natureza`, incidências booleanas (INSS/IRRF/FGTS), `conta_contabil` e `ativa`.
- `log_auditoria`:
  - passou a ser **imutável**: FK RESTRICT e triggers que bloqueiam UPDATE e DELETE;
  - ganhou `funcionalidade`, `dados_anteriores` e `dados_novos` (JSON).
- `pensao_alimenticia`: ganhou `tipo_calculo`, vigência e dados bancários; continua 1:1 com o colaborador.
- `convencao_coletiva`: ganhou `vigencia_inicio`/`vigencia_fim`, `data_base` e `piso_salarial`.
- Dados de folha passaram a ser protegidos com `ON DELETE RESTRICT`.
- Campos `ativo` nas tabelas que os casos de uso mandam inativar.
- `cargo.codigo` e `cargo.nome_cargo` passaram a ser únicos.
- `dependente`: ganhou `dependente_irrf` e `salario_familia`.
- `certificado_digital`: ganhou `nome_arquivo` e `senha_criptografada`.
- `simulacao_folha` foi **removida**: a simulação é calculada em memória e descartada.

**Documentos e diagramas:**

- Novo caso de uso **"Analisar solicitação"**: o Analista aprova ou reprova férias e atestados.
- "Registrar Log de Auditoria" foi documentado como automático em toda alteração (RN7).
- Requisitos numerados RF01–RF32, com rastreabilidade para os casos de uso. Os requisitos sem caso de uso ficaram marcados "Fora do escopo".
- Seção de requisitos não funcionais RNF01–RNF08 adicionada.
- Diagrama de casos de uso refeito: associação ator → caso de uso individual, pacotes por módulo.
- Nome padronizado: "Analista de Folha de Pagamento".

**Pendências manuais, que ficam com o autor e não fazem parte da implementação:**

- Remover o schema `mydb` vazio do arquivo do MySQL Workbench.
- Preencher o cabeçalho da entrevista.
- Trocar "Analista de RH" nas telas do Figma.

### 1.4 Regras de negócio (resumo; o detalhe está nos casos de uso)

- **RN1:** todo colaborador pertence a uma empresa, ocupa um cargo e é regido por uma CCT.
- **RN2:** dependentes, eventos, afastamentos, estabilidades e solicitações existem vinculados a um colaborador.
- **RN3:** um colaborador tem vários dependentes, mas no máximo **uma** pensão alimentícia.
- **RN4:** rubricas e certificados pertencem a uma empresa.
- **RN5:** todo evento é lançado para um colaborador dentro de uma competência.
- **RN6:** cada competência tem várias guias e relatórios, mas no máximo **uma** remessa bancária.
- **RN7:** toda inclusão, alteração, inativação, cálculo, fechamento, transmissão e todo acesso a dado sigiloso geram log imutável. O log guarda usuário, data/hora, IP, funcionalidade, ação, valor anterior e valor novo.
- Eventos, cálculo e importação de ponto só em competência **ABERTA**. Um novo cálculo substitui o anterior.
- **Fechar** exige validação sem inconsistências impeditivas. Competência fechada não pode ser alterada nem recalculada.
- Holerite, documentos, guias, transmissões, integrações e remessa só com folha **FECHADA**. Relatórios gerenciais já com folha **calculada**.
- A simulação nunca grava na folha oficial.
- CPF e CNPJ precisam ser válidos e únicos; códigos de cargo e de rubrica são únicos. O que já foi usado na folha é **inativado, nunca excluído**.
- Demissão:
  - verifica se há estabilidade vigente e alerta o analista;
  - a data de demissão não pode ser anterior à admissão;
  - só pode haver um vínculo ativo por empresa.
- Afastamento não pode coincidir com outro afastamento nem com férias. Vigências de CCT não se sobrepõem.
- Integrações e transmissões:
  - exigem certificado válido;
  - rejeições ficam disponíveis para reenvio;
  - nada é enviado em duplicidade: não reenviar se já houver um envio ACEITO do mesmo tipo para a mesma competência.
- O colaborador só vê os próprios dados e holerites.

### 1.5 Os 35 casos de uso (escopo exato)

| Módulo | Casos de uso | Ator |
|---|---|---|
| Portal | Solicitar férias · Consultar holerite · Enviar atestado | Colaborador |
| Cadastros | Manter Colaborador · Manter Dependente · Manter Cargo · Manter Empresa/Categoria · Manter Convenção Coletiva · Manter Rubrica · Manter Benefício · Manter Pensão Alimentícia | Analista |
| Folha | Lançar eventos da competência · Calcular folha · Simular folha · Registrar admissão/demissão · Manter Afastamento/Licença · Manter Estabilidade Provisória · **Analisar solicitação** · Validar folha antes do fechamento · Fechar folha | Analista |
| Documentos | Emitir holerite e documentos legais · Gerar guia de recolhimento · Gerar relatórios gerenciais · Exportar relatório | Analista |
| Integrações | Transmitir eSocial · Transmitir DCTFWeb · Transmitir FGTS Digital · Importar ponto eletrônico · Integrar dados financeiros · Integrar dados contábeis · Gerar remessa bancária | Analista (+ ator externo simulado) |
| Administração | Manter Usuário e Perfil de Acesso · Consultar log de auditoria · Manter Certificado Digital | Administrador |
| Transversal | Registrar Log de Auditoria (automático) | Sistema |

---

## Parte 2: Decisões para a implementação

### 2.1 Divergências do protótipo e o padrão assumido

O protótipo do Figma diverge da documentação em 6 pontos. **Enquanto o autor não decidir outra coisa, a implementação segue a coluna "Padrão assumido".** Se o autor mudar alguma decisão, ele edita esta tabela antes de rodar a fase correspondente.

| # | Divergência | Padrão assumido |
|---|---|---|
| 1 | O protótipo mostra o **gestor** (Bruno Martins) aprovando férias e lançamentos | **Quem aprova é o Analista** (caso de uso "Analisar solicitação"). Não existe ator Gestor. Textos como "sujeito à aprovação de Bruno Martins" e "Aguardando gestor" viram "sujeito à aprovação do RH" e "Aguardando análise" |
| 2 | O protótipo mostra funções fora do escopo: OCR, comparativo de competências, painel de pendências, importar planilha, alerta de férias vencendo e histórico cadastral | **Não implementar**. Duas exceções baratas, que **entram**: (a) **memória de cálculo**, que já existe em `holerite_item`; (b) **histórico cadastral**, mostrado como uma consulta filtrada do `log_auditoria` daquele colaborador. O dashboard mostra só indicadores que o banco suporta |
| 3 | A Central de transmissões aparece no perfil Administrador | **Fica no perfil Analista**, como diz o caso de uso. O Administrador só mantém o certificado |
| 4 | O portal pede alteração de dados cadastrais e de vale-transporte | **Fora do escopo**. A tela "Meus dados" é **somente leitura** e mostra a frase "Para alterar seus dados, procure o RH" |
| 5 | O lançamento tem situação (Pendente/Aprovado/Revisar) e observação, que `evento_folha` não tem | **Adicionar** `status` e `observacao` em `evento_folha` (ver 3.3) |
| 6 | "Analista de RH" nas telas | Usar **"Analista de Folha de Pagamento"** em toda a interface |

Campos que o protótipo mostra e o banco não tem:

- **Não implementar:** nome social, estado civil, nacionalidade, órgão emissor do RG, CEP e endereço separado, centro de custo, gestor direto, regime e tipo de contrato, CBO, CPF do dependente e do beneficiário da pensão, documento judicial, valor diário e custeio do benefício, situação Rascunho da solicitação e histórico salarial com vigência.
- **Única exceção:** `colaborador.matricula`, porque o caso de uso "Importar ponto" identifica o colaborador "por matrícula ou CPF" (ver 3.3).
- A interface deve mostrar **só os campos que existem no banco**.

### 2.2 Decisões técnicas

| Tema | Decisão |
|---|---|
| Front-end | React 18 + Vite + TypeScript, React Router, TanStack Query, Tailwind CSS, React Hook Form + Zod, lucide-react (ícones), Recharts (gráfico do dashboard) |
| Back-end | Python 3.12, FastAPI, SQLAlchemy 2.0 (ORM mapeando as tabelas existentes; **nunca** `create_all`), PyMySQL, Pydantic v2 |
| Banco | MySQL 8.0.16+. Schema criado **pelo script SQL do repositório**, não pelo ORM |
| Microserviços | 7 serviços FastAPI, um processo e uma porta cada. Todos acessam o mesmo schema `folha_pagamento` (simplificação acadêmica aceita). Cada serviço só **escreve** nas tabelas do próprio domínio (ver 3.2) |
| Biblioteca comum | Pacote Python `common` (instalado em modo editável) com conexão, autenticação JWT, checagem de perfil, auditoria, erros padronizados, validação de CPF/CNPJ e utilidades de dinheiro |
| Autenticação | Login emitido pelo `auth-service` com JWT HS256 (expira em 8 h). Segredo comum em `.env`. Senhas com **bcrypt** |
| Dinheiro | Sempre `Decimal`, arredondamento `ROUND_HALF_UP` com 2 casas. Nunca `float` |
| Arquivos | Atestados e certificados mockados em `sistema/backend/storage/` (fora do git). PDFs com **reportlab**, XLSX com **openpyxl** |
| Testes | `pytest` em todos os serviços. O **motor de cálculo** precisa de testes unitários com valores conferidos à mão. No front, `vitest` só para utilidades (formatação, máscaras) |
| Execução | Windows 11. Scripts PowerShell para subir tudo. MySQL local (o autor já usa o Workbench) ou, opcionalmente, `docker-compose.yml` só com o MySQL |
| Idioma | Interface, mensagens, nomes de rotas de API e comentários em **português do Brasil**. Identificadores de código podem ficar em português, seguindo os nomes do banco |
| Git | **Não fazer commit nem criar branch.** Tudo fica como arquivo modificado na `main` até o autor pedir |

---

## Parte 3: Plano de implementação

### 3.1 Estrutura de pastas

Toda a implementação fica numa pasta nova, `sistema/`. As pastas de documentação existentes não são alteradas, exceto quando este plano disser o contrário.

```
sistema/
  README.md                      # como instalar, configurar e rodar (passo a passo para Windows)
  .env.example                   # DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME, JWT_SECRET, STORAGE_DIR
  docker-compose.yml             # opcional: só o MySQL 8
  database/
    02_ajustes_v2_1.sql          # ALTERs da seção 3.3 (rodar depois de Folha_pagamento.sql)
    README.md                    # ordem de execução dos scripts
  scripts/
    criar_banco.ps1              # roda Folha_pagamento.sql + 02_ajustes + seed
    iniciar_backend.ps1          # sobe os 7 serviços (uvicorn) em janelas/jobs separados
    iniciar_frontend.ps1
    parar_tudo.ps1
  backend/
    requirements.txt
    common/                      # pacote compartilhado (pip install -e common)
      pyproject.toml
      common/
        config.py  db.py  auth.py  auditoria.py  erros.py  validadores.py  dinheiro.py  modelos.py
    services/
      auth_service/        main.py routers/ schemas/ tests/
      cadastro_service/
      folha_service/
      portal_service/
      documentos_service/
      integracao_service/
      auditoria_service/
    scripts/
      seed.py                    # dados mockados (gera CPFs/CNPJs válidos e senhas com hash)
    storage/                     # .gitignore
  frontend/
    package.json  vite.config.ts  tailwind.config.ts
    src/
      api/        # um client por serviço + tipos
      auth/       # contexto de sessão, guarda de rotas por perfil
      layout/     # Sidebar, Topbar (seletor de competência), Breadcrumb
      components/ # Card, Tabela, Badge de status, Modal, Form fields, Toast, EmptyState
      pages/      # uma pasta por módulo (ver 3.7)
      utils/      # moeda BRL, datas, máscaras CPF/CNPJ
```

`common/modelos.py` concentra os modelos SQLAlchemy de **todas** as tabelas, mapeando exatamente o SQL. Os serviços importam daí, o que evita definições duplicadas.

### 3.2 Microserviços, portas e responsabilidades

O Vite faz o proxy `/api/<serviço>` → `http://localhost:<porta>`, para o front-end usar um único host.

| Serviço | Porta | Prefixo | Escreve em | Casos de uso |
|---|---|---|---|---|
| auth_service | 8001 | `/api/auth` | usuario | Login, sessão (`/me`), Manter Usuário e Perfil de Acesso |
| cadastro_service | 8002 | `/api/cadastro` | empresa, cargo, convencao_coletiva, rubrica, beneficio, colaborador, colaborador_beneficio, dependente, pensao_alimenticia, afastamento, estabilidade_provisoria, tabela_legal | Todos os "Manter" do Analista, Registrar admissão/demissão |
| folha_service | 8003 | `/api/folha` | competencia, evento_folha, holerite, holerite_item | Lançar eventos, Calcular, Simular, Validar, Fechar, Consultar holerite (dados) |
| portal_service | 8004 | `/api/portal` | solicitacao_autoatendimento (e afastamento quando aprova) | Solicitar férias, Enviar atestado, Analisar solicitação, Meus dados |
| documentos_service | 8005 | `/api/documentos` | guia_recolhimento, relatorio | Emitir holerite e documentos legais (PDF), Gerar guia, Relatórios gerenciais, Exportar |
| integracao_service | 8006 | `/api/integracao` | integracao, remessa_bancaria, certificado_digital, evento_folha (só na importação de ponto) | Transmitir eSocial/DCTFWeb/FGTS, Importar ponto, Integrar financeiro/contábil, Remessa, Manter Certificado |
| auditoria_service | 8007 | `/api/auditoria` | — (só leitura) | Consultar log de auditoria, histórico cadastral do colaborador |

Regras de serviço que valem para todos:

- Todo endpoint, exceto `POST /api/auth/login` e `GET /saude`, exige JWT.
- Checagem de perfil com uma dependência `exige_perfil("ANALISTA", "ADMINISTRADOR")` etc. Mapa de acesso:
  - **COLABORADOR:** só o portal (`/api/portal/minhas-*`, `/api/folha/meus-holerites`, `/api/documentos/meu-holerite/...`), sempre filtrado pelo `id_colaborador` do token. **Nunca** aceitar o id do colaborador vindo do cliente nessas rotas.
  - **ANALISTA:** cadastros, folha, análise de solicitações, documentos, integrações, histórico do colaborador, e também o próprio portal se tiver `id_colaborador`.
  - **ADMINISTRADOR:** usuários, certificado, log de auditoria, e também o próprio portal se tiver `id_colaborador`.
- **Auditoria, a RN7:** toda escrita chama `registrar_log(sessao, usuario, ip, funcionalidade, acao, antes, depois)` **na mesma transação**. Se a escrita falhar, o log não é gravado; se o log falhar, a escrita é desfeita.
  - Valores `Decimal` e datas são serializados em JSON.
  - A senha e a senha do certificado **nunca** vão para o log; no lugar, gravar `"***"`.
  - A leitura de dado sigiloso também gera log: abrir holerite de outra pessoa, baixar atestado, ver pensão.
- **Erros** com corpo padronizado `{ "erro": "<codigo>", "mensagem": "<texto para o usuário>", "campos": {...} }`, nos códigos:
  - 400 regra de negócio;
  - 401 não autenticado;
  - 403 sem permissão;
  - 404 não encontrado;
  - 409 duplicidade ou conflito;
  - 422 validação.
- "Excluir" é sempre **inativar** (`ativo=false` ou `situacao='INATIVO'`). Não há DELETE físico em cadastro já usado.
- Listagens com paginação (`?pagina=&tamanho=`) e busca por texto quando fizer sentido.
- Todo serviço tem `GET /saude`.

### 3.3 Ajustes de banco: `sistema/database/02_ajustes_v2_1.sql`

São só os ajustes que vêm das decisões 2.1 (5) e da matrícula:

```sql
USE folha_pagamento;
ALTER TABLE evento_folha
  ADD COLUMN status ENUM('PENDENTE','APROVADO','REVISAR') NOT NULL DEFAULT 'PENDENTE' AFTER valor,
  ADD COLUMN observacao VARCHAR(200) NULL AFTER status,
  ADD COLUMN origem ENUM('MANUAL','PONTO') NOT NULL DEFAULT 'MANUAL' AFTER observacao;
ALTER TABLE colaborador
  ADD COLUMN matricula VARCHAR(20) NULL AFTER id_cct,
  ADD UNIQUE KEY uq_colaborador_empresa_matricula (id_empresa, matricula);
```

- **Não** alterar `Folha_pagamento.sql`.
- Ao final da implementação, registrar em `sistema/database/README.md` que o DER/MER v2 não mostram essas 4 colunas e que os diagramas precisam ser atualizados na próxima revisão da documentação.

### 3.4 Dados mockados (`backend/scripts/seed.py`)

O seed é idempotente: apaga e recria o schema pelos scripts SQL e depois insere os dados. CPFs e CNPJs são gerados **válidos** (dígitos verificadores calculados). Os nomes de pessoas vêm das telas do protótipo, por exemplo "Marina Costa" para a analista e "Bruno Martins". Os demais podem ser inventados.

**Empresas e tabelas:**

- **Empresas:** 2.
  - "Nexo Tecnologia Ltda" é a principal.
  - Uma segunda, pequena, serve para provar o UNIQUE (`empresa`, `mes_ano`).
- **CCT:** 2, com vigências que não se sobrepõem.
- **Cargos:** 6, com código e departamento.
- **tabela_legal:** faixas de referência de 2025. São mockadas, editáveis e com vigência a partir de 01/01/2025.
  - INSS progressivo:

    | Faixa | Alíquota |
    |---|---|
    | 0,00–1.518,00 | 7,5% |
    | 1.518,01–2.793,88 | 9% |
    | 2.793,89–4.190,83 | 12% |
    | 4.190,84–8.157,41 | 14% (teto) |

  - IRRF:

    | Faixa | Alíquota | Dedução |
    |---|---|---|
    | até 2.428,80 | isento | — |
    | até 2.826,65 | 7,5% | 182,16 |
    | até 3.751,05 | 15% | 394,16 |
    | até 4.664,68 | 22,5% | 675,49 |
    | acima | 27,5% | 908,73 |

  - Dedução por dependente de IRRF: **189,59**. Guardar em `config` do serviço de folha, com comentário.

**Rubricas** (empresa principal), com código, natureza e incidências. Todas têm `conta_contabil`, **exceto uma**, para demonstrar o fluxo alternativo da integração contábil.

| Código | Rubrica | Natureza |
|---|---|---|
| 001 | Salário base | provento |
| 002 | Horas extras 50% | provento |
| 003 | Horas extras 100% | provento |
| 004 | Adicional noturno 20% | provento |
| 005 | Comissão | provento |
| 006 | Bônus | provento |
| 007 | Férias | provento |
| 008 | 1/3 de férias | provento |
| 101 | Faltas (dias) | desconto |
| 102 | INSS | desconto |
| 103 | IRRF | desconto |
| 104 | Pensão alimentícia | desconto |
| 105 | Vale-transporte | desconto |
| 106 | Vale-refeição | desconto |
| 107 | Plano de saúde | desconto |
| 201 | FGTS | informativa |

**Benefícios:**

| Benefício | Forma | Valor |
|---|---|---|
| VT | PERCENTUAL | 6 |
| VR | VALOR | 120,00 |
| VA | VALOR | 0,00 |
| SAUDE | VALOR | 150,00 |

**Colaboradores:** 14 na empresa principal. Precisam cobrir estes casos:

- 1 **desligado**;
- 1 **inativo**;
- 1 com **pensão** (percentual);
- 3 com **dependentes**, sendo 1 dependente de IRRF e 1 de salário-família;
- 1 **sem dados bancários**, para o fluxo alternativo da remessa;
- 1 com **estabilidade vigente**, para o alerta na demissão;
- 1 com **afastamento** em 11/2026;
- salários variados, cobrindo todas as faixas de INSS e IRRF.

**Competências:**

- **10/2026 FECHADA:**
  - já calculada, com holerites;
  - guias geradas;
  - integrações eSocial, DCTFWeb e FGTS **ACEITAS** e 1 contábil **REJEITADA**;
  - remessa gerada.
  - Gerar esses dados **chamando o motor de cálculo**, não com números fixos.
- **11/2026 ABERTA:**
  - eventos lançados: HE, faltas, comissão;
  - alguns eventos PENDENTE, um **REVISAR** e o resto APROVADO.

**Certificado e solicitações:**

- **Certificado:** A1 válido até 2027 na empresa principal.
- **Solicitações:** 3 PENDENTES (2 férias e 1 atestado com arquivo PDF de exemplo), 1 APROVADA e 1 REPROVADA com observação.

**Usuários:**

| Login | Senha | Perfil | Observação |
|---|---|---|---|
| `admin` | `admin123` | ADMINISTRADOR | Ligado a um colaborador |
| `marina.costa` | `analista123` | ANALISTA | Ligado a um colaborador |
| `bruno.martins` | `colab123` | COLABORADOR | |
| `ana.souza` | `colab123` | COLABORADOR | |
| `usuario.inativo` | `colab123` | COLABORADOR | Inativo |

- Logs: o seed grava logs de auditoria como usuário `admin` e funcionalidade "Carga inicial".
- Listar as credenciais no `sistema/README.md`.

### 3.5 Motor de cálculo (`folha_service/calculo/`)

Funções **puras**: recebem dados e devolvem o resultado, sem acessar o banco. O mesmo código atende o **Calcular**, que grava, e o **Simular**, que não grava. Para cada colaborador com `situacao='ATIVO'` na empresa (e os desligados dentro do mês), o cálculo segue estes passos:

1. **Dias e base.**
   - `salario_dia = salario / 30`.
   - `salario_hora = salario / horas_mensais`, com `horas_mensais` tirado de `jornada_trabalho`. Se não houver, usar **220**.
   - Admissão ou demissão dentro do mês fazem o salário ser **proporcional** aos dias trabalhados.
2. **Férias.** Para um afastamento `tipo='FERIAS'` dentro da competência:
   - os dias de férias saem do salário base e entram na rubrica 007 (`dias × salario_dia`);
   - a rubrica 008 é 1/3 da 007.
   - **Licença não remunerada** (`tipo='LICENCA_NAO_REMUNERADA'`) desconta os dias. Os outros afastamentos não alteram o cálculo, o que é uma simplificação documentada.
3. **Eventos** da competência, pela rubrica de cada um:

   | Rubrica | Cálculo |
   |---|---|
   | 002 | `qtd × salario_hora × 1,5` |
   | 003 | `qtd × salario_hora × 2` |
   | 004 | `qtd × salario_hora × 0,2` |
   | 101 | `qtd × salario_dia` (desconto) |
   | Com `valor` informado | usa o valor direto (comissão, bônus) |

   - Eventos `REVISAR` **entram** no cálculo, mas bloqueiam o fechamento (ver 3.6).
4. **Bases de incidência.** Somar os proventos menos os descontos que têm incidência marcada na rubrica: `incide_inss`, `incide_irrf` e `incide_fgts`.
5. **INSS progressivo.** Aplicar cada faixa da `tabela_legal` vigente só sobre a parte da base que cai nela, até o teto. Arredondar só no final.
6. **Pensão.**
   - PERCENTUAL: `(total_proventos − INSS) × %`.
   - VALOR: valor fixo.
   - Só conta se a pensão estiver ativa e vigente na competência.
7. **IRRF.**
   - Base: `base_irrf − INSS − (nº dependentes IRRF ativos × 189,59) − pensão`.
   - Imposto: alíquota da faixa × base − dedução, com mínimo 0.
8. **Benefícios ativos** vigentes na competência:
   - VT: PERCENTUAL sobre o salário base (rubrica 105).
   - VR (106) e SAUDE (107): VALOR fixo.
   - A ligação entre o tipo do benefício e a rubrica fica num mapa em `config`.
9. **FGTS** = 8% da base FGTS (rubrica 201, informativa, que não desconta).
10. **Totais.**
    - `total_proventos`, `total_descontos` e `valor_liquido = proventos − descontos`.
    - Gravar `holerite` com bases e valores, mais **um `holerite_item` por rubrica**, com a `referencia` (horas, dias ou %). Essa é a **memória de cálculo**.

Comportamento das ações:

- **Calcular** (só competência ABERTA):
  - apaga os holerites da competência (os itens saem em cascata) e grava os novos, tudo numa transação;
  - grava um log com totais antes e depois;
  - devolve o resumo e as inconsistências encontradas.
- **Simular:**
  - recebe a competência e parâmetros de cenário: `reajuste_percentual`, `eventos_extras[]` e `colaboradores[]`;
  - roda o mesmo motor em memória e devolve o resultado com o comparativo contra o cálculo oficial, se houver;
  - **não grava nada**, nem log (simular não altera dados).

**Testes obrigatórios** em `folha_service/tests/test_calculo.py`, com valores conferidos à mão e mostrados no comentário do teste:

- um caso para cada faixa de INSS, incluindo acima do teto;
- IRRF isento;
- IRRF na faixa máxima;
- IRRF com dependentes e com pensão;
- horas extras 50% e 100%;
- faltas;
- admissão no meio do mês;
- férias com 1/3;
- VT 6%;
- líquido negativo detectado na validação.

### 3.6 Validação, fechamento e as demais regras por caso de uso

**Validar folha** (`GET /api/folha/competencias/{id}/validacao`) devolve uma lista `{ tipo, severidade: IMPEDITIVA|ALERTA, colaborador, mensagem }`.

São **IMPEDITIVAS**:

- colaborador ativo sem holerite na competência;
- holerite com líquido negativo;
- evento com rubrica inativa;
- evento com status PENDENTE ou REVISAR;
- competência com eventos incluídos, alterados ou excluídos depois do último cálculo (é preciso recalcular). Para detectar isso, o folha_service compara a data/hora do último log de "Lançar eventos" dessa competência com `holerite.data_calculo`.

São **ALERTAS**:

- colaborador sem dados bancários, que vai bloquear a remessa;
- rubrica sem conta contábil.

**Fechar folha** (`POST /api/folha/competencias/{id}/fechar`):

1. Roda a validação. Se houver qualquer item IMPEDITIVA, responde 400 com a lista.
2. Se não houver, muda o status para FECHADA e grava `data_fechamento` e `responsavel`.
3. Grava o log.
4. A partir daí, qualquer escrita em evento, cálculo ou importação dessa competência responde 400 "Competência fechada".

**Lançar eventos:**

- só em competência ABERTA, com rubrica ativa e quantidade ou valor;
- o Analista pode mudar o status (aprovar ou marcar REVISAR, com observação obrigatória);
- editar ou excluir um evento só é permitido com a competência ABERTA. Excluir aqui é físico, porque o evento ainda não foi usado em folha fechada.

**Abrir competência** (`POST /api/folha/competencias`): cria a competência ABERTA para a empresa e o mês. O UNIQUE impede duplicar.

**Admissão:**

- cria o colaborador ATIVO com data, cargo e salário;
- bloqueia se já houver vínculo ATIVO com o mesmo CPF na empresa;
- opcionalmente cria o usuário COLABORADOR (chama o auth_service ou grava pelo endpoint de usuários).

**Demissão:**

- exige data maior ou igual à admissão e um motivo;
- se houver estabilidade vigente na data, responde 409 com aviso. O front-end mostra um modal "Colaborador com estabilidade até dd/mm/aaaa. Confirmar mesmo assim?" e reenvia com `confirmar_estabilidade=true`;
- muda a situação para DESLIGADO e inativa o usuário.

**Solicitar férias:**

- direito adquirido = 12 meses desde a admissão;
- saldo = 30 dias por período aquisitivo, menos os dias já aprovados nesse período;
- fracionamento em até 3 períodos, um deles com 14 dias ou mais e os demais com 5 dias ou mais;
- abono de até 10 dias;
- o período não pode coincidir com afastamento, férias ou outra solicitação pendente.

**Enviar atestado:** arquivo PDF, JPG ou PNG de até 5 MB, mais o período. Arquivo inválido responde 422 com mensagem.

**Analisar solicitação:**

- só pode analisar uma solicitação PENDENTE;
- reprovar exige observação;
- aprovar verifica conflito de período e, se estiver tudo certo, cria um `afastamento` (tipo FERIAS ou ATESTADO) e grava `id_usuario_analise` e `data_analise`.

**Validações de cadastro** (todas):

- CPF e CNPJ válidos e únicos;
- códigos de cargo e de rubrica únicos (409);
- vigência de CCT sem sobreposição;
- afastamento sem sobreposição;
- pensão única por colaborador (409);
- dependente com parentesco e data de nascimento;
- benefício do colaborador com `data_inicio`.

**Consultar holerite (portal):** só competências FECHADAS e só do próprio colaborador. Se não houver holerite, mensagem "Não há holerite disponível para esta competência".

### 3.7 Documentos, relatórios e integrações simuladas

**Documentos** (`documentos_service`, PDF com reportlab, só com competência FECHADA):

- **Holerite:**
  - cabeçalho com empresa e colaborador;
  - tabela de rubricas com referência e valor;
  - totais, bases de INSS/IRRF/FGTS e líquido.
- **Recibo de férias:** gerado a partir do afastamento FERIAS e dos itens 007 e 008.
- **Termo de rescisão:** versão simplificada, com saldo de salário e dados do desligamento, para o colaborador DESLIGADO.
- **Informe de rendimentos:** soma do ano dos holerites (rendimentos tributáveis, INSS e IRRF retidos).

**Guias** (`POST /api/documentos/guias`), tipo INSS, FGTS ou IRRF, com valores **vindos dos holerites**:

| Guia | Valor | Vencimento |
|---|---|---|
| INSS | Σ `valor_inss` + 20% patronal sobre Σ `base_inss` | dia 20 do mês seguinte |
| FGTS | Σ `valor_fgts` | dia 20 do mês seguinte |
| IRRF | Σ `valor_irrf` | dia 20 do mês seguinte |

Grava em `guia_recolhimento` e gera um PDF simples.

**Relatórios gerenciais** (com competência calculada; cada geração grava uma linha em `relatorio`):

1. resumo da folha: proventos, descontos, líquido, encargos, número de colaboradores;
2. totais por rubrica;
3. líquido por colaborador;
4. encargos (INSS, FGTS e IRRF) por colaborador;
5. totais por cargo/departamento.

**Exportar:** PDF, XLSX, CSV e JSON (o ENUM do banco), com download direto.

**Integrações simuladas** (`integracao_service`):

- Todas gravam uma linha em `integracao` com `tipo`, `status`, `protocolo` mockado (formato `ESO-AAAAMM-000123`) e `mensagem`.
- Todas exigem competência **FECHADA**, exceto PONTO, que exige **ABERTA**.
- Todas recusam com 409 se já houver um envio ACEITO do mesmo tipo e competência.
- Todas aceitam `?simular_falha=true`, que grava REJEITADO ou FALHA com mensagem crítica mockada e libera o reenvio.

O que cada integração faz:

- **eSocial, DCTFWeb e FGTS Digital:**
  - exigem certificado da empresa com `validade` maior ou igual a hoje; sem ele, respondem 400 "Certificado digital ausente ou vencido";
  - a "assinatura" é simulada;
  - geram um resumo do que foi enviado: número de trabalhadores, bases e valores.
- **Ponto eletrônico:**
  - modo 1: upload de CSV `matricula_ou_cpf;data;he50;he100;faltas;adicional_noturno`;
  - modo 2: "buscar do sistema de ponto", que gera dados mockados determinísticos;
  - converte em eventos `origem='PONTO'`, status PENDENTE;
  - não duplica: a chave é (colaborador, competência, rubrica, data_evento);
  - devolve o resumo com as inconsistências (matrícula ou CPF não encontrado).
- **Financeiro:** consolida o líquido total, os encargos e os benefícios a pagar.
- **Contábil:**
  - gera lançamentos débito/crédito por `conta_contabil`;
  - se houver rubrica sem conta, interrompe e lista as pendências, **sem** gravar ACEITO.
- **Remessa bancária:**
  - padrão CNAB ou PIX; verifica os dados bancários;
  - lista quem está sem dados e permite `excluir_sem_dados=true`;
  - gera um arquivo texto de layout simplificado, documentado no código, com os líquidos;
  - grava `remessa_bancaria` (uma por competência, RN6) e um registro de integração BANCARIO.
- **Manter Certificado** (perfil ADMINISTRADOR):
  - upload de arquivo `.pfx` ou `.p12` mockado e senha; validade informada;
  - a senha é guardada **criptografada** com Fernet (chave no `.env`), nunca em texto puro;
  - rejeita certificado vencido;
  - substituir mantém o histórico.

### 3.8 Telas (front-end)

**Visual.** Antes de codar o front-end, **abrir e olhar todos os prints em `prints_prototipo/`** e seguir o visual do protótipo:

- marca **"nexo RH & FOLHA"**;
- sidebar azul-marinho escura com o item ativo em verde;
- topbar com busca, **seletor de competência com badge Aberta/Fechada**, sino e usuário com o perfil;
- breadcrumb e título grande;
- cards brancos com bordas suaves e cantos arredondados;
- acento verde-escuro (botões primários e destaques);
- badges coloridos por status: verde, âmbar, vermelho e cinza;
- tipografia Inter.

Definir esses valores como tokens do Tailwind.

**Telas do protótipo** (aplicar as decisões da seção 2.1 em cada uma):

| Rota | Tela | Print | Ajustes |
|---|---|---|---|
| `/` | Dashboard do Analista | 01 | Cards: valor total da folha, colaboradores ativos, aprovações pendentes (eventos + solicitações), alertas de validação. Gráfico de evolução do líquido nas competências calculadas. Atalhos Simular, Calcular e Validar e fechar. **Sem** comparativo nem painel de pendências fora do escopo |
| `/colaboradores` | Lista de colaboradores | 07 | Busca, filtro por situação, botão "Admitir colaborador" |
| `/colaboradores/:id/dados` | Dados pessoais | 02 | Só os campos do banco. Sem OCR |
| `/colaboradores/:id/contrato` | Contrato & cargo | 08 | Empresa, cargo, CCT, matrícula, admissão, salário, jornada, dados bancários. Botão "Registrar demissão" |
| `/colaboradores/:id/dependentes` | Dependentes | 09 | |
| `/colaboradores/:id/historico` | Histórico cadastral | 10 | Lista do log de auditoria desse colaborador (antes → depois) |
| `/colaboradores/:id/pensao` | Pensão alimentícia | 11 | Sem documento judicial |
| `/colaboradores/:id/beneficios` | Benefícios do colaborador | 12 | Vincular e encerrar benefício |
| `/competencia` | Competência & lançamentos | 06 | Abrir competência, lançar/editar evento, aprovar ou marcar REVISAR. Importar ponto aqui. **Sem** importar planilha |
| `/calculo` | Motor de cálculo | 03 | Calcular, Simular (painel de cenário), resultado por colaborador com **memória de cálculo** (holerite_item), Validar e Fechar |
| `/transmissoes` | Central de transmissões | 04 | **Perfil Analista.** eSocial, DCTFWeb, FGTS Digital, histórico de envios e status do certificado (só leitura) |
| `/portal` | Meu portal | 05 | Último holerite, saldo de férias, solicitações recentes |
| `/portal/holerites` | Meus holerites | 13 | Download em PDF |
| `/portal/ferias` | Minhas férias | 14 | "Sujeito à aprovação do RH" |
| `/portal/atestados` | Atestados médicos | 15 | |
| `/portal/meus-dados` | Meus dados | 16 | **Somente leitura** |

**Telas novas**, para os casos de uso que não têm tela no protótipo. Usar o mesmo padrão visual: lista em tabela, formulário em painel lateral ou modal, badges de status.

| Rota | Tela | Perfil |
|---|---|---|
| `/solicitacoes` | Analisar solicitações (fila de pendentes, ver anexo, aprovar/reprovar com motivo) | Analista |
| `/cadastros/empresas` · `/cargos` · `/convencoes` · `/rubricas` · `/beneficios` · `/tabelas-legais` | Cadastros base | Analista |
| `/colaboradores/:id/afastamentos` · `/estabilidades` | Abas novas no colaborador | Analista |
| `/documentos` | Emitir holerite, recibo de férias, TRCT, informe; gerar guias | Analista |
| `/relatorios` | Relatórios gerenciais + exportar | Analista |
| `/integracoes` | Ponto, financeiro, contábil, remessa bancária (com histórico e "reenviar") | Analista |
| `/admin/usuarios` | Usuários e perfis | Administrador |
| `/admin/certificado` | Certificado digital | Administrador |
| `/admin/auditoria` | Log de auditoria (filtros: período, usuário, funcionalidade; detalhe com JSON antes/depois) | Administrador |
| `/login` | Login | Todos |

**Comportamento geral:**

- O menu lateral muda com o perfil. Analista e Administrador também veem "Meu portal" se o usuário estiver ligado a um colaborador.
- O seletor de competência da topbar guarda a competência ativa num contexto, que as telas de folha usam.
- Toda ação de escrita mostra um toast de sucesso ou a `mensagem` de erro da API. Formulários marcam os campos obrigatórios e os erros por campo.
- Os botões que a regra bloqueia ficam desabilitados com tooltip. Exemplo: "Lançar evento" numa competência fechada.
- Moeda em `R$ 1.234,56`, datas em `dd/mm/aaaa`, competência em `Nov/2026`.

### 3.9 Fases de execução

Fazer as fases **em ordem**, sem pular. Ao terminar cada fase:

1. Rodar os testes e o "critério de pronto".
2. Atualizar `sistema/PROGRESSO.md`, um checklist das fases com data e observações.
3. **Não commitar.**

Se o trabalho for interrompido no meio de uma fase, ele é retomado a partir do `PROGRESSO.md`.

| Fase | Entrega | Critério de pronto |
|---|---|---|
| 0. Fundação | Estrutura de pastas, `.env.example`, `README.md`, `02_ajustes_v2_1.sql`, `criar_banco.ps1`, venv + `requirements.txt`, pacote `common` (config, db, modelos de todas as tabelas, auth JWT, `exige_perfil`, `registrar_log`, erros, validadores de CPF/CNPJ, `dinheiro`) | Script cria o banco do zero sem erro. `pytest common` passa (validadores, dinheiro, JWT) |
| 1. Seed | `seed.py` completo (a parte da competência 10/2026 calculada fica para o fim da Fase 4) | Seed roda duas vezes seguidas sem erro. Contagens conferidas por query |
| 2. Auth + front-end base | auth_service (login, `/me`, CRUD de usuários). Front: Vite + Tailwind + tokens do protótipo, layout (sidebar/topbar), login, guarda de rotas por perfil, client da API com JWT | Login com os 3 perfis mostra o menu certo. Usuário inativo não entra. Senha com hash no banco |
| 3. Cadastros | cadastro_service completo + telas de cadastro e do colaborador (abas), admissão e demissão com alerta de estabilidade | CRUD de todas as entidades pela interface. Duplicidades dão 409 com mensagem. Inativar em vez de excluir. Cada escrita gera log |
| 4. Folha | folha_service: competência, eventos, motor de cálculo com testes, simular, validar, fechar. Telas Competência & lançamentos, Motor de cálculo e Dashboard. Completar o seed de 10/2026 | Testes do motor passam. Calcular 11/2026 pela interface, ver a memória de cálculo, validar, ver itens impeditivos, corrigir e fechar. Depois de fechada, nada altera a competência |
| 5. Portal + análise | portal_service, telas do portal (05, 13–16), tela Analisar solicitações, holerite em PDF | Colaborador pede férias (regras de saldo e fracionamento), envia atestado, vê o status. Analista aprova ou reprova e o afastamento é criado. Colaborador não acessa dados de outro (testar trocando o id na URL: 403/404) |
| 6. Documentos e relatórios | documentos_service: holerite, recibo de férias, TRCT, informe, guias, 5 relatórios, exportação em 4 formatos | Guias batem com a soma dos holerites (teste). Arquivos abrem corretamente |
| 7. Integrações | integracao_service: certificado (Admin), eSocial, DCTFWeb, FGTS, ponto (CSV + mock), financeiro, contábil, remessa. Telas Transmissões, Integrações, Certificado | Duplicidade bloqueada. Falha simulada permite reenvio. Contábil para na rubrica sem conta. Remessa lista quem está sem banco. Transmissão sem certificado é bloqueada |
| 8. Auditoria | auditoria_service + tela de log (Admin) + histórico cadastral | Toda ação das fases anteriores aparece no log com antes e depois. UPDATE ou DELETE direto em `log_auditoria` falha (trigger) |
| 9. Acabamento | Revisão visual contra os prints, estados vazios, carregamento, mensagens. `scripts/*.ps1` completos. `README.md` final com roteiro de demonstração | Ver 3.10 |

### 3.10 Roteiro de verificação final (demonstração)

Com o banco recém-semeado, seguir o roteiro abaixo sem erros e sem editar o banco à mão.

**Administrador** (`admin`):

1. Cria um usuário.
2. Confere que o certificado está válido.
3. Abre o log de auditoria.

**Analista** (`marina.costa`):

1. Admite um colaborador.
2. Cadastra um dependente de IRRF e um benefício de VT.
3. Na competência 11/2026, lança HE e importa ponto mockado.
4. Aprova os eventos.
5. Simula um reajuste de 5% e confere que nada mudou no oficial.
6. Calcula e abre a memória de cálculo de um colaborador.
7. Valida a folha e vê o bloqueio pelo evento REVISAR. Corrige o evento, recalcula, valida e fecha.
8. Gera as guias, emite o holerite em PDF, gera e exporta um relatório em XLSX.
9. Transmite eSocial. Ao tentar de novo, recebe o aviso de duplicidade.
10. Simula falha na DCTFWeb e reenvia.
11. Na integração contábil, para na rubrica sem conta.
12. Gera a remessa excluindo o colaborador sem dados bancários.
13. Analisa as solicitações pendentes.
14. Tenta demitir o colaborador com estabilidade e recebe o alerta.

**Colaborador** (`bruno.martins`):

1. Vê os holerites (só das competências fechadas) e baixa o PDF.
2. Pede férias, testando primeiro um período inválido.
3. Envia um atestado em PDF, testando primeiro um arquivo inválido.
4. Vê "Meus dados" em modo somente leitura.

**Testes automatizados:** `pytest` em todos os serviços passa. `npm run build` do front-end passa sem erro de tipo.

### 3.11 Fora do escopo (não implementar)

- OCR.
- Comparativo de competências.
- Painel de pendências e alertas de férias vencendo.
- Importação em lote por planilha.
- Empréstimo consignado.
- Recálculo retroativo de dissídio.
- 13º salário completo.
- DSR, insalubridade e periculosidade.
- Fila de retransmissão offline.
- Atualização automática de tabelas legais.
- Encerramento automático de dependente por idade.
- Relatório do Fator R.
- Aprovação por gestor.
- Alteração cadastral e de VT pelo portal.
- Integrações reais com governo e banco.
- Assinatura digital real.
- Deploy em nuvem.

Se uma tela do protótipo mostrar algo dessa lista, **omitir** o elemento.
