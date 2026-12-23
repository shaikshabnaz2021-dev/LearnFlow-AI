# LearnFlow AI - Cross-Tenant Isolation Tests for Memory
# MERGE-BLOCKING: All tests must pass for merge


import pytest

pytestmark = pytest.mark.asyncio


class TestMemoryCardRepositoryCrossTenant:
    """Cross-tenant isolation tests for MemoryCardRepository - MERGE BLOCKING"""

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_read_user_b_card(
        self, memory_card_repo, test_user_id, another_user_id, cross_tenant_cards
    ):
        card_b = cross_tenant_cards["user_b"][0]
        result = await memory_card_repo.get_by_id(card_b.id, test_user_id)
        assert result is None

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_list_user_b_cards(
        self, memory_card_repo, test_user_id, another_user_id, cross_tenant_cards
    ):
        results = await memory_card_repo.list(test_user_id)
        assert len(results) == 3  # Only user_a's cards
        for card in results:
            assert card.user_id == str(test_user_id)

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_update_user_b_card(
        self, memory_card_repo, test_user_id, another_user_id, cross_tenant_cards
    ):
        card_b = cross_tenant_cards["user_b"][0]
        result = await memory_card_repo.update(card_b.id, test_user_id, {"status": "buried"})
        assert result is None

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_delete_user_b_card(
        self, memory_card_repo, test_user_id, another_user_id, cross_tenant_cards
    ):
        card_b = cross_tenant_cards["user_b"][0]
        result = await memory_card_repo.delete(card_b.id, test_user_id)
        assert result is False

    @pytest.mark.cross_tenant
    async def test_review_submission_cross_tenant_blocked(
        self, review_log_repo, test_user_id, another_user_id, cross_tenant_cards
    ):
        """User A tries to submit review for User B's card - should fail."""
        card_b = cross_tenant_cards["user_b"][0]
        with pytest.raises(Exception):  # RLS prevents insert
            await review_log_repo.create_review(
                card_id=card_b.id,
                user_id=test_user_id,
                rating=3,
            )


class TestReviewLogRepositoryCrossTenant:
    """Cross-tenant isolation tests for ReviewLogRepository - MERGE BLOCKING"""

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_read_user_b_reviews(
        self, review_log_repo, test_user_id, another_user_id, cross_tenant_reviews
    ):
        results = await review_log_repo.list_by_user(test_user_id)
        assert len(results) == 3  # Only user_a's reviews
        for review in results:
            assert review.user_id == str(test_user_id)

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_read_user_b_review_by_id(
        self, review_log_repo, test_user_id, another_user_id, cross_tenant_reviews
    ):
        review_b = cross_tenant_reviews["user_b"][0]
        result = await review_log_repo.get_by_id(review_b.id, test_user_id)
        assert result is None
