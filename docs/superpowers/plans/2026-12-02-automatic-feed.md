# Feed automatico e worker continuo (20E, Etapa 10C) - Plano

Implementa o [ADR-0027](../../adr/0027-automatic-feed-worker.md). Cria ADR,
altera schema persistido (migration) e adiciona um comando com efeito externo
(coleta), logo passa pelo Codex antes da implementacao (secao 5).

## Contratos, regras duplicadas e responsabilidades transversais

- Contratos compartilhados: `MatchReevaluationJob` e `MatchInvalidationCause`
  (domain e tabela `matching_reevaluation_jobs`/`attempts`),
  `PublicSourceSyncResult` (contagem de ausencias) e a configuracao nova do
  feed. API, OpenAPI e frontend nao mudam.
- Regras que nao podem ser duplicadas: disponibilidade continua derivada no
  catalogo (`CatalogService`) e projetada somente em `matching_projection`;
  dependencias do match continuam em `build_match_dependency_snapshot`;
  agendamento, claim, retry e lease continuam em
  `MatchReevaluationOperationsService`; o worker continuo apenas compoe.
- Responsabilidades transversais: isolamento por `user_id` (consulta de
  candidatos e claim por usuario), idempotencia (chaves existentes), auditoria
  (tentativas e eventos operacionais), rede somente com fonte aprovada.

## Decisoes de implementacao

1. **Domain e migration 0010** (`domain/matching.py`,
   `domain/matching_operations.py`, `matching_operational_models.py`,
   `migrations/versions/20261202_0010_initial_matching_jobs.py`):
   `MatchInvalidationCause.NOT_EVALUATED = "not_evaluated"`;
   `MatchReevaluationJob.previous_evaluation_id: UUID | None`, com validador:
   nulo se e somente se `causes == (NOT_EVALUATED,)`. Migration: coluna
   anulavel; checks de causas de jobs e tentativas com `not_evaluated`; check
   novo de coerencia
   `(previous_evaluation_id IS NULL) = (causes = '["not_evaluated"]'::jsonb)`.
   O FK composto `(match_id, previous_evaluation_id)` continua valido (nulo nao
   e verificado). Downgrade guardado: conta jobs com avaliacao anterior nula e
   tentativas com a causa nova; se houver, `RuntimeError` sem alterar dados;
   senao restaura os checks e `NOT NULL`.
2. **Agendamento inicial** (`application/matching_operations.py`,
   `application/matching.py`): `ScheduleMatchReevaluationCommand` aceita
   `previous_evaluation_id` nulo (validacao do job). Novo
   `MatchingService.ensure_pending_match(user_id, opportunity_id, scope, at)`
   cria o `UserJobMatch` pendente sob o lock existente se faltar e retorna o
   match (nao altera match existente). Novo
   `MatchingInvalidationService.inspect_initial(command)` reconstroi o snapshot
   desejado com as mesmas funcoes de `inspect` (extraidas para um helper
   privado, sem duplicar) e retorna tambem o snapshot da avaliacao corrente,
   se houver.
3. **Worker** (`application/matching_worker.py`): para job com
   `previous_evaluation_id` nulo usa `inspect_initial`; se ja existir avaliacao
   corrente com o mesmo hash, conclui `already_current`; senao avalia com
   request id deterministico e `expected_dependency_sha256`. O restante (erros,
   retry, conclusao) e o caminho atual. `MatchingReevaluationScheduler`
   ignora matches sem avaliacao corrente e os conta em `unevaluated_count`.
4. **Consulta de candidatos e usuarios** (`application/feed.py` porta,
   `infrastructure/database/feed_query.py` SQL): `list_feed_users(after,
   limit)` (usuarios com curriculo e preferencias ativos, por `user_id`) e
   `list_initial_matching_candidates(user_id, after, limit)` conforme a
   decisao 3 do ADR (escopo `shared` ou `user:<id>`, sem avaliacao corrente,
   alguma publicacao fora de `closed`/`unavailable`, sem job ativo; ordem
   `updated_at DESC, opportunity_id DESC`, cursor nesse par). A consulta nao
   olha jobs terminais. `InitialMatchingScheduler.schedule_user` (em
   `application/matching_worker.py`) percorre a pagina a partir da posicao em
   rodizio do usuario, reconstroi o snapshot de cada candidato
   (`inspect_initial`), garante o match pendente e agenda; `created` conta na
   cota (`max_initial_matches_per_user`), coalescencia (inclusive com job
   `failed` do mesmo hash) e erros sao contados a parte; a pagina tem
   `scan_batch_size` itens e para ao atingir a cota.
