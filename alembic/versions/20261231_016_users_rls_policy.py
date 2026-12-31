"""016_users_rls_policy

Correct the users-table RLS policy to use its ``id`` tenant key.

Revision ID: 016_users_rls_policy
Revises: 015_add_fsrs_scheduled_days
Create Date: 2026-12-31 00:00:00.000000
"""

from alembic import op

revision = "016_users_rls_policy"
down_revision = "015_add_fsrs_scheduled_days"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP POLICY IF EXISTS user_isolation ON users")
    op.execute(
        """
        CREATE POLICY user_isolation ON users
        FOR ALL
        USING (
            id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
        WITH CHECK (
            id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS user_isolation ON users")
    op.execute(
        "CREATE POLICY user_isolation ON users FOR ALL USING (rls_user_policy())"
    )
