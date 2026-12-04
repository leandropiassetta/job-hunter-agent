"""SQLAlchemy records for tenant-owned, reproducible matching results."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from job_hunter.infrastructure.database.models import Base


class MatchingScoringPolicyVersionRecord(Base):
    __tablename__ = "matching_scoring_policy_versions"
    __table_args__ = (
        UniqueConstraint(
            "policy_id",
            "revision",
            name="uq_matching_policy_revision",
        ),
        CheckConstraint("revision >= 1", name="ck_matching_policy_revision"),
        CheckConstraint("schema_version >= 1", name="ck_matching_policy_schema_version"),
        CheckConstraint(
            "rules_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_matching_policy_rules_hash",
        ),
    )

    scoring_policy_version_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    policy_id: Mapped[str] = mapped_column(String(128), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    canonical_rules_json: Mapped[str] = mapped_column(Text, nullable=False)
    rules_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MatchingUserJobMatchRecord(Base):
    __tablename__ = "matching_user_job_matches"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "opportunity_id",
            name="uq_matching_user_opportunity",
        ),
        UniqueConstraint(
            "match_id",
            "user_id",
            "opportunity_id",
            "opportunity_scope_key",
            name="uq_matching_match_context",
        ),
        CheckConstraint(
            """
            opportunity_scope_key = 'shared'
            OR opportunity_scope_key = 'user:' || user_id::text
            """,
            name="ck_matching_match_access_scope",
        ),
        CheckConstraint(
            "updated_at >= created_at",
            name="ck_matching_match_timestamp_order",
        ),
        ForeignKeyConstraint(
            ["opportunity_id", "opportunity_scope_key"],
            ["catalog_opportunities.opportunity_id", "catalog_opportunities.scope_key"],
            name="fk_matching_match_opportunity_scope",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["match_id", "current_evaluation_id"],
            ["matching_evaluations.match_id", "matching_evaluations.evaluation_id"],
            name="fk_matching_match_current_evaluation",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
    )

    match_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey(
            "profile_users.user_id",
            name="fk_matching_match_user",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    opportunity_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    opportunity_scope_key: Mapped[str] = mapped_column(String(64), nullable=False)
    analysis_status: Mapped[str] = mapped_column(String(32), nullable=False)
    recommendation: Mapped[str] = mapped_column(String(32), nullable=False)
    current_evaluation_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MatchingEvaluationRecord(Base):
    __tablename__ = "matching_evaluations"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "evaluation_request_id",
            name="uq_matching_evaluation_request",
        ),
        UniqueConstraint(
            "match_id",
            "evaluation_id",
            name="uq_matching_evaluation_match_id",
        ),
        UniqueConstraint(
            "user_id",
            "evaluation_id",
            name="uq_matching_evaluation_user_id",
        ),
        UniqueConstraint(
            "evaluation_id",
            "opportunity_id",
            "opportunity_scope_key",
            name="uq_matching_evaluation_opportunity_scope",
        ),
        CheckConstraint(
            "input_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_matching_evaluation_input_hash",
        ),
        CheckConstraint(
            "overall_score >= 0 AND overall_score <= 100",
            name="ck_matching_evaluation_overall_score",
        ),
        CheckConstraint(
            """
            interview_potential_heuristic >= 0
            AND interview_potential_heuristic <= 100
            """,
            name="ck_matching_evaluation_interview_heuristic",
        ),
        ForeignKeyConstraint(
            ["match_id", "user_id", "opportunity_id", "opportunity_scope_key"],
            [
                "matching_user_job_matches.match_id",
                "matching_user_job_matches.user_id",
                "matching_user_job_matches.opportunity_id",
                "matching_user_job_matches.opportunity_scope_key",
            ],
            name="fk_matching_evaluation_match_context",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["user_id", "resume_version_id"],
            ["profile_resume_versions.user_id", "profile_resume_versions.resume_version_id"],
            name="fk_matching_evaluation_resume_owner",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["user_id", "preference_version_id"],
            [
                "profile_preference_versions.user_id",
                "profile_preference_versions.preference_version_id",
            ],
            name="fk_matching_evaluation_preference_owner",
            ondelete="RESTRICT",
        ),
    )

    evaluation_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    evaluation_request_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    match_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    user_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    opportunity_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    opportunity_scope_key: Mapped[str] = mapped_column(String(64), nullable=False)
    resume_version_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    preference_version_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    scoring_policy_version_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey(
            "matching_scoring_policy_versions.scoring_policy_version_id",
            name="fk_matching_evaluation_policy",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    algorithm_version: Mapped[str] = mapped_column(String(128), nullable=False)
    freshness_rule_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reference_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    input_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    score_components: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    interview_potential_heuristic: Mapped[float | None] = mapped_column(Float, nullable=True)
    priority: Mapped[str] = mapped_column(String(32), nullable=False)
    recommendation: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    score_reasons: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    strengths: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    transferable_skills: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    gaps: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    risks: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    critical_questions: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), nullable=False)
    confidence_reasons: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    human_review_required: Mapped[bool] = mapped_column(Boolean, nullable=False)
    review_reasons: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    recommended_despite_stack_difference: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )


class MatchingEvaluationEvidenceRecord(Base):
    __tablename__ = "matching_evaluation_evidence"
    __table_args__ = (
        CheckConstraint(
            "payload_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_matching_evidence_payload_hash",
        ),
        ForeignKeyConstraint(
            ["evaluation_id", "opportunity_id", "opportunity_scope_key"],
            [
                "matching_evaluations.evaluation_id",
                "matching_evaluations.opportunity_id",
                "matching_evaluations.opportunity_scope_key",
            ],
            name="fk_matching_evidence_evaluation_context",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["opportunity_id", "source_posting_id", "opportunity_scope_key"],
            [
                "catalog_opportunity_postings.opportunity_id",
                "catalog_opportunity_postings.source_posting_id",
                "catalog_opportunity_postings.scope_key",
            ],
            name="fk_matching_evidence_opportunity_membership",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["source_posting_id", "source_posting_observation_id"],
            [
                "catalog_source_posting_observations.source_posting_id",
                "catalog_source_posting_observations.observation_id",
            ],
            name="fk_matching_evidence_observation_posting",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "evaluation_id",
            "source_posting_observation_id",
            name="uq_matching_evidence_observation",
        ),
    )

    evaluation_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    source_posting_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
    )
    source_posting_observation_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    opportunity_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    opportunity_scope_key: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