5. **Ausencia** (`application/catalog.py`, `application/public_sources.py`,
   repositorios): `JobCatalogRepository.list_postings_by_source(scope,
   source_id)` (memoria e SQL). `CatalogService.mark_absent_public_jobs(
   MarkAbsentPublicJobsCommand)` aplica a decisao 4, uma transacao por
   publicacao, ignorando publicacao com `last_observed_at >= retrieved_at` ou
   fora de `open`/`unknown`, com `recorded_at = batch.retrieved_at` e
   `present_ids` igual a uniao dos `original_id` de `records` e `errors`.
   `PublicSourceSyncService.import_batch` chama a marcacao somente para lote
   completo; para lote de cache ela reaplica a evidencia da listagem remota
   original (mesmo horario e hash), idempotente, e o worker continua
   registrando `served_from_cache` sem consulta remota; erros de marcacao
   seguem a classificacao de retry das importacoes. `PublicSourceSyncResult`
   ganha
   `absent_count` e erros de marcacao entram em `errors`
   (`catalog_absence_failed`). O worker de fonte reporta `absent_count` e
   considera ausencia como mudanca (`data_changed`). `sync-greenhouse` mostra
   `Absent:`.
6. **Feed worker** (`application/feed_worker.py`, `config/feed_models.py`,
   `infrastructure/local_feed_config.py`, `cli.py`): `FeedWorkerConfig`
   (`schema_version`, `cycle_interval_seconds` 10..86400,
   `user_page_size` 1..1000, `max_initial_matches_per_user` 0..1000,
   `max_matching_jobs_per_user` 0..1000, `greenhouse_sources` lista de
   caminhos); carregamento limitado como o de fontes, caminhos dentro da raiz
   permitida. `FeedCycleRunner.run_cycle()` executa a decisao 1 com fontes e
   usuarios injetados e retorna `FeedCycleResult` com contagens por fonte e
   usuario e erros identificados; `FeedWorkerLoop` repete ciclos com
   `threading.Event` (sinal e `--max-cycles`). CLI `run-feed-worker
   --feed --allowed-root --rules --operations --worker-id --max-cycles`
   emite eventos `feed_cycle_*` sem dados pessoais (ids e contagens).
7. **Documentacao**: ADR-0027 e indice; `AGENTS.md` (regra de rede cita
   `run-feed-worker`; invariante do worker continuo); README (comando);
   ROADMAP (10C); registro.

## Esclarecimentos da implementacao

Sem desvio de decisao; registrados para revisao:

- Erros ao gravar ausencia ficam em `PublicSourceSyncResult.absence_errors`
  (e `all_errors`), separados de `errors`, porque o validador existente limita
  `outcomes + errors` ao total informado pela fonte; o worker de fonte usa
  `all_errors` para retry, contagem e codigo de erro, e `sync-greenhouse`
  mostra `Absent:` e todos os erros.
- `SourceSyncState` exige que a ultima mudanca de dados nao seja posterior ao
  ultimo sucesso remoto. Uma mudanca aplicada no replay do lote em cache
  (ausencia ou importacao no retry) passa a ser datada pelo sucesso remoto que
  obteve o lote (`_last_data_change_at` em `operations.py`), sem nova consulta
  remota. Antes, um retry pelo cache que criasse registros violava o
  invariante; o teste do worker cobre o caso.
- F20E-004 (chamada 3): o lote remoto de cada job fica retido como estado
  operacional (`RetainedSourceBatch`, tabela `source_sync_retained_batches`,
  migration `20261202_0011`) ate o job ficar terminal, descartado por
  `SourceOperationsService.complete` e `recover_expired_leases` na mesma
  transacao; o worker usa o lote retido, depois o cache, depois a fonte. Testes
  com cache ativo, TTL zero e cache expirado antes do backoff (uma unica
  coleta e horario original), descarte em falha terminal e, no PostgreSQL,
  retry com TTL zero apos a fonte voltar a listar a vaga e downgrade guardado.
- F20E-004 reaberto e F20E-005 (chamada 4): `retain_batch` recebe
  `RetainSourceBatchCommand` (job, tentativa, worker e horario), bloqueia o
  job e reutiliza `_require_live_lease` da conclusao antes de gravar; o worker
  retem o lote tambem quando ele vem do cache, com a proveniencia remota
  original. Testes: job iniciado pelo cache com falha transitoria, expiracao
  do cache e fonte alterada (uma unica coleta, horario original); worker
  vencido apos recuperacao terminal e apos nova tentativa de outro worker (sem
  gravar nem sobrescrever); no PostgreSQL, retencao tardia bloqueada pelo lock
  do job enquanto ele se torna terminal, sem gravar. Mutantes sem a validacao
  de lease ou sem a retencao do cache sao detectados.
