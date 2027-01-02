# LearnFlow AI - Embed Text Skill
# Generate vector embeddings via ModelGateway


from src.infrastructure.ai.model_gateway import get_model_gateway
from src.shared import get_logger, settings
from src.shared.exceptions import SkillExecutionError

logger = get_logger("embed_text")


class EmbeddingError(SkillExecutionError):
    """Embedding generation specific error."""


class TextEmbedder:
    """Generate vector embeddings via ModelGateway."""

    def __init__(self):
        self.model_gateway = get_model_gateway()

    async def embed(self, input_data: dict) -> dict:
        """Generate embeddings for text chunks."""
        logger.info("Starting embedding generation")

        try:
            chunks = input_data.get("chunks", [])
            if not chunks:
                raise ValueError("No chunks provided for embedding")

            # Use embedding provider from settings
            provider = settings.EMBEDDING_PROVIDER
            if provider == "ollama":
                model_id = input_data.get("model_id", settings.OLLAMA_EMBED_MODEL)
                dimensions = input_data.get("dimensions", 768)  # nomic-embed-text is 768 dims
            elif provider == "openai":
                model_id = input_data.get("model_id", settings.OPENAI_EMBEDDING_MODEL)
                dimensions = input_data.get("dimensions", settings.OPENAI_EMBEDDING_DIMENSIONS)
            else:
                raise ValueError(f"Unknown embedding provider: {provider}")

            # Validate chunks
            valid_chunks = []
            for chunk in chunks:
                if not chunk.get("content") or not chunk["content"].strip():
                    logger.warning("Skipping empty chunk", chunk_index=chunk.get("chunk_index"))
                    continue
                valid_chunks.append(chunk)

            if not valid_chunks:
                raise ValueError("No valid chunks to embed")

            # Extract texts for batch embedding
            texts = [chunk["content"] for chunk in valid_chunks]

            # Call ModelGateway for batch embedding
            logger.info(
                "Requesting embeddings from ModelGateway",
                count=len(texts),
                model=model_id,
                provider=provider,
            )
            embeddings = await self.model_gateway.embed_batch(
                texts=texts,
                model=model_id,
                dimensions=dimensions,
            )

            if len(embeddings) != len(valid_chunks):
                raise EmbeddingError(
                    f"Embedding count mismatch: got {len(embeddings)} for {len(valid_chunks)} chunks"
                )

            # Build output embeddings
            embeddings_output = []
            for i, (chunk, embedding) in enumerate(zip(valid_chunks, embeddings, strict=False)):
                embeddings_output.append(
                    {
                        "chunk_index": chunk.get("chunk_index", i),
                        "embedding": embedding,
                        "model_id": model_id,
                        "dimension": len(embedding),
                    }
                )

            total_tokens = sum(chunk.get("token_count", 0) for chunk in valid_chunks)

            logger.info(
                "Embedding generation completed",
                count=len(embeddings_output),
                model=model_id,
                provider=provider,
                total_tokens=total_tokens,
            )

            return {
                "embeddings": embeddings_output,
                "model_id": model_id,
                "dimension": len(embeddings[0]) if embeddings else dimensions,
                "total_chunks": len(embeddings_output),
            }

        except Exception as e:
            logger.error("Embedding generation failed", error=str(e))
            raise EmbeddingError(f"Embedding generation failed: {e!s}")


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    embedder = TextEmbedder()
    return await embedder.embed(input_data)


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        test_input = {
            "chunks": [
                {
                    "chunk_index": 0,
                    "content": "This is a test chunk about machine learning.",
                    "token_count": 10,
                },
                {
                    "chunk_index": 1,
                    "content": "Another chunk about deep learning and neural networks.",
                    "token_count": 12,
                },
            ],
            "model_id": "text-embedding-3-small",
            "dimensions": 1536,
        }
        try:
            result = await execute(test_input)
            print(f"Embeddings generated: {result['total_chunks']}")
            print(f"Model: {result['model_id']}")
            print(f"Dimension: {result['dimension']}")
            for emb in result["embeddings"]:
                print(
                    f"  Chunk {emb['chunk_index']}: dim={len(emb['embedding'])}, first 5={emb['embedding'][:5]}"
                )
        except Exception as e:
            print(f"Error: {e}")

    asyncio.run(test())
