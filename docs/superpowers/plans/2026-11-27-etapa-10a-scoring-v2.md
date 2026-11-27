# Etapa 10A: Scoring v2 e preferencias por usuario - Plano de implementacao

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Registrar o escopo do MVP SaaS (ADR-0021) e tornar o scoring deterministico
correto e sensivel as preferencias de cada usuario antes de construir telas novas.

**Architecture:** O scorer continua uma funcao pura sobre projecoes reconstruiveis. A
logica nova fica em modulos focados (`scoring/signals.py`, `scoring/location.py`,
`scoring/preferences.py`) chamados por `DeterministicScorer.score`. Cada comportamento
novo nasce configuravel e com default neutro; a Task 8 ativa os valores na politica
revisao 2 e sobe o algoritmo para `deterministic-scorer-2`. A invalidacao existente
(ADR-0012) reavalia os matches antigos sem apagar historico.

**Tech Stack:** Python 3.12, Pydantic 2, pytest, Ruff, MyPy strict. Nenhuma dependencia nova.

**Spec:** `docs/adr/0021-saas-mvp-scope-and-sequence.md` (criado na Task 1), que registra
o plano mestre aprovado em 2026-11-27. Esta etapa implementa as Fases 0 e 1 desse plano.

## Global Constraints

- Testes usam somente dados ficticios e nunca acessam a rede.
- Testes PostgreSQL usam
  `JOB_HUNTER_TEST_DATABASE_URL=postgresql+psycopg://job_hunter:local-development-only@127.0.0.1:55432/job_hunter_test`
  e `JOB_HUNTER_REQUIRE_POSTGRES_TESTS=1`. Nunca apontar testes para o banco `job_hunter`.
- Nenhuma regra elimina vaga: todo ajuste novo e nao eliminatorio, e dado ausente e
  desconhecido, nao divergencia.
- Todo campo novo de configuracao tem default que preserva o comportamento atual. A
  Task 8 e a unica que muda valores da politica.
- O snapshot da politica e identificado por `policy_id` + `revision`
  (`src/job_hunter/application/matching.py:457-476`): qualquer mudanca na saida de
  `BusinessRules.model_dump` exige nova revisao. Entre as Tasks 2 e 7 nao avaliar vagas
  no banco local `job_hunter`.
- Explicacoes do scorer continuam em ingles. Documentos versionados seguem o padrao do
  repositorio: portugues sem acentos.
- Ao fim de cada task: `.venv/bin/ruff check src tests`,
  `.venv/bin/ruff format --check src tests` e `.venv/bin/mypy src tests` sem erros.
- Uma task gera um commit com assunto `tipo: descricao` e o trailer
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`, seguido de `git push` da
  branch `agent/saas-mvp`. Nenhum PR.

## Review Focus

1. Candidato sem grupos aceitos e vaga hibrida numa cidade conhecida nao recebe a nota
   da regiao: recebe 30 com revisao. Teste na Task 5.
2. Titulos femininos ou neutros em portugues ("Desenvolvedora Python", "Engenheira de
   Software") contam como engenharia; "Business Developer" nao conta. Testes na Task 8.
3. "Google", "MongoDB" e "go-to-market" nao viram evidencia de Go. Testes na Task 2.
4. Uma localidade dos Estados Unidos com sigla igual a uma UF ("Charleston, SC, United
   States" ou "Sao Jose, SC" com pais US) nao cai na Grande Florianopolis. Testes nas
   Tasks 4 e 5.
5. Coletar duas vezes a mesma resposta do Greenhouse gera hashes identicos, sem
   observacoes novas alem da migracao unica. Teste na Task 4.

## Preparacao (ja executada)

- Branch `agent/saas-mvp` criada a partir de `agent/phase-3-source-discovery`.
- PostgreSQL do Compose ativo. Linha de base com a suite completa e PostgreSQL:
  243 testes passando, nenhum pulado.

Comando da suite completa, usado nas verificacoes:

```bash
JOB_HUNTER_TEST_DATABASE_URL='postgresql+psycopg://job_hunter:local-development-only@127.0.0.1:55432/job_hunter_test' \
JOB_HUNTER_REQUIRE_POSTGRES_TESTS=1 .venv/bin/pytest -q
```

---

### Task 1: ADR-0021 e roadmap do MVP SaaS

**Files:**
- Create: `docs/adr/0021-saas-mvp-scope-and-sequence.md`
- Commit: `docs/superpowers/plans/2026-11-27-etapa-10a-scoring-v2.md` (este plano)
- Modify: `docs/adr/README.md` (indice), `docs/ROADMAP.md`, `README.md` (secao
  "Proximo incremento"), `AGENTS.md` (secao "Estado atual"), `docs/PRODUCT_SPEC.md`
  (paragrafo do proximo incremento na secao 2), `docs/ARCHITECTURE.md` (secao 1)

**Interfaces:**
- Produces: a numeracao `Etapa 10A` a `Etapa 10G`, usada pelo ROADMAP e pela Task 8.

- [ ] **Step 1: Escrever o ADR-0021**

  Formato dos ADRs existentes: titulo, `Status: Aceito`, `Data: 2026-11-27`, a linha
  `Complementa: ADR-0020` e as secoes Contexto, Decisao, Consequencias e Alternativas
  consideradas. A Decisao registra:
  - publico: cadastro aberto com teto configuravel de contas e cotas por usuario;
  - vagas: Greenhouse, Lever e Ashby a partir de uma lista curada e revisada de
    empresas, mais "colar vaga". Gupy (API oficial so para clientes Enterprise),
    LinkedIn e Indeed ficam fora;
  - perfil: formulario com o texto do curriculo colado, sem IA;
  - interface: SPA React + TypeScript + Vite servida pelo FastAPI na mesma origem;
  - custo alvo: ate US$ 15 por mes;
  - foco: vagas de engenharia de software no Brasil;
  - sequencia:
    - 10A: scoring v2;
    - 10B: API JSON e SPA;
    - 10C: feed automatico e worker continuo;
    - 10D: Lever, Ashby e registro curado de fontes;
    - 10E: aceite local (gate humano);
    - 10F: endurecimento para cadastro aberto;
    - 10G: infraestrutura e lancamento (gate humano);
  - gates:
    - o ADR-0020 continua valendo;
    - nenhuma conta externa antes da aprovacao da 10G;
    - a porta de IA passa a ser a Etapa 11.

  Alternativas consideradas:
  - publicar antes do aceite: rejeitada;
  - Next.js com servidor Node: rejeitada (processo extra, proxy, revisao de CSP e
    cookies, custo);
  - IA para extrair o perfil: adiada;
  - segundo conector so depois da IA: rejeitada, porque fontes automaticas sao
    requisito do MVP.

- [ ] **Step 2: Reestruturar `docs/ROADMAP.md`**
  - **Etapa 9:** status passa a "concluida parcialmente". Os itens restantes
    (observabilidade, retencao, exportacao e liberacao externa) passam para a
    Etapa 10 (ADR-0021).
  - **Nova `### Etapa 10 - MVP SaaS`** (status: em andamento), inserida antes da
    atual Etapa 10. Ela tem subsecoes `#### Etapa 10A` a `#### Etapa 10G`: a 10A em
    andamento, as demais planejadas. Cada subsecao traz escopo e criterio de aceite
    em 2 a 4 linhas, tirados do ADR-0021.
  - **Renumeracao:**
    - "Etapa 10 - Porta de IA em shadow mode" vira "Etapa 11";
    - "Etapa 11 - Segundo conector real" e removida, e seus criterios de aceite vao
      para a 10D;
    - as Etapas 12 a 14 continuam como estao.

- [ ] **Step 3: Atualizar README, AGENTS, PRODUCT_SPEC, ARCHITECTURE e o indice de ADRs**

  Trocar a frase de "proximo incremento e o aceite local" por:
  "A Etapa 10 (MVP SaaS, ADR-0021) esta em andamento, comecando pela 10A. O aceite
  local (10E) continua obrigatorio antes de escolher hospedagem, IdP ou modelos de IA."

  Incluir a linha do ADR-0021 em `docs/adr/README.md`.

- [ ] **Step 4: Verificar**

  Run: `grep -rn "Segundo conector real" README.md AGENTS.md docs`
  Expected: nenhuma ocorrencia.

  Run: `grep -rl "ADR-0021" README.md AGENTS.md docs`
  Expected: inclui `docs/adr/README.md`, `docs/ROADMAP.md` e
  `docs/adr/0021-saas-mvp-scope-and-sequence.md`.

