"""store site overrides and public settings in PostgreSQL

Revision ID: e7a1c4b8d2f0
Revises: d5f2b3c4e1a9
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e7a1c4b8d2f0"
down_revision: Union[str, Sequence[str], None] = "d5f2b3c4e1a9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "site_overrides",
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("zh", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("char_length(trim(key)) BETWEEN 1 AND 128", name=op.f("ck_site_overrides_key_length")),
        sa.CheckConstraint("char_length(text) BETWEEN 1 AND 5000", name=op.f("ck_site_overrides_text_length")),
        sa.CheckConstraint("zh IS NULL OR char_length(zh) <= 5000", name=op.f("ck_site_overrides_zh_length")),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_site_overrides")),
    )
    op.create_table(
        "site_settings",
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("value", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("char_length(trim(key)) BETWEEN 1 AND 64", name=op.f("ck_site_settings_key_length")),
        sa.CheckConstraint("char_length(value) <= 2048", name=op.f("ck_site_settings_value_length")),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_site_settings")),
    )
    op.execute(
        sa.text(
            "ALTER TABLE social_links DROP CONSTRAINT IF EXISTS ck_social_links_platform_allowed"
        )
    )
    op.execute(
        sa.text(
            "ALTER TABLE social_links ADD CONSTRAINT ck_social_links_platform_allowed "
            "CHECK (platform IN ('wechat', 'whatsapp', 'instagram', 'facebook', 'google_reviews', 'dianping', 'xiaohongshu', 'other'))"
        )
    )


def downgrade() -> None:
    op.execute(sa.text("ALTER TABLE social_links DROP CONSTRAINT IF EXISTS ck_social_links_platform_allowed"))
    op.execute(
        sa.text(
            "ALTER TABLE social_links ADD CONSTRAINT ck_social_links_platform_allowed "
            "CHECK (platform IN ('wechat', 'whatsapp', 'instagram', 'facebook', 'google_reviews', 'xiaohongshu', 'other'))"
        )
    )
    op.drop_table("site_settings")
    op.drop_table("site_overrides")
