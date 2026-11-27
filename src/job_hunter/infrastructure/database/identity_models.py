"""SQLAlchemy records for external identities and opaque web sessions."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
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
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from job_hunter.infrastructure.database.models import Base


class ExternalIdentityBindingRecord(Base):
    __tablename__ = "identity_external_bindings"
    __table_args__ = (
        UniqueConstraint(
            "issuer",
            "subject",
            name="uq_identity_external_issuer_subject",
        ),
        UniqueConstraint(
            "identity_id",
            "user_id",
            name="uq_identity_external_owner",
        ),
        CheckConstraint("revision >= 0", name="ck_identity_external_revision"),
        CheckConstraint(
            "last_authenticated_at IS NULL OR last_authenticated_at >= created_at",
            name="ck_identity_external_authentication_time",
        ),
        CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name="ck_identity_external_revocation_time",
        ),
        CheckConstraint(
            "(revoked_at IS NULL) = (revoked_by IS NULL)",
            name="ck_identity_external_revocation_pair",
        ),
    )

    identity_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey(
            "profile_users.user_id",
            name="fk_identity_external_user",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    issuer: Mapped[str] = mapped_column(Text, nullable=False)
    subject: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by: Mapped[str] = mapped_column(String(256), nullable=False)
    last_authenticated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revoked_by: Mapped[str | None] = mapped_column(String(256), nullable=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)


class WebSessionRecord(Base):
    __tablename__ = "identity_web_sessions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["identity_id", "user_id"],
            [
                "identity_external_bindings.identity_id",
                "identity_external_bindings.user_id",
            ],
            name="fk_identity_web_session_owner",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "token_sha256",
            name="uq_identity_web_session_token_hash",
        ),
        CheckConstraint(
            "token_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_identity_web_session_token_hash",
        ),
        CheckConstraint(
            "csrf_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_identity_web_session_csrf_hash",
        ),
        CheckConstraint(
            "expires_at > created_at",
            name="ck_identity_web_session_expiration",
        ),
        CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name="ck_identity_web_session_revocation_time",
        ),
        CheckConstraint(
            "(revoked_at IS NULL) = (revoked_by IS NULL)",
            name="ck_identity_web_session_revocation_pair",
        ),
        Index(
            "ix_identity_web_session_active_expiration",
            "expires_at",
            postgresql_where=text("revoked_at IS NULL"),
        ),
        Index(
            "ix_identity_web_session_identity",
            "identity_id",
            "created_at",
        ),
    )

    session_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    identity_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    token_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    csrf_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revoked_by: Mapped[str | None] = mapped_column(String(256), nullable=True)


class OidcAuthorizationAttemptRecord(Base):
    __tablename__ = "identity_oidc_authorization_attempts"
    __table_args__ = (
        UniqueConstraint("state_sha256", name="uq_identity_oidc_attempt_state_hash"),
        CheckConstraint(
            "state_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_identity_oidc_attempt_state_hash",
        ),
        CheckConstraint(
            "expires_at > created_at",
            name="ck_identity_oidc_attempt_expiration",
        ),
        CheckConstraint(
            "consumed_at IS NULL OR consumed_at >= created_at",
            name="ck_identity_oidc_attempt_consumption_time",
        ),
        Index("ix_identity_oidc_attempt_expiration", "expires_at"),
    )

    attempt_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    issuer: Mapped[str] = mapped_column(Text, nullable=False)
    client_id: Mapped[str] = mapped_column(String(256), nullable=False)
    redirect_uri: Mapped[str] = mapped_column(Text, nullable=False)
    state_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    protected_secrets: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
