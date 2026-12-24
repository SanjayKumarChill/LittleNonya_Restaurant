"""add optional end_date to special_items

Revision ID: c4e8a1b2d9f0
Revises: a9f4c2d1e8b3
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4e8a1b2d9f0"
down_revision: Union[str, Sequence[str], None] = "a9f4c2d1e8b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(sa.text("ALTER TABLE special_items ADD COLUMN IF NOT EXISTS end_date DATE"))


def downgrade() -> None:
    op.execute(sa.text("ALTER TABLE special_items DROP COLUMN IF EXISTS end_date"))
