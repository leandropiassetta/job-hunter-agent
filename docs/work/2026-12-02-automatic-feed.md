# Feed automatico e worker continuo (20E, Etapa 10C)

- Status: `PLAN_REVIEW` (delta das correcoes do plano)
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
| 2 (delta do plano) | `a8a8eb6f783b2b003e2098eed68c6f2ceb16638c..<candidato do handoff>` | `gpt-5.6-sol`, `medium` | pendente; ledger `ledger-missao-20e` |
| 1 (plano e ADR-0027) | `987a9bc85ae328107affd050683b6d228fb0b024..a8a8eb6f783b2b003e2098eed68c6f2ceb16638c` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: fila reaproveitada, causa `not_evaluated`, migration guardada, isolamento e cursor em memoria coerentes; F20E-001 a F20E-003 (`IMPORTANT`); registro da 20D sem finding; 298 s; 138.724 tokens; ledger `ledger-missao-20e` |

## Gates

Plano somente documentacao; gates de codigo nao se aplicam a este candidato.
`git diff --check` executado.

## Findings

| ID | Severidade | Disposicao |
|---|---|---|
| F20E-001 | `IMPORTANT` | Corrigido no plano: a exclusao de `failed` por horarios ignorava politica, algoritmo e faixa de frescor. A consulta deixa de olhar jobs terminais; o caso de uso reconstroi o snapshot e agenda pela chave de idempotencia do hash (mesmo hash coalesce, hash novo agenda); varredura em rodizio e cota de jobs criados evitam bloqueio; testes de mudanca de politica, algoritmo e frescor apos falha terminal. |
| F20E-002 | `IMPORTANT` | Corrigido no ADR e no plano: identidades presentes sao a uniao dos `original_id` de `records` e `errors`; teste de erro identificado protegendo a publicacao. |
| F20E-003 | `IMPORTANT` | Corrigido no ADR e no plano: a ausencia usa sempre a evidencia da listagem remota original; o replay do mesmo lote em cache (retry) reaplica-a com o horario original, de forma idempotente, sem registrar consulta remota; teste de falha transitoria seguida de retry pelo cache. |

## Proxima acao

Revisao do delta do plano pelo Codex (chamada 2 de 4).

## Consumo

| Chamada | Escopo | Esforco | Tokens | Duracao |
|---|---|---|---|---|
| 1 | plano e ADR-0027 | `high` | 138.724 | 298 s |
