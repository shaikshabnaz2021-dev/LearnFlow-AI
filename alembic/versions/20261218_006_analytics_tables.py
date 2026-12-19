"""006_analytics_tables

Revision ID: 006_analytics_tables
Revises: 005_application_tables
Create Date: 2026-12-18 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '006_analytics_tables'
down_revision = '005_application_tables'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # analytics_events
    op.create_table(
        'analytics_events',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('event_type', sa.Text(), nullable=False),
        sa.Column('payload', sa.JSON(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_analytics_events'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_analytics_user_id'),
        sa.CheckConstraint(
            "event_type IN ('source_imported', 'note_generated', 'card_created', 'review_completed', "
            "'plan_created', 'session_completed', 'exercise_attempted', 'concept_mastery_changed')",
            name='ck_analytics_event_type'
        ),
    )
    op.create_index('idx_analytics_user_id', 'analytics_events', ['user_id'])
    op.create_index('idx_analytics_user_type', 'analytics_events', ['user_id', 'event_type'])
    op.create_index('idx_analytics_user_occurred', 'analytics_events', ['user_id', sa.text('occurred_at DESC')])
    op.create_index('idx_analytics_type_occurred', 'analytics_events', ['event_type', 'occurred_at'])

    # concept_mastery_snapshots
    op.create_table(
        'concept_mastery_snapshots',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('concept_id', sa.UUID(), nullable=False),
        sa.Column('mastery_score', sa.Numeric(3, 2), nullable=False),
        sa.Column('total_reviews', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('successful_reviews', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('snapshot_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_concept_mastery_snapshots'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_mastery_user_id'),
        sa.ForeignKeyConstraint(['concept_id'], ['concepts.id'], ondelete='CASCADE', name='fk_mastery_concept_id'),
        sa.CheckConstraint('mastery_score >= 0.0 AND mastery_score <= 1.0', name='ck_mastery_score'),
    )
    op.create_index('idx_mastery_user_id', 'concept_mastery_snapshots', ['user_id'])
    op.create_index('idx_mastery_user_concept', 'concept_mastery_snapshots', ['user_id', 'concept_id'])
    op.create_index('idx_mastery_user_snapshot', 'concept_mastery_snapshots', ['user_id', sa.text('snapshot_at DESC')])


def downgrade() -> None:
    op.drop_table('concept_mastery_snapshots')
    op.drop_table('analytics_events')

