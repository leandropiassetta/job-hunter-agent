# Integracao de revisao Claude Code + Codex

- Status: `PLAN_REVIEW`
- Branch: `agent/saas-mvp`
- Base: `e48c47dc20df0b351c1458f67d212124c45fc120`
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Ferramenta de engenharia que submete `base..candidato` ao Codex CLI em modo
somente leitura e valida deterministicamente o parecer estruturado. Nao altera
produto, CI, migrations, banco ou dependencias.

- 2026-11-30: o Product Owner autorizou os smoke tests de comunicacao direta e
  estruturada (sem alteracoes no repositorio); ambos com resultado PASS.
- 2026-11-30: o Product Owner autorizou este incremento de engenharia, com as
  regras de coerencia do contrato, limite de 4 chamadas reais ao Codex, no
  maximo 2 rodadas automaticas de correcao por finding, timeout padrao de 180 s,
  sem push, PR, merge ou deploy.
- 2026-11-30: apos o timeout da chamada 1, o Product Owner autorizou nova
  revisao do plano com timeout de 600 s.
- 2026-11-30: apos `CHANGES_REQUESTED` no plano, o Product Owner ampliou o
  limite da missao para 6 chamadas reais e autorizou corrigir o plano e
  submete-lo novamente.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-11-30-codex-review-integration.md).

## Seguranca do ambiente

A entrada `[projects."/"] trust_level = "trusted"` em `~/.codex/config.toml` (fora
do repositorio, nao alterada) pode tornar confiavel qualquer diretorio, se a
confianca for herdada por subdiretorios; a documentacao publica nao confirma a
heranca. Projeto confiavel carrega `.codex/config.toml` de projeto (sandbox,
modelo, MCP, hooks) e regras de execucao; servidores MCP de projeto podem
executar comandos fora do sandbox. Este repositorio ja tem entrada propria de
confianca e nao possui `.codex/`. Contencao na ferramenta: decisoes 1 a 6 do
plano. Uso interativo do Codex fora da ferramenta continua exposto; a remocao da
entrada `/` e decisao do Product Owner.

As chamadas 1 a 3 usam o mecanismo dos smoke tests (`--sandbox read-only`, clone
isolado sem remote), cuja fronteira de leitura nao e imposta (PLAN-001). Os logs
das chamadas 1 e 2 mostram somente comandos Git locais sobre o clone.

## Candidatos e pareceres

| Chamada | Intervalo | Parecer |
|---|---|---|
| 1 (plano) | `e48c47dc20df0b351c1458f67d212124c45fc120..ae9b364e881fed65b13182b9319d3aa945bdc5b6` | sem parecer: timeout de 180 s; resposta vazia; sem processos remanescentes |
| 2 (plano) | `e48c47dc20df0b351c1458f67d212124c45fc120..ae9b364e881fed65b13182b9319d3aa945bdc5b6` | Codex: `CHANGES_REQUESTED` (PLAN-001 a PLAN-004); 240 s; 42.981 tokens; resposta validada |
| 3 (plano, delta) | `ae9b364e881fed65b13182b9319d3aa945bdc5b6..<candidato do handoff>` | pendente |

## Gates

Pendentes.

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| PLAN-001 | `IMPORTANT` | Clone e `--sandbox read-only` nao impedem leitura fora do clone | `FIXED` no candidato do handoff: decisoes 2 a 4 (perfil de permissoes somente leitura, preflight com sentinela, ambiente minimo); criterios 3 a 5 |
| PLAN-002 | `IMPORTANT` | Ledger sem identidade, lock nem reserva duravel | `FIXED` no candidato do handoff: decisao 11; criterio 9 |
| PLAN-003 | `IMPORTANT` | Contrato 1.0 nao versionado | `FIXED` no candidato do handoff: apendices A e B; criterios 1 e 2 |
| PLAN-004 | `IMPORTANT` | Coerencia de `CHANGES_REQUESTED` ambigua | `FIXED` no candidato do handoff: apendice B |

## Aprendizados

- Revisoes reais levam cerca de 4 minutos; 180 s nao bastam. Destino: decisao 9
  do plano e `docs/CODEX_REVIEW.md`.
- O Codex cria o arquivo de `--output-last-message` vazio ao iniciar e emite
  mensagens intermediarias ja no formato do schema. Destino: decisao 8 do
  plano e testes.
- No macOS, `--sandbox read-only` nao restringe leitura; perfis de permissoes
  restringem e podem ser verificados por `codex sandbox` sem modelo. Destino:
  decisoes 2 e 3 do plano.

## Proxima acao

Revisao do delta do plano pelo Codex (chamada 3); com `APPROVED`,
implementacao.
