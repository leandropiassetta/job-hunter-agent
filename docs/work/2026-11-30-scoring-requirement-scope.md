# Escopo de requisitos no scoring

- Status: `PLAN_REVIEW` (Missao 16, rodada 3 do plano)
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

## Foco da revisao do plano (chamada 1)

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
| 1 (plano) | `afe7da4a13b780544ba7e0cea79c8fbf45014fb0..46f776aee3de517572203886b98f2c991acd773f` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: PLAN-001 e PLAN-002 `IMPORTANT`; versionamento (algoritmo 4, politica na revisao 3) aceito; 242 s; 76.226 tokens; 9 comandos |
| 2 (plano, delta) | `46f776aee3de517572203886b98f2c991acd773f..550b68a5ad5665ec00f63fe9588a7c883a009b82` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: PLAN-001 e PLAN-002 encerrados; PLAN-003 `IMPORTANT` novo; 94 s; 36.680 tokens; 2 comandos |
| 3 (plano, delta) | `550b68a5ad5665ec00f63fe9588a7c883a009b82..<candidato do handoff>` | `gpt-5.6-sol`, `medium` | pendente |

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| SCORE-001 | `IMPORTANT` | ver registro da Missao 15 | `PENDING` |
| SCORE-002 | `MINOR` | ver registro da Missao 15 | `PENDING` |
| PLAN-001 | `IMPORTANT` | Prefixo herdado pela lista dominava qualificador local posterior (`Nice to have: Java, Python is required` deixava Python opcional); reproduzido pelo executor no rascunho | `FIXED 550b68a5ad5665ec00f63fe9588a7c883a009b82`; encerrado pelo Codex na chamada 2 |
| PLAN-002 | `IMPORTANT` | Modo de cabecalho atravessava secao sem `:` (`Responsibilities`); reproduzido pelo executor no rascunho | `FIXED 550b68a5ad5665ec00f63fe9588a7c883a009b82`; encerrado pelo Codex na chamada 2 |
| PLAN-003 | `IMPORTANT` | Limites de 600 caracteres e 12 itens faziam o 13o item de lista opcional virar requisito estruturado; reproduzido pelo executor (`Nice to have: <13 itens>, Python` resultava `REQUIRED`) | corrigido no plano (decisao 4: transbordo conservador `UNDETERMINED`, contagem linear) e na matriz; revisao do delta na chamada 3 |
| EXEC-001 | `IMPORTANT` | Identificado pelo executor ao validar o rascunho contra a matriz: com qualificador local prevalecendo, `No experience with Java or Python is required.` tornaria Python obrigatorio | corrigido no plano (decisao 4: `required` de fechamento e predicado da negacao `No <noun>`); revisao do delta na chamada 3 |

## Consumo

Baseline (Missao 15, revisao retrospectiva sem plano previo): 140.190 tokens,
343 s, 33 comandos. Comparacoes somente entre chamadas de natureza equivalente.

| Chamada | Escopo | Tokens | Duracao | Comandos | Economia observada |
|---|---|---|---|---|---|
| 1 | plano (documento) com foco nos arquivos afetados | 76.226 | 242 s | 9 | foco dirigido evitou exploracao ampla; nao equivalente ao baseline (plano versus codigo historico) |
| 2 | delta do plano, esforco `medium` | 36.680 | 94 s | 2 | revisao incremental do delta custou 48% dos tokens da chamada 1 e ainda encontrou finding material |

## Proxima acao

Chamada 3, ultima do orcamento: revisao do delta do plano (PLAN-003 e
EXEC-001), esforco `medium`, conforme a autorizacao que permite usar a terceira
chamada para correcao do plano. Com `APPROVED`, implementar por TDD e executar os
gates; a revisao do candidato exigira nova autorizacao de chamadas. Sem
`APPROVED`, a missao para em `BLOCKED`.
