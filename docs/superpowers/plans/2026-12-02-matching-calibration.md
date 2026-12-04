# Calibracao do matching (20D, Etapa 10B3) - Plano

Implementa o [ADR-0026](../../adr/0026-matching-calibration.md). Altera a
politica de scoring, a projecao do scorer e uma coluna persistida (migration),
logo passa pelo Codex antes da implementacao (secao 5).

## Contratos, regras duplicadas e responsabilidades transversais

- Contrato compartilhado: `BusinessRules` (schema das regras, revisao 4), o
  modelo de projecao `JobPosting` e `ScoreEvaluation`; a API e o frontend
  continuam gerados do FastAPI (ADR-0024), e `interview_potential_heuristic`
  ja e anulavel no contrato do dashboard.
- Regras que nao podem ser duplicadas: a evidencia de tecnologia continua
  exclusivamente no analisador estrutural (`job_requirements.py`); a
  consolidacao entre publicacoes fica somente em `matching_projection.py`; a
  distincao profissional ou nao usa somente
  `SkillEvidence.professionally_validated` e `evidence_type`, como as lacunas
  ja fazem.
- Responsabilidades transversais: versionamento (revisao da politica,
  `ALGORITHM_VERSION`, hash de entrada) e invalidacao existentes (ADR-0012),
  sem mecanismo novo; preservacao do historico (avaliacoes append-only).

## Decisoes de implementacao

1. **Aderencia direta** (`scorer.py`): `direct.technology.matches` usa somente
   tecnologias com validacao profissional; as demais coincidencias geram
   `transferability.technology.non-professional` com evidencia
   `tecnologia (origens)`, somando
   `scoring.technology.non_professional_match_points` por tecnologia ate
   `maximum_non_professional_points` ao score de transferibilidade, e entram em
   `transferable_skills` rotuladas; `direct_matches` so tem evidencia
   profissional.
   **Agregacao das evidencias (F20D-001).** Duas etapas, cada uma com uma
   responsabilidade:
   - Projecao do perfil (`matching_projection.project_candidate_profile`):
     preserva toda evidencia distinta. A evidencia profissional de
     `experiences[].skills` entra sempre que ainda nao houver evidencia
     profissional validada com o mesmo nome (comparado por `casefold`), mesmo
     que o nome exista em `skills` com outro tipo; nenhuma evidencia e apagada.
     A projecao nao conhece aliases e nao canonicaliza.
   - Scorer: agrupa todas as evidencias por tecnologia canonica
     (`canonical_technology` com os aliases da politica, como as lacunas ja
     fazem). A tecnologia e profissional quando qualquer evidencia do grupo tem
     `professionally_validated`; somente entao conta como aderencia direta. Caso
     contrario, o rotulo lista todas as origens distintas do grupo na ordem de
     `EvidenceType` (`technology:kotlin (study)`,
     `technology:kotlin (project, study)`), sem escolher uma "mais forte".
2. **Modalidade desabilitada** (`location.py`): com
   `work_modes.disabled_work_mode_requires_review = true`, vaga hibrida ou
   presencial com a modalidade desabilitada acrescenta motivo de revisao
   (`location.work-mode-disabled`) alem do risco atual; o `_recommendation`
   existente limita a `review_required`. Score inalterado.
3. **Consolidacao** (`matching_projection.py`): funcao pura por campo sobre as
   observacoes correntes ordenadas; resultado com valor e conflitos;
   `JobPosting` ganha `consolidation_conflicts: list[str]` (nomes dos campos);
   conflito torna `human_review_required` verdadeiro e o scorer registra
   `review.source-conflict` com os campos. `SourceObservation` continua por
   publicacao, sem consolidar. Regras da decisao 3 do ADR. Comparacao: textos
   (pais, estado, cidade, regiao, idioma) por `normalize_text`, enums por
   igualdade; `WorkMode.UNKNOWN` e texto vazio contam como ausentes; o valor
   usado e o da observacao mais recente que o informa. Cada campo da localidade
   e consolidado separadamente: todo valor usado foi informado por alguma fonte,
   e uma combinacao incoerente entre fontes (pais de uma, cidade de outra) nao e
   eliminada nem promovida, porque `matching_location_group` ja exige pais e
   estado conhecidos compativeis.
