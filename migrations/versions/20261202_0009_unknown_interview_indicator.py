"""Allow an unknown interview indicator (ADR-0026, decision 5).

Revision ID: 20261202_0009
Revises: 20260922_0008

New evaluations record ``interview_potential_heuristic`` as unknown instead of
a copy of the score. Existing values are kept and the range check still applies
to present values. The downgrade restores ``NOT NULL`` only when no row is
unknown; otherwise it fails without changing data, because deleting rows or
filling the indicator would fabricate or lose evaluation history.

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261202_0009"
down_revision: str | None = "20260922_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "matching_evaluations",
        "interview_potential_heuristic",
        existing_type=sa.Float(),
        nullable=True,
    )


def downgrade() -> None:
    unknown = (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT count(*) FROM matching_evaluations "
                "WHERE interview_potential_heuristic IS NULL"
            )
        )
        .scalar_one()
    )
    if unknown:
        raise RuntimeError(
            f"cannot restore NOT NULL on interview_potential_heuristic: {unknown} "
            "evaluation(s) record it as unknown; no data was changed"
        )
    op.alter_column(
        "matching_evaluations",
        "interview_potential_heuristic",
        existing_type=sa.Float(),
        nullable=False,
    )
