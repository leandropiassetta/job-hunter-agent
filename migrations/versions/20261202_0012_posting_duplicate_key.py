"""Duplicate key of shared postings for cross-source grouping (ADR-0028, decision 6).

Revision ID: 20261202_0012
Revises: 20261202_0011

The key is derived by the catalog use case from the current observation and
filled on the next observation or confirmation of each shared posting; the
downgrade removes a derived column and loses no source evidence.

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261202_0012"
down_revision: str | None = "20261202_0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLE = "catalog_source_postings"


def upgrade() -> None:
    op.add_column(_TABLE, sa.Column("duplicate_key", sa.String(length=64), nullable=True))
    op.create_check_constraint(
        "ck_catalog_posting_duplicate_key",
        _TABLE,
        "duplicate_key IS NULL OR duplicate_key ~ '^[a-f0-9]{64}$'",
    )
    op.create_index("ix_catalog_posting_duplicate_key", _TABLE, ["scope_key", "duplicate_key"])


def downgrade() -> None:
    op.drop_index("ix_catalog_posting_duplicate_key", table_name=_TABLE)
    op.drop_constraint("ck_catalog_posting_duplicate_key", _TABLE, type_="check")
    op.drop_column(_TABLE, "duplicate_key")
