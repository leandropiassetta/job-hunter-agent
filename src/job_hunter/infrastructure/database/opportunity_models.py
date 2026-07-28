"""SQLAlchemy records for user decisions and manual application receipts."""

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
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from job_hunter.infrastructure.database.models import Base

_ACCESS_SCOPE_CHECK = """
opportunity_scope_key = 'shared'
OR opportunity_scope_key = 'user:' || user_id::text
"""


class UserOpportunityStateRecord(Base):
    __tablename__ = "user_opportunity_states"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "opportunity_id",
            name="uq_user_opportunity_state_identity",
        ),
        UniqueConstraint(
            "state_id",
            "user_id",
            "opportunity_id",
            "opportunity_scope_key",
            name="uq_user_opportunity_state_context",
        ),
        CheckConstraint("revision >= 1", name="ck_user_opportunity_state_revision"),
        CheckConstraint(
            "updated_at >= created_at",
            name="ck_user_opportunity_state_timestamp_order",
        ),
        CheckConstraint(
            _ACCESS_SCOPE_CHECK,
            name="ck_user_opportunity_state_access_scope",
        ),
        ForeignKeyConstraint(
            ["opportunity_id", "opportunity_scope_key"],
            ["catalog_opportunities.opportunity_id", "catalog_opportunities.scope_key"],
            name="fk_user_opportunity_state_opportunity_scope",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["state_id", "last_change_id", "revision"],
            [
                "user_opportunity_state_changes.state_id",
                "user_opportunity_state_changes.change_id",
                "user_opportunity_state_changes.resulting_revision",
            ],
            name="fk_user_opportunity_state_last_change",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        Index(
            "ix_user_opportunity_state_user_decision",
            "user_id",
            "decision",
            "opportunity_id",
        ),
    )

    state_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey(
            "profile_users.user_id",
            name="fk_user_opportunity_state_user",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    opportunity_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    opportunity_scope_key: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    last_change_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class UserOpportunityStateChangeRecord(Base):
    __tablename__ = "user_opportunity_state_changes"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "change_request_id",
            name="uq_user_opportunity_change_request",
        ),
        UniqueConstraint(
            "state_id",
            "change_id",
            "resulting_revision",
            name="uq_user_opportunity_change_state_revision",
        ),
        CheckConstraint(
            "previous_decision IS NULL OR previous_decision <> new_decision",
            name="ck_user_opportunity_change_alters_decision",
        ),
        CheckConstraint(
            "resulting_revision >= 1",
            name="ck_user_opportunity_change_revision",
        ),
        CheckConstraint(
            _ACCESS_SCOPE_CHECK,
            name="ck_user_opportunity_change_access_scope",
        ),
        ForeignKeyConstraint(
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
    )

    change_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    change_request_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    state_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    user_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    opportunity_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    opportunity_scope_key: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_decision: Mapped[str] = mapped_column(String(32), nullable=False)
    resulting_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class ManualApplicationRecord(Base):
    __tablename__ = "manual_applications"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "application_request_id",
            name="uq_manual_application_request",
        ),
        UniqueConstraint(
            "user_id",
            "opportunity_id",
            "source_posting_id",
            name="uq_manual_application_channel",
        ),
        CheckConstraint(
            "applied_at <= recorded_at",
            name="ck_manual_application_timestamp_order",
        ),
        CheckConstraint(
            _ACCESS_SCOPE_CHECK,
            name="ck_manual_application_access_scope",
        ),
        ForeignKeyConstraint(
            ["opportunity_id", "opportunity_scope_key"],
            ["catalog_opportunities.opportunity_id", "catalog_opportunities.scope_key"],
            name="fk_manual_application_opportunity_scope",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["opportunity_id", "source_posting_id", "opportunity_scope_key"],
            [
                "catalog_opportunity_postings.opportunity_id",
                "catalog_opportunity_postings.source_posting_id",
                "catalog_opportunity_postings.scope_key",
            ],
            name="fk_manual_application_channel_membership",
            ondelete="RESTRICT",
        ),
    )

    application_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    application_request_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey(
            "profile_users.user_id",
            name="fk_manual_application_user",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    opportunity_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    opportunity_scope_key: Mapped[str] = mapped_column(String(64), nullable=False)
    source_posting_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
