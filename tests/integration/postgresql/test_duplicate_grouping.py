"""Cross-source duplicate grouping preserves channels (ADR-0028, decision 6)."""

from __future__ import annotations

import hashlib
import threading
import time
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from pydantic import AnyHttpUrl
from sqlalchemy import Engine, text

from job_hunter.application.catalog import (
    DUPLICATE_REASON,
    CatalogService,
    ImportPublicJobCommand,
    MarkPublicJobAbsentCommand,
    catalog_duplicate_key,
)
from job_hunter.application.catalog_uow import CatalogUnitOfWorkFactory
from job_hunter.application.matching import EvaluateOpportunityCommand, MatchingService
from job_hunter.application.matching_invalidation import (
    InspectMatchDependenciesCommand,
    MatchingInvalidationService,
)
from job_hunter.application.matching_uow import MatchingUnitOfWorkFactory
from job_hunter.application.profile import ProfileService
from job_hunter.config.models import BusinessRules
from job_hunter.domain.catalog import CatalogScope, Opportunity, SourcePostingContent
from job_hunter.domain.enums import (
    ConfidenceLevel,
    JobAvailability,
    SourceAccessMethod,
    WorkMode,
)
from job_hunter.domain.matching import MatchInvalidationCause
from job_hunter.infrastructure.catalog_memory_uow import InMemoryCatalogUnitOfWorkFactory
from job_hunter.infrastructure.database import (
    SqlAlchemyCatalogUnitOfWorkFactory,
    SqlAlchemyMatchingUnitOfWorkFactory,
    SqlAlchemyProfileUnitOfWorkFactory,
)
from job_hunter.infrastructure.local_profile_import import build_local_profile_import
from job_hunter.infrastructure.matching_memory_uow import InMemoryMatchingUnitOfWorkFactory
from job_hunter.infrastructure.memory_repositories import InMemoryJobCatalogRepository
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository
from job_hunter.infrastructure.profile_memory_uow import InMemoryProfileUnitOfWorkFactory

pytestmark = pytest.mark.postgresql
SHARED = CatalogScope.shared()


class _Store:
    """Same battery over the in-memory adapters and PostgreSQL."""

    def __init__(self, kind: str, engine: Engine) -> None:
        self.kind = kind
        self.engine = engine
        if kind == "memory":
            self.profiles = InMemoryProfileRepository()
            self.catalog_repository = InMemoryJobCatalogRepository()
            self.catalog_factory: CatalogUnitOfWorkFactory = InMemoryCatalogUnitOfWorkFactory(
                self.profiles, self.catalog_repository
            )
            self.matching_factory: MatchingUnitOfWorkFactory = InMemoryMatchingUnitOfWorkFactory(
                profiles=self.profiles, catalog=self.catalog_repository
            )
            self.profile_service = ProfileService(InMemoryProfileUnitOfWorkFactory(self.profiles))
        else:
            self.catalog_factory = SqlAlchemyCatalogUnitOfWorkFactory(engine)
            self.matching_factory = SqlAlchemyMatchingUnitOfWorkFactory(engine)
            self.profile_service = ProfileService(SqlAlchemyProfileUnitOfWorkFactory(engine))
        self.catalog = CatalogService(self.catalog_factory)

    def opportunities(self) -> list[Opportunity]:
        with self.catalog_factory() as unit_of_work:
            return unit_of_work.catalog.list_opportunities(SHARED)

    def urls(self, opportunity: Opportunity) -> set[str]:
        with self.catalog_factory() as unit_of_work:
            postings = [
                unit_of_work.catalog.get_posting(SHARED, posting_id)
                for posting_id in opportunity.source_posting_ids
            ]
        return {str(posting.original_url) for posting in postings if posting is not None}

    def clear_key(self, source_id: str, original_id: str) -> None:
        """Simulate a posting stored before the duplicate key existed."""

        if self.kind == "memory":
            posting = self.catalog_repository.get_posting_by_identity(
                SHARED, source_id, original_id
            )
            assert posting is not None
            self.catalog_repository.save_posting(posting.model_copy(update={"duplicate_key": None}))
            return
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE catalog_source_postings SET duplicate_key = NULL "
                    "WHERE source_id = :source_id AND original_id = :original_id"
                ),
                {"source_id": source_id, "original_id": original_id},
            )


