"""add admin password reset tokens

Revision ID: 0252bc9d375c
Revises: b30aeb0313c5
Create Date: 2026-12-16 12:35:51.140941
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0252bc9d375c'
down_revision: Union[str, Sequence[str], None] = 'b30aeb0313c5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'admin_password_reset_tokens',
        sa.Column('admin_user_id', sa.UUID(), nullable=False),
        sa.Column('token_hash', sa.CHAR(length=64), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('used_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.CheckConstraint("expires_at > created_at", name=op.f('ck_admin_password_reset_tokens_expires_after_created')),
        sa.CheckConstraint("revoked_at IS NULL OR revoked_at >= created_at", name=op.f('ck_admin_password_reset_tokens_revoked_after_created')),
        sa.CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name=op.f('ck_admin_password_reset_tokens_token_hash_hex')),
        sa.CheckConstraint("used_at IS NULL OR used_at >= created_at", name=op.f('ck_admin_password_reset_tokens_used_after_created')),
        sa.ForeignKeyConstraint(['admin_user_id'], ['admin_users.id'], name='admin_password_reset_tokens_admin_user_id_admin_users', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_admin_password_reset_tokens')),
    )
    op.create_index('ix_admin_password_reset_tokens_admin_user_created_at', 'admin_password_reset_tokens', ['admin_user_id', sa.text('created_at DESC')], unique=False)
    op.create_index('ix_admin_password_reset_tokens_admin_user_expires_at_active', 'admin_password_reset_tokens', ['admin_user_id', 'expires_at'], unique=False, postgresql_where=sa.text('used_at IS NULL AND revoked_at IS NULL'))
    op.create_index('ix_admin_password_reset_tokens_token_hash', 'admin_password_reset_tokens', ['token_hash'], unique=True)


def downgrade() -> None:
    op.drop_index('ix_admin_password_reset_tokens_token_hash', table_name='admin_password_reset_tokens')
    op.drop_index('ix_admin_password_reset_tokens_admin_user_expires_at_active', table_name='admin_password_reset_tokens', postgresql_where=sa.text('used_at IS NULL AND revoked_at IS NULL'))
    op.drop_index('ix_admin_password_reset_tokens_admin_user_created_at', table_name='admin_password_reset_tokens')
    op.drop_table('admin_password_reset_tokens')
