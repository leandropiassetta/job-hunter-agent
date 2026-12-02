# Feed automatico e worker continuo (20E, Etapa 10C)

- Status: `PLAN_REVIEW`
- Branch: `agent/saas-mvp`
- Base: `987a9bc85ae328107affd050683b6d228fb0b024` (20D publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Implementar a Etapa 10C: worker continuo que sincroniza as fontes e gera o
feed ranqueado por usuario, com matching inicial automatico para novas
oportunidades (ADR-0027).

- 2026-11-30 (Missao 20): lote autorizado pelo Product Owner (secao 14), com a
  20E "feed automatico (10C)", ate 4 chamadas; push e CI autorizados apos
  `APPROVED`; avancar automaticamente apos `APPROVED`, push e CI verde.
- 2026-12-02: limite total do lote em 36 chamadas (ampliacoes da 20B, 20C e
  20D); a 20E mantem 4.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-12-02-automatic-feed.md);
[ADR-0027](../adr/0027-automatic-feed-worker.md).

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 1 (plano e ADR-0027) | `987a9bc85ae328107affd050683b6d228fb0b024..<candidato do handoff>` | `gpt-5.6-sol`, `high` | pendente; ledger `ledger-missao-20e` |

## Gates

Plano somente documentacao; gates de codigo nao se aplicam a este candidato.
`git diff --check` executado.

## Findings

Nenhum ainda.

## Proxima acao

Revisao do plano e do ADR-0027 pelo Codex (chamada 1 de 4).
