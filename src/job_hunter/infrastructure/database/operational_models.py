"""SQLAlchemy records for source scheduler, worker and recreatable cache state."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from job_hunter.infrastructure.database.models import Base


class SourceSyncStateRecord(Base):
    __tablename__ = "source_sync_states"
    __table_args__ = (
        CheckConstraint(
            "consecutive_failures >= 0",
            name="ck_source_sync_state_failure_count",
        ),
    )

    source_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    last_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_remote_success_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_cache_hit_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_data_change_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    next_allowed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    cursor: Mapped[str | None] = mapped_column(Text, nullable=True)
    etag: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_modified: Mapped[str | None] = mapped_column(Text, nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, nullable=False)
    last_error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_job_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey(
            "source_sync_jobs.job_id",
            name="fk_source_sync_state_last_job",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )


class SourceSyncJobRecord(Base):
    __tablename__ = "source_sync_jobs"
    __table_args__ = (
        UniqueConstraint(
            "idempotency_key",
            name="uq_source_sync_job_idempotency",
        ),
        CheckConstraint(
            "idempotency_key ~ '^[a-f0-9]{64}$'",
            name="ck_source_sync_job_idempotency_hash",
        ),
        CheckConstraint(
            "source_config_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_source_sync_job_config_hash",
        ),
        CheckConstraint(
            "attempt_count >= 0 AND attempt_count <= max_attempts",
            name="ck_source_sync_job_attempt_count",
        ),
        CheckConstraint(
            "max_attempts >= 1 AND max_attempts <= 10",
            name="ck_source_sync_job_max_attempts",
        ),
        CheckConstraint(
            "updated_at >= created_at AND available_at >= scheduled_for",
            name="ck_source_sync_job_timestamp_order",
        ),
        CheckConstraint(
            """
            (
                status = 'running'
                AND lease_owner IS NOT NULL
                AND leased_until IS NOT NULL
                AND active_attempt_id IS NOT NULL
                AND completed_at IS NULL
            )
            OR
            (
                status <> 'running'
                AND lease_owner IS NULL
                AND leased_until IS NULL
                AND active_attempt_id IS NULL
            )
            """,
            name="ck_source_sync_job_lease_state",
        ),
        CheckConstraint(
            """
            (
                status IN ('succeeded', 'failed')
                AND completed_at IS NOT NULL
            )
            OR
            (
                status NOT IN ('succeeded', 'failed')
                AND completed_at IS NULL
            )
            """,
            name="ck_source_sync_job_terminal_state",
        ),
        ForeignKeyConstraint(
            ["job_id", "active_attempt_id"],
            ["source_sync_attempts.job_id", "source_sync_attempts.attempt_id"],
            name="fk_source_sync_job_active_attempt",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        Index(
            "ix_source_sync_job_available",
            "source_id",
            "status",
            "available_at",
            "created_at",
        ),
        Index(
            "ix_source_sync_job_expired_lease",
            "source_id",
            "leased_until",
            postgresql_where=text("status = 'running'"),
        ),
        Index(
            "uq_source_sync_job_active_source",
            "source_id",
            unique=True,
            postgresql_where=text("status IN ('pending', 'running', 'retry_scheduled')"),
        ),
    )

    job_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[str] = mapped_column(String(100), nullable=False)
    source_config_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    poll_interval_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    base_backoff_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    max_backoff_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    jitter_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    lease_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    lease_owner: Mapped[str | None] = mapped_column(String(200), nullable=True)
    leased_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    active_attempt_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)


class SourceSyncAttemptRecord(Base):
    __tablename__ = "source_sync_attempts"
    __table_args__ = (
        UniqueConstraint(
            "job_id",
            "attempt_number",
            name="uq_source_sync_attempt_number",
        ),
        UniqueConstraint(
            "job_id",
            "attempt_id",
            name="uq_source_sync_attempt_job_id",
        ),
        CheckConstraint(
            "attempt_number >= 1 AND attempt_number <= 10",
            name="ck_source_sync_attempt_number",
        ),
        CheckConstraint(
            """
            (
                outcome = 'running'
                AND finished_at IS NULL
            )
            OR
            (
                outcome <> 'running'
                AND finished_at IS NOT NULL
                AND finished_at >= started_at
            )
            """,
            name="ck_source_sync_attempt_result",
        ),
        CheckConstraint(
            "NOT (served_from_cache AND remote_requested)",
            name="ck_source_sync_attempt_cache_origin",
        ),
        CheckConstraint(
            "NOT remote_succeeded OR remote_requested",
            name="ck_source_sync_attempt_remote_origin",
        ),
        CheckConstraint(
            """
            created_count >= 0
            AND updated_count >= 0
            AND unchanged_count >= 0
            AND error_count >= 0
            """,
            name="ck_source_sync_attempt_counts",
        ),
        Index("ix_source_sync_attempt_job", "job_id", "attempt_number"),
    )

    attempt_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    job_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey(
            "source_sync_jobs.job_id",
            name="fk_source_sync_attempt_job",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
        ),
        nullable=False,
    )
    source_id: Mapped[str] = mapped_column(String(100), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    worker_id: Mapped[str] = mapped_column(String(200), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    remote_requested: Mapped[bool] = mapped_column(Boolean, nullable=False)
    remote_succeeded: Mapped[bool] = mapped_column(Boolean, nullable=False)
    served_from_cache: Mapped[bool] = mapped_column(Boolean, nullable=False)
    data_changed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    response_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_count: Mapped[int] = mapped_column(Integer, nullable=False)
    updated_count: Mapped[int] = mapped_column(Integer, nullable=False)
    unchanged_count: Mapped[int] = mapped_column(Integer, nullable=False)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)


class PublicSourceBatchCacheRecord(Base):
    __tablename__ = "public_source_batch_cache"
    __table_args__ = (
        CheckConstraint(
            "cache_key ~ '^[a-f0-9]{64}$'",
            name="ck_public_source_cache_key",
        ),
        CheckConstraint(
            "expires_at >= stored_at",
            name="ck_public_source_cache_expiration",
        ),
        Index("ix_public_source_cache_expiration", "expires_at", "cache_key"),
    )

    cache_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_id: Mapped[str] = mapped_column(String(100), nullable=False)
    stored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    batch: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class SourceSyncRetainedBatchRecord(Base):
    """Remote listing kept for one job until it is terminal (ADR-0027)."""

    __tablename__ = "source_sync_retained_batches"
    __table_args__ = (
        ForeignKeyConstraint(
            ["job_id"],
            ["source_sync_jobs.job_id"],
            name="fk_source_sync_retained_batch_job",
            ondelete="CASCADE",
        ),
    )

    job_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    source_id: Mapped[str] = mapped_column(String(100), nullable=False)
    stored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    batch: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
