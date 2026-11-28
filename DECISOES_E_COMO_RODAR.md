# nexo RH & Folha: decisões do projeto e como rodar

Sistema web de folha de pagamento desenvolvido como projeto acadêmico. Este documento reúne **como rodar o sistema no Windows** e **as decisões tomadas** para construí-lo,
com o motivo de cada uma. O detalhe completo está em `PLANO_IMPLEMENTACAO.md` (o plano) e `sistema/PROGRESSO.md` (o registro de cada fase).

---

## Parte 1: Como rodar (Windows)

### 1.1 O que instalar antes

| Ferramenta | Versão | Observação |
|---|---|---|
| Python | 3.12 ou 3.13 | Na instalação, marque **"Add python.exe to PATH"**. O script escolhe o 3.12 se existir, senão o 3.13 |
| Node.js | 20 ou superior | Já traz o `npm` |
| MySQL | 8.0.16 ou superior | O MySQL Server que vem com o MySQL Workbench serve. É preciso um usuário que possa criar schemas (o `root` serve) |

Sem MySQL instalado, há uma alternativa com Docker: na pasta `sistema`, rode `docker compose up -d`. Isso sobe só o MySQL, com usuário `root` e senha `folha123`.

### 1.2 Passo a passo

Abra o **PowerShell** e siga os passos na ordem.

**1. Entrar na pasta do sistema e liberar os scripts nesta janela**

```powershell
cd "C:\Repos\Folha de Pagamento\sistema"
Set-ExecutionPolicy -Scope Process Bypass
```

A política vale só para essa janela do PowerShell. Abriu outra janela, rode de novo.

**2. Criar o banco (1ª vez: configura o `.env`)**

```powershell
.\scripts\criar_banco.ps1
```

Na primeira vez o script:

- cria o ambiente virtual do Python em `backend\.venv` e instala as dependências (leva alguns minutos);
- cria o arquivo `sistema\.env` com as chaves de segurança já geradas;
- **para** e pede para você informar o usuário e a senha do MySQL.

Abra `sistema\.env` no Bloco de Notas e ajuste estas duas linhas:

```
DB_USER=root
DB_PASSWORD=a_senha_do_seu_mysql
```

Salve e rode o mesmo comando de novo:

```powershell
.\scripts\criar_banco.ps1
```

Agora ele cria o schema `folha_pagamento` e carrega os dados de demonstração. Termina com **"Banco pronto."**

**3. Subir o back-end** (os 7 serviços)

```powershell
.\scripts\iniciar_backend.ps1
```

Cada serviço aparece com a sua porta (8001 a 8007). Eles rodam em segundo plano, então pode continuar usando a mesma janela.

**4. Subir o front-end** (em uma **segunda** janela do PowerShell)

```powershell
cd "C:\Repos\Folha de Pagamento\sistema"
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\iniciar_frontend.ps1
```

Na primeira vez ele instala as dependências do npm (alguns minutos). Quando aparecer `Local: http://localhost:5173/`, abra **<http://localhost:5173>** no navegador.
Deixe essa janela aberta: fechá-la derruba o front-end.

**5. Para parar tudo**

```powershell
.\scripts\parar_tudo.ps1
```

Esse comando para o back-end. Para parar o front-end, aperte `Ctrl + C` na janela dele.

### 1.3 Usuários de demonstração

| Login | Senha | Perfil |
|---|---|---|
| `admin` | `admin123` | Administrador do Sistema |
| `marina.costa` | `analista123` | Analista de Folha de Pagamento |
| `bruno.martins` | `colab123` | Colaborador |
| `ana.souza` | `colab123` | Colaborador (tem uma solicitação de férias pendente) |
| `usuario.inativo` | `colab123` | Colaborador **inativo**: o login é barrado de propósito |

### 1.4 Voltar aos dados originais

Os testes pela interface gravam no banco: a competência 11/2026 fica fechada, as guias e as transmissões ficam geradas. Para recomeçar do zero:

```powershell
.\scripts\criar_banco.ps1
```

Esse comando **apaga tudo** e recarrega os dados de demonstração.

