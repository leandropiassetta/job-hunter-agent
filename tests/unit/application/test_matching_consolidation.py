"""Field consolidation of the scorer projection (ADR-0026, decision 3).

The projection is compared with the independent reference model in
``tests/consolidation_model.py`` on every combination of up to three postings
with each field absent or informed with equivalent or divergent values, and on
seeded random combinations of every field at once.
"""

from __future__ import annotations

import itertools
import random
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from tests.consolidation_model import (
    ENUM_FIELDS,
    STRUCTURED_FIELDS,
    ModelObservation,
    ModelResult,
    consolidate,
)

from job_hunter.application.matching_projection import project_job_posting
from job_hunter.domain.catalog import (
    CatalogScope,
    Opportunity,
    SourcePosting,
    SourcePostingContent,
    SourcePostingObservation,
)
from job_hunter.domain.enums import (
    ContractType,
    JobAvailability,
    SalaryPeriod,
    SalaryReferenceType,
    Seniority,
    SourceAccessMethod,
    WorkMode,
)
from job_hunter.domain.models import JobPosting, SalaryReference

_START = datetime(2026, 7, 1, 12, 0, tzinfo=UTC)
_USER = UUID("00000000-0000-4000-8000-000000000123")

# Per field: absent, informed (two spellings of the same value) and divergent.
_VALUES: dict[str, tuple[object, ...]] = {
    "country_code": (None, "BR", "br", "PT"),
    "state_code": (None, "SP", "sp", "RJ"),
    "city": (None, "", "São Paulo", "sao  paulo", "Campinas"),
    "region": (None, "Grande São Paulo", "grande sao paulo", "Interior"),
    "job_language": (None, "pt-BR", "PT-br", "en"),
    "work_mode": (WorkMode.UNKNOWN, WorkMode.REMOTE, WorkMode.HYBRID),
    "contract_type": (ContractType.UNKNOWN, ContractType.CLT, ContractType.PJ),
    "seniority": (Seniority.UNKNOWN, Seniority.SENIOR, Seniority.MID),
}


# Fictitious advertised salaries; equal references repeat across postings.
_SALARIES = tuple(
    SalaryReference.model_validate(
        {
            "reference_type": SalaryReferenceType.JOB_ADVERTISED,
            "salary_range": {
                "currency": "BRL",
                "period": SalaryPeriod.MONTHLY,
                "minimum": minimum,
                "maximum": minimum + 2000,
            },
        }
    )
    for minimum in (8000, 10000, 12000)
)


def _content(item: ModelObservation) -> dict[str, object]:
    return {
        "availability": JobAvailability.OPEN,
        "title": item.title,
        "company": item.company,
        "description": item.description,
        "requirements": item.requirements,
        "salary_references": item.salary_references,
        **item.values,
    }


def _project(observations: list[ModelObservation], order: list[int]) -> JobPosting:
    scope = CatalogScope.private(_USER)
    postings: list[SourcePosting] = []
    current: list[SourcePostingObservation] = []
    for index, item in enumerate(observations):
        posting_id = uuid4()
        observation = SourcePostingObservation(
            source_posting_id=posting_id,
            observed_at=item.observed_at,
            source_published_at=item.published_at,
            source_reference=f"fixture-{index}",
            payload_sha256=f"{index:x}" * 64,
            ingestion_method=SourceAccessMethod.MANUAL_IMPORT,
            adapter_version="manual-test-1",
            schema_version="1",
            content=SourcePostingContent.model_validate(_content(item)),
        )
        postings.append(
            SourcePosting(
                source_posting_id=posting_id,
                scope=scope,
                source_id="manual-entry",
                original_id=f"fixture-{index}",
                first_discovered_at=item.observed_at,
                last_observed_at=item.observed_at,
                availability=JobAvailability.OPEN,
                current_observation_id=observation.observation_id,
            )
        )
        current.append(observation)
    opportunity = Opportunity(
        scope=scope,
        source_posting_ids=tuple(item.source_posting_id for item in postings),
        created_at=_START,
        updated_at=_START,
        deduplication_reasons=("Oportunidade ficticia.",),
        human_review_required=False,
    )
    return project_job_posting(
        opportunity, [postings[i] for i in order], [current[i] for i in order]
    )


