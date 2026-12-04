# 22C - Indicadores e leituras novas na API (UI/UX da 10E)

- Status: `PLANNING` (plano em revisao)
- Branch: `agent/saas-mvp`
- Base: informada no handoff (22B concluida: ultimo SHA aprovado `b4956f7`
  mais o commit somente de evidencias `f3a8033`, CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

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

### `GET /api/v1/sources` (estado do monitoramento)

- Leitura de `source_sync_states`, estado operacional compartilhado de fontes
  publicas curadas: `source_id`, `last_attempt_at`,
  `last_remote_success_at`, `last_data_change_at`, `next_allowed_at`,
  `consecutive_failures` e `last_error_code` (codigo enumerado; nunca
  mensagem, cursor, ETag, `last_modified` ou id de job).
- Nao contem dado de usuario; exige autenticacao como as demais.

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
  com visita anterior conhecida), avaliacoes por estado com rotulos honestos
  (avaliadas, aguardando nova avaliacao, sem avaliacao, falharam), e
  monitoramento por fonte (ultima coleta bem-sucedida, proxima permitida,
  falhas consecutivas com o codigo em "detalhes tecnicos"). Nenhuma barra de
  progresso ou estimativa.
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
- API: 401 sem principal nas tres leituras; 422 para `new_since` sem fuso;
  grupos iguais aos da politica carregada; schemas no OpenAPI.
- Frontend: contagem ausente enquanto carrega e apos falha, rotulos dos
  estados, painel sem visita anterior, grupos por nome com id desconhecido
  preservado, preservacao exata de `accepted_location_group_ids`, filtros na
  navegacao; E2E 20B e 20C adaptados (fora do repositorio).

## Limitacoes

- Os estados de fonte sao globais do ambiente local; num SaaS com fontes por
  usuario a leitura precisara de escopo (fora deste incremento).
- Sem indice novo: desempenho medido apenas no volume do piloto.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 1 (plano) | informado no handoff | `gpt-5.6-sol`, `high` | pendente; ledger `ledger-missao-22c`; limite 4 |

## Findings

Nenhum ate o momento.

## Proxima acao

Revisao do plano pelo Codex (chamada 1 de 4).
