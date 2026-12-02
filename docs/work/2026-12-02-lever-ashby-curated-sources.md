# Lever, Ashby e lista curada de fontes (20F, Etapa 10D)

- Status: `PLAN_REVIEW`
- Branch: `agent/saas-mvp`
- Base: `925723a72141357bf8b1e964687b07a20c21ccf1` (20E publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Implementar a Etapa 10D: conectores Lever e Ashby e lista curada e revisada de
fontes por empresa, com testes de contrato para todos os conectores e
preservacao de todas as publicacoes quando representarem a mesma oportunidade
(ADR-0028).

- 2026-11-30 (Missao 20): lote autorizado pelo Product Owner (secao 14), com a
  20F "Lever, Ashby e registro curado (10D)", ate 4 chamadas; push e CI
  autorizados apos `APPROVED`; o lote termina no gate humano da 10E.
- 2026-12-02: limite total do lote em 37 chamadas (ampliacoes da 20B, 20C, 20D
  e 20E); a 20F mantem 4.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-12-02-lever-ashby-curated-sources.md);
[ADR-0028](../adr/0028-lever-ashby-curated-sources.md). Os campos usados foram
conferidos na documentacao oficial publica da Lever
(`github.com/lever/postings-api`) e da Ashby
(`developers.ashbyhq.com/docs/public-job-posting-api`) em 2026-12-02.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 1 (plano e ADR-0028) | `925723a72141357bf8b1e964687b07a20c21ccf1..<candidato do handoff>` | `gpt-5.6-sol`, `high` | pendente; ledger `ledger-missao-20f` |

## Gates

Plano somente documentacao; gates de codigo nao se aplicam a este candidato.
`git diff --check` executado.

## Findings

Nenhum ainda.

## Proxima acao

Revisao do plano e do ADR-0028 pelo Codex (chamada 1 de 4).
