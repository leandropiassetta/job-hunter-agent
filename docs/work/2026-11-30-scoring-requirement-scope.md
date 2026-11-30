# Escopo de requisitos no scoring

- Status: `BLOCKED` (Missao 16B): orcamento de 5 chamadas esgotado; a chamada 5
  manteve PLAN-003 aberto (qualificador herdado sob transbordo bilateral); a
  correcao foi implementada e verificada localmente, sem revisao independente; a Missao 16 terminou `BLOCKED` com
  o orcamento de 3 chamadas esgotado e o plano em `CHANGES_REQUESTED`
- Branch: `agent/saas-mvp`
- Base: `afe7da4a13b780544ba7e0cea79c8fbf45014fb0`
- Implementacao: `6458d5842940ee80cc3959d5bcdd1ef49dae9658`
- Candidato atual: informado no handoff (commit que registra este handoff)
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
- 2026-11-30 (Missao 16B): o Product Owner arbitrou PLAN-003 (secao 7 do
  workflow) e autorizou implementar o plano atualizado em
  `ccab31b48495e380593310bf2cde5d8e463b203d`, condicionado a confirmacao da
  redacao e do comportamento na revisao independente do candidato; a
  arbitragem nao equivale a aprovacao do Codex. Autorizou exatamente 2
  chamadas adicionais (revisao do candidato, incluindo a redacao final de
  PLAN-003 e o delta desde o ultimo plano revisado, e revisao das correcoes),
  novo ledger preservando o historico das 3 chamadas anteriores, sem push,
  merge ou deploy.
- Os commits da Missao 15 (`ae29cc1`, `afe7da4`) nao foram publicados; a
  autorizacao da Missao 16 cobre a continuidade sobre eles, e a publicacao de
  ambos depende de autorizacao posterior.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-11-30-scoring-requirement-scope.md).

## Foco da revisao do candidato (chamada 4)

Intervalo `5d11b3e189ff34f057b293868b4ec99726f1ba1f..<candidato>`: a redacao
final de PLAN-003 (`ccab31b48495e380593310bf2cde5d8e463b203d`, arbitrada pelo
Product Owner e ainda nao revisada) e a implementacao.

1. Redacao de PLAN-003 (decisao 4 do plano): unidade, fronteira 12/13 e lista
   sem qualificador; coerencia com a matriz e com `_overflows` em
   `src/job_hunter/scoring/job_requirements.py`.
2. Comportamento: `mention_strengths` e seus tres consumidores contra as
   decisoes 2 a 9 e a matriz; testes em
   `tests/unit/scoring/test_requirement_scope.py` (fronteiras com 11, 12 e 13
   itens).
3. Opcional nunca vira obrigatorio; negacoes e proibicoes nunca viram
   evidencia; nenhuma propagacao entre oracoes ou secoes.
4. Versionamento: `deterministic-scorer-4` em
   `src/job_hunter/application/matching.py`, politica mantida na revisao 3,
   invalidacao `ALGORITHM_CHANGED` (ADR-0012) e adendo na ADR-0022.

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

Plano: `git diff --check`, ASCII e links relativos.

Candidato (`6458d5842940ee80cc3959d5bcdd1ef49dae9658`, `.venv`, Python 3.12):

- TDD: com os testes novos e o codigo anterior, 27 testes da API publica
  falharam (matriz, ingles, fundamentos, impacto no scorer e versao do
  algoritmo); `MentionStrength` ainda nao existia. Depois da implementacao,
  todos passam.
- `ruff check src tests`: sem ocorrencias;
- `ruff format --check src tests`: 214 arquivos formatados;
- `mypy src tests`: sem erros em 214 arquivos;
- `pytest` com `JOB_HUNTER_REQUIRE_POSTGRES_TESTS=1` e o banco
  `job_hunter_test`: 633 aprovados, 3 pulados (teste opcional do sandbox real
  do Codex);
- sonda de impacto da Missao 15 (dados ficticios): ingles em lista opcional
  volta de 74 para 80 e `high_priority`, sem revisao humana, sem lacunas
  obrigatorias falsas e com `recommended_despite_stack_difference` falso;
- desempenho: oracao de 8.800 caracteres sem pontuacao abaixo de 0,4 s.

Delta da chamada 5 (rodada 3 de PLAN-003 e CAND-001): TDD com 2 testes
vermelhos antes da correcao (6 partes antes e 6 depois; tres consumidores);
`ruff check`, `ruff format --check` e `mypy` sem ocorrencias em 214 arquivos;
`pytest` com PostgreSQL obrigatorio: 639 aprovados, 3 pulados.

Rodada 4 de PLAN-003 (sem revisao): TDD com 4 testes vermelhos contra o codigo
anterior e verdes depois; `ruff check`, `ruff format --check` e `mypy` sem
ocorrencias em 214 arquivos; `pytest` com PostgreSQL obrigatorio: 647
aprovados, 3 pulados; sonda de impacto da Missao 15 inalterada (80,
`high_priority`, sem revisao nem lacunas falsas).

