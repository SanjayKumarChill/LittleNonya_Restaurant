"""add explicit administrator restaurant scopes

Revision ID: 81c2a7e4f9d1
Revises: 6d3f4a91c2e7
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "81c2a7e4f9d1"
down_revision: Union[str, Sequence[str], None] = "6d3f4a91c2e7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "admin_user_restaurant_scopes",
        sa.Column("admin_user_id", sa.UUID(), nullable=False),
        sa.Column("restaurant_id", sa.UUID(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["admin_user_id"], ["admin_users.id"], name="admin_user_restaurant_scopes_admin_user_id_admin_users", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], name="admin_user_restaurant_scopes_restaurant_id_restaurants", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("admin_user_id", "restaurant_id", name=op.f("pk_admin_user_restaurant_scopes")),
    )
    op.create_index(
        "ix_admin_user_restaurant_scopes_restaurant_active",
        "admin_user_restaurant_scopes",
        ["restaurant_id", "is_active"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_admin_user_restaurant_scopes_restaurant_active", table_name="admin_user_restaurant_scopes")
    op.drop_table("admin_user_restaurant_scopes")
