# LearnFlow AI - P1 Skills Unit Tests
# Tests for P1 skills: mindmap, infographic, exercise generation, evaluation

import json
from unittest.mock import AsyncMock, Mock, patch

import pytest

pytestmark = pytest.mark.unit


class TestMindmapGenerator:
    """Test mind map generation skill."""

    @pytest.mark.asyncio
    async def test_mindmap_generation_interface(self):
        from src.skills.generate_mindmap.extractor import MindmapGenerator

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
        from src.skills.generate_mindmap.extractor import MindmapGenerator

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


class TestInfographicGenerator:
    """Test infographic generation skill."""

    @pytest.mark.asyncio
    async def test_infographic_panels_count(self):
        from src.skills.generate_infographic.extractor import InfographicGenerator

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


class TestExerciseGenerator:
    """Test exercise generation skill."""

    @pytest.mark.asyncio
    async def test_exercise_types(self):
        from src.skills.generate_exercise.extractor import ExerciseGenerator

        generator = ExerciseGenerator()

        # Test all supported exercise types
        for ex_type in ["scenario", "coding", "essay", "mcq", "project"]:
            assert ex_type in generator.EXERCISE_PROMPTS

    @pytest.mark.asyncio
    async def test_exercise_generation_interface(self):
        from src.skills.generate_exercise.extractor import ExerciseGenerator

        generator = ExerciseGenerator()

        # Test that invalid exercise type is rejected (either by Pydantic
        # schema validation or by the generator's own guard)
        with pytest.raises((ValueError, Exception)):
            await generator.generate(
                {
                    "concept_id": "test",
                    "concept_name": "Test",
                    "concept_definition": "Test def",
                    "exercise_type": "invalid_type",
                }
            )


class TestExerciseEvaluator:
    """Test exercise evaluation skill."""

    @pytest.mark.asyncio
    async def test_evaluation_interface(self):
        from src.skills.evaluate_exercise.extractor import ExerciseEvaluator

        evaluator = ExerciseEvaluator()

        # Test input validation
        with pytest.raises(Exception):
            await evaluator.evaluate(
                {
                    "exercise_id": "test",
                    "exercise_type": "scenario",
                    "rubric": {},  # Missing criteria
                    "answer": {},
                }
            )

    @pytest.mark.asyncio
    async def test_evaluation_scoring(self):
        from src.skills.evaluate_exercise.extractor import ExerciseEvaluator

        evaluator = ExerciseEvaluator()

        # Mock model gateway
        with patch.object(evaluator, "_get_model_gateway") as mock_gateway:
            mock_gateway.return_value.complete = AsyncMock(
                return_value=Mock(
                    content=json.dumps(
                        {
                            "evaluation": {
                                "criteria": [
                                    {
                                        "criterion_name": "Concept Application",
                                        "score": 0.8,
                                        "feedback": "Good",
                                        "weight": 0.4,
                                    },
                                    {
                                        "criterion_name": "Problem Analysis",
                                        "score": 0.7,
                                        "feedback": "Good",
                                        "weight": 0.3,
                                    },
                                    {
                                        "criterion_name": "Solution Quality",
                                        "score": 0.6,
                                        "feedback": "OK",
                                        "weight": 0.3,
                                    },
                                ],
                                "total_score": 0.73,
                                "passing_score": 0.7,
                                "passed": True,
                            },
                            "mastery_delta": 0.1,
                            "passed": True,
                            "feedback_md": "## Evaluation\\n\\n**Total Score:** 0.73 (Pass)",
                        }
                    )
                )
            )

            result = await evaluator.evaluate(
                {
                    "exercise_id": "test-id",
                    "exercise_type": "scenario",
                    "rubric": {
                        "criteria": [
                            {
                                "name": "Concept Application",
                                "weight": 0.4,
                                "description": "Apply concept",
                            },
                            {
                                "name": "Problem Analysis",
                                "weight": 0.3,
                                "description": "Analyze problem",
                            },
                            {
                                "name": "Solution Quality",
                                "weight": 0.3,
                                "description": "Solution quality",
                            },
                        ],
                        "passing_score": 0.7,
                    },
                    "answer": {"analysis": "test", "solution": "test", "reasoning": "test"},
                    "rubric": {
                        "criteria": [
                            {"name": "Concept Application", "weight": 0.4},
                            {"name": "Problem Analysis", "weight": 0.3},
                            {"name": "Solution Quality", "weight": 0.3},
                        ],
                        "passing_score": 0.7,
                    },
                }
            )

            assert result["passed"] is True
            assert result["evaluation"]["total_score"] >= 0.7


# Pytest configuration
def pytest_configure(config):
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "golden: Golden evaluation tests")
    config.addinivalue_line("markers", "p1: P1 feature tests")
    config.addinivalue_line("markers", "cross_tenant: Cross-tenant isolation tests")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "p1"])
