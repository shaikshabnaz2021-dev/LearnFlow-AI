"""002_knowledge_tables

Revision ID: 002_knowledge_tables
Revises: 001_initial_schema
Create Date: 2026-12-18 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '002_knowledge_tables'
down_revision = '001_initial_schema'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # concepts
    op.create_table(
        'concepts',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('source_id', sa.UUID(), nullable=True),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('definition', sa.Text(), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('aliases', sa.JSON(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('relationships', sa.JSON(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('mastery_score', sa.Numeric(3, 2), nullable=False, server_default='0.0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_concepts'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_concepts_user_id'),
        sa.ForeignKeyConstraint(['source_id'], ['sources.id'], ondelete='SET NULL', name='fk_concepts_source_id'),
        sa.CheckConstraint('mastery_score >= 0.0 AND mastery_score <= 1.0', name='ck_concepts_mastery_score'),
    )
    op.create_index('idx_concepts_user_id', 'concepts', ['user_id'])
    op.create_index('idx_concepts_user_mastery', 'concepts', ['user_id', 'mastery_score'])
    op.create_index('idx_concepts_user_name', 'concepts', ['user_id', 'name'])
    op.create_index('idx_concepts_source_id', 'concepts', ['source_id'])

    # concept_source_links
    op.create_table(
        'concept_source_links',
        sa.Column('concept_id', sa.UUID(), nullable=False),
        sa.Column('chunk_id', sa.UUID(), nullable=False),
        sa.Column('relevance', sa.Numeric(3, 2), nullable=False, server_default='1.0'),
        sa.PrimaryKeyConstraint('concept_id', 'chunk_id', name='pk_concept_source_links'),
        sa.ForeignKeyConstraint(['concept_id'], ['concepts.id'], ondelete='CASCADE', name='fk_concept_links_concept_id'),
        sa.ForeignKeyConstraint(['chunk_id'], ['source_chunks.id'], ondelete='CASCADE', name='fk_concept_links_chunk_id'),
        sa.CheckConstraint('relevance >= 0.0 AND relevance <= 1.0', name='ck_concept_links_relevance'),
    )
    op.create_index('idx_concept_links_chunk', 'concept_source_links', ['chunk_id'])

    # notes
    op.create_table(
        'notes',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('source_id', sa.UUID(), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('content_md', sa.Text(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('parent_note_id', sa.UUID(), nullable=True),
        sa.Column('citations', sa.JSON(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_notes'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_notes_user_id'),
        sa.ForeignKeyConstraint(['source_id'], ['sources.id'], ondelete='CASCADE', name='fk_notes_source_id'),
        sa.ForeignKeyConstraint(['parent_note_id'], ['notes.id'], ondelete='SET NULL', name='fk_notes_parent_note_id'),
    )
    op.create_index('idx_notes_user_id', 'notes', ['user_id'])
    op.create_index('idx_notes_source_id', 'notes', ['source_id'])
    op.create_index('idx_notes_user_updated', 'notes', ['user_id', sa.text('updated_at DESC')])


def downgrade() -> None:
    op.drop_table('notes')
    op.drop_table('concept_source_links')
    op.drop_table('concepts')

