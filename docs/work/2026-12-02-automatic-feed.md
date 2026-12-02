# Feed automatico e worker continuo (20E, Etapa 10C)

- Status: `DONE` (publicada com CI verde); `APPROVED` na chamada 5
- Branch: `agent/saas-mvp`
- Base: `987a9bc85ae328107affd050683b6d228fb0b024` (20D publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: `58115588b8c9016cff86f7345ba06d4eef97deac` (chamada 5)

## Objetivo e autorizacao

Implementar a Etapa 10C: worker continuo que sincroniza as fontes e gera o
feed ranqueado por usuario, com matching inicial automatico para novas
oportunidades (ADR-0027).

- 2026-11-30 (Missao 20): lote autorizado pelo Product Owner (secao 14), com a
  20E "feed automatico (10C)", ate 4 chamadas; push e CI autorizados apos
  `APPROVED`; avancar automaticamente apos `APPROVED`, push e CI verde.
- 2026-12-02: limite total do lote em 36 chamadas (ampliacoes da 20B, 20C e
  20D); a 20E mantem 4.
- 2026-12-02: apos a analise arquitetural da chamada 4 (F20E-004 reaberto e
  F20E-005), o Product Owner escolheu "A: corrigir no lease, +1": gravacao do
  lote retido protegida pelo lease (tentativa, worker e job bloqueado),
  retencao tambem no caminho do cache, testes em memoria e PostgreSQL; 20E
  ate 5 chamadas e lote ate 37.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-12-02-automatic-feed.md);
[ADR-0027](../adr/0027-automatic-feed-worker.md).

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 5 (delta de F20E-004 e F20E-005) | `467c8161808703f4ca33eb5a7e9e8c6212026fae..58115588b8c9016cff86f7345ba06d4eef97deac` | `gpt-5.6-sol`, `high` | `APPROVED`: retencao tambem no caminho do cache com proveniencia remota, protegida pelo lock e pela validacao do lease; recuperacao, conclusao e tentativas posteriores nao podem ser seguidas por gravacao tardia; testes cobrem os cenarios; limitacao declarada: gates nao reexecutados no sandbox, revisao por inspecao; 178 s; 81.705 tokens; ledger `ledger-missao-20e-c5` |
| 4 (delta de F20E-004) | `6901ea8366a842a0397945d8b4ec178e92cfa8ed..467c8161808703f4ca33eb5a7e9e8c6212026fae` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: F20E-004 reaberto (`IMPORTANT`): job iniciado por cache nao retem o lote; F20E-005 (`IMPORTANT`): retencao gravada sem posse do lease; limitacao declarada: sem ambiente para os gates no sandbox; 228 s; 108.669 tokens; ledger `ledger-missao-20e` |
| 3 (candidato) | `b3d031b4a5db0172001ffec646654f003459a903..6901ea8366a842a0397945d8b4ec178e92cfa8ed` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: demais pontos do ADR-0027 atendidos por inspecao, API, OpenAPI e frontend inalterados; F20E-004 (`IMPORTANT`); limitacao declarada: sem `.venv` nem pytest no sandbox, revisao por inspecao; 342 s; 155.472 tokens; ledger `ledger-missao-20e` |
| 2 (delta do plano) | `a8a8eb6f783b2b003e2098eed68c6f2ceb16638c..b3d031b4a5db0172001ffec646654f003459a903` | `gpt-5.6-sol`, `medium` | `APPROVED`: F20E-001 a F20E-003 resolvidos no ADR, no plano e nos testes previstos; 108 s; 69.920 tokens; ledger `ledger-missao-20e` |
| 1 (plano e ADR-0027) | `987a9bc85ae328107affd050683b6d228fb0b024..a8a8eb6f783b2b003e2098eed68c6f2ceb16638c` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: fila reaproveitada, causa `not_evaluated`, migration guardada, isolamento e cursor em memoria coerentes; F20E-001 a F20E-003 (`IMPORTANT`); registro da 20D sem finding; 298 s; 138.724 tokens; ledger `ledger-missao-20e` |

## Implementacao

- Domain e migration `20261202_0010`: causa `not_evaluated`; job com
  `previous_evaluation_id` nulo somente com essa causa unica (validador e
  check); causas de jobs e tentativas ampliadas; downgrade guardado.
- Matching inicial: `MatchingService.ensure_pending_match`,
  `MatchingInvalidationService.inspect_initial` (snapshot desejado extraido
  para um helper unico), `InitialMatchingScheduler` (snapshot por candidato,
  chave de idempotencia do hash, rodizio e cota de jobs criados) e ramo do
  worker para job inicial (`already_current` com avaliacao concorrente); a
  varredura de reavaliacao ignora match pendente (`unevaluated_count`).
- Consulta do feed: porta `FeedQuery` e `PostgreSQLFeedQuery` (usuarios com
  perfil ativo; candidatos visiveis, sem avaliacao corrente, com publicacao
  fora de `closed`/`unavailable`, sem job ativo).
- Lote retido por job (F20E-004): `RetainedSourceBatch`, repositorios em
  memoria e SQL, migration `20261202_0011`, retencao na coleta remota e
  descarte no estado terminal.
- Ausencia: `list_postings_by_source` (memoria e SQL),
  `CatalogService.list_absent_public_jobs` e `mark_public_job_absent`
  (observacao `possibly_closed`, idempotente), aplicados por
  `PublicSourceSyncService` somente em listagem completa, com
  `absent_count` e `absence_errors`; worker de fonte e `sync-greenhouse`
  atualizados; mudanca no replay datada pelo sucesso remoto.
