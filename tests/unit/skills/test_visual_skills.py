# LearnFlow AI - Visual Skills Unit Tests
# Tests for P1 Visual Learning Studio skills

import json
from unittest.mock import AsyncMock, Mock, patch

import pytest

from src.skills.generate_infographic.extractor import InfographicGenerator
from src.skills.generate_mindmap.extractor import MindmapGenerator

pytestmark = pytest.mark.unit


class TestMindmapGenerator:
    """Test mind map generation skill (P1)."""

    @pytest.mark.asyncio
    async def test_mindmap_generation_interface(self):

        generator = MindmapGenerator()

        # Test input validation
        with pytest.raises(ValueError, match="No concepts provided"):
            await generator.generate(
                {
                    "concepts": [],
                    "source_title": "Test",
                }
            )

    @pytest.mark.asyncio
    async def test_mindmap_hierarchy_building(self):

        generator = MindmapGenerator()

        concepts = [
            {
                "id": "c1",
                "name": "ML",
                "definition": "AI that learns",
                "relationships": {"c2": "contains"},
                "mastery_score": 0.8,
            },
            {
                "id": "c2",
                "name": "Supervised",
                "definition": "Labeled data",
                "relationships": {"c1": "part_of"},
                "mastery_score": 0.7,
            },
        ]

        hierarchy = generator._build_concept_hierarchy(concepts)
        assert "root_id" in hierarchy
        assert "children" in hierarchy
        assert "id_to_name" in hierarchy

    @pytest.mark.asyncio
    async def test_mermaid_generation(self):

        generator = MindmapGenerator()

        nodes = [
            {"id": "root", "label": "ML", "parent_id": None, "level": 0},
            {"id": "c1", "label": "Supervised", "parent_id": "root", "level": 1},
        ]
        edges = [
            {"source": "root", "target": "c1", "label": "contains"},
        ]

        mermaid = generator._generate_mermaid_from_structure(nodes, edges)
        assert "mindmap" in mermaid
        assert "ML" in mermaid
        assert "Supervised" in mermaid


class TestInfographicGenerator:
    """Test infographic generation skill (P1)."""

    @pytest.mark.asyncio
    async def test_infographic_panels_count(self):

        generator = InfographicGenerator()

        # Test that exactly 6 panels are generated
        concept_sets = [
            {
                "concept_id": f"c{i}",
                "name": f"Concept {i}",
                "key_points": ["Point 1"],
                "visual_type": "concept_map",
                "priority": i + 1,  # priority >= 1 required by schema
            }
            for i in range(4)  # Only 4 provided, should pad to 6
        ]

        # Mock the model gateway call
        with patch.object(InfographicGenerator, "_get_model_gateway") as mock_gateway:
            mock_gateway.return_value.complete = AsyncMock(
                return_value=Mock(
                    content=json.dumps(
                        {
                            "infographic_panels": [
                                {
                                    "panel_index": i,
                                    "title": f"Panel {i}",
                                    "visual_type": "concept_map",
                                    "mermaid_code": "mindmap",
                                    "content_summary": "Summary",
                                }
                                for i in range(6)
                            ],
                            "layout": {"grid": "2x3", "theme": "educational"},
                            "metadata": {},
                        }
                    )
                )
            )

            result = await generator.generate(
                {
                    "concept_sets": concept_sets,
                    "source_title": "Test",
                    "theme": "educational",
                }
            )

            assert len(result["infographic_panels"]) == 6
            assert result["layout"]["grid"] == "2x3"

    @pytest.mark.asyncio
    async def test_default_mermaid_generation(self):

        generator = InfographicGenerator()

        for vt in ["process", "comparison", "timeline", "hierarchy", "statistics", "concept_map"]:
            mermaid = generator._generate_default_mermaid(vt)
            assert (
                "flowchart" in mermaid
                or "graph" in mermaid
                or "timeline" in mermaid
                or "mindmap" in mermaid
                or "pie" in mermaid
            )


class TestFeatureFlags:
    """Test feature flag system for P1."""

    @pytest.mark.asyncio
    async def test_feature_flag_initialization(self):
        from src.infrastructure.feature_flags.service import FeatureFlagService

        service = FeatureFlagService()
        await service.initialize()

        # Check P1 flags exist
        assert "visual_studio" in service._flags
        assert "application_coach" in service._flags
        assert "expanded_analytics" in service._flags
        assert "dark_mode" in service._flags

    @pytest.mark.asyncio
    async def test_feature_flag_user_opt_in(self):
        from unittest.mock import patch
        from uuid import UUID

        from src.infrastructure.feature_flags.service import FeatureFlagService, FeatureFlagStatus

        # Patch REDIS_URL to empty so the unit test does not load live Redis state
        with patch("src.infrastructure.feature_flags.service.settings") as mock_settings:
            mock_settings.REDIS_URL = ""
            service = FeatureFlagService()
            await service.initialize()

        test_user = UUID("550e8400-e29b-41d4-a716-446655440000")

        # Test default state (disabled — visual_studio starts GRADUAL_ROLLOUT rollout_percentage=0)
        assert not service.is_enabled("visual_studio", test_user)

        # Enable for specific user
        await service.set_flag_status("visual_studio", FeatureFlagStatus.USER_OPT_IN)
        await service.add_user_to_flag("visual_studio", test_user)
        assert service.is_enabled("visual_studio", test_user)

    @pytest.mark.asyncio
    async def test_feature_flag_gradual_rollout(self):
        from unittest.mock import patch
        from uuid import UUID

        from src.infrastructure.feature_flags.service import FeatureFlagService, FeatureFlagStatus

        with patch("src.infrastructure.feature_flags.service.settings") as mock_settings:
            mock_settings.REDIS_URL = ""
            service = FeatureFlagService()
            await service.initialize()

        test_user = UUID("550e8400-e29b-41d4-a716-446655440000")

        # Test gradual rollout
        await service.set_flag_status(
            "application_coach", FeatureFlagStatus.GRADUAL_ROLLOUT, rollout_percentage=50
        )
        # With consistent hashing, same user gets same result
        enabled_1 = service.is_enabled("application_coach", test_user)
        enabled_2 = service.is_enabled("application_coach", test_user)
        assert enabled_1 == enabled_2  # Deterministic


# Pytest configuration
def pytest_configure(config):
    config.addinivalue_line("markers", "p1: P1 feature tests")
    config.addinivalue_line("markers", "visual: Visual Studio tests")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "p1"])
