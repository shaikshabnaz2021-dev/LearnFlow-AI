"""022_concepts_difficulty_level

Additive difficulty_level column to concepts (default 'beginner', nullable).
"""

from alembic import op

revision = "022_concepts_difficulty_level"
down_revision = "021_job_type_concepts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE concepts ADD COLUMN IF NOT EXISTS difficulty_level text "
        "DEFAULT 'beginner'"
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='learnflow_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE concepts TO learnflow_app;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE concepts DROP COLUMN IF EXISTS difficulty_level")