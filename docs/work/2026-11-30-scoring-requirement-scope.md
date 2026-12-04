# Escopo de requisitos no scoring

- Status: `DONE` (publicado com CI verde na Missao 17); `APPROVED` na Missao
  16G, chamada 12: candidato integrado final
  `1bff28ee743301a04d406cf8aaf6a5f448b30628`; codigo e testes identicos a
  `412367fa6270c87fe5b110ca97102778e9a76c87`, aprovado estruturalmente na
  chamada 11; a Missao 16 terminou `BLOCKED` com
  o orcamento de 3 chamadas esgotado e o plano em `CHANGES_REQUESTED`
- Branch: `agent/saas-mvp`
- Base: `afe7da4a13b780544ba7e0cea79c8fbf45014fb0`
- Implementacao: `6458d5842940ee80cc3959d5bcdd1ef49dae9658`
- Candidato atual: informado no handoff (commit que registra este handoff)
- Ultimo SHA aprovado: `1bff28ee743301a04d406cf8aaf6a5f448b30628` (Codex, chamada 12)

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
- 2026-11-30 (Missao 16C): o Product Owner autorizou 1 chamada adicional (total
  de 6 nas Missoes 16, 16B e 16C), revisao incremental de
  `1c7d6d9345385f56035146f67bbd0e2a4b848e54` ao candidato final com esforco
  `medium`, precedida de investigacao da causa raiz de PLAN-003 e de matriz
  adversarial sistematica; sem alterar o protocolo, push, merge ou deploy.
- 2026-11-30 (Missao 16D): o Product Owner autorizou 1 chamada adicional (total
  de 7 no incremento) sobre o candidato
  `ab57bbeed547cd52cd0bbae06968a95b22c5b744`, delta desde
  `1b0e82bc595b93718031897f48f4e74ce586ba42`, esforco `medium`, precedida da
  investigacao da anomalia de duracao da chamada 6; sem nova correcao pontual
  se PLAN-003 continuasse aberto.
- 2026-11-30 (Missao 16E): o Product Owner escolheu a alternativa 1
  (analisador estrutural unico, alcance ilimitado), autorizou ate 3 chamadas
  adicionais (total de 10: plano, candidato condicionado a aprovacao do plano e
  delta), exigiu modelo de referencia e testes aleatorios versionados,
  validacao do prototipo antes do plano e `caffeinate` durante a missao; aceitou
  a contestacao de DOC-002 mediante comprovacao deterministica, sem chamada
  exclusiva. Registrou tambem o requisito permanente de execucao autonoma
  prolongada (`AGENTS.md` e acao 5 do roadmap).
- 2026-11-30 (Missao 16G): o Product Owner autorizou a correcao
  exclusivamente documental das decisoes 10 e 11 do plano e uma chamada
  adicional (total de 12), esforco `low`, com foco estrito no delta documental,
  sem alterar codigo, testes ou arquitetura.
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

Rodada 5 (Missao 16C): matrizes acima; `ruff check`, `ruff format --check` e
`mypy` sem ocorrencias em 215 arquivos; `pytest` com PostgreSQL obrigatorio:
651 aprovados, 3 pulados; sonda de impacto da Missao 15 inalterada;
desempenho na oracao de 16.020 caracteres com 2.000 ocorrencias: 0,93 s
contra 0,87 s em `2c315a4` (o limite de 2 s do teste tem margem de cerca de 2x,
anterior a esta rodada).

Rodada 6 (sem revisao): TDD com o teste combinatorio vermelho em `1b0e82b` e
verde depois; `ruff check`, `ruff format --check` e `mypy` sem ocorrencias em
215 arquivos; `pytest` com PostgreSQL obrigatorio: 651 aprovados, 3 pulados;
sonda de impacto inalterada; desempenho inalterado (0,96 s na oracao de 16.020
caracteres).

