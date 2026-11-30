# Revisao retrospectiva do scoring da 10A

- Status: `DONE` (Missao 15, chamada 1 com `CHANGES_REQUESTED` sobre o scoring
  de `7eae9f1`); SCORE-001 e SCORE-002 corrigidos e aprovados no incremento
  [2026-11-30-scoring-requirement-scope](2026-11-30-scoring-requirement-scope.md),
  publicado com CI verde em `4500f71dd549dc9b2dea5f51d45ab70f6fdfedf5`
- Branch: `agent/saas-mvp`
- Base do runner: `791397e687c9f801f601bbb9ee4059cd7a236bae` (ultimo SHA
  publicado, CI verde)
- Candidato do runner: `ae29cc117781eecaf3ec252506699b10fa76b113`
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Revisao independente, pelo Codex, do scoring da Etapa 10A cujo commit
`7eae9f1` (politica revisao 3, `deterministic-scorer-3`) nao teve revisao
independente registrada. Incremento somente documental: nenhuma alteracao de
scoring, codigo, testes, schema ou configuracao.

- 2026-11-30 (Missao 15): o Product Owner autorizou a revisao retrospectiva com
  a ferramenta `python -m codex_review`, no maximo 2 chamadas reais ao Codex,
  timeout de 600 s por chamada, ledger fora do repositorio e sem repeticao
  automatica de chamadas que falharem. Correcoes confirmadas ficam para o
  proximo incremento autorizado. Nao autorizou alterar a ferramenta, reconciliar
  o plano V2, iniciar a 10B, alterar configuracoes globais, push, merge ou
  deploy.

## Dois intervalos distintos

| Intervalo | Papel |
|---|---|
| `6aeb6f60db60b7af16684ecfecc9ac591997fa42..7eae9f1e49a903c3a82e1031c2e1ae0a05d1e6ec` | alvo historico da revisao: um unico commit, `7eae9f1` |
| `791397e687c9f801f601bbb9ee4059cd7a236bae..<candidato do runner>` | intervalo Git exigido pela ferramenta; contem somente este registro e a "Execucao atual" do roadmap |

O codigo do produto em `HEAD` e identico ao de `7eae9f1`:
`git diff 7eae9f1..HEAD -- src/job_hunter config` e vazio; os commits
posteriores alteram somente documentos e a ferramenta `src/codex_review/`, fora
do escopo. Um finding sobre `7eae9f1` vale, portanto, para o estado atual.

Semantica do veredito desta revisao: `CHANGES_REQUESTED` se o scoring em
`7eae9f1` tiver finding `BLOCKING` ou `IMPORTANT`; `APPROVED` se nao tiver.
O SHA do candidato do runner nao e o SHA historico do scoring.

## Especificacao e criterios de referencia

- [ADR-0022](../adr/0022-scoring-v2-user-preferences.md), em especial a secao
  "Revisao 3 da politica" (especificacao de `7eae9f1`);
- [plano da 10A](../superpowers/plans/2026-11-27-etapa-10a-scoring-v2.md)
  (revisao 2; a revisao 3 nao tem plano proprio);
- [ADR-0007](../adr/0007-reproducible-scoped-matching.md),
  [ADR-0008](../adr/0008-transactional-matching-persistence.md) e
  [ADR-0012](../adr/0012-versioned-matching-invalidation.md);
- secoes "Produto", "Dados do candidato" e "Invariantes implementadas" de
  `AGENTS.md`;
- criterios de aceite da Etapa 10A e limitacoes conhecidas no `ROADMAP.md`.

Codigo principal: `src/job_hunter/scoring/` (`job_requirements.py`, `scorer.py`,
`preferences.py`, `location.py`, `normalization.py`, `signals.py`),
`src/job_hunter/application/matching.py`, `matching_projection.py`,
`src/job_hunter/config/models.py`, `config/business_rules.example.toml` e os
testes em `tests/unit/scoring/` e `tests/unit/application/`.

## Foco da revisao

1. Correcao das regras de matching e scoring.
2. Separacao entre objetivos profissionais (preferencias) e experiencia
   comprovada (evidencia curricular).
3. Competencias transferiveis e stack diferente sem eliminacao.
4. Requisitos obrigatorios, desejaveis e negados (`job_requirements.py`).
5. Normalizacao de tecnologias, cargos, localidades e idiomas.
6. Dados desconhecidos tratados como desconhecidos.
7. Preferencias sem exclusoes indevidas (contrato, salario, senioridade,
   modalidade, localidade, remoto Brasil sempre analisado).
8. Frescor e encerramento de vagas.
9. Reprodutibilidade e versionamento (revisao da politica, algoritmo, hash).
10. Invalidacao de matches apos a mudanca de algoritmo e politica.
11. Consistencia entre adaptadores em memoria e PostgreSQL.
12. Cobertura de testes e casos adversariais.
13. Aderencia as ADRs vigentes.

Alteracoes posteriores a `7eae9f1` so devem ser inspecionadas para decidir se
um finding historico ainda existe. Nao reabrir comportamento ja corrigido sem
evidencia concreta. Findings usam o prefixo `SCORE-`.

## Gates

Executados no `HEAD` `791397e687c9f801f601bbb9ee4059cd7a236bae` (codigo do
produto igual ao de `7eae9f1`), `.venv`, Python 3.12:

