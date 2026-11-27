"""SQLAlchemy records for the canonical Profile persistence envelope."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ProfileUserRecord(Base):
    __tablename__ = "profile_users"
    __table_args__ = (
        CheckConstraint("revision >= 0", name="ck_profile_users_revision"),
        CheckConstraint(
            "updated_at >= created_at",
            name="ck_profile_users_timestamp_order",
        ),
        ForeignKeyConstraint(
            ["user_id", "active_resume_version_id"],
            ["profile_resume_versions.user_id", "profile_resume_versions.resume_version_id"],
            name="fk_profile_users_active_resume_owner",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["user_id", "active_preference_version_id"],
            [
                "profile_preference_versions.user_id",
                "profile_preference_versions.preference_version_id",
            ],
            name="fk_profile_users_active_preference_owner",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active_resume_version_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )
    active_preference_version_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )


class ResumeVersionRecord(Base):
    __tablename__ = "profile_resume_versions"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "version_number",
            name="uq_profile_resume_user_version",
        ),
        UniqueConstraint(
            "user_id",
            "resume_version_id",
            name="uq_profile_resume_owner_id",
        ),
        CheckConstraint("version_number >= 1", name="ck_profile_resume_version_number"),
        CheckConstraint("schema_version >= 1", name="ck_profile_resume_schema_version"),
        CheckConstraint(
            "content_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_profile_resume_content_hash",
        ),
        CheckConstraint(
            "artifact_sha256 IS NULL OR artifact_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_profile_resume_artifact_hash",
        ),
    )

    resume_version_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey(
            "profile_users.user_id",
            name="fk_profile_resume_user",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by: Mapped[str] = mapped_column(Text, nullable=False)
    source_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    source_reference: Mapped[str] = mapped_column(Text, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class PreferenceVersionRecord(Base):
    __tablename__ = "profile_preference_versions"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "version_number",
            name="uq_profile_preference_user_version",
        ),
        UniqueConstraint(
            "user_id",
            "preference_version_id",
            name="uq_profile_preference_owner_id",
        ),
        CheckConstraint(
            "version_number >= 1",
            name="ck_profile_preference_version_number",
        ),
        CheckConstraint(
            "schema_version >= 1",
            name="ck_profile_preference_schema_version",
        ),
        CheckConstraint(
            "content_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_profile_preference_content_hash",
        ),
        CheckConstraint(
            "artifact_sha256 IS NULL OR artifact_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_profile_preference_artifact_hash",
        ),
    )

    preference_version_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey(
            "profile_users.user_id",
            name="fk_profile_preference_user",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by: Mapped[str] = mapped_column(Text, nullable=False)
    source_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    source_reference: Mapped[str] = mapped_column(Text, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
