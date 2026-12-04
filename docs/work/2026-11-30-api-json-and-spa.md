# API JSON e SPA (20B, Etapa 10B)

- Status: `DONE` (publicada com CI verde); `APPROVED` na chamada 11
- Branch: `agent/saas-mvp`
- Base: `db84ca0830d7f540e97f84a8320666f911e2ead4` (20A publicado com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: `c01f58b307bd27dadcb65d9f2c5b7cf3cca65794` (chamada 11)

## Objetivo e autorizacao

Implementar a Etapa 10B: endpoints JSON para perfil e vaga colada e um dashboard
React, TypeScript e Vite servido pelo FastAPI na mesma origem.

- 2026-11-30 (Missao 20): lote autorizado pelo Product Owner (secao 14), em
  ordem 20A, 20B, 20C, 20D, 20E e 20F, ate 4 chamadas por incremento e 24 no
  total, push e CI autorizados para cada incremento aprovado, termino no gate
  humano da 10E; sem merge, deploy, cobranca, infraestrutura, IA externa com
  dados pessoais nem envio real de candidaturas. Este incremento (20B) tem ate
  4 chamadas.
- 2026-11-30 (Missao 20, continuidade): o Product Owner autorizou uma chamada
  adicional (20B ate 5 chamadas; lote ate 25), esforco `medium`, timeout 600 s,
  restrita ao delta a partir de `98e9c913425bdd0ae2a1e77f86fec3e253960dc9` e a
  resolucao de F20B-008, com confirmacao previa do tratamento de falhas HTTP,
  de rede, interrupcoes e timeout, resultado desconhecido, preservacao dos
  dados digitados e recuperacao sem duplicacao; apos `APPROVED`, publicar e
  seguir para 20C a 20F sem nova autorizacao entre incrementos concluidos;
  limitacoes do dashboard registradas no backlog da 10B no `ROADMAP.md`, sem
  ampliar o escopo da 20B.
- 2026-11-30 (Missao 20, continuidade): o Product Owner autorizou a chamada 6
  (20B ate 6 chamadas; lote ate 26), esforco `medium`, timeout 600 s, base
  `38bd3de5655b1e8266c4e2d11076926a98e22605`, dirigida a F20B-012, ao delta
  comportamental e as garantias de recuperacao, com confirmacao previa de que
  toda comunicacao passa por `send()`, de que o timeout cobre requisicao e
  corpo, do tratamento do carregamento inicial e de que 5xx, falhas apos commit
  e respostas incompletas nao sao tratados como resultado conhecido.
- 2026-11-30 (Missao 20, resolucao estrutural): o Product Owner autorizou a
  chamada 7 (20B ate 7 chamadas; lote ate 27), esforco `medium`, timeout 600 s,
  base `ad9ab88dfa7daf57019f7a3ea0ebde67bec993ac`, exigindo a investigacao da
  classe inteira de defeitos do contrato HTTP (secao 12) com matriz entre
  operacoes e classes de resposta antes da revisao; se a revisao encontrar de
  novo um defeito estrutural da mesma classe, interromper com analise
  arquitetural em vez de outra correcao pontual.
- 2026-11-30 (Missao 20B, simplificacao dos contratos): o Product Owner aprovou
  a alternativa A, a ADR e as dependencias de desenvolvimento necessarias, com
  FastAPI/Pydantic como fonte unica, tipos e validadores gerados, remocao dos
  contratos manuais, geracao deterministica verificada no CI e testes
  independentes de fidelidade; tres chamadas adicionais (plano e ADR,
  candidato, delta se necessario), 20B ate 10 chamadas e lote ate 30; apos
  `APPROVED`, publicar e seguir para 20C a 20F.
- 2026-12-01 (Missao 20B): apos a falha da chamada 9 por limite de uso do
  Codex, o Product Owner autorizou repetir a revisao do candidato (esforco
  `high`) depois de restabelecido o limite, sem chamada adicional para delta.
  O candidato revisado inclui o registro desta autorizacao (somente
  documentacao apos `9f4706a8cdb6d271b3f435434a2064a720826d0c`).
- 2026-12-02 (Missao 20B, reprodutibilidade dos ambientes): apos o CI vermelho
  da publicacao, o Product Owner autorizou a alteracao pontual de
  `.github/workflows/quality.yml` para eliminar a divergencia entre as
  dependencias de producao e as dos testes, com `deploy/requirements.lock` como
  fonte unica, e uma chamada adicional (esforco `high`, restrita a correcao, a
  preservacao dos gates e a documentacao relacionada); 20B ate 11 chamadas e
  lote ate 31. Nao autoriza outras alteracoes no sistema de engenharia.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-11-30-api-json-and-spa.md);