@pytest.fixture(params=["memory", "postgresql"])
def store(request: pytest.FixtureRequest, postgresql_engine: Engine) -> Iterator[_Store]:
    yield _Store(request.param, postgresql_engine)


def _command(
    source_id: str,
    original_id: str,
    at: datetime,
    *,
    title: str = "Engenheira de Software Senior",
    company: str = "Empresa Ficticia",
    description: str = "Vaga publica ficticia.",
) -> ImportPublicJobCommand:
    digest = hashlib.sha256(
        "\x1f".join((source_id, original_id, title, company, description)).encode()
    ).hexdigest()
    return ImportPublicJobCommand(
        source_id=source_id,
        original_id=original_id,
        recorded_at=at,
        original_url=AnyHttpUrl(f"https://{source_id}.example.test/jobs/{original_id}"),
        source_reference=f"https://{source_id}.example.test/api",
        payload_sha256=digest,
        artifact_sha256=digest,
        ingestion_method=SourceAccessMethod.OFFICIAL_API,
        adapter_version="ficticio-1",
        schema_version="1",
        content=SourcePostingContent(
            availability=JobAvailability.OPEN,
            title=title,
            company=company,
            work_mode=WorkMode.REMOTE,
            description=description,
        ),
    )


def test_same_company_and_title_from_two_sources_share_one_opportunity(
    store: _Store, reference_time: datetime
) -> None:
    first = store.catalog.import_public_job(_command("greenhouse-a", "1", reference_time))
    second = store.catalog.import_public_job(
        _command(
            "lever-b",
            "x-1",
            reference_time + timedelta(minutes=1),
            title="  engenheira de software  SÊNIOR ",
            company="EMPRESA Fictícia",
        )
    )

    (opportunity,) = store.opportunities()
    assert second.opportunity.opportunity_id == first.opportunity.opportunity_id
    assert len(opportunity.source_posting_ids) == 2
    assert store.urls(opportunity) == {
        "https://greenhouse-a.example.test/jobs/1",
        "https://lever-b.example.test/jobs/x-1",
    }
    assert opportunity.human_review_required
    assert opportunity.deduplication_confidence is ConfidenceLevel.LOW
    assert opportunity.deduplication_reasons == (DUPLICATE_REASON,)
    assert opportunity.updated_at == reference_time + timedelta(minutes=1)


def test_same_source_different_title_or_two_candidates_never_group(
    store: _Store, reference_time: datetime
) -> None:
    store.catalog.import_public_job(_command("greenhouse-a", "1", reference_time))
    store.catalog.import_public_job(_command("greenhouse-a", "2", reference_time))
    store.catalog.import_public_job(
        _command("lever-b", "outra", reference_time, title="Pessoa Analista de Dados")
    )
    ambiguous = store.catalog.import_public_job(_command("ashby-c", "3", reference_time))

    assert len(store.opportunities()) == 4
    assert ambiguous.opportunity.source_posting_ids == (ambiguous.posting.source_posting_id,)
    assert not ambiguous.opportunity.human_review_required


def test_posting_without_a_key_receives_it_on_confirmation(
    store: _Store, reference_time: datetime
) -> None:
    store.catalog.import_public_job(_command("greenhouse-a", "1", reference_time))
    store.clear_key("greenhouse-a", "1")

    confirmed = store.catalog.import_public_job(
        _command("greenhouse-a", "1", reference_time + timedelta(minutes=1))
    )
    grouped = store.catalog.import_public_job(
        _command("lever-b", "x-1", reference_time + timedelta(minutes=2))
    )

    assert confirmed.posting.duplicate_key == catalog_duplicate_key(confirmed.observation.content)
    assert grouped.opportunity.opportunity_id == confirmed.opportunity.opportunity_id


