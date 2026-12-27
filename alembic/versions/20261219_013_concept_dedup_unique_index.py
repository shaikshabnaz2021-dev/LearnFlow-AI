"""013_concept_dedup_unique_index

Backfill duplicate concept rows and add UNIQUE (user_id, name) constraint.

This revision:
1. Re-points memory_cards.concept_id references from duplicate ("loser") rows to
   the surviving ("winner") row (highest updated_at, ties broken by id ASC).
2. Re-points concept_source_links.concept_id references the same way.
3. Deletes the loser rows.
4. Creates UNIQUE INDEX uk_concepts_user_name ON concepts (user_id, name).

IMPORTANT: This migration must NOT be applied to any shared database.
Testing uses a disposable local database only (see OD-6 governance entry and
docs/spec/contracts/ke-dedup-proposal.md).

Revision ID: 013_concept_dedup_unique_index
Revises: 012_pgvector_setup
Create Date: 2026-12-19 00:00:00.000000

"""
from sqlalchemy import text

from alembic import op

# revision identifiers, used by Alembic.
revision = "013_concept_dedup_unique_index"
down_revision = "012_pgvector_setup"
branch_labels = None
depends_on = None

# ---------------------------------------------------------------------------
# Backfill SQL helpers (shared between upgrade() and tests)
# ---------------------------------------------------------------------------

# CTE used by all three backfill statements.  Identified "losers" are all rows
# except the one with the greatest updated_at per (user_id, name) pair; ties
# broken by ascending id so the oldest UUID is always the survivor.

_REPOINT_MEMORY_CARDS = text("""
WITH ranked AS (
    SELECT id,
           user_id,
           name,
           ROW_NUMBER() OVER (
               PARTITION BY user_id, name
               ORDER BY updated_at DESC, id ASC
           ) AS rn
    FROM concepts
),
winners AS (
    SELECT user_id, name, id AS winner_id
    FROM ranked
    WHERE rn = 1
),
losers AS (
    SELECT r.id AS loser_id, w.winner_id
    FROM ranked r
    JOIN winners w ON r.user_id = w.user_id AND r.name = w.name
    WHERE r.rn > 1
)
UPDATE memory_cards
SET concept_id = losers.winner_id
FROM losers
WHERE memory_cards.concept_id = losers.loser_id
""")

_REPOINT_CONCEPT_SOURCE_LINKS = text("""
WITH ranked AS (
    SELECT id,
           user_id,
           name,
           ROW_NUMBER() OVER (
               PARTITION BY user_id, name
               ORDER BY updated_at DESC, id ASC
           ) AS rn
    FROM concepts
),
winners AS (
    SELECT user_id, name, id AS winner_id
    FROM ranked
    WHERE rn = 1
),
losers AS (
    SELECT r.id AS loser_id, w.winner_id
    FROM ranked r
    JOIN winners w ON r.user_id = w.user_id AND r.name = w.name
    WHERE r.rn > 1
)
UPDATE concept_source_links
SET concept_id = losers.winner_id
FROM losers
WHERE concept_source_links.concept_id = losers.loser_id
""")

_DELETE_LOSERS = text("""
WITH ranked AS (
    SELECT id,
           ROW_NUMBER() OVER (
               PARTITION BY user_id, name
               ORDER BY updated_at DESC, id ASC
           ) AS rn
    FROM concepts
)
DELETE FROM concepts
WHERE id IN (SELECT id FROM ranked WHERE rn > 1)
""")

_CREATE_UNIQUE_INDEX = text(
    "CREATE UNIQUE INDEX uk_concepts_user_name ON concepts (user_id, name)"
)

_DROP_UNIQUE_INDEX = text(
    "DROP INDEX IF EXISTS uk_concepts_user_name"
)


def upgrade() -> None:
    # Step 1: re-point memory_cards to survivors
    op.execute(_REPOINT_MEMORY_CARDS)
    # Step 2: re-point concept_source_links to survivors
    op.execute(_REPOINT_CONCEPT_SOURCE_LINKS)
    # Step 3: delete duplicate loser rows
    op.execute(_DELETE_LOSERS)
    # Step 4: enforce uniqueness at the database level
    op.create_index(
        "uk_concepts_user_name",
        "concepts",
        ["user_id", "name"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uk_concepts_user_name", table_name="concepts")
