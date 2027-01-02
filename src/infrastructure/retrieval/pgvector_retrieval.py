# LearnFlow AI - pgvector Retrieval Implementation
# PostgreSQL + pgvector hybrid retrieval (vector + FTS via RRF)

import asyncio
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.ports.retrieval_port import (
    RetrievalConfig,
    RetrievalPort,
    RetrievalResult,
    RRFusion,
)
from src.shared import get_logger
from src.shared.exceptions import ConfigurationError

logger = get_logger("pgvector_retrieval")


class PgvectorRetrievalPort(RetrievalPort):
    """PostgreSQL + pgvector implementation of RetrievalPort.
    Provides hybrid retrieval: vector similarity + FTS via RRF.
    """

    def __init__(
        self,
        session: AsyncSession,
        config: Any | None = None,
        model_gateway: Any | None = None,
    ):
        self.session = session
        self.config = RetrievalConfig()
        self.rrf = RRFusion(k=60)
        self.model_gateway = None
        self._model_gateway = None
        self._active_embedding_version = None

    def _get_model_gateway(self):
        if self._model_gateway is None:
            from src.infrastructure.ai.model_gateway import get_model_gateway

            self._model_gateway = get_model_gateway()
        return self._model_gateway

    async def _get_active_embedding_info(self):
        """Get active embedding version info (model_id, dimension, table_name)."""
        if self._active_embedding_version is None:
            stmt = (
                text("SELECT model_id, dimension FROM embedding_versions WHERE is_active = true")
            )
            result = await self.session.execute(stmt)
            row = result.first()
            if not row:
                raise ConfigurationError("No active embedding version configured")
            model_id, dimension = row
            if dimension == 768:
                table_name = "embeddings_768"
            elif dimension == 1536:
                table_name = "embeddings"
            else:
                raise ConfigurationError(f"Unsupported embedding dimension: {dimension}")
            self._active_embedding_version = {
                "model_id": model_id,
                "dimension": dimension,
                "table_name": table_name,
            }
        return self._active_embedding_version

    async def hybrid_search(
        self,
        query: str,
        user_id: UUID,
        k: int = 10,
        vector_weight: float = 0.5,
        fts_weight: float = 0.5,
        filters: dict | None = None,
    ) -> list[RetrievalResult]:
        """Hybrid retrieval: vector similarity + FTS fused by RRF."""
        logger.debug("Hybrid search requested", user_id=str(user_id), query=query, k=k)

        # Generate query embedding
        model_gateway = self._get_model_gateway()
        query_embedding = await model_gateway.embed(
            texts=[query],
            capability="embedding/default",
        )
        query_vector = query_embedding[0]

        # Run vector and FTS searches in parallel
        vector_task = self.vector_search(query_vector, user_id, k=60)
        fts_task = self.fts_search(query, user_id, k=60)

        vector_results, fts_results = await asyncio.gather(vector_task, fts_task)

        # Fuse results using RRF
        fused_chunk_ids = self.rrf.fuse(vector_results, fts_results, final_k=k)

        # Fetch full chunk data for fused results
        if not fused_chunk_ids:
            return []

        chunks = await self.get_chunks_by_ids(
            fused_chunk_ids, UUID("00000000-0000-0000-0000-000000000000")
        )  # Will be filtered by RLS

        # Map results by chunk_id for ordering
        chunk_map = {c.chunk_id: c for c in chunks}
        results = []
        for chunk_id in fused_chunk_ids:
            if chunk_id in chunk_map:
                results.append(chunk_map[chunk_id])

        logger.debug("Hybrid search completed", results=len(results), user_id=str(user_id))
        return results[: self.config.rrf_final_k]

    async def vector_search(
        self,
        query_embedding: list[float],
        user_id: UUID,
        k: int = 60,
        filters: dict | None = None,
    ) -> list[RetrievalResult]:
        """Pure vector similarity search using pgvector HNSW index.

        Resolves active embedding model and queries the matching store.
        Validates query vector dimension matches store dimension.
        """
        logger.debug("Vector search requested", user_id=str(user_id), k=k)

        # Get active embedding info
        embed_info = await self._get_active_embedding_info()
        expected_dim = embed_info["dimension"]
        table_name = embed_info["table_name"]

        # Validate query vector dimension
        if len(query_embedding) != expected_dim:
            raise ConfigurationError(
                f"Query vector dimension ({len(query_embedding)}) does not match "
                f"active embedding store dimension ({expected_dim}). "
                f"Active model: {embed_info['model_id']}"
            )

        result = await self.session.execute(
            text(f"""
                SELECT
                    sc.id,
                    sc.content,
                    sc.source_id,
                    sc.metadata,
                    1 - (e.embedding <=> :query_vector) as score
                FROM source_chunks sc
                JOIN {table_name} e ON e.chunk_id = sc.id
                WHERE sc.user_id = :user_id
                ORDER BY e.embedding <=> :query_vector
                LIMIT :k
            """),
            {
                "query_vector": str(query_embedding),
                "user_id": user_id,
                "k": k,
            },
        )

        results = []
        for row in result:
            results.append(
                RetrievalResult(
                    chunk_id=row.id,
                    content=row.content,
                    score=row.score,
                    source_id=row.source_id,
                    metadata=row.metadata or {},
                )
            )

        logger.debug(
            "Vector search completed",
            results=len(results),
            table=table_name,
            model=embed_info["model_id"],
        )
        return results

    async def fts_search(
        self,
        query: str,
        user_id: UUID,
        k: int = 60,
        filters: dict | None = None,
    ) -> list[RetrievalResult]:
        """Pure full-text search using the GIN expression index on source_chunks.content.

        The committed GIN index is on to_tsvector('english', content) — there is
        no fts_vector column.  We match the index by using the same expression in
        both the WHERE predicate and the ts_rank_cd() scoring call.
        websearch_to_tsquery() is used instead of the previous raw '&' join so
        that phrase syntax and negation are handled correctly.
        """
        logger.debug("FTS search requested", user_id=str(user_id), query=query, k=k)

        result = await self.session.execute(
            text("""
                SELECT
                    sc.id,
                    sc.content,
                    sc.source_id,
                    sc.metadata,
                    ts_rank_cd(
                        to_tsvector('english', sc.content),
                        websearch_to_tsquery('english', :fts_query)
                    ) AS rank
                FROM source_chunks sc
                WHERE sc.user_id = :user_id
                  AND to_tsvector('english', sc.content) @@ websearch_to_tsquery('english', :fts_query)
                ORDER BY rank DESC
                LIMIT :k
            """),
            {
                "fts_query": query,
                "user_id": user_id,
                "k": k,
            },
        )

        results = []
        for row in result:
            results.append(
                RetrievalResult(
                    chunk_id=row.id,
                    content=row.content,
                    score=float(row.rank),
                    source_id=row.source_id,
                    metadata=row.metadata or {},
                )
            )

        logger.debug("FTS search completed", results=len(results))
        return results

    async def get_chunks_by_ids(
        self,
        chunk_ids: list[UUID],
        user_id: UUID,
    ) -> list[RetrievalResult]:
        """Fetch chunks by IDs (for RRF fusion)."""
        if not chunk_ids:
            return []

        # Build IN clause
        ",".join([f"'{cid}'" for cid in chunk_ids])

        result = await self.session.execute(
            text(f"""  # nosec: B608
                SELECT
                    sc.id,
                    sc.content,
                    sc.source_id,
                    sc.metadata,
                    1.0 as score
                FROM source_chunks sc
                WHERE sc.id IN ({",".join([f":cid_{i}" for i in range(len(chunk_ids))])})
                  AND sc.user_id = :user_id
            """),
            {f"cid_{i}": cid for i, cid in enumerate(chunk_ids)} | {"user_id": user_id},
        )

        results = []
        for row in result:
            results.append(
                RetrievalResult(
                    chunk_id=row.id,
                    content=row.content,
                    score=1.0,
                    source_id=row.source_id,
                    metadata=row.metadata or {},
                )
            )

        return results

    async def get_chunks_by_source(
        self,
        source_id: UUID,
        user_id: UUID,
        limit: int = 100,
    ) -> list[RetrievalResult]:
        """Get all chunks for a source."""
        result = await self.session.execute(
            text("""
                SELECT
                    sc.id,
                    sc.content,
                    sc.source_id,
                    sc.metadata,
                    1.0 as score
                FROM source_chunks sc
                WHERE sc.source_id = :source_id
                  AND sc.user_id = :user_id
                ORDER BY sc.chunk_index
                LIMIT :limit
            """),
            {"source_id": source_id, "user_id": user_id, "limit": limit},
        )

        results = []
        for row in result:
            results.append(
                RetrievalResult(
                    chunk_id=row.id,
                    content=row.content,
                    score=1.0,
                    source_id=row.source_id,
                    metadata=row.metadata or {},
                )
            )

        return results

    async def rerank(
        self,
        query: str,
        results: list[RetrievalResult],
        top_k: int = 10,
    ) -> list[RetrievalResult]:
        """Cross-encoder reranking (P1 feature - not implemented in MVP)."""
        # Placeholder for cross-encoder reranking (P1)
        logger.warning("Reranking not implemented in MVP - returning original results")
        return results[:top_k]


class PgvectorRetrievalPortFactory:
    """Factory for creating PgvectorRetrievalPort instances."""

    @staticmethod
    def create(session: AsyncSession) -> "PgvectorRetrievalPort":
        return PgvectorRetrievalPort(session)
