# Calibracao do matching (20D, Etapa 10B3)

- Status: `DONE` (publicada com CI verde); `APPROVED` na chamada 8
- Branch: `agent/saas-mvp`
- Base: `76ec3426f412c040b97a322949484c1d3af5f548` (20C publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: `987a9bc85ae328107affd050683b6d228fb0b024` (chamada 8)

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
- 2026-12-02: com o orcamento esgotado na chamada 4, o Product Owner autorizou
  uma chamada adicional ("+1 chamada na 20D"): 20D ate 5 chamadas e lote ate
  33; chamada 5 revisa o delta das correcoes com esforco `high`.
- 2026-12-02: com o orcamento esgotado na chamada 5, o Product Owner autorizou
  mais uma chamada ("+1 chamada na 20D"): 20D ate 6 chamadas e lote ate 34;
  chamada 6 revisa a correcao de F20D-006 com esforco `high`.
- 2026-12-02: apos a analise arquitetural da chamada 6, o Product Owner
  escolheu "Fechar na 20D, +1 chamada": remover a excecao por categoria, exigir
  impacto >= 0 em todo motivo novo, limitar ao score neutro os motivos de score
  absoluto e registrar a dupla semantica de `ScoreReason.impact` como
  `DEFERRED`; 20D ate 7 chamadas e lote ate 35.
- 2026-12-02: apos a falha da chamada 7 por limite de uso do Codex, o Product
  Owner autorizou repeti-la depois das 11:49 com o mesmo escopo e esforco
  `high`: 20D ate 8 chamadas e lote ate 36.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-12-02-matching-calibration.md);
[ADR-0026](../adr/0026-matching-calibration.md).

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 8 (repeticao autorizada da 7) | `7affb9534b640b69d107fa76676458590092bc1a..987a9bc85ae328107affd050683b6d228fb0b024` | `gpt-5.6-sol`, `high` | `APPROVED`: F20D-006 resolvido (sem excecao por categoria, impacto nao negativo e categoria diferente de risco para motivos novos, motivos absolutos de localidade e freshness nunca abaixo do neutro, expectativas neutras completas); F20D-008 `DEFERRED` com destino no ROADMAP; autorizacoes das chamadas 7 e 8 coerentes; limitacao declarada: sem Python 3.12 nem ambiente virtual no sandbox, verificacao estatica sobre as evidencias do handoff; 162 s; 73.287 tokens; ledger `ledger-missao-20d-c8` |
| 7 (delta final de F20D-006) | `7affb9534b640b69d107fa76676458590092bc1a..1509cff1a916dea6b713bc2705f63e5fe92aaaec` | `gpt-5.6-sol`, `high` | status `PROCESS_FAILED`, sem parecer: `codex exited with code 1` por limite de uso da conta ("try again at 11:49 AM"); 4 s; sem tokens registrados; ledger `ledger-missao-20d-c7` |
| 6 (delta de F20D-006) | `8dd235bfb34859db32db54f2a80035fb6d1a6be4..7affb9534b640b69d107fa76676458590092bc1a` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: autorizacao coerente, expectativas neutras presentes; F20D-006 reaberto (`IMPORTANT`): a verificacao de motivos novos com impacto negativo exclui `RuleCategory.LOCATION`; 118 s; 71.333 tokens; ledger `ledger-missao-20d-c6` |
| 5 (delta das correcoes) | `5009a6770137a3114c78021e00f58181bd95b653..8dd235bfb34859db32db54f2a80035fb6d1a6be4` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: F20D-003, F20D-004, F20D-005 e F20D-007 resolvidos, autorizacao coerente; F20D-006 reaberto (`IMPORTANT`): a matriz aceitava penalidade parcial para campo desconhecido; 190 s; 77.888 tokens; ledger `ledger-missao-20d-c5` |
| 4 (candidato) | `9c29cced720b9f4e75043b2a6d21c883a36eea42..5009a6770137a3114c78021e00f58181bd95b653` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: implementacao alinhada ao ADR-0026 por inspecao; F20D-004 reaberto (`BLOCKING`), F20D-003 reaberto, F20D-005 e F20D-006 (`IMPORTANT`), F20D-007 (`MINOR`); limitacao declarada: sem ambiente para Ruff, MyPy, Pytest ou PostgreSQL no sandbox; 419 s; 176.439 tokens; ledger `ledger-missao-20d-c2` |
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