[plano dos contratos gerados](../superpowers/plans/2026-11-30-api-contract-generation.md)
e [ADR-0024](../adr/0024-generated-api-contracts.md).

## Implementacao

- `src/job_hunter/api/request_limits.py`: middleware ASGI que recusa com `413`
  um `Content-Length` acima de 2 MiB sem ler o corpo, recusa com `400` um
  `Content-Length` invalido e interrompe com `413` a leitura de corpo sem
  tamanho ou chunked ao cruzar o limite, antes do parse (F20B-001). Aplicado a
  todas as rotas, um superconjunto das rotas de importacao do plano; os demais
  corpos JSON sao pequenos.
- `src/job_hunter/api/payloads.py`: comandos de perfil (`MANUAL_ENTRY`, nome do
  usuario existente prevalece, F20B-002) e de vaga colada (chave
  `pasted-<sha256>` do JSON canonico de usuario, URL e conteudo validado,
  F20B-003).
- `src/job_hunter/api/app.py`: `GET` e `PUT /api/v1/profile` (`404` para
  `ProfileNotFoundError` e `IncompleteProfileError`),
  `POST /api/v1/opportunities/manual`, middleware de limite e assets em
  `static/assets`.
- `frontend/`: SPA React 19, TypeScript 5.9 e Vite 7 com versoes exatas e
  `package-lock.json`, e Vitest 5 somente para testes; telas de acesso (token local em memoria ou login OIDC),
  perfil e preferencias, importar vaga (com avaliacao imediata quando ha
  perfil), lista com filtros, paginacao e estados de carregamento, erro e
  vazio, e detalhe com aderencia ("nao e probabilidade de entrevista"),
  recomendacao, revisao humana, pontos fortes, competencias transferiveis,
  lacunas, riscos, regras aplicadas com evidencias, decisao pessoal e
  candidatura manual.
- `src/job_hunter/api/static/`: bundle versionado (`index.html`,
  `assets/app.js`, `assets/app.css`), sem script ou estilo inline; o
  JavaScript legado foi removido.
- Contratos gerados (ADR-0024, depois da chamada 8):
  - fonte unica: modelos Pydantic das rotas; `DomainModel` e `ApiModel` com
    `json_schema_serialization_defaults_required`, entao o esquema de saida
    exige todos os campos e proibe propriedades adicionais; ids de operacao
    pelo nome da funcao da rota; `auth/config` com o modelo fechado
    `AuthenticationConfigurationResponse`;
  - `job-hunter export-openapi` (`src/job_hunter/api/openapi_export.py`) grava
    `frontend/openapi.json` com engine que recusa qualquer conexao;
  - `npm run generate` (`frontend/scripts/generate-contracts.mjs`, devDependencies
    exatas `openapi-typescript` 7.13.0 e `ajv` 8.20.0) gera
    `frontend/src/generated/`: tipos, validadores Ajv standalone das 10
    respostas JSON (helpers embutidos, sem `import` nem `require`, formatos
    `uuid`, `date-time` e `uri` registrados e demais rejeitados) e metodo,
    caminho e status de sucesso das 11 operacoes da SPA;
  - `frontend/src/contracts.ts` e os tipos manuais de API foram removidos;
    `types.ts` so reexporta aliases dos tipos gerados; o cliente usa metodo,
    caminho, status e validador gerados; tipos de requisicao gerados expuseram
    payloads incompletos nos testes, corrigidos;
  - bundle: 265 KB (80 KB gzip) passou a 411 KB (98 KB gzip) pelos validadores.
