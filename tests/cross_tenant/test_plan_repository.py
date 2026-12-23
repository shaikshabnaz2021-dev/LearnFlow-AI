# LearnFlow AI - Cross-Tenant Isolation Tests for Plans
# MERGE-BLOCKING: All tests must pass for merge


import pytest

pytestmark = pytest.mark.asyncio


class TestStudyPlanRepositoryCrossTenant:
    """Cross-tenant isolation tests for StudyPlanRepository - MERGE BLOCKING"""

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_read_user_b_plan(
        self, study_plan_repo, test_user_id, another_user_id, cross_tenant_plans
    ):
        plan_b = cross_tenant_plans["user_b"][0]
        result = await study_plan_repo.get_by_id(plan_b.id, test_user_id)
        assert result is None

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_list_user_b_plans(
        self, study_plan_repo, test_user_id, another_user_id, cross_tenant_plans
    ):
        results = await study_plan_repo.list(test_user_id)
        assert len(results) == 2  # Only user_a's plans
        for plan in results:
            assert plan.user_id == str(test_user_id)

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_update_user_b_plan(
        self, study_plan_repo, test_user_id, another_user_id, cross_tenant_plans
    ):
        plan_b = cross_tenant_plans["user_b"][0]
        result = await study_plan_repo.update(plan_b.id, test_user_id, {"name": "Hacked"})
        assert result is None

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_delete_user_b_plan(
        self, study_plan_repo, test_user_id, another_user_id, cross_tenant_plans
    ):
        plan_b = cross_tenant_plans["user_b"][0]
        result = await study_plan_repo.delete(plan_b.id, test_user_id)
        assert result is False


class TestPlanItemRepositoryCrossTenant:
    """Cross-tenant isolation tests for PlanItemRepository - MERGE BLOCKING"""

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_read_user_b_plan_item(
        self, plan_item_repo, test_user_id, another_user_id, cross_tenant_plan_items
    ):
        item_b = cross_tenant_plan_items["user_b"][0]
        result = await plan_item_repo.get_by_id(item_b.id, test_user_id)
        assert result is None

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_list_user_b_plan_items(
        self, plan_item_repo, test_user_id, another_user_id, cross_tenant_plan_items
    ):
        results = await plan_item_repo.list(test_user_id)
        assert len(results) == 2  # Only user_a's items
        for item in results:
            assert item.user_id == str(test_user_id)

    @pytest.mark.cross_tenant
    async def test_user_a_cannot_update_user_b_plan_item(
        self, plan_item_repo, test_user_id, another_user_id, cross_tenant_plan_items
    ):
        item_b = cross_tenant_plan_items["user_b"][0]
        result = await plan_item_repo.update(item_b.id, test_user_id, {"status": "skipped"})
        assert result is None