- Feed worker: `FeedWorkerConfig` e `config/feed_worker.example.toml`,
  `FeedCycleRunner` e `FeedWorkerLoop` (`application/feed_worker.py`),
  composicao PostgreSQL (`infrastructure/feed_runtime.py`) e comando
  `run-feed-worker` com `SIGTERM`/`SIGINT` e `--max-cycles`.
- Documentacao: ADR-0027 aceito, esclarecimentos no plano, `AGENTS.md`
  (regra de rede e invariante do feed), README e ROADMAP.

## Gates

Delta das correcoes de F20E-004 e F20E-005, executados localmente (o
candidato da chamada 3 tinha 927 aprovados e o delta da chamada 4, 931, com os
mesmos demais gates):

- `ruff check .`: sem problemas; `ruff format --check src tests`: 246
  arquivos formatados.
- `mypy src tests`: sem problemas em 246 arquivos.
- `pytest` com PostgreSQL obrigatorio: 935 aprovados, 4 ignorados (3 testes
  opt-in do sandbox do Codex e 1 limite de memoria somente Linux).
- `alembic upgrade head`, `alembic check` (sem operacoes novas),
  `downgrade -2` e `upgrade head` (migrations 0010 e 0011); `pip check` sem dependencias quebradas.
- Frontend: `npm run generate` sem diff (OpenAPI inalterado), `typecheck`,
  498 testes, `build` sem diff e `check:generated`.
- E2E de regressao 20B (`problems: []`; postings=4, decisions=1,
  applications=1, evaluations=6/6) e 20C (`problems: []`).
- Execucao local de `run-feed-worker` sem fontes (sem rede) em banco
  descartavel: 3 vagas importadas, cota de 2 jobs por ciclo, 2 avaliacoes no
  primeiro ciclo e 1 no segundo, 3 matches `completed` e 3 jobs
  `not_evaluated` concluidos; `SIGTERM` durante a espera encerrou em 0,21 s
  com codigo 0 e evento `feed_worker_stop_requested`.
- Nao executado: coleta real do Greenhouse (rede proibida em testes; o ciclo
  com fonte usa `httpx.MockTransport` no teste de integracao).

## Findings

| ID | Severidade | Disposicao |
|---|---|---|
| F20E-001 | `IMPORTANT` | Corrigido no plano: a exclusao de `failed` por horarios ignorava politica, algoritmo e faixa de frescor. A consulta deixa de olhar jobs terminais; o caso de uso reconstroi o snapshot e agenda pela chave de idempotencia do hash (mesmo hash coalesce, hash novo agenda); varredura em rodizio e cota de jobs criados evitam bloqueio; testes de mudanca de politica, algoritmo e frescor apos falha terminal. |
| F20E-002 | `IMPORTANT` | Corrigido no ADR e no plano: identidades presentes sao a uniao dos `original_id` de `records` e `errors`; teste de erro identificado protegendo a publicacao. |
| F20E-005 | `IMPORTANT` | Corrigido: retencao por `RetainSourceBatchCommand` com job bloqueado e `_require_live_lease`; testes de worker vencido em memoria e de serializacao pelo lock no PostgreSQL. Origem: `retain_batch` grava sem bloquear o job nem validar tentativa, worker e lease; um worker vencido pode gravar depois que a recuperacao tornou o job terminal e apagou a retencao, ou sobrescrever o lote de tentativa posterior. |
| F20E-004 | `IMPORTANT` | Corrigido de novo: o lote e retido tambem quando vem do cache, com a proveniencia remota original; teste de job iniciado pelo cache. Reaberto na chamada 4: um job cuja primeira tentativa usa o cache comum nao retem o lote; se o cache expirar antes do retry, a fonte e consultada de novo. Antes (chamada 3): o retry de ausencia dependia do cache comum (TTL zero ou expiracao antes do backoff levavam a nova coleta). O lote remoto agora fica retido por job ate o estado terminal (`source_sync_retained_batches`, migration `20261202_0011`), e o worker o reaplica antes do cache e da fonte; testes com TTL zero, cache expirado, descarte terminal e PostgreSQL. |
| F20E-003 | `IMPORTANT` | Corrigido no ADR e no plano: a ausencia usa sempre a evidencia da listagem remota original; o replay do mesmo lote em cache (retry) reaplica-a com o horario original, de forma idempotente, sem registrar consulta remota; teste de falha transitoria seguida de retry pelo cache. |

## Limitacoes

- A posicao das varreduras por usuario fica em memoria; reiniciar o processo
  reinicia o percurso, com agendamento idempotente (ADR-0027, decisao 5).
- Job inicial com falha terminal so e reagendado quando alguma dependencia
  muda (hash novo); a avaliacao manual continua disponivel no dashboard.
- Ausencia nunca vira `closed` automaticamente; o fechamento confirmado
  depende de a fonte informa-lo.
- O feed e a lista do dashboard ordenada por score; a SPA nao atualiza
  sozinha (recarregar a lista mostra as vagas novas).

## Proxima acao

Concluida. Push de `925723a72141357bf8b1e964687b07a20c21ccf1` confirmado por
`git ls-remote`; CI Quality verde no mesmo SHA, jobs `test` e `frontend` (push
46932273620 e pull_request 46933489372, tentativa 1). A listagem de execucoes
da API do GitHub demorou a indexar as execucoes; elas foram confirmadas pelos
check runs do commit. Segue a 20F.

## Consumo

| Chamada | Escopo | Esforco | Tokens | Duracao |
|---|---|---|---|---|
| 1 | plano e ADR-0027 | `high` | 138.724 | 298 s |
| 2 | delta do plano | `medium` | 69.920 | 108 s |
| 3 | candidato | `high` | 155.472 | 342 s |
| 4 | delta de F20E-004 | `high` | 108.669 | 228 s |
| 5 | delta de F20E-004 e F20E-005 | `high` | 81.705 | 178 s |
