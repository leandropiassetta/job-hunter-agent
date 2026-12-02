# Lever, Ashby e lista curada de fontes (20F, Etapa 10D)

- Status: `PLAN_REVIEW` (correcao de F20F-003 e F20F-004 autorizada; chamada 4)
- Branch: `agent/saas-mvp`
- Base: `925723a72141357bf8b1e964687b07a20c21ccf1` (20E publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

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

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-12-02-lever-ashby-curated-sources.md);
[ADR-0028](../adr/0028-lever-ashby-curated-sources.md). Os campos usados foram
conferidos na documentacao oficial publica da Lever
(`github.com/lever/postings-api`) e da Ashby
(`developers.ashbyhq.com/docs/public-job-posting-api`) em 2026-12-02.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 4 (delta de F20F-003 e F20F-004) | `ea9723cd73bc5b9d2275c7b6fd712043c26347d9..<candidato do handoff>` | `gpt-5.6-sol`, `high` | pendente; ledger `ledger-missao-20f-c4` |
| 3 (repeticao autorizada da 2) | `71061c5cc6c2684b26f037fbb393aeddfdf40940..ea9723cd73bc5b9d2275c7b6fd712043c26347d9` | `gpt-5.6-sol`, `medium` | `CHANGES_REQUESTED`: F20F-001, F20F-002 e F20F-005 resolvidos; F20F-003 reaberto (lock da chave somente na criacao, embora a chave tambem mude em atualizacoes); F20F-004 reaberto (definicao global de `CuratedSourceList` ainda no plano); registro da falha e da repeticao coerente; 110 s; 63.650 tokens; ledger `ledger-missao-20f-c3` |
| 2 (delta do plano) | `71061c5cc6c2684b26f037fbb393aeddfdf40940..74d068afac8cfa917c499a45b5ef4432cbce9a81` | `gpt-5.6-sol`, `medium` | status `PROCESS_FAILED`, sem parecer: `codex exited with code 1` por limite de uso da conta ("try again at 4:50 PM"); 4 s; sem tokens registrados; ledger `ledger-missao-20f` |
| 1 (plano e ADR-0028) | `925723a72141357bf8b1e964687b07a20c21ccf1..71061c5cc6c2684b26f037fbb393aeddfdf40940` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: regras de matching preservadas, mapeamentos conservadores, identidade e `isListed` da Ashby e lote retido coerentes; F20F-001 a F20F-005 (`IMPORTANT`); 351 s; 134.244 tokens; ledger `ledger-missao-20f` |

## Gates

Plano somente documentacao; gates de codigo nao se aplicam a este candidato.
`git diff --check` executado.

## Findings

| ID | Severidade | Disposicao |
|---|---|---|
| F20F-001 | `IMPORTANT` | Corrigido no ADR e no plano: completude declarada no lote (`complete_listing`), nunca deduzida da contagem; somente Greenhouse e Ashby, cujo contrato garante a listagem inteira, a declaram; a Lever pagina, recusa paginas sobrepostas e nunca infere ausencia. |
| F20F-002 | `IMPORTANT` | Corrigido: chave de duplicidade (`duplicate_key`) produzida por uma unica funcao da aplicacao e persistida na publicacao; o repositorio compara igualdade; testes de paridade memoria e PostgreSQL com caixa, acentos e espacos. |
| F20F-003 | `IMPORTANT` | Corrigido no plano e no ADR: protocolo unico de lock em todo caminho que grava publicacao compartilhada (identidade, chaves gravada e nova em ordem lexicografica, oportunidades); testes concorrentes de troca de chave contra criacao e de espera do lock. Reaberto na chamada 3: toda escrita de `duplicate_key` (atualizacao de publicacao existente, inclusive troca de chave) precisa do lock das chaves afetadas. Antes: lock transacional pela chave e escopo antes da busca e da escrita, e lock da linha da oportunidade em toda escrita; teste concorrente no PostgreSQL. |
| F20F-004 | `IMPORTANT` | Corrigido no plano: `CuratedSourceEnvelope` com tabelas brutas e `CuratedSourceEntry` usado somente por entrada; nenhuma validacao conjunta. Reaberto na chamada 3: a decisao 2 do plano ainda define `CuratedSourceList` com uniao discriminada e unicidade global, em conflito com a decisao 5. Antes: envelope validado a parte e cada entrada carregada e validada isoladamente, com erro proprio e sem rede; `source_id` repetido afeta somente as entradas envolvidas; envelope invalido vira um unico erro de fonte. |
| F20F-005 | `IMPORTANT` | Corrigido: `FeedWorkerConfig` versao 2 com `curated_sources`, versao 1 mantida deliberadamente com `greenhouse_sources`, campos exclusivos por versao e demais versoes recusadas. |

## Proxima acao

Revisao do delta de F20F-003 e F20F-004 pelo Codex (chamada 4 de 6, autorizada
pelo Product Owner). A implementacao comeca somente com o plano aprovado.

## Consumo

| Chamada | Escopo | Esforco | Tokens | Duracao |
|---|---|---|---|---|
| 1 | plano e ADR-0028 | `high` | 134.244 | 351 s |
| 2 | delta do plano | `medium` | 0 (falha por limite) | 4 s |
| 3 | repeticao da 2 | `medium` | 63.650 | 110 s |
