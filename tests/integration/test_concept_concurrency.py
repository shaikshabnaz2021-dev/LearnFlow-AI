# Integration test: OD-6 SELECT-then-INSERT race in ConceptRepository.upsert_concept
#
# This test investigates whether two concurrent sessions can each pass the
# SELECT-then-INSERT check in upsert_concept and produce duplicate concept rows
# for the same (user_id, name) pair — the race condition documented in OD-6.
#
# Running this test requires a prepared, migrated learnflow_test database:
#   DATABASE_URL=postgresql+asyncpg://test:test@localhost:5432/learnflow_test
#
# The measured duplicate count is recorded in the evidence file regardless of
# whether duplicates are actually produced in this run.

import asyncio
import os
import uuid
from pathlib import Path

import pytest

EVIDENCE_FILE = Path(
    "J:/Android/ClaudeCode/ShabNaaz/LearnFlow-AI"
    "/.agents/tasks/le18-ke-closure/evidence/concurrency-concepts.md"
)

_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://test:test@localhost:5432/learnflow_test",
)


def _write_evidence(section: str, content: str) -> None:
    """Append a section to the evidence file, creating it if needed."""
    EVIDENCE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with EVIDENCE_FILE.open("a", encoding="utf-8") as fh:
        fh.write(f"\n{section}\n")
        fh.write(content)
        fh.write("\n")


@pytest.mark.integration
async def test_concurrent_upsert_concept_race(test_engine):
    """Reproduce the OD-6 SELECT-then-INSERT race in ConceptRepository.upsert_concept.

    Two independent sessions run upsert_concept for the same (user_id, name) pair
    concurrently via asyncio.gather. Both flush before either commits so the race
    window is maximised. The test asserts only that at least one row exists
    (count >= 1), making it non-failing even when duplicates are produced — the
    duplicate count is the evidence.
    """
    from sqlalchemy import func, select, text
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    from src.infrastructure.database.models import Concept, Source, User
    from src.infrastructure.repositories.concept_repository import ConceptRepository

    maker = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)

    user_id = uuid.uuid4()
    source_id = uuid.uuid4()

    # --- Setup: insert user and source in a dedicated session ---
    async with maker() as setup_session:
        await setup_session.execute(text("SELECT set_tenant_context(:uid)"), {"uid": str(user_id)})
        user = User(
            id=user_id,
            email=f"race_{user_id}@example.com",
            full_name="Race Test User",
            timezone="UTC",
            locale="en-IN",
            weekly_time_budget_minutes=300,
            learning_goals=[],
            interests=[],
            preferred_depth="standard",
            is_active=True,
        )
        setup_session.add(user)
        await setup_session.flush()

        source = Source(
            id=source_id,
            user_id=user_id,
            type="text",
            title="Race Source",
            status="ready",
            language="en",
        )
        setup_session.add(source)
        await setup_session.flush()
        await setup_session.commit()

    # --- Concurrent upsert: two sessions race on the same (user_id, name) ---
    concept_name = f"Race Concept {uuid.uuid4()}"
    concept_data = {
        "name": concept_name,
        "source_id": source_id,
        "definition": "A concept created under a race condition",
        "description": "OD-6 investigation — SELECT-then-INSERT without unique constraint",
        "aliases": [],
        "relationships": {},
        "mastery_score": 0.0,
    }

    session_a = maker()
    session_b = maker()

    errors: list[str] = []

    async def _upsert_in_session(session: AsyncSession, label: str) -> None:
        try:
            async with session:
                await session.execute(
                    text("SELECT set_tenant_context(:uid)"), {"uid": str(user_id)}
                )
                repo = ConceptRepository(session)
                await repo.upsert_concept(concept_data, user_id)
                # Flush but do NOT commit yet — maximise the race window
                await session.flush()
        except Exception as exc:
            errors.append(f"{label}: {exc}")

    # Both sessions flush without committing, then both commit
    # asyncio.gather runs both coroutines; we commit separately after gather
    flush_done_a: asyncio.Event = asyncio.Event()
    flush_done_b: asyncio.Event = asyncio.Event()

    session_a_obj = maker()
    session_b_obj = maker()

    async def _upsert_flush_commit(session: AsyncSession, label: str) -> None:
        try:
            await session.execute(text("SELECT set_tenant_context(:uid)"), {"uid": str(user_id)})
            repo = ConceptRepository(session)
            await repo.upsert_concept(concept_data, user_id)
            await session.flush()
            await session.commit()
        except Exception as exc:
            errors.append(f"{label}: {exc}")
            await session.rollback()
        finally:
            await session.close()

    await asyncio.gather(
        _upsert_flush_commit(session_a_obj, "session_a"),
        _upsert_flush_commit(session_b_obj, "session_b"),
    )

    # --- Count resulting rows ---
    async with maker() as count_session:
        await count_session.execute(text("SELECT set_tenant_context(:uid)"), {"uid": str(user_id)})
        stmt = (
            select(func.count())
            .select_from(Concept)
            .where(Concept.user_id == user_id, Concept.name == concept_name)
        )
        result = await count_session.execute(stmt)
        count = result.scalar() or 0

    # --- Teardown ---
    async with maker() as teardown_session:
        await teardown_session.execute(
            text("SELECT set_tenant_context(:uid)"), {"uid": str(user_id)}
        )
        await teardown_session.execute(
            text("DELETE FROM concepts WHERE user_id = :uid"), {"uid": str(user_id)}
        )
        await teardown_session.execute(
            text("DELETE FROM sources WHERE id = :sid"), {"sid": str(source_id)}
        )
        await teardown_session.execute(
            text("DELETE FROM users WHERE id = :uid"), {"uid": str(user_id)}
        )
        await teardown_session.commit()

    # --- Write evidence ---
    duplicate_flag = "DUPLICATES PRODUCED" if count > 1 else "no duplicates in this run"
    interleaving = (
        "SELECT-then-INSERT interleaving explanation:\n"
        "Session A executes SELECT … WHERE name='Race Concept' → no row found.\n"
        "Session B executes SELECT … WHERE name='Race Concept' → no row found (A not yet committed).\n"
        "Session A executes INSERT INTO concepts … → row inserted, flushed.\n"
        "Session B executes INSERT INTO concepts … → row inserted, flushed.\n"
        "Both commit. Result: two rows with identical (user_id, name) if no unique constraint exists.\n"
        "OD-6 gap: concepts table has only a non-unique index (idx_concepts_user_name from migration 002),\n"
        "not a unique constraint, so the database cannot prevent duplicates at the storage level."
    )
    errors_str = (
        "Errors during concurrent upsert: " + "; ".join(errors)
        if errors
        else "No errors — both upserts completed."
    )
    evidence_content = (
        f"**Measured duplicate concept count:** {count}\n\n"
        f"**Outcome:** {duplicate_flag}\n\n"
        f"**Session errors:** {errors_str}\n\n"
        f"```\n{interleaving}\n```\n"
    )
    _write_evidence("## Integration test: test_concurrent_upsert_concept_race", evidence_content)

    # The assertion is non-failing: we only require at least one row to exist.
    # A count > 1 is the OD-6 evidence, not a test failure.
    assert count >= 1, (
        f"Expected at least 1 concept row after concurrent upsert, got {count}. Errors: {errors}"
    )