Candidato `5009a6770137a3114c78021e00f58181bd95b653` (executados antes do
commit; o registro desse commit os omitiu por falha do script de edicao, ver
F20D-004):

- `ruff check src tests`, `ruff format --check src tests`, `mypy src tests`
  (236 arquivos) sem problemas; `pytest` com PostgreSQL obrigatorio
  (`JOB_HUNTER_REQUIRE_POSTGRES_TESTS=1`): 882 aprovados e 4 ignorados (3
  opt-in do sandbox real do Codex e 1 de memoria somente em Linux, os mesmos
  da 20C).
- `alembic upgrade head`, `alembic check` sem operacoes pendentes,
  `alembic downgrade 20260922_0008` e `alembic upgrade head` na base de teste.
- Frontend: `npm run generate` sem diferenca (OpenAPI inalterado),
  `npm run typecheck`, `npm test` (498 aprovados), `npm run build` sem
  diferenca no bundle e `npm run check:generated` (11 validadores, bundle sem
  `eval` ou `new Function`).
- Mutacao: 11 defeitos plantados nas regras novas, todos detectados.
- Ponta a ponta, base descartavel e dados ficticios: roteiro da 20B sem
  problemas (`postings=4 decisions=1 applications=1 evaluations=6/6`) e
  roteiro da 20C sem problemas (2 versoes de curriculo, 2 recusas, 1
  confirmacao).

Correcoes dos findings da chamada 4 (commit local seguinte, sem revisao):

- `ruff check`, `ruff format --check`, `mypy` (236 arquivos) sem problemas;
  `pytest` com PostgreSQL obrigatorio: 891 aprovados e 4 ignorados (os
  mesmos); `alembic upgrade head` e `alembic check` sem pendencias;
  `pip check` sem problemas.
- Mutacao: 15 defeitos plantados (os 11 anteriores, referencias salariais so
  da observacao mais recente, duplicatas salariais mantidas, lista de termos de
  realocacao nao substituida e estado ignorado na localidade), todos
  detectados.
- Frontend e ponta a ponta nao foram repetidos: as correcoes alteram somente
  testes e documentacao, sem codigo de producao, contrato ou bundle.

Correcao de F20D-006 reaberto na chamada 5 (commit local seguinte, sem
revisao): `ruff check`, `ruff format --check`, `mypy` (236 arquivos) sem
problemas; `pytest` com PostgreSQL obrigatorio: 892 aprovados e 4 ignorados
(os mesmos). Mutacao: penalidade de senioridade desconhecida, penalidade
parcial de idioma desconhecido e localidade nao informada abaixo do neutro
foram detectadas; um controle sem alteracao sobreviveu, como esperado.

Correcao final de F20D-006 apos a chamada 6 (commit local seguinte, sem
revisao): excecao por categoria removida; todo motivo novo de valor
desconhecido exige impacto >= 0; `location.compatibility` novo exige impacto
>= score da vaga sem localidade informada e `freshness.*` novo, >=
`freshness_unknown.score`. `ruff check`, `ruff format --check`, `mypy` (236
arquivos) sem problemas; `pytest` com PostgreSQL obrigatorio: 892 aprovados e
4 ignorados (os mesmos). Mutacao: impacto negativo somente no motivo de
localidade com score inalterado (o exemplo da chamada 6), impacto de
localidade abaixo do neutro e impacto de publicacao abaixo do neutro, alem
das tres penalidades parciais anteriores, todos detectados; controle sem
alteracao sobreviveu.

## Findings

