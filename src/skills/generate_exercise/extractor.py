# LearnFlow AI - Generate Exercise Skill
# Generates applied exercises with structured rubrics

import json
import uuid

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError
from src.skills.generate_exercise.models import GenerateExerciseInput

logger = get_logger("generate_exercise")


class ExerciseGenerationError(SkillExecutionError):
    """Exercise generation specific error."""


class ExerciseGenerator:
    """Generates applied exercises with structured rubrics."""

    EXERCISE_PROMPTS = {
        "scenario": """You are an expert at creating real-world scenario exercises for learning.

Concept: {concept_name}
Definition: {concept_definition}
Difficulty: {difficulty}
Context: {context}

Create a realistic scenario where the learner must apply this concept to solve a problem.
The scenario should be specific, contextualized, and require active application of the concept.

Output format (JSON):
{
  "prompt_md": "### Scenario Exercise\\n\\n**Context:** ...\\n\\n**Your Task:** ...\\n\\n**Requirements:** ...",
  "rubric": {
    "criteria": [
      {"name": "Concept Application", "weight": 0.4, "description": "Correctly applies the concept to the scenario"},
      {"name": "Problem Analysis", "weight": 0.3, "description": "Accurately identifies the key elements and relationships"},
      {"name": "Solution Quality", "weight": 0.3, "description": "Provides a well-reasoned, practical solution"}
    ],
    "passing_score": 0.7
  },
  "expected_answer_shape": {"type": "object", "properties": {"analysis": {"type": "string"}, "solution": {"type": "string"}, "reasoning": {"type": "string"}}, "required": ["analysis", "solution"]}
}""",
        "coding": """You are an expert at creating coding exercises for technical learning.

Concept: {concept_name}
Definition: {concept_definition}
Difficulty: {difficulty}
Context: {context}

Create a coding exercise that requires implementing or applying this concept in code.
The exercise should be appropriate for the difficulty level.

Output format (JSON):
{
  "prompt_md": "### Coding Exercise\\n\\n**Task:** Implement ...\\n\\n**Requirements:** ...\\n\\n**Starter Code:** ```python\\n# Your code here\\n```",
  "rubric": {
    "criteria": [
      {"name": "Correctness", "weight": 0.5, "description": "Code produces correct output for test cases"},
      {"name": "Concept Application", "weight": 0.3, "description": "Correctly implements the target concept"},
      {"name": "Code Quality", "weight": 0.2, "description": "Clean, readable, well-structured code"}
    ],
    "passing_score": 0.7
  },
  "expected_answer_shape": {"type": "object", "properties": {"code": {"type": "string"}, "explanation": {"type": "string"}}, "required": ["code"]}
}""",
        "essay": """You are an expert at creating essay exercises for deep conceptual understanding.

Concept: {concept_name}
Definition: {concept_definition}
Difficulty: {difficulty}
Context: {context}

Create an essay prompt that requires the learner to demonstrate deep understanding of the concept.
The essay should require analysis, synthesis, and application.

Output format (JSON):
{
  "prompt_md": "### Essay Exercise\\n\\n**Prompt:** ...\\n\\n**Guidelines:** ...\\n\\n**Length:** 300-500 words",
  "rubric": {
    "criteria": [
      {"name": "Conceptual Understanding", "weight": 0.4, "description": "Demonstrates accurate understanding of the concept"},
      {"name": "Critical Analysis", "weight": 0.3, "description": "Provides insightful analysis and connections"},
      {"name": "Communication", "weight": 0.3, "description": "Clear, well-structured, persuasive writing"}
    ],
    "passing_score": 0.7
  },
  "expected_answer_shape": {"type": "object", "properties": {"essay": {"type": "string"}}, "required": ["essay"]}
}""",
        "mcq": """You are an expert at creating multiple-choice questions for assessment.

Concept: {concept_name}
Definition: {concept_definition}
Difficulty: {difficulty}
Context: {context}

Create a multiple-choice question that tests understanding of this concept.
Include 4 options with exactly 1 correct answer.
Provide explanations for why each option is correct/incorrect.

Output format (JSON):
{
  "prompt_md": "### Multiple Choice Question\\n\\n**Question:** ...\\n\\n**Options:**\\nA) ...\\nB) ...\\nC) ...\\nD) ...",
  "rubric": {
    "criteria": [
      {"name": "Correct Answer", "weight": 1.0, "description": "Selects the correct option"}
    ],
    "passing_score": 1.0,
    "correct_option": "B",
    "explanations": {
      "A": "Incorrect because...",
      "B": "Correct because...",
      "C": "Incorrect because...",
      "D": "Incorrect because..."
    }
  },
  "expected_answer_shape": {"type": "object", "properties": {"selected_option": {"type": "string", "enum": ["A", "B", "C", "D"]}}, "required": ["selected_option"]}
}""",
        "project": """You are an expert at creating project-based exercises for applied learning.

Concept: {concept_name}
Definition: {concept_definition}
Difficulty: {difficulty}
Context: {context}

Create a multi-step project exercise that requires applying the concept in a comprehensive way.
The project should have clear milestones and deliverables.

Output format (JSON):
{
  "prompt_md": "### Project Exercise\\n\\n**Overview:** ...\\n\\n**Milestones:**\\n1. ...\\n2. ...\\n3. ...\\n\\n**Deliverables:** ...",
  "rubric": {
    "criteria": [
      {"name": "Milestone Completion", "weight": 0.4, "description": "All milestones completed with required deliverables"},
      {"name": "Concept Integration", "weight": 0.3, "description": "Effectively applies the target concept throughout"},
      {"name": "Quality & Depth", "weight": 0.3, "description": "Demonstrates deep understanding and practical application"}
    ],
    "passing_score": 0.7
  },
  "expected_answer_shape": {"type": "object", "properties": {"milestones": {"type": "array", "items": {"type": "object", "properties": {"name": {"type": "string"}, "deliverable": {"type": "string"}, "completed": {"type": "boolean"}}}}, "reflection": {"type": "string"}}, "required": ["milestones", "reflection"]}
}""",
    }

    def __init__(self):
        self.model_gateway = None

    def _get_model_gateway(self):
        if self.model_gateway is None:
            from src.infrastructure.ai.model_gateway import get_model_gateway

            self.model_gateway = get_model_gateway()
        return self.model_gateway

    async def generate(self, input_data: dict) -> dict:
        """Generate applied exercise with structured rubric."""
        logger.info("Generating exercise", exercise_type=input_data.get("exercise_type"))

        try:
            GenerateExerciseInput(**input_data)

            concept_id = input_data.get("concept_id")
            concept_name = input_data.get("concept_name", "")
            concept_definition = input_data.get("concept_definition", "")
            exercise_type = input_data.get("exercise_type", "scenario")
            difficulty = input_data.get("difficulty", "beginner")
            context = input_data.get("context", "")
            model_id = input_data.get("model_id", "gpt-4o-mini")

            if exercise_type not in self.EXERCISE_PROMPTS:
                raise ValueError(f"Unsupported exercise type: {exercise_type}")

            prompt_template = self.EXERCISE_PROMPTS[exercise_type]

            # Format prompt
            prompt = prompt_template.format(
                concept_name=concept_name,
                concept_definition=concept_definition,
                difficulty=difficulty,
                context=context,
            )

            # Call ModelGateway
            model_gateway = self._get_model_gateway()
            logger.info(
                "Requesting exercise generation", exercise_type=exercise_type, difficulty=difficulty
            )

            messages = [
                {
                    "role": "system",
                    "content": "You are an expert exercise designer. Output only valid JSON.",
                },
                {"role": "user", "content": prompt},
            ]

            result = await model_gateway.complete(
                messages=messages,
                capability="text-gen/standard",
                model=model_id,
                temperature=0.4,
                max_tokens=6000,
            )

            # Parse JSON response
            try:
                parsed = json.loads(result.content)
            except json.JSONDecodeError as e:
                logger.error(
                    "Failed to parse exercise JSON", error=str(e), content=result.content[:500]
                )
                if "```json" in result.content:
                    json_str = result.content.split("```json")[1].split("```")[0]
                    parsed = json.loads(json_str)
                else:
                    raise ExerciseGenerationError(f"Failed to parse exercise JSON: {e!s}")

            # Validate required fields
            required_fields = ["prompt_md", "rubric", "expected_answer_shape"]
            for field in required_fields:
                if field not in parsed:
                    raise ExerciseGenerationError(f"Missing required field in response: {field}")

            # Validate rubric structure
            rubric = parsed.get("rubric", {})
            if "criteria" not in rubric or "passing_score" not in rubric:
                raise ExerciseGenerationError(
                    "Rubric missing required fields: criteria, passing_score"
                )

            # Validate criteria
            criteria = rubric.get("criteria", [])
            if not criteria or not isinstance(criteria, list):
                raise ExerciseGenerationError("Rubric must have at least one criterion")

            total_weight = sum(c.get("weight", 0) for c in criteria)
            if abs(total_weight - 1.0) > 0.01:
                logger.warning("Rubric weights don't sum to 1.0", total=total_weight)

            # Generate exercise ID
            exercise_id = str(uuid.uuid4())

            # Build output
            output = {
                "exercise_id": exercise_id,
                "exercise_type": exercise_type,
                "prompt_md": parsed.get("prompt_md", ""),
                "rubric": rubric,
                "difficulty": difficulty,
                "expected_answer_shape": parsed.get("expected_answer_shape", {}),
                "metadata": {
                    "concept_id": concept_id,
                    "concept_name": concept_name,
                    "difficulty": difficulty,
                    "model_id": model_id,
                },
            }

            logger.info(
                "Exercise generation completed", exercise_id=exercise_id, type=exercise_type
            )
            return output

        except Exception as e:
            logger.error("Exercise generation failed", error=str(e))
            raise ExerciseGenerationError(f"Exercise generation failed: {e!s}")

    def _get_model_gateway(self):
        if self.model_gateway is None:
            from src.infrastructure.ai.model_gateway import get_model_gateway

            self.model_gateway = get_model_gateway()
        return self.model_gateway


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    generator = ExerciseGenerator()
    return await generator.generate(input_data)


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        test_input = {
            "concept_id": "550e8400-e29b-41d4-a716-446655440000",
            "concept_name": "Gradient Descent",
            "concept_definition": "An optimization algorithm that iteratively minimizes a loss function by moving in the direction of the negative gradient.",
            "exercise_type": "scenario",
            "difficulty": "applied",
            "context": "Optimizing a neural network for image classification",
            "model_id": "gpt-4o-mini",
        }
        try:
            result = await execute(test_input)
            print(f"Exercise ID: {result['exercise_id']}")
            print(f"Type: {result['exercise_type']}")
            print(f"Prompt length: {len(result['prompt_md'])}")
            print(f"Rubric criteria: {len(result['rubric']['criteria'])}")
            print(f"Passing score: {result['rubric']['passing_score']}")
        except Exception as e:
            print(f"Error: {e}")

    asyncio.run(test())
