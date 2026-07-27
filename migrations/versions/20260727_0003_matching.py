"""Create reproducible transactional Matching state.

Revision ID: 20260727_0003
Revises: 20260726_0002
Create Date: 2026-07-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260727_0003"
down_revision: str | Sequence[str] | None = "20260726_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_catalog_membership_evidence_scope",
        "catalog_opportunity_postings",
        ["opportunity_id", "source_posting_id", "scope_key"],
    )
    op.create_table(
        "matching_scoring_policy_versions",
        sa.Column("scoring_policy_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("policy_id", sa.String(length=128), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("canonical_rules_json", sa.Text(), nullable=False),
        sa.Column("rules_sha256", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("revision >= 1", name="ck_matching_policy_revision"),
        sa.CheckConstraint("schema_version >= 1", name="ck_matching_policy_schema_version"),
        sa.CheckConstraint(
            "rules_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_matching_policy_rules_hash",
        ),
        sa.PrimaryKeyConstraint(
            "scoring_policy_version_id",
            name="pk_matching_scoring_policy_versions",
        ),
        sa.UniqueConstraint("policy_id", "revision", name="uq_matching_policy_revision"),
    )
    op.create_table(
        "matching_user_job_matches",
        sa.Column("match_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_scope_key", sa.String(length=64), nullable=False),
        sa.Column("analysis_status", sa.String(length=32), nullable=False),
        sa.Column("recommendation", sa.String(length=32), nullable=False),
        sa.Column("current_evaluation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            """
            opportunity_scope_key = 'shared'
            OR opportunity_scope_key = 'user:' || user_id::text
            """,
            name="ck_matching_match_access_scope",
        ),
        sa.CheckConstraint(
            "updated_at >= created_at",
            name="ck_matching_match_timestamp_order",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["profile_users.user_id"],
            name="fk_matching_match_user",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["opportunity_id", "opportunity_scope_key"],
            ["catalog_opportunities.opportunity_id", "catalog_opportunities.scope_key"],
            name="fk_matching_match_opportunity_scope",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("match_id", name="pk_matching_user_job_matches"),
        sa.UniqueConstraint(
            "user_id",
            "opportunity_id",
            name="uq_matching_user_opportunity",
        ),
        sa.UniqueConstraint(
            "match_id",
            "user_id",
            "opportunity_id",
            "opportunity_scope_key",
            name="uq_matching_match_context",
        ),
    )
    op.create_table(
        "matching_evaluations",
        sa.Column("evaluation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evaluation_request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("match_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_scope_key", sa.String(length=64), nullable=False),
        sa.Column("resume_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("preference_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "scoring_policy_version_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("algorithm_version", sa.String(length=128), nullable=False),
        sa.Column("reference_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("input_sha256", sa.String(length=64), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("score_components", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("interview_potential_heuristic", sa.Float(), nullable=False),
        sa.Column("priority", sa.String(length=32), nullable=False),
        sa.Column("recommendation", sa.String(length=32), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("score_reasons", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("strengths", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "transferable_skills",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("gaps", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("risks", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "critical_questions",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("confidence", sa.String(length=16), nullable=False),
        sa.Column(
            "confidence_reasons",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("human_review_required", sa.Boolean(), nullable=False),
        sa.Column(
            "review_reasons",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "recommended_despite_stack_difference",
            sa.Boolean(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "input_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_matching_evaluation_input_hash",
        ),
        sa.CheckConstraint(
            "overall_score >= 0 AND overall_score <= 100",
            name="ck_matching_evaluation_overall_score",
        ),
        sa.CheckConstraint(
            """
            interview_potential_heuristic >= 0
            AND interview_potential_heuristic <= 100
            """,
            name="ck_matching_evaluation_interview_heuristic",
        ),
        sa.ForeignKeyConstraint(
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
        sa.ForeignKeyConstraint(
            ["user_id", "resume_version_id"],
            ["profile_resume_versions.user_id", "profile_resume_versions.resume_version_id"],
            name="fk_matching_evaluation_resume_owner",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id", "preference_version_id"],
            [
                "profile_preference_versions.user_id",
                "profile_preference_versions.preference_version_id",
            ],
            name="fk_matching_evaluation_preference_owner",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["scoring_policy_version_id"],
            ["matching_scoring_policy_versions.scoring_policy_version_id"],
            name="fk_matching_evaluation_policy",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("evaluation_id", name="pk_matching_evaluations"),
        sa.UniqueConstraint(
            "user_id",
            "evaluation_request_id",
            name="uq_matching_evaluation_request",
        ),
        sa.UniqueConstraint(
            "match_id",
            "evaluation_id",
            name="uq_matching_evaluation_match_id",
        ),
        sa.UniqueConstraint(
            "evaluation_id",
            "opportunity_id",
            "opportunity_scope_key",
            name="uq_matching_evaluation_opportunity_scope",
        ),
    )
    op.create_foreign_key(
        "fk_matching_match_current_evaluation",
        "matching_user_job_matches",
        "matching_evaluations",
        ["match_id", "current_evaluation_id"],
        ["match_id", "evaluation_id"],
        deferrable=True,
        initially="DEFERRED",
    )
    op.create_table(
        "matching_evaluation_evidence",
        sa.Column("evaluation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_posting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "source_posting_observation_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_scope_key", sa.String(length=64), nullable=False),
        sa.Column("payload_sha256", sa.String(length=64), nullable=False),
        sa.CheckConstraint(
            "payload_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_matching_evidence_payload_hash",
        ),
        sa.ForeignKeyConstraint(
            ["evaluation_id", "opportunity_id", "opportunity_scope_key"],
            [
                "matching_evaluations.evaluation_id",
                "matching_evaluations.opportunity_id",
                "matching_evaluations.opportunity_scope_key",
            ],
            name="fk_matching_evidence_evaluation_context",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["opportunity_id", "source_posting_id", "opportunity_scope_key"],
            [
                "catalog_opportunity_postings.opportunity_id",
                "catalog_opportunity_postings.source_posting_id",
                "catalog_opportunity_postings.scope_key",
            ],
            name="fk_matching_evidence_opportunity_membership",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_posting_id", "source_posting_observation_id"],
            [
                "catalog_source_posting_observations.source_posting_id",
                "catalog_source_posting_observations.observation_id",
            ],
            name="fk_matching_evidence_observation_posting",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "evaluation_id",
            "source_posting_id",
            name="pk_matching_evaluation_evidence",
        ),
        sa.UniqueConstraint(
            "evaluation_id",
            "source_posting_observation_id",
            name="uq_matching_evidence_observation",
        ),
    )


def downgrade() -> None:
    op.drop_table("matching_evaluation_evidence")
    op.drop_constraint(
        "fk_matching_match_current_evaluation",
        "matching_user_job_matches",
        type_="foreignkey",
    )
    op.drop_table("matching_evaluations")
    op.drop_table("matching_user_job_matches")
    op.drop_table("matching_scoring_policy_versions")
    op.drop_constraint(
        "uq_catalog_membership_evidence_scope",
        "catalog_opportunity_postings",
        type_="unique",
    )
