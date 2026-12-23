# LearnFlow AI - Cross-Tenant Isolation Tests
# MERGE-BLOCKING: All tests must pass for merge


import pytest

pytestmark = pytest.mark.asyncio


class TestSourceRepositoryCrossTenant:
    """Cross-tenant isolation tests for SourceRepository - MERGE BLOCKING"""

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_read_user_b_source(
        self, source_repo, test_user_id, another_user_id, cross_tenant_sources
    ):
        """User A tries to read User B's source - should return None (404)."""
        source_b = cross_tenant_sources["user_b"][0]
        result = await source_repo.get_by_id(source_b.id, test_user_id)
        assert result is None  # RLS hides existence

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_list_user_b_sources(
        self, source_repo, test_user_id, another_user_id, cross_tenant_sources
    ):
        """User A lists sources - should only see own sources."""
        results = await source_repo.list_paginated(test_user_id)
        # Should only see user_a's sources (3), not user_b's (3)
        assert len(results[0]) == 3
        for source in results[0]:
            assert source.user_id == str(test_user_id)

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_update_user_b_source(
        self, source_repo, test_user_id, another_user_id, cross_tenant_sources
    ):
        """User A tries to update User B's source - should fail."""
        source_b = cross_tenant_sources["user_b"][0]
        result = await source_repo.update(source_b.id, test_user_id, {"title": "Hacked"})
        assert result is None  # RLS prevents update

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_delete_user_b_source(
        self, source_repo, test_user_id, another_user_id, cross_tenant_sources
    ):
        """User A tries to delete User B's source - should fail."""
        source_b = cross_tenant_sources["user_b"][0]
        result = await source_repo.delete(source_b.id, test_user_id)
        assert result is False  # RLS prevents delete

    @pytest.mark.cross_tenant
    async def test_create_sets_correct_user_id(self, source_repo, test_user_id):
        """Created source should have correct user_id."""
        from src.infrastructure.database.models import Source

        source = Source(
            user_id=test_user_id,
            type="text",
            title="Test Create",
            status="ready",
        )
        created = await source_repo.create(source)
        assert created.user_id == test_user_id

    @pytest.mark.cross_tenant
    async def test_user_b_cannot_read_user_a_source(
        self, source_repo, test_user_id, another_user_id, cross_tenant_sources
    ):
        """Symmetric test: User B cannot read User A's source."""
        source_a = cross_tenant_sources["user_a"][0]
        result = await source_repo.get_by_id(source_a.id, another_user_id)
        assert result is None
