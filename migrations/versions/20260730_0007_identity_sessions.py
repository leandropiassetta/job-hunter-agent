"""Persist OIDC identity bindings and opaque web sessions.

Revision ID: 20260730_0007
Revises: 20260728_0006
Create Date: 2026-07-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260730_0007"
down_revision: str | None = "20260728_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "identity_external_bindings",
        sa.Column("identity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("issuer", sa.Text(), nullable=False),
        sa.Column("subject", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(length=256), nullable=False),
        sa.Column("last_authenticated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by", sa.String(length=256), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "revision >= 0",
            name="ck_identity_external_revision",
        ),
        sa.CheckConstraint(
            "last_authenticated_at IS NULL OR last_authenticated_at >= created_at",
            name="ck_identity_external_authentication_time",
        ),
        sa.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name="ck_identity_external_revocation_time",
        ),
        sa.CheckConstraint(
            "(revoked_at IS NULL) = (revoked_by IS NULL)",
            name="ck_identity_external_revocation_pair",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["profile_users.user_id"],
            name="fk_identity_external_user",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("identity_id"),
        sa.UniqueConstraint(
            "issuer",
            "subject",
            name="uq_identity_external_issuer_subject",
        ),
        sa.UniqueConstraint(
            "identity_id",
            "user_id",
            name="uq_identity_external_owner",
        ),
    )
    op.create_table(
        "identity_web_sessions",
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("identity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_sha256", sa.String(length=64), nullable=False),
        sa.Column("csrf_sha256", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by", sa.String(length=256), nullable=True),
        sa.CheckConstraint(
            "token_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_identity_web_session_token_hash",
        ),
        sa.CheckConstraint(
            "csrf_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_identity_web_session_csrf_hash",
        ),
        sa.CheckConstraint(
            "expires_at > created_at",
            name="ck_identity_web_session_expiration",
        ),
        sa.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name="ck_identity_web_session_revocation_time",
        ),
        sa.CheckConstraint(
            "(revoked_at IS NULL) = (revoked_by IS NULL)",
            name="ck_identity_web_session_revocation_pair",
        ),
        sa.ForeignKeyConstraint(
            ["identity_id", "user_id"],
            [
                "identity_external_bindings.identity_id",
                "identity_external_bindings.user_id",
            ],
            name="fk_identity_web_session_owner",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("session_id"),
        sa.UniqueConstraint(
            "token_sha256",
            name="uq_identity_web_session_token_hash",
        ),
    )
    op.create_index(
        "ix_identity_web_session_active_expiration",
        "identity_web_sessions",
        ["expires_at"],
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.create_index(
        "ix_identity_web_session_identity",
        "identity_web_sessions",
        ["identity_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_identity_web_session_identity",
        table_name="identity_web_sessions",
    )
    op.drop_index(
        "ix_identity_web_session_active_expiration",
        table_name="identity_web_sessions",
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.drop_table("identity_web_sessions")
    op.drop_table("identity_external_bindings")
