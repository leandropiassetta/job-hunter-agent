"""Persist source synchronization jobs, attempts, state and recreatable cache.

Revision ID: 20260728_0005
Revises: 20260728_0004
Create Date: 2026-07-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260728_0005"
down_revision: str | None = "20260728_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "source_sync_states",
        sa.Column("source_id", sa.String(length=100), nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_remote_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_cache_hit_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_data_change_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_allowed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cursor", sa.Text(), nullable=True),
        sa.Column("etag", sa.Text(), nullable=True),
        sa.Column("last_modified", sa.Text(), nullable=True),
        sa.Column("consecutive_failures", sa.Integer(), nullable=False),
        sa.Column("last_error_code", sa.String(length=100), nullable=True),
        sa.Column("last_job_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.CheckConstraint(
            "consecutive_failures >= 0",
            name="ck_source_sync_state_failure_count",
        ),
        sa.PrimaryKeyConstraint("source_id"),
    )
    op.create_table(
        "source_sync_jobs",
        sa.Column("job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=64), nullable=False),
        sa.Column("source_id", sa.String(length=100), nullable=False),
        sa.Column("source_config_sha256", sa.String(length=64), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("poll_interval_seconds", sa.Integer(), nullable=False),
        sa.Column("base_backoff_seconds", sa.Integer(), nullable=False),
        sa.Column("max_backoff_seconds", sa.Integer(), nullable=False),
        sa.Column("jitter_seconds", sa.Integer(), nullable=False),
        sa.Column("lease_seconds", sa.Integer(), nullable=False),
        sa.Column("lease_owner", sa.String(length=200), nullable=True),
        sa.Column("leased_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("active_attempt_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_code", sa.String(length=100), nullable=True),
        sa.CheckConstraint(
            "idempotency_key ~ '^[a-f0-9]{64}$'",
            name="ck_source_sync_job_idempotency_hash",
        ),
        sa.CheckConstraint(
            "source_config_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_source_sync_job_config_hash",
        ),
        sa.CheckConstraint(
            "attempt_count >= 0 AND attempt_count <= max_attempts",
            name="ck_source_sync_job_attempt_count",
        ),
        sa.CheckConstraint(
            "max_attempts >= 1 AND max_attempts <= 10",
            name="ck_source_sync_job_max_attempts",
        ),
        sa.CheckConstraint(
            "updated_at >= created_at AND available_at >= scheduled_for",
            name="ck_source_sync_job_timestamp_order",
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
            name="ck_source_sync_job_lease_state",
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
            name="ck_source_sync_job_terminal_state",
        ),
        sa.PrimaryKeyConstraint("job_id"),
        sa.UniqueConstraint(
            "idempotency_key",
            name="uq_source_sync_job_idempotency",
        ),
    )
    op.create_index(
        "ix_source_sync_job_available",
        "source_sync_jobs",
        ["source_id", "status", "available_at", "created_at"],
    )
    op.create_index(
        "ix_source_sync_job_expired_lease",
        "source_sync_jobs",
        ["source_id", "leased_until"],
        postgresql_where=sa.text("status = 'running'"),
    )
    op.create_index(
        "uq_source_sync_job_active_source",
        "source_sync_jobs",
        ["source_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('pending', 'running', 'retry_scheduled')"),
    )
    op.create_table(
        "source_sync_attempts",
        sa.Column("attempt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", sa.String(length=100), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.String(length=200), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("remote_requested", sa.Boolean(), nullable=False),
        sa.Column("remote_succeeded", sa.Boolean(), nullable=False),
        sa.Column("served_from_cache", sa.Boolean(), nullable=False),
        sa.Column("data_changed", sa.Boolean(), nullable=False),
        sa.Column("response_sha256", sa.String(length=64), nullable=True),
        sa.Column("created_count", sa.Integer(), nullable=False),
        sa.Column("updated_count", sa.Integer(), nullable=False),
        sa.Column("unchanged_count", sa.Integer(), nullable=False),
        sa.Column("error_count", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(length=100), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.CheckConstraint(
            "attempt_number >= 1 AND attempt_number <= 10",
            name="ck_source_sync_attempt_number",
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
            name="ck_source_sync_attempt_result",
        ),
        sa.CheckConstraint(
            "NOT (served_from_cache AND remote_requested)",
            name="ck_source_sync_attempt_cache_origin",
        ),
        sa.CheckConstraint(
            "NOT remote_succeeded OR remote_requested",
            name="ck_source_sync_attempt_remote_origin",
        ),
        sa.CheckConstraint(
            """
            created_count >= 0
            AND updated_count >= 0
            AND unchanged_count >= 0
            AND error_count >= 0
            """,
            name="ck_source_sync_attempt_counts",
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["source_sync_jobs.job_id"],
            name="fk_source_sync_attempt_job",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
        ),
        sa.PrimaryKeyConstraint("attempt_id"),
        sa.UniqueConstraint(
            "job_id",
            "attempt_id",
            name="uq_source_sync_attempt_job_id",
        ),
        sa.UniqueConstraint(
            "job_id",
            "attempt_number",
            name="uq_source_sync_attempt_number",
        ),
    )
    op.create_index(
        "ix_source_sync_attempt_job",
        "source_sync_attempts",
        ["job_id", "attempt_number"],
    )
    op.create_foreign_key(
        "fk_source_sync_job_active_attempt",
        "source_sync_jobs",
        "source_sync_attempts",
        ["job_id", "active_attempt_id"],
        ["job_id", "attempt_id"],
        deferrable=True,
        initially="DEFERRED",
    )
    op.create_foreign_key(
        "fk_source_sync_state_last_job",
        "source_sync_states",
        "source_sync_jobs",
        ["last_job_id"],
        ["job_id"],
        ondelete="RESTRICT",
    )
    op.create_table(
        "public_source_batch_cache",
        sa.Column("cache_key", sa.String(length=64), nullable=False),
        sa.Column("source_id", sa.String(length=100), nullable=False),
        sa.Column("stored_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("batch", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.CheckConstraint(
            "cache_key ~ '^[a-f0-9]{64}$'",
            name="ck_public_source_cache_key",
        ),
        sa.CheckConstraint(
            "expires_at >= stored_at",
            name="ck_public_source_cache_expiration",
        ),
        sa.PrimaryKeyConstraint("cache_key"),
    )
    op.create_index(
        "ix_public_source_cache_expiration",
        "public_source_batch_cache",
        ["expires_at", "cache_key"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_public_source_cache_expiration",
        table_name="public_source_batch_cache",
    )
    op.drop_table("public_source_batch_cache")
    op.drop_constraint(
        "fk_source_sync_state_last_job",
        "source_sync_states",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_source_sync_job_active_attempt",
        "source_sync_jobs",
        type_="foreignkey",
    )
    op.drop_index("ix_source_sync_attempt_job", table_name="source_sync_attempts")
    op.drop_table("source_sync_attempts")
    op.drop_index(
        "uq_source_sync_job_active_source",
        table_name="source_sync_jobs",
    )
    op.drop_index("ix_source_sync_job_expired_lease", table_name="source_sync_jobs")
    op.drop_index("ix_source_sync_job_available", table_name="source_sync_jobs")
    op.drop_table("source_sync_jobs")
    op.drop_table("source_sync_states")
