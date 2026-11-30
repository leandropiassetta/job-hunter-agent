# API JSON e SPA (20B, Etapa 10B)

- Status: `PLAN_REVIEW` (Missao 20, lote 20A a 20F)
- Branch: `agent/saas-mvp`
- Base: `db84ca0830d7f540e97f84a8320666f911e2ead4` (20A publicado com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Implementar a Etapa 10B: endpoints JSON para perfil e vaga colada e um dashboard
React, TypeScript e Vite servido pelo FastAPI na mesma origem.

- 2026-11-30 (Missao 20): lote autorizado pelo Product Owner (secao 14), em
  ordem 20A, 20B, 20C, 20D, 20E e 20F, ate 4 chamadas por incremento e 24 no
  total, push e CI autorizados para cada incremento aprovado, termino no gate
  humano da 10E; sem merge, deploy, cobranca, infraestrutura, IA externa com
  dados pessoais nem envio real de candidaturas. Este incremento (20B) tem ate
  4 chamadas.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-11-30-api-json-and-spa.md).

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Parecer |
|---|---|---|---|
| 1 (plano) | `db84ca0830d7f540e97f84a8320666f911e2ead4..<candidato do handoff>` | `gpt-5.6-sol`, `high` | pendente |

## Findings

Nenhum ate a chamada 1.

## Proxima acao

Chamada 1: revisao do plano (esforco `high`: dependencias novas e endpoints
privados com isolamento e CSRF).
