# Revisao retrospectiva do scoring da 10A

- Status: `READY_FOR_REVIEW` (Missao 15)
- Branch: `agent/saas-mvp`
- Base do runner: `791397e687c9f801f601bbb9ee4059cd7a236bae` (ultimo SHA
  publicado, CI verde)
- Candidato do runner: informado no handoff (commit que introduz este registro)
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
| 1 | `791397e687c9f801f601bbb9ee4059cd7a236bae..<candidato do runner>` | pendente |

## Findings

Nenhum ate a chamada 1.

## Proxima acao

Chamada 1: revisao retrospectiva pela ferramenta. Validar o parecer, confirmar
cada finding e registrar as evidencias sem alterar o scoring; aguardar
autorizacao do Product Owner para o incremento de correcao.
