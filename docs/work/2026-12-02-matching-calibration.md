# Calibracao do matching (20D, Etapa 10B3)

- Status: `PLAN_REVIEW` (repeticao autorizada da chamada 1; chamada 2)
- Branch: `agent/saas-mvp`
- Base: `76ec3426f412c040b97a322949484c1d3af5f548` (20C publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Implementar a Etapa 10B3: F19A-001 (estudo e interesse versus experiencia
profissional), F19A-002 (modalidade e localidade) e o restante de V2-01, com
nova revisao da politica (ADR-0026).

- 2026-11-30 (Missao 20): lote autorizado pelo Product Owner (secao 14), com a
  20D "calibracao do matching (F19A-001/002, V2-01)", ate 4 chamadas; push e CI
  autorizados apos `APPROVED`.
- 2026-12-02: limite total do lote em 32 chamadas (ampliacoes da 20B e da
  20C); a 20D mantem 4.
- 2026-12-02: apos a falha da chamada 1 por limite de uso do Codex, o Product
  Owner autorizou repetir a revisao do plano e do ADR-0026 (esforco `high`)
  depois de restabelecido o limite, dentro das 4 chamadas da 20D. O plano
  revisado inclui o registro desta autorizacao (somente documentacao apos
  `a1314ef7fa45c2a0e90c15257cc2ad772adfc707`).

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-12-02-matching-calibration.md);
[ADR-0026](../adr/0026-matching-calibration.md).

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 2 (repeticao autorizada da 1) | `76ec3426f412c040b97a322949484c1d3af5f548..<candidato do handoff>` | `gpt-5.6-sol`, `high` | pendente; ledger `ledger-missao-20d-c2` |
| 1 (plano e ADR-0026) | `76ec3426f412c040b97a322949484c1d3af5f548..a1314ef7fa45c2a0e90c15257cc2ad772adfc707` | `gpt-5.6-sol`, `high` | status `PROCESS_FAILED`, sem parecer: `codex exited with code 1` por limite de uso da conta ("try again at 6:48 AM"); 3 s; sem tokens registrados; ledger `ledger-missao-20d` |

## Proxima acao

Chamada 2: repeticao autorizada da revisao do plano e do ADR-0026 (esforco
`high`), apos 06:48, quando o limite de uso do Codex e restabelecido. A
chamada 1 conta no orcamento da 20D (1 de 4).
