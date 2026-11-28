# Progresso da implementação

Plano: `PLANO_IMPLEMENTACAO.md` (seção 3.9). Sem commits e sem branches (tudo na `main`, como arquivos modificados).

| Fase | Entrega | Situação | Data |
|---|---|---|---|
| 0 | Fundação | **concluída** | 2026-11-21 |
| 1 | Seed | **concluída** (10/2026 completa: holerites, guias, integrações e remessa) | 2026-11-21 |
| 2 | Auth + front-end base | **concluída** | 2026-11-21 |
| 3 | Cadastros | **concluída** | 2026-11-21 |
| 4 | Folha | **concluída** | 2026-11-21 |
| 5 | Portal + análise | **concluída** | 2026-11-21 |
| 6 | Documentos e relatórios | **concluída** | 2026-11-21 |
| 7 | Integrações | **concluída** | 2026-11-21 |
| 8 | Auditoria | **concluída** | 2026-11-21 |
| 9 | Acabamento | **concluída** | 2026-11-21 |

## Ambiente usado no desenvolvimento

- Desenvolvimento em WSL2 (Ubuntu), com os arquivos em `/mnt/c/...`. Python 3.12 (uv), Node 20.
- MySQL 8.0.40 **portátil** (binário oficial, sem instalador) em `~/mysql-dev`, porta 3306, usuário `folha`/`folha123` (só desenvolvimento).
- Ambiente virtual do back-end em `~/folha-venv` (fora do repositório, para não misturar com o `.venv` do Windows).
- Testes usam o schema separado `folha_pagamento_teste`.

## Decisões e divergências

- **Fase 0.** `criar_banco.ps1` roda o runner Python (`common/sqlrunner.py`), que executa os `.sql` pelo PyMySQL
  (entende `DELIMITER` dos triggers). Assim o seed e os testes recriam o schema pelos mesmos scripts, sem precisar do
  cliente `mysql` no PATH. Os `.ps1` passaram na checagem de sintaxe do PowerShell; a execução real foi validada pelo equivalente em Python/WSL.
- **Fase 0.** `exige_perfil` devolve um `Contexto` (sessão + usuário + IP) e relê o usuário no banco a cada requisição, então usuário
  inativado perde o acesso na hora, mesmo com token ainda válido.
- **Fase 0.** Saída JSON: `Decimal` vai como número (encoder do FastAPI); entrada de dinheiro é lida como `Decimal`.
- **Fase 1.** Salários e casos do seed: 14 colaboradores na Nexo Tecnologia (1 DESLIGADO em 15/10/2026, 1 INATIVO, 1 com pensão de 20%,
  3 com dependentes, Gabriel Santos sem dados bancários e admitido em 03/11/2026, Patrícia Gomes com estabilidade até 31/03/2027, Júlia Pereira
  com férias de 10 a 19/11/2026). A 2ª empresa (Padaria Pão Quente) tem 2 colaboradores e as mesmas 16 rubricas, mas nenhuma competência.
- **Fase 1.** A rubrica **sem conta contábil é a 005 (Comissão)**: o plano não diz qual, e a Comissão aparece nos holerites de 11/2026,
  o que permite demonstrar o fluxo alternativo da integração contábil (passo 11 do roteiro).
- **Fase 1.** O usuário `admin` está ligado ao colaborador Henrique Prado e `usuario.inativo` à Fernanda Rocha (colaboradora INATIVA).
- **Fase 1.** "Mesma categoria" da regra de vigência de CCT: o banco não tem categoria na CCT, então a sobreposição é checada entre
  convenções do **mesmo sindicato**. As duas CCT do seed são do mesmo sindicato, em vigências consecutivas.