### 1.5 Problemas comuns

| Sintoma | O que fazer |
|---|---|
| "a execução de scripts foi desabilitada neste sistema" | Rode `Set-ExecutionPolicy -Scope Process Bypass` na janela |
| "Não foi possível criar o venv" | Instale o Python 3.12 ou 3.13 marcando "Add to PATH" e abra outra janela do PowerShell |
| "Não foi possível conectar ao MySQL" | Confira se o serviço do MySQL está rodando e os dados `DB_USER`/`DB_PASSWORD` em `sistema\.env` |
| A tela mostra "Não foi possível falar com o servidor" | O back-end não está no ar: rode `.\scripts\iniciar_backend.ps1` e veja os arquivos `sistema\.logs\*.err` |
| Porta 8001 a 8007 ou 5173 ocupada | Rode `.\scripts\parar_tudo.ps1` ou feche o programa que usa a porta |

### 1.6 Testes automatizados

```powershell
cd "C:\Repos\Folha de Pagamento\sistema\backend"
.\.venv\Scripts\python -m pytest      # back-end: 174 testes (usa o schema separado folha_pagamento_teste)
cd ..\frontend
npm test                              # front-end: 12 testes
npm run build                         # checagem de tipos + build
```

O `pytest` nunca toca nos dados de demonstração: ele recria um schema próprio, `folha_pagamento_teste`.

### 1.7 Roteiro de demonstração

O roteiro completo, passo a passo para cada perfil, está em `sistema/README.md`, na seção "Roteiro de demonstração".
Resumo do que cada perfil mostra:

- **Administrador:** usuários e perfis, certificado digital, log de auditoria com antes e depois.
- **Analista:** admissão, dependentes e benefícios, lançamentos e importação de ponto, simulação, cálculo com memória por rubrica, validação e fechamento,
  guias e holerite em PDF, relatórios e exportação, transmissões (com duplicidade bloqueada e rejeição com reenvio), integrações contábil e bancária, análise de solicitações e demissão com alerta de estabilidade.
- **Colaborador:** holerites só das competências fechadas, pedido de férias com as regras de fracionamento, envio de atestado e "Meus dados" somente leitura.

---

## Parte 2: Arquitetura

| Camada | Tecnologia |
|---|---|
| Front-end | React 18, Vite, TypeScript, Tailwind CSS, React Router, TanStack Query, React Hook Form + Zod |
| Back-end | Python, FastAPI, SQLAlchemy 2, PyMySQL, Pydantic v2, organizado em **7 microserviços** |
| Banco | MySQL 8, schema `folha_pagamento` |
| Documentos | PDF com reportlab, XLSX com openpyxl |

| Serviço | Porta | Responsabilidade |
|---|---|---|
| auth_service | 8001 | Login, sessão, usuários e perfis de acesso |
| cadastro_service | 8002 | Empresas, cargos, convenções, rubricas, benefícios, colaboradores, admissão e demissão |
| folha_service | 8003 | Competência, lançamentos, motor de cálculo, simulação, validação e fechamento |
| portal_service | 8004 | Autoatendimento (férias, atestados, meus dados) e análise das solicitações |
| documentos_service | 8005 | Holerite e documentos legais em PDF, guias, relatórios e exportação |
| integracao_service | 8006 | Transmissões ao governo, ponto, financeiro, contábil, remessa bancária e certificado digital |
| auditoria_service | 8007 | Consulta ao log de auditoria e histórico cadastral (só leitura) |

O navegador fala com um único endereço (`localhost:5173`). O Vite repassa cada `/api/<serviço>` para a porta certa.

---

## Parte 3: Decisões tomadas

### 3.1 Escopo

