"""022_concepts_difficulty_level

Additive columns to concepts: difficulty_level, prerequisites, learning_objectives, tags.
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
        "ALTER TABLE concepts ADD COLUMN IF NOT EXISTS prerequisites jsonb "
        "NOT NULL DEFAULT '[]'::jsonb"
    )
    op.execute(
        "ALTER TABLE concepts ADD COLUMN IF NOT EXISTS learning_objectives jsonb "
        "NOT NULL DEFAULT '[]'::jsonb"
    )
    op.execute(
        "ALTER TABLE concepts ADD COLUMN IF NOT EXISTS tags jsonb "
        "NOT NULL DEFAULT '[]'::jsonb"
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
    op.execute("ALTER TABLE concepts DROP COLUMN IF EXISTS tags")
    op.execute("ALTER TABLE concepts DROP COLUMN IF EXISTS learning_objectives")
    op.execute("ALTER TABLE concepts DROP COLUMN IF EXISTS prerequisites")
    op.execute("ALTER TABLE concepts DROP COLUMN IF EXISTS difficulty_level")