- **Fase 1.** Jornada guardada como texto `"220 h/mês"` (o motor lê o número antes de `h/mês`; sem isso usa 220).
- **Fase 2.** Critério verificado: 12 testes do `auth_service` (login dos 3 perfis, usuário inativo barrado, bcrypt no banco, 403 por perfil, token de usuário
  inativado deixa de valer na hora) + conferência no Chromium headless (Playwright, fora do repositório): cada perfil vê o menu certo.
  `npm run build` e `npm test` (9 testes de utilidades) passam.
- **Fase 2.** Rotas extras do `auth_service` (necessárias para admissão/demissão): `POST /api/auth/usuarios/colaborador` e
  `POST /api/auth/usuarios/colaborador/{id}/inativar`, liberadas para Analista e Administrador, só com perfil COLABORADOR (o `cadastro_service`
  as chama; o plano diz "chama o auth_service ou grava pelo endpoint de usuários").
- **Fase 2.** O "Perfil de acesso" do protótipo (seletor) virou um rótulo fixo: o perfil vem do login, não de um seletor.
- **Fase 3.** Critério verificado: 10 testes do `cadastro_service` + fluxo completo na interface (Playwright): admitir (com usuário do portal), CPF repetido
  (409 no campo), dependente de IRRF, VT, demissão com alerta de estabilidade, cargo duplicado (409) e as 6 telas de cadastro-base.
- **Fase 3 · decisão.** "Excluir" não existe na API de cadastro (sem DELETE): tudo é inativar/reativar. Exceções: `tabela_legal` (faixa de referência, não é dado
  de folha) e `afastamento` (a tabela não tem campo `ativo`); as duas exclusões geram log com o registro removido.
- **Fase 3 · decisão.** CPF é UNIQUE no banco, então "reentrar na empresa" é **readmissão** do mesmo cadastro (`POST /colaboradores/{id}/readmitir`):
  a admissão com CPF de desligado/inativo dá 409 com a dica de readmitir. Vínculo ATIVO na mesma empresa dá 409 `vinculo_ativo`.
- **Fase 3 · decisão.** A categoria da empresa é validada contra uma lista de categorias de trabalhador do eSocial (simplificada, 8 itens). O seed passou a usar
  "101 - Empregado - Geral". Ao criar empresa dá para copiar as rubricas de outra (senão o cálculo não teria a rubrica 001).
- **Fase 3 · decisão.** Demissão encerra os benefícios em aberto na data de demissão, inativa o usuário do portal (via `auth_service`) e, se a empresa tiver
  estabilidade vigente, responde 409 `estabilidade_vigente` até reenviar com `confirmar_estabilidade=true`.
- **Fase 3 · decisão.** Pensão: além do exigido no plano, os casos de uso pedem **dados bancários do beneficiário**; a API exige conta completa ou chave PIX.
  A leitura da pensão grava log (dado sigiloso).
- **Fase 3 · nota.** A aba "Histórico Cadastral" é um espaço reservado até a Fase 8 (depende do `auditoria_service`).
- **Fase 4.** Critério verificado: 30 testes do motor (valores conferidos à mão, comentados em `test_calculo.py`; o INSS de R$ 5.409,09 = 566,87 e o IRRF de
  R$ 4.842,22 = 422,88 batem com o print 03 do protótipo) + 11 testes de API + fluxo completo na interface (Playwright): calcular 11/2026, abrir a memória,
  validar (4 impeditivas), aprovar, recalcular, fechar, e depois da competência fechada nenhum botão de escrita funciona.
- **Fase 4 · decisão.** O seed de 10/2026 chama `folha_service.dados.executar_calculo` (o mesmo motor da tela) e fecha a competência: 12 holerites (Rafael Souza,
  desligado em 15/10, entra proporcional; Gabriel e Fernanda não entram).
- **Fase 4 · decisão (regra do motor).** Mês comercial de 30 dias. Salário base (001) com referência em **dias** (não em horas como no print 03). Evento de
  rubrica com regra (002, 003, 004, 101) **e quantidade**: o motor calcula; sem quantidade, usa o `valor` informado. Eventos da mesma rubrica viram um item só.
  Rubricas 001, 007, 008, 102 a 107 e 201 são calculadas pelo motor e **não aceitam lançamento manual** (evitaria contar duas vezes). Eventos só dentro do mês da competência.
