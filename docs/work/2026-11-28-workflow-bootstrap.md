# Bootstrap do workflow multiagente

- Status: `APPROVED`
- Branch: `agent/saas-mvp`
- Base: `f1c74ea561b756cdbfbf10547d774c3423d288d1`
- Candidato aprovado: `5e77e09922793abe68c47e54619b661b0aeb613e`
- Ultimo SHA aprovado: `5e77e09922793abe68c47e54619b661b0aeb613e` (Codex, rodada 4)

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
- 2026-11-30: o Product Owner autorizou a segunda rodada de correcao de I-01 e
  I-02, limitada aos pontos N-01 a N-04.
- 2026-11-30: arbitragem do Product Owner apos a segunda rodada: aceitou o
  N-02 apontado pelo Codex no candidato
  `088a54c4daa02d399e8bb9f8d96f32f60f63e72b` e autorizou, em carater
  excepcional, correcao pontual da secao 11.2 e deste registro.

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
| 2 | `53e65772df0903d83274e6738f86950373c30753..2d57b600793ef8bd284eace73cf9e4d7dc5fca0c` | Codex: `CHANGES_REQUESTED`; I-03 e M-01 encerrados |
| 3 | `2d57b600793ef8bd284eace73cf9e4d7dc5fca0c..088a54c4daa02d399e8bb9f8d96f32f60f63e72b` | Codex: `CHANGES_REQUESTED` (N-02); arbitrado pelo Product Owner |
| 4 | `088a54c4daa02d399e8bb9f8d96f32f60f63e72b..5e77e09922793abe68c47e54619b661b0aeb613e` | Codex: `APPROVED`; todos os findings encerrados |

Commits da rodada 1: `docs: keep project status only in the roadmap` e
`docs: add multi-agent engineering workflow`. Commits da rodada 2:
`docs: define CI-based completion in the engineering workflow` e
`docs: address bootstrap review findings`. Commits da rodada 3:
`docs: verify remote publication and CI run before completion` e
`docs: record second round of bootstrap fixes`. Commit da rodada 4:
`docs: require per-commit patch inspection for evidence commits`.

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| I-01 | `IMPORTANT` | Conclusao dependia do incremento seguinte; na rodada 2, N-01 (estado remoto lido de `origin/<branch>`) e N-02 (integridade do publicado verificada so por nomes de arquivos) | `FIXED` pelo executor na rodada 3; N-02 corrigido na rodada 4 apos arbitragem do PO (patch individual de cada commit): secoes 11.1 e 11.2; encerrado pelo Codex na rodada 4 |
| I-02 | `IMPORTANT` | Sem regra para CI pendente ou vermelho; na rodada 2, N-03 (execucao do CI nao definida) e N-04 (autorizacao do PO podia iniciar incremento com CI vermelho) | `FIXED` pelo executor na rodada 3: secoes 11.3 e 11.4 e passo 14 da secao 4; encerrado pelo Codex na rodada 4 |
| I-03 | `IMPORTANT` | `PRODUCT_SPEC.md` secao 2 repetia status de etapas | `FIXED` na rodada 2; encerrado pelo Codex |
| M-01 | `MINOR` | Regra de infraestrutura em `AGENTS.md` sem o limite temporal do ADR-0020 | `FIXED` na rodada 2; encerrado pelo Codex |

A rodada 4 e a correcao excepcional autorizada pela arbitragem do Product
Owner, restrita ao N-02. Nova divergencia volta ao Product Owner (secao 7 do
workflow).

## Validacao documental dos cenarios

