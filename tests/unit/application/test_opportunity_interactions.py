"""Minimal personal opportunity workflow tests using fictitious state."""

from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from job_hunter.application.catalog import CatalogService, ManualJobImportResult
from job_hunter.application.opportunity_errors import (
    OpportunityInteractionConflictError,
    OpportunityInteractionReferenceError,
)
from job_hunter.application.opportunity_interactions import (
    OpportunityInteractionService,
    RecordManualApplicationCommand,
    SetOpportunityDecisionCommand,
)
from job_hunter.application.profile import ProfileService
from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.enums import OpportunityDecision
from job_hunter.infrastructure.catalog_memory_uow import (
    InMemoryCatalogUnitOfWorkFactory,
)
from job_hunter.infrastructure.local_job_import import build_local_manual_job_import
from job_hunter.infrastructure.local_profile_import import build_local_profile_import
from job_hunter.infrastructure.memory_repositories import InMemoryJobCatalogRepository
from job_hunter.infrastructure.opportunity_memory_uow import (
    InMemoryOpportunityInteractionUnitOfWorkFactory,
)
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository
from job_hunter.infrastructure.profile_memory_uow import InMemoryProfileUnitOfWorkFactory


def _prepared_service(
    reference_time: datetime,
) -> tuple[
    OpportunityInteractionService,
    InMemoryOpportunityInteractionUnitOfWorkFactory,
    UUID,
    ManualJobImportResult,
]:
    profiles = InMemoryProfileRepository()
    catalog = InMemoryJobCatalogRepository()
    profile_command = build_local_profile_import(
        Path("config/profile_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=reference_time,
    )
    ProfileService(InMemoryProfileUnitOfWorkFactory(profiles)).import_profile(profile_command)
    job = CatalogService(InMemoryCatalogUnitOfWorkFactory(profiles, catalog)).import_manual_job(
        build_local_manual_job_import(
            Path("config/manual_job_import.example.toml"),
            allowed_root=Path("config"),
            recorded_at=reference_time,
        )
    )
    factory = InMemoryOpportunityInteractionUnitOfWorkFactory(
        profiles=profiles,
        catalog=catalog,
    )
    return OpportunityInteractionService(factory), factory, profile_command.user_id, job


def test_decision_is_revisioned_auditable_and_idempotent(
    reference_time: datetime,
) -> None:
    service, factory, user_id, job = _prepared_service(reference_time)
    command = SetOpportunityDecisionCommand(
        change_request_id=uuid4(),
        user_id=user_id,
        opportunity_id=job.opportunity.opportunity_id,
        opportunity_scope=job.opportunity.scope,
        decision=OpportunityDecision.INTERESTED,
        expected_revision=0,
        changed_at=reference_time,
        actor="fictitious-test",
        reason="Compatibilidade ficticia.",
    )

    first = service.set_decision(command)
    repeated = service.set_decision(
        command.model_copy(update={"changed_at": reference_time + timedelta(minutes=1)})
    )
    ignored = service.set_decision(
        command.model_copy(
            update={
                "change_request_id": uuid4(),
                "decision": OpportunityDecision.IGNORED,
                "expected_revision": 1,
                "changed_at": reference_time + timedelta(minutes=2),
                "reason": "Decisao ficticia revisada.",
            }
        )
    )

    assert first.created
    assert not repeated.created
    assert repeated.change == first.change
    assert ignored.revision == 2
    assert ignored.decision is OpportunityDecision.IGNORED
    assert [
        change.new_decision
        for change in factory.interactions.list_changes(
            user_id,
            job.opportunity.opportunity_id,
        )
    ] == [OpportunityDecision.INTERESTED, OpportunityDecision.IGNORED]
    old_retry = service.set_decision(command)
    assert old_retry.decision is OpportunityDecision.INTERESTED
    assert old_retry.revision == 1


def test_stale_decision_revision_is_rejected(reference_time: datetime) -> None:
    service, _, user_id, job = _prepared_service(reference_time)
    command = SetOpportunityDecisionCommand(
        change_request_id=uuid4(),
        user_id=user_id,
        opportunity_id=job.opportunity.opportunity_id,
        opportunity_scope=job.opportunity.scope,
        decision=OpportunityDecision.SAVED,
        expected_revision=0,
        changed_at=reference_time,
        actor="fictitious-test",
    )
    service.set_decision(command)

    with pytest.raises(OpportunityInteractionConflictError, match="stale"):
        service.set_decision(
            command.model_copy(
                update={
                    "change_request_id": uuid4(),
                    "decision": OpportunityDecision.INTERESTED,
                }
            )
        )


def test_manual_applications_are_idempotent_per_source_channel(
    reference_time: datetime,
) -> None:
    service, factory, user_id, job = _prepared_service(reference_time)
    command = RecordManualApplicationCommand(
        application_request_id=uuid4(),
        user_id=user_id,
        opportunity_id=job.opportunity.opportunity_id,
        opportunity_scope=job.opportunity.scope,
        source_posting_id=job.posting.source_posting_id,
        applied_at=reference_time,
        recorded_at=reference_time,
        actor="fictitious-test",
        note="Registro manual ficticio.",
    )

    first = service.record_manual_application(command)
    retry = service.record_manual_application(
        command.model_copy(update={"recorded_at": reference_time + timedelta(minutes=1)})
    )
    same_channel = service.record_manual_application(
        command.model_copy(update={"application_request_id": uuid4()})
    )

    assert first.created
    assert not retry.created
    assert not same_channel.created
    assert retry.application == first.application
    assert same_channel.application == first.application
    assert (
        len(
            factory.interactions.list_applications(
                user_id,
                job.opportunity.opportunity_id,
            )
        )
        == 1
    )
    with pytest.raises(OpportunityInteractionConflictError, match="different input"):
        service.record_manual_application(command.model_copy(update={"note": "Outra observacao."}))


def test_interaction_cannot_cross_private_scope(reference_time: datetime) -> None:
    service, _, user_id, job = _prepared_service(reference_time)
    other_user_id = UUID("00000000-0000-4000-8000-000000000777")

    with pytest.raises(OpportunityInteractionReferenceError, match="another user's"):
        service.set_decision(
            SetOpportunityDecisionCommand(
                change_request_id=uuid4(),
                user_id=user_id,
                opportunity_id=job.opportunity.opportunity_id,
                opportunity_scope=CatalogScope.private(other_user_id),
                decision=OpportunityDecision.SAVED,
                expected_revision=0,
                changed_at=reference_time,
                actor="fictitious-test",
            )
        )
