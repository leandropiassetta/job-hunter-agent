"""Persist single-use OIDC authorization attempts.

Revision ID: 20260922_0008
Revises: 20260730_0007
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260922_0008"
down_revision: str | None = "20260730_0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "identity_oidc_authorization_attempts",
        sa.Column("attempt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("issuer", sa.Text(), nullable=False),
        sa.Column("client_id", sa.String(length=256), nullable=False),
        sa.Column("redirect_uri", sa.Text(), nullable=False),
        sa.Column("state_sha256", sa.String(length=64), nullable=False),
        sa.Column("protected_secrets", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "consumed_at IS NULL OR consumed_at >= created_at",
            name="ck_identity_oidc_attempt_consumption_time",
        ),
        sa.CheckConstraint(
            "expires_at > created_at",
            name="ck_identity_oidc_attempt_expiration",
        ),
        sa.CheckConstraint(
            "state_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_identity_oidc_attempt_state_hash",
        ),
        sa.PrimaryKeyConstraint("attempt_id", name="pk_identity_oidc_authorization_attempts"),
        sa.UniqueConstraint(
            "state_sha256",
            name="uq_identity_oidc_attempt_state_hash",
        ),
    )
    op.create_index(
        "ix_identity_oidc_attempt_expiration",
        "identity_oidc_authorization_attempts",
        ["expires_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_identity_oidc_attempt_expiration",
        table_name="identity_oidc_authorization_attempts",
    )
    op.drop_table("identity_oidc_authorization_attempts")
