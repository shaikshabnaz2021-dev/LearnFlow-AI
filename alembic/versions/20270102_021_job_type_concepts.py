"""021_job_type_concepts

Revision ID: 021_job_type_concepts
Revises: 020_embeddings_768
Create Date: 2027-01-02 00:00:00.000000
"""

from alembic import op

revision = "021_job_type_concepts"
down_revision = "020_embeddings_768"
branch_labels = None
depends_on = None


_JOB_TYPE_CHECK = (
    "job_type IN ('ingest_extract', 'ingest_chunk', 'ingest_embed', 'generate_notes', "
    "'generate_concepts', 'generate_cards', 'generate_mindmap', 'generate_infographic', "
    "'generate_exercise', 'generate_plan', 'reschedule', 'webhook_process', "
    "'sync_calendar', 'export_data', 'delete_account')"
)


def upgrade() -> None:
    op.drop_constraint("ck_jobs_job_type", "jobs", type_="check")
    op.create_check_constraint("ck_jobs_job_type", "jobs", _JOB_TYPE_CHECK)


def downgrade() -> None:
    op.execute(
        "DELETE FROM jobs WHERE job_type = 'generate_concepts' "
        "AND status IN ('queued', 'processing')"
    )
    op.drop_constraint("ck_jobs_job_type", "jobs", type_="check")
    op.create_check_constraint(
        "ck_jobs_job_type",
        "jobs",
        _JOB_TYPE_CHECK.replace("'generate_concepts', ", ""),
    )