Nao executados: `alembic upgrade head` e `alembic check` (sem migration nem
modelo persistido); `sh -n` (nenhum script alterado); CI (depende do push, nao
autorizado).

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Parecer |
|---|---|---|---|
| 1 (plano) | `afe7da4a13b780544ba7e0cea79c8fbf45014fb0..46f776aee3de517572203886b98f2c991acd773f` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: PLAN-001 e PLAN-002 `IMPORTANT`; versionamento (algoritmo 4, politica na revisao 3) aceito; 242 s; 76.226 tokens; 9 comandos |
| 2 (plano, delta) | `46f776aee3de517572203886b98f2c991acd773f..550b68a5ad5665ec00f63fe9588a7c883a009b82` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: PLAN-001 e PLAN-002 encerrados; PLAN-003 `IMPORTANT` novo; 94 s; 36.680 tokens; 2 comandos |
| 4 (candidato, Missao 16B) | `5d11b3e189ff34f057b293868b4ec99726f1ba1f..1b09f47948c064e300358c53cbb7c4cb50919a67` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: SCORE-001 e SCORE-002 confirmados como corrigidos; versionamento aceito; PLAN-003 aberto (contagem por lado); CAND-001 `IMPORTANT` novo; 275 s; 71.648 tokens; 11 comandos |
| 5 (delta do candidato) | `1b09f47948c064e300358c53cbb7c4cb50919a67..1c7d6d9345385f56035146f67bbd0e2a4b848e54` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: CAND-001 encerrado; soma bilateral aceita; PLAN-003 aberto (qualificador herdado prevalecia sob transbordo bilateral); 113 s; 59.469 tokens; 7 comandos; resposta revalidada pelo executor |
| 3 (plano, delta) | `550b68a5ad5665ec00f63fe9588a7c883a009b82..5d11b3e189ff34f057b293868b4ec99726f1ba1f` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: EXEC-001 encerrado; PLAN-003 aberto (unidade e fronteira da contagem ambiguas entre decisao e matriz); 57 s; 26.727 tokens; 3 comandos |

Todas as respostas foram validadas pela ferramenta (`ACCEPTED`); `ACCEPTED`
confirma o contrato, nao o merito. Cada finding foi reproduzido pelo executor.
O ledger da missao (`~/.local/state/job-hunter-agent/codex-review/`, fora do
repositorio, com copias preservadas dos ledgers das Missoes 13, 13B e 15)
recusa novas chamadas (3 de 3).

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| SCORE-001 | `IMPORTANT` | ver registro da Missao 15 | `FIXED 6458d5842940ee80cc3959d5bcdd1ef49dae9658`; confirmado pelo Codex na chamada 4 |
| SCORE-002 | `MINOR` | ver registro da Missao 15 | `FIXED 6458d5842940ee80cc3959d5bcdd1ef49dae9658`; confirmado pelo Codex na chamada 4 |
| CAND-001 | `IMPORTANT` | `docs/ROADMAP.md` ainda registrava a Missao 16 bloqueada e nenhuma acao autorizada, divergindo do registro ativo | `FIXED 1c7d6d9345385f56035146f67bbd0e2a4b848e54`; encerrado pelo Codex na chamada 5 |
| PLAN-001 | `IMPORTANT` | Prefixo herdado pela lista dominava qualificador local posterior (`Nice to have: Java, Python is required` deixava Python opcional); reproduzido pelo executor no rascunho | `FIXED 550b68a5ad5665ec00f63fe9588a7c883a009b82`; encerrado pelo Codex na chamada 2 |
| PLAN-002 | `IMPORTANT` | Modo de cabecalho atravessava secao sem `:` (`Responsibilities`); reproduzido pelo executor no rascunho | `FIXED 550b68a5ad5665ec00f63fe9588a7c883a009b82`; encerrado pelo Codex na chamada 2 |
| PLAN-003 | `IMPORTANT` | Chamada 2: limites de 600 caracteres e 12 itens faziam o 13o item de lista opcional virar requisito estruturado (reproduzido: `Nice to have: <13 itens>, Python` resultava `REQUIRED`). Chamada 3: unidade e fronteira da contagem ambiguas entre a decisao 4 e a matriz | rodada 1 em `5d11b3e189ff34f057b293868b4ec99726f1ba1f` (transbordo conservador `UNDETERMINED`); rodada 2, somente textual, em `ccab31b48495e380593310bf2cde5d8e463b203d` (unidade, fronteira 12/13 e lista sem qualificador definidas); arbitrado pelo Product Owner na Missao 16B. Chamada 4: listas sem qualificador eram contadas por lado (6 partes antes e 6 depois resultavam `REQUIRED`), reproduzido pelo executor; rodada 3 em `1c7d6d9345385f56035146f67bbd0e2a4b848e54` (soma dos dois lados, testes para os tres consumidores). Chamada 5: sob transbordo bilateral um qualificador herdado ainda prevalecia (`Requirements: <7 itens>, Python, <6 itens>` resultava `REQUIRED`), reproduzido pelo executor; rodada 4 no commit que registra este bloqueio: sob transbordo somente qualificador local conta, com testes da fronteira 11/12 bilateral para os quatro prefixos e casos de qualificador local; `PENDING` de revisao |
| EXEC-001 | `IMPORTANT` | Identificado pelo executor ao validar o rascunho contra a matriz: com qualificador local prevalecendo, `No experience with Java or Python is required.` tornaria Python obrigatorio | `FIXED 5d11b3e189ff34f057b293868b4ec99726f1ba1f`; encerrado pelo Codex na chamada 3 |