4. **Realocacao** (`job_requirements.py`, `scorer.py` e regras): duas listas
   configuraveis, `risk_rules.mandatory_relocation_terms` (frases que ja
   expressam a obrigacao: `relocation required`, `must relocate`,
   `relocation is mandatory`, `realocacao obrigatoria`, `mudanca obrigatoria`)
   e `risk_rules.relocation_negation_terms` (`no`, `not`, `nao`, `sem`,
   `without`). Uma funcao unica `requires_relocation(job, terms, negations)`
   divide titulo, descricao e requisitos nas clausulas do analisador
   (`_CLAUSE_BREAK`) e retorna verdadeiro somente quando alguma clausula contem
   uma frase configurada (`contains_term`, limites de palavra) e nenhuma
   negacao configurada. O analisador de listas de tecnologia nao e reutilizado
   para isso: sondado, ele classifica `No relocation required.` como exigido e,
   em requisitos, `Relocation assistance available.` como exigido. Na duvida o
   resultado e desconhecido, nunca negativo: o scorer recebe
   `relocation_required=True` somente com a frase sem negacao, senao `None`
   (o modelo continua aceitando `False` para fontes futuras que o informem).
   A funcao e aplicada no scorer sobre a vaga, sem gravar o valor na projecao
   canonica.
5. **Indicador de entrevista**: `interview_potential_heuristic: float | None`
   em `domain/models.ScoreEvaluation` e em `domain/matching` (avaliacao
   persistida), `None` em novas avaliacoes; migration Alembic torna a coluna
   anulavel mantendo o check para valores presentes; `matching_repository`,
   `dashboard_query` (sem `float(None)`), `csv_report` e `markdown` tratam nulo
   ("nao estimado"); nenhum backfill.
   **Rollback (F20D-002).** O `downgrade` e guardado: verifica, na mesma
   transacao, se existe linha com o indicador nulo; se existir, falha com
   mensagem explicita sem alterar dados (nao exclui linhas nem copia o score);
   se nao existir, restaura `NOT NULL`. O fixture de sessao PostgreSQL trunca as
   tabelas antes do `downgrade base` final, para que o teardown nao dependa de
   nulos deixados pelo ultimo teste.
6. **Versionamento**: `config/business_rules.example.toml` com as chaves novas
   e `revision = 4`; defaults no modelo iguais ao exemplo;
   `ALGORITHM_VERSION = "deterministic-scorer-5"`; teste de politica atualizado.
7. **Documentacao**: ADR-0026 e indice; ROADMAP (10B3); registro.

## Esclarecimentos da implementacao

Sem desvio de decisao; registrados para revisao:

- Todo membro `unknown` de enumeracao (modalidade, contrato e senioridade) conta
  como ausente, como `WorkMode.UNKNOWN`; texto vazio de cidade deixa de gerar
  `Location` invalida tambem em `SourceObservation`.
- O CSV grava celula vazia para o indicador desconhecido (coluna numerica); o
  Markdown mostra "nao estimado"; a API ja expunha `null`.
- O motivo `review.source-conflict` usa a categoria `risk` com impacto 0; o
  motivo `location.work-mode-disabled`, a categoria `location` com impacto 0.
- `application/consolidation.py` (`JobConsolidator`) nao e a consolidacao
  canonica: atende somente ao relatorio ficticio do comando `mock-report`, com
  confianca declarada por fonte ficticia. A projecao do matching continua sem
  usa-lo; unificar os dois fica fora da 10B3 e nao muda nenhuma avaliacao
  persistida.
