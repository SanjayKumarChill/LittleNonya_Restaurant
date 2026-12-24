"""add last_activity_at to admin_sessions for idle timeout enforcement

Revision ID: d5f2b3c4e1a9
Revises: c4e8a1b2d9f0
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d5f2b3c4e1a9"
down_revision: Union[str, Sequence[str], None] = "c4e8a1b2d9f0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(sa.text("ALTER TABLE admin_sessions ADD COLUMN IF NOT EXISTS last_activity_at TIMESTAMPTZ NOT NULL DEFAULT now()"))
    op.execute(sa.text("UPDATE admin_sessions SET last_activity_at = created_at WHERE last_activity_at IS NULL"))


def downgrade() -> None:
    op.execute(sa.text("ALTER TABLE admin_sessions DROP COLUMN IF EXISTS last_activity_at"))
