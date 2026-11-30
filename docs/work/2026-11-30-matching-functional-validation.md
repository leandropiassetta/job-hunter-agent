# Validacao funcional do matching (19A)

- Status: `READY_FOR_REVIEW` (Missao 19, lote 19A e 19B; delta da chamada 1)
- Branch: `agent/saas-mvp`
- Base: `accf654b934246a7b7926368ee158957f2c17377` (publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Validar o `deterministic-scorer-4` pelo fluxo funcional disponivel, com dados
ficticios, e registrar falsos positivos, falsos negativos e limitacoes, sem
declarar aceite comercial nem piloto. Incremento somente documental: nenhuma
alteracao de codigo, testes ou configuracao.

- 2026-11-30 (Missao 19): o Product Owner autorizou um lote (secao 14 do
  workflow), em ordem:
  1. 19A, este incremento: validacao funcional do `deterministic-scorer-4` pelo
     fluxo disponivel, com dados ficticios, ate 2 chamadas ao Codex;
  2. 19B, somente apos 19A concluido com CI verde: proposta de reconciliacao de
     `docs/JOB_HUNTER_ARCHITECTURE_V2_PLAN.md` com a arquitetura vigente,
     roadmap consolidado proposto e decisoes estrategicas pendentes, sem
     substituir ADRs nem alterar a sequencia normativa, ate 3 chamadas.
  Orcamento total do lote: 5 chamadas, respeitando os limites individuais.
  Push e verificacao do CI autorizados para cada incremento aprovado do lote.
  Dados reais somente se ja disponiveis localmente e autorizados; nenhum dado
  pessoal ao Codex; interromper o lote diante de defeito importante. O lote
  nao autoriza merge, deploy, servicos, despesas, candidaturas reais nem
  funcionalidades da V2 nao aprovadas.

## Especificacao e criterios de aceite

Sem plano separado (somente documental, sem gatilho da secao 5).

1. Fluxo funcional real (`local-match`, `import-profile`,
   `schedule-matching-reevaluation`, `run-matching-worker`) em PostgreSQL local
   isolado e descartavel, com migrations aplicadas.
2. Cenarios ficticios cobrindo recomendacao, competencias transferiveis,
   requisitos obrigatorios, opcionais, negados e ambiguos, idiomas,
   localidades, modalidade, senioridade, preferencias e encerramento.
3. Persistencia, idempotencia, versionamento, historico, invalidacao e
   reinicio do PostgreSQL verificados.
4. Falsos positivos, falsos negativos e limitacoes registrados; o que depende
   de etapas futuras separado do que foi validado.

## Execucao

- Dados: perfil e 12 vagas inteiramente ficticios, gerados fora do repositorio;
  nao ha perfil real em `config/local/` (somente `greenhouse.toml`), entao a
  validacao com dados reais nao foi executada. Nenhum dado pessoal foi lido ou
  enviado ao Codex.
- Banco: `job_hunter_validation_19a` no PostgreSQL local, criado para esta
  validacao (`alembic upgrade head` e `alembic check` sem pendencias); nunca o
  banco `job_hunter`.
- Perfil ficticio: backend com Python e PostgreSQL comprovados
  profissionalmente, Kotlin somente estudado, ingles desconhecido; preferencias
  de remoto no Brasil, hibrido na Grande Sao Paulo, sem presencial,
  senioridades `mid` e `senior`, cargo alvo "Backend Engineer" e tecnologia
  alvo Python.

| Cenario | Score | Recomendacao | Evidencia principal | Avaliacao |
|---|---|---|---|---|
| s01 stack direta | 83,5 | `recommended` | Python, APIs, bancos e microsservicos | correto |
| s02 outra stack (Go) com fundamentos | 77,6 | `recommended` | lacuna obrigatoria de Go pontuada, base de transferibilidade | correto: nao eliminada |
| s03 pouco aderente (vendas) | 32,5 | `low_priority` | nenhum sinal de cargo | correto |
| s04 opcionais (`Nice to have: Kotlin, Scala`, ingles avancado opcional) | 79,2 | `recommended` | sem lacunas nem risco de ingles | correto, mas ver F19A-001 |
| s05 negados (`No experience with Java or Ruby is required.`) | 76,0 | `recommended` | sem lacunas | correto |
| s06 ambiguo (`Scala, required`) | 76,0 | `recommended` | sem lacuna de Scala | correto (`AMBIGUOUS`) |
| s07 ingles avancado obrigatorio, vaga em ingles | 63,5 | `review_required` | risco e revisao por ingles desconhecido; idioma elegivel | correto |
| s08 hibrido na Grande Sao Paulo | 77,0 | `recommended` | localidade 90 | correto |
| s09 presencial em Recife, presencial desabilitado | 60,0 | `recommended` | localidade 20 e risco de modalidade | nao eliminatorio, mas ver F19A-002 |
| s10 remoto nos Estados Unidos | 60,0 | `review_required` | revisao: remoto no Brasil nao confirmado | correto |
| s11 junior fora das senioridades | 56,0 | `review_required` | risco de senioridade, sem eliminacao | correto |
| s12 vaga encerrada | 0,0 | `not_recommended` | `availability.closed` | correto |

Todas as avaliacoes trazem regras aplicadas, pontos fortes, competencias
transferiveis, lacunas, riscos, revisao humana e rastreabilidade completa
(`ResumeVersion`, `PreferenceVersion`, `ScoringPolicyVersion`,
`deterministic-scorer-4`, hash da entrada, postings e observacoes).

Persistencia e historico:

| Verificacao | Resultado |
|---|---|
| Retry com o mesmo `--request-id` | mesma avaliacao, `Created: no`, 12 avaliacoes mantidas |
| Nova requisicao com as mesmas entradas | nova avaliacao append-only com o mesmo score (56,00) |
| Preferencia alterada (aceitar `junior`) por `import-profile` | novas versoes auditaveis (ator diferente) |
| `schedule-matching-reevaluation` | 12 matches desatualizados, 12 agendados |
| `run-matching-worker` | 12 avaliacoes criadas, depois `no_job` |
| Historico de s11 | 56 (original), 56 (nova requisicao), 66 `recommended` com a nova `PreferenceVersion` |
| Segundo agendamento | 0 desatualizados, 12 atuais |
| Versionamento | 25 avaliacoes, todas `deterministic-scorer-4`, uma `ScoringPolicyVersion` |
| Reinicio do PostgreSQL | 25 avaliacoes e 12 matches antes e depois |

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| F19A-001 | `MINOR` | Em s04, Kotlin, apenas estudado no perfil e opcional na vaga, aparece em "Pontos fortes" (`technology:kotlin`) e soma 8 pontos de aderencia direta: a aderencia direta usa todas as competencias com evidencia (`validated_skill_names()`), inclusive estudo, enquanto as lacunas usam somente a evidencia profissional. Comportamento anterior ao algoritmo 4; nao inventa experiencia, mas a explicacao nao distingue estudo de experiencia profissional | `DEFERRED`: backlog de calibracao (ponderar a aderencia direta pelo tipo de evidencia e rotular a origem na explicacao), com revisao da politica |
| F19A-002 | `MINOR` | Em s09, vaga presencial fora das localidades aceitas e com presencial desabilitado recebe `recommended` (60,0): o peso da localidade reduz pouco a prioridade. Preferencias sao nao eliminatorias por regra, mas a recomendacao pode surpreender o usuario | `DEFERRED`: backlog de calibracao de pesos e limiares por usuario, a validar no aceite com dados reais |

| F19A-003 | `IMPORTANT` | O registro nao inscrevia integralmente o lote (ordem, escopo de 19B, limites de 2 e 3 chamadas e total de 5), exigido pela secao 14 em cada registro | corrigido na secao "Objetivo e autorizacao"; revisao na chamada 2 |

Falsos negativos: nenhum observado nos cenarios. Falsos positivos: F19A-001 e
F19A-002, ambos de calibracao, sem violacao das regras permanentes.

## Limitacoes e dependencias

- Validado agora: o fluxo de matching por importacao manual (passos 1 a 5 e
  parte do 7 da "Validacao inicial" de `docs/LOCAL_MVP_ACCEPTANCE.md`) com dados
  ficticios, inclusive persistencia apos reinicio do banco.
- Depende do usuario e de autorizacao: a mesma validacao com Profile e vagas
  reais em `config/local/`, os passos 6 (salvar, interessar, ignorar e
  candidatura manual pelo dashboard) e 8 (falsos positivos e negativos em vagas
  reais), e o reinicio da API com o dashboard.
- Depende de etapas futuras: o piloto de duas semanas do feed automatico (10C e
  10D) e o aceite local (10E); nenhum dos dois foi executado ou declarado.
- Limitacoes conhecidas do algoritmo 4 permanecem (cabecalhos da descricao por
  linha, cabecalho desconhecido sem `:` em requisitos estruturados).
- A suite existente (682 testes no CI de `accf654`) cobre as regras de escopo,
  o modelo de referencia e a persistencia; esta validacao nao a repetiu.

## Gates

Somente documental: `git diff --check`, ASCII, links relativos, SHAs completos
e arquivos alterados somente em `docs/`: todos conferidos, sem ocorrencias.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Parecer |
|---|---|---|---|
| 1 | `accf654b934246a7b7926368ee158957f2c17377..c715781488efd4c5587288be039d8d820f08ca7b` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: cenarios e conclusoes coerentes com ADR-0022, plano e scorer; F19A-001 e F19A-002 confirmados como `MINOR`; F19A-003 `IMPORTANT`; 138 s; 68.107 tokens; 10 comandos; runner PID 34046; resposta revalidada |
| 2 | `c715781488efd4c5587288be039d8d820f08ca7b..<candidato do handoff>` | `gpt-5.6-sol`, `low` | pendente |

## Proxima acao

Chamada 2, ultima de 19A: revisao do delta (esforco `low`: texto do registro
alinhado ao lote ja inscrito e revisado no roadmap). Com `APPROVED`, publicar,
verificar o CI e seguir para 19B.