- **Fase 4 · decisão.** VT em % incide sobre o salário base **já proporcional** (item 001); VR e plano de saúde são valor fixo. Férias que cruzam o mês contam só os dias do mês.
  A base do IRRF gravada em `holerite.base_irrf` é a **base final** (bruta − INSS − dependentes − pensão), como o print 03 mostra.
- **Fase 4 · divergência com o plano (detalhe de implementação).** O plano manda comparar a data/hora do último log de "Lançar eventos" com `holerite.data_calculo`.
  Implementei comparando o **id do último log** de eventos (e da importação de ponto) com o id do log "Calcular folha de pagamento" da competência: o id só cresce, então a
  ordem é exata mesmo quando duas ações caem no mesmo segundo. O efeito para o usuário é o mesmo.
- **Fase 4 · decisão.** Abrir o holerite de um colaborador na tela de cálculo grava log de leitura ("Consultar holerite"), por ser dado sigiloso (RN7).
- **Fase 4 · nota.** A memória de cálculo é montada a partir do que está em `holerite_item` + as bases do holerite (`calculo/memoria.py`), então o texto é o mesmo
  para holerites recém-calculados, gravados e simulados.
- **Fase 4 · pendente para a Fase 7.** O botão "Importar ponto" da tela Competência entra com o `integracao_service`.
- **Fase 5.** Critério verificado: 11 testes das regras de férias (puras), 13 do `portal_service`, 3 do PDF do holerite + fluxo na interface (Playwright): Bruno vê só
  10/2026 (a aberta não aparece), baixa o PDF, tenta férias de 3 dias e de 40 dias (mensagens do back-end), envia férias válidas, recusa `.txt` como atestado e aceita PDF,
  "Meus dados" sem nenhum campo editável; Marina aprova atestado (afastamento criado), reprova férias exigindo motivo; Ana vê o motivo. Bruno trocando o id na URL:
  403 no anexo alheio, na fila do analista e no cadastro.
- **Fase 5 · decisão (regras de férias).** Período aquisitivo = 12 meses desde a admissão; cada período completo dá 30 dias. Os dias aprovados (afastamentos de férias + 10 dias
  de abono por solicitação aprovada com abono) abatem do período **mais antigo** com saldo (FIFO). As solicitações **pendentes reservam saldo** e bloqueiam períodos coincidentes.
  Regras: início hoje ou futuro, mínimo de 5 dias por fração, até 30 dias, até 3 frações por período aquisitivo e ao menos uma de 14 dias ou mais. Abono = 10 dias (fixo).
  Quem nunca tirou férias vê o período mais antigo e o aviso de "prazo para gozo venceu" (o alerta de férias vencendo do protótipo continua fora do escopo).
- **Fase 5 · decisão (atestado).** Valida extensão (PDF, JPG, PNG), tamanho (5 MB) **e a assinatura real do arquivo** (um `.pdf` que não começa com `%PDF` é recusado). Fica em
  `storage/atestados/<uuid>.<ext>`. Só o dono e o Analista baixam; o acesso do Analista gera log.
- **Fase 5 · decisão.** O holerite em PDF nasceu no `documentos_service` já nesta fase (a Fase 6 acrescenta o resto). O colaborador baixa o próprio por
  `/api/documentos/meu-holerite/{competência}/pdf` (o id do colaborador vem do token); o Analista emite o de qualquer um (só competência FECHADA) e isso gera log.
- **Fase 5 · decisão.** Aprovar cria o `afastamento` (tipo FERIAS ou ATESTADO) e grava `id_usuario_analise` e `data_analise`. Conflito de período dá 409 e o botão Aprovar fica desabilitado
  (o analista reprova com motivo). Itens do protótipo omitidos por estarem fora do escopo: "Falar com o RH", "Consultar política de férias" e o anexo do comprovante de endereço.
