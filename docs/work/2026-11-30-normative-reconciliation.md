# Reconciliacao normativa da V2 (20A)

- Status: `PLAN_REVIEW` (Missao 20, lote 20A a 20F)
- Branch: `agent/saas-mvp`
- Base: `7650084cce9c5bd68bb982b6550bfba14fbf8337` (publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Formalizar D1 a D12 e a sequencia do lote nos documentos normativos e
reescrever o `README`. Somente documental.

- 2026-11-30 (Missao 20): o Product Owner aprovou D1 a D12 e autorizou um lote
  (secao 14), em ordem: 20A reconciliacao normativa; 20B API JSON e SPA (10B);
  20C upload de curriculo; 20D calibracao do matching; 20E feed automatico
  (10C); 20F Lever, Ashby e registro curado (10D); cada incremento com ate 4
  chamadas ao Codex, 24 no total; push e CI autorizados para cada incremento
  aprovado; avanco automatico apos `APPROVED`, publicacao e CI verde; termino no
  gate humano da 10E. Nao autorizou merge, deploy, cobranca, infraestrutura, IA
  externa com dados pessoais, envio real de candidaturas, alterar a ferramenta
  `codex_review` nem criar frameworks de engenharia.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-11-30-normative-reconciliation.md).

## Gates

Plano: `git diff --check`, ASCII, links e SHAs.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Parecer |
|---|---|---|---|
| 1 (plano) | `7650084cce9c5bd68bb982b6550bfba14fbf8337..<candidato do handoff>` | `gpt-5.6-sol`, `high` | pendente |

## Findings

Nenhum ate a chamada 1.

## Proxima acao

Chamada 1: revisao do plano (esforco `high`: ADR e sequencia do roadmap).