| Decisão | Motivo |
|---|---|
| O escopo é **exatamente o dos 35 casos de uso** | A especificação dos casos de uso é a fonte de verdade das regras. O que não está nela não foi implementado, mesmo aparecendo no protótipo |
| Criado o caso de uso **"Analisar solicitação"** | Alguém precisava aprovar as férias e os atestados enviados pelo portal. Ficou com o Analista |
| Todas as integrações são **simuladas** | eSocial, DCTFWeb, FGTS Digital, ponto, financeiro, contábil e banco devolvem respostas mockadas. Nada se conecta a serviço externo |
| Ficaram **fora do escopo** | OCR, comparativo de competências, painel de pendências, alerta de férias vencendo, importação por planilha, consignado, dissídio retroativo, 13º completo, DSR, insalubridade, periculosidade, Fator R, aprovação por gestor, alteração cadastral pelo portal, integrações reais, assinatura digital real e deploy em nuvem |

### 3.2 Arquitetura e técnica

| Decisão | Motivo |
|---|---|
| **7 microserviços**, um processo e uma porta cada | Exigência da disciplina. Cada serviço corresponde a um módulo dos casos de uso |
| Os 7 serviços acessam o **mesmo schema**, mas cada um só **escreve** nas tabelas do próprio domínio | Simplificação acadêmica: evita replicar dados entre bancos, mas mantém a separação de responsabilidades |
| Pacote Python **`common`** compartilhado | Conexão, autenticação, checagem de perfil, auditoria, erros e validações ficam num lugar só, em vez de copiados em 7 serviços |
| Login com **JWT** (expira em 8 h) e senhas com **bcrypt** | Padrão de mercado. O usuário é relido no banco a cada requisição, então um usuário inativado perde o acesso na hora, mesmo com o token ainda válido |
| Dinheiro sempre em **`Decimal`** com arredondamento **`ROUND_HALF_UP`** | `float` gera erros de centavos. Folha de pagamento não pode errar centavo |
| SQL **sempre parametrizado** (SQLAlchemy) | Evita SQL injection. O exemplo em PHP dado na disciplina concatenava SQL e serviu só de referência de estilo |
| Erros num **formato único** (`erro`, `mensagem`, `campos`) | O front-end mostra a mensagem certa no campo certo, em qualquer tela |
| Interface, mensagens, rotas e comentários em **português** | Público-alvo brasileiro e nomes iguais aos do banco |

### 3.3 Banco de dados

| Decisão | Motivo |
|---|---|
| O banco é criado **pelos scripts SQL do repositório**, nunca pelo ORM | O script `Folha_pagamento.sql` (v2) é a fonte de verdade da modelagem entregue |
| O script v2 **não foi editado**; os ajustes ficam em `sistema/database/02_ajustes_v2_1.sql` | Preserva a modelagem entregue e deixa claro o que mudou depois |
| Ajustes: `evento_folha` ganhou `status`, `observacao` e `origem`; `colaborador` ganhou `matricula` | O protótipo mostra situação do lançamento (Pendente/Aprovado/Revisar) e o caso de uso "Importar ponto" identifica o colaborador por matrícula |
| `log_auditoria` **imutável** (triggers bloqueiam UPDATE e DELETE) | RN7: o log não pode ser alterado nem apagado |
| "Excluir" é sempre **inativar** | O que já foi usado na folha não pode sumir: o histórico precisa continuar consistente |
| CPF único: quem volta para a empresa é **readmitido** no mesmo cadastro | O banco não permite dois cadastros com o mesmo CPF |

Pendência de documentação: o DER e o MER v2 ainda não mostram as 4 colunas do ajuste. Os diagramas precisam ser atualizados na próxima revisão.

### 3.4 Divergências entre o protótipo (Figma) e a documentação

| Divergência | Decisão |
|---|---|
| O protótipo mostra um **gestor** aprovando férias e lançamentos | Quem aprova é o **Analista**. Não existe o ator Gestor nos casos de uso |
| A central de transmissões aparece para o Administrador | Fica com o **Analista**, como diz o caso de uso. O Administrador só mantém o certificado |
| O portal permite pedir alteração de dados e de vale-transporte | Fora do escopo: "Meus dados" é **somente leitura**, com a frase "Para alterar seus dados, procure o RH" |
| "Analista de RH" nas telas | Usado o nome oficial: **"Analista de Folha de Pagamento"** |
| Campos que o protótipo mostra e o banco não tem (estado civil, CEP, centro de custo, CBO e outros) | **Não implementados**: a interface mostra só o que existe no banco |
| Memória de cálculo e histórico cadastral (fora dos casos de uso) | **Entraram**, por serem baratos: a memória já existe em `holerite_item`, e o histórico é uma consulta filtrada do log de auditoria |
| Seletor de "Perfil de acesso" | Virou um rótulo fixo: o perfil vem do login |