- Contrato HTTP (classe inteira investigada antes da chamada 7, secao 12):
  - transporte unico: `exchange()` em `frontend/src/api.ts` e o unico `fetch`
    dos fontes e do bundle (`grep`); `ApiClient` e `authMode()` o usam; os
    demais pontos sao navegacao (`/auth/login`, URL externa da vaga, ancora);
  - contrato de cada operacao gerado do OpenAPI (status de sucesso unico, 200
    ou 204 somente no logout, e validador completo do corpo); o sucesso so e
    reconhecido quando status e corpo satisfazem o contrato;
  - recusas definitivas: somente os status que a API emite e que nao gravam
    nada, `REFUSAL_STATUSES` = 400, 401, 403, 404, 409, 413 e 422, lancados antes
    do `commit()` da Unit of Work, pelos middlewares ou por um commit que falhou
    com rollback (integridade e serializacao, mapeados em
    `infrastructure/database/errors.py`); qualquer outro status a uma mutacao
    (5xx, inclusive 502 e 504 de intermediarios e perda de conexao no commit
    mapeada para 503, ou status que a API nao emite, como 408 e 429) deixa o
    resultado desconhecido;
  - sem resposta que satisfaca o contrato (JSON invalido, estrutura
    incompativel, corpo vazio, status de sucesso inesperado, redirect, timeout
    de 30 s antes da resposta ou na leitura do corpo, conexao recusada ou
    interrompida): `TransportError`, com resultado desconhecido para mutacoes;
  - identidade na repeticao: avaliacao, decisao e candidatura mantem o mesmo
    `request_id` (chave por operacao e payload) somente enquanto o resultado for
    desconhecido, e o backend devolve o primeiro resultado
    (`test_request_retry_is_idempotent_and_new_request_appends`,
    `test_concurrent_retry_creates_one_evaluation`,
    `test_concurrent_decision_retry_creates_one_change`,
    `test_manual_applications_are_idempotent_per_source_channel`); perfil e vaga
    colada enviam o mesmo corpo e sao idempotentes pelo conteudo
    (`test_combined_profile_import_is_idempotent`,
    `test_profile_and_pasted_job_flow_is_idempotent_and_private`); o logout
    exige o principal autenticado (`_current_principal` em
    `src/job_hunter/api/app.py`), entao repeti-lo apos a revogacao resulta em
    401, tratado como sessao encerrada;
  - matriz em `frontend/src/api.test.ts`: 11 operacoes x 25 classes de resposta
    (conteudo valido, JSON invalido, estrutura incompativel, array no lugar de
    objeto, corpo vazio, 201 e 204 ou 200 inesperados, cada status de recusa,
    401, 500, 502, 503, 504, 408, 429, timeout antes da resposta e na leitura do
    corpo, conexao recusada e interrompida no corpo, redirect), cada caso
    verificando tambem `redirect: "error"` e o sinal de timeout; e matriz de
    repeticao das 5 mutacoes com identidade x 25 classes, verificando que o
    `request_id` sobrevive somente a resultado desconhecido;
  - dados digitados: formularios de perfil e vaga e a observacao da candidatura
    so sao limpos apos sucesso (E2E com perda da resposta apos commit);
    importacao com avaliacao falha e resultado parcial explicito (F20B-008).
- `frontend/src/flows.ts` e `frontend/src/profileDraft.ts`: decisoes de logout,
  importacao com avaliacao, erro do callback OIDC e mapeamento do perfil, sem
  React, testadas por Vitest (F20B-006 a F20B-010).
- CI: job `frontend` com Node 24 (`npm ci`, `npm run generate` com diff vazio
  em `src/generated`, `npm run typecheck`, `npm test`, `npm run build` com diff
  vazio do bundle e `npm run check:generated`); o `pytest` do job Python inclui
  o teste do OpenAPI atualizado; `.dockerignore` exclui `frontend`, entao a
  imagem nao contem Node nem fontes da SPA.
- `README`: dashboard, build do frontend e verificacao no CI.

## Gates

- `ruff check src tests`, `ruff format --check src tests`: sem ocorrencias.
- `mypy src tests`: sem erros em 224 arquivos.
- `pytest` com PostgreSQL local obrigatorio: 702 passados, 3 ignorados (testes
  reais do sandbox Codex, opt-in).
- `tests/unit/api/test_openapi_contract.py`: OpenAPI versionado igual ao
  exportado; engine de exportacao recusa conexao; exportacao em subprocesso sem
  variaveis `JOB_HUNTER_` com bytes identicos em duas execucoes e iguais ao
  versionado; todo modelo de resposta alcancavel tem propriedades iguais aos
  campos Pydantic, todos obrigatorios, sem propriedades adicionais, e enums com
  os membros dos `Enum` Python; `auth/config` fechado.
- Novos testes: `tests/unit/api/test_request_limits.py` (limite exato aceito,
  limite+1 recusado por tamanho declarado e chunked, JSON e TOML, handler nao
  alcancado), `tests/unit/api/test_payloads.py` (identidade canonica, mudanca de
  URL, conteudo ou usuario, nome de exibicao) e
  `tests/integration/postgresql/test_api_json_endpoints.py` (fluxo JSON
  idempotente e isolado entre dois usuarios, `user_id` no corpo recusado,
  sessao OIDC com Origin e CSRF, limites nas rotas reais, SPA e CSP).
- `npm run typecheck`: sem erros; `npm test`: 443 testes em 5 arquivos
  (`api.test.ts` com as matrizes do contrato sobre as operacoes geradas,
  `contract.test.ts` com mutacoes dirigidas pelo esquema em todo caminho de
  cada amostra, `scripts/generate-contracts.test.mjs`, `flows.test.ts`,
  `profileDraft.test.ts`); amostras completas em `src/testing/samples.ts`,
  tipadas pelos esquemas gerados.
