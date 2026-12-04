"""SQLAlchemy records for the canonical scoped job catalog."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from job_hunter.infrastructure.database.models import Base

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


class CatalogSourcePostingRecord(Base):
    __tablename__ = "catalog_source_postings"
    __table_args__ = (
        CheckConstraint(
            "duplicate_key IS NULL OR duplicate_key ~ '^[a-f0-9]{64}$'",
            name="ck_catalog_posting_duplicate_key",
        ),
        Index("ix_catalog_posting_duplicate_key", "scope_key", "duplicate_key"),
        UniqueConstraint(
            "scope_key",
            "source_id",
            "original_id",
            name="uq_catalog_posting_scoped_identity",
        ),
        UniqueConstraint(
            "source_posting_id",
            "scope_key",
            name="uq_catalog_posting_id_scope",
        ),
        CheckConstraint(_SCOPE_CHECK, name="ck_catalog_posting_scope"),
        CheckConstraint(
            "last_observed_at >= first_discovered_at",
            name="ck_catalog_posting_observation_order",
        ),
        CheckConstraint(
            """
            last_confirmed_open_at IS NULL
            OR (
                last_confirmed_open_at >= first_discovered_at
                AND last_confirmed_open_at <= last_observed_at
            )
            """,
            name="ck_catalog_posting_open_confirmation_order",
        ),
        ForeignKeyConstraint(
            ["source_posting_id", "current_observation_id"],
            [
                "catalog_source_posting_observations.source_posting_id",
                "catalog_source_posting_observations.observation_id",
            ],
            name="fk_catalog_posting_current_observation",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
    )

    source_posting_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    scope_key: Mapped[str] = mapped_column(String(64), nullable=False)
    visibility: Mapped[str] = mapped_column(String(16), nullable=False)
    owner_user_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey(
            "profile_users.user_id",
            name="fk_catalog_posting_owner",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    source_id: Mapped[str] = mapped_column(String(128), nullable=False)
    original_id: Mapped[str] = mapped_column(String(256), nullable=False)
    original_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    first_discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    last_observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    last_confirmed_open_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    availability: Mapped[str] = mapped_column(String(32), nullable=False)
    duplicate_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    current_observation_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )


class CatalogSourcePostingObservationRecord(Base):
    __tablename__ = "catalog_source_posting_observations"
    __table_args__ = (
        UniqueConstraint(
            "source_posting_id",
            "observation_id",
            name="uq_catalog_observation_posting_id",
        ),
        CheckConstraint(
            "payload_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_catalog_observation_payload_hash",
        ),
        CheckConstraint(
            "artifact_sha256 IS NULL OR artifact_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_catalog_observation_artifact_hash",
        ),
    )

    observation_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    source_posting_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey(
            "catalog_source_postings.source_posting_id",
            name="fk_catalog_observation_posting",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
        ),
        nullable=False,
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    original_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_reference: Mapped[str] = mapped_column(Text, nullable=False)
    payload_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ingestion_method: Mapped[str] = mapped_column(String(32), nullable=False)
    adapter_version: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class CatalogOpportunityRecord(Base):
    __tablename__ = "catalog_opportunities"
    __table_args__ = (
        UniqueConstraint(
            "opportunity_id",
            "scope_key",
            name="uq_catalog_opportunity_id_scope",
        ),
        CheckConstraint(_SCOPE_CHECK, name="ck_catalog_opportunity_scope"),
        CheckConstraint(
            "updated_at >= created_at",
            name="ck_catalog_opportunity_timestamp_order",
        ),
        Index(
            "ix_catalog_opportunity_scope_updated",
            "scope_key",
            "updated_at",
            "opportunity_id",
        ),
    )

    opportunity_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    scope_key: Mapped[str] = mapped_column(String(64), nullable=False)
    visibility: Mapped[str] = mapped_column(String(16), nullable=False)
    owner_user_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey(
            "profile_users.user_id",
            name="fk_catalog_opportunity_owner",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    deduplication_confidence: Mapped[str] = mapped_column(String(16), nullable=False)
    deduplication_reasons: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    human_review_required: Mapped[bool] = mapped_column(Boolean, nullable=False)


class CatalogOpportunityPostingRecord(Base):
    __tablename__ = "catalog_opportunity_postings"
    __table_args__ = (
        ForeignKeyConstraint(
            ["opportunity_id", "scope_key"],
            ["catalog_opportunities.opportunity_id", "catalog_opportunities.scope_key"],
            name="fk_catalog_membership_opportunity_scope",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["source_posting_id", "scope_key"],
            [
                "catalog_source_postings.source_posting_id",
                "catalog_source_postings.scope_key",
            ],
            name="fk_catalog_membership_posting_scope",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "source_posting_id",
            name="uq_catalog_membership_posting",
        ),
        UniqueConstraint(
            "opportunity_id",
            "source_posting_id",
            "scope_key",
            name="uq_catalog_membership_evidence_scope",
        ),
    )

    opportunity_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    source_posting_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    scope_key: Mapped[str] = mapped_column(String(64), nullable=False)
