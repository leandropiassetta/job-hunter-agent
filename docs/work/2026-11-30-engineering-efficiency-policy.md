# Politica de eficiencia e autonomia da engenharia

- Status: `DONE` (publicado com CI verde); `APPROVED` na Missao 18, chamada 2
- Branch: `agent/saas-mvp`
- Base: `4500f71dd549dc9b2dea5f51d45ab70f6fdfedf5` (publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: `aa285bcb839144a9f07c865de9a9a50440368c23` (Codex, chamada 2)

## Objetivo e autorizacao

Consolidar os aprendizados das Missoes 13 a 17 em politica permanente de
engenharia, tornando o desenvolvimento mais economico, autonomo e confiavel,
sem reduzir garantias de seguranca e qualidade. Incremento somente documental.

- 2026-11-30 (Missao 18): o Product Owner autorizou incorporar ao workflow a
  politica de eficiencia, criterios de esforco e metricas, autonomia por lotes,
  continuidade operacional e aprendizado continuo; ate 3 chamadas ao Codex,
  timeout de 600 s; push e verificacao do CI apos `APPROVED`. Nao autorizou
  alterar codigo do produto ou a ferramenta `codex_review`, criar frameworks de
  orquestracao, reconciliar o plano V2, iniciar o roadmap, merge ou deploy.

## Especificacao e criterios de aceite

Sem plano separado: a mudanca e somente documental e nao aciona gatilho da
secao 5 do workflow (nao altera a sequencia do produto, ADR, schema ou
politica de scoring); o Codex avalia a especificacao junto com o candidato.

1. `docs/ENGINEERING_WORKFLOW.md` ganha as secoes 12 (eficiencia e qualidade),
   13 (esforco, modelo e metricas), 14 (autonomia por lotes), 15 (continuidade
   e recuperacao) e 16 (aprendizado continuo), e as secoes 4 e 10 apontam para
   elas.
2. Garantias preservadas: gatilhos da secao 5, quality gates, push somente apos
   `APPROVED`, merge, deploy, servicos, despesas e mudancas estrategicas sob
   autorizacao especifica; agentes nao removem as proprias restricoes.
3. Criterios de esforco objetivos; `low` nunca em seguranca, isolamento,
   segredos ou integridade; metricas indisponiveis nao sao estimadas; tokens
   nao equivalem a custo.
4. Lotes delimitados com condicoes de parada explicitas; sem lote vigente, cada
   incremento exige autorizacao propria.
5. Recuperacao sem duplicar chamadas nem presumir sucesso; evolucoes da
   ferramenta registradas para o incremento que a alterar, com DOC-001
   preservado.
6. `DONE` formal do incremento anterior e "Execucao atual" atualizada.
7. Nenhum arquivo de codigo, teste, configuracao ou da ferramenta alterado.

## Aprendizados consolidados e destino

| Aprendizado (evidencia) | Destino |
|---|---|
| Duas implementacoes da mesma regra geraram 7 rodadas de PLAN-003; o analisador unico resolveu a classe ([registro](2026-11-30-scoring-requirement-scope.md)) | secao 12: simplicidade e fonte unica |
| Prototipo e modelo independente revelaram EXEC-001 e levaram o plano da Missao 16E a aprovacao em uma correcao | secao 12 e passo 3 da secao 4 |
| Findings recorrentes so terminaram com causa raiz (Missao 16C) | secao 12 |
| Decisoes com detalhe de mecanismo geraram findings textuais (chamadas 10 e 11) | secao 12: especificacao por resultados |
| Commits que alteram `ROADMAP.md` ficaram fora de revisao (`ed70362`) | secao 12 |
| Deltas em `medium` e `low` custaram 26.727 a 70.754 tokens e acharam findings reais | secao 13 |
| Repouso do macOS estendeu a chamada 6 para 63 min de parede com 476 s medidos | secao 15, `docs/CODEX_REVIEW.md` e acao 5 do roadmap |
| SHAs digitados de memoria foram recusados ou corrigidos | secao 15 (evolucao) |

## Linha de base de consumo do Codex

Somente metricas disponiveis, extraidas dos ledgers (chamadas executadas pela
ferramenta; as chamadas 1 a 5 da Missao 13 sao anteriores a ela e estao no seu
registro). Tokens totais informados pelo CLI; entrada e saida separadas e
metricas do Claude nao estao disponiveis.

| Missao | Chamadas | Tokens | Duracao medida | Vereditos |
|---|---|---|---|---|
| 13 (chamada 6) e 13B | 3 | 192.379 | 604 s | `CHANGES_REQUESTED`, `BLOCKED`, `APPROVED` |
| 15 | 1 | 140.190 | 343 s | `CHANGES_REQUESTED` |
| 16 a 16G | 12 | 789.931 | 2.299 s | 10 `CHANGES_REQUESTED`, 2 `APPROVED` |
| Total | 16 | 1.122.500 | 3.246 s | |

Incremento de scoring: 12 chamadas, 9 intervencoes do Product Owner
(autorizacoes de missao e arbitragens), 7 rodadas de PLAN-003.

## Gates

Somente documental (secao 9): `git diff --check`, ASCII, links relativos,
lista de arquivos restrita ao escopo, preservacao das regras de `AGENTS.md`
(nao alterado) e consistencia entre os documentos. Resultados: `git diff
--check` sem ocorrencias; ASCII em todos os arquivos alterados; links relativos
e SHAs completos conferidos (`git cat-file`); arquivos alterados somente em
`docs/`.

Nao executados: `ruff`, `mypy`, `pytest` e alembic (nenhum codigo, teste ou
modelo alterado); CI depende do push apos `APPROVED`.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Parecer |
|---|---|---|---|
| 1 | `4500f71dd549dc9b2dea5f51d45ab70f6fdfedf5..20e1b53053a54acb8d1160d4b5d0f6bf63b0a8b8` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: EFF-001 a EFF-003 `IMPORTANT`; escopo somente documental confirmado; 254 s; 85.723 tokens; 13 comandos; runner PID 29796 e `codex` PID 29853, relogio de parede 262 s; resposta revalidada |
| 2 | `20e1b53053a54acb8d1160d4b5d0f6bf63b0a8b8..aa285bcb839144a9f07c865de9a9a50440368c23` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `APPROVED`: EFF-001 a EFF-003 resolvidos sem nova brecha; 84 s; 53.739 tokens; 5 comandos; runner PID 31315 e `codex` PID 31374, relogio de parede 91 s; resposta revalidada |

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| EFF-001 | `IMPORTANT` | A secao 13 remetia a um modelo validado que `docs/CODEX_REVIEW.md` nao identificava; os 17 `run_dir` da ferramenta registram `model: gpt-5.6-sol` | corrigido: modelo aprovado e procedimento de troca em `docs/CODEX_REVIEW.md` (Requisitos); `FIXED aa285bcb839144a9f07c865de9a9a50440368c23`, encerrado pelo Codex na chamada 2 |
| EFF-002 | `IMPORTANT` | A recuperacao exigia novo `init` sem obrigar `prior_calls` cumulativo, permitindo contornar o orcamento | corrigido: secao 15, passo 2 (ledger preservado, `prior_calls` cumulativo com reservas sem resultado, limite total, ampliacao somente com autorizacao registrada); `FIXED aa285bcb839144a9f07c865de9a9a50440368c23`, encerrado pelo Codex na chamada 2 |
| EFF-003 | `IMPORTANT` | O registro da Missao 15 estava `DONE` com "Proxima acao" obsoleta | corrigido: encerramento apontando o incremento sucessor; `FIXED aa285bcb839144a9f07c865de9a9a50440368c23`, encerrado pelo Codex na chamada 2 |

## Consumo

| Chamada | Escopo | Esforco | Tokens | Duracao | Comandos | Findings validos |
|---|---|---|---|---|---|---|
| 1 | candidato | `high` | 85.723 | 254 s | 13 | 3 (confirmados) |
| 2 | delta | `medium` | 53.739 | 84 s | 5 | 0 |
| Total | 2 chamadas | | 139.462 | 338 s | 18 | 3 |

Intervencoes do Product Owner: 1 (autorizacao da missao). Retrabalho: 1 rodada
de correcao. Metricas do Claude: indisponiveis no ambiente.

## Retrospectiva

- Os tres findings eram de consistencia entre documentos (fonte do modelo,
  contabilidade do ledger, registro encerrado); uma checagem cruzada das
  referencias normativas e das secoes "Proxima acao" de registros fechados
  antes da revisao teria evitado a rodada. Destino: secao 12 (validacao
  deterministica antes de IA), aplicada a documentos.
- O criterio de esforco da secao 13 foi corrigido para `high` antes da
  primeira chamada, por alterar regras de autorizacao; a revisao `high`
  encontrou os tres findings e o delta `medium` os confirmou resolvidos.

## Publicacao e CI

Derivado pela secao 11 do workflow (conferido na Missao 19):

- `git ls-remote --exit-code origin refs/heads/agent/saas-mvp`: codigo 0,
  `P = accf654b934246a7b7926368ee158957f2c17377`; `FETCH_HEAD` igual a `P`;
- `C = aa285bcb839144a9f07c865de9a9a50440368c23` e ancestral estrito de `P`;
  `C..P` linear com 1 commit (`accf654`), que altera somente este registro;
- CI relevante: workflow `Quality`, execucao `46465711969`, tentativa 1,
  `completed`/`success`.

## Proxima acao

Nenhuma. Incremento concluido (publicado com CI verde) e encerrado como `DONE`.