| Cenario | Regra aplicada (`ENGINEERING_WORKFLOW.md`) |
|---|---|
| Branch remota excluida com referencia local obsoleta | 11.1: `ls-remote` retorna 2 e `origin/<branch>` nao e evidencia; nao publicado; 11.4: consultar o PO antes de publicar |
| Falha na consulta remota | 11.1: codigo diferente de 0 e 2 ou falha no fetch; nao verificado |
| Branch remota divergente | 11.1: nenhum e ancestral do outro; 11.4: parar e informar o PO |
| Candidato aprovado ainda nao publicado | 11.1: `P` ancestral estrito de `C`; 11.4: registrar parecer e publicar |
| Publicacao com commit somente de evidencias | 11.1 e 11.2: conteudo de `C..P` restrito ao registro; publicado; CI avaliado para `P` |
| Publicacao com alteracao material nao revisada | 11.2: nao verificado; 11.4: parar e revisar o delta |
| Um commit altera materialmente um criterio de aceite e outro restaura o conteudo | 11.2: o patch individual do primeiro commit nao e somente de evidencias; diff acumulado neutro nao preserva o parecer; revisar o delta |
| Intervalo `C..P` com merge ou commit nao comprovavel | 11.2: a excecao nao se aplica; revisar o delta |
| CI verde seguido de execucao relevante com falha | 11.3: vale a mais recente sem filtro de resultado; vermelho |
| CI pendente, ausente ou nao verificavel | 11.3: pendente ou nao verificado; 11.4: aberto ou nao verificado |
| Reexecucao do CI no mesmo SHA | 11.3 e 11.4: a nova tentativa e a atual da mesma execucao, com evidencia |
| CI verde sem autorizacao do proximo incremento | 11.4: concluido; aguardar o PO |
| Autorizacao do proximo incremento com CI vermelho | 11.4: nao inicia; a autorizacao isolada nao substitui os gates |

## Gates

Executados na rodada 4:

- `git diff --check f1c74ea..HEAD`: sem ocorrencias;
- `git diff --name-only f1c74ea..HEAD`: somente os seis arquivos autorizados;
- links relativos, caminhos citados entre crases e referencias entre secoes do
  workflow resolvidos;
- busca por caracteres nao ASCII e por caminhos locais: sem ocorrencias;
- semantica conferida localmente: `git ls-remote --exit-code` retorna 2 sem
  referencia correspondente e `gh run list --json` expoe `attempt`, `status`,
  `conclusion`, `createdAt` e `headSha`.

Nao executados:

- Ruff, MyPy, Pytest e PostgreSQL: incremento somente documental, conforme
  autorizacao;
- CI: depende do push, que aguarda o parecer;
- execucao real dos cenarios de publicacao e CI: exigiria push ou alteracao do
  remoto, fora da autorizacao;
- recuperacao de contexto em sessao nova: sugerida ao Codex durante a revisao.

## Aprendizados

- Status repetido em varios documentos divergiu (ARCHITECTURE e PRODUCT_SPEC
  ainda citavam o inicio da 10A). Destino: regra em `AGENTS.md` e secao
  "Execucao atual" do roadmap.
- O ledger local do Superpowers citava como especificacao um plano fora do
  repositorio. Destino: `ENGINEERING_WORKFLOW.md`, secao 2.
- A conclusao de um incremento precisa ser derivavel do remoto e do CI, sem
  depender de commit futuro, de referencias locais ou de execucoes verdes
  antigas. Destino: `ENGINEERING_WORKFLOW.md`, secao 11.
- Ao realocar regras, converter fatos datados em regras exige conferir o limite
  temporal na ADR de origem. Destino: este registro (caso pontual, sem regra
  nova).
- O commit `7eae9f1` (politica revisao 3) nao tem revisao independente
  registrada. Destino: proxima acao planejada no roadmap.
- O Codex CLI desta maquina nao executa (binario nativo ausente); a automacao
  futura da revisao depende de reinstala-lo. O uso manual pelo Codex.app nao e
  afetado. Fato do ambiente, sem regra no repositorio.

## Proxima acao

Aguardar o parecer do Codex sobre o delta da rodada 3. Com `APPROVED`: registrar
o parecer neste arquivo em commit somente de evidencias, fazer push e derivar a
conclusao pela secao 11 do workflow.
