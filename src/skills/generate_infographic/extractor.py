# LearnFlow AI - Generate Infographic Skill
# Generates 6-panel educational infographics from concepts

import json

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError
from src.skills.generate_infographic.models import (
    GenerateInfographicInput,
    InfographicLayout,
)

logger = get_logger("generate_infographic")


class InfographicGenerationError(SkillExecutionError):
    """Infographic generation specific error."""


class InfographicGenerator:
    """Generates 6-panel educational infographics from concepts."""

    INFOGRAPHIC_PROMPT = """You are an expert educational infographic designer. Create a 6-panel educational infographic from the provided concepts.

Source: {source_title}
Theme: {theme}
Layout: {layout_grid}

Instructions:
1. Create exactly 6 infographic panels covering the key concepts
2. Each panel should have a clear visual type (process, comparison, timeline, hierarchy, statistics, concept_map)
3. Provide valid Mermaid.js code for each panel
3. Include content summary for accessibility
4. Panels should tell a coherent educational story
5. Prioritize by concept priority (1=highest)
6. Output valid JSON with exactly 6 panels

Concept Sets:
{concept_sets_text}

Output format (JSON):
{{
  "infographic_panels": [
    {{
      "panel_index": 0,
      "title": "Panel Title",
      "visual_type": "process",
      "mermaid_code": "flowchart TD\\n  A[Start] --> B[Process]\\n  B --> C[End]",
      "content_summary": "Brief description of panel content"
    }},
    ...
  ],
  "layout": {{"grid": "2x3", "theme": "educational"}},
  "metadata": {{"theme": "educational", "panel_count": 6}}
}}"""

    def __init__(self):
        self.model_gateway = None

    def _get_model_gateway(self):
        if self.model_gateway is None:
            from src.infrastructure.ai.model_gateway import get_model_gateway

            self.model_gateway = get_model_gateway()
        return self.model_gateway

    async def generate(self, input_data: dict) -> dict:
        """Generate 6-panel educational infographic."""
        logger.info("Generating infographic from concepts")

        try:
            GenerateInfographicInput(**input_data)

            concept_sets = input_data.get("concept_sets", [])
            if not concept_sets:
                raise ValueError("No concept sets provided for infographic")

            # Ensure we have exactly 6 panels (pad or trim)
            if len(concept_sets) > 6:
                concept_sets = sorted(concept_sets, key=lambda x: x.get("priority", 1))[:6]
            elif len(concept_sets) < 6:
                # Duplicate or create placeholder panels
                while len(concept_sets) < 6:
                    idx = len(concept_sets)
                    concept_sets.append(
                        {
                            "concept_id": f"placeholder-{idx}",
                            "name": f"Additional Insight {idx + 1}",
                            "key_points": ["Key insight to be added"],
                            "visual_type": "concept_map",
                            "priority": idx + 1,
                        }
                    )

            source_title = input_data.get("source_title", "Untitled Source")
            theme = input_data.get("theme", "educational")
            model_id = input_data.get("model_id", "gpt-4o-mini")

            # Prepare concept sets text
            concept_sets_text = ""
            for i, cs in enumerate(concept_sets):
                concept_sets_text += (
                    f"\n--- Panel {i + 1}: {cs.get('name', f'Panel {i + 1}')} ---\n"
                )
                concept_sets_text += f"Visual Type: {cs.get('visual_type', 'concept_map')}\n"
                concept_sets_text += (
                    f"Key Points: {', '.join(cs.get('key_points', ['To be defined']))}\n"
                )
                if cs.get("name"):
                    concept_sets_text += f"Concept: {cs.get('name')}\n"

            # Build prompt
            layout_grid = "2x3"  # Default 2x3 grid
            prompt = self.INFOGRAPHIC_PROMPT.format(
                source_title=source_title,
                theme=theme,
                layout_grid=layout_grid,
                concept_sets_text=concept_sets_text,
            )

            # Call ModelGateway
            model_gateway = self._get_model_gateway()
            logger.info("Requesting infographic generation", model=model_id, panels=6)

            messages = [
                {
                    "role": "system",
                    "content": "You are an expert educational infographic designer. Output only valid JSON with exactly 6 panels.",
                },
                {"role": "user", "content": prompt},
            ]

            result = await model_gateway.complete(
                messages=messages,
                capability="text-gen/standard",
                model=model_id,
                temperature=0.4,
                max_tokens=8000,
            )

            # Parse JSON response
            try:
                parsed = json.loads(result.content)
            except json.JSONDecodeError as e:
                logger.error(
                    "Failed to parse infographic JSON", error=str(e), content=result.content[:500]
                )
                if "```json" in result.content:
                    json_str = result.content.split("```json")[1].split("```")[0]
                    parsed = json.loads(json_str)
                else:
                    raise InfographicGenerationError(f"Failed to parse infographic JSON: {e!s}")

            # Validate and enhance output
            panels = parsed.get("infographic_panels", [])
            layout = parsed.get("layout", {"grid": "2x3", "theme": "educational"})

            # Ensure exactly 6 panels
            if len(panels) != 6:
                # Pad or trim
                while len(panels) < 6:
                    idx = len(panels)
                    panels.append(
                        {
                            "panel_index": idx,
                            "title": f"Panel {idx + 1}",
                            "visual_type": "concept_map",
                            "mermaid_code": f"mindmap\\n  root((Panel {idx + 1}))",
                            "content_summary": "Panel content to be defined",
                        }
                    )
                panels = panels[:6]

            # Validate and enhance each panel
            validated_panels = []
            for i, panel in enumerate(panels[:6]):
                validated_panels.append(
                    {
                        "panel_index": i,
                        "title": panel.get("title", f"Panel {i + 1}"),
                        "visual_type": panel.get("visual_type", "concept_map"),
                        "mermaid_code": panel.get(
                            "mermaid_code",
                            self._generate_default_mermaid(panel.get("visual_type", "concept_map")),
                        ),
                        "svg_output": None,
                        "content_summary": panel.get("content_summary", f"Panel {i + 1} content"),
                    }
                )

            layout = InfographicLayout(
                grid=layout.get("grid", "2x3"),
                theme=layout.get("theme", "educational"),
            )

            logger.info("Infographic generation completed", panels=len(validated_panels))

            return {
                "infographic_panels": validated_panels,
                "layout": layout.model_dump(),
                "metadata": {
                    "theme": theme,
                    "panel_count": len(validated_panels),
                },
            }

        except Exception as e:
            logger.error("Infographic generation failed", error=str(e))
            raise InfographicGenerationError(f"Infographic generation failed: {e!s}")

    def _get_model_gateway(self):
        if self.model_gateway is None:
            from src.infrastructure.ai.model_gateway import get_model_gateway

            self.model_gateway = get_model_gateway()
        return self.model_gateway

    def _generate_default_mermaid(self, visual_type: str) -> str:
        """Generate default Mermaid code for visual type."""
        defaults = {
            "process": "flowchart TD\n  A[Start] --> B[Process] --> C[End]",
            "comparison": "graph LR\n  A[Option A] --- B[Option B]",
            "timeline": "timeline\\n  title Timeline\\n  2024 : Event 1\\n  2025 : Event 2",
            "hierarchy": "graph TD\n  A[Root] --> B[Child 1]\\n  A --> C[Child 2]",
            "statistics": 'pie\\n  title Statistics\\n  "A" : 40\\n  "B" : 60',
            "concept_map": "mindmap\\n  root((Central Concept))\\n  A[Branch 1]\\n  B[Branch 2]",
        }
        return defaults.get(visual_type, defaults["concept_map"])


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    generator = InfographicGenerator()
    return await generator.generate(input_data)


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        test_input = {
            "concept_sets": [
                {
                    "concept_id": "c1",
                    "name": "ML Overview",
                    "key_points": ["Definition", "Types", "Applications"],
                    "visual_type": "concept_map",
                    "priority": 1,
                },
                {
                    "concept_id": "c2",
                    "name": "Supervised Learning",
                    "key_points": ["Classification", "Regression"],
                    "visual_type": "process",
                    "priority": 2,
                },
                {
                    "concept_id": "c3",
                    "name": "Unsupervised Learning",
                    "key_points": ["Clustering", "Dimensionality Reduction"],
                    "visual_type": "comparison",
                    "priority": 3,
                },
                {
                    "concept_id": "c4",
                    "name": "Training Process",
                    "key_points": ["Forward Pass", "Loss", "Backprop"],
                    "visual_type": "process",
                    "priority": 4,
                },
                {
                    "concept_id": "c5",
                    "name": "Evaluation",
                    "key_points": ["Metrics", "Validation"],
                    "visual_type": "statistics",
                    "priority": 5,
                },
                {
                    "concept_id": "c6",
                    "name": "Deployment",
                    "key_points": ["Serving", "Monitoring"],
                    "visual_type": "timeline",
                    "priority": 6,
                },
            ],
            "source_title": "Machine Learning Fundamentals",
            "theme": "educational",
            "model_id": "gpt-4o-mini",
        }
        try:
            result = await execute(test_input)
            print(f"Panels: {len(result['infographic_panels'])}")
            for p in result["infographic_panels"]:
                print(f"  Panel {p['panel_index']}: {p['title']} ({p['visual_type']})")
        except Exception as e:
            print(f"Error: {e}")

    asyncio.run(test())
