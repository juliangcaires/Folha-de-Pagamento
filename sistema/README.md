# nexo RH & Folha: sistema de Folha de Pagamento

Projeto acadêmico. Front-end em **React**, back-end em **Python (FastAPI) com 7 microserviços** e banco **MySQL 8**.
As integrações (eSocial, DCTFWeb, FGTS Digital, ponto, financeiro, contábil e banco) são **simuladas** e os dados são **mockados**:
nada se conecta a serviço externo real.

## Pré-requisitos (Windows 11)

| Ferramenta | Versão | Observação |
|---|---|---|
| Python | 3.12 ou 3.13 | marque "Add to PATH" ou use o `py` launcher. O script escolhe o 3.12, depois o 3.13 |
| Node.js | 20 ou superior | traz o `npm` |
| MySQL | 8.0.16 ou superior | o do Workbench serve. Alternativa: `docker compose up -d` (sobe só o MySQL) |

## Instalação, passo a passo

1. **Configurar o ambiente.** Rode `.\scripts\criar_banco.ps1` uma vez (passo 2): ele cria o `sistema\.env` com `JWT_SECRET` e `FERNET_KEY` gerados e para,
   pedindo para você informar `DB_USER` e `DB_PASSWORD` do seu MySQL. Edite o arquivo e rode o script de novo.
   Se preferir copiar `.env.example` à mão, tudo bem: o script gera as chaves que estiverem vazias.
2. **Criar o banco e os dados de exemplo.** Apaga e recria o schema `folha_pagamento`:
   ```powershell
   cd "C:\Repos\Folha de Pagamento\sistema"
   .\scripts\criar_banco.ps1
   ```
   O script cria o ambiente virtual (`backend\.venv`), instala as dependências, roda `Folha_pagamento.sql` (v2) + `database\02_ajustes_v2_1.sql` e carrega o seed.
   Se a política de execução do PowerShell bloquear o script: `Set-ExecutionPolicy -Scope Process Bypass`.
