"""Initial matching jobs reuse the re-evaluation queue (ADR-0027, decision 2)."""

from datetime import datetime
from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.matching import MatchInvalidationCause
from job_hunter.domain.matching_operations import MatchReevaluationJob


def _job(reference_time: datetime, **overrides: Any) -> MatchReevaluationJob:
    user_id = uuid4()
    values: dict[str, Any] = {
        "idempotency_key": "a" * 64,
        "match_id": uuid4(),
        "user_id": user_id,
        "opportunity_id": uuid4(),
        "opportunity_scope": CatalogScope.shared(),
        "previous_evaluation_id": None,
        "expected_dependency_sha256": "b" * 64,
        "causes": (MatchInvalidationCause.NOT_EVALUATED,),
        "available_at": reference_time,
        "max_attempts": 3,
        "base_backoff_seconds": 10,
        "max_backoff_seconds": 60,
        "jitter_seconds": 0,
        "lease_seconds": 30,
        "created_at": reference_time,
        "updated_at": reference_time,
    }
    values.update(overrides)
    return MatchReevaluationJob(**values)


def test_initial_job_has_no_previous_evaluation(reference_time: datetime) -> None:
    job = _job(reference_time)

    assert job.previous_evaluation_id is None
    assert job.causes == (MatchInvalidationCause.NOT_EVALUATED,)


def test_initial_cause_requires_missing_previous_evaluation(reference_time: datetime) -> None:
    with pytest.raises(ValidationError, match="not_evaluated"):
        _job(reference_time, previous_evaluation_id=uuid4())


def test_missing_previous_evaluation_requires_only_the_initial_cause(
    reference_time: datetime,
) -> None:
    with pytest.raises(ValidationError, match="not_evaluated"):
        _job(reference_time, causes=(MatchInvalidationCause.RESUME_VERSION_CHANGED,))
    with pytest.raises(ValidationError, match="not_evaluated"):
        _job(
            reference_time,
            causes=(
                MatchInvalidationCause.NOT_EVALUATED,
                MatchInvalidationCause.RESUME_VERSION_CHANGED,
            ),
        )


def test_reevaluation_job_keeps_requiring_a_previous_evaluation(
    reference_time: datetime,
) -> None:
    job = _job(
        reference_time,
        previous_evaluation_id=uuid4(),
        causes=(MatchInvalidationCause.ALGORITHM_CHANGED,),
    )

    assert job.previous_evaluation_id is not None