- Sequencia do job `frontend` a partir de `npm ci` limpo: contratos gerados e
  bundle identicos aos versionados; `check:generated`: 10 validadores importados
  sem `node_modules`, bundle sem `eval` e `new Function`.
- Divergencia demonstrada em worktree descartavel, acrescentando
  `duplicate_of` a `JobImportResponse`: o teste do OpenAPI falhou; o gerador
  alterou `api-types.ts` e `validators.js` (o passo do CI falharia); o `tsc`
  acusou 7 erros, inclusive a amostra sem o campo, e o teste de fidelidade
  rejeitou a amostra antiga.

## Validacao ponta a ponta

Navegador Chrome headless local via `playwright-core` fora do repositorio,
servidor `job-hunter serve` em loopback e banco descartavel
`job_hunter_e2e_20b` (migrations aplicadas, removido ao final), somente dados
ficticios. Fluxo: token invalido recusado, token valido, perfil vazio, perfil
salvo (v1) e repeticao sem nova versao, duas vagas coladas e avaliadas (77
`recommended`; 43 `review_required` para outra stack com ingles avancado),
decisao "Tenho interesse", candidatura manual registrada, filtro sem
resultados, filtro por decisao, foco do primeiro Tab no link de salto e layout
em 390 px. Na chamada 3 a validacao foi repetida em banco novo, acrescentando:
regiao preservada apos recarregar e salvar sem nova versao; avaliacao com
resposta 503 simulada informando resultado parcial e repetida com sucesso por
"Avaliar agora"; candidatura com resposta 503 simulada mantendo a observacao
digitada. Na chamada 5, nova repeticao em banco novo acrescentou queda de rede
real (`abort`) na reavaliacao: mensagem de resultado desconhecido, retry com o
mesmo `request_id` e reavaliacao seguinte com `request_id` novo; o banco ficou
com 5 avaliacoes e 5 `request_id` distintos. Antes da chamada 6, nova
repeticao acrescentou 504 de intermediario simulado na decisao: mensagem de
resultado desconhecido e retry com o mesmo `request_id`; o banco ficou com uma
mudanca de decisao, uma candidatura e 5 avaliacoes com 5 `request_id`
distintos. Antes da chamada 7, o roteiro passou a simular perda da resposta
apos o commit (a requisicao chega ao servidor real e o cliente recebe 504) ao
salvar o perfil, colar uma vaga, decidir e registrar candidatura: os campos
digitados foram preservados, cada retry devolveu o primeiro resultado e o banco
ficou com 1 versao de curriculo, 1 de preferencias, 4 publicacoes, 4
observacoes, 1 mudanca de decisao, 1 candidatura e 6 avaliacoes com 6
`request_id` distintos. Depois dos contratos gerados (chamada 9), o roteiro foi
recriado fora do repositorio (o scratch anterior foi apagado no reinicio da
maquina) com os mesmos cenarios e repetido em banco novo: todas as respostas
reais passaram pelos validadores gerados e o banco ficou com 1 versao de
curriculo, 1 de preferencias, 4 publicacoes, 4 observacoes, 1 mudanca de
decisao, 1 candidatura e 6 avaliacoes com 6 `request_id` distintos. Nenhum
erro de JavaScript; os registros de console foram as respostas
HTTP esperadas (401 do token invalido, 404 antes do perfil, 503 simulados). Onze
screenshots locais, fora do repositorio; banco removido ao final.

A validacao revelou um defeito de acessibilidade: um `select` dentro do
`label` recebia como nome acessivel o rotulo seguido de todas as opcoes.
Corrigido com associacao explicita (`components/Field.tsx`, `htmlFor`).

## Limitacoes

- O formulario nao edita formacao, criterios obrigatorios, preferidos e de
  exclusao nem a pretensao salarial; esses valores sao preservados como
  carregados.
- O detalhe mostra a avaliacao vigente; o historico de avaliacoes continua
  disponivel no banco, nao na SPA.
- O fluxo OIDC no navegador foi validado pelos testes de API com sessao, nao
  com um IdP real (9C3b continua dependente do Product Owner).
- Competencia apenas estudada ainda aparece como ponto forte (F19A-001),
  observado na validacao; calibracao em 20D.
