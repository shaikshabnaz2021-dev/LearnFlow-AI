"""008_integration_tables

Revision ID: 008_integration_tables
Revises: 007_job_tables
Create Date: 2026-12-18 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '008_integration_tables'
down_revision = '007_job_tables'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # consent_records (referenced by integration_tokens)
    op.create_table(
        'consent_records',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('provider', sa.Text(), nullable=False),
        sa.Column('scopes', sa.Text(), nullable=False),
        sa.Column('surface', sa.Text(), nullable=False),
        sa.Column('granted_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('withdrawn_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('metadata', sa.JSON(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.PrimaryKeyConstraint('id', name='pk_consent_records'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_consent_user_id'),
        sa.CheckConstraint("surface IN ('in-app', 'email', 'webhook')", name='ck_consent_surface'),
    )
    op.create_index('idx_consent_user_id', 'consent_records', ['user_id'])
    op.create_index('idx_consent_user_provider', 'consent_records', ['user_id', 'provider'])

    # integration_tokens
    op.create_table(
        'integration_tokens',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('provider', sa.Text(), nullable=False),
        sa.Column('scopes_granted', sa.Text(), nullable=False),
        sa.Column('encrypted_access_token', sa.LargeBinary(), nullable=False),
        sa.Column('encrypted_refresh_token', sa.LargeBinary(), nullable=False),
        sa.Column('access_token_expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('consent_id', sa.UUID(), nullable=False),
        sa.Column('key_version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('last_refreshed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id', name='pk_integration_tokens'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_tokens_user_id'),
        sa.ForeignKeyConstraint(['consent_id'], ['consent_records.id'], ondelete='RESTRICT', name='fk_tokens_consent_id'),
        sa.UniqueConstraint('user_id', 'provider', name='uk_tokens_user_provider'),
        sa.CheckConstraint(
            "provider IN ('google_drive', 'google_calendar', 'notion', 'youtube', 'other')",
            name='ck_tokens_provider'
        ),
    )
    op.create_index('idx_tokens_user_id', 'integration_tokens', ['user_id'])
    op.create_index('idx_tokens_user_revoked', 'integration_tokens', ['user_id', 'revoked_at'],
                    postgresql_where=sa.text('revoked_at IS NOT NULL'))


def downgrade() -> None:
    op.drop_table('integration_tokens')
    op.drop_table('consent_records')

