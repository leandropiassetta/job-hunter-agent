# 22C - Indicadores e leituras novas na API (UI/UX da 10E)

- Status: `APPROVED` (chamada 5 de 5; publicacao e CI pendentes)
- Branch: `agent/saas-mvp`
- Base: informada no handoff (22B concluida: ultimo SHA aprovado `b4956f7`
  mais o commit somente de evidencias `f3a8033`, CI verde)
- Candidato atual: `b2142470d3589e10b004b7c36e250464354ce7da`
- Ultimo SHA aprovado: `b2142470d3589e10b004b7c36e250464354ce7da`

## Objetivo e autorizacao

Implementar a 22C do plano
[2026-12-03-ux-onboarding-dashboard.md](../superpowers/plans/2026-12-03-ux-onboarding-dashboard.md)
(secao "22C"): leituras novas e somente leitura na API para que o dashboard
mostre estado real de monitoramento e avaliacoes, contagens reais, vagas novas
desde a ultima visita, Recomendadas, Candidaturas e grupos de localidade por
nome, sem contagem ou progresso simulado.

- 2026-12-03 (Missao 22, depois da 22A): o Product Owner autorizou a 22C
  depois da 22B aprovada e com CI verde, seguida da retomada da 10E, com o
  orcamento do plano (ate 4 chamadas: plano, candidato, delta e reserva).
- 2026-12-04 (Missao 22): a chamada 3 falhou antes de concluir
  (`PROCESS_FAILED`: limite de uso da conta do Codex, liberado as 14:16
  locais). O Product Owner decidiu repetir a revisao do delta depois desse
  horario com novo ledger (`ledger-missao-22c-r2`, `prior_calls` 3) e ampliou
  o limite da 22C de 4 para 5 chamadas, mantendo a reserva.
- 2026-12-04 (Missao 22): depois da 22C aprovada, publicada e com CI verde, o
  Product Owner pediu encerrar a intervencao de UI/UX, atualizar a aplicacao
  local preservando banco e configuracoes do piloto, retomar formalmente a
  10E, confirmar a saude do feed e as avaliacoes pendentes, comparar as
  metricas iniciais com as atuais, iniciar o benchmark de relevancia,
  cobertura e descoberta continua e registrar oportunidades de melhoria para o
  futuro aprendizado continuo, sem nova reformulacao visual nem incremento
  funcional e preservando o gate humano da 10E.
- Gatilho de revisao do plano (secao 5 do workflow): contrato novo da API.
- Nao muda: matching, politica de scoring e criterios de localizacao, escritas
  no banco, migrations, autenticacao, conectores e feed.

## Especificacao

### Principios

- Toda leitura nova exige principal autenticado (mesma dependencia das
  leituras existentes) e deriva `user_id` somente dele; nenhum parametro do
  cliente define ownership.
- Escopo visivel identico ao da listagem atual: oportunidades `shared` e
  `user:<user_id>`; decisao, match, avaliacao e candidaturas somente do
  proprio usuario.
- Somente leitura: nenhuma escrita, nenhuma migration, nenhum indice novo
  (volume do piloto local; indice so com medicao, em incremento proprio).
- Contagens vem de uma unica consulta agregada sobre a mesma base da listagem,
  para que o numero mostrado e a lista filtrada concordem.

### `GET /api/v1/overview` (contagens do usuario)

- Parametro opcional `new_since` (data e hora com fuso; sem fuso responde
  422). Resposta `DashboardOverview`:
  - `generated_at`.
  - `opportunities`: `total`, `open` (`availability = open`), `recommended`
    (recomendacao da avaliacao atual igual a `recommended`), `saved`,
    `interested`, `applied` (ao menos um recibo de candidatura) e
    `new_since` (descoberta da publicacao principal estritamente posterior a
    `new_since`; `null` quando o parametro nao vem).
  - `evaluations`: contagem por `analysis_status` do match do usuario
    (`completed`, `pending`, `stale`, `failed`, `archived`) mais
    `not_evaluated` (oportunidade visivel sem match do usuario).
- "Nova" usa o mesmo campo do selo da 22B (`first_discovered_at` da
  publicacao principal), para que contagem e selo concordem.

### `GET /api/v1/sources` (estado registrado das coletas)

- Semantica (F22C-003): lista o estado registrado em `source_sync_states`,
  ou seja, toda fonte que ja teve coleta registrada neste ambiente, e nao a
  lista de fontes habilitadas agora. A API nao carrega o registro curado do
  feed e este incremento nao o conecta a ela (seria configuracao nova da API e
  do template de deploy). Consequencia: uma fonte removida ou desabilitada
  continua listada com suas ultimas datas, que deixam de avancar; a interface
  diz "Coletas registradas por fonte" e "ultima tentativa", nunca
  "monitorada agora" nem proxima coleta garantida.
