"""018_web_source_type

Allow web articles as learning sources.

Revision ID: 018_web_source_type
Revises: 017_add_ollama_embedding_version
Create Date: 2027-01-01 00:00:00.000000
"""

from alembic import op

revision = "018_web_source_type"
down_revision = "017_add_ollama_embedding_version"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_sources_type", "sources", type_="check")
    op.create_check_constraint(
        "ck_sources_type",
        "sources",
        "type IN ('youtube', 'pdf', 'text', 'markdown', 'audio', 'video', 'web')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_sources_type", "sources", type_="check")
    op.create_check_constraint(
        "ck_sources_type",
        "sources",
        "type IN ('youtube', 'pdf', 'text', 'markdown', 'audio', 'video')",
    )
