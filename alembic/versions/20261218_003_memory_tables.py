"""003_memory_tables

Revision ID: 003_memory_tables
Revises: 002_knowledge_tables
Create Date: 2026-12-18 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '003_memory_tables'
down_revision = '002_knowledge_tables'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # memory_cards
    op.create_table(
        'memory_cards',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('concept_id', sa.UUID(), nullable=True),
        sa.Column('source_id', sa.UUID(), nullable=True),
        sa.Column('chunk_id', sa.UUID(), nullable=True),
        sa.Column('card_type', sa.Text(), nullable=False, server_default='basic'),
        sa.Column('front_md', sa.Text(), nullable=False),
        sa.Column('back_md', sa.Text(), nullable=False),
        sa.Column('extra_data', sa.JSON(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('status', sa.Text(), nullable=False, server_default='new'),
        sa.Column('fsrs_stability', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('fsrs_difficulty', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('fsrs_due', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('fsrs_last_review', sa.DateTime(timezone=True), nullable=True),
        sa.Column('fsrs_reps', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('fsrs_lapses', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_memory_cards'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_cards_user_id'),
        sa.ForeignKeyConstraint(['concept_id'], ['concepts.id'], ondelete='SET NULL', name='fk_cards_concept_id'),
        sa.ForeignKeyConstraint(['source_id'], ['sources.id'], ondelete='SET NULL', name='fk_cards_source_id'),
        sa.ForeignKeyConstraint(['chunk_id'], ['source_chunks.id'], ondelete='SET NULL', name='fk_cards_chunk_id'),
        sa.CheckConstraint("card_type IN ('basic', 'cloze', 'reversed')", name='ck_cards_card_type'),
        sa.CheckConstraint("status IN ('new', 'learning', 'review', 'suspended', 'buried')", name='ck_cards_status'),
        sa.CheckConstraint('fsrs_difficulty >= 0 AND fsrs_difficulty <= 10', name='ck_cards_fsrs_difficulty'),
    )
    op.create_index('idx_cards_user_id', 'memory_cards', ['user_id'])
    op.create_index('idx_cards_user_due', 'memory_cards', ['user_id', 'fsrs_due'], postgresql_where=sa.text("status IN ('review', 'learning')"))
    op.create_index('idx_cards_user_status', 'memory_cards', ['user_id', 'status'])
    op.create_index('idx_cards_concept_id', 'memory_cards', ['concept_id'])
    op.create_index('idx_cards_source_id', 'memory_cards', ['source_id'])

    # review_logs
    op.create_table(
        'review_logs',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('card_id', sa.UUID(), nullable=False),
        sa.Column('rating', sa.Integer(), nullable=False),
        sa.Column('elapsed_ms', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('fsrs_stability_before', sa.BigInteger(), nullable=True),
        sa.Column('fsrs_difficulty_before', sa.Integer(), nullable=True),
        sa.Column('fsrs_stability_after', sa.BigInteger(), nullable=True),
        sa.Column('fsrs_difficulty_after', sa.Integer(), nullable=True),
        sa.Column('fsrs_due_before', sa.DateTime(timezone=True), nullable=True),
        sa.Column('fsrs_due_after', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id', name='pk_review_logs'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_reviews_user_id'),
        sa.ForeignKeyConstraint(['card_id'], ['memory_cards.id'], ondelete='CASCADE', name='fk_reviews_card_id'),
        sa.CheckConstraint('rating IN (1, 2, 3, 4)', name='ck_reviews_rating'),
    )
    op.create_index('idx_reviews_user_id', 'review_logs', ['user_id'])
    op.create_index('idx_reviews_user_reviewed', 'review_logs', ['user_id', sa.text('reviewed_at DESC')])
    op.create_index('idx_reviews_card_id', 'review_logs', ['card_id'])


def downgrade() -> None:
    op.drop_table('review_logs')
    op.drop_table('memory_cards')

