# Reconciliacao normativa da V2 (20A)

- Status: `PLAN_REVIEW` (Missao 20, lote 20A a 20F; delta da chamada 1)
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
| 1 (plano) | `7650084cce9c5bd68bb982b6550bfba14fbf8337..03d4ab0aee619961d2ee8707902b82d15839093c` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: F20A-001 a F20A-003 `IMPORTANT`; 199 s; 74.786 tokens; 32 comandos; resposta revalidada |
| 2 (plano, delta) | `03d4ab0aee619961d2ee8707902b82d15839093c..<candidato do handoff>` | `gpt-5.6-sol`, `medium` | pendente |

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| F20A-001 | `IMPORTANT` | Entregas de valor sem alocacao unica (descoberta real e acompanhamento dentro e fora de 10B a 10E) | corrigido: tabela de rotulos com cada etapa canonica uma unica vez |
| F20A-002 | `IMPORTANT` | Beta sem gates operacionais | corrigido: beta local, beta hospedado (10F e ADR de infraestrutura aprovada) e lancamento comercial amplo |
| F20A-003 | `IMPORTANT` | D1 a D12 formalizadas de forma generica | corrigido: tabela com o conteudo normativo e o destino de cada decisao |

## Proxima acao

Chamada 2: revisao do delta do plano (esforco `medium`).