- **Fase 6.** Critério verificado: 21 testes do `documentos_service`: as guias do seed e as geradas pela API batem com a soma dos holerites (INSS = Σ INSS + 20% × Σ base INSS,
  FGTS = Σ FGTS, IRRF = Σ IRRF; vencimento dia 20 do mês seguinte, inclusive virada de ano), os 5 relatórios fecham com os holerites, os 4 formatos de exportação são abertos de volta
  (openpyxl, csv, json, pypdf) e os PDFs têm o texto e os valores esperados. Interface conferida no Chromium (guias, recibo de férias, TRCT, relatório + XLSX).
- **Fase 6 · decisão.** Guia já gerada para a competência/tipo dá 409 ("Baixe o PDF dela"): não há guias duplicadas. INSS patronal = 20% (referência mockada, em `relatorios.PATRONAL`).
- **Fase 6 · decisão.** Relatórios aceitam competência calculada (aberta ou fechada); sem cálculo, 400. Filtro sem resultado devolve `vazio=true` com a mensagem do caso de uso e não grava linha em
  `relatorio`. A coluna `formato_exportacao` guarda o **último** formato exportado. CSV: separador `;`, decimal com vírgula e BOM UTF-8 (abre direto no Excel em português).
- **Fase 6 · decisão.** O recibo de férias usa o afastamento FERIAS + os itens 007/008 do holerite; por isso o seed ganhou férias da Beatriz Lima em 05–14/10/2026. O TRCT é a versão simplificada pedida
  (saldo de salário + demais verbas do holerite do mês do desligamento) e avisa o que **não** inclui (aviso prévio, férias/13º proporcionais, multa do FGTS: fora do escopo).
- **Fase 7.** Critério verificado: 13 testes do `integracao_service` (duplicidade 409, falha simulada com reenvio, contábil que para na rubrica sem conta e passa depois de mapeada,
  remessa que lista quem está sem banco e exclui sob pedido, transmissão sem certificado/vencido bloqueada, certificado com senha criptografada e histórico mantido, ponto com CSV,
  datas dd/mm/aaaa, vírgula decimal, matrícula/CPF e deduplicação) + conferência na interface (Chromium).
- **Fase 7 · decisão.** O seed de 10/2026 ganhou eSocial, DCTFWeb, FGTS Digital e remessa bancária **ACEITOS**, e 1 integração contábil com status `REJEITADO` (o ENUM do banco usa `REJEITADO`, não "REJEITADA").
- **Fase 7 · divergência com o plano.** O plano diz que "todas" as integrações recusam com 409 se já houver envio ACEITO; mas o caso de uso "Importar ponto eletrônico" manda que
  registros duplicados não gerem eventos duplicados (e o analista precisa poder reimportar, por exemplo, um CSV corrigido). Segui o caso de uso: o **ponto é idempotente** (chave
  colaborador + competência + rubrica + data) e não dá 409; as outras seis integrações dão 409.
- **Fase 7 · decisão.** Eventos importados do ponto entram como `origem='PONTO'` e `PENDENTE`. A importação grava log com `id_competencia` (a validação usa isso para exigir recálculo); uma importação
  que **falha** (simulada) grava log com outra funcionalidade ("... (falha)") e **não** exige recálculo.
- **Fase 7 · decisão.** O certificado vigente é o último cadastrado da empresa (id mais alto); os anteriores ficam como "Substituído". Como o arquivo é mockado, "senha incorreta" não pode ser
  verificada: o sistema exige extensão `.pfx`/`.p12`, tamanho e validade, e a senha mínima de 4 caracteres. Remessa: layout de largura fixa documentado em `remessa.py` (cabeçalho, detalhe, trailer).
