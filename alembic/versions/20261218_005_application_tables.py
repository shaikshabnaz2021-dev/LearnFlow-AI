"""005_application_tables

Revision ID: 005_application_tables
Revises: 004_planning_tables
Create Date: 2026-12-18 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '005_application_tables'
down_revision = '004_planning_tables'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # application_exercises (P1)
    op.create_table(
        'application_exercises',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('concept_id', sa.UUID(), nullable=False),
        sa.Column('exercise_type', sa.Text(), nullable=False),
        sa.Column('prompt_md', sa.Text(), nullable=False),
        sa.Column('rubric', sa.JSON(), nullable=False),
        sa.Column('difficulty', sa.Text(), nullable=False, server_default='beginner'),
        sa.Column('expected_answer_shape', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_application_exercises'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_exercises_user_id'),
        sa.ForeignKeyConstraint(['concept_id'], ['concepts.id'], ondelete='CASCADE', name='fk_exercises_concept_id'),
        sa.CheckConstraint("exercise_type IN ('scenario', 'coding', 'essay', 'mcq', 'project', 'mindmap', 'infographic')", name='ck_exercises_type'),
        sa.CheckConstraint("difficulty IN ('beginner', 'applied', 'interview')", name='ck_exercises_difficulty'),
    )
    op.create_index('idx_exercises_user_id', 'application_exercises', ['user_id'])
    op.create_index('idx_exercises_concept_id', 'application_exercises', ['concept_id'])
    op.create_index('idx_exercises_user_type', 'application_exercises', ['user_id', 'exercise_type'])

    # exercise_attempts (P1)
    op.create_table(
        'exercise_attempts',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('exercise_id', sa.UUID(), nullable=False),
        sa.Column('answer_md', sa.Text(), nullable=False),
        sa.Column('evaluation', sa.JSON(), nullable=False),
        sa.Column('mastery_delta', sa.Numeric(4, 3), nullable=False, server_default='0.0'),
        sa.Column('attempted_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('duration_seconds', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id', name='pk_exercise_attempts'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_attempts_user_id'),
        sa.ForeignKeyConstraint(['exercise_id'], ['application_exercises.id'], ondelete='CASCADE', name='fk_attempts_exercise_id'),
    )
    op.create_index('idx_attempts_user_id', 'exercise_attempts', ['user_id'])
    op.create_index('idx_attempts_exercise_id', 'exercise_attempts', ['exercise_id'])
    op.create_index('idx_attempts_user_attempted', 'exercise_attempts', ['user_id', sa.text('attempted_at DESC')])


def downgrade() -> None:
    op.drop_table('exercise_attempts')
    op.drop_table('application_exercises')

