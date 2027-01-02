"""019_local_dev_auth_recovery

Add a restricted lookup for local-development password recovery.
"""

from alembic import op


revision = "019_local_dev_auth_recovery"
down_revision = "018_web_source_type"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION public.local_dev_user_id_for_email(p_email text)
        RETURNS uuid
        LANGUAGE sql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT id
            FROM public.users
            WHERE lower(email) = lower(p_email)
              AND is_active
              AND deleted_at IS NULL
            LIMIT 1
        $$
        """
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.local_dev_user_id_for_email(text) FROM PUBLIC"
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='learnflow_app') THEN
                GRANT EXECUTE ON FUNCTION public.local_dev_user_id_for_email(text) TO learnflow_app;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.execute("DROP FUNCTION public.local_dev_user_id_for_email(text)")
