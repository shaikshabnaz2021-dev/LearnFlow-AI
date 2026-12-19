"""011_indexes

Revision ID: 011_indexes
Revises: 010_rls_policies
Create Date: 2026-12-18 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '011_indexes'
down_revision = '010_rls_policies'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # GIN index for full-text search on source_chunks
    op.execute("CREATE INDEX IF NOT EXISTS idx_chunks_fts ON source_chunks USING GIN (to_tsvector('english', content))")

    # Additional indexes for analytics time-series queries
    op.execute("CREATE INDEX IF NOT EXISTS idx_analytics_user_occurred ON analytics_events (user_id, occurred_at DESC)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_analytics_type_occurred ON analytics_events (event_type, occurred_at)")

    # Memory cards due queue index (partial)
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_cards_user_due ON memory_cards (user_id, fsrs_due)
        WHERE status IN ('review', 'learning')
    """)

    # Job processing index (partial)
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_jobs_status_locked ON jobs (status, locked_at)
        WHERE status IN ('queued', 'processing')
    """)

    # Outbox relay index (partial)
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_outbox_sent_created ON outbox_events (sent, created_at)
        WHERE NOT sent
    """)

    # Integration tokens revoked index (partial)
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_tokens_user_revoked ON integration_tokens (user_id, revoked_at)
        WHERE revoked_at IS NOT NULL
    """)

    # Users deleted index (partial)
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_users_deleted_at ON users (deleted_at)
        WHERE deleted_at IS NOT NULL
    """)

    # Updated at trigger function
    op.execute("""
        CREATE OR REPLACE FUNCTION update_updated_at()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$;
    """)

    # Apply updated_at triggers to all tables with updated_at column
    tables_with_updated_at = [
        'users', 'subscriptions', 'sources', 'concepts', 'notes', 'memory_cards',
        'study_plans', 'plan_items', 'application_exercises', 'jobs', 'integration_tokens',
        'consent_records'
    ]

    for table in tables_with_updated_at:
        op.execute(f"""
            CREATE TRIGGER update_{table}_updated_at
            BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION update_updated_at()
        """)


def downgrade() -> None:
    # Drop triggers
    tables_with_updated_at = [
        'consent_records', 'integration_tokens', 'jobs', 'application_exercises',
        'plan_items', 'study_plans', 'memory_cards', 'notes', 'concepts', 'sources',
        'subscriptions', 'users'
    ]

    for table in tables_with_updated_at:
        op.execute(f'DROP TRIGGER IF EXISTS update_{table}_updated_at ON {table}')

    # Drop trigger function
    op.execute('DROP FUNCTION IF EXISTS update_updated_at()')

    # Drop partial indexes
    op.execute('DROP INDEX IF EXISTS idx_users_deleted_at')
    op.execute('DROP INDEX IF EXISTS idx_tokens_user_revoked')
    op.execute('DROP INDEX IF EXISTS idx_outbox_sent_created')
    op.execute('DROP INDEX IF EXISTS idx_jobs_status_locked')
    op.execute('DROP INDEX IF EXISTS idx_cards_user_due')
    op.execute('DROP INDEX IF EXISTS idx_analytics_type_occurred')
    op.execute('DROP INDEX IF EXISTS idx_analytics_user_occurred')
    op.execute('DROP INDEX IF EXISTS idx_chunks_fts')