### 3.5 Motor de cálculo

| Decisão | Motivo |
|---|---|
| **Mês comercial de 30 dias**; salário base com referência em dias | Prática usual de DP para proporcionalizar admissões, demissões e afastamentos no meio do mês |
| Rubricas calculadas pelo motor (salário, INSS, IRRF, FGTS, férias e outras) **não aceitam lançamento manual** | Evita contar o mesmo valor duas vezes |
| Eventos da mesma rubrica viram um item só no holerite | O holerite fica legível e a memória de cálculo continua mostrando a origem |
| Evento **REVISAR entra no cálculo**, mas **bloqueia o fechamento** | O analista vê o efeito do valor antes de decidir; a trava fica no fechamento |
| A base do IRRF gravada é a **base final** (bruto − INSS − dependentes − pensão) | É o valor que aparece no holerite do protótipo |
| A simulação roda o mesmo motor **em memória** e não grava nada | Regra do caso de uso: simular nunca altera a folha oficial |
| "Precisa recalcular" é detectado comparando os **ids do log** (e não horários) | Duas ações no mesmo segundo teriam o mesmo horário; o id só cresce, então a ordem é exata |
| O motor tem testes com **valores conferidos à mão** | Os valores de INSS e IRRF batem com o holerite do protótipo (INSS de R$ 5.409,09 = 566,87; IRRF de R$ 4.842,22 = 422,88) |

### 3.6 Validação e fechamento

| Tipo | Itens |
|---|---|
| **Impeditivas** (bloqueiam o fechamento) | colaborador ativo sem holerite; líquido negativo; evento com rubrica inativa; evento PENDENTE ou REVISAR; lançamentos alterados depois do último cálculo |
| **Alertas** (não bloqueiam) | colaborador sem dados bancários; rubrica sem conta contábil |

Depois de fechada, a competência não aceita lançamento, cálculo nem importação de ponto. Holerites, guias, transmissões e remessa só existem para competência fechada.

### 3.7 Férias, atestados e demissão

| Decisão | Motivo |
|---|---|
| Período aquisitivo de 12 meses desde a admissão; cada período completo dá 30 dias | Regra da CLT |
| Os dias aprovados abatem do período **mais antigo** primeiro, e pedidos pendentes **reservam** saldo | Evita que dois pedidos em análise usem o mesmo saldo |
| Fracionamento: até 3 períodos, mínimo de 5 dias cada e um deles com 14 dias ou mais. Abono de 10 dias | Regra da CLT (reforma de 2017) |
| Férias vencidas mostram o aviso "procure o RH", mas o pedido continua possível | Férias vencidas continuam devidas (pagas em dobro); quem decide é o RH na análise |
| Atestado: só PDF, JPG ou PNG de até 5 MB, conferindo a **assinatura real do arquivo** | Um arquivo renomeado para `.pdf` é recusado |
| Aprovar a solicitação cria o **afastamento** correspondente | O afastamento entra no cálculo da folha |
| Demissão com estabilidade vigente **pede confirmação** e registra no log | Desligar durante a estabilidade gera obrigações trabalhistas; o sistema alerta mas não impede |
| A demissão encerra benefícios e inativa o usuário do portal | O ex-colaborador não deve mais acessar o sistema |
| Sobreposição de convenções coletivas é checada **por sindicato** | O banco não tem "categoria" na convenção; o sindicato é o critério disponível |

### 3.8 Documentos, relatórios e integrações

