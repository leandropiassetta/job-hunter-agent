# Bootstrap do workflow multiagente

- Status: `READY_FOR_REVIEW`
- Branch: `agent/saas-mvp`
- Base: `f1c74ea561b756cdbfbf10547d774c3423d288d1`
- Candidato: informado no handoff (o commit que introduz esta versao do registro)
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

## Criterios de aceite

1. Somente os seis arquivos autorizados mudam em relacao a base.
2. `AGENTS.md` deixa de registrar status de etapas e preserva todas as regras,
   inclusive as que estavam em "Estado atual".
3. Estado e proxima acao ficam somente na secao "Execucao atual" do
   `ROADMAP.md`; ARCHITECTURE e PRODUCT_SPEC apontam para ele.
4. `ENGINEERING_WORKFLOW.md` cobre papeis, fontes de verdade, recuperacao de
   contexto, ciclo de 14 passos, gatilhos de revisao do plano, handoff,
   validade do parecer, findings, Git e quality gates.
5. Documentos em ASCII, sem caminhos locais e com links validos.

## Commits

- `docs: keep project status only in the roadmap`: realocacao do "Estado
  atual" do `AGENTS.md` para "Invariantes implementadas" e correcao do status
  desatualizado em ARCHITECTURE e PRODUCT_SPEC.
- `docs: add multi-agent engineering workflow`: protocolo, secao de fontes de
  verdade e politica de push no `AGENTS.md`, "Execucao atual" no roadmap e
  este registro.

## Gates

Executados no candidato:

- `git diff --check f1c74ea..HEAD`: sem ocorrencias;
- `git diff --name-only f1c74ea..HEAD`: somente os seis arquivos autorizados;
- links relativos dos arquivos alterados resolvidos para arquivos existentes;
- busca por caracteres nao ASCII e por caminhos locais nos arquivos alterados:
  sem ocorrencias;
- comparacao linha a linha das regras removidas e adicionadas em `AGENTS.md`.

Nao executados:

- Ruff, MyPy, Pytest e PostgreSQL: incremento somente documental, conforme
  autorizacao;
- CI: depende do push, que aguarda o parecer;
- recuperacao de contexto em sessao nova: sugerida ao Codex durante a revisao.

## Findings

Nenhum pendente.

## Aprendizados

- Status repetido em varios documentos divergiu (ARCHITECTURE e PRODUCT_SPEC
  ainda citavam o inicio da 10A). Destino: regra em `AGENTS.md` e secao
  "Execucao atual" do roadmap.
- O ledger local do Superpowers citava como especificacao um plano fora do
  repositorio. Destino: `ENGINEERING_WORKFLOW.md`, secao 2.
- O commit `7eae9f1` (politica revisao 3) nao tem revisao independente
  registrada. Destino: proxima acao planejada no roadmap.
- O Codex CLI desta maquina nao executa (binario nativo ausente); a automacao
  futura da revisao depende de reinstala-lo. O uso manual pelo Codex.app nao e
  afetado. Fato do ambiente, sem regra no repositorio.

## Proxima acao

Aguardar o parecer do Codex sobre `f1c74ea..candidato`. Com `APPROVED`:
registrar o parecer neste arquivo em commit somente de evidencias, fazer push e
verificar o CI. O status `DONE` entra no primeiro commit do incremento seguinte.