- Formatos `uuid`, `date-time` e `uri` sao validados como string no frontend
  (ADR-0024).

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Parecer |
|---|---|---|---|
| 1 (plano) | `db84ca0830d7f540e97f84a8320666f911e2ead4..b107b549d1bde0d60e2c85a9ba273c19e37e0e11` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: F20B-001 a F20B-004 `IMPORTANT`, F20B-005 `MINOR`; 367 s; 143.942 tokens; 14 comandos; resposta revalidada |
| 2 (plano, delta) | `b107b549d1bde0d60e2c85a9ba273c19e37e0e11..e3c4b2e57f2af4fe38d0e5275c4d2c1430566fd8` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `APPROVED`: F20B-001 a F20B-005 resolvidos no plano; 138 s; 66.431 tokens; 11 comandos; resposta revalidada |
| 3 (candidato) | `e3c4b2e57f2af4fe38d0e5275c4d2c1430566fd8..2a4cc21d1856164d3c8953e79274db5258a7af22` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: contratos do backend confirmados; F20B-006 a F20B-008 `IMPORTANT`, F20B-009 a F20B-011 `MINOR`; 355 s; 138.228 tokens; 61 comandos; resposta revalidada |
| 4 (delta) | `2a4cc21d1856164d3c8953e79274db5258a7af22..98e9c913425bdd0ae2a1e77f86fec3e253960dc9` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: F20B-006, F20B-007 e F20B-009 a F20B-011 resolvidos; F20B-008 parcial (falha de rede na avaliacao); 117 s; 85.689 tokens; 8 comandos; resposta revalidada |
| 5 (delta, autorizada) | `98e9c913425bdd0ae2a1e77f86fec3e253960dc9..38bd3de5655b1e8266c4e2d11076926a98e22605` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: F20B-008 resolvido; F20B-012 `IMPORTANT`; 124 s; 84.658 tokens; 8 comandos; resposta revalidada; ledger `ledger-missao-20b-c5` com `prior_calls` 4 |
| 6 (delta, autorizada) | `38bd3de5655b1e8266c4e2d11076926a98e22605..ad9ab88dfa7daf57019f7a3ea0ebde67bec993ac` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: `send()` unico, timeout do corpo, bootstrap, 5xx e reuso de `request_id` confirmados; F20B-012 aberto para 204 inesperado; 114 s; 95.359 tokens; 8 comandos; resposta revalidada; ledger `ledger-missao-20b-c6` com `prior_calls` 5 |
| 7 (delta, autorizada) | `ad9ab88dfa7daf57019f7a3ea0ebde67bec993ac..9127dacc228804e3ef21cf2cc1d23a156d2703d1` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: transporte unico, timeout, recusas e retencao de `request_id` coerentes; F20B-012 reaberto por validadores parciais; 117 s; 91.814 tokens; 10 comandos; resposta revalidada; ledger `ledger-missao-20b-c7` com `prior_calls` 6 |
| 8 (plano e ADR-0024) | `9127dacc228804e3ef21cf2cc1d23a156d2703d1..a6e31199003531d5fb57ba95204a3de546b5cc2b` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: alternativa A e separacao das responsabilidades adequadas; F20B-012 (contrato fechado de `auth/config`), F20B-013 e F20B-014 `IMPORTANT`; 324 s; 107.595 tokens; 16 comandos; resposta revalidada; ledger `ledger-missao-20b-c8` com `prior_calls` 7 |
| 9 (candidato e delta do plano) | `a6e31199003531d5fb57ba95204a3de546b5cc2b..9f4706a8cdb6d271b3f435434a2064a720826d0c` | `gpt-5.6-sol`, `high` | status `PROCESS_FAILED`, sem parecer: `codex exited with code 1` por limite de uso da conta ("try again at 10:40 PM"); 33 s; 32.473 tokens; ledger `ledger-missao-20b-c8` |
| 10 (repeticao autorizada da 9) | `a6e31199003531d5fb57ba95204a3de546b5cc2b..4fdd6cb3470656752cfa1917456d7a694568b3a2` | `gpt-5.6-sol`, `high` | `APPROVED`, sem findings; F20B-012 a F20B-014 resolvidos pela arquitetura (schemas de saida fechados, contratos e validadores gerados, transporte unico, exportacao sem banco, gates de artefatos no CI); limitacoes declaradas: sandbox sem Node, Pytest, Ruff ou MyPy para reexecutar os gates e E2E fora do clone; 362 s; 120.647 tokens; ledger `ledger-missao-20b-c10` |
| 11 (correcao da reprodutibilidade do CI) | `4fdd6cb3470656752cfa1917456d7a694568b3a2..c01f58b307bd27dadcb65d9f2c5b7cf3cca65794` | `gpt-5.6-sol`, `high` | `APPROVED`, sem findings; lock como fonte unica na imagem, no CI e no desenvolvimento, sem atualizacao silenciosa de pins, gates preservados; limitacoes declaradas: clone sem Python 3.12, ferramentas, Node, Docker e rede para reexecutar os gates, e CI futuro nao presumido; 139 s; 67.623 tokens; ledger `ledger-missao-20b-c11` |

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| F20B-001 | `IMPORTANT` | Limite de corpo verificado so depois da materializacao e do parse | corrigido no plano: middleware ASGI antes do parse, `Content-Length` e chunked, testes no limite e limite+1 |
| F20B-002 | `IMPORTANT` | Nome de exibicao do corpo conflitaria com usuario OIDC; `IncompleteProfileError` nao mapeado; sem teste OIDC | corrigido no plano: nome do usuario existente prevalece, `404` para perfil incompleto, testes com sessao OIDC, Origin e CSRF |
| F20B-003 | `IMPORTANT` | Identidade e idempotencia da vaga colada indefinidas | corrigido no plano: chave pelo JSON canonico de usuario, URL e conteudo, com testes |
| F20B-004 | `IMPORTANT` | Handoff sem secao de gates | corrigido: secao "Gates" |
| F20B-005 | `MINOR` | Registro de 20A contava 10 findings validos; sao 8 identificadores | corrigido no registro de 20A |
| F20B-006 | `IMPORTANT` | Salvar perfil existente apagava `resume.location.region` | corrigido: campo Regiao e preservacao dos campos nao editados do curriculo; teste de ida e volta |
| F20B-007 | `IMPORTANT` | Logout OIDC limpava o estado mesmo com a sessao valida no servidor | corrigido: estado limpo somente com sucesso ou 401; demais falhas mantem a sessao e informam; testes 403, 503 e rede |
| F20B-008 | `IMPORTANT` | Falha da avaliacao imediata era descartada; na chamada 4, ainda descartada para falha de rede (`TypeError`) | corrigido em `dead27d33eda74236df0f07beb96b3e0293f260b` (apos a importacao confirmada so a sessao expirada propaga; HTTP e transporte viram resultado parcial) e completado no candidato da chamada 5 (timeout, `TransportError` com resultado desconhecido e `request_id` estavel da avaliacao); revisao na chamada 5 |
| F20B-009 | `MINOR` | Falha ao registrar candidatura apagava a observacao | corrigido: limpa somente apos sucesso; E2E com 503 |
| F20B-010 | `MINOR` | SPA ignorava `auth_error` do callback OIDC | corrigido: mensagem acessivel na tela de acesso e remocao da query; testes |
| F20B-011 | `MINOR` | Status `REVIEW` inexistente na secao 10 | corrigido: `READY_FOR_REVIEW` |
| F20B-013 | `IMPORTANT` | Plano nao comprovava validadores autocontidos nem definia formatos no Ajv estrito | corrigido no plano e na ADR: helpers embutidos por lista fechada, falha diante de `import` ou `require`, importacao sem `node_modules`, formatos `uuid`, `date-time` e `uri` registrados e demais rejeitados |
| F20B-014 | `IMPORTANT` | Plano nao provava exportacao sem banco | corrigido no plano e na ADR: engine de exportacao recusa conexao; teste em subprocesso sem variavel de banco com bytes identicos em duas execucoes |
| F20B-012 | `IMPORTANT` | `authMode()` chamava `fetch` sem timeout; o registro afirmava timeout em toda requisicao; na chamada 6, 204 vazio aceito como sucesso em qualquer mutacao; na chamada 7, validadores parciais (`nullable()` aceita `undefined`; itens aninhados validados apenas como objeto) aceitam respostas incompativeis como sucesso; na chamada 8, contrato de `auth/config` subespecificado no plano | resolvido pela arquitetura (alternativa A, ADR-0024): contratos gerados do FastAPI, modelo fechado de `auth/config`, remocao das copias manuais e testes de fidelidade; revisao na chamada 9 |