Nao executados: `alembic upgrade head` e `alembic check` (sem migration nem
modelo persistido); `sh -n` (nenhum script alterado); CI (depende do push, nao
autorizado).

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Parecer |
|---|---|---|---|
| 1 (plano) | `afe7da4a13b780544ba7e0cea79c8fbf45014fb0..46f776aee3de517572203886b98f2c991acd773f` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: PLAN-001 e PLAN-002 `IMPORTANT`; versionamento (algoritmo 4, politica na revisao 3) aceito; 242 s; 76.226 tokens; 9 comandos |
| 2 (plano, delta) | `46f776aee3de517572203886b98f2c991acd773f..550b68a5ad5665ec00f63fe9588a7c883a009b82` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: PLAN-001 e PLAN-002 encerrados; PLAN-003 `IMPORTANT` novo; 94 s; 36.680 tokens; 2 comandos |
| 4 (candidato, Missao 16B) | `5d11b3e189ff34f057b293868b4ec99726f1ba1f..1b09f47948c064e300358c53cbb7c4cb50919a67` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: SCORE-001 e SCORE-002 confirmados como corrigidos; versionamento aceito; PLAN-003 aberto (contagem por lado); CAND-001 `IMPORTANT` novo; 275 s; 71.648 tokens; 11 comandos |
| 12 (delta documental, Missao 16G) | `412367fa6270c87fe5b110ca97102778e9a76c87..1bff28ee743301a04d406cf8aaf6a5f448b30628` | `gpt-5.6-sol`, `low` | status `ACCEPTED`, `APPROVED`: delta estritamente documental (`src`, `tests`, `config` e `pyproject.toml` identicos a base); decisoes 10 e 11 fieis a implementacao; criterios de aceite preservados; PLAN-003 encerrado; 50 s; 55.840 tokens; 4 comandos; runner PID 27173 e `codex` PID 27226, relogio de parede 56 s; resposta revalidada |
| 11 (delta, Missao 16F) | `d22c996756d85f95b4eb459d9eb6255531771a7f..412367fa6270c87fe5b110ca97102778e9a76c87` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: fusao linear, cursores monotonicos, duas passagens e teste 2x/3x aceitos; nenhuma regressao material; `ed70362` e `afe7da4` inspecionados sem erro que exija correcao (`ed70362` nao e estritamente somente de evidencias pela secao 11.2, por alterar o estado oficial no roadmap); PLAN-003 aberto pelo texto das decisoes 10 e 11; 140 s; 70.754 tokens; 8 comandos; runner PID 25514 e `codex` PID 25567, relogio de parede 147 s; resposta revalidada |
| 10 (candidato, Missao 16E) | `b96af91b13a69f1636a8336eacbdd5bfbd01fdf5..d22c996756d85f95b4eb459d9eb6255531771a7f` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: SCORE-001/002, PLAN-001/002 e EXEC-001 preservados; `AMBIGUOUS` nunca promovida; matriz de 28.512 casos e 4.000 amostras aleatorias reproduzidas pelo revisor sem divergencias; PLAN-003 aberto por linearidade e numero de passagens; 431 s; 99.935 tokens; 17 comandos; runner PID 20632 e `codex` PID 20688, relogio de parede 439 s; resposta revalidada |
| 9 (plano, delta, Missao 16E) | `e6a76558a07b6cfcf3d5eb6db22d0f88a7341f3b..b96af91b13a69f1636a8336eacbdd5bfbd01fdf5` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `APPROVED`: plano de simplificacao aprovado; PLAN-003 resolvido no plano; 85 s; 62.192 tokens; 5 comandos; runner PID 12585 e `codex` PID 12635, relogio de parede 90 s; resposta revalidada |
| 8 (plano, Missao 16E) | `ed703624b188dea0e5c0a2f025d4289446a2500e..e6a76558a07b6cfcf3d5eb6db22d0f88a7341f3b` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: analisador unico e requisito de execucao prolongada aceitos; PLAN-003 aberto (`, required` ignorado era promovido pelo padrao estruturado); 179 s; 89.775 tokens; 8 comandos; runner PID 11027 e `codex` PID 11074, relogio de parede 186 s; resposta revalidada |
| 7 (delta, Missao 16D) | `1b0e82bc595b93718031897f48f4e74ce586ba42..ab57bbeed547cd52cd0bbae06968a95b22c5b744` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: rodada 6 aceita como correcao pontual; PLAN-003 aberto pela duplicidade estrutural; DOC-002 `MINOR` novo (contestado); 157 s; 57.103 tokens; 9 comandos; executada sob `caffeinate -i` (relogio de parede 161 s); resposta revalidada pelo executor |
| 6 (delta, Missao 16C) | `1c7d6d9345385f56035146f67bbd0e2a4b848e54..1b0e82bc595b93718031897f48f4e74ce586ba42` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: PLAN-003 aberto (`Python, <12 itens>, required` resultava `REQUIRED` em vez de `UNDETERMINED`); 476 s; 83.582 tokens; 7 comandos; resposta revalidada pelo executor |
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
| PLAN-003 | `IMPORTANT` | Chamada 2: limites de 600 caracteres e 12 itens faziam o 13o item de lista opcional virar requisito estruturado (reproduzido: `Nice to have: <13 itens>, Python` resultava `REQUIRED`). Chamada 3: unidade e fronteira da contagem ambiguas entre a decisao 4 e a matriz | rodada 1 em `5d11b3e189ff34f057b293868b4ec99726f1ba1f` (transbordo conservador `UNDETERMINED`); rodada 2, somente textual, em `ccab31b48495e380593310bf2cde5d8e463b203d` (unidade, fronteira 12/13 e lista sem qualificador definidas); arbitrado pelo Product Owner na Missao 16B. Chamada 4: listas sem qualificador eram contadas por lado (6 partes antes e 6 depois resultavam `REQUIRED`), reproduzido pelo executor; rodada 3 em `1c7d6d9345385f56035146f67bbd0e2a4b848e54` (soma dos dois lados, testes para os tres consumidores). Chamada 5: sob transbordo bilateral um qualificador herdado ainda prevalecia (`Requirements: <7 itens>, Python, <6 itens>` resultava `REQUIRED`), reproduzido pelo executor; rodada 4 em `2c315a47bfc523ae2f45f9b6a2f9ec29b1d6dcf0` (sob transbordo somente qualificador local conta). Missao 16C: causa raiz identificada e rodada 5 em `1b0e82bc595b93718031897f48f4e74ce586ba42` (secao "Causa raiz de PLAN-003"). Chamada 6: a rodada 5 descontava um item para qualquer parte formada somente por qualificador, inclusive apos virgula; reproduzido pelo executor nas fronteiras 11/12/13; rodada 6 em `ab57bbeed547cd52cd0bbae06968a95b22c5b744` (desconto somente apos o conector `e` usado como verbo), aceita pelo Codex na chamada 7 como correcao pontual. Chamada 7: aberto pela causa estrutural (alcance e transbordo analisados por dois mecanismos); simplificacao estrutural escolhida pelo Product Owner (Missao 16E) e planejada em `e6a76558a07b6cfcf3d5eb6db22d0f88a7341f3b`. Chamada 8: o qualificador positivo apos virgula era ignorado e o padrao estruturado o promovia; reproduzido no prototipo para `required`, `mandatory`, `essential`, `obrigatorio`, `exigido`, `/ required` e `, and required`; corrigido no plano com a classe `AMBIGUOUS` (decisoes 2, 4 e 5) em `b96af91b13a69f1636a8336eacbdd5bfbd01fdf5`; plano aprovado na chamada 9; implementado em `05d2a3a7dad71e63373ec48d3da7bf5c41d4b841`. Chamada 10: `_structure` ordenava as fronteiras e fazia busca binaria por token (`O(n log n)`), `_classify` fazia tres passagens e o teste de escala usava 4x a entrada com limite de 8x, divergindo das decisoes 10 e 11 e do criterio 4; confirmado pelo executor; corrigido em `412367fa6270c87fe5b110ca97102778e9a76c87` (fusao linear dos fluxos ordenados com cursores monotonicos, duas passagens, teste com 2x a entrada e limite de 3x), aceito pelo Codex na chamada 11. Chamada 11: as decisoes 10 e 11 do plano ainda citam busca binaria e a ordem esquerda-direita seguida de direita-esquerda, oposta a implementacao; confirmado pelo executor; `FIXED 1bff28ee743301a04d406cf8aaf6a5f448b30628` (decisao 10: fusao linear e cursores que so avancam, sem busca binaria; decisao 11: primeira passagem da direita para a esquerda com os fechamentos, segunda da esquerda para a direita com as aberturas e a classificacao); encerrado pelo Codex na chamada 12 |
| DOC-002 | `MINOR` | Chamada 7: o registro declararia 14.210 e 17.052 combinacoes, e o Codex calculou 11.760 e 14.112 | `DISPUTED`: `len(_cases())` retorna 14.210 em `1b0e82b` e 17.052 em `ab57bbe`; o calculo do Codex usou 2 conectores na familia portuguesa, que tem 3 (`, `, ` e `, ` ou `). Arbitrado pelo Product Owner na Missao 16E: contestacao aceita pela comprovacao deterministica; encerrado sem chamada exclusiva |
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
| 6 | delta da causa raiz, esforco `medium` | 83.582 | 476 s | 7 | encontrou combinacao fora da matriz (qualificador apos virgula) |
| 7 | delta da rodada 6, esforco `medium` | 57.103 | 157 s | 9 | confirmou a correcao pontual e a duplicidade estrutural identificada pelo executor antes da chamada |
| 8 | plano de simplificacao, esforco `high` | 89.775 | 179 s | 8 | aprovou o desenho; achou ambiguidade promovivel |
| 9 | delta do plano, esforco `medium` | 62.192 | 85 s | 5 | `APPROVED` |
| 10 | candidato, esforco `high` | 99.935 | 431 s | 17 | reproduziu matriz e aleatorios; achou divergencias de complexidade em relacao ao texto do plano |
| Total Missao 16E | 3 chamadas | 251.902 | 694 s | 30 | |
| 11 | delta final, esforco `medium` | 70.754 | 140 s | 8 | aprovou o codigo; achou divergencia textual do plano |
| 12 | delta documental, esforco `low` | 55.840 | 50 s | 4 | `APPROVED` |
| Total do incremento | 12 chamadas | 789.931 | 2.299 s | 90 | todas as chamadas, exceto a 9 e a 12, encontraram findings; DOC-002 contestado e arbitrado |

