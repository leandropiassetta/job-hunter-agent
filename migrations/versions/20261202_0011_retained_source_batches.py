"""Keep each job's remote listing until the job ends (ADR-0027, decision 4).

Revision ID: 20261202_0011
Revises: 20261202_0010

A retry replays the job's own remote listing instead of depending on the
recreatable cache, so absence evidence survives a disabled or expired cache.
Rows belong to non-terminal jobs and are deleted when the job ends. The
downgrade refuses while any row exists, because dropping it would lose the
evidence of a pending retry; it changes no data in that case.

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261202_0011"
down_revision: str | None = "20261202_0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLE = "source_sync_retained_batches"


def upgrade() -> None:
    op.create_table(
        _TABLE,
        sa.Column("job_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source_id", sa.String(length=100), nullable=False),
        sa.Column("stored_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("batch", postgresql.JSONB(), nullable=False),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["source_sync_jobs.job_id"],
            name="fk_source_sync_retained_batch_job",
            ondelete="CASCADE",
        ),
    )


def downgrade() -> None:
    retained = op.get_bind().execute(sa.text(f"SELECT count(*) FROM {_TABLE}")).scalar_one()
    if retained:
        raise RuntimeError(
            f"cannot drop {_TABLE}: {retained} pending retry listing(s) would be lost; "
            "no data was changed"
        )
    op.drop_table(_TABLE)
