# Bootstrap do workflow multiagente

- Status: `READY_FOR_REVIEW` (rodada 2)
- Branch: `agent/saas-mvp`
- Base: `f1c74ea561b756cdbfbf10547d774c3423d288d1`
- Candidato atual: informado no handoff (o commit que introduz esta versao do
  registro)
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Estabelecer a colaboracao entre Claude Code (executor), Codex (revisor
independente) e Product Owner, com memoria compartilhada versionada e sem
alterar comportamento do produto.

- 2026-11-28: o Codex aprovou (`APPROVED`) a proposta de workflow, apresentada
  em texto e sem SHA.
- 2026-11-28: o Product Owner autorizou o bootstrap documental, restrito a
  `docs/ENGINEERING_WORKFLOW.md`, este registro, `AGENTS.md`,
  `docs/ROADMAP.md`, `docs/ARCHITECTURE.md` e `docs/PRODUCT_SPEC.md`. Sem
  `CLAUDE.md`, pois o ambiente ja carrega `AGENTS.md`. Push somente apos
  parecer do Codex.
- 2026-11-30: o Product Owner autorizou a correcao dos findings I-01, I-02,
  I-03 e M-01 no mesmo escopo.

## Criterios de aceite

1. Somente os seis arquivos autorizados mudam em relacao a base.
2. `AGENTS.md` deixa de registrar status de etapas e preserva todas as regras,
   inclusive as que estavam em "Estado atual".
3. Estado e proxima acao ficam somente na secao "Execucao atual" do
   `ROADMAP.md`; ARCHITECTURE e PRODUCT_SPEC apontam para ele.
4. `ENGINEERING_WORKFLOW.md` cobre papeis, fontes de verdade, recuperacao de
   contexto, ciclo de 14 passos, gatilhos de revisao do plano, handoff,
   validade do parecer, findings, Git, quality gates e conclusao pelo CI.
5. Documentos em ASCII, sem caminhos locais e com links validos.

## Candidatos e pareceres

| Rodada | Intervalo | Parecer |
|---|---|---|
| 1 | `f1c74ea561b756cdbfbf10547d774c3423d288d1..53e65772df0903d83274e6738f86950373c30753` | Codex: `CHANGES_REQUESTED` (emitido como `CHANGES_REQUIRED`) |
| 2 | `53e65772df0903d83274e6738f86950373c30753..<candidato do handoff>` | pendente |

Commits da rodada 1: `docs: keep project status only in the roadmap` e
`docs: add multi-agent engineering workflow`. Commits da rodada 2:
`docs: define CI-based completion in the engineering workflow` e
`docs: address bootstrap review findings`.

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| I-01 | `IMPORTANT` | `ENGINEERING_WORKFLOW.md` secao 10 condicionava o `DONE` ao incremento seguinte e a secao 3 nao derivava a conclusao com CI verde | `FIXED` na rodada 2: secao 3 passo 5 e secao 11 |
| I-02 | `IMPORTANT` | Nenhuma regra para CI pendente, vermelho, transitorio ou impossivel de consultar | `FIXED` na rodada 2: secao 11 |
| I-03 | `IMPORTANT` | `PRODUCT_SPEC.md` secao 2 citava "Fase 2, Incrementos 3.1 e 3.2 e Etapas 1 a 8" e listava o que faltava entregar | `FIXED` na rodada 2: secao 2 virou "Capacidades implementadas" e aponta para o ROADMAP |
| M-01 | `MINOR` | `AGENTS.md` amarrava o manifesto a ADR de infraestrutura e misturava infraestrutura e IA, enquanto o ADR-0020 amarra as restricoes ao aceite local | `FIXED` na rodada 2: um bullet ate o aceite e outro com as decisoes separadas depois dele |

Os itens retirados da lista do PRODUCT_SPEC seguem citados no texto e
cobertos pelo ROADMAP: deduplicacao (Etapas 7 e 10D), heartbeat, metricas,
alertas e revalidacao HTTP (8A e 8B), matching automatico (10C), novas fontes
(10D), Playwright (12) e envio (14).

## Validacao documental dos cenarios de CI

| Cenario | Regra aplicada (`ENGINEERING_WORKFLOW.md` secao 11) |
|---|---|
| Aprovado, ainda nao publicado | registrar o parecer, se faltar, e publicar |
| Publicado, CI pendente | aberto; aguardar; nenhum incremento posterior inicia |
| Publicado, CI verde, sem proximo incremento autorizado | concluido sem commit; aguardar o Product Owner; `DONE` no proximo commit previsto |
| Publicado, CI vermelho | aberto e bloqueado; investigar antes de corrigir |
| CI impossivel de consultar | nao verificado; nao presumir sucesso; informar o Product Owner |
| Correcao material apos falha do CI | novo commit, gates locais e revisao do delta antes de novo push |

## Gates

Executados na rodada 2:

- `git diff --check f1c74ea..HEAD`: sem ocorrencias;
- `git diff --name-only f1c74ea..HEAD`: somente os seis arquivos autorizados;
- links relativos e caminhos citados entre crases resolvidos;
- busca por caracteres nao ASCII e por caminhos locais: sem ocorrencias;
- comparacao linha a linha das regras de `AGENTS.md` com a base e com o
  ADR-0020.

Nao executados:

- Ruff, MyPy, Pytest e PostgreSQL: incremento somente documental, conforme
  autorizacao;
- CI: depende do push, que aguarda o parecer;
- recuperacao de contexto em sessao nova: sugerida ao Codex durante a revisao.

## Aprendizados

- Status repetido em varios documentos divergiu (ARCHITECTURE e PRODUCT_SPEC
  ainda citavam o inicio da 10A). Destino: regra em `AGENTS.md` e secao
  "Execucao atual" do roadmap.
- O ledger local do Superpowers citava como especificacao um plano fora do
  repositorio. Destino: `ENGINEERING_WORKFLOW.md`, secao 2.
- A conclusao de um incremento precisa ser derivavel do Git e do CI, sem
  depender de commit futuro. Destino: `ENGINEERING_WORKFLOW.md`, secao 11.
- Ao realocar regras, converter fatos datados em regras exige conferir o limite
  temporal na ADR de origem. Destino: este registro (caso pontual, sem regra
  nova).
- O commit `7eae9f1` (politica revisao 3) nao tem revisao independente
  registrada. Destino: proxima acao planejada no roadmap.
- O Codex CLI desta maquina nao executa (binario nativo ausente); a automacao
  futura da revisao depende de reinstala-lo. O uso manual pelo Codex.app nao e
  afetado. Fato do ambiente, sem regra no repositorio.

## Proxima acao

Aguardar o parecer do Codex sobre o delta da rodada 2. Com `APPROVED`: registrar
o parecer neste arquivo em commit somente de evidencias, fazer push e derivar a
conclusao pela secao 11 do workflow.