## Causa raiz de PLAN-003 (Missao 16C)

As cinco rodadas corrigiram exemplos de uma unica classe: o alcance dos
qualificadores era calculado por uma gramatica de expressoes regulares, que
conhece qualificadores, verbos e conectores, enquanto o transbordo era contado
por divisao nos separadores, sem conhecer qualificadores. Os dois modelos
divergiam sempre que uma parte combinava item e qualificador ou que um token
era ambiguo, e cada rodada ajustou um deles sem alinhar o outro.

Matriz sistematica contra um modelo independente da decisao 4 (0 a 14 itens
antes e depois do termo, qualificadores de abertura e fechamento positivos e
negativos, verbos singular e plural, conectores `,`, `and`, `or`, `e`, `ou`,
texto livre e estruturado), executada no candidato
`2c315a47bfc523ae2f45f9b6a2f9ec29b1d6dcf0`:

| Familia | Combinacoes | Divergencias em `2c315a4` | Divergencias na rodada 5 |
|---|---|---|---|
| Ingles com cabecalhos e negacoes | 33.750 | 0 | 0 |
| Ingles sem dois-pontos (`Requires`, `Must have`, `Optional`, `Bonus points for`, `Exigimos`) | 24.300 | 864 | 0 |
| Portugues com verbo singular `e` (`e obrigatorio`, `e desejavel`) | 16.200 | 846 | 0 |
| Portugues plural e misto | 27.000 | 576 | 0 |
| Estruturais: cabecalhos com 5/11/12/13 itens, qualificador no meio da lista, `/` e `and/or`, ocorrencias repetidas | 19 verificacoes | 0 | 0 |