- [ ] **Step 5: Commit e push**

```bash
git add docs/adr/0021-saas-mvp-scope-and-sequence.md docs/adr/README.md docs/ROADMAP.md \
  README.md AGENTS.md docs/PRODUCT_SPEC.md docs/ARCHITECTURE.md \
  docs/superpowers/plans/2026-11-27-etapa-10a-scoring-v2.md
git commit -m "docs: adopt SaaS MVP scope and sequence" \
  -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git push -u origin agent/saas-mvp
```

---

### Task 2: Correspondencia precisa de termos

**Files:**
- Create: `src/job_hunter/scoring/signals.py`, `tests/unit/scoring/test_normalization.py`,
  `tests/unit/scoring/test_signals.py`
- Modify: `src/job_hunter/scoring/normalization.py`,
  `src/job_hunter/config/models.py:112-161`,
  `src/job_hunter/scoring/scorer.py:69-221` (deteccao de cargo, tecnologia e
  fundamentos) e `:397-399` (remover `_matches`)
- Test: `tests/unit/config/test_rules.py`, `tests/unit/scoring/test_scorer.py`

**Interfaces:**
- Produces:
  - `contains_exact_term(text: str, term: str, *, excluded_phrases: Sequence[str] = ()) -> bool`
    em `scoring/normalization.py`. A comparacao diferencia maiusculas, usa bordas de
    palavra no texto original e remove antes as frases excluidas, sem diferenciar
    maiusculas.
  - `canonical_technology(value: str, aliases: Mapping[str, Sequence[str]], case_sensitive_aliases: Mapping[str, Sequence[str]] | None = None) -> str`.
    Mantem a busca atual e, se nada casar, compara `normalize_text(value)` por
    igualdade com cada alias sensivel a maiusculas normalizado.
  - `signal_matches(signal: SignalRule, *, title: str, text: str, case_sensitive_exclusions: Sequence[str] = ()) -> bool`
    em `scoring/signals.py`. Regras:
    - o texto avaliado e `title` se `signal.title_only`, senao `text`;
    - qualquer `excluded_terms` presente (via `contains_term`) faz o resultado ser
      falso;
    - verdadeiro se algum `terms` casar via `contains_term`, ou algum
      `case_sensitive_terms` casar via `contains_exact_term` com as exclusoes.
  - Configuracao, todos com default vazio ou falso:
    - `TechnologyScoring.case_sensitive_aliases: dict[str, list[str]]`. As chaves
      precisam existir em `aliases`; caso contrario, a mensagem de erro contem
      "configured technologies".
    - `SignalRule.case_sensitive_terms: list[str]`
    - `SignalRule.excluded_terms: list[str]`
    - `SignalRule.title_only: bool`
    - `ScoringRules.case_sensitive_exclusions: list[str]`

- [ ] **Step 1: Escrever os testes que falham**

`tests/unit/scoring/test_normalization.py`:

```python
"""Precise term matching for ambiguous technology names."""

from job_hunter.scoring.normalization import canonical_technology, contains_exact_term


def test_exact_term_requires_case_and_word_boundaries() -> None:
    assert contains_exact_term("Experience with Go and Kafka", "Go")
    assert contains_exact_term("Stack: Go/PostgreSQL", "Go")
    assert not contains_exact_term("We go to market fast", "Go")
    assert not contains_exact_term("Google, MongoDB and Django", "Go")


def test_exact_term_ignores_excluded_phrases_case_insensitively() -> None:
    exclusions = ["go-to-market", "go-live"]

    assert not contains_exact_term(
        "Join our Go-To-Market squad", "Go", excluded_phrases=exclusions
    )
    assert contains_exact_term("Go services before the go-live", "Go", excluded_phrases=exclusions)


def test_case_sensitive_aliases_canonicalize_structured_values() -> None:
    aliases = {"go": ["golang"], "java": ["java", "spring boot"]}
    case_sensitive = {"go": ["Go"], "java": ["Spring"]}

    assert canonical_technology("Go", aliases, case_sensitive) == "go"
    assert canonical_technology("Golang", aliases, case_sensitive) == "go"
    assert canonical_technology("Spring", aliases, case_sensitive) == "java"
    assert canonical_technology("Kafka", aliases, case_sensitive) == "kafka"
```

`tests/unit/scoring/test_signals.py`:

```python
"""Configurable role and fundamental signal matching."""

from job_hunter.config.models import SignalRule
from job_hunter.scoring.signals import signal_matches


def test_title_only_signal_ignores_description() -> None:
    signal = SignalRule(id="developer-title", terms=["developer"], points=30, title_only=True)

    assert signal_matches(signal, title="Python Developer", text="Python Developer. Build APIs.")
    assert not signal_matches(
        signal, title="Account Executive", text="Account Executive. Support each developer."
    )


def test_excluded_terms_block_a_signal() -> None:
    signal = SignalRule(
        id="developer-title",
        terms=["developer"],
        points=30,
        title_only=True,
        excluded_terms=["business developer"],
    )

    assert not signal_matches(signal, title="Business Developer", text="Business Developer")


def test_case_sensitive_terms_use_original_text() -> None:
    signal = SignalRule(id="apis", terms=["restful"], points=15, case_sensitive_terms=["REST"])

    assert signal_matches(signal, title="", text="Design REST endpoints")
    assert not signal_matches(signal, title="", text="Help the rest of the team")
```

Em `tests/unit/config/test_rules.py`:

```python
def test_case_sensitive_aliases_must_reference_configured_technologies(
    rules: BusinessRules,
) -> None:
    payload = rules.model_dump(mode="python")
    payload["scoring"]["technology"]["case_sensitive_aliases"] = {"cobol": ["COBOL"]}

    with pytest.raises(ValidationError, match="configured technologies"):
        BusinessRules.model_validate(payload)
```

Em `tests/unit/scoring/test_scorer.py` (acrescentar `import pytest`):

```python
def _precise_rules(rules: BusinessRules) -> BusinessRules:
    payload = rules.model_dump(mode="python")
    payload["scoring"]["technology"]["aliases"]["go"] = ["golang"]
    payload["scoring"]["technology"]["case_sensitive_aliases"] = {"go": ["Go"]}
    payload["scoring"]["case_sensitive_exclusions"] = ["go-to-market"]
    return BusinessRules.model_validate(payload)


@pytest.mark.parametrize(
    ("description", "detected"),
    [
        ("Partner with the go-to-market team.", False),
        ("Integrate with Google and MongoDB.", False),
        ("Build payment services in Go.", True),
    ],
)
def test_go_detection_is_precise(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
    description: str,
    detected: bool,
) -> None:
    job = _job(pipeline_result, "mock-nimbus-dotnet-backend").model_copy(
        update={
            "description": description,
            "requirements": [],
            "technologies": [],
            "primary_technology": None,
        }
    )

    evaluation = DeterministicScorer().score(
        job, candidate, _precise_rules(rules), evaluated_at=reference_time
    )

    assert ("technology:go" in evaluation.direct_matches) is detected
```

- [ ] **Step 2: Rodar e confirmar a falha**

  Run: `.venv/bin/pytest tests/unit/scoring tests/unit/config/test_rules.py -q`
  Expected: FAIL por `ImportError` (`contains_exact_term`, `signals`) e por
  `ValidationError` de campo extra.

- [ ] **Step 3: Implementar `contains_exact_term` e o novo parametro de `canonical_technology` em `scoring/normalization.py`**

  Remover as frases com `re.sub(re.escape(frase), " ", texto, flags=re.IGNORECASE)` e
  buscar `rf"(?<!\w){re.escape(term)}(?!\w)"` sem `IGNORECASE`.

- [ ] **Step 4: Adicionar os campos de configuracao e o validador em `config/models.py`**

- [ ] **Step 5: Criar `signal_matches` em `scoring/signals.py`**

- [ ] **Step 6: Integrar no scorer**
  - Sinais de cargo: `signal_matches(signal, title=job.title, text=job_text, case_sensitive_exclusions=rules.scoring.case_sensitive_exclusions)`.
  - Fundamentos da vaga: a mesma chamada.
  - Fundamentos do candidato: `title=candidate_text, text=candidate_text`.
  - Deteccao de tecnologia: alem dos aliases atuais, somar os de
    `case_sensitive_aliases` que casarem via
    `contains_exact_term(job_text, term, excluded_phrases=rules.scoring.case_sensitive_exclusions)`.
  - Toda chamada a `canonical_technology` recebe
    `rules.scoring.technology.case_sensitive_aliases`.
  - Remover `DeterministicScorer._matches`.

