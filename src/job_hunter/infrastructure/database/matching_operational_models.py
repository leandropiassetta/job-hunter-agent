"""SQLAlchemy records for asynchronous deterministic matching re-evaluation."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from job_hunter.infrastructure.database.models import Base


class MatchReevaluationJobRecord(Base):
    __tablename__ = "matching_reevaluation_jobs"
    __table_args__ = (
        UniqueConstraint(
            "idempotency_key",
            name="uq_matching_reevaluation_job_idempotency",
        ),
        UniqueConstraint(
            "job_id",
            "user_id",
            "opportunity_id",
            name="uq_matching_reevaluation_job_context",
        ),
        CheckConstraint(
            "idempotency_key ~ '^[a-f0-9]{64}$'",
            name="ck_matching_reevaluation_job_idempotency_hash",
        ),
        CheckConstraint(
            "expected_dependency_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_matching_reevaluation_job_dependency_hash",
        ),
        CheckConstraint(
            "jsonb_typeof(causes) = 'array' AND jsonb_array_length(causes) > 0",
            name="ck_matching_reevaluation_job_causes",
        ),
        CheckConstraint(
            """
            causes <@ '[
                "algorithm_changed",
                "freshness_band_changed",
                "not_evaluated",
                "opportunity_evidence_changed",
                "preference_version_changed",
                "resume_version_changed",
                "scoring_policy_changed"
            ]'::jsonb
            """,
            name="ck_matching_reevaluation_job_cause_values",
        ),
        CheckConstraint(
            """
            (previous_evaluation_id IS NULL)
            = (causes = '["not_evaluated"]'::jsonb)
            """,
            name="ck_matching_reevaluation_job_initial_evaluation",
        ),
        CheckConstraint(
            "status IN ('pending', 'running', 'retry_scheduled', 'succeeded', 'failed')",
            name="ck_matching_reevaluation_job_status",
        ),
        CheckConstraint(
            "attempt_count >= 0 AND attempt_count <= max_attempts",
            name="ck_matching_reevaluation_job_attempt_count",
        ),
        CheckConstraint(
            "max_attempts >= 1 AND max_attempts <= 10",
            name="ck_matching_reevaluation_job_max_attempts",
        ),
        CheckConstraint(
            "updated_at >= created_at",
            name="ck_matching_reevaluation_job_timestamp_order",
        ),
        CheckConstraint(
            "available_at >= created_at",
            name="ck_matching_reevaluation_job_available_at",
        ),
        CheckConstraint(
            "completed_at IS NULL OR completed_at >= created_at",
            name="ck_matching_reevaluation_job_completed_at",
        ),
        CheckConstraint(
            """
            opportunity_scope_key = 'shared'
            OR opportunity_scope_key = 'user:' || user_id::text
            """,
            name="ck_matching_reevaluation_job_access_scope",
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
            name="ck_matching_reevaluation_job_lease_state",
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
            name="ck_matching_reevaluation_job_terminal_state",
        ),
        CheckConstraint(
            """
            (status = 'failed' AND last_error_code IS NOT NULL)
            OR (status = 'succeeded' AND last_error_code IS NULL)
            OR status NOT IN ('failed', 'succeeded')
            """,
            name="ck_matching_reevaluation_job_error_state",
        ),
        ForeignKeyConstraint(
            ["match_id", "user_id", "opportunity_id", "opportunity_scope_key"],
            [
                "matching_user_job_matches.match_id",
                "matching_user_job_matches.user_id",
                "matching_user_job_matches.opportunity_id",
                "matching_user_job_matches.opportunity_scope_key",
            ],
            name="fk_matching_reevaluation_job_match",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["match_id", "previous_evaluation_id"],
            ["matching_evaluations.match_id", "matching_evaluations.evaluation_id"],
            name="fk_matching_reevaluation_job_previous_evaluation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["job_id", "active_attempt_id"],
            [
                "matching_reevaluation_attempts.job_id",
                "matching_reevaluation_attempts.attempt_id",
            ],
            name="fk_matching_reevaluation_job_active_attempt",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        Index(
            "ix_matching_reevaluation_job_available",
            "status",
            "available_at",
            "created_at",
        ),
        Index(
            "ix_matching_reevaluation_job_user_available",
            "user_id",
            "status",
            "available_at",
        ),
        Index(
            "ix_matching_reevaluation_job_expired_lease",
            "leased_until",
            postgresql_where=text("status = 'running'"),
        ),
        Index(
            "uq_matching_reevaluation_job_active_match",
            "user_id",
            "opportunity_id",
            unique=True,
            postgresql_where=text("status IN ('pending', 'running', 'retry_scheduled')"),
        ),
    )

    job_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False)
    match_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    user_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    opportunity_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    opportunity_scope_key: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_evaluation_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )
    expected_dependency_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    causes: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False)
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


class MatchReevaluationAttemptRecord(Base):
    __tablename__ = "matching_reevaluation_attempts"
    __table_args__ = (
        UniqueConstraint(
            "job_id",
            "attempt_number",
            name="uq_matching_reevaluation_attempt_number",
        ),
        UniqueConstraint(
            "job_id",
            "attempt_id",
            name="uq_matching_reevaluation_attempt_job_id",
        ),
        CheckConstraint(
            "attempt_number >= 1 AND attempt_number <= 10",
            name="ck_matching_reevaluation_attempt_number",
        ),
        CheckConstraint(
            """
            outcome IN (
                'running',
                'evaluated',
                'already_current',
                'retry_scheduled',
                'failed',
                'lease_expired'
            )
            """,
            name="ck_matching_reevaluation_attempt_outcome",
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
            name="ck_matching_reevaluation_attempt_result",
        ),
        CheckConstraint(
            """
            actual_dependency_sha256 IS NULL
            OR actual_dependency_sha256 ~ '^[a-f0-9]{64}$'
            """,
            name="ck_matching_reevaluation_attempt_dependency_hash",
        ),
        CheckConstraint(
            "jsonb_typeof(actual_causes) = 'array'",
            name="ck_matching_reevaluation_attempt_actual_causes",
        ),
        CheckConstraint(
            """
            actual_causes <@ '[
                "algorithm_changed",
                "freshness_band_changed",
                "not_evaluated",
                "opportunity_evidence_changed",
                "preference_version_changed",
                "resume_version_changed",
                "scoring_policy_changed"
            ]'::jsonb
            """,
            name="ck_matching_reevaluation_attempt_actual_cause_values",
        ),
        CheckConstraint(
            """
            (
                outcome IN ('evaluated', 'already_current')
                AND evaluation_id IS NOT NULL
                AND actual_dependency_sha256 IS NOT NULL
            )
            OR
            (
                outcome NOT IN ('evaluated', 'already_current')
                AND evaluation_id IS NULL
            )
            """,
            name="ck_matching_reevaluation_attempt_evaluation",
        ),
        CheckConstraint(
            "NOT evaluation_created OR outcome = 'evaluated'",
            name="ck_matching_reevaluation_attempt_created",
        ),
        CheckConstraint(
            """
            (
                outcome IN ('retry_scheduled', 'failed', 'lease_expired')
                AND error_code IS NOT NULL
            )
            OR
            (
                outcome NOT IN ('retry_scheduled', 'failed', 'lease_expired')
                AND error_code IS NULL
                AND error_message IS NULL
            )
            """,
            name="ck_matching_reevaluation_attempt_error",
        ),
        ForeignKeyConstraint(
            ["job_id", "user_id", "opportunity_id"],
            [
                "matching_reevaluation_jobs.job_id",
                "matching_reevaluation_jobs.user_id",
                "matching_reevaluation_jobs.opportunity_id",
            ],
            name="fk_matching_reevaluation_attempt_job",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
        ),
        ForeignKeyConstraint(
            ["user_id", "evaluation_id"],
            ["matching_evaluations.user_id", "matching_evaluations.evaluation_id"],
            name="fk_matching_reevaluation_attempt_evaluation",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_matching_reevaluation_attempt_job",
            "job_id",
            "attempt_number",
        ),
    )

    attempt_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    job_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    user_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    opportunity_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    worker_id: Mapped[str] = mapped_column(String(200), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    actual_dependency_sha256: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )
    actual_causes: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    evaluation_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )
    evaluation_created: Mapped[bool] = mapped_column(Boolean, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