- Os insumos da 19A nao foram guardados no repositorio; os 12 cenarios foram
  recriados com dados ficticios em `tests/scoring_scenarios.py` a partir do
  registro da 19A, com os valores do `deterministic-scorer-4` medidos nos mesmos
  construtores antes da mudanca.

## Testes

- Modelo de referencia independente da consolidacao, escrito a partir do ADR
  (nao do codigo), comparado com a projecao em todas as combinacoes de ate
  tres publicacoes x valores {ausente, A, B} por campo e em casos aleatorios
  com semente fixa; ordem das observacoes nao altera valores nem conflitos.
- Sensibilidade, um campo por vez sobre uma vaga e um perfil base: cada campo
  da projecao e cada preferencia alterados isoladamente mudam somente as
  dimensoes e motivos esperados; campo desconhecido nunca reduz abaixo do
  valor neutro.
- Regressao dos cenarios s01 a s12 da 19A: s04 sem Kotlin em pontos fortes e
  com Kotlin rotulado como estudo; s09 em `review_required` com motivo; demais
  cenarios com recomendacao inalterada (diferencas de score registradas).
- Agregacao de evidencias (F20D-001): tecnologia em `skills` como estudo e em
  uma experiencia profissional conta como direta; nomes com caixa diferente;
  aliases que convergem (`Postgres` estudo e `PostgreSQL` profissional) contam
  como direta; somente origens nao profissionais geram o rotulo com todas as
  origens; nenhuma evidencia some da projecao do perfil.
- Sensibilidade da politica (F20D-003), uma chave por vez sobre a mesma vaga e
  perfil: alterar `non_professional_match_points` muda somente a
  transferibilidade e o motivo correspondente; alterar
  `maximum_non_professional_points` limita a soma no novo teto; desligar
  `disabled_work_mode_requires_review` remove somente o motivo
  `location.work-mode-disabled` e o limite de recomendacao, com score e
  presenca da vaga inalterados; trocar `mandatory_relocation_terms` faz somente
  os termos configurados (com limites de palavra e sem negacao na clausula)
  produzirem o risco de realocacao, e o termo anterior deixa de produzir;
  remover uma palavra de `relocation_negation_terms` faz a clausula com ela
  voltar a produzir o risco.
- Fronteiras: pontos nao profissionais no teto e teto + 1 tecnologia;
  limiar de revisao n e n-1 com modalidade desabilitada.
- Realocacao: frase presente em titulo, descricao e requisitos; ausente;
  negada (`Relocation is not required.`, `No relocation required.`,
  `Realocacao nao obrigatoria.`); mencao sem obrigacao
  (`Relocation assistance available.`, `We offer relocation`) sem falso
  positivo; frase e negacao em clausulas diferentes (`Relocation required; no
  visa sponsorship.` e verdadeiro); fronteira de palavra (`relocation
  requiredness` nao casa).
- Persistencia (PostgreSQL): avaliacao nova com indicador nulo; avaliacao
  anterior preservada com valor; `upgrade` com valores historicos os mantem;
  `downgrade` sem nulos restaura `NOT NULL`; `downgrade` com um nulo falha e
  deixa linhas, valores e schema inalterados; `upgrade` final volta ao head;
  `alembic check`; invalidacao gera avaliacao nova com `deterministic-scorer-5`
  e politica 4 mantendo a anterior.
- Gates completos, contratos regenerados (OpenAPI deve ficar inalterado ou
  regenerado) e E2E de regressao.

## Criterios de aceite

- aderencia direta distingue evidencia profissional, estudo e interesse;
- campos da projecao somente com valor confirmado e consolidados por evidencia
  entre publicacoes, com conflitos sinalizados;
- o score nao e apresentado como probabilidade de entrevista;
- testes de sensibilidade e regressao; avaliacoes historicas preservadas.

## Orcamento

Ate 4 chamadas: plano e ADR (`high`), candidato (`high`), delta e reserva.
