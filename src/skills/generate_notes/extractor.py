# LearnFlow AI - Generate Notes Skill
# Generates structured learning notes from source chunks with citations

import json

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError

logger = get_logger("generate_notes")


class NotesGenerationError(SkillExecutionError):
    """Notes generation specific error."""


class NotesGenerator:
    """Generates structured learning notes from source chunks."""

    # Prompt template for notes generation
    NOTES_PROMPT = """You are an expert learning content creator. Generate structured learning notes from the provided source chunks.

Source: {source_title} ({source_type})
Style: {style}

Instructions:
1. Create comprehensive, well-structured notes in Markdown format
2. Include: Summary, Key Concepts, Definitions, Examples, Q&A prompts
3. EVERY factual claim MUST include a citation to source chunks using format: [^N] where N is the chunk index
4. Extract key concepts with definitions and cite source chunks
5. Make notes actionable for learning and retention

Source Chunks:
{chunks_text}

Output format (JSON):
{{
  "title": "Notes title",
  "content_md": "Full markdown notes with citations [^0], [^1], etc.",
  "citations": {{"claim_1": 0, "claim_2": 1, ...}},
  "key_concepts": [
    {{"name": "Concept name", "definition": "Definition with citations [^0]", "chunk_indices": [0, 1]}},
    ...
  ],
  "generation_metadata": {{"model": "model_id", "style": "style"}}
}}"""

    def __init__(self):
        self.model_gateway = None

    def _get_model_gateway(self):
        if self.model_gateway is None:
            from src.infrastructure.ai.model_gateway import get_model_gateway

            self.model_gateway = get_model_gateway()
        return self.model_gateway

    async def generate(self, input_data: dict) -> dict:
        """Generate structured learning notes from chunks."""
        logger.info("Generating notes from chunks")

        try:
            # Validate input
            chunks = input_data.get("chunks", [])
            if not chunks:
                raise ValueError("No chunks provided for notes generation")

            source_title = input_data.get("source_title", "Untitled Source")
            source_type = input_data.get("source_type", "text")
            style = input_data.get("style", "standard")
            model_id = input_data.get("model_id", "gpt-4o-mini")

            # Prepare chunks text for prompt
            chunks_text = ""
            for chunk in chunks:
                chunk_idx = chunk.get("chunk_index", 0)
                content = chunk.get("content", "")
                chunks_text += f"\n--- Chunk {chunk_idx} ---\n{content}\n"

            # Build prompt
            prompt = self.NOTES_PROMPT.format(
                source_title=source_title,
                source_type=source_type,
                style=style,
                chunks_text=chunks_text,
            )

            # Call ModelGateway
            model_gateway = self._get_model_gateway()
            logger.info("Requesting notes generation", model=model_id, chunks=len(chunks))

            messages = [
                {
                    "role": "system",
                    "content": "You are an expert learning content creator. Output only valid JSON.",
                },
                {"role": "user", "content": prompt},
            ]

            result = await model_gateway.complete(
                messages=messages,
                capability="text-gen/standard",
                model=model_id,
                temperature=0.3,
                max_tokens=4000,
            )

            # Parse JSON response
            try:
                parsed = json.loads(result.content)
            except json.JSONDecodeError as e:
                logger.error(
                    "Failed to parse notes JSON", error=str(e), content=result.content[:500]
                )
                # Try to extract JSON from markdown code block
                if "```json" in result.content:
                    json_str = result.content.split("```json")[1].split("```")[0]
                    parsed = json.loads(json_str)
                else:
                    raise NotesGenerationError(f"Failed to parse notes JSON: {e!s}")

            # Validate required fields
            required_fields = ["title", "content_md", "citations", "key_concepts"]
            for field in required_fields:
                if field not in parsed:
                    raise NotesGenerationError(f"Missing required field in response: {field}")

            # Validate citations reference valid chunk indices
            max_chunk_idx = max((c.get("chunk_index", 0) for c in chunks), default=0)
            for claim_id, chunk_idx in parsed.get("citations", {}).items():
                if not isinstance(chunk_idx, int) or chunk_idx < 0 or chunk_idx > max_chunk_idx:
                    logger.warning(
                        "Invalid citation",
                        claim_id=claim_id,
                        chunk_idx=chunk_idx,
                        max=max_chunk_idx,
                    )

            # Validate key concepts
            key_concepts = []
            for kc in parsed.get("key_concepts", []):
                if isinstance(kc, dict) and "name" in kc and "definition" in kc:
                    key_concepts.append(
                        {
                            "name": kc["name"],
                            "definition": kc["definition"],
                            "chunk_indices": kc.get("chunk_indices", []),
                        }
                    )

            # Build output
            output = {
                "title": parsed.get("title", "Generated Notes"),
                "content_md": parsed.get("content_md", ""),
                "citations": parsed.get("citations", {}),
                "key_concepts": key_concepts,
                "model_id": model_id,
                "generation_metadata": {
                    "style": style,
                    "source_type": "text",  # Would be passed from input
                    "chunk_count": len(chunks),
                    "token_estimate": sum(c.get("token_count", 0) for c in chunks),
                },
            }

            logger.info(
                "Notes generation completed", title=output["title"], concepts=len(key_concepts)
            )
            return output

        except Exception as e:
            logger.error("Notes generation failed", error=str(e))
            raise NotesGenerationError(f"Notes generation failed: {e!s}")


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    generator = NotesGenerator()
    result = await generator.generate(input_data)
    return result


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        test_input = {
            "chunks": [
                {
                    "chunk_index": 0,
                    "content": "Machine learning is a subset of AI that enables systems to learn from data.",
                    "token_count": 20,
                },
                {
                    "chunk_index": 1,
                    "content": "Supervised learning uses labeled data to train models for classification and regression.",
                    "token_count": 25,
                },
            ],
            "source_title": "Introduction to Machine Learning",
            "source_type": "text",
            "style": "standard",
            "model_id": "gpt-4o-mini",
        }
        try:
            result = await execute(test_input)
            print(f"Title: {result['title']}")
            print(f"Content length: {len(result['content_md'])}")
            print(f"Citations: {result['citations']}")
            print(f"Key concepts: {len(result['key_concepts'])}")
            for kc in result["key_concepts"]:
                print(f"  - {kc['name']}: {kc['definition'][:50]}...")
        except Exception as e:
            print(f"Error: {e}")

    asyncio.run(test())
