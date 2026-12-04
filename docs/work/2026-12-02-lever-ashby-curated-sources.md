# Lever, Ashby e lista curada de fontes (20F, Etapa 10D)

- Status: `DONE` (publicada com CI verde); `APPROVED` na chamada 7
- Branch: `agent/saas-mvp`
- Base: `925723a72141357bf8b1e964687b07a20c21ccf1` (20E publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: `5dc46683fe1baef546e184eacec0b9df46ef2fef` (chamada 7)

## Objetivo e autorizacao

Implementar a Etapa 10D: conectores Lever e Ashby e lista curada e revisada de
fontes por empresa, com testes de contrato para todos os conectores e
preservacao de todas as publicacoes quando representarem a mesma oportunidade
(ADR-0028).

- 2026-11-30 (Missao 20): lote autorizado pelo Product Owner (secao 14), com a
  20F "Lever, Ashby e registro curado (10D)", ate 4 chamadas; push e CI
  autorizados apos `APPROVED`; o lote termina no gate humano da 10E.
- 2026-12-02: limite total do lote em 37 chamadas (ampliacoes da 20B, 20C, 20D
  e 20E); a 20F mantem 4.
- 2026-12-02: apos a falha da chamada 2 por limite de uso do Codex, o Product
  Owner autorizou repeti-la depois das 16:50 com o mesmo escopo ("Repetir apos
  16:50, +1"): 20F ate 5 chamadas e lote ate 38.
- 2026-12-02: apos a analise da chamada 3 (F20F-003 e F20F-004 reabertos), o
  Product Owner escolheu "A: fechar o lock, +1": toda escrita de publicacao
  compartilhada bloqueia as chaves antiga e nova em ordem fixa, teste
  concorrente no PostgreSQL e envelope separado da lista curada; 20F ate 6
  chamadas e lote ate 39.
- 2026-12-02: apos a analise da chamada 6 (F20F-008 reaberto), o Product
  Owner escolheu "A: prazo no worker, +1": o worker limita a coleta de qualquer
  conector ao tempo restante do lease reivindicado e falha na hora, com erro
  retryable, se o tempo acabou; teste no nivel do worker; 20F ate 7 chamadas
  e lote ate 40.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-12-02-lever-ashby-curated-sources.md);
[ADR-0028](../adr/0028-lever-ashby-curated-sources.md). Os campos usados foram
conferidos na documentacao oficial publica da Lever
(`github.com/lever/postings-api`) e da Ashby
(`developers.ashbyhq.com/docs/public-job-posting-api`) em 2026-12-02.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 7 (delta de F20F-008) | `a28e8beb244a129fb8ca53852eba15bf4c73c360..5dc46683fe1baef546e184eacec0b9df46ef2fef` | `gpt-5.6-sol`, `high` | `APPROVED`: corte derivado do lease reivindicado, sem coleta apos o corte e sem registrar requisicao remota, todos os conectores limitados ao orcamento restante, timeout retryable, mutante do prazo relativo detectado; documentacao e autorizacao coerentes; limitacao declarada: testes nao reexecutados no sandbox; 177 s; 76.787 tokens; ledger `ledger-missao-20f-c7` |
| 6 (delta de F20F-006 a F20F-008) | `b6881734f4019ac4bd9acee94edab3fb0b05b8ac..a28e8beb244a129fb8ca53852eba15bf4c73c360` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: F20F-006 e F20F-007 resolvidos; F20F-008 reaberto (`IMPORTANT`): o prazo da paginacao comeca em `collect()`, nao no lease reivindicado no claim; limitacao declarada: gates nao reexecutados no sandbox; 158 s; 65.760 tokens; ledger `ledger-missao-20f-c5` |
| 5 (candidato) | `a1b8e280477c010568dad0a58114f6ef2efcd0e0..b6881734f4019ac4bd9acee94edab3fb0b05b8ac` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: matching, API, OpenAPI e frontend inalterados; F20F-006, F20F-007 e F20F-008 (`IMPORTANT`); limitacao declarada: sem Python 3.12, PostgreSQL nem `node_modules` no sandbox; 333 s; 144.335 tokens; ledger `ledger-missao-20f-c5` |
| 4 (delta de F20F-003 e F20F-004) | `ea9723cd73bc5b9d2275c7b6fd712043c26347d9..a1b8e280477c010568dad0a58114f6ef2efcd0e0` | `gpt-5.6-sol`, `high` | `APPROVED`: protocolo unico e ordenado em todas as escritas compartilhadas, `duplicate_key` restrita aos caminhos e escopo corretos, testes concorrentes previstos; envelope com tabelas brutas e validacao por entrada; autorizacao coerente; 235 s; 76.129 tokens; ledger `ledger-missao-20f-c4` |
| 3 (repeticao autorizada da 2) | `71061c5cc6c2684b26f037fbb393aeddfdf40940..ea9723cd73bc5b9d2275c7b6fd712043c26347d9` | `gpt-5.6-sol`, `medium` | `CHANGES_REQUESTED`: F20F-001, F20F-002 e F20F-005 resolvidos; F20F-003 reaberto (lock da chave somente na criacao, embora a chave tambem mude em atualizacoes); F20F-004 reaberto (definicao global de `CuratedSourceList` ainda no plano); registro da falha e da repeticao coerente; 110 s; 63.650 tokens; ledger `ledger-missao-20f-c3` |
| 2 (delta do plano) | `71061c5cc6c2684b26f037fbb393aeddfdf40940..74d068afac8cfa917c499a45b5ef4432cbce9a81` | `gpt-5.6-sol`, `medium` | status `PROCESS_FAILED`, sem parecer: `codex exited with code 1` por limite de uso da conta ("try again at 4:50 PM"); 4 s; sem tokens registrados; ledger `ledger-missao-20f` |
| 1 (plano e ADR-0028) | `925723a72141357bf8b1e964687b07a20c21ccf1..71061c5cc6c2684b26f037fbb393aeddfdf40940` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: regras de matching preservadas, mapeamentos conservadores, identidade e `isListed` da Ashby e lote retido coerentes; F20F-001 a F20F-005 (`IMPORTANT`); 351 s; 134.244 tokens; ledger `ledger-missao-20f` |

## Implementacao

- Auxiliares comuns `collectors/public_http.py` (leitura HTTP limitada) e
  `collectors/normalization.py`; Greenhouse refatorado sem mudar saida nem
  versao do adaptador (testes de contrato existentes inalterados).
- `PublicCollectionBatch.complete_listing` (padrao falso) exigido pela
  inferencia de ausencia; Greenhouse e Ashby declaram, Lever nao.
- Configuracoes: `PublicSourceConfigBase`, `LeverSourceConfig`,
  `AshbySourceConfig`, `connector` no Greenhouse (hash estavel),
  `CuratedSourceEnvelope` e `CURATED_SOURCE_ENTRY`.
- Conectores `collectors/lever.py` (paginacao, sobreposicao recusada, regiao)
  e `collectors/ashby.py` (`isListed`, identidade por `jobUrl`, contrato e
  modalidade documentados).
- Runtime generico `infrastructure/public_source_runtime.py`, carregador
  `local_curated_sources.py` isolado por entrada e `FeedWorkerConfig` v1/v2
  (`configured_feed_sources` no feed e na CLI).
- Duplicidade: `SourcePosting.duplicate_key`, migration `20261202_0012`,
  `catalog_duplicate_key`, locks de chave e de linha da oportunidade
  (repositorios em memoria e SQL) e agrupamento append-only com revisao
  humana no `CatalogService`.
- Documentacao: ADR-0028 aceito, esclarecimentos do plano, `AGENTS.md`,
  README e ROADMAP.

## Gates

Delta de F20F-008 (prazo no worker), executados localmente (o candidato da
chamada 5 tinha 1016 aprovados e o delta da chamada 6, 1020, com os mesmos
demais gates):

- `ruff check src tests` e `ruff format --check src tests` (257 arquivos);
  `mypy src tests` sem problemas em 257 arquivos.
- `pytest` com PostgreSQL obrigatorio: 1022 aprovados, 4 ignorados (3 opt-in
  do sandbox do Codex e 1 limite de memoria somente Linux); testes de
  duplicidade e do feed repetidos 5 vezes sem falha.
- Mutantes detectados: sem lock das chaves (2 testes falham), sem lock da
  ausencia (1), sem releitura bloqueada da oportunidade (1), `country` com
  limite 2 (1), sem prazo da paginacao (1), sem corte de espacos do
  `source_id` (1) e prazo da coleta relativo ao inicio da coleta em vez do
  lease (2).
- `alembic upgrade head`, `alembic check` (sem operacoes novas),
  `downgrade -3` e `upgrade head` (migrations 0010 a 0012); `pip check`.
- Frontend: `export-openapi` sem diff, `typecheck`, 498 testes e
  `check:generated`.
- E2E de regressao 20B (`problems: []`; postings=4, decisions=1,
  applications=1, evaluations=6/6) e 20C (`problems: []`).
- `run-feed-worker` com a configuracao v2 e a lista curada de exemplo (todas
  as entradas nao aprovadas) em banco descartavel: tres fontes com
  `source_not_approved` sem rede e usuario processado.
- Nao executado: coleta real de Greenhouse, Lever ou Ashby (rede proibida em
  testes); os conectores usam `httpx.MockTransport`.

## Limitacoes

- Vagas da Lever nunca sao inferidas como ausentes (sem prova oficial de
  listagem completa); o fechamento depende de informacao explicita.
- Salario anunciado, `commitment` da Lever e idioma nao sao importados.
- Mudar a lista curada exige reiniciar o `run-feed-worker`.
- O agrupamento e exato (empresa e titulo normalizados) e so ocorre na
  criacao da publicacao; variacoes de titulo nao agrupam.

## Findings

| ID | Severidade | Disposicao |
|---|---|---|
| F20F-006 | `IMPORTANT` | Corrigido: `country` da Lever aceita texto limitado e valor nao alfa-2 e ignorado (localidade textual ou desconhecido), sem invalidar a vaga; teste com "Brazil". |
| F20F-007 | `IMPORTANT` | Corrigido: `source_id` canonicalizado com o corte de espacos do schema antes de contar repeticoes; teste com variantes equivalentes. |
| F20F-008 | `IMPORTANT` | Corrigido no worker: corte em `leased_until - lease_seconds / 2`, falha imediata sem requisicao se ja passou e `connector.collect` limitado ao tempo restante; testes no nivel do worker com mutante detectado. Reaberto na chamada 6: o prazo deve ser ancorado em `leased_until` do job reivindicado, nao no inicio da coleta. Antes: prazo total da paginacao da Lever de metade do lease, erro retryable ao exceder e validacao lease maior que o dobro do timeout; testes de paginacao lenta e da relacao prazo, timeout e lease. |
| F20F-001 | `IMPORTANT` | Corrigido no ADR e no plano: completude declarada no lote (`complete_listing`), nunca deduzida da contagem; somente Greenhouse e Ashby, cujo contrato garante a listagem inteira, a declaram; a Lever pagina, recusa paginas sobrepostas e nunca infere ausencia. |
| F20F-002 | `IMPORTANT` | Corrigido: chave de duplicidade (`duplicate_key`) produzida por uma unica funcao da aplicacao e persistida na publicacao; o repositorio compara igualdade; testes de paridade memoria e PostgreSQL com caixa, acentos e espacos. |
| F20F-003 | `IMPORTANT` | Corrigido e implementado: protocolo unico de lock em todo caminho que grava publicacao compartilhada (identidade, chaves gravada e nova em ordem lexicografica, oportunidades); testes concorrentes de troca de chave contra criacao e de espera do lock. Reaberto na chamada 3: toda escrita de `duplicate_key` (atualizacao de publicacao existente, inclusive troca de chave) precisa do lock das chaves afetadas. Antes: lock transacional pela chave e escopo antes da busca e da escrita, e lock da linha da oportunidade em toda escrita; teste concorrente no PostgreSQL. |
| F20F-004 | `IMPORTANT` | Corrigido no plano: `CuratedSourceEnvelope` com tabelas brutas e `CuratedSourceEntry` usado somente por entrada; nenhuma validacao conjunta. Reaberto na chamada 3: a decisao 2 do plano ainda define `CuratedSourceList` com uniao discriminada e unicidade global, em conflito com a decisao 5. Antes: envelope validado a parte e cada entrada carregada e validada isoladamente, com erro proprio e sem rede; `source_id` repetido afeta somente as entradas envolvidas; envelope invalido vira um unico erro de fonte. |
| F20F-005 | `IMPORTANT` | Corrigido: `FeedWorkerConfig` versao 2 com `curated_sources`, versao 1 mantida deliberadamente com `greenhouse_sources`, campos exclusivos por versao e demais versoes recusadas. |

## Proxima acao

Concluida. Push de `f8f18f60066d91814a56b82f7de51989448787d9` confirmado por
`git ls-remote`; CI Quality verde no mesmo SHA, jobs `test` e `frontend` (push
46986364987 e pull_request 46986375575, tentativa 1). Lote da Missao 20
encerrado no gate humano da 10E.

Observacao para a 10E: numa captura com dados ficticios, a oportunidade
agrupada entre fontes exibe o motivo generico de revisao do scorer ("Critical
source fields conflict and require human review."), que nao distingue
duplicidade entre fontes; mudar o texto altera o scorer e exige nova revisao
da politica, fora da 10D.

## Consumo

| Chamada | Escopo | Esforco | Tokens | Duracao |
|---|---|---|---|---|
| 1 | plano e ADR-0028 | `high` | 134.244 | 351 s |
| 2 | delta do plano | `medium` | 0 (falha por limite) | 4 s |
| 3 | repeticao da 2 | `medium` | 63.650 | 110 s |
| 4 | delta de F20F-003 e F20F-004 | `high` | 76.129 | 235 s |
| 5 | candidato | `high` | 144.335 | 333 s |
| 6 | delta de F20F-006 a F20F-008 | `high` | 65.760 | 158 s |
| 7 | delta de F20F-008 | `high` | 76.787 | 177 s |