- [ ] **Step 7: Rodar os testes, o lint e os tipos**

  Run: `.venv/bin/pytest tests/unit -q && .venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests && .venv/bin/mypy src tests`
  Expected: tudo PASS.

- [ ] **Step 8: Commit e push**

```bash
git add src/job_hunter/scoring src/job_hunter/config/models.py tests/unit/scoring tests/unit/config/test_rules.py
git commit -m "feat: match ambiguous scoring terms precisely" \
  -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git push
```

---

### Task 3: UF no conteudo canonico da vaga

**Files:**
- Modify:
  - `src/job_hunter/domain/catalog.py:102-122` (`SourcePostingContent`);
  - `src/job_hunter/application/catalog.py:30` (`CATALOG_SCHEMA_VERSION`);
  - `src/job_hunter/application/matching_projection.py:133-137` e `:178-182` (os dois
    `Location(...)`);
  - `config/manual_job_import.example.toml` (acrescentar `state_code = "EX"` depois
    de `city`).
- Test:
  - `tests/unit/domain/test_saas_models.py`;
  - `tests/unit/application/test_matching_projection.py`;
  - `tests/unit/infrastructure/test_local_job_import.py`;
  - `tests/unit/application/test_catalog_service.py`.

**Interfaces:**
- Produces:
  - `SourcePostingContent.state_code: str | None`, com `strip`, maiusculas e de 1 a 3
    caracteres via `StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=3)`;
  - `CATALOG_SCHEMA_VERSION = "2"`;
  - nas duas projecoes, `Location(..., state_code=content.state_code)`.

- [ ] **Step 1: Escrever os testes que falham**

Em `tests/unit/domain/test_saas_models.py`:

```python
def test_source_posting_content_normalizes_state_code() -> None:
    content = SourcePostingContent(
        title="Pessoa Desenvolvedora Ficticia",
        company="Empresa Ficticia",
        description="Descricao ficticia.",
        state_code=" sc ",
    )

    assert content.state_code == "SC"


def test_source_posting_content_rejects_long_state_code() -> None:
    with pytest.raises(ValidationError):
        SourcePostingContent(
            title="Pessoa Desenvolvedora Ficticia",
            company="Empresa Ficticia",
            description="Descricao ficticia.",
            state_code="ABCD",
        )
```

Em `tests/unit/application/test_matching_projection.py`:
- o helper `_observation` ganha o parametro `state_code: str | None = None`, repassado
  ao `SourcePostingContent`;
- importar `project_job_posting`, `SourcePosting` e `Opportunity`.

```python
def test_job_projection_preserves_state_code(
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    scope = CatalogScope.private(profile_user_id)
    posting_id = uuid4()
    observation = _observation(posting_id, reference_time, payload_character="d", state_code="SC")
    posting = SourcePosting(
        source_posting_id=posting_id,
        scope=scope,
        source_id="manual-entry",
        original_id="fixture-state",
        first_discovered_at=reference_time,
        last_observed_at=reference_time,
        availability=JobAvailability.OPEN,
        current_observation_id=observation.observation_id,
    )
    opportunity = Opportunity(
        scope=scope,
        source_posting_ids=(posting_id,),
        created_at=reference_time,
        updated_at=reference_time,
        deduplication_reasons=("Oportunidade ficticia.",),
    )

    job = project_job_posting(opportunity, [posting], [observation])

    assert job.location.state_code == "SC"
    assert job.observations[0].location.state_code == "SC"
```

Em `tests/unit/infrastructure/test_local_job_import.py` (importar
`build_manual_job_import_from_toml`):

```python
def test_manual_job_toml_accepts_state_code(reference_time: datetime) -> None:
    command = build_manual_job_import_from_toml(
        Path("config/manual_job_import.example.toml").read_bytes(),
        source_reference="manual_job_import.example.toml",
        recorded_at=reference_time,
    )

    assert command.content.state_code == "EX"
```

Em `tests/unit/application/test_catalog_service.py`:

```python
def test_manual_import_records_catalog_schema_two(
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    service, _ = _services(profile_user_id, reference_time)
    content = _content().model_copy(update={"state_code": "SC"})

    created = service.import_manual_job(_command(profile_user_id, reference_time, content=content))

    assert created.observation.schema_version == "2"
    assert created.observation.content.state_code == "SC"
```

- [ ] **Step 2: Rodar e confirmar a falha**

  Run: `.venv/bin/pytest tests/unit/domain/test_saas_models.py tests/unit/application tests/unit/infrastructure/test_local_job_import.py -q`
  Expected: FAIL por campo extra `state_code` e por `schema_version == "1"`.

- [ ] **Step 3: Implementar o campo, subir a versao do schema, ajustar as projecoes e atualizar o exemplo TOML**

- [ ] **Step 4: Rodar a suite completa com PostgreSQL, o lint e os tipos**

  Run: o comando da suite completa (secao Preparacao), depois Ruff e MyPy.
  Expected: tudo PASS. Os testes PostgreSQL de catalogo continuam idempotentes dentro
  da mesma versao.

- [ ] **Step 5: Commit e push**

```bash
git add src/job_hunter/domain/catalog.py src/job_hunter/application/catalog.py \
  src/job_hunter/application/matching_projection.py config/manual_job_import.example.toml tests/unit
git commit -m "feat: preserve job state codes in the catalog" \
  -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git push
```

---

### Task 4: Leitura de localidade textual e Greenhouse v3

**Files:**
- Create: `src/job_hunter/collectors/location_text.py`, `tests/unit/collectors/test_location_text.py`
- Modify: `src/job_hunter/collectors/greenhouse.py:31-33` (versoes), `:107-111`
  (trocar `_country_code` pelo parser) e `:270-281` (conteudo)
- Test: `tests/contract/test_greenhouse_connector.py`

**Interfaces:**
- Consumes: `SourcePostingContent.state_code` (Task 3).
- Produces:
  - `@dataclass(frozen=True, slots=True) class ParsedLocation`, com
    `country_code: str | None`, `state_code: str | None` e `city: str | None`;
  - `parse_location_text(value: str) -> ParsedLocation`;
  - `GREENHOUSE_ADAPTER_VERSION = "greenhouse-job-board-3"`;
  - `GREENHOUSE_SCHEMA_VERSION = "2"`.

Regras do parser (para o que os testes nao determinam):
1. **Segmentos:** separar o texto em `,`, `;`, `/`, `|`, `(`, `)`, ` - `, ` – ` e
   ` — `, descartando segmentos vazios.
2. **Forma de comparacao:** cada segmento e comparado em forma "dobrada", sem acentos,
   em minusculas e com espacos colapsados (mesma regra de `_fold` no conector).
3. **Pais:** se o segmento esta em `COUNTRY_CODES`, ele define o pais (vale o primeiro
   encontrado).
   - `brazil`, `brasil` e `br` viram `BR`.
   - `united states`, `usa` e `us` viram `US`.
   - `portugal` vira `PT`, `argentina` vira `AR`, `mexico` vira `MX`, `colombia` vira
     `CO`, `chile` vira `CL`, `uruguay` vira `UY` e `canada` vira `CA`.
4. **Ignorar:** segmentos de modalidade (`remote`, `remoto`, `remota`, `home office`,
   `hybrid`, `hibrido`, `hibrida`, `onsite`, `on-site`, `presencial`, `anywhere`) e
   de macro-regiao (`latam`, `latin america`, `america latina`, `americas`,
   `worldwide`, `global`, `emea`, `europe`, `north america`).
5. **Sigla de estado:** um segmento de exatamente duas letras que nao e pais vira
   `state_code` em maiusculas (vale a primeira).
6. **Nome de estado:** se o segmento e o nome dobrado de uma das 27 UFs, vira
   `state_code`. As excecoes sao `sao paulo` e `rio de janeiro`: quando ainda nao ha
   cidade, elas tambem viram a cidade, com o texto original.
7. **Cidade:** o primeiro segmento restante vira a cidade, com o texto original sem
   espacos nas pontas.

- [ ] **Step 1: Escrever os testes que falham**

`tests/unit/collectors/test_location_text.py`:

```python
"""Conservative parsing of free-text job locations."""

import pytest

from job_hunter.collectors.location_text import ParsedLocation, parse_location_text


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Remote - Brazil", ParsedLocation(country_code="BR", state_code=None, city=None)),
        ("Brasil (Remoto)", ParsedLocation(country_code="BR", state_code=None, city=None)),
        ("Florianópolis, SC", ParsedLocation(country_code=None, state_code="SC", city="Florianópolis")),
        ("São Paulo, SP, Brazil", ParsedLocation(country_code="BR", state_code="SP", city="São Paulo")),
        ("São Paulo, Brazil", ParsedLocation(country_code="BR", state_code="SP", city="São Paulo")),
        ("Santa Catarina, Brazil", ParsedLocation(country_code="BR", state_code="SC", city=None)),
        ("Hybrid - Rio de Janeiro", ParsedLocation(country_code=None, state_code="RJ", city="Rio de Janeiro")),
        ("Belo Horizonte / Remote", ParsedLocation(country_code=None, state_code=None, city="Belo Horizonte")),
        ("Charleston, SC, United States", ParsedLocation(country_code="US", state_code="SC", city="Charleston")),
        ("Remote - LATAM", ParsedLocation(country_code=None, state_code=None, city=None)),
        ("Cidade Exemplo", ParsedLocation(country_code=None, state_code=None, city="Cidade Exemplo")),
        ("", ParsedLocation(country_code=None, state_code=None, city=None)),
    ],
)
def test_parse_location_text(raw: str, expected: ParsedLocation) -> None:
    assert parse_location_text(raw) == expected
```

Em `tests/contract/test_greenhouse_connector.py`:
- no primeiro teste, acrescentar `assert record.content.city is None` e
  `assert record.content.state_code is None`;
- adicionar:

```python
def test_connector_parses_city_and_state_from_location_text(reference_time: datetime) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200, json={"jobs": [_job(201, location="Florianópolis, SC")]}
        )
    )

    batch = _collect(transport, reference_time)

    content = batch.records[0].content
    assert content.city == "Florianópolis"
    assert content.state_code == "SC"
    assert content.country_code is None
    assert content.region == "Florianópolis, SC"
    assert batch.adapter_version == "greenhouse-job-board-3"
    assert batch.schema_version == "2"


def test_repeated_collection_keeps_payload_hashes_stable(reference_time: datetime) -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"jobs": [_job(301)]}))

    first = _collect(transport, reference_time)
    second = _collect(transport, reference_time)

    assert first.records[0].payload_sha256 == second.records[0].payload_sha256
```

- [ ] **Step 2: Rodar e confirmar a falha**

  Run: `.venv/bin/pytest tests/unit/collectors tests/contract/test_greenhouse_connector.py -q`
  Expected: FAIL por `ModuleNotFoundError` e pela versao do adaptador.

- [ ] **Step 3: Implementar `parse_location_text` com as regras acima**

- [ ] **Step 4: Usar o parser no conector**

  O conteudo passa a ter `country_code`, `state_code` e `city` do parser, e `region`
  com o texto original. Subir as duas versoes.

- [ ] **Step 5: Rodar a suite completa com PostgreSQL, o lint e os tipos**

  Expected: tudo PASS.

- [ ] **Step 6: Commit e push**

```bash
git add src/job_hunter/collectors tests/unit/collectors tests/contract/test_greenhouse_connector.py
git commit -m "feat: parse Greenhouse location text conservatively" \
  -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git push
```

---

### Task 5: Localidade pelas preferencias do usuario

**Files:**
- Create: `src/job_hunter/scoring/location.py`, `tests/unit/scoring/test_location_scoring.py`
- Modify:
  - `src/job_hunter/domain/models.py:61-66` (`CandidatePreferences`);
  - `src/job_hunter/application/matching_projection.py:68-74`;
  - `src/job_hunter/config/models.py:39-45` (`WorkModeRules`);
  - `src/job_hunter/scoring/scorer.py`: `:244-248` (chamada), `:401-461` e `:562-570`
    (mover para o modulo novo).
- Test: `tests/unit/application/test_matching_projection.py`

**Interfaces:**
- Produces:
  - `CandidatePreferences.hybrid_enabled: bool = True` e `onsite_enabled: bool = True`,
    mapeados de `PreferenceContent`;
  - `WorkModeRules.disabled_work_mode_location_score: float = Field(default=30, ge=0, le=100)`;
  - `@dataclass(frozen=True, slots=True) class LocationAssessment`, com
    `score: float`, `reasons: tuple[ScoreReason, ...]`,
    `review_reasons: tuple[str, ...]` e `risks: tuple[str, ...]`;
  - `priority_score(priority: PriorityLevel) -> float`, o mapeamento atual de
    `_priority_score`;
  - `matching_location_group(location: Location, groups: Sequence[LocationGroupRule]) -> LocationGroupRule | None`.
    A cidade casa por igualdade normalizada com o nome canonico ou um alias. Pais e
    UF so sao comparados quando a vaga os informa;
  - `assess_location(job: JobPosting, candidate: CandidateProfileVersion, rules: BusinessRules) -> LocationAssessment`,
    com um unico `ScoreReason` de `rule_id="location.compatibility"`, categoria
    `LOCATION` e `evidence=[cidade ou "unknown", UF ou "unknown", modalidade]`;
  - helper de teste `_snapshot(user_id, reference_time, resume_content, preference_content) -> ProfileSnapshot`
    em `test_matching_projection.py`, reutilizado na Task 6.

Regras de `assess_location`, avaliadas nesta ordem:

| # | Condicao | Nota | Revisao | Risco | A explicacao contem |
|---|---|---|---|---|---|
| 1 | REMOTE, pais BR, `remote_brazil` e `remote_brazil_enabled` | 100 | nao | - | "remote work in Brazil" |
| 2 | REMOTE, pais ausente e cidade casando algum grupo da politica com pais BR | 100 | nao | - | o `label` do grupo |
| 3 | REMOTE nos demais casos | 45 | sim (texto atual) | - | "not confirmed" |
| 4 | HYBRID com `hybrid_enabled` falso, ou ONSITE com `onsite_enabled` falso | `disabled_work_mode_location_score` | nao | `Work mode outside preferences: <modalidade>.` | "outside the candidate's preferences" |
| 5 | HYBRID, ONSITE ou UNKNOWN com cidade casando um grupo em `accepted_location_group_ids` (HYBRID exige `hybrid_in_accepted_groups_enabled`; ONSITE exige `onsite_in_accepted_groups_enabled`) | `priority_score(group.priority)` | nao | - | `The city belongs to configured location group '<id>'.` e, se for o caso, ` The state was not informed by the source.` e ` The work mode was not informed.` |
| 6 | Sem cidade e sem pais | 30 | se `other_locations_require_review` | - | "not informed" |
| 7 | Demais | 30 (0 se `other_locations_keep_eligible` for falso) | se `other_locations_require_review` | - | "outside the candidate's accepted groups" |

- [ ] **Step 1: Escrever os testes que falham**

`tests/unit/scoring/test_location_scoring.py`:

```python
"""Location compatibility driven by each candidate's preferences."""

import pytest

from job_hunter.application.mock_pipeline import MockPipelineResult
from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import WorkMode
from job_hunter.domain.models import CandidateProfileVersion, JobPosting, Location
from job_hunter.scoring.location import assess_location

_FLORIPA = Location(city="Florianopolis", state_code="SC", country_code="BR")


def _job_at(result: MockPipelineResult, location: Location, work_mode: WorkMode) -> JobPosting:
    source = next(item for item in result.jobs if item.group_key == "mock-lumen-frontend")
    return source.model_copy(update={"location": location, "work_mode": work_mode})


def _with_preferences(
    candidate: CandidateProfileVersion, **updates: object
) -> CandidateProfileVersion:
    return candidate.model_copy(
        update={"preferences": candidate.preferences.model_copy(update=updates)}
    )


def test_city_without_state_matches_an_accepted_group(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    job = _job_at(pipeline_result, Location(city="Florianopolis"), WorkMode.HYBRID)

    assessment = assess_location(job, candidate, rules)

    assert assessment.score == 90
    assert assessment.review_reasons == ()
    assert "state was not informed" in assessment.reasons[0].explanation


def test_known_city_requires_an_accepted_group(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    outsider = _with_preferences(candidate, accepted_location_group_ids=[])

    assessment = assess_location(_job_at(pipeline_result, _FLORIPA, WorkMode.HYBRID), outsider, rules)

    assert assessment.score == 30
    assert assessment.review_reasons


@pytest.mark.parametrize(
    "location",
    [
        Location(city="Sao Jose", state_code="PR", country_code="BR"),
        Location(city="Sao Jose", state_code="SC", country_code="US"),
    ],
)
def test_known_state_or_country_mismatch_blocks_the_group(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    location: Location,
) -> None:
    job = _job_at(pipeline_result, location, WorkMode.ONSITE)

    assert assess_location(job, candidate, rules).score == 30


def test_unknown_work_mode_in_accepted_city_uses_group_priority(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    assessment = assess_location(
        _job_at(pipeline_result, _FLORIPA, WorkMode.UNKNOWN), candidate, rules
    )

    assert assessment.score == 90
    assert "work mode was not informed" in assessment.reasons[0].explanation


def test_disabled_work_mode_is_penalized_without_review(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    no_onsite = _with_preferences(candidate, onsite_enabled=False)

    assessment = assess_location(_job_at(pipeline_result, _FLORIPA, WorkMode.ONSITE), no_onsite, rules)

    assert assessment.score == rules.work_modes.disabled_work_mode_location_score
    assert assessment.risks == ("Work mode outside preferences: onsite.",)
    assert assessment.review_reasons == ()


def test_remote_job_in_a_brazilian_region_counts_as_remote_brazil(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    job = _job_at(pipeline_result, Location(city="Florianopolis"), WorkMode.REMOTE)

    assert assess_location(job, candidate, rules).score == 100


def test_remote_job_without_country_requires_review(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    assessment = assess_location(
        _job_at(pipeline_result, Location(), WorkMode.REMOTE), candidate, rules
    )

    assert assessment.score == 45
    assert assessment.review_reasons


def test_unknown_location_remains_eligible(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    assessment = assess_location(
        _job_at(pipeline_result, Location(), WorkMode.UNKNOWN), candidate, rules
    )

    assert assessment.score == 30
    assert "not informed" in assessment.reasons[0].explanation
```

Em `tests/unit/application/test_matching_projection.py`, criar o helper `_snapshot`.
Ele monta `ResumeVersion` e `PreferenceVersion` (versao 1, `created_by="fixture"`,
`_profile_source`) e um `User` com `revision=1` e os dois ids ativos, e retorna
`ProfileSnapshot`. Depois acrescentar o teste:

```python
def test_candidate_projection_carries_work_mode_preferences(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    preferences = preference_content.model_copy(
        update={"hybrid_enabled": False, "onsite_enabled": False}
    )

    candidate = project_candidate_profile(
        _snapshot(profile_user_id, reference_time, resume_content, preferences)
    )

    assert not candidate.preferences.hybrid_enabled
    assert not candidate.preferences.onsite_enabled
```

- [ ] **Step 2: Rodar e confirmar a falha**

  Run: `.venv/bin/pytest tests/unit/scoring/test_location_scoring.py tests/unit/application/test_matching_projection.py -q`
  Expected: FAIL por `ModuleNotFoundError: job_hunter.scoring.location`.

- [ ] **Step 3: Adicionar os campos novos e o mapeamento na projecao**

- [ ] **Step 4: Implementar `scoring/location.py` conforme a tabela e trocar `_location_score` por `assess_location` no scorer**

  O scorer acrescenta os riscos da avaliacao a `risks`.

- [ ] **Step 5: Rodar `.venv/bin/pytest tests/unit -q`, o lint e os tipos**

  Expected: tudo PASS. Os testes existentes do pipeline continuam passando (Sao Jose
  com 90 e remoto Brasil com 100).

- [ ] **Step 6: Commit e push**

```bash
git add src/job_hunter/scoring src/job_hunter/domain/models.py \
  src/job_hunter/application/matching_projection.py src/job_hunter/config/models.py tests/unit
git commit -m "feat: score locations from each user's preferences" \
  -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git push
```

---

### Task 6: Ajustes por cargo, tecnologia e senioridade desejados

**Files:**
- Create: `src/job_hunter/scoring/preferences.py`, `tests/unit/scoring/test_preferences.py`
- Modify:
  - `src/job_hunter/domain/enums.py:91-99` (`RuleCategory`);
  - `src/job_hunter/domain/models.py:61-66`;
  - `src/job_hunter/application/matching_projection.py:68-74`;
  - `src/job_hunter/config/models.py:140-152`;
  - `src/job_hunter/scoring/signals.py`;
  - `src/job_hunter/scoring/scorer.py`.
- Test: `tests/unit/application/test_matching_projection.py`, `tests/unit/scoring/test_scorer.py`

**Interfaces:**
- Consumes:
  - `canonical_technology(..., case_sensitive_aliases)` (Task 2);
  - o helper `_snapshot` (Task 5).
- Produces:
  - `RuleCategory.PREFERENCE = "preference"`;
  - `CandidatePreferences.accepted_seniorities: list[Seniority] = []`;
  - `CandidatePreferences.technology_targets: list[str] = []`, mapeado de
    `TechnologyTarget.technology`;
  - `class PreferenceScoring(ConfigModel)` com:
    - `role_target_bonus: float = Field(default=0, ge=0, le=20)`;
    - `technology_target_bonus: float = Field(default=0, ge=0, le=20)`;
    - `technology_target_max_bonus: float = Field(default=0, ge=0, le=40)`;
    - `seniority_outside_accepted_adjustment: float = Field(default=0, ge=-40, le=0)`;
  - `ScoringRules.preferences: PreferenceScoring = Field(default_factory=PreferenceScoring)`;
  - `role_target_matches(title: str, role: str) -> bool` em `signals.py`:
    - os tokens sao `re.findall(r"\w+", normalize_text(...))`;
    - stopwords: `a o as os de da do das dos e em para of the and for to pessoa`;
    - formas femininas trocadas por masculinas: desenvolvedora por desenvolvedor,
      engenheira por engenheiro, programadora por programador, arquiteta por
      arquiteto;
    - casa quando os tokens restantes do alvo, nao vazios, estao todos no titulo;
  - `@dataclass(frozen=True, slots=True) class PreferenceAssessment`, com
    `adjustment: float`, `reasons: tuple[ScoreReason, ...]` e `risks: tuple[str, ...]`;
  - `assess_preferences(job: JobPosting, candidate: CandidateProfileVersion, rules: BusinessRules, *, job_technologies: frozenset[str]) -> PreferenceAssessment`.

Regras de `assess_preferences`. A ordem dos motivos e esta, todos com categoria
`PREFERENCE`, e um motivo so e criado quando o impacto e diferente de zero:

1. **`preference.role-target`**
   - Condicao: algum `candidate.role_preference` casa com `job.title`.
   - Impacto: `+role_target_bonus`.
   - Evidencia: o alvo que casou.
   - Explicacao: "The job title matches a role target chosen by the candidate."
2. **`preference.technology-target`**
   - Condicao: alvos canonizados que estao em `job_technologies`.
   - Impacto: `min(len * technology_target_bonus, technology_target_max_bonus)`.
   - Evidencia: a lista ordenada desses alvos.
   - Explicacao: "The job mentions technologies the candidate wants to work with."
3. **`preference.seniority-outside-accepted`**
   - Condicao: a lista aceita nao esta vazia, `job.seniority` nao e `UNKNOWN` e esta
     fora da lista.
   - Impacto: o ajuste configurado.
   - Evidencia: `[job.seniority.value]`.
   - Explicacao: "The job seniority is outside the seniorities accepted by the
     candidate; the job remains eligible."
   - Risco: `Job seniority '<valor>' is outside the accepted seniorities.`

O scorer soma `adjustment` ao `final_adjustment` e acrescenta motivos e riscos.

- [ ] **Step 1: Escrever os testes que falham**

`tests/unit/scoring/test_preferences.py`:

```python
"""Non-eliminatory adjustments from each candidate's preferences."""

import pytest

from job_hunter.application.mock_pipeline import MockPipelineResult
from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import RuleCategory, Seniority
from job_hunter.domain.models import CandidateProfileVersion, JobPosting, RolePreference
from job_hunter.scoring.preferences import assess_preferences
from job_hunter.scoring.signals import role_target_matches


def _nimbus(result: MockPipelineResult, **updates: object) -> JobPosting:
    source = next(item for item in result.jobs if item.group_key == "mock-nimbus-dotnet-backend")
    return source.model_copy(update=updates)


def _scoring(rules: BusinessRules, **preferences: float) -> BusinessRules:
    payload = rules.model_dump(mode="python")
    payload["scoring"]["preferences"] = {
        "role_target_bonus": 0,
        "technology_target_bonus": 0,
        "technology_target_max_bonus": 0,
        "seniority_outside_accepted_adjustment": 0,
        **preferences,
    }
    return BusinessRules.model_validate(payload)


def _candidate(
    candidate: CandidateProfileVersion, *, roles: list[str], **preferences: object
) -> CandidateProfileVersion:
    return candidate.model_copy(
        update={
            "role_preference": [RolePreference(role=role) for role in roles],
            "preferences": candidate.preferences.model_copy(update=preferences),
        }
    )


@pytest.mark.parametrize(
    ("title", "role", "expected"),
    [
        ("Software Engineer, Backend", "Backend Engineer", True),
        ("Desenvolvedor(a) Python Pleno", "Pessoa Desenvolvedora Python", True),
        ("Data Engineer", "Backend Engineer", False),
    ],
)
def test_role_target_matches_tokens_in_any_order_and_gender(
    title: str, role: str, expected: bool
) -> None:
    assert role_target_matches(title, role) is expected


def test_seniority_outside_accepted_is_penalized_not_excluded(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    junior = _candidate(
        candidate, roles=[], accepted_seniorities=[Seniority.JUNIOR, Seniority.MID]
    )

    assessment = assess_preferences(
        _nimbus(pipeline_result, seniority=Seniority.SPECIALIST),
        junior,
        _scoring(rules, seniority_outside_accepted_adjustment=-10),
        job_technologies=frozenset(),
    )

    assert assessment.adjustment == -10
    assert [item.rule_id for item in assessment.reasons] == [
        "preference.seniority-outside-accepted"
    ]
    assert assessment.reasons[0].category is RuleCategory.PREFERENCE
    assert assessment.risks == ("Job seniority 'specialist' is outside the accepted seniorities.",)


def test_unknown_seniority_is_not_penalized(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    junior = _candidate(candidate, roles=[], accepted_seniorities=[Seniority.JUNIOR])

    assessment = assess_preferences(
        _nimbus(pipeline_result, seniority=Seniority.UNKNOWN),
        junior,
        _scoring(rules, seniority_outside_accepted_adjustment=-10),
        job_technologies=frozenset(),
    )

    assert assessment.adjustment == 0
    assert assessment.reasons == ()


def test_role_target_bonus_uses_the_job_title(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    assessment = assess_preferences(
        _nimbus(pipeline_result),
        _candidate(candidate, roles=["Backend Engineer"]),
        _scoring(rules, role_target_bonus=8),
        job_technologies=frozenset(),
    )

    assert assessment.adjustment == 8
    assert assessment.reasons[0].rule_id == "preference.role-target"


def test_technology_target_bonus_is_capped(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    targeted = _candidate(candidate, roles=[], technology_targets=["Go", "Python", "Rust"])

    assessment = assess_preferences(
        _nimbus(pipeline_result),
        targeted,
        _scoring(rules, technology_target_bonus=4, technology_target_max_bonus=8),
        job_technologies=frozenset({"go", "python", "rust"}),
    )

    assert assessment.adjustment == 8
    assert assessment.reasons[0].evidence == ["go", "python", "rust"]
```

Em `tests/unit/scoring/test_scorer.py` (importar `RuleCategory` e `Seniority`):

```python
def test_preference_adjustments_change_priority_and_are_explained(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    job = _job(pipeline_result, "mock-nimbus-dotnet-backend").model_copy(
        update={"seniority": Seniority.SPECIALIST}
    )
    junior = candidate.model_copy(
        update={
            "preferences": candidate.preferences.model_copy(
                update={"accepted_seniorities": [Seniority.JUNIOR]}
            )
        }
    )
    payload = rules.model_dump(mode="python")
    payload["scoring"]["preferences"] = {
        "role_target_bonus": 0,
        "technology_target_bonus": 0,
        "technology_target_max_bonus": 0,
        "seniority_outside_accepted_adjustment": 0,
    }
    neutral_rules = BusinessRules.model_validate(payload)
    payload["scoring"]["preferences"]["seniority_outside_accepted_adjustment"] = -10
    penalized_rules = BusinessRules.model_validate(payload)

    neutral = DeterministicScorer().score(job, junior, neutral_rules, evaluated_at=reference_time)
    penalized = DeterministicScorer().score(
        job, junior, penalized_rules, evaluated_at=reference_time
    )

    assert penalized.priority_score == pytest.approx(neutral.priority_score - 10)
    assert any(reason.category is RuleCategory.PREFERENCE for reason in penalized.reasons)
    assert "Job seniority 'specialist' is outside the accepted seniorities." in penalized.risks
```

Em `tests/unit/application/test_matching_projection.py` (importar `TechnologyTarget` e
`Seniority`):

```python
def test_candidate_projection_carries_seniority_and_technology_targets(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    preferences = preference_content.model_copy(
        update={"technology_targets": (TechnologyTarget(technology="Go"),)}
    )

    candidate = project_candidate_profile(
        _snapshot(profile_user_id, reference_time, resume_content, preferences)
    )

    assert candidate.preferences.accepted_seniorities == [Seniority.JUNIOR, Seniority.MID]
    assert candidate.preferences.technology_targets == ["Go"]
```

- [ ] **Step 2: Rodar e confirmar a falha**

  Run: `.venv/bin/pytest tests/unit/scoring tests/unit/application/test_matching_projection.py -q`
  Expected: FAIL por `ModuleNotFoundError: job_hunter.scoring.preferences`.

- [ ] **Step 3: Adicionar o enum, os campos, `PreferenceScoring` e o mapeamento na projecao**

- [ ] **Step 4: Implementar `role_target_matches` e `scoring/preferences.py`**

- [ ] **Step 5: Integrar no scorer**

  Chamar `assess_preferences` depois de calcular `job_technologies` e somar o ajuste
  antes do clamp final.

- [ ] **Step 6: Rodar `.venv/bin/pytest tests/unit -q`, o lint e os tipos**

  Expected: tudo PASS.

- [ ] **Step 7: Commit e push**

```bash
git add src/job_hunter tests/unit
git commit -m "feat: apply candidate role, technology and seniority preferences" \
  -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git push
```

---

### Task 7: Data de publicacao desconhecida e termos de ingles configuraveis

**Files:**
- Modify: `src/job_hunter/config/models.py` (`RiskRules`, `BusinessRules`),
  `src/job_hunter/scoring/scorer.py:463-493` e `:557-560`
- Test: `tests/unit/scoring/test_scorer.py`

**Interfaces:**
- Produces:
  - `class FreshnessUnknownRule(ConfigModel)` com
    `score: float = Field(default=50, ge=0, le=100)` e `requires_review: bool = True`;
  - `BusinessRules.freshness_unknown: FreshnessUnknownRule = Field(default_factory=FreshnessUnknownRule)`;
  - `RiskRules.mandatory_english_terms: list[str] = Field(default_factory=lambda: ["advanced english", "fluent english", "ingles avancado", "ingles fluente"], min_length=1)`.
- Comportamento:
  - Para data ausente, o motivo `freshness.unknown` usa `freshness_unknown.score` como
    nota e impacto.
  - Com `requires_review` verdadeiro, mantem o texto e a revisao atuais.
  - Com `requires_review` falso, a explicacao e "Publication date is unknown; urgency
    is neutral." e nao ha revisao.
  - `_requires_advanced_english` recebe a lista configurada.

- [ ] **Step 1: Escrever os testes que falham** (em `tests/unit/scoring/test_scorer.py`)

```python
def _rules_with(rules: BusinessRules, **sections: object) -> BusinessRules:
    payload = rules.model_dump(mode="python")
    payload.update(sections)
    return BusinessRules.model_validate(payload)


@pytest.mark.parametrize("requires_review", [False, True])
def test_unknown_publication_date_review_is_configurable(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
    requires_review: bool,
) -> None:
    configured = _rules_with(
        rules, freshness_unknown={"score": 50, "requires_review": requires_review}
    )
    job = _job(pipeline_result, "mock-aurora-go-backend").model_copy(
        update={"published_at": None}
    )

    evaluation = DeterministicScorer().score(job, candidate, configured, evaluated_at=reference_time)

    assert evaluation.freshness_score == 50
    assert any("Publication date" in reason for reason in evaluation.review_reasons) is (
        requires_review
    )


def test_configured_english_terms_detect_fluent_in_english(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    payload = rules.model_dump(mode="python")
    payload["scoring"]["risk_rules"]["mandatory_english_terms"] = ["fluent in english"]
    source = _job(pipeline_result, "mock-nimbus-dotnet-backend")
    job = source.model_copy(update={"requirements": [*source.requirements, "Fluent in English"]})

    evaluation = DeterministicScorer().score(
        job, candidate, BusinessRules.model_validate(payload), evaluated_at=reference_time
    )

    assert any(item.rule_id == "risk.mandatory-english-unknown" for item in evaluation.reasons)
```

