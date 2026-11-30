# API JSON e SPA (20B, Etapa 10B)

- Status: `PLAN_REVIEW` (Missao 20, lote 20A a 20F; delta da chamada 1)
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

## Gates

Revisao do plano: `git diff --check`, ASCII, links relativos, SHAs completos e
arquivos alterados somente em `docs/`, conferidos por script. Gates Python,
PostgreSQL, frontend e navegador nao se aplicam a revisao de plano anterior a
implementacao; serao executados no candidato.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Parecer |
|---|---|---|---|
| 1 (plano) | `db84ca0830d7f540e97f84a8320666f911e2ead4..b107b549d1bde0d60e2c85a9ba273c19e37e0e11` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: F20B-001 a F20B-004 `IMPORTANT`, F20B-005 `MINOR`; 367 s; 143.942 tokens; 14 comandos; resposta revalidada |
| 2 (plano, delta) | `b107b549d1bde0d60e2c85a9ba273c19e37e0e11..<candidato do handoff>` | `gpt-5.6-sol`, `medium` | pendente |

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| F20B-001 | `IMPORTANT` | Limite de corpo verificado so depois da materializacao e do parse | corrigido no plano: middleware ASGI antes do parse, `Content-Length` e chunked, testes no limite e limite+1 |
| F20B-002 | `IMPORTANT` | Nome de exibicao do corpo conflitaria com usuario OIDC; `IncompleteProfileError` nao mapeado; sem teste OIDC | corrigido no plano: nome do usuario existente prevalece, `404` para perfil incompleto, testes com sessao OIDC, Origin e CSRF |
| F20B-003 | `IMPORTANT` | Identidade e idempotencia da vaga colada indefinidas | corrigido no plano: chave pelo JSON canonico de usuario, URL e conteudo, com testes |
| F20B-004 | `IMPORTANT` | Handoff sem secao de gates | corrigido: secao "Gates" |
| F20B-005 | `MINOR` | Registro de 20A contava 10 findings validos; sao 8 identificadores | corrigido no registro de 20A |

## Proxima acao

Chamada 2: revisao do delta do plano (esforco `medium`).
