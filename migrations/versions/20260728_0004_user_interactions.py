"""Create user opportunity decisions and manual applications.

Revision ID: 20260728_0004
Revises: 20260727_0003
Create Date: 2026-07-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260728_0004"
down_revision: str | Sequence[str] | None = "20260727_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ACCESS_SCOPE_CHECK = """
opportunity_scope_key = 'shared'
OR opportunity_scope_key = 'user:' || user_id::text
"""


def upgrade() -> None:
    op.create_table(
        "user_opportunity_states",
        sa.Column("state_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_scope_key", sa.String(length=64), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("last_change_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "revision >= 1",
            name="ck_user_opportunity_state_revision",
        ),
        sa.CheckConstraint(
            "updated_at >= created_at",
            name="ck_user_opportunity_state_timestamp_order",
        ),
        sa.CheckConstraint(
            _ACCESS_SCOPE_CHECK,
            name="ck_user_opportunity_state_access_scope",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["profile_users.user_id"],
            name="fk_user_opportunity_state_user",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["opportunity_id", "opportunity_scope_key"],
            ["catalog_opportunities.opportunity_id", "catalog_opportunities.scope_key"],
            name="fk_user_opportunity_state_opportunity_scope",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("state_id", name="pk_user_opportunity_states"),
        sa.UniqueConstraint(
            "user_id",
            "opportunity_id",
            name="uq_user_opportunity_state_identity",
        ),
        sa.UniqueConstraint(
            "state_id",
            "user_id",
            "opportunity_id",
            "opportunity_scope_key",
            name="uq_user_opportunity_state_context",
        ),
    )
    op.create_table(
        "user_opportunity_state_changes",
        sa.Column("change_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("change_request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("state_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_scope_key", sa.String(length=64), nullable=False),
        sa.Column("previous_decision", sa.String(length=32), nullable=True),
        sa.Column("new_decision", sa.String(length=32), nullable=False),
        sa.Column("resulting_revision", sa.Integer(), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor", sa.String(length=128), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "previous_decision IS NULL OR previous_decision <> new_decision",
            name="ck_user_opportunity_change_alters_decision",
        ),
        sa.CheckConstraint(
            "resulting_revision >= 1",
            name="ck_user_opportunity_change_revision",
        ),
        sa.CheckConstraint(
            _ACCESS_SCOPE_CHECK,
            name="ck_user_opportunity_change_access_scope",
        ),
        sa.ForeignKeyConstraint(
            ["state_id", "user_id", "opportunity_id", "opportunity_scope_key"],
            [
                "user_opportunity_states.state_id",
                "user_opportunity_states.user_id",
                "user_opportunity_states.opportunity_id",
                "user_opportunity_states.opportunity_scope_key",
            ],
            name="fk_user_opportunity_change_state_context",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "change_id",
            name="pk_user_opportunity_state_changes",
        ),
        sa.UniqueConstraint(
            "user_id",
            "change_request_id",
            name="uq_user_opportunity_change_request",
        ),
        sa.UniqueConstraint(
            "state_id",
            "change_id",
            "resulting_revision",
            name="uq_user_opportunity_change_state_revision",
        ),
    )
    op.create_foreign_key(
        "fk_user_opportunity_state_last_change",
        "user_opportunity_states",
        "user_opportunity_state_changes",
        ["state_id", "last_change_id", "revision"],
        ["state_id", "change_id", "resulting_revision"],
        deferrable=True,
        initially="DEFERRED",
    )
    op.create_table(
        "manual_applications",
        sa.Column("application_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "application_request_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_scope_key", sa.String(length=64), nullable=False),
        sa.Column("source_posting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor", sa.String(length=128), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "applied_at <= recorded_at",
            name="ck_manual_application_timestamp_order",
        ),
        sa.CheckConstraint(
            _ACCESS_SCOPE_CHECK,
            name="ck_manual_application_access_scope",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["profile_users.user_id"],
            name="fk_manual_application_user",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["opportunity_id", "opportunity_scope_key"],
            ["catalog_opportunities.opportunity_id", "catalog_opportunities.scope_key"],
            name="fk_manual_application_opportunity_scope",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["opportunity_id", "source_posting_id", "opportunity_scope_key"],
            [
                "catalog_opportunity_postings.opportunity_id",
                "catalog_opportunity_postings.source_posting_id",
                "catalog_opportunity_postings.scope_key",
            ],
            name="fk_manual_application_channel_membership",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("application_id", name="pk_manual_applications"),
        sa.UniqueConstraint(
            "user_id",
            "application_request_id",
            name="uq_manual_application_request",
        ),
        sa.UniqueConstraint(
            "user_id",
            "opportunity_id",
            "source_posting_id",
            name="uq_manual_application_channel",
        ),
    )
    op.create_index(
        "ix_catalog_opportunity_scope_updated",
        "catalog_opportunities",
        ["scope_key", "updated_at", "opportunity_id"],
    )
    op.create_index(
        "ix_user_opportunity_state_user_decision",
        "user_opportunity_states",
        ["user_id", "decision", "opportunity_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_user_opportunity_state_user_decision",
        table_name="user_opportunity_states",
    )
    op.drop_index(
        "ix_catalog_opportunity_scope_updated",
        table_name="catalog_opportunities",
    )
    op.drop_table("manual_applications")
    op.drop_constraint(
        "fk_user_opportunity_state_last_change",
        "user_opportunity_states",
        type_="foreignkey",
    )
    op.drop_table("user_opportunity_state_changes")
    op.drop_table("user_opportunity_states")