- [ ] **Step 2: Rodar e confirmar a falha**

  Run: `.venv/bin/pytest tests/unit/scoring/test_scorer.py -q`
  Expected: FAIL por campo extra `freshness_unknown` e `mandatory_english_terms`.

- [ ] **Step 3: Implementar os campos e o uso no scorer**

- [ ] **Step 4: Rodar `.venv/bin/pytest tests/unit -q`, o lint e os tipos**

  Expected: tudo PASS.

- [ ] **Step 5: Commit e push**

```bash
git add src/job_hunter/config/models.py src/job_hunter/scoring/scorer.py tests/unit/scoring/test_scorer.py
git commit -m "feat: configure unknown dates and English requirement terms" \
  -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git push
```

---

### Task 8: Politica revisao 2, algoritmo v2 e documentacao

**Files:**
- Modify:
  - `config/business_rules.example.toml`;
  - `src/job_hunter/application/matching.py:60`;
  - `tests/unit/application/test_matching_invalidation.py:155`;
  - `src/job_hunter/api/static/app.js:201`;
  - `docs/ROADMAP.md`, `README.md`, `AGENTS.md`, `docs/ARCHITECTURE.md` (secoes
    "Configuracao de localidade" e "Configuracao de frescor") e `docs/adr/README.md`.
- Create: `tests/unit/scoring/test_policy_revision_2.py`,
  `docs/adr/0022-scoring-v2-user-preferences.md`

**Interfaces:**
- Consumes: todos os campos das Tasks 2 a 7.
- Produces: `ALGORITHM_VERSION = "deterministic-scorer-2"` e a politica
  `default-job-prioritization` na revisao 2.

Mudancas exatas em `config/business_rules.example.toml`. Secoes nao citadas ficam
iguais.

- **Comentario do topo:**
  `# Default product scoring policy. Any change to this file or to the rules schema requires a new revision.`
- **Cabecalho:** `revision = 2` e `effective_from = "2026-11-27"`.
- **`[work_modes]`:** acrescentar `disabled_work_mode_location_score = 20`.
- **`[[location_groups]]`:** reescrever com cidades em arrays inline. Todos os grupos
  usam `country_code = "BR"` e `priority = "high"`. A ordem importa: o primeiro grupo
  continua sendo `greater-florianopolis`.

| id | label | UF | cidades (`canonical_name`: aliases) |
|---|---|---|---|
| greater-florianopolis | Grande Florianópolis | SC | Florianópolis: florianopolis, floripa; Palhoça: palhoca; São José: sao jose, sao jose sc; Biguaçu: biguacu; Santo Amaro da Imperatriz: santo amaro da imperatriz, st amaro da imperatriz |
| north-santa-catarina | Norte e Vale do Itajaí (SC) | SC | Joinville: joinville; Jaraguá do Sul: jaragua do sul; Blumenau: blumenau; Itajaí: itajai; Balneário Camboriú: balneario camboriu; Brusque: brusque |
| greater-sao-paulo | Grande São Paulo | SP | São Paulo: sao paulo, sampa; Guarulhos: guarulhos; Osasco: osasco; Barueri: barueri, alphaville; Santana de Parnaíba: santana de parnaiba; Santo André: santo andre; São Bernardo do Campo: sao bernardo do campo; São Caetano do Sul: sao caetano do sul; Diadema: diadema; Cotia: cotia; Mogi das Cruzes: mogi das cruzes |
| campinas-region | Região de Campinas | SP | Campinas: campinas; Valinhos: valinhos; Vinhedo: vinhedo; Paulínia: paulinia; Hortolândia: hortolandia; Sumaré: sumare; Indaiatuba: indaiatuba; Jaguariúna: jaguariuna |
| paraiba-valley | Vale do Paraíba (SP) | SP | São José dos Campos: sao jose dos campos; Jacareí: jacarei; Taubaté: taubate |
| greater-rio-de-janeiro | Grande Rio | RJ | Rio de Janeiro: rio de janeiro, rio; Niterói: niteroi; Duque de Caxias: duque de caxias; Nova Iguaçu: nova iguacu; São Gonçalo: sao goncalo |
| greater-belo-horizonte | Grande Belo Horizonte | MG | Belo Horizonte: belo horizonte, bh; Contagem: contagem; Nova Lima: nova lima; Betim: betim |
| greater-curitiba | Grande Curitiba | PR | Curitiba: curitiba; São José dos Pinhais: sao jose dos pinhais; Pinhais: pinhais; Colombo: colombo; Araucária: araucaria |
| greater-porto-alegre | Grande Porto Alegre | RS | Porto Alegre: porto alegre, poa; Canoas: canoas; Novo Hamburgo: novo hamburgo; São Leopoldo: sao leopoldo; Gravataí: gravatai |
| federal-district | Distrito Federal | DF | Brasília: brasilia; Taguatinga: taguatinga; Águas Claras: aguas claras |
| greater-recife | Grande Recife | PE | Recife: recife; Olinda: olinda; Jaboatão dos Guararapes: jaboatao dos guararapes |
| greater-salvador | Grande Salvador | BA | Salvador: salvador; Lauro de Freitas: lauro de freitas; Camaçari: camacari |
| greater-fortaleza | Grande Fortaleza | CE | Fortaleza: fortaleza; Caucaia: caucaia; Maracanaú: maracanau |
| greater-goiania | Grande Goiânia | GO | Goiânia: goiania; Aparecida de Goiânia: aparecida de goiania |

- **Nova tabela `[freshness_unknown]`:** `score = 50` e `requires_review = false`.
- **`[scoring]`:** acrescentar
  `case_sensitive_exclusions = ["go-to-market", "go to market", "go-live", "go live", "go-to", "on the go"]`.
- **Nova tabela `[scoring.preferences]`:** `role_target_bonus = 8`,
  `technology_target_bonus = 4`, `technology_target_max_bonus = 8` e
  `seniority_outside_accepted_adjustment = -10`.
- **`[scoring.technology.aliases]`:**

```toml
go = ["golang"]
python = ["python", "fastapi", "django", "flask"]
java = ["java", "spring boot", "spring framework"]
nodejs = ["node.js", "nodejs", "typescript"]
javascript = ["javascript", "reactjs", "react.js", "react native", "vue", "vue.js", "angular"]
csharp = ["c#", "csharp", ".net", "dotnet"]
kotlin = ["kotlin"]
scala = ["scala"]
rust = ["rust"]
ruby = ["ruby", "ruby on rails"]
php = ["php", "laravel"]
elixir = ["elixir", "phoenix framework", "phoenix liveview"]
```

- **Nova tabela `[scoring.technology.case_sensitive_aliases]`:** `go = ["Go"]`,
  `java = ["Spring"]`, `nodejs = ["Node"]`, `javascript = ["React"]` e
  `ruby = ["Rails"]`.
- **`[[scoring.role_signals]]`:** todos com `points = 30`. A politica passa a medir a
  familia do cargo; a preferencia pessoal vem dos `role_targets`.
  - `software-engineering`: `terms` atuais mais "software development engineer",
    "desenvolvedora de software", "engenheiro de software", "engenheira de software",
    "engenheiro(a) de software" e "pessoa engenheira de software".
  - `backend`, `full-stack` e `frontend`: `terms` iguais aos atuais.
  - `platform`: `terms` atuais mais "engenheira de plataforma", "site reliability
    engineer" e "devops engineer".
  - `systems`: `terms` atuais mais "engenheira de sistemas".
  - novo `developer-title`, com `title_only = true`:
    - `terms`: "desenvolvedor", "desenvolvedora", "pessoa desenvolvedora",
      "developer", "programador", "programadora", "dev";
    - `excluded_terms`: "business developer", "desenvolvedor de negocios",
      "desenvolvedora de negocios".
  - novo `technical-leadership`, com `title_only = true` e `terms`: "tech lead",
    "technical lead", "lider tecnico", "lider tecnica", "staff engineer",
    "principal engineer".