def test_grouping_makes_the_existing_match_stale_and_absence_stays_per_posting(
    store: _Store, reference_time: datetime, rules: BusinessRules
) -> None:
    profile = build_local_profile_import(
        Path("config/profile_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=reference_time,
    )
    store.profile_service.import_profile(profile)
    first = store.catalog.import_public_job(_command("greenhouse-a", "1", reference_time))
    MatchingService(store.matching_factory).evaluate_opportunity(
        EvaluateOpportunityCommand(
            evaluation_request_id=uuid4(),
            user_id=profile.user_id,
            opportunity_id=first.opportunity.opportunity_id,
            opportunity_scope=SHARED,
            evaluated_at=reference_time,
            rules=rules,
        )
    )
    store.catalog.import_public_job(
        _command("lever-b", "x-1", reference_time + timedelta(minutes=1))
    )

    decision = MatchingInvalidationService(store.matching_factory).inspect(
        InspectMatchDependenciesCommand(
            user_id=profile.user_id,
            opportunity_id=first.opportunity.opportunity_id,
            opportunity_scope=SHARED,
            inspected_at=reference_time + timedelta(minutes=2),
            rules=rules,
        )
    )
    marked = store.catalog.mark_public_job_absent(
        MarkPublicJobAbsentCommand(
            source_id="greenhouse-a",
            original_id="1",
            listed_at=reference_time + timedelta(hours=1),
            source_reference="https://greenhouse-a.example.test/api",
            listing_sha256="e" * 64,
            ingestion_method=SourceAccessMethod.OFFICIAL_API,
            adapter_version="ficticio-1",
            schema_version="1",
        )
    )

    assert MatchInvalidationCause.OPPORTUNITY_EVIDENCE_CHANGED in decision.causes
    assert marked
    with store.catalog_factory() as unit_of_work:
        absent = unit_of_work.catalog.get_posting_by_identity(SHARED, "greenhouse-a", "1")
        other = unit_of_work.catalog.get_posting_by_identity(SHARED, "lever-b", "x-1")
    assert absent is not None and other is not None
    assert absent.availability is JobAvailability.POSSIBLY_CLOSED
    assert absent.duplicate_key == other.duplicate_key
    assert other.availability is JobAvailability.OPEN
    assert len(store.opportunities()) == 1


# Concurrency (PostgreSQL only): an external transaction holds a lock, both
# writers must wait on it, and the result is one of the serial outcomes.


def _waiting(engine: Engine, expected: int) -> bool:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        with engine.connect() as probe:
            count = probe.execute(
                text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE wait_event_type = 'Lock' AND datname = current_database()"
                )
            ).scalar_one()
        if count >= expected:
            return True
        time.sleep(0.05)
    return False


def _run(targets: list[Callable[[], Any]]) -> tuple[list[threading.Thread], list[BaseException]]:
    errors: list[BaseException] = []

    def wrap(target: Callable[[], Any]) -> Callable[[], None]:
        def run() -> None:
            try:
                target()
            except BaseException as error:  # noqa: BLE001 - asserted by the caller
                errors.append(error)

        return run

    threads = [threading.Thread(target=wrap(target)) for target in targets]
    for thread in threads:
        thread.start()
    return threads, errors


class _Holder:
    """An external transaction holding locks; always released by the caller."""

    def __init__(self, engine: Engine) -> None:
        self._connection = engine.connect()
        self._transaction = self._connection.begin()

    def key(self, key: str) -> _Holder:
        self._connection.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:identity, 0))"),
            {"identity": f"duplicate\x1f{SHARED.key}\x1f{key}"},
        )
        return self

    def opportunity_row(self, opportunity_id: object) -> _Holder:
        self._connection.execute(
            text("SELECT 1 FROM catalog_opportunities WHERE opportunity_id = :id FOR UPDATE"),
            {"id": opportunity_id},
        )
        return self

    def release(self) -> None:
        self._transaction.commit()
        self._connection.close()


def _contend(
    engine: Engine, holder: _Holder, targets: list[Callable[[], Any]]
) -> tuple[bool, list[BaseException]]:
    threads: list[threading.Thread] = []
    failure_lists: list[list[BaseException]] = []
    waited = True
    try:
        # Start one writer at a time so the lock queue order is fixed.
        for index, target in enumerate(targets):
            started, failures = _run([target])
            threads.extend(started)
            failure_lists.append(failures)
            waited = _waiting(engine, index + 1) and waited
    finally:
        holder.release()
    for thread in threads:
        thread.join(timeout=20)
    return waited, [error for failures in failure_lists for error in failures]


