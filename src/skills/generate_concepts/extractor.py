# LearnFlow AI - Extract Concepts Skill
# Extracts key concepts from source chunks with definitions and relationships

import json

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError

logger = get_logger("generate_concepts")


class ConceptExtractionError(SkillExecutionError):
    """Concept extraction specific error."""


class ConceptExtractor:
    """Extracts key concepts from source chunks with definitions and relationships."""

    CONCEPTS_PROMPT = """You are an expert at extracting key concepts from educational content.

Source: {source_title}
Source Type: {source_type}

Instructions:
1. Extract the MOST IMPORTANT concepts from the provided chunks
2. For each concept, provide: name, clear definition, description, aliases, relationships to other concepts
3. ALWAYS cite source chunks using chunk_indices for every concept
4. Focus on concepts that are central to understanding the material
5. Assign confidence score (0.0-1.0) based on how well-supported the concept is in the chunks
6. Identify relationships between concepts (e.g., "is a type of", "causes", "part of", "prerequisite for")

Source Chunks:
{chunks_text}

Output format (JSON):
{{
  "concepts": [
    {{
      "name": "Concept Name",
      "definition": "Clear, concise definition with citations [^0]",
      "description": "Extended description with citations [^1]",
      "aliases": ["alias1", "alias2"],
      "relationships": {{"Related Concept": "relationship type"}},
      "chunk_indices": [0, 1],
      "confidence": 0.9
    }},
    ...
  ],
  "extraction_metadata": {{"model": "model_id", "chunk_count": N}}
}}"""

    def __init__(self):
        self.model_gateway = None

    def _get_model_gateway(self):
        if self.model_gateway is None:
            from src.infrastructure.ai.model_gateway import get_model_gateway

            self.model_gateway = get_model_gateway()
        return self.model_gateway

    async def extract(self, input_data: dict) -> dict:
        """Extract key concepts from chunks."""
        logger.info("Extracting concepts from chunks")

        try:
            chunks = input_data.get("chunks", [])
            if not chunks:
                raise ValueError("No chunks provided for concept extraction")

            source_title = input_data.get("source_title", "Untitled Source")
            source_type = input_data.get("source_type", "text")
            model_id = input_data.get("model_id", "gpt-4o-mini")

            # Prepare chunks text
            chunks_text = ""
            for chunk in chunks:
                chunk_idx = chunk.get("chunk_index", 0)
                content = chunk.get("content", "")
                chunks_text += f"\n--- Chunk {chunk_idx} ---\n{content}\n"

            # Build prompt
            prompt = self.CONCEPTS_PROMPT.format(
                source_title=source_title,
                source_type=source_type,
                chunks_text=chunks_text,
            )

            # Call ModelGateway
            model_gateway = self._get_model_gateway()
            logger.info("Requesting concept extraction", model=model_id, chunks=len(chunks))

            messages = [
                {
                    "role": "system",
                    "content": "You are an expert concept extractor. Output only valid JSON.",
                },
                {"role": "user", "content": prompt},
            ]

            result = await model_gateway.complete(
                messages=messages,
                capability="text-gen/standard",
                model=model_id,
                temperature=0.2,
                max_tokens=4000,
            )

            # Parse JSON response
            try:
                parsed = json.loads(result.content)
            except json.JSONDecodeError as e:
                logger.error(
                    "Failed to parse concepts JSON", error=str(e), content=result.content[:500]
                )
                if "```json" in result.content:
                    json_str = result.content.split("```json")[1].split("```")[0]
                    parsed = json.loads(json_str)
                else:
                    raise ConceptExtractionError(f"Failed to parse concepts JSON: {e!s}")

            # Validate required fields
            if "concepts" not in parsed:
                raise ConceptExtractionError("Missing required field: concepts")

            # Validate concepts
            concepts = []
            max_chunk_idx = max(
                (c.get("chunk_index", 0) for c in input_data.get("chunks", [])), default=0
            )

            for kc in parsed.get("concepts", []):
                if isinstance(kc, dict) and "name" in kc and "definition" in kc:
                    # Validate chunk indices
                    chunk_indices = kc.get("chunk_indices", [])
                    valid_indices = [
                        idx
                        for idx in chunk_indices
                        if isinstance(idx, int)
                        and 0
                        <= idx
                        <= max(
                            (c.get("chunk_index", 0) for c in input_data.get("chunks", [])),
                            default=0,
                        )
                    ]

                    if len(valid_indices) != len(chunk_indices):
                        logger.warning(
                            "Some chunk indices invalid", provided=chunk_indices, max=max_chunk_idx
                        )

                    concepts.append(
                        {
                            "name": kc["name"],
                            "definition": kc["definition"],
                            "description": kc.get("description", ""),
                            "aliases": kc.get("aliases", []),
                            "relationships": kc.get("relationships", {}),
                            "chunk_indices": valid_indices,
                            "confidence": kc.get("confidence", 0.8),
                        }
                    )

            logger.info("Concept extraction completed", concepts=len(concepts))

            return {
                "concepts": concepts,
                "model_id": model_id,
                "extraction_metadata": {
                    "chunk_count": len(input_data.get("chunks", [])),
                    "concept_count": len(concepts),
                },
            }

        except Exception as e:
            logger.error("Concept extraction failed", error=str(e))
            raise ConceptExtractionError(f"Concept extraction failed: {e!s}")


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    extractor = ConceptExtractor()
    result = await extractor.extract(input_data)
    return result


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        test_input = {
            "chunks": [
                {
                    "chunk_index": 0,
                    "content": "Machine learning is a subset of AI that enables systems to learn from data without explicit programming.",
                },
                {
                    "chunk_index": 1,
                    "content": "Supervised learning uses labeled data to train models for classification and regression tasks.",
                },
                {
                    "chunk_index": 2,
                    "content": "Unsupervised learning finds patterns in unlabeled data through clustering and dimensionality reduction.",
                },
            ],
            "source_title": "Introduction to Machine Learning",
            "source_type": "text",
            "model_id": "gpt-4o-mini",
        }
        try:
            result = await execute(test_input)
            print(f"Concepts extracted: {len(result['concepts'])}")
            for c in result["concepts"]:
                print(f"  - {c['name']}: {c['definition'][:60]}... (confidence: {c['confidence']})")
        except Exception as e:
            print(f"Error: {e}")

    asyncio.run(test())