Causa de F20B-012: as garantias de falha foram enumeradas caso a caso
("toda requisicao" sem conferir todos os `fetch`; corpo vazio sem considerar o
204), em vez de derivadas de um contrato. A correcao e estrutural: um unico
transporte, um contrato declarado por operacao e uma matriz que cruza todas as
operacoes com todas as classes de resposta. Aprendizado aplicado aos proximos
incrementos: identificar contratos, invariantes e responsabilidades
transversais (transporte, falhas, idempotencia, limites) e a matriz de
validacao no plano, antes de implementar.

Causa estrutural de F20B-006 a F20B-010: a SPA nao tinha testes automatizados e
o E2E cobria somente o caminho feliz. Destino: testes Vitest das decisoes de
fluxo, executados no CI, e cenarios de falha no roteiro E2E.

## Consumo

| Chamada | Escopo | Esforco | Tokens | Duracao | Comandos | Findings validos |
|---|---|---|---|---|---|---|
| 1 | plano | `high` | 143.942 | 367 s | 14 | 5 (F20B-001 a F20B-005) |
| 2 | delta do plano | `medium` | 66.431 | 138 s | 11 | 0 |
| 3 | candidato | `high` | 138.228 | 355 s | 61 | 6 (F20B-006 a F20B-011) |
| 4 | delta | `medium` | 85.689 | 117 s | 8 | 0 novos; F20B-008 reaberto |
| 5 | delta autorizado | `medium` | 84.658 | 124 s | 8 | 1 (F20B-012) |
| 6 | delta autorizado | `medium` | 95.359 | 114 s | 8 | 0 novos; F20B-012 parcial |
| 7 | delta autorizado | `medium` | 91.814 | 117 s | 10 | 0 novos; F20B-012 reaberto |
| 8 | plano e ADR-0024 | `high` | 107.595 | 324 s | 16 | 2 (F20B-013, F20B-014) e F20B-012 no plano |
| 9 | candidato | `high` | 32.473 | 33 s | 8 | falha de processo (limite de uso) |
| 10 | candidato (repeticao) | `high` | 120.647 | 362 s | 21 | 0 (`APPROVED`) |
| 11 | correcao do CI | `high` | 67.623 | 139 s | 16 | 0 (`APPROVED`) |
| Total | 11 chamadas | | 1.034.459 | 2.190 s | 181 | 14 |