def test_concurrent_imports_of_the_same_job_end_in_one_opportunity(
    postgresql_engine: Engine, reference_time: datetime
) -> None:
    catalog = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine))
    first = _command("greenhouse-a", "1", reference_time)
    second = _command("lever-b", "x-1", reference_time)
    key = catalog_duplicate_key(first.content)
    assert key is not None
    waited, errors = _contend(
        postgresql_engine,
        _Holder(postgresql_engine).key(key),
        [lambda: catalog.import_public_job(first), lambda: catalog.import_public_job(second)],
    )
    assert waited, "both creations must wait for the key lock"

    assert errors == []
    with SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine)() as unit_of_work:
        (opportunity,) = unit_of_work.catalog.list_opportunities(SHARED)
    assert len(opportunity.source_posting_ids) == 2


def test_key_change_and_absence_wait_for_the_key_lock(
    postgresql_engine: Engine, reference_time: datetime
) -> None:
    catalog = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine))
    catalog.import_public_job(_command("greenhouse-a", "1", reference_time))
    catalog.import_public_job(_command("greenhouse-a", "2", reference_time))
    renamed = _command(
        "greenhouse-a", "1", reference_time + timedelta(minutes=1), title="Pessoa Tech Lead"
    )
    new_key = catalog_duplicate_key(renamed.content)
    old_key = catalog_duplicate_key(_command("greenhouse-a", "2", reference_time).content)
    assert new_key is not None and old_key is not None
    absence = MarkPublicJobAbsentCommand(
        source_id="greenhouse-a",
        original_id="2",
        listed_at=reference_time + timedelta(hours=1),
        source_reference="https://greenhouse-a.example.test/api",
        listing_sha256="e" * 64,
        ingestion_method=SourceAccessMethod.OFFICIAL_API,
        adapter_version="ficticio-1",
        schema_version="1",
    )
    waited, errors = _contend(
        postgresql_engine,
        _Holder(postgresql_engine).key(new_key).key(old_key),
        [
            lambda: catalog.import_public_job(renamed),
            lambda: catalog.mark_public_job_absent(absence),
        ],
    )
    assert waited, "update and absence must wait for their key locks"

    assert errors == []
    with SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine)() as unit_of_work:
        renamed_posting = unit_of_work.catalog.get_posting_by_identity(SHARED, "greenhouse-a", "1")
        absent = unit_of_work.catalog.get_posting_by_identity(SHARED, "greenhouse-a", "2")
    assert renamed_posting is not None and renamed_posting.duplicate_key == new_key
    assert absent is not None and absent.availability is JobAvailability.POSSIBLY_CLOSED


def test_concurrent_writes_to_one_opportunity_keep_every_posting(
    postgresql_engine: Engine, reference_time: datetime
) -> None:
    catalog = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine))
    base = catalog.import_public_job(_command("greenhouse-a", "1", reference_time))
    catalog.import_public_job(_command("lever-b", "x-1", reference_time + timedelta(minutes=1)))
    # lever-b now changes its title: the opportunity holds two different keys.
    catalog.import_public_job(
        _command("lever-b", "x-1", reference_time + timedelta(minutes=2), title="Outro Titulo")
    )
    # The joining writer queues first with the later time; a writer that did
    # not re-read the locked row would move updated_at back to minute 3.
    joining = _command("ashby-c", "c-1", reference_time + timedelta(minutes=4))
    updating = _command(
        "lever-b",
        "x-1",
        reference_time + timedelta(minutes=3),
        title="Outro Titulo",
        description="Descricao alterada.",
    )
    waited, errors = _contend(
        postgresql_engine,
        _Holder(postgresql_engine).opportunity_row(base.opportunity.opportunity_id),
        [lambda: catalog.import_public_job(joining), lambda: catalog.import_public_job(updating)],
    )
    assert waited, "both writers must wait for the opportunity row"

    assert errors == []
    with SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine)() as unit_of_work:
        (opportunity,) = unit_of_work.catalog.list_opportunities(SHARED)
    assert len(opportunity.source_posting_ids) == 3
    assert opportunity.updated_at == reference_time + timedelta(minutes=4)
