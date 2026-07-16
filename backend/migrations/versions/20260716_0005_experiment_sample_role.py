"""区分探索采样与正式基线。

Revision ID: 20260716_0005
Revises: 20260716_0004
Create Date: 2026-07-16
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "20260716_0005"
down_revision: str | None = "20260716_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("experiments_v1") as batch_op:
        batch_op.add_column(
            sa.Column("sample_role", sa.String(length=40), nullable=False, server_default="formal_baseline")
        )


def downgrade() -> None:
    with op.batch_alter_table("experiments_v1") as batch_op:
        batch_op.drop_column("sample_role")
