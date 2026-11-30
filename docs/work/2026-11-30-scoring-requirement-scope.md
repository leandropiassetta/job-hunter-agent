# Escopo de requisitos no scoring

- Status: `BLOCKED` (Missao 16): orcamento de 3 chamadas esgotado com o plano
  ainda em `CHANGES_REQUESTED` (PLAN-003, ambiguidade de especificacao ja
  corrigida no texto e nao revisada); implementacao nao iniciada no repositorio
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
| 3 (plano, delta) | `550b68a5ad5665ec00f63fe9588a7c883a009b82..5d11b3e189ff34f057b293868b4ec99726f1ba1f` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: EXEC-001 encerrado; PLAN-003 aberto (unidade e fronteira da contagem ambiguas entre decisao e matriz); 57 s; 26.727 tokens; 3 comandos |

Todas as respostas foram validadas pela ferramenta (`ACCEPTED`); `ACCEPTED`
confirma o contrato, nao o merito. Cada finding foi reproduzido pelo executor.
O ledger da missao (`~/.local/state/job-hunter-agent/codex-review/`, fora do
repositorio, com copias preservadas dos ledgers das Missoes 13, 13B e 15)
recusa novas chamadas (3 de 3).

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| SCORE-001 | `IMPORTANT` | ver registro da Missao 15 | `PENDING` |
| SCORE-002 | `MINOR` | ver registro da Missao 15 | `PENDING` |
| PLAN-001 | `IMPORTANT` | Prefixo herdado pela lista dominava qualificador local posterior (`Nice to have: Java, Python is required` deixava Python opcional); reproduzido pelo executor no rascunho | `FIXED 550b68a5ad5665ec00f63fe9588a7c883a009b82`; encerrado pelo Codex na chamada 2 |
| PLAN-002 | `IMPORTANT` | Modo de cabecalho atravessava secao sem `:` (`Responsibilities`); reproduzido pelo executor no rascunho | `FIXED 550b68a5ad5665ec00f63fe9588a7c883a009b82`; encerrado pelo Codex na chamada 2 |
| PLAN-003 | `IMPORTANT` | Chamada 2: limites de 600 caracteres e 12 itens faziam o 13o item de lista opcional virar requisito estruturado (reproduzido: `Nice to have: <13 itens>, Python` resultava `REQUIRED`). Chamada 3: unidade e fronteira da contagem ambiguas entre a decisao 4 e a matriz | rodada 1 em `5d11b3e189ff34f057b293868b4ec99726f1ba1f` (transbordo conservador `UNDETERMINED`); rodada 2, somente textual, no commit que registra este bloqueio (unidade, fronteira 12/13 e lista sem qualificador definidas); `PENDING` de revisao |
| EXEC-001 | `IMPORTANT` | Identificado pelo executor ao validar o rascunho contra a matriz: com qualificador local prevalecendo, `No experience with Java or Python is required.` tornaria Python obrigatorio | `FIXED 5d11b3e189ff34f057b293868b4ec99726f1ba1f`; encerrado pelo Codex na chamada 3 |

## Consumo

Baseline (Missao 15, revisao retrospectiva sem plano previo): 140.190 tokens,
343 s, 33 comandos. Comparacoes somente entre chamadas de natureza equivalente.

| Chamada | Escopo | Tokens | Duracao | Comandos | Economia observada |
|---|---|---|---|---|---|
| 1 | plano (documento) com foco nos arquivos afetados | 76.226 | 242 s | 9 | foco dirigido evitou exploracao ampla; nao equivalente ao baseline (plano versus codigo historico) |
| 2 | delta do plano, esforco `medium` | 36.680 | 94 s | 2 | revisao incremental do delta custou 48% dos tokens da chamada 1 e ainda encontrou finding material |
| 3 | delta do plano, esforco `medium` | 26.727 | 57 s | 3 | delta menor, custo proporcional; encontrou ambiguidade real de especificacao |
| Total | 3 revisoes de plano | 139.633 | 393 s | 14 | tres revisoes custaram o mesmo que a revisao retrospectiva unica da Missao 15 (140.190 tokens, 33 comandos), mas nao sao tarefas equivalentes |

## Gates executados

- Documentos: `git diff --check`, ASCII e links relativos em cada commit do
  plano.
- Rascunho fora do repositorio (nao versionado, preservado em
  `~/.local/state/job-hunter-agent/missao-16-drafts/`): a matriz completa do
  plano, incluindo os casos das chamadas 1 a 3, passa no prototipo; oracao de
  8.800 caracteres sem pontuacao em 0,37 s.
- Nao executados: `ruff`, `mypy`, `pytest` e alembic sobre codigo novo, porque
  a implementacao nao foi iniciada sem plano aprovado (secoes 4 e 5 do
  workflow).

## Aprendizados

- Planos de heuristica textual convergem melhor com um prototipo executado
  contra a matriz antes da submissao: o prototipo revelou EXEC-001 e
  reproduziu PLAN-001 a PLAN-003 em segundos, sem custo de modelo. Destino:
  `docs/ENGINEERING_WORKFLOW.md`, secao 4, no proximo incremento documental
  autorizado.
- Fronteiras numericas na especificacao (limites, contagens) precisam de
  unidade e casos adjacentes explicitos (n e n+1) desde a primeira versao.
  Destino: mesmo destino.
- Um incremento com gatilho de revisao de plano consome tipicamente 4 chamadas
  (plano, delta do plano, candidato, delta do candidato); 3 chamadas deixam o
  candidato sem revisao se o plano exigir duas correcoes. Destino:
  `docs/CODEX_REVIEW.md` (orcamento recomendado) com DOC-001.
- Revisoes incrementais em esforco `medium`, com foco nos trechos alterados,
  custaram 26.727 a 36.680 tokens e 2 a 3 comandos e encontraram findings
  materiais; esforco `high` ficou reservado a primeira revisao do plano.
  Destino: `docs/CODEX_REVIEW.md` com DOC-001.
- A validacao deterministica do `init` recusou um SHA completo digitado
  incorretamente no registro antes de qualquer custo de modelo. Destino: este
  registro (caso pontual).

## Proxima acao

Decisao do Product Owner. Opcoes tecnicas, em ordem de recomendacao:

1. Autorizar novo ledger com 3 chamadas: delta do plano (PLAN-003, somente
   texto), candidato e delta do candidato.
2. Arbitrar PLAN-003 (secao 7 do workflow), como na Missao 13: aprovar o plano
   com a condicao de o Codex verificar a redacao junto com o candidato, e
   autorizar 2 chamadas (candidato e delta).

Em ambos os casos a implementacao parte do rascunho preservado, por TDD, com os
gates completos. Sem push, merge ou deploy.
