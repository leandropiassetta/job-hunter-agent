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

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-11-30-codex-review-integration.md).

## Seguranca do ambiente

A entrada `[projects."/"] trust_level = "trusted"` em `~/.codex/config.toml` (fora
do repositorio, nao alterada) pode tornar confiavel qualquer diretorio, se a
confianca for herdada por subdiretorios; a documentacao publica nao confirma a
heranca. Projeto confiavel carrega `.codex/config.toml` de projeto (sandbox,
modelo, MCP, hooks) e regras de execucao; servidores MCP de projeto podem
executar comandos fora do sandbox. Este repositorio ja tem entrada propria de
confianca e nao possui `.codex/`. Contencao na ferramenta: decisoes 1 a 4 do
plano. Uso interativo do Codex fora da ferramenta continua exposto; a remocao da
entrada `/` e decisao do Product Owner.

## Candidatos e pareceres

| Rodada | Intervalo | Parecer |
|---|---|---|
| plano | informado no handoff | pendente |

## Gates

Pendentes.

## Findings

Nenhum.

## Aprendizados

Nenhum ainda.

## Proxima acao

Revisao do plano pelo Codex; depois, implementacao.
