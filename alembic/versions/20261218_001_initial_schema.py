"""001_initial_schema

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-12-18 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001_initial_schema'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Enable required extensions
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgvector"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto"')

    # ==================== CORE USER & AUTH ====================

    # users
    op.create_table(
        'users',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('email', sa.Text(), nullable=False),
        sa.Column('full_name', sa.Text(), nullable=True),
        sa.Column('avatar_url', sa.Text(), nullable=True),
        sa.Column('timezone', sa.Text(), nullable=False, server_default='UTC'),
        sa.Column('locale', sa.Text(), nullable=False, server_default='en-IN'),
        sa.Column('weekly_time_budget_minutes', sa.Integer(), nullable=False, server_default='300'),
        sa.Column('learning_goals', sa.JSON(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('interests', sa.JSON(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column('preferred_depth', sa.Text(), nullable=False, server_default='standard'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.PrimaryKeyConstraint('id', name='pk_users'),
        sa.UniqueConstraint('email', name='uk_users_email'),
        sa.CheckConstraint("preferred_depth IN ('summary', 'standard', 'deep')", name='ck_users_preferred_depth'),
    )
    op.create_index('idx_users_created_at', 'users', ['created_at'])
    op.create_index('idx_users_deleted_at', 'users', ['deleted_at'], postgresql_where=sa.text('deleted_at IS NOT NULL'))

    # subscriptions
    op.create_table(
        'subscriptions',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('plan', sa.Text(), nullable=False),
        sa.Column('provider', sa.Text(), nullable=False),
        sa.Column('provider_subscription_id', sa.Text(), nullable=True),
        sa.Column('provider_customer_id', sa.Text(), nullable=True),
        sa.Column('current_period_start', sa.DateTime(timezone=True), nullable=False),
        sa.Column('current_period_end', sa.DateTime(timezone=True), nullable=False),
        sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancel_at_period_end', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('metadata', sa.JSON(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_subscriptions'),
        sa.UniqueConstraint('provider_subscription_id', name='uk_subscriptions_provider_sub'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_subscriptions_user_id'),
        sa.CheckConstraint("plan IN ('free', 'pro')", name='ck_subscriptions_plan'),
        sa.CheckConstraint("provider IN ('razorpay', 'stripe', 'manual')", name='ck_subscriptions_provider'),
    )
    op.create_index('idx_subscriptions_user_id', 'subscriptions', ['user_id'])
    op.create_index('idx_subscriptions_provider_sub', 'subscriptions', ['provider_subscription_id'])

    # usage_meters
    op.create_table(
        'usage_meters',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('period_start', sa.Date(), nullable=False),
        sa.Column('period_end', sa.Date(), nullable=False),
        sa.Column('sources_imported', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('storage_bytes', sa.BigInteger(), nullable=False, server_default='0'),
        sa.Column('ai_note_generations', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('mind_maps_generated', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('infographics_generated', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('memory_cards_created', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('active_recall_sessions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('application_exercises', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_usage_meters'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_usage_meters_user_id'),
        sa.UniqueConstraint('user_id', 'period_start', 'period_end', name='uk_usage_meters_user_period'),
    )
    op.create_index('idx_usage_meters_user_period', 'usage_meters', ['user_id', 'period_start'])

    # ==================== KNOWLEDGE BANK ====================

    # sources
    op.create_table(
        'sources',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('type', sa.Text(), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('original_url', sa.Text(), nullable=True),
        sa.Column('s3_key', sa.Text(), nullable=True),
        sa.Column('s3_bucket', sa.Text(), nullable=True),
        sa.Column('file_size_bytes', sa.BigInteger(), nullable=True),
        sa.Column('status', sa.Text(), nullable=False, server_default='queued'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('language', sa.Text(), nullable=False, server_default='en'),
        sa.Column('duration_seconds', sa.Integer(), nullable=True),
        sa.Column('metadata', sa.JSON(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('chunk_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('embedding_model_version', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id', name='pk_sources'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_sources_user_id'),
        sa.CheckConstraint("type IN ('youtube', 'pdf', 'text', 'markdown', 'audio', 'video')", name='ck_sources_type'),
        sa.CheckConstraint("status IN ('queued', 'extracting', 'embedding', 'ready', 'failed')", name='ck_sources_status'),
    )
    op.create_index('idx_sources_user_id', 'sources', ['user_id'])
    op.create_index('idx_sources_user_status', 'sources', ['user_id', 'status'])
    op.create_index('idx_sources_user_created', 'sources', ['user_id', sa.text('created_at DESC')])
    op.create_index('idx_sources_user_type', 'sources', ['user_id', 'type'])

    # embedding_versions (referenced by sources)
    op.create_table(
        'embedding_versions',
        sa.Column('version', sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column('model_id', sa.Text(), nullable=False),
        sa.Column('dimension', sa.Integer(), nullable=False),
        sa.Column('distance_metric', sa.Text(), nullable=False, server_default='cosine'),
        sa.Column('hnsw_params', sa.JSON(), nullable=False, server_default=sa.text("'{\"m\": 16, \"ef_construction\": 64}'::jsonb")),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('activated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('version', name='pk_embedding_versions'),
        sa.CheckConstraint("distance_metric IN ('cosine', 'l2', 'ip')", name='ck_embedding_versions_distance'),
    )

    # source_chunks
    op.create_table(
        'source_chunks',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('source_id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('token_count', sa.Integer(), nullable=False),
        sa.Column('embedding_id', sa.UUID(), nullable=True),
        sa.Column('metadata', sa.JSON(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_source_chunks'),
        sa.ForeignKeyConstraint(['source_id'], ['sources.id'], ondelete='CASCADE', name='fk_chunks_source_id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='fk_chunks_user_id'),
        sa.UniqueConstraint('source_id', 'chunk_index', name='uk_chunks_source_index'),
    )
    op.create_index('idx_chunks_source_id', 'source_chunks', ['source_id'])
    op.create_index('idx_chunks_user_id', 'source_chunks', ['user_id'])
    op.create_index('idx_chunks_user_source', 'source_chunks', ['user_id', 'source_id'])

    # embeddings
    op.create_table(
        'embeddings',
        sa.Column('id', sa.UUID(), nullable=False, server_default=sa.text('gen_random_uuid()')),
        sa.Column('chunk_id', sa.UUID(), nullable=False),
        sa.Column('embedding', sa.ARRAY(sa.Float()), nullable=False),  # Will be cast to vector in pgvector_setup
        sa.Column('model_id', sa.Text(), nullable=False),
        sa.Column('dimension', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id', name='pk_embeddings'),
        sa.ForeignKeyConstraint(['chunk_id'], ['source_chunks.id'], ondelete='CASCADE', name='fk_embeddings_chunk_id'),
        sa.UniqueConstraint('chunk_id', name='uk_embeddings_chunk_id'),
    )
    op.create_index('idx_embeddings_model', 'embeddings', ['model_id'])

    # Seed initial embedding version
    op.execute("""
        INSERT INTO embedding_versions (model_id, dimension, distance_metric, is_active, activated_at)
        VALUES ('text-embedding-3-small', 1536, 'cosine', true, now())
    """)


def downgrade() -> None:
    # Drop in reverse order
    op.drop_table('embeddings')
    op.drop_table('source_chunks')
    op.drop_table('embedding_versions')
    op.drop_table('sources')
    op.drop_table('usage_meters')
    op.drop_table('subscriptions')
    op.drop_table('users')

    # Drop extensions (optional - typically left for database admin)
    # op.execute('DROP EXTENSION IF EXISTS "pgvector"')
    # op.execute('DROP EXTENSION IF EXISTS "uuid-ossp"')
    # op.execute('DROP EXTENSION IF EXISTS "pgcrypto"')
