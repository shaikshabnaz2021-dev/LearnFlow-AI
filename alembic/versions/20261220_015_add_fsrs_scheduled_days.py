"""015_add_fsrs_scheduled_days

Add fsrs_scheduled_days column to memory_cards table.

This column stores the number of days until the next review as computed by FSRS,
separate from the fsrs_due datetime. It was added to the model in the codebase
but the migration was not created.

Revision ID: 015_add_fsrs_scheduled_days
Revises: 013_concept_dedup_unique_index
Create Date: 2026-12-20 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '015_add_fsrs_scheduled_days'
down_revision = '013_concept_dedup_unique_index'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add fsrs_scheduled_days column to memory_cards
    op.add_column(
        'memory_cards',
        sa.Column(
            'fsrs_scheduled_days',
            sa.Integer(),
            nullable=False,
            server_default='0',
        ),
    )


def downgrade() -> None:
    # Remove fsrs_scheduled_days column from memory_cards
    op.drop_column('memory_cards', 'fsrs_scheduled_days')