## Publicacao e CI

- Push de `agent/saas-mvp` em `4a2f4af420c3a3448dde529af79584606d10777b`
  (commit de evidencia sobre o candidato aprovado), confirmado por
  `git ls-remote` e `FETCH_HEAD`.
- CI Quality, execucao 46790140645: job `frontend` verde; job `test` vermelho,
  com 700 testes aprovados, 3 ignorados e 2 falhas, ambas em
  `tests/unit/api/test_openapi_contract.py`
  (`test_committed_openapi_matches_the_backend` e
  `test_export_runs_offline_and_is_deterministic`).
- Causa reproduzida localmente: o CI instala `pip install -e ".[dev]"`, que
  resolve as versoes mais recentes das faixas do `pyproject.toml` (FastAPI
  0.165.0, Pydantic 2.14.4, pydantic-core 2.50.5, Starlette 1.10.0), enquanto o
  ambiente local e a imagem instalam `deploy/requirements.lock` (FastAPI
  0.140.11, Pydantic 2.13.4, pydantic-core 2.46.4, Starlette 1.3.1). Com as
  versoes do CI o documento exportado perde as 4 ocorrencias de `pattern` dos
  decimais serializados como texto; o diff e identico ao do CI.
- Analise: o ADR-0024 trata o OpenAPI como funcao do codigo, mas ele tambem e
  funcao das versoes de FastAPI e Pydantic. O teste detectou corretamente a
  divergencia. A lacuna e anterior a 20B: o CI testa um conjunto de
  dependencias diferente do instalado na imagem. Sem impacto em producao, pois
  a imagem usa o lock e o artefato versionado corresponde a ele.
- Correcao proposta (autorizada em 2026-12-02): o job `test` instala
  `deploy/requirements.lock`, o pacote sem dependencias e as ferramentas de
  desenvolvimento, testando as mesmas versoes da imagem; o ADR-0024 registra
  que a exportacao depende do lock. Rejeitadas: normalizar o documento no
  teste (esconderia divergencias reais) e fixar versoes exatas no
  `pyproject.toml` (segunda fonte das versoes).

## Reprodutibilidade dos ambientes

Implementacao:

- `.github/workflows/quality.yml`, job `test`: `python -m pip install
  --requirement deploy/requirements.lock --editable ".[dev]"` seguido do passo
  `python -m pip check`. Uma unica resolucao recebe os pins exatos do lock, o
  projeto e as ferramentas de desenvolvimento; um conflito falha a instalacao
  em vez de atualizar um pin. Os demais passos do job e o job `frontend` nao
  mudam.
- Lock como arquivo de constraints: avaliado e nao adotado. Na mesma
  resolucao, `--requirement` ja impoe cada pin exato e instala todo o
  fechamento; `--constraint` nao acrescentaria garantia e deixaria de instalar
  entradas do lock nao alcancadas.
