"""004_planning_tables

Revision ID: 004_planning_tables
Revises: 003_memory_tables
Create Date: 2026-12-18 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '004_planning_tables'
down_revision = '003_memory_tables'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # study_plans
    op.create_table(
        'study_plans',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('goals', sa.JSON(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('start_date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('end_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('weekly_availability', sa.JSON(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('session_duration_minutes', sa.Integer(), nullable=False, server_default='30'),
        sa.Column('status', sa.Text(), nullable=False, server_default='active'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_study_plans'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_plans_user_id'),
        sa.CheckConstraint("status IN ('active', 'paused', 'completed', 'archived')", name='ck_plans_status'),
    )
    op.create_index('idx_plans_user_id', 'study_plans', ['user_id'])
    op.create_index('idx_plans_user_status', 'study_plans', ['user_id', 'status'])
    op.create_index('idx_plans_user_start', 'study_plans', ['user_id', 'start_date'])

    # plan_items
    op.create_table(
        'plan_items',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('plan_id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('concept_id', sa.UUID(), nullable=True),
        sa.Column('source_id', sa.UUID(), nullable=True),
        sa.Column('item_type', sa.Text(), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('scheduled_start', sa.DateTime(timezone=True), nullable=False),
        sa.Column('scheduled_end', sa.DateTime(timezone=True), nullable=False),
        sa.Column('priority', sa.Integer(), nullable=False, server_default='3'),
        sa.Column('status', sa.Text(), nullable=False, server_default='planned'),
        sa.Column('actual_session_id', sa.UUID(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_plan_items'),
        sa.ForeignKeyConstraint(['plan_id'], ['study_plans.id'], ondelete='CASCADE', name='fk_plan_items_plan_id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_plan_items_user_id'),
        sa.ForeignKeyConstraint(['concept_id'], ['concepts.id'], ondelete='SET NULL', name='fk_plan_items_concept_id'),
        sa.ForeignKeyConstraint(['source_id'], ['sources.id'], ondelete='SET NULL', name='fk_plan_items_source_id'),
        sa.ForeignKeyConstraint(['actual_session_id'], ['focus_sessions.id'], ondelete='SET NULL', name='fk_plan_items_session_id'),
        sa.CheckConstraint("item_type IN ('study', 'review', 'focus', 'break')", name='ck_plan_items_type'),
        sa.CheckConstraint("status IN ('planned', 'in_progress', 'completed', 'skipped', 'rescheduled')", name='ck_plan_items_status'),
        sa.CheckConstraint('priority >= 1 AND priority <= 5', name='ck_plan_items_priority'),
    )
    op.create_index('idx_plan_items_plan_id', 'plan_items', ['plan_id'])
    op.create_index('idx_plan_items_user_id', 'plan_items', ['user_id'])
    op.create_index('idx_plan_items_user_scheduled', 'plan_items', ['user_id', 'scheduled_start'])
    op.create_index('idx_plan_items_user_status', 'plan_items', ['user_id', 'status'])

    # focus_sessions
    op.create_table(
        'focus_sessions',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('plan_item_id', sa.UUID(), nullable=True),
        sa.Column('concept_id', sa.UUID(), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('planned_duration_minutes', sa.Integer(), nullable=True),
        sa.Column('actual_duration_minutes', sa.Integer(), nullable=True),
        sa.Column('session_type', sa.Text(), nullable=False, server_default='free'),
        sa.Column('metrics', sa.JSON(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_focus_sessions'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_sessions_user_id'),
        sa.ForeignKeyConstraint(['plan_item_id'], ['plan_items.id'], ondelete='SET NULL', name='fk_sessions_plan_item_id'),
        sa.ForeignKeyConstraint(['concept_id'], ['concepts.id'], ondelete='SET NULL', name='fk_sessions_concept_id'),
        sa.CheckConstraint("session_type IN ('pomodoro', 'deep_work', 'review', 'free')", name='ck_sessions_type'),
    )
    op.create_index('idx_sessions_user_id', 'focus_sessions', ['user_id'])
    op.create_index('idx_sessions_user_started', 'focus_sessions', ['user_id', sa.text('started_at DESC')])
    op.create_index('idx_sessions_plan_item', 'focus_sessions', ['plan_item_id'])


def downgrade() -> None:
    op.drop_table('focus_sessions')
    op.drop_table('plan_items')
    op.drop_table('study_plans')
