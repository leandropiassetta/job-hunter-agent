# Lever, Ashby e lista curada de fontes (20F, Etapa 10D)

- Status: `PLAN_REVIEW` (repeticao autorizada da chamada 2; chamada 3 apos 16:50)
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

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-12-02-lever-ashby-curated-sources.md);
[ADR-0028](../adr/0028-lever-ashby-curated-sources.md). Os campos usados foram
conferidos na documentacao oficial publica da Lever
(`github.com/lever/postings-api`) e da Ashby
(`developers.ashbyhq.com/docs/public-job-posting-api`) em 2026-12-02.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 3 (repeticao autorizada da 2) | `71061c5cc6c2684b26f037fbb393aeddfdf40940..<candidato do handoff>` | `gpt-5.6-sol`, `medium` | pendente; ledger `ledger-missao-20f-c3` |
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
| F20F-003 | `IMPORTANT` | Corrigido: lock transacional pela chave e escopo antes da busca e da escrita, e lock da linha da oportunidade em toda escrita; teste concorrente no PostgreSQL. |
| F20F-004 | `IMPORTANT` | Corrigido: envelope validado a parte e cada entrada carregada e validada isoladamente, com erro proprio e sem rede; `source_id` repetido afeta somente as entradas envolvidas; envelope invalido vira um unico erro de fonte. |
| F20F-005 | `IMPORTANT` | Corrigido: `FeedWorkerConfig` versao 2 com `curated_sources`, versao 1 mantida deliberadamente com `greenhouse_sources`, campos exclusivos por versao e demais versoes recusadas. |

## Proxima acao

Repeticao autorizada pelo Product Owner: chamada 3 (delta do plano) apos
16:50; 20F ate 5 chamadas. A implementacao comeca somente com o plano
aprovado (secao 5).

## Consumo

| Chamada | Escopo | Esforco | Tokens | Duracao |
|---|---|---|---|---|
| 1 | plano e ADR-0028 | `high` | 134.244 | 351 s |
| 2 | delta do plano | `medium` | 0 (falha por limite) | 4 s |
