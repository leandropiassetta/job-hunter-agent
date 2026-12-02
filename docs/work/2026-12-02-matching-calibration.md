# Calibracao do matching (20D, Etapa 10B3)

- Status: `REVIEW` (candidato; chamada 4)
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
| 4 (candidato) | `9c29cced720b9f4e75043b2a6d21c883a36eea42..<candidato do handoff>` | `gpt-5.6-sol`, `high` | pendente; ledger `ledger-missao-20d-c2` |
| 3 (delta do plano) | `41b3e77bfc2f62f6b69909bfc382487a0b738a39..9c29cced720b9f4e75043b2a6d21c883a36eea42` | `gpt-5.6-sol`, `medium` | `CHANGES_REQUESTED`: F20D-001 a F20D-003 resolvidos no plano, decisao 4 e regras de consolidacao coerentes; F20D-004 `BLOCKING` (registro sem gates); 136 s; 64.654 tokens |
| 2 (repeticao autorizada da 1) | `76ec3426f412c040b97a322949484c1d3af5f548..41b3e77bfc2f62f6b69909bfc382487a0b738a39` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: F20D-001 a F20D-003; 290 s; 128.132 tokens; ledger `ledger-missao-20d-c2` |
| 1 (plano e ADR-0026) | `76ec3426f412c040b97a322949484c1d3af5f548..a1314ef7fa45c2a0e90c15257cc2ad772adfc707` | `gpt-5.6-sol`, `high` | status `PROCESS_FAILED`, sem parecer: `codex exited with code 1` por limite de uso da conta ("try again at 6:48 AM"); 3 s; sem tokens registrados; ledger `ledger-missao-20d` |

## Implementacao

- Projecao do perfil preserva a evidencia profissional das experiencias mesmo
  quando a competencia aparece em `skills` com outro tipo (F20D-001).
- Scorer agrupa evidencias por tecnologia canonica; somente tecnologias com
  evidencia profissional validada entram em `direct.technology.matches`; as
  demais coincidencias geram `transferability.technology.non-professional` e
  `technology:<nome> (<origens>)` em competencias transferiveis, com pontos e
  teto configuraveis (`non_professional_match_points = 5`,
  `maximum_non_professional_points = 15`).
- Modalidade desabilitada: motivo `location.work-mode-disabled` e revisao
  humana (`disabled_work_mode_requires_review = true`); score inalterado.
- Realocacao: `requires_relocation` por clausula, com
  `mandatory_relocation_terms` e `relocation_negation_terms`; na duvida,
  desconhecido.
- Projecao da vaga consolidada por campo entre as observacoes correntes de
  todas as publicacoes (`consolidation_conflicts`, `review.source-conflict`);
  requisitos e salarios unidos; publicacao mais antiga conhecida.
- `interview_potential_heuristic` desconhecido em novas avaliacoes; migration
  `20261202_0009` anulavel com downgrade guardado; Markdown "nao estimado", CSV
  vazio, API `null`; fixture PostgreSQL descarta avaliacoes antes dos
  downgrades.
- Politica de exemplo revisao 4 e `deterministic-scorer-5`; README, ROADMAP e
  ADR-0026 (Aceito) atualizados; esclarecimentos no plano.

## Gates

Plano (ate `9c29cced720b9f4e75043b2a6d21c883a36eea42`, somente documentacao):
`git diff --check 76ec3426f412c040b97a322949484c1d3af5f548..9c29cced720b9f4e75043b2a6d21c883a36eea42`
sem problemas; arquivos alterados restritos a ADR-0026 e indice, plano, este
registro, `ROADMAP.md` e a nota DONE da 20C; links relativos dos documentos
alterados existem; ADR, plano e registro descrevem as mesmas decisoes. Ruff,
MyPy, Pytest, migrations e frontend nao se aplicavam ao plano (nenhum codigo
alterado).

## Findings

| ID | Severidade | Resumo | Tratamento |
|---|---|---|---|
| F20D-001 | IMPORTANT | a projecao do perfil descarta a evidencia profissional de uma experiencia quando o nome ja existe em `skills` com outro tipo; "evidencia mais forte" nao cobria isso | projecao preserva toda evidencia distinta; scorer agrupa por tecnologia canonica (aliases) e uma evidencia profissional validada basta; rotulo lista todas as origens; testes de sobreposicao, caixa e aliases |
| F20D-002 | IMPORTANT | downgrade exigido sem estrategia: `NOT NULL` nao pode voltar depois de gravar nulos | downgrade guardado: falha sem alterar dados quando ha nulo, restaura `NOT NULL` sem nulos; fixture trunca antes do `downgrade base`; testes de ambos os caminhos |
| F20D-003 | IMPORTANT | testes nao provavam que as chaves novas governam o comportamento | testes de sensibilidade da politica para pontos, teto, revisao por modalidade e listas de realocacao |
| F20D-004 | BLOCKING | o registro nao informava gates executados nem omitidos (secoes 6, 9 e 10) | `FIXED 3e5d169`: secao "Gates" com os gates documentais do plano; no candidato, os gates completos |

Ao tratar F20D-003, a sondagem do analisador de listas mostrou falsos
positivos de realocacao (`No relocation required.`; em requisitos,
`Relocation assistance available.`); a decisao 4 passou a frases de obrigacao
por clausula com negacoes configuraveis (`relocation_negation_terms`).

## Limitacoes

- Realocacao reconhece somente frases configuradas; qualquer palavra de
  negacao na clausula a descarta (falsos negativos preferidos a falsos
  positivos).
- A consolidacao compara campos de forma independente; nao valida coerencia
  geografica entre pais, estado e cidade de fontes diferentes.
- Os scores absolutos dos cenarios recriados diferem da tabela da 19A
  (insumos originais nao guardados); a comparacao vale entre algoritmos sobre
  os mesmos construtores.
- Calibracao com dados reais continua pendente do aceite da 10E.

## Proxima acao

Chamada 4 (candidato, `high`), a ultima do orcamento da 20D (3 de 4 usadas). Qualquer finding `BLOCKING` ou
`IMPORTANT` na chamada 4 interrompe o lote para decisao do Product Owner.