- **Fase 7 · decisão.** Interromper a integração contábil por rubrica sem conta **não** grava linha em `integracao`; a tentativa fica só no log de auditoria. Falha simulada de eSocial/DCTFWeb/FGTS
  grava `REJEITADO`; das demais, `FALHA`. A caixa "simular falha" da interface existe só para a demonstração.
- **Fase 8.** Critério verificado: 6 testes do `auditoria_service` + a **guarda estática da RN7** (`common/tests/test_rn7_cobertura.py`: lê o código de todos os routers e falha se algum endpoint
  POST/PUT/PATCH/DELETE não gravar log; as únicas exceções são `login` e `simular`, por regra) + o teste de imutabilidade (UPDATE e DELETE direto em `log_auditoria` falham pelos triggers; a API não tem rota de escrita).
  O log mostra antes e depois (JSON e lista "campo: antes → depois"), com período, usuário e funcionalidade, e a mensagem informativa quando não há registros.
- **Fase 8 · decisão.** O histórico cadastral do colaborador é a consulta do log filtrada por `id_colaborador` nas funcionalidades cadastrais (colaborador, admissão/demissão, dependente, pensão, benefício,
  afastamento, estabilidade), sem os registros de "Consultou ..." (leitura não é alteração). O "Exportar histórico" do protótipo ficou de fora (não está nos casos de uso).
- **Fase 8 · decisão.** Diferença só de formato numérico (`5000.00` × `5000`) não é tratada como alteração no antes → depois.
- **Fase 9.** Revisão visual feita contra os 16 prints (dashboard, competência, cálculo com memória, colaboradores e abas, portal, atestados, férias, holerites, meus dados) nas capturas do
  Chromium. Acabamentos: tela 404, estados vazios e de carregamento em todas as listas, mensagens de erro por campo e em toast, botões bloqueados pela regra com tooltip (competência fechada,
  duplicidade, certificado), mensagem amigável quando o MySQL não responde, `iniciar_frontend.ps1` que recria o `node_modules` se ele veio do Linux, README final com portas, credenciais e o roteiro.

## Divergências entre o plano e os casos de uso (resumo)

1. **Ponto eletrônico não dá 409 de duplicidade** (o plano diz "todas as integrações"): segui o caso de uso, que exige idempotência por (colaborador, competência, rubrica, data). Ver Fase 7.
2. **Detecção de "recalcular"** compara ids de log (e não horários): mesmo efeito, mais exato. Ver Fase 4.
3. **Itens do protótipo omitidos** por estarem na lista da seção 3.11: OCR, comparativo de competências, painel de pendências e alerta de férias vencendo, importação em lote por planilha,
   "Exportar histórico/cadastros/resumo", "Falar com o RH", política de férias, comprovante de endereço, gestor (aprovação) e alteração de dados/VT pelo portal.

## O que não foi possível validar no ambiente de desenvolvimento

- Os scripts `.ps1` foram escritos para o Windows e passaram na checagem de **sintaxe** do PowerShell, mas o desenvolvimento rodou em WSL/Linux: o equivalente em Python/bash foi o que se executou de verdade
  (banco, seed, serviços, front-end e roteiro). Vale rodar `criar_banco.ps1`, `iniciar_backend.ps1` e `iniciar_frontend.ps1` uma vez no Windows.
- O `frontend/node_modules` do ambiente de desenvolvimento foi instalado no Linux (WSL) e **continua na pasta**; o `iniciar_frontend.ps1` detecta isso (falta de `.bin\vite.cmd`), apaga e reinstala para o Windows. O ambiente virtual do Python ficou fora do repositório (`~/folha-venv`); no Windows o `.venv` é criado pelos scripts.
- `backend/storage/` guarda também arquivos deixados pelos testes (atestados, certificados e remessas de teste): estão no `.gitignore` e podem ser apagados à vontade; o seed recria os de exemplo.

## Resultado da verificação final (2026-11-21)