| ID | Severidade | Resumo | Tratamento |
|---|---|---|---|
| F20D-001 | IMPORTANT | a projecao do perfil descarta a evidencia profissional de uma experiencia quando o nome ja existe em `skills` com outro tipo; "evidencia mais forte" nao cobria isso | projecao preserva toda evidencia distinta; scorer agrupa por tecnologia canonica (aliases) e uma evidencia profissional validada basta; rotulo lista todas as origens; testes de sobreposicao, caixa e aliases |
| F20D-002 | IMPORTANT | downgrade exigido sem estrategia: `NOT NULL` nao pode voltar depois de gravar nulos | downgrade guardado: falha sem alterar dados quando ha nulo, restaura `NOT NULL` sem nulos; fixture trunca antes do `downgrade base`; testes de ambos os caminhos |
| F20D-003 | IMPORTANT | testes nao provavam que as chaves novas governam o comportamento; reaberto na chamada 4: faltava provar que um termo removido de `mandatory_relocation_terms` deixa de produzir o risco | sensibilidade de pontos, teto, revisao por modalidade e listas de realocacao; teste novo: vaga com `Relocation required` perde somente `risk.mandatory-relocation` e o ajuste correspondente apos a troca da lista |
| F20D-004 | BLOCKING | o registro nao informava gates executados nem omitidos (secoes 6, 9 e 10); reaberto na chamada 4: o candidato `5009a67` declarou os gates completos, mas o script de edicao nao inseriu o texto (substituicao sem ancora encontrada) | gates do plano em `3e5d169`; gates do candidato e das correcoes registrados no commit local seguinte; substituicoes do registro agora verificadas |
| F20D-005 | IMPORTANT | o modelo de referencia nao comparava empresa, descricao e referencias salariais | modelo e comparacao estendidos a empresa, descricao e uniao de referencias salariais (duplicatas e ordem da mais recente para a mais antiga), nas combinacoes e nos 400 casos aleatorios |
| F20D-006 | IMPORTANT | sensibilidade cobria seis entradas, localidade agregada e sem verificar motivos | matriz com pais, estado, cidade e regiao separados, modalidade, senioridade, contrato, idioma, publicacao, referencias salariais, titulo, descricao e requisitos; verifica dimensoes e motivos alterados, e desconhecido sem penalidade nem risco novo (listas e textos obrigatorios nao tem estado desconhecido); reaberto na chamada 5: `>=` em relacao ao valor incompativel aceitava penalidade parcial | resultado neutro exato por campo desconhecido (mesma prioridade da base para pais, estado, modalidade, senioridade e contrato; localidade igual a da vaga sem localidade informada; idioma com o bonus configurado de idioma desconhecido; publicacao com `freshness_unknown.score`), nenhum motivo novo de risco e nenhum motivo novo com impacto negativo; teste garante uma expectativa neutra para cada campo com estado desconhecido |
| F20D-007 | MINOR | status `REVIEW` fora do vocabulario da secao 10 | status `CHANGES_REQUESTED` |
| F20D-008 | MINOR | `ScoreReason.impact` tem dois significados: score absoluto da dimensao em `location.compatibility` e `freshness.*` e ajuste ou pontos nos demais motivos; causa de fundo das tres rodadas de F20D-006 | `DEFERRED` (decisao do Product Owner): separar score e ajuste muda o contrato da API, o JSON persistido em `score_reasons` e o frontend; destino: proxima revisao do contrato de motivos do scorer, com nova revisao da politica (pendencia registrada no `ROADMAP.md`) |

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

## Aprendizados

- Edicao programatica de registro sem verificar a ancora omitiu uma secao
  (F20D-004): toda edicao por script verifica que cada ancora ocorre uma vez
  antes de gravar; destino: pratica local do agente, sem regra nova.
- Duplo significado de `ScoreReason.impact` (F20D-008): destino ROADMAP
  (proxima revisao do contrato de motivos do scorer).
- Limite de uso do Codex causou duas chamadas sem parecer (1 e 7), ambas
  contadas no orcamento; repeticoes somente com autorizacao do Product Owner
  (secao 15), sem mudanca no workflow.

## Proxima acao

Concluida. Push de `987a9bc85ae328107affd050683b6d228fb0b024` confirmado por
`git ls-remote`; CI Quality verde no mesmo SHA (push 46907957423 e
pull_request 46907971006). O parecer `APPROVED` foi registrado depois do push,
neste primeiro commit da 20E, e nao em commit somente de evidencias antes do
push (secao 10); o SHA publicado e exatamente o candidato aprovado, sem
mudanca nao revisada. Segue a 20E.

## Consumo

| Chamada | Escopo | Esforco | Tokens | Duracao |
|---|---|---|---|---|
| 1 | plano e ADR | `high` | 0 (falha por limite) | 3 s |
| 2 | plano e ADR | `high` | 128.132 | 290 s |
| 3 | delta do plano | `medium` | 64.654 | 136 s |
| 4 | candidato | `high` | 176.439 | 419 s |
| 5 | delta das correcoes | `high` | 77.888 | 190 s |
| 6 | delta de F20D-006 | `high` | 71.333 | 118 s |
| 7 | delta final de F20D-006 | `high` | 0 (falha por limite) | 4 s |
| 8 | repeticao da 7 | `high` | 73.287 | 162 s |
| Total | 8 chamadas | | 591.733 | 1.322 s |