3. **Subir o back-end** (7 serviços, cada um em uma porta; logs em `sistema\.logs\`):
   ```powershell
   .\scripts\iniciar_backend.ps1
   ```
4. **Subir o front-end** (em outra janela do PowerShell; na 1ª vez instala as dependências do npm):
   ```powershell
   .\scripts\iniciar_frontend.ps1
   ```
   Abra <http://localhost:5173>.
5. Para parar os serviços do back-end: `.\scripts\parar_tudo.ps1`.

### Serviços e portas

| Serviço | Porta | Prefixo | Responsabilidade |
|---|---|---|---|
| auth_service | 8001 | `/api/auth` | login, sessão e manutenção de usuários e perfis |
| cadastro_service | 8002 | `/api/cadastro` | empresas, cargos, convenções, rubricas, benefícios, colaboradores e vínculos, admissão e demissão |
| folha_service | 8003 | `/api/folha` | competência, eventos, motor de cálculo, simulação, validação e fechamento |
| portal_service | 8004 | `/api/portal` | autoatendimento (férias, atestados, meus dados) e análise de solicitações |
| documentos_service | 8005 | `/api/documentos` | holerite e documentos legais em PDF, guias, relatórios e exportação |
| integracao_service | 8006 | `/api/integracao` | transmissões, ponto, financeiro, contábil, remessa bancária e certificado digital |
| auditoria_service | 8007 | `/api/auditoria` | consulta ao log de auditoria e histórico cadastral (só leitura) |

O Vite faz o proxy `/api/<serviço>` para cada porta, então o navegador usa um único endereço. Cada serviço tem `GET /saude`.

## Usuários de demonstração

| Login | Senha | Perfil | Observação |
|---|---|---|---|
| `admin` | `admin123` | Administrador | ligado ao colaborador Henrique Prado |
| `marina.costa` | `analista123` | Analista de Folha de Pagamento | ligada ao colaborador Marina Costa |
| `bruno.martins` | `colab123` | Colaborador | |
| `ana.souza` | `colab123` | Colaborador | tem uma solicitação de férias pendente |
| `usuario.inativo` | `colab123` | Colaborador | **inativo**: não consegue entrar |

As senhas ficam no banco com hash **bcrypt**. A tela de login tem atalhos para os três primeiros acessos.

## Dados de exemplo (seed)

- **Nexo Tecnologia Ltda** (principal): 14 colaboradores, 16 rubricas, benefícios, uma CCT vigente e certificado A1 válido até 28/02/2027.
  Uma segunda empresa pequena (Padaria Pão Quente) prova que o UNIQUE de competência é por empresa e mês.
- **Competência 10/2026 FECHADA**, calculada pelo próprio motor: holerites, guias, eSocial/DCTFWeb/FGTS ACEITOS, uma integração contábil REJEITADA e a remessa bancária.
- **Competência 11/2026 ABERTA**, com lançamentos PENDENTE, APROVADO e um REVISAR.
- Casos cobertos: 1 desligado, 1 inativo, 1 com pensão, 3 com dependentes, 1 sem dados bancários (Gabriel Santos), 1 com estabilidade vigente
  (Patrícia Gomes), 1 com afastamento em 11/2026 (Júlia Pereira) e salários em todas as faixas de INSS e IRRF.
- A rubrica **005 (Comissão) é a única sem conta contábil**: serve para demonstrar a integração contábil que para na pendência.
- O seed é **idempotente**: `.\scripts\criar_banco.ps1` apaga e recria tudo, pelos mesmos scripts SQL.

## Roteiro de demonstração (seção 3.10 do plano)

Com o banco recém-semeado e os serviços no ar. O script `backend\scripts\roteiro_verificacao.py` roda este roteiro inteiro pelos mesmos endpoints da interface
(`backend\.venv\Scripts\python backend\scripts\roteiro_verificacao.py`, a partir da pasta `sistema`).

**Administrador (`admin`)**
1. *Usuários e perfis → Novo usuário*: cria um usuário.
2. *Certificado digital*: confere que está válido (A1, até 28/02/2027).
3. *Log de auditoria*: abre o log e clica em um registro para ver os dados antes e depois.

**Analista (`marina.costa`)**
1. *Colaboradores → Admitir colaborador*: preencha os dados e deixe marcado "Criar usuário do portal".
2. Na ficha: aba *Dependentes* (dependente de IRRF) e aba *Benefícios* (vincular VT).
3. *Competência & Lançamentos* (Nov/2026): *Novo lançamento* (HE) e *Importar ponto → Buscar do sistema de ponto*.
4. *Aprovar pendentes*.
5. *Motor de Cálculo → Simular* (reajuste 5%): a mensagem confirma que a folha oficial não mudou.
6. *Calcular folha* e clique em um colaborador para abrir a **memória de cálculo**.
7. *Validar & Fechar*: o evento REVISAR bloqueia. Corrija o evento (Competência → Aprovar), *Recalcular folha*, valide de novo e feche.
8. *Relatórios & Guias → Documentos e guias*: gerar as 3 guias e abrir o holerite em PDF. Em *Relatórios gerenciais*: gerar e exportar em XLSX.
9. *Transmissões Governamentais*: transmitir o eSocial. O botão fica bloqueado e uma segunda tentativa avisa da duplicidade.
10. Aba DCTFWeb: marque "Simular rejeição", transmita (REJEITADO), desmarque e use *Reenviar*.
11. *Integrações → Enviar ao contábil*: para na rubrica sem conta (005 - Comissão).
12. *Integrações → Gerar remessa*: a primeira tentativa lista quem está sem dados bancários; marque "Excluir" e gere.
13. *Analisar solicitações*: aprove, reprove (com motivo) e veja o afastamento criado.
14. Ficha de Patrícia Gomes → *Contrato & Cargo → Registrar demissão*: o alerta de estabilidade aparece.

**Colaborador (`bruno.martins`)**
1. *Meus holerites*: só aparecem competências fechadas. Baixe o PDF.
2. *Minhas férias*: peça 3 dias (inválido) e depois 14 dias.
3. *Atestados médicos*: tente um arquivo `.txt` (recusado) e depois um PDF.
4. *Meus dados*: somente leitura.

## Testes

```powershell
cd "C:\Repos\Folha de Pagamento\sistema\backend"
.\.venv\Scripts\python -m pytest          # back-end: usa o schema separado folha_pagamento_teste (recriado pelos scripts SQL)
cd ..\frontend
npm run build                             # checagem de tipos (tsc) + build
npm test                                  # vitest: utilidades (moeda, datas, máscaras, CPF/CNPJ)
```

O `pytest` precisa de MySQL acessível com as credenciais do `.env`. Ele nunca toca no schema `folha_pagamento`.
O motor de cálculo tem testes unitários com valores conferidos à mão (`backend\services\folha_service\tests\test_calculo.py`).
A RN7 (toda escrita grava log) tem uma guarda estática: `backend\common\tests\test_rn7_cobertura.py`.

## Estrutura

```
sistema/
  .env.example  docker-compose.yml  PROGRESSO.md
  database/     02_ajustes_v2_1.sql (as 4 colunas novas) e README
  scripts/      criar_banco / iniciar_backend / iniciar_frontend / parar_tudo (PowerShell)
  backend/
    common/     pacote compartilhado: config, db, modelos, auth JWT, perfis, auditoria, erros, validadores, dinheiro
    services/   os 7 serviços (main.py, routers/, schemas/, tests/)
    scripts/    seed.py, criar_banco.py, roteiro_verificacao.py
    storage/    atestados, certificados e remessas (arquivos mockados; fora do git)
  frontend/     React 18 + Vite + TypeScript + Tailwind (tokens do protótipo), TanStack Query, React Hook Form + Zod
```

O banco é criado **dos scripts SQL** (`Parte Banco de dados\Folha_pagamento.sql` + `database\02_ajustes_v2_1.sql`), nunca pelo ORM.

## Regras que valem em todo o sistema

- Dinheiro sempre em `Decimal` com `ROUND_HALF_UP` e 2 casas; SQL sempre parametrizado (SQLAlchemy).
- Toda escrita grava `log_auditoria` **na mesma transação**; o log é imutável (triggers) e não guarda senhas.
- "Excluir" é inativar. Competência fechada não aceita evento, cálculo nem importação de ponto.
- O colaborador só enxerga os próprios dados: o `id_colaborador` vem do usuário autenticado, nunca da URL.

## Problemas comuns

| Sintoma | O que fazer |
|---|---|
| "Não foi possível conectar ao MySQL" | confira se o MySQL está em execução e `DB_HOST`, `DB_PORT`, `DB_USER` e `DB_PASSWORD` em `sistema\.env` |
| Tela mostra "Não foi possível falar com o servidor" | os serviços não estão no ar: rode `.\scripts\iniciar_backend.ps1` e veja `sistema\.logs\*.err` |
| Porta 8001 a 8007 ou 5173 ocupada | rode `.\scripts\parar_tudo.ps1` ou encerre o processo que usa a porta |
| `npm run dev` falha logo após copiar a pasta de outro sistema | apague `frontend\node_modules`: o `iniciar_frontend.ps1` reinstala sozinho |
| Quero voltar aos dados originais | `.\scripts\criar_banco.ps1` (apaga tudo e recarrega o seed) |
