# Integration test: OD-6 migration SQL — concept deduplication
#
# Verifies the upgrade/downgrade SQL from Alembic revision 013 against a
# disposable local database.  This test does NOT call alembic upgrade head
# and does NOT modify any shared database.
#
# Running requires a prepared learnflow_test database:
#   DATABASE_URL=postgresql+asyncpg://test:test@localhost:5432/learnflow_test
#
# Results are recorded in:
#   .agents/tasks/le18-ke-closure/evidence/od6-migration-test.md
#
# The test is marked pytest.mark.integration and is SKIPPED by the unit gate
# (pytest tests/unit -q).

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

pytestmark = pytest.mark.integration

# ---------------------------------------------------------------------------
# SQL constants — identical to the SQL in
#   alembic/versions/20261219_013_concept_dedup_unique_index.py
# (inlined here because alembic/versions/ has no __init__.py and is not on
# the import path; the revision file remains the canonical source of truth)
# ---------------------------------------------------------------------------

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

_CREATE_UNIQUE_INDEX = text("CREATE UNIQUE INDEX uk_concepts_user_name ON concepts (user_id, name)")

_DROP_UNIQUE_INDEX = text("DROP INDEX IF EXISTS uk_concepts_user_name")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(tz=UTC)


async def _ensure_user(session, user_id: uuid.UUID) -> None:
    """Ensure test user exists in DB."""
    ts = _now()
    await session.execute(
        text("""
        INSERT INTO users (id, email, timezone, locale, weekly_time_budget_minutes,
                          learning_goals, interests, preferred_depth, created_at, updated_at, is_active)
        VALUES (:uid, :email, 'UTC', 'en-IN', 300, '[]'::jsonb, '[]'::jsonb, 'standard', :ts, :ts, true)
        ON CONFLICT (id) DO NOTHING
    """),
        {"uid": user_id, "email": f"{user_id}@test.local", "ts": ts},
    )


async def _insert_concept(
    session,
    user_id: uuid.UUID,
    name: str,
    updated_at: datetime | None = None,
) -> uuid.UUID:
    """Insert a concept row directly (bypasses ORM uniqueness checks)."""
    await _ensure_user(session, user_id)
    concept_id = uuid.uuid4()
    ts = updated_at or _now()
    await session.execute(
        text("""
            INSERT INTO concepts (id, user_id, name, description, difficulty_level,
                                  prerequisites, learning_objectives, tags,
                                  created_at, updated_at)
            VALUES (:id, :user_id, :name, '', 'beginner',
                    '[]'::jsonb, '[]'::jsonb, '[]'::jsonb,
                    :ts, :ts)
        """),
        {"id": concept_id, "user_id": user_id, "name": name, "ts": ts},
    )
    return concept_id


async def _insert_concept_flushed(
    session,
    user_id: uuid.UUID,
    name: str,
    updated_at: datetime | None = None,
) -> uuid.UUID:
    """Insert a concept row and flush in one call (single statement for PT012)."""
    concept_id = await _insert_concept(session, user_id, name, updated_at)
    await session.flush()
    return concept_id


async def _count_concepts(session, user_id: uuid.UUID, name: str) -> int:
    result = await session.execute(
        text("SELECT COUNT(*) FROM concepts WHERE user_id = :uid AND name = :name"),
        {"uid": user_id, "name": name},
    )
    return result.scalar_one()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.integration
async def test_od6_backfill_removes_duplicates(db_session):
    """Backfill SQL removes duplicate concept rows, keeping the latest-updated_at survivor."""
    user_id = uuid.UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
    name = "Machine Learning"

    # Drop unique index if it exists (CI runs alembic upgrade head first)
    await db_session.execute(_DROP_UNIQUE_INDEX)
    await db_session.flush()

    # Insert older duplicate first (loser) then newer (winner)
    older_ts = datetime(2026, 1, 1, tzinfo=UTC)
    newer_ts = datetime(2026, 6, 1, tzinfo=UTC)
    loser_id = await _insert_concept(db_session, user_id, name, updated_at=older_ts)
    winner_id = await _insert_concept(db_session, user_id, name, updated_at=newer_ts)
    await db_session.flush()

    assert await _count_concepts(db_session, user_id, name) == 2, (
        "Pre-condition: two duplicate rows must exist before backfill"
    )

    # Execute backfill steps (FK re-pointing is a no-op when there are no linked rows)
    await db_session.execute(_REPOINT_MEMORY_CARDS)
    await db_session.execute(_REPOINT_CONCEPT_SOURCE_LINKS)
    await db_session.execute(_DELETE_LOSERS)
    await db_session.flush()

    assert await _count_concepts(db_session, user_id, name) == 1, (
        "After backfill: exactly one concept row must remain"
    )

    # Verify the surviving row is the winner (highest updated_at)
    result = await db_session.execute(
        text("SELECT id FROM concepts WHERE user_id = :uid AND name = :name"),
        {"uid": user_id, "name": name},
    )
    surviving_id = result.scalar_one()
    assert surviving_id == winner_id, (
        f"Survivor should be the row with higher updated_at ({winner_id}), "
        f"got {surviving_id} (loser was {loser_id})"
    )


