"""PostgreSQL tests for personal opportunity decisions and applications."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import Engine

from job_hunter.application.catalog import CatalogService
from job_hunter.application.opportunity_interactions import (
    OpportunityDecisionResult,
    OpportunityInteractionService,
    RecordManualApplicationCommand,
    SetOpportunityDecisionCommand,
)
from job_hunter.application.profile import ProfileService
from job_hunter.domain.enums import OpportunityDecision
from job_hunter.infrastructure.database.catalog_uow import (
    SqlAlchemyCatalogUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.opportunity_uow import (
    SqlAlchemyOpportunityInteractionUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.profile_uow import (
    SqlAlchemyProfileUnitOfWorkFactory,
)
from job_hunter.infrastructure.local_job_import import build_local_manual_job_import
from job_hunter.infrastructure.local_profile_import import build_local_profile_import

pytestmark = pytest.mark.postgresql


def _prepared(
    engine: Engine,
    reference_time: datetime,
) -> tuple[
    OpportunityInteractionService,
    SetOpportunityDecisionCommand,
    RecordManualApplicationCommand,
]:
    profile = ProfileService(SqlAlchemyProfileUnitOfWorkFactory(engine)).import_profile(
        build_local_profile_import(
            Path("config/profile_import.example.toml"),
            allowed_root=Path("config"),
            recorded_at=reference_time,
        )
    )
    job = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(engine)).import_manual_job(
        build_local_manual_job_import(
            Path("config/manual_job_import.example.toml"),
            allowed_root=Path("config"),
            recorded_at=reference_time,
        )
    )
    service = OpportunityInteractionService(
        SqlAlchemyOpportunityInteractionUnitOfWorkFactory(engine)
    )
    return (
        service,
        SetOpportunityDecisionCommand(
            change_request_id=uuid4(),
            user_id=profile.user.user_id,
            opportunity_id=job.opportunity.opportunity_id,
            opportunity_scope=job.opportunity.scope,
            decision=OpportunityDecision.INTERESTED,
            expected_revision=0,
            changed_at=reference_time,
            actor="fictitious-test",
        ),
        RecordManualApplicationCommand(
            application_request_id=uuid4(),
            user_id=profile.user.user_id,
            opportunity_id=job.opportunity.opportunity_id,
            opportunity_scope=job.opportunity.scope,
            source_posting_id=job.posting.source_posting_id,
            applied_at=reference_time,
            recorded_at=reference_time,
            actor="fictitious-test",
        ),
    )


def test_interactions_survive_restart(
    postgresql_engine: Engine,
    reference_time: datetime,
) -> None:
    service, decision, application = _prepared(postgresql_engine, reference_time)

    decision_result = service.set_decision(decision)
    application_result = service.record_manual_application(application)

    with SqlAlchemyOpportunityInteractionUnitOfWorkFactory(postgresql_engine)() as unit_of_work:
        stored_state = unit_of_work.interactions.get_state(
            decision.user_id,
            decision.opportunity_id,
        )
        stored_applications = unit_of_work.interactions.list_applications(
            decision.user_id,
            decision.opportunity_id,
        )
    assert stored_state is not None
    assert decision_result.change is not None
    assert stored_state.decision is OpportunityDecision.INTERESTED
    assert stored_state.last_change_id == decision_result.change.change_id
    assert stored_applications == [application_result.application]


def test_concurrent_decision_retry_creates_one_change(
    postgresql_engine: Engine,
    reference_time: datetime,
) -> None:
    service, command, _ = _prepared(postgresql_engine, reference_time)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(service.set_decision, command) for _ in range(2)]
        results: list[OpportunityDecisionResult] = [future.result(timeout=5) for future in futures]

    assert sum(result.created for result in results) == 1
    assert {result.revision for result in results} == {1}
