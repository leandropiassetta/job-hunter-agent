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
   `tecnologia (tipo de evidencia)`, somando
   `scoring.technology.non_professional_match_points` por tecnologia ate
   `maximum_non_professional_points` ao score de transferibilidade, e entram em
   `transferable_skills` rotuladas; `direct_matches` so tem evidencia
   profissional. O tipo exibido e o da evidencia mais forte da competencia
   (`project`, `education`, `study`, `validated_statement`).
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
   publicacao, sem consolidar. Regras da decisao 3 do ADR.
4. **Realocacao** (`scorer.py` e regras): `risk_rules.mandatory_relocation_terms`
   (lista configuravel, casada pelo mesmo `normalize_text` e limites de palavra
   usados para os termos de ingles) aplicada ao texto da vaga na projecao do
   scorer; encontrada, `relocation_required=True`; senao `None`.
5. **Indicador de entrevista**: `ScoreEvaluation.interview_potential_heuristic:
   float | None`, `None` em novas avaliacoes; migration Alembic torna a coluna
   anulavel mantendo o check para valores presentes; `dashboard_query`,
   `csv_report` e `markdown` tratam nulo ("nao estimado"); nenhum backfill.
6. **Versionamento**: `config/business_rules.example.toml` com as chaves novas
   e `revision = 4`; defaults no modelo iguais ao exemplo;
   `ALGORITHM_VERSION = "deterministic-scorer-5"`; teste de politica atualizado.
7. **Documentacao**: ADR-0026 e indice; ROADMAP (10B3); registro.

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
- Fronteiras: pontos nao profissionais no teto e teto + 1 tecnologia;
  limiar de revisao n e n-1 com modalidade desabilitada.
- Realocacao: termo presente em descricao e requisitos, ausente, negado
  ("relocation is not required") sem falso positivo.
- Persistencia (PostgreSQL): avaliacao nova com indicador nulo; avaliacao
  anterior preservada com valor; migration `upgrade`/`downgrade` e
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
