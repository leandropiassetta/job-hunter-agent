"""Create the canonical scoped job catalog.

Revision ID: 20260726_0002
Revises: 20260726_0001
Create Date: 2026-07-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260726_0002"
down_revision: str | Sequence[str] | None = "20260726_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SCOPE_CHECK = """
(
    visibility = 'private'
    AND owner_user_id IS NOT NULL
    AND scope_key = 'user:' || owner_user_id::text
)
OR
(
    visibility = 'shared'
    AND owner_user_id IS NULL
    AND scope_key = 'shared'
)
"""


def upgrade() -> None:
    op.create_table(
        "catalog_source_postings",
        sa.Column(
            "source_posting_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("scope_key", sa.String(length=64), nullable=False),
        sa.Column("visibility", sa.String(length=16), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_id", sa.String(length=128), nullable=False),
        sa.Column("original_id", sa.String(length=256), nullable=False),
        sa.Column("original_url", sa.Text(), nullable=True),
        sa.Column("first_discovered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "last_confirmed_open_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column("availability", sa.String(length=32), nullable=False),
        sa.Column(
            "current_observation_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.CheckConstraint(_SCOPE_CHECK, name="ck_catalog_posting_scope"),
        sa.CheckConstraint(
            "last_observed_at >= first_discovered_at",
            name="ck_catalog_posting_observation_order",
        ),
        sa.CheckConstraint(
            """
            last_confirmed_open_at IS NULL
            OR (
                last_confirmed_open_at >= first_discovered_at
                AND last_confirmed_open_at <= last_observed_at
            )
            """,
            name="ck_catalog_posting_open_confirmation_order",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["profile_users.user_id"],
            name="fk_catalog_posting_owner",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "source_posting_id",
            name="pk_catalog_source_postings",
        ),
        sa.UniqueConstraint(
            "source_posting_id",
            "scope_key",
            name="uq_catalog_posting_id_scope",
        ),
        sa.UniqueConstraint(
            "scope_key",
            "source_id",
            "original_id",
            name="uq_catalog_posting_scoped_identity",
        ),
    )

    op.create_table(
        "catalog_source_posting_observations",
        sa.Column("observation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "source_posting_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("original_url", sa.Text(), nullable=True),
        sa.Column("source_reference", sa.Text(), nullable=False),
        sa.Column("payload_sha256", sa.String(length=64), nullable=False),
        sa.Column("artifact_sha256", sa.String(length=64), nullable=True),
        sa.Column("ingestion_method", sa.String(length=32), nullable=False),
        sa.Column("adapter_version", sa.String(length=64), nullable=False),
        sa.Column("schema_version", sa.String(length=32), nullable=False),
        sa.Column(
            "content",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.CheckConstraint(
            "payload_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_catalog_observation_payload_hash",
        ),
        sa.CheckConstraint(
            "artifact_sha256 IS NULL OR artifact_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_catalog_observation_artifact_hash",
        ),
        sa.ForeignKeyConstraint(
            ["source_posting_id"],
            ["catalog_source_postings.source_posting_id"],
            name="fk_catalog_observation_posting",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
        ),
        sa.PrimaryKeyConstraint(
            "observation_id",
            name="pk_catalog_source_posting_observations",
        ),
        sa.UniqueConstraint(
            "source_posting_id",
            "observation_id",
            name="uq_catalog_observation_posting_id",
        ),
    )

    op.create_foreign_key(
        "fk_catalog_posting_current_observation",
        "catalog_source_postings",
        "catalog_source_posting_observations",
        ["source_posting_id", "current_observation_id"],
        ["source_posting_id", "observation_id"],
        deferrable=True,
        initially="DEFERRED",
    )

    op.create_table(
        "catalog_opportunities",
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scope_key", sa.String(length=64), nullable=False),
        sa.Column("visibility", sa.String(length=16), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deduplication_confidence", sa.String(length=16), nullable=False),
        sa.Column(
            "deduplication_reasons",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("human_review_required", sa.Boolean(), nullable=False),
        sa.CheckConstraint(_SCOPE_CHECK, name="ck_catalog_opportunity_scope"),
        sa.CheckConstraint(
            "updated_at >= created_at",
            name="ck_catalog_opportunity_timestamp_order",
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["profile_users.user_id"],
            name="fk_catalog_opportunity_owner",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "opportunity_id",
            name="pk_catalog_opportunities",
        ),
        sa.UniqueConstraint(
            "opportunity_id",
            "scope_key",
            name="uq_catalog_opportunity_id_scope",
        ),
    )

    op.create_table(
        "catalog_opportunity_postings",
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "source_posting_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("scope_key", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(
            ["opportunity_id", "scope_key"],
            ["catalog_opportunities.opportunity_id", "catalog_opportunities.scope_key"],
            name="fk_catalog_membership_opportunity_scope",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_posting_id", "scope_key"],
            ["catalog_source_postings.source_posting_id", "catalog_source_postings.scope_key"],
            name="fk_catalog_membership_posting_scope",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "opportunity_id",
            "source_posting_id",
            name="pk_catalog_opportunity_postings",
        ),
        sa.UniqueConstraint(
            "source_posting_id",
            name="uq_catalog_membership_posting",
        ),
    )


def downgrade() -> None:
    op.drop_table("catalog_opportunity_postings")
    op.drop_table("catalog_opportunities")
    op.drop_constraint(
        "fk_catalog_posting_current_observation",
        "catalog_source_postings",
        type_="foreignkey",
    )
    op.drop_table("catalog_source_posting_observations")
    op.drop_table("catalog_source_postings")