def _projected(job: JobPosting, field: str) -> object:
    if field in {"country_code", "state_code", "city", "region"}:
        return getattr(job.location, field)
    return getattr(job, field)


def _expected(result: ModelResult, field: str) -> object:
    value = result.values[field]
    if field in ENUM_FIELDS:
        return value if value is not None else _VALUES[field][0]
    if field in {"country_code", "state_code"} and isinstance(value, str):
        return value.upper()
    return value


def _assert_matches(observations: list[ModelObservation], order: list[int]) -> None:
    job = _project(observations, order)
    result = consolidate(observations)
    for field in STRUCTURED_FIELDS:
        assert _projected(job, field) == _expected(result, field), field
    assert set(job.consolidation_conflicts) == result.conflicts
    assert job.consolidation_conflicts == sorted(job.consolidation_conflicts)
    assert job.human_review_required is bool(result.conflicts)
    assert job.title == result.title
    assert job.company == result.company
    assert job.description == result.description
    assert tuple(job.requirements) == result.requirements
    assert tuple(job.salary_references) == result.salary_references
    assert job.published_at == result.published_at


def _observations(assignments: list[dict[str, object]]) -> list[ModelObservation]:
    return [
        ModelObservation(
            observed_at=_START + timedelta(hours=index),
            title=f"Backend Engineer Ficticio {index}",
            company=f"Empresa Ficticia {index}",
            description=f"Descricao ficticia {index}.",
            values=values,
        )
        for index, values in enumerate(assignments)
    ]


@pytest.mark.parametrize("field", STRUCTURED_FIELDS)
def test_every_combination_of_one_field_matches_the_reference_model(field: str) -> None:
    for count in (1, 2, 3):
        for combination in itertools.product(_VALUES[field], repeat=count):
            observations = _observations([{field: value} for value in combination])
            for order in itertools.permutations(range(count)):
                _assert_matches(observations, list(order))


def test_random_combinations_of_every_field_match_the_reference_model() -> None:
    generator = random.Random(20261202)
    requirement_pool = ("Python", "python", "PostgreSQL", "APIs REST", "Kafka")
    for _ in range(400):
        count = generator.randint(1, 4)
        observations = [
            ModelObservation(
                observed_at=_START + timedelta(minutes=generator.randint(0, 10_000) * 7 + index),
                title=f"Backend Engineer Ficticio {index}",
                company=f"Empresa Ficticia {index}",
                description=f"Descricao ficticia {index}.",
                values={field: generator.choice(_VALUES[field]) for field in STRUCTURED_FIELDS},
                requirements=tuple(generator.sample(requirement_pool, generator.randint(0, 3))),
                salary_references=tuple(generator.sample(_SALARIES, generator.randint(0, 3))),
                published_at=generator.choice(
                    (None, _START - timedelta(days=generator.randint(0, 30)))
                ),
            )
            for index in range(count)
        ]
        order = list(range(count))
        generator.shuffle(order)
        _assert_matches(observations, order)


def test_a_value_reported_only_by_an_older_posting_is_used() -> None:
    observations = _observations([{"city": "Campinas", "state_code": "SP"}, {}])

    job = _project(observations, [1, 0])

    assert (job.location.city, job.location.state_code) == ("Campinas", "SP")
    assert job.consolidation_conflicts == []
    assert job.human_review_required is False


def test_divergent_values_become_unknown_and_require_review() -> None:
    observations = _observations(
        [
            {"work_mode": WorkMode.ONSITE, "city": "Recife"},
            {"work_mode": WorkMode.REMOTE, "city": "Recife"},
        ]
    )

    job = _project(observations, [0, 1])

    assert job.work_mode is WorkMode.UNKNOWN
    assert job.location.city == "Recife"
    assert job.consolidation_conflicts == ["work_mode"]
    assert job.human_review_required is True
    assert [item.work_mode for item in job.observations] == [WorkMode.ONSITE, WorkMode.REMOTE]
