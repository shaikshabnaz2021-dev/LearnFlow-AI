"""009_audit_tables

Revision ID: 009_audit_tables
Revises: 008_integration_tables
Create Date: 2026-12-18 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '009_audit_tables'
down_revision = '008_integration_tables'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # audit_logs
    op.create_table(
        'audit_logs',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=True),
        sa.Column('action', sa.Text(), nullable=False),
        sa.Column('resource_type', sa.Text(), nullable=False),
        sa.Column('resource_id', sa.UUID(), nullable=True),
        sa.Column('old_values', sa.JSON(), nullable=True),
        sa.Column('new_values', sa.JSON(), nullable=True),
        sa.Column('ip_hash', sa.Text(), nullable=True),
        sa.Column('user_agent_hash', sa.Text(), nullable=True),
        sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_audit_logs'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL', name='fk_audit_user_id'),
    )
    op.create_index('idx_audit_user_id', 'audit_logs', ['user_id'])
    op.create_index('idx_audit_resource', 'audit_logs', ['resource_type', 'resource_id'])
    op.create_index('idx_audit_occurred', 'audit_logs', [sa.text('occurred_at DESC')])
    op.create_index('idx_audit_action', 'audit_logs', ['action'])

    # deletion_certificates
    op.create_table(
        'deletion_certificates',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('deleted_counts', sa.JSON(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('requested_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('certificate_hash', sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('id', name='pk_deletion_certificates'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_deletion_user_id'),
        sa.UniqueConstraint('user_id', name='uk_deletion_user_id'),
    )
    op.create_index('idx_deletion_user', 'deletion_certificates', ['user_id'])


def downgrade() -> None:
    op.drop_table('deletion_certificates')
    op.drop_table('audit_logs')