- Campos: `source_id`, `last_attempt_at`, `last_remote_success_at`,
  `last_data_change_at`, `next_allowed_at` (rotulado "proxima coleta
  permitida a partir de"), `consecutive_failures` e `last_error_category`.
  Nunca devolve o codigo interno, mensagem, cursor, ETag, `last_modified` ou
  id de job.
- `last_error_category` (F22C-002) e um enum publico com mapeamento total e
  fechado do codigo interno persistido: `network` (`network_error`,
  `collection_deadline_exceeded`), `http_status` (`http_status`),
  `access_rejected` (`redirect_rejected`, `unexpected_host`,
  `source_not_approved`), `invalid_response` (`invalid_json`,
  `invalid_envelope`, `invalid_content_length`, `unexpected_content_type`,
  `response_too_large`, `job_limit_exceeded`, `invalid_source_record`,
  `partial_source_records`, `unstable_pagination`), `configuration`
  (`invalid_source_config`, `source_config_mismatch`, `duplicate_source_id`,
  `curated_sources_invalid`), `internal` (`worker_internal_error`,
  `lease_expired`, `retryable_import_failure`, `catalog_absence_failed`) e
  `unknown` para qualquer outro valor nao nulo; `null` quando nao ha erro.
  Um codigo novo de conector cai em `unknown` sem quebrar a resposta.
- Ordem por `source_id`. Nao contem dado de usuario; exige autenticacao como
  as demais.

### `GET /api/v1/location-groups` (grupos pela fonte canonica)

- `location_groups` da politica carregada pela API (a mesma usada pelo
  matching): `policy_id`, `revision` e itens `id`, `label`, `country_code`,
  `state_code`, na ordem da politica. Cidades e prioridades da regra nao sao
  expostas (nao sao usadas pela tela).

### Filtros novos em `GET /api/v1/opportunities`

- `recommendation` (`MatchRecommendation`) e `applied` (booleano), somados aos
  filtros existentes em `DashboardFilters`; cursor inalterado (filtros nao
  entram no cursor, como hoje).

### Frontend

- Navegacao: "Recomendadas" (`recommendation=recommended`) e "Candidaturas"
  (`applied=true`) no grupo Vagas, com contagem real do overview ao lado do
  item; sem contagem enquanto carrega ou se a leitura falha (nunca zero
  presumido).
- Painel no topo de Oportunidades: "N novas desde sua ultima visita" (somente
  com visita anterior conhecida), avaliacoes por estado e coletas registradas
  por fonte (ultima tentativa, ultima coleta bem-sucedida, proxima coleta
  permitida a partir de, falhas consecutivas e categoria do ultimo erro em
  portugues). Nenhuma barra de progresso ou estimativa.
- Rotulos dos estados de avaliacao (F22C-001), um por estado, sem agregacao:
  `completed` -> "Avaliadas"; `pending` -> "Aguardando avaliacao" (inclui a
  primeira avaliacao: o match nasce `pending`); `stale` -> "Aguardando nova
  avaliacao"; `failed` -> "Falharam"; `archived` -> "Arquivadas";
  `not_evaluated` -> "Sem avaliacao". Estado com contagem zero nao aparece;
  todos os seis rotulos sao testados.
- Perfil, etapa 3: "Regioes aceitas" por nome a partir de
  `/api/v1/location-groups`. Ids gravados que nao existem na politica atual
  sao preservados e mostrados como "grupo fora da politica atual" com o id em
  "detalhes tecnicos"; a preservacao exata da 22B passa a valer tambem para
  `accepted_location_group_ids` (sem edicao, volta como carregado).
- Falha em qualquer leitura nova nao bloqueia as telas existentes.

### Contratos

- Modelos Pydantic novos no modulo do dashboard; OpenAPI exportado e tipos do
  frontend regenerados (ADR-0024); `check:generated` sem diff.

## Testes previstos

- PostgreSQL (integracao): contagens com dados ficticios de dois usuarios,
  incluindo oportunidade privada, decisao, match, avaliacao e candidatura do
  outro usuario, que nunca entram nas contagens do primeiro; `new_since` no
  limite (igual nao conta); cada estado de avaliacao e `not_evaluated`;
  filtros `recommendation` e `applied` com paginacao e coerencia entre
  contagem e lista; leitura de fontes sem campos internos.
- Isolamento dos filtros (F22C-004): oportunidade compartilhada visivel aos
  dois usuarios com avaliacao `recommended` e candidatura somente do usuario
  B, mais uma oportunidade privada de B; para A, contagem zero e lista vazia
  em `recommendation=recommended` e em `applied=true`; para B, contagem e
  lista com a oportunidade; paginacao (limite 1 e cursor) depois desses
  filtros.
- Categorias de erro: codigo conhecido de cada categoria, codigo desconhecido
  persistido (`unknown`, sem o valor interno na resposta) e ausencia de erro.
- API: 401 sem principal nas tres leituras; 422 para `new_since` sem fuso;
  grupos iguais aos da politica carregada; schemas no OpenAPI.
- Frontend: contagem ausente enquanto carrega e apos falha, rotulos dos
  estados, painel sem visita anterior, grupos por nome com id desconhecido
  preservado, preservacao exata de `accepted_location_group_ids`, filtros na
  navegacao; E2E 20B e 20C adaptados (fora do repositorio).

## Implementacao

- `application/dashboard.py`: `OpportunityCounts`, `EvaluationCounts`,
  `DashboardOverview`, `SourceErrorCategory` com `source_error_category`
  (mapeamento total, `unknown` para qualquer outro codigo), `SourceStatus`,
  `SourceStatusList`, `LocationGroupOption`, `LocationGroupCatalog` com
  `location_group_catalog(rules)`; filtros `recommendation` e `applied`;
  `get_overview` e `list_source_states` no repositorio e no servico.
- `infrastructure/database/dashboard_query.py`: contagens numa unica consulta
  agregada sobre `_BASE_SELECT` e o mesmo escopo visivel da listagem;
  `applied` por `EXISTS` restrito a `:user_id`; leitura de `source_sync_states`
  sem cursor, ETag, `last_modified`, job ou codigo interno.
- `api/app.py`: `GET /api/v1/overview` (`new_since` com fuso), `GET
  /api/v1/sources`, `GET /api/v1/location-groups`, todos com principal
  autenticado; filtros novos em `GET /api/v1/opportunities`.
- Contratos: `openapi.json` exportado, tres operacoes novas no SPA e tipos e
  validadores regenerados.
- Frontend: `overview.ts` (rotulos, categorias, contagens), `OverviewPanel.tsx`
  (painel em Oportunidades; ids de fonte so em "Detalhes tecnicos das
  coletas"), `LocationGroupsField.tsx` (etapa 3 do perfil), "Recomendadas" e
  "Candidaturas" na navegacao com contagem real, contagens recarregadas a cada
  troca de lista e apos decisao, avaliacao, candidatura ou importacao, e
  `accepted_location_group_ids` com preservacao exata (`choose`).
- `scopedRead.ts` (F22C-005): cada leitura do overview e das fontes guarda o
  cliente (principal) e a revisao que a pediram; o `App` so mostra o valor
  que pertence ao cliente e a revisao atuais (`readFor`), de modo que durante
  uma recarga, apos falha e apos troca de sessao nenhuma contagem antiga ou
  de outro usuario aparece; resposta tardia de leitura interrompida e
  descartada. Sem ambiente DOM no projeto (e sem dependencia nova), o ciclo e
  testado com promises controladas no modulo puro, mais uma verificacao do
  codigo do `App` de que contagens e painel so passam por `readFor`.
  Reaberto na chamada 4: a verificacao nao exigia as propriedades do painel.
  O teste agora exige que `overviewRead` e `sourcesRead` aparecam somente
  na declaracao e na chamada a `readFor`, e que `OverviewPanel` receba
  exatamente `overview.value`, `overview.failed`, `sources.value?.items` e
  `sources.failed`.
- `styles.css`: painel, contagens e `.nav-count` posicionado, para que o texto
  oculto da contagem nao escape da faixa de menu rolavel no mobile (achado no
  E2E: 527 px de rolagem horizontal a 360 px; teste de layout incluido).

## Gates

- Python: `ruff check src tests`, `ruff format --check src tests`, `mypy`
  (259 arquivos) e `pytest` com PostgreSQL obrigatorio: 1056 aprovados, 4
  ignorados. Mutacoes manuais: trocar `own_application.user_id = :user_id` por
  `TRUE` faz o teste de isolamento falhar (a candidatura de B aparece para A);
  trocar o filtro de recomendacao por qualquer avaliacao da oportunidade, de
  qualquer usuario, tambem falha (A passa a ver a vaga recomendada por B).
- Isolamento do filtro de recomendacao (F22C-004, chamada 2): duas
  oportunidades compartilhadas com avaliacao de B preparada explicitamente
  como `recommended` e avaliacao de A na mesma oportunidade como
  `low_priority`; consulta literal `recommendation=recommended` com contagem
  e lista vazias para A, contagem 2 para B e paginacao completa (limite 1 e
  cursor) igual a contagem; o mesmo para `applied=true`.
- Frontend: `generate` e `export-openapi` com diff somente das tres operacoes
  e dos modelos novos, `typecheck`, 713 testes, `build` e `check:generated`.
  Depois da chamada 4 (somente teste): 715 testes e `typecheck`. Mutacoes
  manuais no `App` (painel recebendo `overviewRead?.value`,
  `sourcesRead?.value?.items` ou `overviewRead?.failed`, e contagem do menu
  lida de `overviewRead`) fazem os testes novos falharem; o `App` nao mudou.
- E2E local com dados ficticios (roteiros fora do repositorio): 20B
  `problems: []` (postings=4, decisions=1, applications=1, evaluations=6/6),
  com regiao escolhida por teclado e persistida, contagem da navegacao igual a
  lista filtrada em Recomendadas, Tenho interesse e Candidaturas, painel sem
  promessa de progresso e 360, 768, 961, 1024 e 1440 px sem rolagem horizontal
  em Perfil, Importar vaga, Oportunidades, Recomendadas e Candidaturas; 20C
  `problems: []`.

## Limitacoes

- Os estados de fonte sao globais do ambiente local; num SaaS com fontes por
  usuario a leitura precisara de escopo (fora deste incremento).
- A leitura de fontes nao distingue fonte habilitada de fonte removida ou
  desabilitada (F22C-003); distinguir exige expor o registro curado a API, em
  incremento proprio.
- Sem indice novo: desempenho medido apenas no volume do piloto.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 1 (plano) | `f3a8033f7041184febb67d8536fa311ec178b8a6..99f4b102a31e459f369e9d53639b8439f9708389` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: registro da 22B como `DONE` coerente; F22C-001 a F22C-004 (`IMPORTANT`) no plano; ledger `ledger-missao-22c` |
| 2 (candidato) | `c35d8a2..a5bd2d07ac448a018c77c30435f6bd9974836d14` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: escopo, joins, estados, fontes, grupos e contratos corretos; F22C-004 reaberto (`recommended` nao exercitado de forma deterministica) e F22C-005 (`IMPORTANT`, contagens antigas durante recarga e troca de principal) |
| 3 (delta) | `a5bd2d07ac448a018c77c30435f6bd9974836d14..99c19e1d72375fef424ef99b883f5feea806f03c` | `gpt-5.6-sol`, `high` | `PROCESS_FAILED` em 93 s (limite de uso da conta do Codex), sem parecer; chamada consumida; ledger `ledger-missao-22c` |
| 4 (delta) | `a5bd2d07ac448a018c77c30435f6bd9974836d14..664aaf673df89725e98f524ff3b65b863b59bce1` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: F22C-004 corrigido; implementacao do F22C-005 correta, mas a verificacao do `App` nao protegia as propriedades do painel (F22C-005 reaberto); registros documentais corretos; ledger `ledger-missao-22c-r2` |
| 5 (delta) | `664aaf673df89725e98f524ff3b65b863b59bce1..b2142470d3589e10b004b7c36e250464354ce7da` | `gpt-5.6-sol`, `high` | `APPROVED` sem findings: somente teste e registro, `App.tsx` identico, mutacoes simuladas quebram os testes novos; ledger `ledger-missao-22c-r2` |

## Findings

| Id | Severidade | Status | Resumo |
|---|---|---|---|
| F22C-001 | IMPORTANT | `FIXED` | Rotulos incompletos e `pending` chamado de nova avaliacao: um rotulo por estado, `pending` como "Aguardando avaliacao". |
| F22C-002 | IMPORTANT | `FIXED` | Codigo de erro "enumerado" sem valores: enum publico de categorias com mapeamento total e `unknown`, sem devolver o codigo interno. |
| F22C-003 | IMPORTANT | `FIXED` | Fontes atuais versus historicas indefinido: leitura declarada como estado registrado, textos ajustados, limitacao registrada. |
| F22C-004 | IMPORTANT | `FIXED` | Isolamento dos filtros novos sem teste: cenario PostgreSQL com oportunidade compartilhada e relacoes privadas de outro usuario. Reaberto na chamada 2 (recomendacao aceita de qualquer valor); corrigido com estado `recommended` preparado, consulta literal e paginacao completa. |
| F22C-005 | IMPORTANT | `FIXED` | Overview anterior visivel durante recarga e apos troca de principal: leituras escopadas por cliente e revisao (`scopedRead.ts`). Reaberto na chamada 4 (teste do `App` sem as propriedades do painel); corrigido com teste que exige as propriedades escopadas e proibe leitura direta dos estados brutos. |

## Proxima acao

Publicar a branch e confirmar o CI; depois registrar a 22C como `DONE`,
encerrar a intervencao de UI/UX e retomar a 10E sem ultrapassar o gate humano.
