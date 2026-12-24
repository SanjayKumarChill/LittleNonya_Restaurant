"""add durable admin authentication rate-limit counters

Revision ID: 6d3f4a91c2e7
Revises: 0252bc9d375c
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "6d3f4a91c2e7"
down_revision: Union[str, Sequence[str], None] = "0252bc9d375c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "admin_rate_limit_counters",
        sa.Column("key_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("counter", sa.Integer(), server_default="0", nullable=False),
        sa.Column("window_started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("key_hash ~ '^[0-9a-f]{64}$'", name=op.f("ck_admin_rate_limit_counters_key_hash_hex")),
        sa.CheckConstraint("counter >= 0", name=op.f("ck_admin_rate_limit_counters_counter_non_negative")),
        sa.CheckConstraint("expires_at > window_started_at", name=op.f("ck_admin_rate_limit_counters_expires_after_window_start")),
        sa.PrimaryKeyConstraint("key_hash", name=op.f("pk_admin_rate_limit_counters")),
    )
    op.create_index(
        "ix_admin_rate_limit_counters_expires_at",
        "admin_rate_limit_counters",
        ["expires_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_admin_rate_limit_counters_expires_at", table_name="admin_rate_limit_counters")
    op.drop_table("admin_rate_limit_counters")