- **Sinal de fundamento `apis`:** `terms = ["api", "apis", "restful"]` e
  `case_sensitive_terms = ["REST"]`.
- **`[scoring.risk_rules]`:** acrescentar `mandatory_english_terms`: "advanced
  english", "fluent english", "fluent in english", "english fluency", "english
  proficiency", "proficiency in english", "advanced level of english", "ingles
  avancado", "ingles fluente" e "fluencia em ingles".

- [ ] **Step 1: Escrever os testes que falham**

`tests/unit/scoring/test_policy_revision_2.py`:

```python
"""Product scoring policy revision 2 with the example configuration."""

from datetime import datetime

import pytest

from job_hunter.application.matching import ALGORITHM_VERSION
from job_hunter.application.mock_pipeline import MockPipelineResult
from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import Seniority, WorkMode
from job_hunter.domain.models import (
    CandidateProfileVersion,
    JobPosting,
    Location,
    ScoreEvaluation,
)
from job_hunter.scoring.scorer import DeterministicScorer

_NO_TEXT_EVIDENCE: dict[str, object] = {
    "requirements": [],
    "technologies": [],
    "primary_technology": None,
}


def _job(result: MockPipelineResult, group_key: str, **updates: object) -> JobPosting:
    source = next(item for item in result.jobs if item.group_key == group_key)
    return source.model_copy(update=updates)


def _score(
    job: JobPosting,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> ScoreEvaluation:
    return DeterministicScorer().score(job, candidate, rules, evaluated_at=reference_time)


def test_example_policy_is_revision_two_and_algorithm_two(rules: BusinessRules) -> None:
    assert rules.revision == 2
    assert ALGORITHM_VERSION == "deterministic-scorer-2"


def test_florianopolis_hybrid_without_state_uses_accepted_region(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    job = _job(
        pipeline_result,
        "mock-lumen-frontend",
        location=Location(city="Florianópolis"),
        work_mode=WorkMode.HYBRID,
    )

    assert _score(job, candidate, rules, reference_time).location_score == 90


@pytest.mark.parametrize(
    "title", ["Pessoa Desenvolvedora Java", "Desenvolvedora Python", "Engenheira de Software"]
)
def test_portuguese_engineering_titles_are_roles(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
    title: str,
) -> None:
    job = _job(
        pipeline_result,
        "mock-lumen-frontend",
        title=title,
        description="Atuar no time de produto.",
        **_NO_TEXT_EVIDENCE,
    )

    rule_ids = {reason.rule_id for reason in _score(job, candidate, rules, reference_time).reasons}

    assert "direct.role.no-match" not in rule_ids
    assert any(rule_id.startswith("direct.role.") for rule_id in rule_ids)


def test_business_developer_is_not_an_engineering_role(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    job = _job(
        pipeline_result,
        "mock-lumen-frontend",
        title="Business Developer",
        description="Grow strategic partnerships in Latin America.",
        **_NO_TEXT_EVIDENCE,
    )

    rule_ids = {reason.rule_id for reason in _score(job, candidate, rules, reference_time).reasons}

    assert "direct.role.no-match" in rule_ids


def test_go_to_market_mention_is_not_go_evidence(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    job = _job(
        pipeline_result,
        "mock-nimbus-dotnet-backend",
        description="Partner with the go-to-market team.",
        **_NO_TEXT_EVIDENCE,
    )

    assert "technology:go" not in _score(job, candidate, rules, reference_time).direct_matches


def test_unknown_publication_date_is_neutral_by_default(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    job = _job(pipeline_result, "mock-aurora-go-backend", published_at=None)

    evaluation = _score(job, candidate, rules, reference_time)

    assert evaluation.freshness_score == 50
    assert not any("Publication date" in reason for reason in evaluation.review_reasons)


def test_specialist_role_is_penalized_for_junior_preferences(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    junior = candidate.model_copy(
        update={
            "preferences": candidate.preferences.model_copy(
                update={"accepted_seniorities": [Seniority.JUNIOR, Seniority.MID]}
            )
        }
    )
    job = _job(pipeline_result, "mock-nimbus-dotnet-backend", seniority=Seniority.SPECIALIST)

    evaluation = _score(job, junior, rules, reference_time)

    reason = next(
        item
        for item in evaluation.reasons
        if item.rule_id == "preference.seniority-outside-accepted"
    )
    assert reason.impact == -10
```

Em `tests/unit/application/test_matching_invalidation.py:155`, trocar
`algorithm_version="deterministic-scorer-2"` por
`algorithm_version="deterministic-scorer-next-test"`, para o teste continuar simulando
uma troca de algoritmo.

- [ ] **Step 2: Rodar e confirmar a falha**

  Run: `.venv/bin/pytest tests/unit/scoring/test_policy_revision_2.py -q`
  Expected: FAIL (`revision == 1`, `ALGORITHM_VERSION` antigo e titulos em portugues
  sem cargo).

- [ ] **Step 3: Aplicar a politica revisao 2 e subir `ALGORITHM_VERSION`**

- [ ] **Step 4: Trocar a data das linhas do painel**

  Em `src/job_hunter/api/static/app.js:201`, a data passa a ser
  `Publicada em <data>` quando existe `source_published_at`, ou
  `Encontrada em <data de first_discovered_at>` quando nao existe.

- [ ] **Step 5: Escrever o ADR-0022 e atualizar a documentacao**

  O ADR-0022 tem `Status: Aceito` e `Data: 2026-11-27`.
  - **Contexto:** os defeitos 1 a 5 do diagnostico do plano mestre.
  - **Decisao:** as regras das Tasks 2 a 8.
  - **Consequencias:**
    - uma observacao nova por vaga uma unica vez (schema do catalogo 2 e
      Greenhouse 3);
    - reavaliacao de todos os matches pela invalidacao existente, preservando o
      historico;
    - toda mudanca no schema das regras exige nova revisao;
    - limites de precisao: "go" minusculo nao e detectado e "Go beyond" ainda e.
  - **Alternativas:**
    - aplicar `title_only` a todos os sinais: rejeitada, perde vagas;
    - inferir pais pelo pais padrao da fonte: adiada, porque falta proveniencia por
      campo;
    - manter grupos e pesos de cargo globais: rejeitada, porque sao preferencias de
      um so usuario.

  Atualizacoes:
  - ROADMAP: marcar a 10A como concluida, com "Entregue" e "Limitacoes conhecidas".
  - README e AGENTS: 2 a 4 linhas de estado sobre o scoring v2.
  - ARCHITECTURE:
    - os grupos sao um catalogo versionado e cada usuario escolhe os seus;
    - UF ou pais ausentes contam como desconhecidos;
    - a data desconhecida tem nota neutra configuravel.
  - Indice de ADRs: incluir o ADR-0022.

- [ ] **Step 6: Rodar a verificacao completa**

  Run: o comando da suite completa (secao Preparacao), depois
  `.venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests && .venv/bin/mypy src tests`.
  Expected: tudo PASS. Os testes existentes do pipeline ficticio continuam passando,
  incluindo `test_salary_expectation_does_not_filter_job` (HIGH_PRIORITY) e
  `test_configured_city_group_applies_to_hybrid_job` (90).

- [ ] **Step 7: Commit e push**

```bash
git add config/business_rules.example.toml src/job_hunter tests/unit docs README.md AGENTS.md
git commit -m "feat: adopt scoring policy revision 2" \
  -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git push
```

- [ ] **Step 8: Confirmar o CI da branch**

  Run: `gh run list --branch agent/saas-mvp --limit 1`, depois
  `gh run watch <id> --exit-status`.
  Expected: o workflow `Quality` termina com sucesso.

## Checkpoint opcional (usuario)

Com o perfil real em `config/local/` e a fonte Greenhouse aprovada, rodar
`job-hunter sync-greenhouse` e o painel local para conferir a ordem das vagas. Os
matches antigos do banco local ficam obsoletos. Rode
`job-hunter schedule-matching-reevaluation --user-id <id>` e depois
`job-hunter run-matching-worker --user-id <id>` para reavalia-los sem perder o
historico.

## Proxima etapa

A Etapa 10B (API JSON e SPA React) ganha um plano proprio, escrito depois que esta
etapa for concluida e revisada.