- `pytest`: **153 testes passam** (22 do common, 12 auth, 10 cadastro, 41 folha, 24 portal, 21 documentos, 13 integrações, 6 auditoria + guarda RN7 e seed). `npm run build` passa sem erro de tipo. `npm test` (vitest): 9 testes.
- Roteiro 3.10 (`backend/scripts/roteiro_verificacao.py`): **21 de 21 passos OK** (3 do Administrador, 14 do Analista, 4 do Colaborador). Os passos de integração (transmitir, duplicidade, falha simulada e reenvio,
  contábil, remessa) também foram conferidos clicando na interface, no Chromium.
- Ao final o banco `folha_pagamento` de desenvolvimento foi **recriado e semeado de novo** (estado limpo para a demonstração).
- Nada foi commitado e nenhuma branch foi criada: tudo está na `main` como arquivos novos em `sistema/`.

## Correções após o teste manual no Chrome (2026-11-28)

Teste manual dos 3 perfis no Chrome, com gravação de tela (relatório e GIFs com o autor). Corrigido:

- **Exportar relatório "Resumo da folha" dava 500 em XLSX, CSV e PDF**, e a tela mostrava "—" no lugar do nome de 7 indicadores. O `_tipo` de cada linha (dinheiro/inteiro) era aplicado
  também à coluna de texto "Indicador". Agora vale só para as colunas numéricas (`_tipo_celula` em `documentos_service/relatorios.py` e `Relatorios.tsx`).
- **"Totais por cargo/departamento" quebraria em XLSX**: o Excel não aceita `/` no nome da aba. Achado pelo teste novo que exporta os 5 relatórios nos 4 formatos (20 casos).
- **Admin entrava em "Meus dados" depois do login**: a tela de login voltava para a rota guardada em `state.de`, mesmo sendo de outra área (portal). Agora só volta se a rota é da
  área do perfil (`destinoAposLogin`, com teste no vitest).
- Texto do aviso do Motor de Cálculo: "sem inconsistências de cálculo", com indicação para conferir em "Validar & Fechar" (as impeditivas da validação são outra lista).

Conferido e mantido (não é bug): REVISAR entra no cálculo (plano, 3.5); o alerta de estabilidade aparece ao clicar em "Registrar demissão"; o contábil interrompido não grava
integração (plano: "sem gravar ACEITO"; fica no log); o contador de inconsistências soma os eventos pendentes; a mensagem de férias vencidas do Bruno vem do seed, que não tem férias passadas dele.

## Verificação no Windows e correções dos scripts (2026-11-28)

Rodado de verdade no PowerShell 5.1 do Windows (a partir do WSL), contra o MySQL do WSL:

- **Python 3.12 não é obrigatório.** A máquina do autor tem 3.11, 3.13 e 3.14 e o script exigia `py -3.12`, então falharia logo no início. Agora tenta 3.12, depois 3.13, e por fim o `py -3`.
  Com o 3.13.3: dependências instaladas e **174 testes do back-end passando** no Windows.
- **`.env` copiado à mão ficava sem `FERNET_KEY`**, e o seed quebrava ao criptografar a senha do certificado. O `Garantir-Env` agora gera as chaves vazias ou com o valor de exemplo,
  e grava o arquivo em **UTF-8 sem BOM** (o `Set-Content` do PowerShell 5.1 gravaria em ANSI e o `python-dotenv` lê em UTF-8).
- Os `.ps1` ganharam **BOM UTF-8**: sem ele o PowerShell 5.1 lê o arquivo como ANSI e as mensagens saem com acento quebrado.
- `iniciar_backend.ps1` (7 serviços com `/saude` ok e login) e `parar_tudo.ps1` (portas liberadas) conferidos. `iniciar_frontend.ps1` não foi executado no Windows (apagaria o `node_modules` do WSL em uso).
- Novo documento na raiz: `DECISOES_E_COMO_RODAR.md` (como rodar no Windows + decisões do projeto).
