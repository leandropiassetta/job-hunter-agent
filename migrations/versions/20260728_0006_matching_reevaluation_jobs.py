"""Persist matching re-evaluation jobs and attempts.

Revision ID: 20260728_0006
Revises: 20260728_0005
Create Date: 2026-07-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260728_0006"
down_revision: str | None = "20260728_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "matching_evaluations",
        sa.Column("freshness_rule_id", sa.String(length=128), nullable=True),
    )
    op.create_unique_constraint(
        "uq_matching_evaluation_user_id",
        "matching_evaluations",
        ["user_id", "evaluation_id"],
    )
    op.create_table(
        "matching_reevaluation_jobs",
        sa.Column("job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=64), nullable=False),
        sa.Column("match_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_scope_key", sa.String(length=64), nullable=False),
        sa.Column(
            "previous_evaluation_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "expected_dependency_sha256",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "causes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("base_backoff_seconds", sa.Integer(), nullable=False),
        sa.Column("max_backoff_seconds", sa.Integer(), nullable=False),
        sa.Column("jitter_seconds", sa.Integer(), nullable=False),
        sa.Column("lease_seconds", sa.Integer(), nullable=False),
        sa.Column("lease_owner", sa.String(length=200), nullable=True),
        sa.Column("leased_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "active_attempt_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_code", sa.String(length=100), nullable=True),
        sa.CheckConstraint(
            "idempotency_key ~ '^[a-f0-9]{64}$'",
            name="ck_matching_reevaluation_job_idempotency_hash",
        ),
        sa.CheckConstraint(
            "expected_dependency_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_matching_reevaluation_job_dependency_hash",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(causes) = 'array' AND jsonb_array_length(causes) > 0",
            name="ck_matching_reevaluation_job_causes",
        ),
        sa.CheckConstraint(
            """
            causes <@ '[
                "algorithm_changed",
                "freshness_band_changed",
                "opportunity_evidence_changed",
                "preference_version_changed",
                "resume_version_changed",
                "scoring_policy_changed"
            ]'::jsonb
            """,
            name="ck_matching_reevaluation_job_cause_values",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'retry_scheduled', 'succeeded', 'failed')",
            name="ck_matching_reevaluation_job_status",
        ),
        sa.CheckConstraint(
            "attempt_count >= 0 AND attempt_count <= max_attempts",
            name="ck_matching_reevaluation_job_attempt_count",
        ),
        sa.CheckConstraint(
            "max_attempts >= 1 AND max_attempts <= 10",
            name="ck_matching_reevaluation_job_max_attempts",
        ),
        sa.CheckConstraint(
            "updated_at >= created_at",
            name="ck_matching_reevaluation_job_timestamp_order",
        ),
        sa.CheckConstraint(
            "available_at >= created_at",
            name="ck_matching_reevaluation_job_available_at",
        ),
        sa.CheckConstraint(
            "completed_at IS NULL OR completed_at >= created_at",
            name="ck_matching_reevaluation_job_completed_at",
        ),
        sa.CheckConstraint(
            """
            opportunity_scope_key = 'shared'
            OR opportunity_scope_key = 'user:' || user_id::text
            """,
            name="ck_matching_reevaluation_job_access_scope",
        ),
        sa.CheckConstraint(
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
        sa.CheckConstraint(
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
        sa.CheckConstraint(
            """
            (status = 'failed' AND last_error_code IS NOT NULL)
            OR (status = 'succeeded' AND last_error_code IS NULL)
            OR status NOT IN ('failed', 'succeeded')
            """,
            name="ck_matching_reevaluation_job_error_state",
        ),
        sa.ForeignKeyConstraint(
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
        sa.ForeignKeyConstraint(
            ["match_id", "previous_evaluation_id"],
            ["matching_evaluations.match_id", "matching_evaluations.evaluation_id"],
            name="fk_matching_reevaluation_job_previous_evaluation",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("job_id"),
        sa.UniqueConstraint(
            "idempotency_key",
            name="uq_matching_reevaluation_job_idempotency",
        ),
        sa.UniqueConstraint(
            "job_id",
            "user_id",
            "opportunity_id",
            name="uq_matching_reevaluation_job_context",
        ),
    )
    op.create_index(
        "ix_matching_reevaluation_job_available",
        "matching_reevaluation_jobs",
        ["status", "available_at", "created_at"],
    )
    op.create_index(
        "ix_matching_reevaluation_job_user_available",
        "matching_reevaluation_jobs",
        ["user_id", "status", "available_at"],
    )
    op.create_index(
        "ix_matching_reevaluation_job_expired_lease",
        "matching_reevaluation_jobs",
        ["leased_until"],
        postgresql_where=sa.text("status = 'running'"),
    )
    op.create_index(
        "uq_matching_reevaluation_job_active_match",
        "matching_reevaluation_jobs",
        ["user_id", "opportunity_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('pending', 'running', 'retry_scheduled')"),
    )
    op.create_table(
        "matching_reevaluation_attempts",
        sa.Column("attempt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.String(length=200), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column(
            "actual_dependency_sha256",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "actual_causes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("evaluation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("evaluation_created", sa.Boolean(), nullable=False),
        sa.Column("error_code", sa.String(length=100), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.CheckConstraint(
            "attempt_number >= 1 AND attempt_number <= 10",
            name="ck_matching_reevaluation_attempt_number",
        ),
        sa.CheckConstraint(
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
        sa.CheckConstraint(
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
        sa.CheckConstraint(
            """
            actual_dependency_sha256 IS NULL
            OR actual_dependency_sha256 ~ '^[a-f0-9]{64}$'
            """,
            name="ck_matching_reevaluation_attempt_dependency_hash",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(actual_causes) = 'array'",
            name="ck_matching_reevaluation_attempt_actual_causes",
        ),
        sa.CheckConstraint(
            """
            actual_causes <@ '[
                "algorithm_changed",
                "freshness_band_changed",
                "opportunity_evidence_changed",
                "preference_version_changed",
                "resume_version_changed",
                "scoring_policy_changed"
            ]'::jsonb
            """,
            name="ck_matching_reevaluation_attempt_actual_cause_values",
        ),
        sa.CheckConstraint(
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
        sa.CheckConstraint(
            "NOT evaluation_created OR outcome = 'evaluated'",
            name="ck_matching_reevaluation_attempt_created",
        ),
        sa.CheckConstraint(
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
        sa.ForeignKeyConstraint(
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
        sa.ForeignKeyConstraint(
            ["user_id", "evaluation_id"],
            ["matching_evaluations.user_id", "matching_evaluations.evaluation_id"],
            name="fk_matching_reevaluation_attempt_evaluation",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("attempt_id"),
        sa.UniqueConstraint(
            "job_id",
            "attempt_id",
            name="uq_matching_reevaluation_attempt_job_id",
        ),
        sa.UniqueConstraint(
            "job_id",
            "attempt_number",
            name="uq_matching_reevaluation_attempt_number",
        ),
    )
    op.create_index(
        "ix_matching_reevaluation_attempt_job",
        "matching_reevaluation_attempts",
        ["job_id", "attempt_number"],
    )
    op.create_foreign_key(
        "fk_matching_reevaluation_job_active_attempt",
        "matching_reevaluation_jobs",
        "matching_reevaluation_attempts",
        ["job_id", "active_attempt_id"],
        ["job_id", "attempt_id"],
        deferrable=True,
        initially="DEFERRED",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_matching_reevaluation_job_active_attempt",
        "matching_reevaluation_jobs",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_matching_reevaluation_attempt_job",
        table_name="matching_reevaluation_attempts",
    )
    op.drop_table("matching_reevaluation_attempts")
    op.drop_index(
        "uq_matching_reevaluation_job_active_match",
        table_name="matching_reevaluation_jobs",
    )
    op.drop_index(
        "ix_matching_reevaluation_job_expired_lease",
        table_name="matching_reevaluation_jobs",
    )
    op.drop_index(
        "ix_matching_reevaluation_job_user_available",
        table_name="matching_reevaluation_jobs",
    )
    op.drop_index(
        "ix_matching_reevaluation_job_available",
        table_name="matching_reevaluation_jobs",
    )
    op.drop_table("matching_reevaluation_jobs")
    op.drop_constraint(
        "uq_matching_evaluation_user_id",
        "matching_evaluations",
        type_="unique",
    )
    op.drop_column("matching_evaluations", "freshness_rule_id")
