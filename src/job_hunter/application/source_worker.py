"""Source scheduler composition and one-job worker execution."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from uuid import UUID

from pydantic import ConfigDict, Field

from job_hunter.application.catalog import CatalogService
from job_hunter.application.operational_errors import OperationalError
from job_hunter.application.operations import (
    ClaimSourceSyncCommand,
    CompleteSourceSyncCommand,
    RetainSourceBatchCommand,
    ScheduleSourceSyncCommand,
    ScheduleSourceSyncResult,
    SourceOperationsService,
)
from job_hunter.application.public_sources import (
    PublicCollectionBatch,
    PublicSourceConnector,
    PublicSourceConnectorError,
    PublicSourceSyncService,
)
from job_hunter.domain.models import DomainModel
from job_hunter.domain.operations import SourceSyncJob


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class PublicSourceRuntime:
    source_id: str
    source_config_sha256: str
    cache_key: str
    cache_ttl_seconds: int
    poll_interval_seconds: int
    max_attempts: int
    base_backoff_seconds: int
    max_backoff_seconds: int
    jitter_seconds: int
    lease_seconds: int
    connector: PublicSourceConnector


class CollectionDeadlineError(PublicSourceConnectorError):
    """The claimed lease leaves no safe time to collect; always retryable."""

    def __init__(self, *, remote_requested: bool) -> None:
        super().__init__(
            "source collection exceeded the lease cutoff",
            code="collection_deadline_exceeded",
            retryable=True,
        )
        self.remote_requested = remote_requested


class SourceWorkerRunStatus(StrEnum):
    NO_JOB = "no_job"
    SUCCEEDED = "succeeded"
    RETRY_SCHEDULED = "retry_scheduled"
    FAILED = "failed"


class SourceWorkerRunResult(DomainModel):
    model_config = ConfigDict(frozen=True)

    source_id: str
    status: SourceWorkerRunStatus
    recovered_leases: int = Field(ge=0)
    job_id: str | None = None
    attempt_number: int | None = Field(default=None, ge=1)
    served_from_cache: bool = False
    remote_requested: bool = False
    created_count: int = Field(default=0, ge=0)
    updated_count: int = Field(default=0, ge=0)
    unchanged_count: int = Field(default=0, ge=0)
    absent_count: int = Field(default=0, ge=0)
    error_count: int = Field(default=0, ge=0)
    error_code: str | None = None


class PublicSourceScheduler:
    def __init__(self, operations: SourceOperationsService) -> None:
        self._operations = operations

    def schedule(
        self,
        runtime: PublicSourceRuntime,
        *,
        scheduled_at: datetime,
    ) -> ScheduleSourceSyncResult:
        return self._operations.schedule(
            ScheduleSourceSyncCommand(
                source_id=runtime.source_id,
                source_config_sha256=runtime.source_config_sha256,
                scheduled_at=scheduled_at,
                poll_interval_seconds=runtime.poll_interval_seconds,
                max_attempts=runtime.max_attempts,
                base_backoff_seconds=runtime.base_backoff_seconds,
                max_backoff_seconds=runtime.max_backoff_seconds,
                jitter_seconds=runtime.jitter_seconds,
                lease_seconds=runtime.lease_seconds,
            )
        )


class PublicSourceJobWorker:
    """Run one claimed job without retaining a database transaction over I/O."""

    def __init__(
        self,
        operations: SourceOperationsService,
        catalog_service: CatalogService,
        runtime: PublicSourceRuntime,
        *,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._operations = operations
        self._catalog_service = catalog_service
        self._runtime = runtime
        self._clock = clock

    async def run_once(self, *, worker_id: str) -> SourceWorkerRunResult:
        started_at = self._clock()
        recovered = self._operations.recover_expired_leases(
            self._runtime.source_id,
            started_at,
        )
        claim = self._operations.claim(
            ClaimSourceSyncCommand(
                source_id=self._runtime.source_id,
                worker_id=worker_id,
                claimed_at=started_at,
            )
        )
        if claim is None:
            return SourceWorkerRunResult(
                source_id=self._runtime.source_id,
                status=SourceWorkerRunStatus.NO_JOB,
                recovered_leases=len(recovered.recovered_job_ids),
            )

        if claim.job.source_config_sha256 != self._runtime.source_config_sha256:
            completed = self._operations.complete(
                CompleteSourceSyncCommand(
                    job_id=claim.job.job_id,
                    attempt_id=claim.attempt.attempt_id,
                    worker_id=worker_id,
                    finished_at=self._clock(),
                    remote_requested=False,
                    remote_succeeded=False,
                    served_from_cache=False,
                    data_changed=False,
                    error_count=1,
                    error_code="source_config_mismatch",
                    error_message="worker source configuration differs from scheduled job",
                )
            )
            return self._result_from_completion(
                completed.job.job_id,
                completed.attempt.attempt_number,
                completed.retry_scheduled,
                failed=True,
                recovered_leases=len(recovered.recovered_job_ids),
                error_count=1,
                error_code="source_config_mismatch",
            )

        try:
            # ADR-0027, decision 4: a retry replays the job's own remote listing
            # before the recreatable cache or a new remote query.
            batch = self._operations.get_retained_batch(claim.job.job_id)
            if batch is None:
                batch = self._operations.get_cached_batch(
                    self._runtime.cache_key,
                    self._clock(),
                )
                if batch is None:
                    batch = await self._collect_within_lease(claim.job)
                    self._operations.put_cached_batch(
                        cache_key=self._runtime.cache_key,
                        batch=batch,
                        stored_at=self._clock(),
                        ttl_seconds=self._runtime.cache_ttl_seconds,
                    )
                # Remote or cached, the listing this attempt uses is retained
                # under the job lease before any import.
                self._operations.retain_batch(
                    RetainSourceBatchCommand(
                        job_id=claim.job.job_id,
                        attempt_id=claim.attempt.attempt_id,
                        worker_id=worker_id,
                        retained_at=self._clock(),
                        batch=batch,
                    )
                )
            sync_result = PublicSourceSyncService(
                self._runtime.connector,
                self._catalog_service,
            ).import_batch(batch)
        except PublicSourceConnectorError as error:
            return self._complete_connector_failure(
                claim.job.job_id,
                claim.attempt.attempt_id,
                claim.attempt.attempt_number,
                worker_id,
                error,
                recovered_leases=len(recovered.recovered_job_ids),
            )
        except OperationalError:
            raise
        except Exception as error:
            internal_error = PublicSourceConnectorError(
                f"worker failed with {type(error).__name__}",
                code="worker_internal_error",
                retryable=True,
            )
            return self._complete_connector_failure(
                claim.job.job_id,
                claim.attempt.attempt_id,
                claim.attempt.attempt_number,
                worker_id,
                internal_error,
                recovered_leases=len(recovered.recovered_job_ids),
            )

        all_errors = sync_result.all_errors
        retryable_failure = any(error.retryable for error in all_errors)
        error_code = None
        if retryable_failure:
            error_code = "retryable_import_failure"
        elif all_errors:
            error_code = "partial_source_records"
        completed = self._operations.complete(
            CompleteSourceSyncCommand(
                job_id=claim.job.job_id,
                attempt_id=claim.attempt.attempt_id,
                worker_id=worker_id,
                finished_at=self._clock(),
                remote_requested=not batch.served_from_cache,
                remote_succeeded=not batch.served_from_cache,
                served_from_cache=batch.served_from_cache,
                data_changed=(
                    sync_result.created_count > 0
                    or sync_result.updated_count > 0
                    or sync_result.absent_count > 0
                ),
                response_sha256=sync_result.response_sha256,
                created_count=sync_result.created_count,
                updated_count=sync_result.updated_count,
                unchanged_count=sync_result.unchanged_count,
                error_count=len(all_errors),
                retryable_failure=retryable_failure,
                error_code=error_code,
                error_message=(
                    "one or more source records require attention" if all_errors else None
                ),
            )
        )
        return self._result_from_completion(
            completed.job.job_id,
            completed.attempt.attempt_number,
            completed.retry_scheduled,
            failed=completed.job.status.value == "failed",
            recovered_leases=len(recovered.recovered_job_ids),
            served_from_cache=batch.served_from_cache,
            remote_requested=not batch.served_from_cache,
            created_count=sync_result.created_count,
            updated_count=sync_result.updated_count,
            unchanged_count=sync_result.unchanged_count,
            absent_count=sync_result.absent_count,
            error_count=len(all_errors),
            error_code=error_code,
        )

    async def _collect_within_lease(self, job: SourceSyncJob) -> PublicCollectionBatch:
        """Collect only inside the lease that was actually claimed.

        The cutoff is half of the lease after the claim, leaving the other half
        to import and complete; leases are not renewed, so a collection that
        could outlive the lease is stopped instead of racing a recovery by
        another worker (ADR-0028, F20F-008).
        """

        if job.leased_until is None:
            raise CollectionDeadlineError(remote_requested=False)
        cutoff = job.leased_until - timedelta(seconds=job.lease_seconds / 2)
        remaining = (cutoff - self._clock()).total_seconds()
        if remaining <= 0:
            raise CollectionDeadlineError(remote_requested=False)
        try:
            async with asyncio.timeout(remaining):
                return await self._runtime.connector.collect(retrieved_at=self._clock())
        except TimeoutError as error:
            raise CollectionDeadlineError(remote_requested=True) from error

    def _complete_connector_failure(
        self,
        job_id: UUID,
        attempt_id: UUID,
        attempt_number: int,
        worker_id: str,
        error: PublicSourceConnectorError,
        *,
        recovered_leases: int,
    ) -> SourceWorkerRunResult:
        remote_requested = not (
            isinstance(error, CollectionDeadlineError) and not error.remote_requested
        )
        completed = self._operations.complete(
            CompleteSourceSyncCommand(
                job_id=job_id,
                attempt_id=attempt_id,
                worker_id=worker_id,
                finished_at=self._clock(),
                remote_requested=remote_requested,
                remote_succeeded=False,
                served_from_cache=False,
                data_changed=False,
                error_count=1,
                retryable_failure=error.retryable,
                error_code=error.code,
                error_message=str(error)[:500],
            )
        )
        return self._result_from_completion(
            job_id,
            attempt_number,
            completed.retry_scheduled,
            failed=completed.job.status.value == "failed",
            recovered_leases=recovered_leases,
            remote_requested=remote_requested,
            error_count=1,
            error_code=error.code,
        )

    def _result_from_completion(
        self,
        job_id: UUID,
        attempt_number: int,
        retry_scheduled: bool,
        *,
        failed: bool,
        recovered_leases: int,
        served_from_cache: bool = False,
        remote_requested: bool = False,
        created_count: int = 0,
        updated_count: int = 0,
        unchanged_count: int = 0,
        absent_count: int = 0,
        error_count: int = 0,
        error_code: str | None = None,
    ) -> SourceWorkerRunResult:
        status = SourceWorkerRunStatus.SUCCEEDED
        if retry_scheduled:
            status = SourceWorkerRunStatus.RETRY_SCHEDULED
        elif failed:
            status = SourceWorkerRunStatus.FAILED
        return SourceWorkerRunResult(
            source_id=self._runtime.source_id,
            status=status,
            recovered_leases=recovered_leases,
            job_id=str(job_id),
            attempt_number=attempt_number,
            served_from_cache=served_from_cache,
            remote_requested=remote_requested,
            created_count=created_count,
            updated_count=updated_count,
            unchanged_count=unchanged_count,
            absent_count=absent_count,
            error_count=error_count,
            error_code=error_code,
        )
