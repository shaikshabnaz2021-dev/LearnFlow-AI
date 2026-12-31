"""010_rls_policies

Revision ID: 010_rls_policies
Revises: 009_audit_tables
Create Date: 2026-12-18 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '010_rls_policies'
down_revision = '009_audit_tables'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create a null-safe helper to retrieve the current user UUID from the GUC.
    # Inline expressions in USING clauses can call this safely; empty or missing
    # settings return NULL which causes the policy to deny the row.
    op.execute("""
        CREATE OR REPLACE FUNCTION rls_safe_user_id() RETURNS uuid AS $func$
        DECLARE
            v_setting text;
        BEGIN
            v_setting := current_setting('app.current_user_id', true);
            IF v_setting IS NULL OR v_setting = '' THEN
                RETURN NULL;
            END IF;
            RETURN v_setting::uuid;
        EXCEPTION WHEN others THEN
            RETURN NULL;
        END;
        $func$ LANGUAGE plpgsql SECURITY INVOKER;
    """)

    # Keep the old function name for any legacy callers.
    op.execute("""
        CREATE OR REPLACE FUNCTION rls_user_policy() RETURNS boolean AS $$
        BEGIN
            RETURN rls_safe_user_id() = user_id;
        END;
        $$ LANGUAGE plpgsql SECURITY INVOKER;
    """)

    # Enable RLS on all user-owned tables (all except users use user_id FK column)
    user_id_tables = [
        'subscriptions', 'usage_meters', 'sources', 'source_chunks',
        'concepts', 'notes', 'memory_cards', 'review_logs', 'study_plans',
        'plan_items', 'focus_sessions', 'application_exercises', 'exercise_attempts',
        'analytics_events', 'concept_mastery_snapshots', 'jobs', 'integration_tokens',
        'consent_records', 'audit_logs', 'deletion_certificates'
    ]

    for table in user_id_tables:
        op.execute(f'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE {table} FORCE ROW LEVEL SECURITY')
        op.execute(
            f"CREATE POLICY user_isolation ON {table} FOR ALL USING "
            f"(rls_safe_user_id() = user_id)"
        )

    # The users table uses 'id' not 'user_id'
    op.execute('ALTER TABLE users ENABLE ROW LEVEL SECURITY')
    op.execute('ALTER TABLE users FORCE ROW LEVEL SECURITY')
    op.execute(
        "CREATE POLICY user_isolation ON users FOR ALL USING "
        "(rls_safe_user_id() = id)"
    )

    # Create helper functions for tenant context management
    op.execute("""
        CREATE OR REPLACE FUNCTION set_tenant_context(p_user_id uuid)
        RETURNS void LANGUAGE plpgsql AS $$
        BEGIN
            PERFORM set_config('app.current_user_id', p_user_id::text, true);
        END;
        $$;
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION clear_tenant_context()
        RETURNS void LANGUAGE plpgsql AS $$
        BEGIN
            PERFORM set_config('app.current_user_id', '', true);
        END;
        $$;
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION current_tenant()
        RETURNS uuid LANGUAGE plpgsql AS $$
        BEGIN
            RETURN current_setting('app.current_user_id', true)::uuid;
        END;
        $$;
    """)


def downgrade() -> None:
    # Drop helper functions
    op.execute('DROP FUNCTION IF EXISTS current_tenant()')
    op.execute('DROP FUNCTION IF EXISTS clear_tenant_context()')
    op.execute('DROP FUNCTION IF EXISTS set_tenant_context(uuid)')

    # Drop policies and disable RLS
    user_tables = [
        'deletion_certificates', 'audit_logs', 'consent_records', 'integration_tokens',
        'jobs', 'concept_mastery_snapshots', 'analytics_events', 'exercise_attempts',
        'application_exercises', 'focus_sessions', 'plan_items', 'study_plans',
        'review_logs', 'memory_cards', 'notes', 'concepts', 'source_chunks',
        'sources', 'usage_meters', 'subscriptions', 'users'
    ]

    for table in user_tables:
        op.execute(f'DROP POLICY IF EXISTS user_isolation ON {table}')
        op.execute(f'ALTER TABLE {table} DISABLE ROW LEVEL SECURITY')

    # Drop policy function
    op.execute('DROP FUNCTION IF EXISTS rls_user_policy()')

