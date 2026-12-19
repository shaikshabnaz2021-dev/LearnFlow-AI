# LearnFlow AI - Evaluate Exercise Skill
# Evaluates exercise attempts against rubric with structured feedback

import json

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError
from src.skills.evaluate_exercise.models import (
    EvaluateExerciseInput,
)

logger = get_logger("evaluate_exercise")


class ExerciseEvaluationError(SkillExecutionError):
    """Exercise evaluation specific error."""


class ExerciseEvaluator:
    """Evaluates exercise attempts against rubric with structured feedback."""

    EVALUATION_PROMPT = """You are an expert evaluator for educational exercises. Evaluate the submitted answer against the provided rubric.

Exercise Type: {exercise_type}
Rubric:
{rubric_json}

Submitted Answer:
{answer_json}

Instructions:
1. Evaluate the answer against EACH criterion in the rubric
2. Assign a score 0.0-1.0 for each criterion
3. Provide specific, actionable feedback for each criterion
4. Calculate weighted total score
5. Determine pass/fail based on passing_score
5. Provide overall feedback in markdown
6. Estimate mastery delta (-1.0 to 1.0) based on performance

Output format (JSON):
{{
  "evaluation": {{
    "criteria": [
      {{"criterion_name": "Concept Application", "score": 0.8, "feedback": "Good application...", "weight": 0.4}},
      ...
    ],
    "total_score": 0.75,
    "passing_score": 0.7,
    "passed": true
  }},
  "mastery_delta": 0.15,
  "passed": true,
  "feedback_md": "## Evaluation Results\\n\\n**Total Score:** 0.75/1.0 (Pass)\\n\\n### Criterion Breakdown\\n- **Concept Application (40%):** 0.8/1.0 - Good application...\\n..."
}}"""

    def __init__(self):
        self.model_gateway = None

    def _get_model_gateway(self):
        if self.model_gateway is None:
            from src.infrastructure.ai.model_gateway import get_model_gateway

            self.model_gateway = get_model_gateway()
        return self.model_gateway

    async def evaluate(self, input_data: dict) -> dict:
        """Evaluate exercise attempt against rubric."""
        logger.info("Evaluating exercise attempt", exercise_id=input_data.get("exercise_id"))

        try:
            EvaluateExerciseInput(**input_data)

            exercise_id = input_data.get("exercise_id")
            exercise_type = input_data.get("exercise_type")
            rubric = input_data.get("rubric", {})
            answer = input_data.get("answer", {})
            model_id = input_data.get("model_id", "gpt-4o-mini")

            if not rubric or "criteria" not in rubric:
                raise ExerciseEvaluationError("Rubric must contain criteria")

            # Format rubric for prompt
            rubric_json = json.dumps(rubric, indent=2)
            answer_json = json.dumps(answer, indent=2)

            # Build prompt
            prompt = self.EVALUATION_PROMPT.format(
                exercise_type=exercise_type,
                rubric_json=rubric_json,
                answer_json=answer_json,
            )

            # Call ModelGateway
            model_gateway = self._get_model_gateway()
            logger.info(
                "Requesting exercise evaluation",
                exercise_type=exercise_type,
                exercise_id=exercise_id,
            )

            messages = [
                {
                    "role": "system",
                    "content": "You are an expert educational evaluator. Output only valid JSON.",
                },
                {"role": "user", "content": prompt},
            ]

            result = await model_gateway.complete(
                messages=messages,
                capability="text-gen/standard",
                model=model_id,
                temperature=0.1,
                max_tokens=4000,
            )

            # Parse JSON response
            try:
                parsed = json.loads(result.content)
            except json.JSONDecodeError as e:
                logger.error(
                    "Failed to parse evaluation JSON", error=str(e), content=result.content[:500]
                )
                if "```json" in result.content:
                    json_str = result.content.split("```json")[1].split("```")[0]
                    parsed = json.loads(json_str)
                else:
                    raise ExerciseEvaluationError(f"Failed to parse evaluation JSON: {e!s}")

            # Validate required fields
            for field in ["evaluation", "mastery_delta", "passed", "feedback_md"]:
                if field not in parsed:
                    raise ExerciseEvaluationError(f"Missing required field in response: {field}")

            parsed.get("evaluation", {})
            if "criteria" not in parsed["evaluation"] or "total_score" not in parsed["evaluation"]:
                raise ExerciseEvaluationError(
                    "Evaluation missing required fields: criteria, total_score"
                )

            # Validate criteria
            criteria = parsed["evaluation"].get("criteria", [])
            if not criteria:
                raise ExerciseEvaluationError("Evaluation must have at least one criterion")

            # Validate scores are in range
            for criterion in parsed["evaluation"]["criteria"]:
                score = criterion.get("score", 0)
                if not isinstance(score, (int, float)) or score < 0 or score > 1:
                    raise ExerciseEvaluationError(f"Invalid score for criterion: {score}")

            # Calculate total score from criteria
            total_score = sum(
                c.get("score", 0) * c.get("weight", 0) for c in parsed["evaluation"]["criteria"]
            )
            passing_score = parsed["evaluation"].get("passing_score", 0.7)

            # Validate total score
            if abs(parsed["evaluation"].get("total_score", 0) - total_score) > 0.02:
                logger.warning(
                    "Total score mismatch",
                    provided=parsed["evaluation"].get("total_score"),
                    calculated=total_score,
                )

            # Validate mastery delta
            mastery_delta = parsed.get("mastery_delta", 0.0)
            if (
                not isinstance(mastery_delta, (int, float))
                or mastery_delta < -1
                or mastery_delta > 1
            ):
                logger.warning("Invalid mastery_delta, clamping", mastery_delta=mastery_delta)
                mastery_delta = max(-1.0, min(1.0, float(mastery_delta)))

            # Validate pass/fail
            passed = parsed.get("passed", False)
            total_score = parsed["evaluation"].get("total_score", 0)
            passing_score = parsed["evaluation"].get("passing_score", 0.7)
            expected_passed = total_score >= passing_score
            if passed != expected_passed:
                logger.warning("Pass/fail mismatch", passed=passed, expected=expected_passed)
                passed = expected_passed

            # Ensure feedback is markdown
            feedback_md = parsed.get("feedback_md", "")
            if not feedback_md or not isinstance(feedback_md, str):
                feedback_md = "Evaluation completed. See criteria breakdown above."

            logger.info(
                "Exercise evaluation completed",
                exercise_id=input_data.get("exercise_id"),
                total_score=total_score,
                passed=passed,
            )

            return {
                "evaluation": {
                    "criteria": parsed["evaluation"].get("criteria", []),
                    "total_score": round(total_score, 3),
                    "passing_score": passing_score,
                    "passed": total_score >= passing_score,
                },
                "mastery_delta": round(max(-1.0, min(1.0, parsed.get("mastery_delta", 0.0))), 3),
                "passed": total_score >= passing_score,
                "feedback_md": parsed.get("feedback_md", "Evaluation completed."),
            }

        except Exception as e:
            logger.error("Exercise evaluation failed", error=str(e))
            raise ExerciseEvaluationError(f"Exercise evaluation failed: {e!s}")


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    evaluator = ExerciseEvaluator()
    return await evaluator.evaluate(input_data)


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        test_input = {
            "exercise_id": "550e8400-e29b-41d4-a716-446655440000",
            "exercise_type": "scenario",
            "rubric": {
                "criteria": [
                    {
                        "name": "Concept Application",
                        "weight": 0.4,
                        "description": "Correctly applies the concept to the scenario",
                    },
                    {
                        "name": "Problem Analysis",
                        "weight": 0.3,
                        "description": "Accurately identifies the key elements and relationships",
                    },
                    {
                        "name": "Solution Quality",
                        "weight": 0.3,
                        "description": "Provides a well-reasoned, practical solution",
                    },
                ],
                "passing_score": 0.7,
            },
            "answer": {
                "analysis": "The scenario requires applying gradient descent to optimize the neural network...",
                "solution": "Initialize learning rate at 0.01, use batch size 32, apply gradient clipping...",
                "reasoning": "Gradient descent requires careful learning rate tuning...",
            },
        }
        try:
            result = await execute(test_input)
            print(f"Passed: {result['passed']}")
            print(f"Total Score: {result['evaluation']['total_score']}")
            print(f"Mastery Delta: {result['mastery_delta']}")
            print(f"Feedback: {result['feedback_md'][:200]}...")
        except Exception as e:
            print(f"Error: {e}")

    asyncio.run(test())