@pytest.mark.integration
async def test_od6_unique_index_prevents_duplicate_insert(db_session):
    """After creating the unique index, inserting a duplicate raises IntegrityError."""
    user_id = uuid.UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")
    name = "Deep Learning"

    # Ensure clean state: drop index if it exists
    await db_session.execute(_DROP_UNIQUE_INDEX)
    await db_session.flush()

    await _insert_concept_flushed(db_session, user_id, name)

    # Create the unique index (upgrade step 4)
    await db_session.execute(_CREATE_UNIQUE_INDEX)
    await db_session.flush()

    # Attempting to insert and flush a duplicate must raise IntegrityError
    with pytest.raises(IntegrityError):
        await _insert_concept_flushed(db_session, user_id, name)


@pytest.mark.integration
async def test_od6_downgrade_allows_duplicate_insert(db_session):
    """After dropping the unique index (downgrade), inserting a duplicate succeeds."""
    user_id = uuid.UUID("cccccccc-cccc-cccc-cccc-cccccccccccc")
    name = "Reinforcement Learning"

    # Ensure clean state: drop index if it exists
    await db_session.execute(_DROP_UNIQUE_INDEX)
    await db_session.flush()

    await _insert_concept_flushed(db_session, user_id, name)

    # Create the index, then drop it (simulate upgrade → downgrade)
    await db_session.execute(_CREATE_UNIQUE_INDEX)
    await db_session.flush()
    await db_session.execute(_DROP_UNIQUE_INDEX)
    await db_session.flush()

    # After downgrade there is no constraint; a duplicate insert must succeed
    await _insert_concept_flushed(db_session, user_id, name)

    assert await _count_concepts(db_session, user_id, name) == 2, (
        "After downgrade: two rows with the same (user_id, name) must be allowed"
    )


@pytest.mark.integration
async def test_od6_backfill_repoints_memory_cards(db_session):
    """Backfill re-points memory_cards.concept_id from loser to winner before deleting loser."""
    user_id = uuid.UUID("dddddddd-dddd-dddd-dddd-dddddddddddd")
    name = "Neural Networks"

    # Drop unique index if it exists (CI runs alembic upgrade head first)
    await db_session.execute(_DROP_UNIQUE_INDEX)
    await db_session.flush()

    older_ts = datetime(2026, 1, 1, tzinfo=UTC)
    newer_ts = datetime(2026, 6, 1, tzinfo=UTC)
    loser_id = await _insert_concept(db_session, user_id, name, updated_at=older_ts)
    winner_id = await _insert_concept(db_session, user_id, name, updated_at=newer_ts)
    await db_session.flush()

    # Insert a memory_cards row referencing the loser concept
    card_id = uuid.uuid4()
    await db_session.execute(
        text("""
            INSERT INTO memory_cards (
                id, user_id, concept_id, front_md, back_md,
                card_type, extra_data, status, fsrs_stability, fsrs_difficulty,
                fsrs_due, fsrs_last_review, fsrs_reps, fsrs_lapses,
                fsrs_scheduled_days, created_at, updated_at
            )
            VALUES (
                :card_id, :user_id, :concept_id,
                'Front', 'Back',
                'basic', '{}'::jsonb, 'new', 0, 0,
                now(), now(), 0, 0,
                0, now(), now()
            )
        """),
        {"card_id": card_id, "user_id": user_id, "concept_id": loser_id},
    )
    await db_session.flush()

    # Run backfill
    await db_session.execute(_REPOINT_MEMORY_CARDS)
    await db_session.execute(_REPOINT_CONCEPT_SOURCE_LINKS)
    await db_session.execute(_DELETE_LOSERS)
    await db_session.flush()

    # The card must now reference the winner
    result = await db_session.execute(
        text("SELECT concept_id FROM memory_cards WHERE id = :card_id"),
        {"card_id": card_id},
    )
    new_concept_id = result.scalar_one()
    assert new_concept_id == winner_id, (
        f"memory_cards.concept_id must be re-pointed to winner {winner_id}; got {new_concept_id}"
    )

    # Loser row must no longer exist
    assert await _count_concepts(db_session, user_id, name) == 1
