# LearnFlow AI - Embedding Service
# Application service for embedding generation and management

import asyncio
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.ports.retrieval_port import RetrievalPort
from src.infrastructure.database.models import Embedding, EmbeddingVersion, SourceChunk
from src.shared import get_logger, settings
from src.skills.embed_text.extractor import TextEmbedder

logger = get_logger("embedding_service")


class EmbeddingService:
    """Service for embedding generation and management."""

    def __init__(
        self,
        session: AsyncSession,
        retrieval_port: RetrievalPort | None = None,
    ):
        self.session = session
        self.retrieval_port = retrieval_port
        self.embedder = TextEmbedder()

    async def embed_chunks(
        self,
        source_id: UUID,
        user_id: UUID,
        model_id: str | None = None,
    ) -> dict:
        """Generate embeddings for all chunks of a source."""
        logger.info("Generating embeddings for source", source_id=str(source_id))

        # Get chunks for source
        chunks = await self._get_chunks_for_source(source_id, user_id)

        if not chunks:
            raise ValueError(f"No chunks found for source {source_id}")

        # Prepare chunks for embedding
        chunks_data = []
        for chunk in chunks:
            chunks_data.append(
                {
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "token_count": chunk.token_count,
                }
            )

        # Generate embeddings via skill - use provider from settings
        provider = settings.EMBEDDING_PROVIDER
        if provider == "ollama":
            effective_model_id = model_id or settings.OLLAMA_EMBED_MODEL
            dimensions = 768  # nomic-embed-text is 768 dims
        elif provider == "openai":
            effective_model_id = model_id or settings.OPENAI_EMBEDDING_MODEL
            dimensions = settings.OPENAI_EMBEDDING_DIMENSIONS
        else:
            raise ValueError(f"Unknown embedding provider: {provider}")

        from src.skills.embed_text.extractor import TextEmbedder

        embedder = TextEmbedder()

        result = await embedder.embed(
            {
                "chunks": chunks_data,
                "model_id": effective_model_id,
                "dimensions": dimensions,
            }
        )

        embeddings = result.get("embeddings", [])

        # Store embeddings
        stored_count = await self._store_embeddings(source_id, user_id, embeddings, model_id)

        # Update source status
        await self._update_source_embedding_status(source_id, model_id)

        logger.info(
            "Embeddings generated and stored",
            source_id=str(source_id),
            stored=stored_count,
            model=model_id,
        )

        return {
            "status": "success",
            "embeddings_stored": stored_count,
            "model": model_id,
        }

    async def re_embed_source(
        self,
        source_id: UUID,
        user_id: UUID,
        from_version: int,
        to_version: int,
    ) -> dict:
        """Re-embed source chunks with new embedding model version."""
        logger.info(
            "Re-embedding source",
            source_id=str(source_id),
            from_version=from_version,
            to_version=to_version,
        )

        # Get new embedding version
        new_version = await self._get_embedding_version(to_version)
        if not new_version:
            raise ValueError(f"Embedding version {to_version} not found")

        # Get chunks
        chunks = await self._get_chunks_for_source(source_id, user_id)

        # Generate new embeddings
        chunks_data = []
        for chunk in chunks:
            chunks_data.append(
                {
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "token_count": chunk.token_count,
                }
            )

        from src.skills.embed_text.extractor import TextEmbedder

        embedder = TextEmbedder()

        result = await embedder.embed(
            {
                "chunks": chunks_data,
                "model_id": new_version.model_id,
                "dimensions": new_version.dimension,
            }
        )

        embeddings = result.get("embeddings", [])

        # Store new embeddings (new version)
        stored = await self._store_embeddings(
            source_id, user_id, embeddings, new_version.model_id, to_version
        )

        logger.info("Re-embedding completed", source_id=str(source_id), stored=stored)

        return {
            "status": "success",
            "embeddings_stored": stored,
            "from_version": from_version,
            "to_version": to_version,
        }

    async def _get_chunks_for_source(
        self,
        source_id: UUID,
        user_id: UUID,
    ) -> list[Any]:
        """Get all chunks for a source."""
        stmt = (
            select(SourceChunk)
            .where(
                SourceChunk.source_id == source_id,
                SourceChunk.user_id == user_id,
            )
            .order_by(SourceChunk.chunk_index)
        )

        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def _store_embeddings(
        self,
        source_id: UUID,
        user_id: UUID,
        embeddings: list[dict],
        model_id: str,
        version: int | None = None,
    ) -> int:
        """Store embeddings in database."""
        from src.infrastructure.database.models import SourceChunk

        stored = 0
        for emb_data in embeddings:
            # Get chunk by index
            result = await self.session.execute(
                select(SourceChunk).where(
                    SourceChunk.source_id == source_id,
                    SourceChunk.chunk_index == emb_data["chunk_index"],
                )
            )
            chunk = result.scalar_one_or_none()
            if not chunk:
                logger.warning("Chunk not found for embedding", chunk_index=emb_data["chunk_index"])
                continue

            embedding = Embedding(
                chunk_id=chunk.id,
                embedding=emb_data["embedding"],
                model_id=emb_data["model_id"],
                dimension=emb_data["dimension"],
            )
            self.session.add(embedding)
            await self.session.flush()

            # Update chunk with embedding_id
            chunk.embedding_id = embedding.id
            stored += 1

        await self.session.commit()
        return stored

    async def _update_source_embedding_status(
        self,
        source_id: UUID,
        model_id: str,
    ) -> None:
        """Update source status to ready with embedding info."""
        stmt = (
            update(SourceChunk.__table__)
            .where(SourceChunk.source_id == source_id)
            .values(
                status="ready",
                completed_at=datetime.utcnow(),
                embedding_model_version=1,  # Current active version
            )
        )
        await self.session.execute(stmt)
        await self.session.commit()

    async def _get_embedding_version(self, version: int) -> Any | None:
        stmt = select(EmbeddingVersion).where(EmbeddingVersion.version == version)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_embedding_version(self) -> Any | None:
        """Get currently active embedding version."""
        stmt = select(EmbeddingVersion).where(EmbeddingVersion.is_active)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class EmbeddingJobHandler:
    """Handler for embedding jobs from queue."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.embedding_service = EmbeddingService(session)

    async def handle_embed_job(self, job) -> dict:
        """Handle embed job from queue."""
        payload = job.payload
        source_id = payload.get("source_id")
        user_id = job.user_id

        return await self.embedding_service.embed_chunks(source_id, user_id)


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        pass

    asyncio.run(test())
