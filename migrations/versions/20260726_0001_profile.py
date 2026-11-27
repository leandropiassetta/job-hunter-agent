"""Create the transactional Profile schema.

Revision ID: 20260726_0001
Revises:
Create Date: 2026-07-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260726_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "profile_users",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column(
            "active_resume_version_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "active_preference_version_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.CheckConstraint("revision >= 0", name="ck_profile_users_revision"),
        sa.CheckConstraint(
            "updated_at >= created_at",
            name="ck_profile_users_timestamp_order",
        ),
        sa.PrimaryKeyConstraint("user_id", name="pk_profile_users"),
    )

    op.create_table(
        "profile_resume_versions",
        sa.Column(
            "resume_version_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Text(), nullable=False),
        sa.Column("source_kind", sa.String(length=32), nullable=False),
        sa.Column("source_reference", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("artifact_sha256", sa.String(length=64), nullable=True),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.CheckConstraint(
            "version_number >= 1",
            name="ck_profile_resume_version_number",
        ),
        sa.CheckConstraint(
            "schema_version >= 1",
            name="ck_profile_resume_schema_version",
        ),
        sa.CheckConstraint(
            "content_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_profile_resume_content_hash",
        ),
        sa.CheckConstraint(
            "artifact_sha256 IS NULL OR artifact_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_profile_resume_artifact_hash",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["profile_users.user_id"],
            name="fk_profile_resume_user",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "resume_version_id",
            name="pk_profile_resume_versions",
        ),
        sa.UniqueConstraint(
            "user_id",
            "resume_version_id",
            name="uq_profile_resume_owner_id",
        ),
        sa.UniqueConstraint(
            "user_id",
            "version_number",
            name="uq_profile_resume_user_version",
        ),
    )

    op.create_table(
        "profile_preference_versions",
        sa.Column(
            "preference_version_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Text(), nullable=False),
        sa.Column("source_kind", sa.String(length=32), nullable=False),
        sa.Column("source_reference", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("artifact_sha256", sa.String(length=64), nullable=True),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.CheckConstraint(
            "version_number >= 1",
            name="ck_profile_preference_version_number",
        ),
        sa.CheckConstraint(
            "schema_version >= 1",
            name="ck_profile_preference_schema_version",
        ),
        sa.CheckConstraint(
            "content_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_profile_preference_content_hash",
        ),
        sa.CheckConstraint(
            "artifact_sha256 IS NULL OR artifact_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_profile_preference_artifact_hash",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["profile_users.user_id"],
            name="fk_profile_preference_user",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "preference_version_id",
            name="pk_profile_preference_versions",
        ),
        sa.UniqueConstraint(
            "user_id",
            "preference_version_id",
            name="uq_profile_preference_owner_id",
        ),
        sa.UniqueConstraint(
            "user_id",
            "version_number",
            name="uq_profile_preference_user_version",
        ),
    )

    op.create_foreign_key(
        "fk_profile_users_active_resume_owner",
        "profile_users",
        "profile_resume_versions",
        ["user_id", "active_resume_version_id"],
        ["user_id", "resume_version_id"],
        deferrable=True,
        initially="DEFERRED",
    )
    op.create_foreign_key(
        "fk_profile_users_active_preference_owner",
        "profile_users",
        "profile_preference_versions",
        ["user_id", "active_preference_version_id"],
        ["user_id", "preference_version_id"],
        deferrable=True,
        initially="DEFERRED",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_profile_users_active_preference_owner",
        "profile_users",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_profile_users_active_resume_owner",
        "profile_users",
        type_="foreignkey",
    )
    op.drop_table("profile_preference_versions")
    op.drop_table("profile_resume_versions")
    op.drop_table("profile_users")