Todas as divergencias de `2c315a4` eram transbordo antecipado em um item
(`UNDETERMINED` falso na fronteira 11/12), nunca promocao a requisito: a
contagem tratava `Requires tool0` como item simples e o verbo `e` como
conector. Rodada 5: a contagem usa o mesmo vocabulario de qualificadores das
expressoes de alcance (`_ANY_OPENING`, `_ANY_CLOSING`), percorre as partes a
partir do termo e para no limite; uma parte que contem qualificador nao e
simples, e uma parte que e somente qualificador indica que o separador anterior
era verbo. O plano (decisao 4) explicita essa regra.

Rodada 6 (apos a chamada 6): a generalizacao da rodada 5 ("parte somente
qualificador indica verbo") so vale quando o separador consumido e o conector
`e`; com virgula o qualificador apenas encerra a sequencia. A contagem passou a
preservar os separadores. Nova familia na matriz: qualificador apos virgula
(`, required`, `, obrigatorio`), vermelha em `1b0e82b` e verde na rodada 6; as
101.250 combinacoes da investigacao continuam sem divergencias.

Teste permanente: `tests/unit/scoring/test_requirement_scope_matrix.py`, com o
modelo independente e 17.052 combinacoes na rodada 6 (14.210 na rodada 5) (contagens 0, 1, 2, 10, 11, 12 e 13
em cada lado, ingles e portugues), vermelho em `2c315a4` e verde na rodada 5,
alem de listas curtas de 1 a 3 itens.

## Anomalia de duracao da chamada 6 (Missao 16D)

Observacao do Product Owner: processos 99343 e 99347 ativos por mais de uma
hora, embora o parecer registre 476 s e o timeout seja 600 s.

Evidencias: reserva as 14:08:34Z e resultado as 15:11:58Z (63 min de relogio de
parede); preflight de cerca de 1 s (arquivos de 11:08:33 a 11:08:34, horario
local UTC-3); `pmset -g log` registra sono ocioso as 11:10:39, dark wakes de
45 s as 11:40:42 e 11:56:42 e despertar completo as 12:07:56; a resposta foi
gravada as 12:11:56. Tempo acordado estimado: 125 + 45 + 45 + 240 = 455 s,
compativel com os 476 s medidos.

Causa: o runner mede a duracao com `time.monotonic()` e limita a execucao com
`Popen.wait(timeout=...)`; no macOS esse relogio nao avanca com o sistema em
repouso. O timeout limita o tempo acordado, nao o tempo de parede. Nao houve
travamento no runner, no gerenciamento de subprocessos, no preflight nem na
retomada da sessao; os PIDs nao podem mais ser identificados (a ferramenta nao
os registra), mas o tempo de vida observado coincide com a janela da chamada.
Nao ha processos orfaos: nenhum processo `codex_review`, `codex exec` ou
`codex sandbox` ativo; os unicos processos `codex` sao da extensao do VS Code,
anteriores e alheios a ferramenta. Nao ha risco confirmado de bloqueio
indefinido com a maquina acordada (600 s mais a carencia).

Mitigacao aplicada sem alterar a ferramenta: a chamada 7 rodou sob
`caffeinate -i` (assercao por processo, sem configuracao global); relogio de
parede de 161 s para 156,6 s medidos. Proposta para um incremento futuro da
ferramenta, com DOC-001: prazo e duracao tambem por relogio de parede e
registro de PIDs.

## Avaliacao estrutural e simplificacao proposta (Missao 16D)

Antes da chamada 7 o executor concluiu que a causa raiz foi reduzida, nao
eliminada: o vocabulario de qualificadores e unico, mas a mesma lista ainda e
interpretada por dois analisadores, as expressoes de alcance (`_Opening`,
`_Closing`, com `_ITEM` e `_SEP` e retrocesso) e a contagem de transbordo
(`_plain_before`, `_plain_after`, com divisao nos separadores), e a regra do
verbo `e` existe nos dois. Validacao deterministica do candidato: 250.000
amostras aleatorias (duas sementes) contra um modelo independente da decisao 4,
com separador sorteado por intervalo, itens de 1 a 3 palavras e qualificador
ligado por espaco, virgula ou verbo, e as 101.250 combinacoes da Missao 16C:
nenhuma divergencia. A ausencia de divergencias mede o estado atual, mas nao
remove o risco estrutural apontado pelo Codex; os scripts dessa validacao estao
preservados fora do repositorio e ainda nao sao teste versionado.

Evidencia historica: as 6 rodadas de PLAN-003 ocorreram na interacao entre
limite, transbordo e alcance; o plano justifica os limites somente por
desempenho (decisao 4).

Alternativas:

1. **Analisador unico com alcance ilimitado (recomendada).** Tokenizar cada
   oracao uma vez (itens, separadores com o `e` ambiguo marcado,
   qualificadores com familia, posicao e numero gramatical, ocorrencias do
   termo), montar as cadeias de lista e decidir alcance e localidade sobre essa
   estrutura. Com varredura linear, os limites de 12 itens e 600 caracteres
   deixam de ser necessarios: o qualificador alcanca a lista inteira e
   transbordo e `UNDETERMINED` desaparecem. Remove a causa raiz e um conceito
   inteiro; exige reescrever a decisao 4 (mudanca da politica efetiva, com
   revisao do plano) e reimplementar o interior do modulo, mantendo a API
   publica, os consumidores e a versao `deterministic-scorer-4`, ainda nao
   publicada. Estimativa: 3 chamadas (delta do plano, candidato, delta).
2. **Analisador unico mantendo os limites.** A mesma estrutura tokenizada, com
   alcance e transbordo derivados dela e a semantica atual da decisao 4. Remove
   a duplicidade sem mudar a politica arbitrada, mas mantem o conceito de
   transbordo e a fronteira 11/12/13. Estimativa: 2 a 3 chamadas.
3. **Manter a implementacao atual** e versionar o modelo independente e a
   validacao aleatoria com semente fixa como teste permanente. Menor custo,
   mas a duplicidade permanece; exige arbitragem do Product Owner sobre
   PLAN-003.

Em qualquer alternativa, o modelo independente e a validacao aleatoria entram
como testes versionados e o candidato passa pela matriz completa antes da
revisao.

## Analisador estrutural unico (Missao 16E)

Prototipo validado fora do repositorio antes do plano:

- modelo de referencia da nova regra (alcance ilimitado, qualificador apos
  virgula somente restritivo) contra o prototipo: 50.000 amostras aleatorias
  com ate 14 itens por lado e 30.000 com ate 60 itens, sementes 16 e 2026,
  sem divergencias;
- os 18 casos novos da matriz do plano, sem divergencias;
- testes existentes contra o prototipo: 516 aprovados fora dos arquivos de
  escopo; em `test_requirement_scope.py`, 67 aprovados e 18 falhas, todas em
  casos que codificavam os limites de alcance (`UNDETERMINED` e transbordo
  bilateral), substituidos pela semantica ilimitada;
- sonda de impacto da Missao 15 inalterada;
- desempenho linear: 8.020, 16.020, 32.020 e 64.020 caracteres em 0,012,
  0,022, 0,054 e 0,093 s (o caso de 16.020 caracteres levava 0,93 s em
  `ab57bbe`).

Apos a chamada 8 (classe `AMBIGUOUS`), o prototipo foi revalidado contra o
modelo de referencia atualizado: 67.584 combinacoes (contagens 0, 1, 2, 10,
11, 12, 13 e 60 em cada lado, 11 aberturas, 12 fechamentos, 4 conectores,
descricao e estruturado) e 70.000 amostras aleatorias (sementes 16 e 2026,
listas de ate 14 e 60 itens), sem divergencias.

Simplicidade estrutural, medida contra `ab57bbe`:

| Medida | `ab57bbe` | Analisador unico |
|---|---|---|
| Padroes compilados | 28 | 11 |
| Funcoes | 19 | 13 |
| Funcoes que interpretam a lista | 8 | 2 (`_structure`, `_classify`) |
| Limites de alcance | 2 (12 itens, 600 caracteres) | 0 |
| Linhas sem brancos e comentarios | 393 | 424 |

O aumento de linhas vem das estruturas explicitas (elementos, aberturas e
fechamentos); a interpretacao da lista passa a ter uma unica definicao.

## Candidato da Missao 16E

Implementacao em `05d2a3a7dad71e63373ec48d3da7bf5c41d4b841`, a partir do
prototipo validado:

- TDD: com os testes novos e o codigo de `ab57bbe`, a coleta de
  `test_requirement_scope.py` falhou (`MentionStrength.AMBIGUOUS` inexistente) e
  os testes combinatorio e aleatorios falharam (3 testes); depois da
  implementacao, todos passam;
- modelo de referencia versionado em `tests/requirement_scope_model.py`,
  escrito a partir das decisoes 4 e 11, sem ler a implementacao;
- teste combinatorio `test_requirement_scope_matrix.py`: 28.512 combinacoes
  (contagens 0, 1, 2, 12, 13 e 60 em cada lado, 11 aberturas, 12 fechamentos,
  3 conectores, descricao e estruturado), com a contagem verificada pelo
  proprio teste;
- testes aleatorios `test_requirement_scope_random.py`: sementes 16 (3.000
  amostras, ate 14 itens) e 2026 (1.000 amostras, ate 60 itens);
- desempenho: 8.020, 16.020, 32.020 e 64.020 caracteres em 0,015, 0,027,
  0,065 e 0,099 s; o teste de escala compara o melhor de 3 execucoes com 4
  vezes a entrada (limite 8x, que separa linear de quadratico);
- sonda de impacto da Missao 15 inalterada;
- `ruff check`, `ruff format --check` e `mypy` sem ocorrencias em 217
  arquivos; `pytest` com PostgreSQL obrigatorio: 682 aprovados, 3 pulados;
- simplicidade no candidato: 11 padroes compilados (28 antes), 13 funcoes
  (19), 2 funcoes que interpretam a lista (8), nenhum limite de alcance (2),
  438 linhas sem brancos e comentarios (393).

Correcao apos a chamada 10 (sem revisao): fusao linear dos fluxos ordenados de
termos e qualificadores (`heapq.merge` de duas sequencias) e cursores
monotonicos para sobreposicao e fronteiras, sem ordenacao da oracao nem busca
binaria; `_classify` com duas passagens (fechamentos da direita para a
esquerda; aberturas e classificacao da esquerda para a direita); teste de
escala com o melhor de 5 execucoes e 2x a entrada, limite de 3x (criterio 4),
estavel em 5 execucoes isoladas e na suite. Medicao: 16.020, 32.020, 64.020 e
128.020 caracteres em 0,024, 0,043, 0,097 e 0,202 s. `ruff check`,
`ruff format --check` e `mypy` sem ocorrencias em 217 arquivos; `pytest` com
PostgreSQL obrigatorio: 682 aprovados, 3 pulados; sonda de impacto inalterada.
O teste de escala nao fica vermelho no codigo anterior, cujo custo pratico ja
era quase linear; a correcao e de conformidade com o plano.

Foco da revisao do candidato (chamada 10): fidelidade da implementacao ao plano
aprovado (decisoes 2, 4, 5, 10 e 11), ausencia de mecanismo paralelo de
interpretacao da lista, linearidade, regressoes das regras ja aprovadas e os
testes versionados.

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

## Propostas de melhoria permanente (Missao 16C)

Propostas para aprovacao especifica do Product Owner; o protocolo nao foi
alterado.

1. Investigar a classe inteira do defeito, nao somente o caso reportado: diante
   de um finding, enumerar os eixos que o produzem (aqui: lado, qualificador,
   verbo, conector, idioma, fronteira) e testar todas as combinacoes.
2. Testes parametrizados e combinatorios contra um modelo independente da
   especificacao antes de pedir nova revisao; o modelo deve vir do texto do
   plano, nao do codigo.
3. Causa raiz obrigatoria para finding recorrente: na segunda reabertura do
   mesmo id, registrar a causa estrutural antes de corrigir; aqui, dois modelos
   da mesma regra (gramatica e contagem) evoluindo separadamente.
4. Validacao adversarial antecipada: rodar a matriz combinatoria ja na
   submissao do plano e do candidato, reduzindo rodadas de correcao. A chamada
   6 mostrou o limite: a matriz so cobre os eixos enumerados; a forma de
   ligacao entre qualificador e lista (espaco, virgula, verbo) era um eixo
   ausente. Enumerar tambem os eixos sintaticos de ligacao.
5. Fonte unica para regras duplicadas: quando dois mecanismos precisarem da
   mesma regra (vocabulario de qualificadores), derivar ambos da mesma
   definicao.

## Execucao prolongada (Missao 16E)

A missao rodou sob `caffeinate -i` de escopo de missao (PID 7290, vinculado ao
processo da sessao), sem alterar configuracoes de energia; o registro de
inicio, fim, PIDs do runner e do `codex` e tempo de relogio de cada chamada
fica em `~/.local/state/job-hunter-agent/missions/missao-16e.jsonl`. As
duracoes medidas pela ferramenta coincidiram com o relogio de parede (179/186,
85/90 e 431/439 s), sem suspensao.

## Aprendizados do incremento (Missao 16F)

Recomendacoes para reduzir rodadas; nenhuma altera o protocolo sem aprovacao
especifica do Product Owner.

- Comecar pela estrutura: a heuristica de alcance nasceu como dois mecanismos
  (expressoes e contagem) e consumiu 7 rodadas de PLAN-003 antes da
  simplificacao; desenhar primeiro uma representacao unica do dado teria
  evitado a classe inteira.
- Prototipo e modelo de referencia antes do plano: na Missao 16E, o prototipo
  validado contra o modelo levou o plano a aprovacao em uma correcao.
- Especificar o resultado, nao o mecanismo: decisoes que descrevem detalhes de
  implementacao (busca binaria, ordem das passagens) envelhecem a cada
  correcao e geram findings puramente textuais; criterios observaveis
  (custo linear medido, numero de passagens, testes) bastam.
- Atualizar plano e codigo no mesmo commit sempre que uma correcao mudar algo
  que o plano descreve.
- Testar complexidade pelo criterio declarado (n contra 2n, limite 3x) desde o
  inicio, nao por uma variante.
- Commits que alteram `ROADMAP.md` nunca sao somente de evidencias: incluir
  esses commits no intervalo da proxima revisao.
- Orcamento observado: 11 chamadas e 734.091 tokens; com estrutura unica desde
  o inicio, a estimativa e de 3 a 4 chamadas (plano, candidato e um delta).

## Delta documental da Missao 16G

Alteracoes restritas ao texto das decisoes 10 e 11 do plano e a este registro.
Criterios de aceite e comportamento aprovado preservados. Verificacao
deterministica: `git diff 412367fa6270c87fe5b110ca97102778e9a76c87 -- src
tests config pyproject.toml` vazio; nenhum arquivo fora de `docs/` alterado
desde o candidato.

Foco da revisao (chamada 12): somente o delta documental
`412367fa6270c87fe5b110ca97102778e9a76c87..<candidato>`, isto e, a fidelidade
das decisoes 10 e 11 a implementacao revisada na chamada 11 e o commit de
evidencias `c0285d1`; as revisoes anteriores permanecem validas.

## Publicacao e CI

Derivado pela secao 11 do workflow (Missao 17, conferido na Missao 18):

- `git ls-remote --exit-code origin refs/heads/agent/saas-mvp`: codigo 0,
  `P = 4500f71dd549dc9b2dea5f51d45ab70f6fdfedf5`; `FETCH_HEAD` igual a `P`;
- `C = 1bff28ee743301a04d406cf8aaf6a5f448b30628` e ancestral estrito de `P`;
  `C..P` linear com 1 commit (`4500f71`), que altera somente este registro com
  parecer, status, disposicao de findings e consumo;
- CI relevante: workflow `Quality`, execucao `46462833070`, tentativa 1,
  `completed`/`success`.

## Proxima acao

Nenhuma. Incremento concluido (publicado com CI verde) e encerrado como `DONE`.
Os aprendizados foram consolidados nas secoes 12 a 16 de
`docs/ENGINEERING_WORKFLOW.md` (Missao 18).