## Consumo

Baseline (Missao 15, revisao retrospectiva sem plano previo): 140.190 tokens,
343 s, 33 comandos. Comparacoes somente entre chamadas de natureza equivalente.

| Chamada | Escopo | Tokens | Duracao | Comandos | Economia observada |
|---|---|---|---|---|---|
| 1 | plano (documento) com foco nos arquivos afetados | 76.226 | 242 s | 9 | foco dirigido evitou exploracao ampla; nao equivalente ao baseline (plano versus codigo historico) |
| 2 | delta do plano, esforco `medium` | 36.680 | 94 s | 2 | revisao incremental do delta custou 48% dos tokens da chamada 1 e ainda encontrou finding material |
| 3 | delta do plano, esforco `medium` | 26.727 | 57 s | 3 | delta menor, custo proporcional; encontrou ambiguidade real de especificacao |
| 4 | candidato (codigo, testes, plano arbitrado), esforco `high` | 71.648 | 275 s | 11 | foco no handoff; encontrou finding de comportamento (contagem por lado) e de estado documental |
| 5 | delta do candidato, esforco `medium` | 59.469 | 113 s | 7 | delta pequeno; encontrou interacao nao testada entre transbordo e heranca |
| Total Missao 16 | 3 revisoes de plano | 139.633 | 393 s | 14 | tres revisoes custaram o mesmo que a revisao retrospectiva unica da Missao 15 (140.190 tokens, 33 comandos), mas nao sao tarefas equivalentes |
| Total Missao 16B | candidato e delta | 131.117 | 388 s | 18 | revisao de codigo comparavel a Missao 15 (revisao de codigo de scoring): 71.648 tokens e 11 comandos contra 140.190 e 33, com escopo menor e foco dirigido |
| Total 16 e 16B | 5 chamadas | 270.750 | 781 s | 32 | todas as chamadas encontraram findings materiais confirmados |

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
  incorretamente no registro antes de qualquer custo de modelo. Na Missao 16B
  o mesmo erro se repetiu e foi corrigido conferindo todo SHA completo dos
  registros com `git cat-file` antes do commit. Destino: este registro; a
  conferencia pode virar gate documental se o Product Owner aprovar.
- Uma chamada somente documental pode ser evitada quando a questao for
  validavel com seguranca na revisao do candidato: a redacao final de PLAN-003
  foi arbitrada e verificada junto com a implementacao. Destino: este registro;
  mudancas gerais no protocolo dependem de aprovacao especifica.

## Aprendizados consolidados (Missoes 16 e 16B)

Recomendacoes operacionais; nenhuma altera o protocolo sem aprovacao
especifica do Product Owner.

- Validar prototipo e matriz antes de revisar heuristicas: o prototipo
  reproduziu cada finding em segundos e revelou EXEC-001 sem custo de modelo.
- Especificar limites numericos com unidade, direcao da contagem e casos
  adjacentes (n e n+1) em cada interacao: PLAN-003 precisou de 4 rodadas porque
  unidade, lados da contagem e interacao com heranca foram definidos em
  sequencia. Matrizes de fronteira devem combinar cada limite com cada regra
  de precedencia (local, herdado, transbordo).
- Selecionar esforco pelo risco: `high` na primeira revisao do plano e do
  candidato; `medium` em deltas pequenos, que custaram de 26.727 a 59.469
  tokens e encontraram findings materiais em todas as chamadas.
- Priorizar revisoes incrementais com foco dirigido aos arquivos alterados: a
  revisao do candidato usou metade dos tokens e um terco dos comandos da
  revisao retrospectiva da Missao 15.
- Evitar chamada somente documental quando a questao for verificavel na
  revisao do candidato: a arbitragem de PLAN-003 permitiu verificar redacao e
  comportamento juntos.
- Orcamento observado: incremento com revisao de plano obrigatoria e
  heuristica com limites consumiu 5 chamadas sem convergir; 6 chamadas
  (plano, 2 deltas de plano, candidato, 2 deltas) teriam bastado com os
  findings observados.
- Conferir todo SHA completo dos registros com `git cat-file` antes do commit:
  dois SHAs digitados de memoria foram recusados ou corrigidos.

## Proxima acao

Decisao do Product Owner. A correcao de PLAN-003 (rodada 4) esta no commit que
registra este bloqueio, com gates verdes, e precisa de 1 chamada de revisao do
delta `1c7d6d9345385f56035146f67bbd0e2a4b848e54..<commit deste registro>`
(esforco `medium`) para obter o parecer final. Sem push, merge ou deploy.