- `tests/unit/test_dependency_lock.py`: o fechamento de producao do
  `pyproject.toml` (dependencias sem extras, com os extras pedidos por elas,
  como `psycopg[binary]`) e exatamente o conjunto do lock, sem entrada ausente
  nem obsoleta; cada entrada do lock esta instalada na versao exata; toda linha
  do lock e um pin exato sem marcador, extra, URL ou hash. Roda no `pytest` do
  CI e localmente.
- Documentacao: ADR-0024 (decisao 8 e consequencia sobre atualizar o lock),
  README (instalacao local e descricao do CI) e `docs/DEPLOYMENT.md`.
- Nenhuma versao foi alterada; o `pyproject.toml`, o lock, o Dockerfile e os
  testes de OpenAPI nao mudam.

Validacao em ambiente limpo (Python 3.12.13, venvs novos fora do repositorio):

- Somente o lock: 39 pins instalados, `pip check` sem problemas.
- Procedimento corrigido: `pip check` sem problemas; as 39 versoes do lock
  instaladas exatamente e identicas as do ambiente somente com o lock; as
  ferramentas de desenvolvimento apenas acrescentam pacotes (PyYAML, iniconfig,
  librt, mypy, mypy_extensions, packaging, pathspec, pluggy, pytest, ruff,
  types-Authlib, types-PyYAML).
- Gates do job `test`: `ruff check`, `ruff format --check`, `sh -n` dos scripts,
  `mypy src tests` (225 arquivos), `pytest` com PostgreSQL (704 aprovados, 3
  ignorados opt-in; eram 702 mais os 2 novos), `alembic upgrade head` e
  `alembic check` em banco novo (sem operacoes pendentes).
- OpenAPI exportado no ambiente limpo identico byte a byte a
  `frontend/openapi.json`; `npm ci`, `npm run generate` sem diff em
  `src/generated`, `npm run typecheck`, `npm test` (443 aprovados),
  `npm run build` sem diff no bundle e `npm run check:generated` (10
  validadores sem dependencias, bundle sem `eval` ou `new Function`).
- Imagem: `docker build` do Dockerfile inalterado; usuario 10001 e import do
  pacote conferidos; `pip freeze` da imagem identico ao do ambiente somente com
  o lock, exceto pip e setuptools.

Deteccao comprovada (casos negativos):

- Ambiente do procedimento antigo (FastAPI 0.165.0, Pydantic 2.14.4): falham os
  2 testes de OpenAPI e os 2 novos (versoes divergentes; `opentelemetry-api`
  fora do lock).
- Requisito de desenvolvimento conflitante com um pin (`pydantic==2.14.4` com o
  lock): `ResolutionImpossible`.
- Faixa do `pyproject.toml` incompativel com o lock (`fastapi>=0.150`): a
  instalacao falha com conflito contra `fastapi==0.140.11`.
- Lock sem uma entrada do fechamento, com entrada obsoleta ou com versao
  diferente da instalada: o teste correspondente falha.

Limitacao: as ferramentas de desenvolvimento continuam sem versao fixa, como
antes; nao afetam o OpenAPI nem as versoes de producao.

## Proxima acao

Concluida. Push de `ac9dc6db879ece6c97461068a49c7c538a9a30c4` confirmado por
`git ls-remote` e `FETCH_HEAD`; CI Quality 46809778939 verde nos jobs `test` e
`frontend`. Segue a 20C.

## Analise arquitetural do contrato HTTP

- Causa: o esquema da API tem tres copias mantidas a mao: os modelos Pydantic
  das respostas (fonte real, 11 rotas com `response_model`), os tipos de
  `frontend/src/types.ts` (29 tipos) e os validadores de
  `frontend/src/contracts.ts`. Cada rodada corrigiu uma parte da terceira
  copia; a proxima divergencia e estrutural, nao acidental.
- Alternativa A (recomendada): fonte unica nos modelos Pydantic. Um comando
  exporta o JSON Schema das respostas e gera, no build do frontend, os tipos e
  validadores completos, versionados e conferidos no CI como o bundle. Elimina
  a copia manual; exige dependencias de desenvolvimento para gerar tipos e
  validadores (escolha por licenca e tamanho) e ADR curta.
- Alternativa B: validadores manuais completos, como pedido no finding.
  Sem dependencias, mas mantem tres copias e repete a classe na proxima
  mudanca de esquema.
- Alternativa C: redefinir a garantia. SPA e API saem no mesmo artefato e na
  mesma origem, com `no-store`, entao divergencia de esquema em producao exige
  versoes misturadas. O contrato verificaria status, JSON objeto e o
  identificador que confirma cada resultado (ids e revisao), e o registro
  deixaria de afirmar validacao estrutural completa. Menor custo, garantia
  menor.
