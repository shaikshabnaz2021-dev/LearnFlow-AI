# LearnFlow AI - Exercise Service
# Application service for exercise generation and evaluation (P1+P2)
import uuid
from datetime import datetime
from typing import Any

from src.shared import get_logger
from src.shared.exceptions import InternalError
from src.skills.evaluate_exercise.extractor import ExerciseEvaluator
from src.skills.generate_exercise.extractor import ExerciseGenerator

logger = get_logger("exercise_service")


class ExerciseService:
    """Application service for exercise generation and evaluation (P1+P2)."""

    def __init__(self):
        self.exercise_generator = ExerciseGenerator()
        self.exercise_evaluator = ExerciseEvaluator()

    async def generate_exercise(
        self,
        user_id: str,
        concept_id: str,
        exercise_type: str = "scenario",
        difficulty: str = "beginner",
        context: str = "",
    ) -> dict[str, Any]:
        """Generate an applied exercise with rubric (P1+P2)."""
        logger.info(
            "Generating exercise",
            user_id=user_id,
            concept_id=concept_id,
            exercise_type=exercise_type,
            difficulty=difficulty,
        )

        try:
            # Get concept details (would come from repository in production)
            concept_name = "Sample Concept"  # Would fetch from DB
            concept_definition = "Sample definition"  # Would fetch from DB

            # Generate exercise using skill
            generator = ExerciseGenerator()
            result = await generator.generate(
                {
                    "concept_id": concept_id,
                    "concept_name": concept_name,
                    "concept_definition": concept_definition,
                    "exercise_type": exercise_type,
                    "difficulty": difficulty,
                    "context": context,
                    "model_id": "gpt-4o-mini",
                }
            )

            return {
                "id": str(uuid.uuid4()),
                "exercise_type": exercise_type,
                "prompt_md": result.get("prompt_md", ""),
                "rubric": result.get("rubric", {}),
                "difficulty": difficulty,
                "expected_answer_shape": result.get("expected_answer_shape", {}),
                "concept_id": concept_id,
                "created_at": datetime.utcnow().isoformat(),
            }

        except Exception as e:
            logger.error("Exercise generation failed", error=str(e))
            raise InternalError(f"Exercise generation failed: {e!s}")

    async def submit_attempt(
        self,
        exercise_id: str,
        user_id: str,
        answer: dict[str, Any],
    ) -> dict[str, Any]:
        """Submit and evaluate an exercise attempt."""
        logger.info("Evaluating exercise attempt", exercise_id=exercise_id, user_id=user_id)

        try:
            # Get exercise details (would fetch from DB)
            exercise = {
                "id": exercise_id,
                "exercise_type": "scenario",
                "rubric": {
                    "criteria": [
                        {"name": "Concept Application", "weight": 0.4},
                        {"name": "Problem Analysis", "weight": 0.3},
                        {"name": "Solution Quality", "weight": 0.3},
                    ],
                    "passing_score": 0.7,
                },
            }

            # Evaluate attempt using skill
            evaluator = ExerciseEvaluator()
            result = await evaluator.evaluate(
                {
                    "exercise_id": exercise_id,
                    "exercise_type": "scenario",
                    "rubric": exercise["rubric"],
                    "answer": {},  # Would come from request
                    "model_id": "gpt-4o-mini",
                }
            )

            return {
                "id": str(uuid.uuid4()),
                "exercise_id": exercise_id,
                "answer": {},
                "evaluation": result.get("evaluation", {}),
                "mastery_delta": result.get("mastery_delta", 0.0),
                "attempted_at": datetime.utcnow().isoformat(),
                "duration_seconds": None,
            }

        except Exception as e:
            logger.error("Exercise evaluation failed", error=str(e))
            raise InternalError(f"Exercise evaluation failed: {e!s}")

    async def list_exercises(
        self,
        user_id: str,
        cursor: str | None = None,
        limit: int = 20,
        exercise_type: str | None = None,
        difficulty: str | None = None,
    ) -> dict[str, Any]:
        """List user's exercises with pagination and filtering."""
        # TODO: Implement actual repository query
        return {
            "items": [],
            "pagination": {
                "next_cursor": None,
                "prev_cursor": None,
                "limit": limit,
                "has_more": False,
            },
        }

    async def get_exercise(self, exercise_id: str, user_id: str) -> dict[str, Any]:
        """Get exercise by ID."""
        # TODO: Implement actual repository query
        raise NotImplementedError("Get exercise not implemented")

    async def get_exercise_difficulty_levels(self) -> dict[str, Any]:
        """Get available exercise difficulty levels (P2)."""
        return {
            "levels": [
                {
                    "id": "beginner",
                    "name": "Beginner",
                    "description": "Basic recall and understanding of concepts",
                    "typical_duration_minutes": 10,
                    "exercise_types": ["scenario", "mcq", "essay"],
                },
                {
                    "id": "applied",
                    "name": "Applied",
                    "description": "Apply concept to realistic scenarios and problems",
                    "typical_duration_minutes": 20,
                    "exercise_types": ["scenario", "coding", "essay", "project"],
                },
                {
                    "id": "interview",
                    "name": "Interview",
                    "description": "Interview-style questions requiring deep understanding and explanation",
                    "typical_duration_minutes": 30,
                    "exercise_types": ["scenario", "coding", "essay", "project"],
                },
            ],
        }


# Global instance
_exercise_service = None


def get_exercise_service():
    """Get or create ExerciseService singleton."""
    global _exercise_service
    if _exercise_service is None:
        _exercise_service = ExerciseService()
    return _exercise_service