| Decisão | Motivo |
|---|---|
| Guia já gerada para a competência dá aviso de duplicidade | Não há guias duplicadas: o analista baixa a que já existe |
| INSS patronal de 20% (referência mockada) | Necessário para a guia de INSS; valor fixo por ser uma simulação |
| Relatórios aceitam competência **calculada** (aberta ou fechada) | O analista confere os números antes de fechar |
| CSV com separador `;`, vírgula decimal e BOM UTF-8 | Abre direto no Excel em português, com os acentos certos |
| TRCT simplificado, avisando o que não inclui | Aviso prévio, férias e 13º proporcionais e multa do FGTS estão fora do escopo |
| Transmissões não reenviam se já houver envio **ACEITO** | Regra de negócio: nada é enviado em duplicidade |
| Rejeição simulada fica disponível para **reenvio** | Caso de uso das transmissões; a caixa "simular rejeição" existe só para a demonstração |
| **Ponto eletrônico** é idempotente e não dá erro de duplicidade | O caso de uso pede que registros repetidos não gerem eventos repetidos, e o analista precisa poder reimportar um arquivo corrigido |
| Integração contábil **para** se houver rubrica sem conta contábil, sem gravar envio | Caso de uso: listar as pendências e não enviar. A tentativa fica no log de auditoria |
| Remessa bancária lista quem está **sem dados bancários** e permite excluí-los | Caso de uso: o analista decide se segue sem esses colaboradores |
| Senha do certificado digital **criptografada** (Fernet) | Nunca guardar senha em texto puro |

### 3.9 Segurança e auditoria (RN7)

| Decisão | Motivo |
|---|---|
| Toda escrita grava o log **na mesma transação** | Se a escrita falhar, o log não fica; se o log falhar, a escrita é desfeita. Não existe alteração sem registro |
| Ler dado sigiloso também gera log (holerite de outra pessoa, atestado, pensão) | RN7: acesso a dado sigiloso é auditado |
| Senhas **nunca** vão para o log (aparecem como `***`) | Proteção de credenciais |
| Um teste automático lê o código de todos os serviços e **falha** se alguma rota de escrita não gravar log | Garante a RN7 em qualquer mudança futura |
| O colaborador só enxerga os próprios dados: o id vem do **login**, nunca da URL | Trocar o número na URL não dá acesso aos dados de outra pessoa |

### 3.10 Dados de demonstração

- **Nexo Tecnologia Ltda** (empresa principal): 14 colaboradores, 16 rubricas, benefícios, convenção coletiva vigente e certificado A1 válido até 28/02/2027.
- **Padaria Pão Quente** (segunda empresa): prova que a competência é única por empresa e mês.
- **10/2026 fechada**, calculada pelo próprio motor, com holerites, guias, transmissões aceitas, uma integração contábil rejeitada e a remessa bancária.
- **11/2026 aberta**, com lançamentos pendentes, aprovados e um REVISAR.
- Casos que o roteiro usa: um desligado, um inativo, um com pensão, três com dependentes, um sem dados bancários (Gabriel Santos), uma com estabilidade (Patrícia Gomes),
  uma com afastamento em 11/2026 (Júlia Pereira) e salários em todas as faixas de INSS e IRRF.
- A rubrica **005 (Comissão)** é a única sem conta contábil, para mostrar a integração contábil parando na pendência.

---

## Parte 4: Verificação

- **Back-end:** 174 testes automatizados passam, inclusive rodando no **Python 3.13 do Windows** (verificado em 28/11/2026).
- **Front-end:** 12 testes passam e o build não tem erro de tipo.
- **Scripts do Windows** verificados no PowerShell 5.1 em 28/11/2026: criação do ambiente virtual, geração do `.env`, `iniciar_backend.ps1` (os 7 serviços no ar e login ok) e `parar_tudo.ps1`.
  O `iniciar_frontend.ps1` não foi executado no Windows nessa verificação; ele roda o `npm install` e o `npm run dev` padrão.
- **Teste manual dos 3 perfis** pela interface no Chrome, com gravação. Os erros encontrados foram corrigidos: exportação do "Resumo da folha" em XLSX, CSV e PDF;
  exportação de "Totais por cargo/departamento" em XLSX; e o administrador que caía em "Meus dados" depois do login.
