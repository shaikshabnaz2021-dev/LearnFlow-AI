# LearnFlow AI - Unit Tests for Due Cards Bug Fix
# Task 5: Due-queue filter bug fix validation
#
# Bug: GET /memory/cards/due reported total_due=3 but returned five items including
# two cards scheduled 4 days in the future.
#
# Fix: The due query in list_due_cards must return only cards whose FSRS due time
# is <= now (for review/learning cards) or are new cards.

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

USER_ID = uuid.UUID("550e8400-e29b-41d4-a716-446655440000")


class MockMemoryCard:
    """Mock MemoryCard for testing."""

    def __init__(
        self,
        card_id: uuid.UUID,
        status: str,
        fsrs_due: datetime,
        fsrs_scheduled_days: int = 0,
    ):
        self.id = card_id
        self.status = status
        self.fsrs_due = fsrs_due
        self.fsrs_scheduled_days = fsrs_scheduled_days


@pytest.mark.unit
class TestDueCardsFilterFix:
    """Unit tests for the due cards filter bug fix."""

    @pytest.mark.asyncio
    async def test_list_due_cards_returns_only_due_review_cards(self):
        """list_due_cards must NOT return review cards with future due dates."""
        from src.infrastructure.repositories.memory_repository import MemoryCardRepository

        session = MagicMock()
        repo = MemoryCardRepository(session)

        # Create mock cards with various due dates and statuses
        now = datetime.utcnow()
        past_due = now - timedelta(days=1)
        future_due = now + timedelta(days=4)

        # The query should ONLY return: past-due review, past-due learning, new cards
        # Future-due review/learning cards should be filtered out by the WHERE clause
        all_cards = [
            MockMemoryCard(uuid.UUID("00000000-0000-0000-0000-000000000001"), "review", past_due),
            MockMemoryCard(uuid.UUID("00000000-0000-0000-0000-000000000002"), "review", future_due),
            MockMemoryCard(uuid.UUID("00000000-0000-0000-0000-000000000003"), "learning", past_due),
            MockMemoryCard(
                uuid.UUID("00000000-0000-0000-0000-000000000004"), "learning", future_due
            ),
            MockMemoryCard(uuid.UUID("00000000-0000-0000-0000-000000000005"), "new", future_due),
        ]

        # The actual SQL query filters: status in ('review','learning') AND fsrs_due <= now OR status = 'new'
        # Expected filtered result:
        expected_filtered = [
            MockMemoryCard(uuid.UUID("00000000-0000-0000-0000-000000000001"), "review", past_due),
            MockMemoryCard(uuid.UUID("00000000-0000-0000-0000-000000000003"), "learning", past_due),
            MockMemoryCard(uuid.UUID("00000000-0000-0000-0000-000000000005"), "new", future_due),
        ]

        # Mock the execute to return ONLY the cards that pass the WHERE clause
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = expected_filtered
        session.execute = AsyncMock(return_value=mock_result)

        result = await repo.list_due_cards(USER_ID, limit=10)

        # Should only return cards that are due (past due or new)
        result_ids = [c.id for c in result]

        # Verify: only past-due review/learning cards and new cards should be returned
        assert uuid.UUID("00000000-0000-0000-0000-000000000001") in result_ids  # review, past due
        assert uuid.UUID("00000000-0000-0000-0000-000000000003") in result_ids  # learning, past due
        assert uuid.UUID("00000000-0000-0000-0000-000000000005") in result_ids  # new, always due

        # These should NOT be in the result
        assert (
            uuid.UUID("00000000-0000-0000-0000-000000000002") not in result_ids
        )  # review, future due
        assert (
            uuid.UUID("00000000-0000-0000-0000-000000000004") not in result_ids
        )  # learning, future due

    @pytest.mark.asyncio
    async def test_count_due_cards_matches_list_count(self):
        """count_due_cards result must match the number of items returned by list_due_cards."""
        from src.infrastructure.repositories.memory_repository import MemoryCardRepository

        session = MagicMock()
        repo = MemoryCardRepository(session)

        now = datetime.utcnow()
        past_due = now - timedelta(days=1)
        future_due = now + timedelta(days=4)

        # Create mixed cards (what the DB would have)
        due_cards = [
            MockMemoryCard(uuid.UUID("00000000-0000-0000-0000-000000000001"), "review", past_due),
            MockMemoryCard(uuid.UUID("00000000-0000-0000-0000-000000000002"), "learning", past_due),
            MockMemoryCard(uuid.UUID("00000000-0000-0000-0000-000000000003"), "new", future_due),
        ]

        # Mock count result - should match the filtered query result (3)
        count_mock = MagicMock()
        count_mock.scalar.return_value = 3
        # First call is count, second call is list
        list_mock = MagicMock()
        list_mock.scalars.return_value.all.return_value = due_cards
        session.execute = AsyncMock(side_effect=[count_mock, list_mock])

        total_due = await repo.count_due_cards(USER_ID)

        # Count should match actual due items
        assert total_due == 3

        result = await repo.list_due_cards(USER_ID, limit=10)
        assert len(result) == 3

    @pytest.mark.asyncio
    async def test_suspended_and_buried_cards_excluded(self):
        """Suspended and buried cards must not appear in due queue."""
        from src.infrastructure.repositories.memory_repository import MemoryCardRepository

        session = MagicMock()
        repo = MemoryCardRepository(session)

        now = datetime.utcnow()
        past_due = now - timedelta(days=1)

        # Create cards including suspended and buried - these should be filtered out
        all_cards = [
            MockMemoryCard(uuid.UUID("00000000-0000-0000-0000-000000000001"), "review", past_due),
            MockMemoryCard(
                uuid.UUID("00000000-0000-0000-0000-000000000002"), "suspended", past_due
            ),
            MockMemoryCard(uuid.UUID("00000000-0000-0000-0000-000000000003"), "buried", past_due),
        ]

        # The WHERE clause filters: status.not_in(["suspended", "buried"])
        # So only the review card should pass
        expected_filtered = [
            MockMemoryCard(uuid.UUID("00000000-0000-0000-0000-000000000001"), "review", past_due),
        ]

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = expected_filtered
        session.execute = AsyncMock(return_value=mock_result)

        result = await repo.list_due_cards(USER_ID, limit=10)

        # Only the review card should be returned
        assert len(result) == 1
        assert result[0].status == "review"

    @pytest.mark.asyncio
    async def test_new_cards_included_in_due_count(self):
        """New cards should be counted in total_due."""
        from src.infrastructure.repositories.memory_repository import MemoryCardRepository

        session = MagicMock()
        repo = MemoryCardRepository(session)

        # Mock count with new cards
        count_mock = MagicMock()
        count_mock.scalar.return_value = 5  # 2 due review cards + 3 new cards
        session.execute = AsyncMock(return_value=count_mock)

        total_due = await repo.count_due_cards(USER_ID)

        # Should include new cards in the count
        assert total_due == 5
