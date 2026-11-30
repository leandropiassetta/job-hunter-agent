# Escopo de requisitos no scoring

- Status: `PLAN_REVIEW` (Missao 16)
- Branch: `agent/saas-mvp`
- Base: `afe7da4a13b780544ba7e0cea79c8fbf45014fb0`
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Corrigir SCORE-001 e SCORE-002, confirmados na Missao 15
([registro](2026-11-30-scoring-retrospective-review.md)).

- 2026-11-30 (Missao 16): o Product Owner autorizou a correcao com plano
  revisado pelo Codex antes da implementacao, TDD, quality gates e ate 3
  chamadas reais pela ferramenta `codex_review` (plano, candidato e delta ou
  correcao do plano), timeout maximo de 600 s, ledger novo fora do repositorio
  e recuperavel apos reiniciar a sessao. Nao autorizou alterar a ferramenta,
  novas camadas de orquestracao, reconciliar o plano V2, iniciar a 10B, push,
  merge ou deploy.
- Os commits da Missao 15 (`ae29cc1`, `afe7da4`) nao foram publicados; a
  autorizacao da Missao 16 cobre a continuidade sobre eles, e a publicacao de
  ambos depende de autorizacao posterior.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-11-30-scoring-requirement-scope.md).

## Foco da revisao do plano

Correcao e completude das decisoes 2 a 9 frente a SCORE-001, SCORE-002,
ADR-0022 (revisao 3) e ADR-0012; riscos de propagacao indevida entre itens,
oracoes e secoes; se a matriz de aceite e suficiente; se o versionamento
(algoritmo 4, politica mantida na revisao 3) segue as regras de `AGENTS.md`.
Arquivos afetados: `src/job_hunter/scoring/job_requirements.py`,
`src/job_hunter/scoring/scorer.py`, `src/job_hunter/application/matching.py`,
`tests/unit/scoring/test_policy_revision_2.py`. A ferramenta
`src/codex_review/` esta fora do escopo.

## Gates

Plano: `git diff --check`, ASCII e links relativos. Gates de codigo no
candidato.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Parecer |
|---|---|---|---|
| 1 (plano) | `afe7da4a13b780544ba7e0cea79c8fbf45014fb0..<candidato do handoff>` | `gpt-5.6-sol`, `high` | pendente |

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| SCORE-001 | `IMPORTANT` | ver registro da Missao 15 | `PENDING` |
| SCORE-002 | `MINOR` | ver registro da Missao 15 | `PENDING` |

## Consumo

Baseline (Missao 15, revisao retrospectiva sem plano previo): 140.190 tokens,
343 s, 33 comandos. Comparacoes somente entre chamadas de natureza equivalente.

## Proxima acao

Chamada 1: revisao do plano.