- `ruff check src tests`: sem ocorrencias;
- `ruff format --check src tests`: 213 arquivos formatados;
- `mypy src tests`: sem erros em 213 arquivos;
- `pytest` com `JOB_HUNTER_REQUIRE_POSTGRES_TESTS=1` e o banco
  `job_hunter_test`: 562 aprovados, 3 pulados (teste opcional do sandbox real
  do Codex);
- documentos deste registro: `git diff --check`, ASCII e links relativos.

Nao executados:

- `alembic upgrade head` e `alembic check`: sem migration nem modelo
  persistido;
- `sh -n`: nenhum script operacional alterado;
- CI: depende do push, nao autorizado nesta missao.

## Candidatos e pareceres

| Chamada | Intervalo do runner | Parecer |
|---|---|---|
| 1 | `791397e687c9f801f601bbb9ee4059cd7a236bae..ae29cc117781eecaf3ec252506699b10fa76b113` | status `ACCEPTED`, veredito `CHANGES_REQUESTED` sobre o scoring de `7eae9f1`; SCORE-001 `IMPORTANT`; 343 s; 140.190 tokens; `codex-cli 0.172.0`, `gpt-5.6-sol`, esforco `high`; preflight do sandbox aprovado; resposta revalidada pelo validador da ferramenta e recusada contra os SHAs historicos |

`ACCEPTED` confirma somente o contrato; o merito foi verificado pelo executor
(secao "Findings"). O revisor nao executou a suite (o clone nao contem `.venv`,
arquivo ignorado) e reproduziu a logica isoladamente; os gates acima cobrem a
suite. A chamada 2 nao foi usada: a correcao nao esta autorizada nesta missao.

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| SCORE-001 | `IMPORTANT` | `src/job_hunter/scoring/job_requirements.py:85` (`_positive_mentions`) avalia so o texto imediatamente antes e depois de cada termo; qualificadores de opcional, obrigatorio e negacao nao se propagam a lista coordenada, e as linhas 128-130 promovem a `REQUIRED` todo item `MENTIONED` de `job.requirements`. Reproduzido pelo executor com dados ficticios: requisito `Nice to have: Kotlin, Scala` gera lacuna obrigatoria de Scala; `No Kotlin or Scala experience is required.` gera lacunas obrigatorias das duas; ambos ligam `recommended_despite_stack_difference`; `Nice to have: Kotlin, advanced English.` na descricao reduz a prioridade de 80 para 74, muda a recomendacao de `high_priority` para `review` e exige revisao humana; o mesmo vale para fundamentos (`Nice to have: Kotlin, aws`). Viola a revisao 3 da ADR-0022 | confirmado; `PENDING`: correcao no proximo incremento autorizado |
| SCORE-002 | `MINOR` | Identificado pelo executor, nao avaliado pelo Codex: cabecalhos comuns de obrigatoriedade nao sao reconhecidos (`Required: Java`, `Requisitos obrigatorios: Python`, `Python is a must`), entao requisitos explicitos deixam de gerar lacuna. Parcialmente coberto pela limitacao conhecida da 10A ("formatos reconhecidos") | `PENDING`: avaliar junto com SCORE-001, no mesmo modulo |

Verificados pelo executor sem finding: invalidacao pela troca de algoritmo e
politica; hash de entrada sem o instante de reverificacao; guardas de catalogo
identicas nos adaptadores em memoria e PostgreSQL; projecao do scorer e consulta
do dashboard escolhem a mesma observacao corrente; objetivos de cargo fora do
texto de evidencia; contrato e salario comparaveis sem exclusao e sem misturar
pretensao e salario anunciado; remoto Brasil sempre analisado.

## Plano de correcao proposto

Sujeito a autorizacao; muda a politica de scoring, logo o plano passa pelo
Codex antes da implementacao (secao 5 do workflow).

1. Interpretar o escopo do qualificador sobre a lista coordenada inteira
   (prefixos como `Nice to have:`, `Required:`, `No ... experience`; sufixos
   como `are required`, `is a plus`, `not required`) em funcao unica usada por
   tecnologias, fundamentos e ingles.
2. Em `job.requirements`, herdar o contexto de um item que seja apenas
   cabecalho e promover a `REQUIRED` somente itens nao opcionais e nao negados.
3. Reconhecer os cabecalhos de SCORE-002 em portugues e ingles.
4. Testes adversariais parametrizados (descricao e requisitos estruturados,
   portugues e ingles) para tecnologias, fundamentos e ingles.
5. Novo algoritmo `deterministic-scorer-4`, nova revisao da politica se as
   regras mudarem e adendo na ADR-0022; a invalidacao existente reavalia os
   matches preservando o historico.

## Aprendizados

- Revisao retrospectiva com a ferramenta exige separar o alvo historico do
  intervalo do runner (`base` publicado e candidato com o handoff); o parecer
  fica vinculado ao runner e o registro define a semantica do veredito.
  Destino: este registro; vira regra em `docs/CODEX_REVIEW.md` no proximo
  incremento que alterar a ferramenta, junto com DOC-001.
- O clone isolado nao contem `.venv`, entao o revisor nao executa a suite e
  depende dos gates do executor. Destino: mesmo destino do item anterior.

## Proxima acao

Aguardar autorizacao do Product Owner para o incremento de correcao de
SCORE-001 e SCORE-002. Sem push nesta missao. Orcamento: 1 de 2 chamadas
usadas; o ledger da missao recusa nova revisao do mesmo candidato apos
`CHANGES_REQUESTED`.