- O worker de matching recalcula as dependencias desejadas no momento da
  execucao (como na reavaliacao); `matching_concurrency` ocorre quando elas
  mudam entre a inspecao e a gravacao, coberto por teste.
- `FeedCycleResult` registra `cache_purge_error` e `user_listing_error`, sem
  inventar identidade de usuario quando a listagem falha.
- A configuracao do feed segue o padrao de `--operations`
  (`load_toml_model`); cada fonte listada continua carregada pelo carregador
  limitado de fontes, dentro de `--allowed-root`, e exige fonte habilitada e
  aprovada.
- `InMemoryMatchReevaluationJobRepository.list_all` e auxiliar de inspecao do
  adaptador em memoria; os testes unitarios do ciclo usam um duble da consulta
  do feed sobre os repositorios em memoria, e a consulta SQL e testada no
  PostgreSQL.
- A execucao local do comando ocorreu sem fontes (sem rede); o ciclo com fonte
  Greenhouse usa `httpx.MockTransport` no teste de integracao.

## Testes

- Domain: job com `previous_evaluation_id` nulo exige causa unica
  `not_evaluated` e vice-versa.
- Migration (PostgreSQL): upgrade aceita job inicial; check recusa combinacao
  incoerente; downgrade com job inicial falha sem alterar dados; downgrade
  sem ele restaura `NOT NULL`; `alembic check`.
- Agendamento e worker (memoria e PostgreSQL): job inicial cria avaliacao
  com `deterministic-scorer-5` e match `completed`; repeticao do agendamento
  coalesce; avaliacao manual concorrente leva a `already_current`; mudanca de
  dependencias entre agendamento e execucao gera retry
  (`matching_concurrency`); falha terminal nao e reagendada ate nova mudanca
  da oportunidade ou do perfil, mas e reagendada com hash novo apos mudanca
  de politica, de algoritmo ou de faixa de frescor; candidatos com falha
  terminal nao impedem que outros recebam job (rodizio e cota de criados);
  varredura de reavaliacao ignora match pendente.
- Consulta de candidatos (PostgreSQL): visibilidade (compartilhada, privada do
  usuario, privada de outro usuario excluida), publicacoes todas fechadas
  excluidas, job ativo excluido, `failed` antigo versus mudanca posterior,
  ordem e limite.
- Ausencia (memoria e PostgreSQL): lote completo marca somente ausentes
  `open`/`unknown` da mesma fonte e escopo; erro de coleta com `original_id`
  protege a publicacao correspondente; lote incompleto (contagem ou erro sem
  `original_id`) nao marca; replay do lote em cache reaplica a mesma evidencia
  com o horario original e nao duplica observacao; falha transitoria ao
  gravar ausencia agenda retry, e o retry servido do cache grava a ausencia
  sem registrar consulta remota (o job nao conclui antes); publicacao ja
  `possibly_closed` nao gera observacao nova; reaparicao cria observacao
  `open` e confirma abertura; `last_confirmed_open_at` preservado; a mudanca
  torna o match obsoleto (`opportunity_evidence_changed`) e a reavaliacao
  pede revisao de disponibilidade.
- Feed worker: um ciclo com fonte falsa (transporte `httpx.MockTransport`)
  e PostgreSQL faz a vaga nova aparecer no dashboard avaliada, sem comando
  manual; falha de uma fonte (configuracao invalida e erro do conector) nao
  impede outra fonte nem os usuarios; falha de um usuario nao impede outro;
  cotas: com limite n, no maximo n agendamentos iniciais e n jobs por usuario
  por ciclo, e o restante segue nos ciclos seguintes; rodizio da varredura;
  sinal entre passos encerra apos o passo atual; `--max-cycles`.
- Isolamento: usuario B nunca recebe job nem avaliacao de oportunidade
  privada de A.
- Gates completos, OpenAPI e frontend inalterados, E2E de regressao 20B e
  20C, mais execucao local de um ciclo do feed com fonte ficticia (sem rede).

## Criterios de aceite

- novas vagas aparecem no feed sem comando manual;
- disponibilidade distingue confirmacao remota, cache e ausencia em listagem
  completa e ordenada por fonte;
- falha de uma fonte nao interrompe as demais;
- o worker respeita cotas e limites por usuario.

## Orcamento

Ate 4 chamadas: plano e ADR (`high`), candidato (`high`), delta e reserva.
