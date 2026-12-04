"""Queue initial matching through the re-evaluation jobs (ADR-0027, decision 2).

Revision ID: 20261202_0010
Revises: 20261202_0009

A matching job may now have no previous evaluation, and only when its single
cause is ``not_evaluated``. Jobs and attempts accept the new cause. The
downgrade restores the previous constraints only when no job or attempt uses
the initial form; otherwise it fails without changing data, because deleting
operational history or inventing a previous evaluation would lose or fabricate
records.

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261202_0010"
down_revision: str | None = "20261202_0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PREVIOUS_CAUSES = (
    '"algorithm_changed", "freshness_band_changed", "opportunity_evidence_changed", '
    '"preference_version_changed", "resume_version_changed", "scoring_policy_changed"'
)
_CURRENT_CAUSES = (
    '"algorithm_changed", "freshness_band_changed", "not_evaluated", '
    '"opportunity_evidence_changed", "preference_version_changed", '
    '"resume_version_changed", "scoring_policy_changed"'
)
_JOB_TABLE = "matching_reevaluation_jobs"
_ATTEMPT_TABLE = "matching_reevaluation_attempts"
_JOB_CAUSES = "ck_matching_reevaluation_job_cause_values"
_ATTEMPT_CAUSES = "ck_matching_reevaluation_attempt_actual_cause_values"
_INITIAL = "ck_matching_reevaluation_job_initial_evaluation"


def _replace_cause_checks(causes: str) -> None:
    op.drop_constraint(_JOB_CAUSES, _JOB_TABLE, type_="check")
    op.create_check_constraint(_JOB_CAUSES, _JOB_TABLE, f"causes <@ '[{causes}]'::jsonb")
    op.drop_constraint(_ATTEMPT_CAUSES, _ATTEMPT_TABLE, type_="check")
    op.create_check_constraint(
        _ATTEMPT_CAUSES,
        _ATTEMPT_TABLE,
        f"actual_causes <@ '[{causes}]'::jsonb",
    )


def upgrade() -> None:
    op.alter_column(
        _JOB_TABLE,
        "previous_evaluation_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=True,
    )
    _replace_cause_checks(_CURRENT_CAUSES)
    op.create_check_constraint(
        _INITIAL,
        _JOB_TABLE,
        "(previous_evaluation_id IS NULL) = (causes = '[\"not_evaluated\"]'::jsonb)",
    )


def downgrade() -> None:
    bind = op.get_bind()
    initial_jobs = bind.execute(
        sa.text(
            f"SELECT count(*) FROM {_JOB_TABLE} "
            "WHERE previous_evaluation_id IS NULL OR causes ? 'not_evaluated'"
        )
    ).scalar_one()
    initial_attempts = bind.execute(
        sa.text(f"SELECT count(*) FROM {_ATTEMPT_TABLE} WHERE actual_causes ? 'not_evaluated'")
    ).scalar_one()
    if initial_jobs or initial_attempts:
        raise RuntimeError(
            "cannot restore the re-evaluation-only job constraints: "
            f"{initial_jobs} job(s) and {initial_attempts} attempt(s) record initial "
            "matching; no data was changed"
        )
    op.drop_constraint(_INITIAL, _JOB_TABLE, type_="check")
    _replace_cause_checks(_PREVIOUS_CAUSES)
    op.alter_column(
        _JOB_TABLE,
        "previous_evaluation_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
    )
