"""007_job_tables

Revision ID: 007_job_tables
Revises: 006_analytics_tables
Create Date: 2026-12-18 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '007_job_tables'
down_revision = '006_analytics_tables'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # jobs
    op.create_table(
        'jobs',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('job_type', sa.Text(), nullable=False),
        sa.Column('status', sa.Text(), nullable=False, server_default='queued'),
        sa.Column('payload', sa.JSON(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('result', sa.JSON(), nullable=True),
        sa.Column('attempt', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('max_attempts', sa.Integer(), nullable=False, server_default='3'),
        sa.Column('idempotency_key', sa.Text(), nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('locked_by', sa.Text(), nullable=True),
        sa.Column('locked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('queued_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_jobs'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_jobs_user_id'),
        sa.UniqueConstraint('idempotency_key', name='uk_jobs_idempotency_key'),
        sa.CheckConstraint(
            "job_type IN ('ingest_extract', 'ingest_chunk', 'ingest_embed', 'generate_notes', "
            "'generate_cards', 'generate_mindmap', 'generate_infographic', 'generate_exercise', "
            "'generate_plan', 'reschedule', 'webhook_process', 'sync_calendar', 'export_data', 'delete_account')",
            name='ck_jobs_job_type'
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'processing', 'completed', 'failed', 'dead_letter')",
            name='ck_jobs_status'
        ),
    )
    op.create_index('idx_jobs_user_id', 'jobs', ['user_id'])
    op.create_index('idx_jobs_user_status', 'jobs', ['user_id', 'status'])
    op.create_index('idx_jobs_status_locked', 'jobs', ['status', 'locked_at'],
                    postgresql_where=sa.text("status IN ('queued', 'processing')"))
    op.create_index('idx_jobs_idempotency', 'jobs', ['idempotency_key'])

    # outbox_events
    op.create_table(
        'outbox_events',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('job_id', sa.UUID(), nullable=False),
        sa.Column('event_type', sa.Text(), nullable=False),
        sa.Column('payload', sa.JSON(), nullable=False),
        sa.Column('sent', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('send_attempts', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id', name='pk_outbox_events'),
        sa.ForeignKeyConstraint(['job_id'], ['jobs.id'], ondelete='CASCADE', name='fk_outbox_job_id'),
    )
    op.create_index('idx_outbox_sent_created', 'outbox_events', ['sent', 'created_at'],
                    postgresql_where=sa.text('NOT sent'))
    op.create_index('idx_outbox_job_id', 'outbox_events', ['job_id'])

    # processed_events
    op.create_table(
        'processed_events',
        sa.Column('event_id', sa.Text(), nullable=False),
        sa.Column('provider', sa.Text(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=True),
        sa.Column('event_type', sa.Text(), nullable=False),
        sa.Column('processed_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('payload', sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint('event_id', name='pk_processed_events'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL', name='fk_processed_user_id'),
        sa.CheckConstraint(
            "provider IN ('stripe', 'razorpay', 'google', 'notion', 'youtube', 'other')",
            name='ck_processed_provider'
        ),
    )
    op.create_index('idx_processed_user', 'processed_events', ['user_id'])
    op.create_index('idx_processed_provider', 'processed_events', ['provider'])
    op.create_index('idx_processed_processed_at', 'processed_events', [sa.text('processed_at DESC')])


def downgrade() -> None:
    op.drop_table('processed_events')
    op.drop_table('outbox_events')
    op.drop_table('jobs')

