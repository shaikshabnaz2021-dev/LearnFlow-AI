# LearnFlow AI - Retrieval Port
# Domain interface for hybrid retrieval (vector + FTS via RRF)

from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class RetrievalResult(BaseModel):
    """Result from retrieval operations."""

    chunk_id: UUID
    content: str
    score: float
    source_id: UUID
    metadata: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")


class RetrievalPort(ABC):
    """Abstract port for hybrid retrieval operations.
    Implementations provide vector search, FTS, and hybrid RRF fusion.
    """

    @abstractmethod
    async def hybrid_search(
        self,
        query: str,
        user_id: UUID,
        k: int = 10,
        vector_weight: float = 0.5,
        fts_weight: float = 0.5,
        filters: dict | None = None,
    ) -> list[RetrievalResult]:
        """Hybrid retrieval: vector similarity + FTS fused by Reciprocal Rank Fusion (RRF).

        Args:
            query: Search query string
            user_id: User ID for tenant isolation
            k: Number of results to return
            vector_weight: Weight for vector similarity (0-1)
            fts_weight: Weight for full-text search (0-1)
            filters: Optional filters (source_type, status, date ranges, etc.)

        Returns:
            List of RetrievalResult sorted by fused RRF score

        """

    @abstractmethod
    async def vector_search(
        self,
        query_embedding: list[float],
        user_id: UUID,
        k: int = 60,
        filters: dict | None = None,
    ) -> list[RetrievalResult]:
        """Pure vector similarity search using pgvector.

        Args:
            query_embedding: Query vector embedding
            user_id: User ID for tenant isolation
            k: Number of results to return
            filters: Optional filters

        Returns:
            List of RetrievalResult sorted by cosine similarity

        """

    @abstractmethod
    async def fts_search(
        self,
        query: str,
        user_id: UUID,
        k: int = 60,
        filters: dict | None = None,
    ) -> list[RetrievalResult]:
        """Pure full-text search using PostgreSQL FTS.

        Args:
            query: Search query string
            user_id: User ID for tenant isolation
            k: Number of results to return
            filters: Optional filters

        Returns:
            List of RetrievalResult sorted by FTS rank

        """

    @abstractmethod
    async def get_chunks_by_ids(
        self,
        chunk_ids: list[UUID],
        user_id: UUID,
    ) -> list[RetrievalResult]:
        """Fetch chunks by IDs (for RRF fusion).

        Args:
            chunk_ids: List of chunk UUIDs
            user_id: User ID for tenant isolation

        Returns:
            List of RetrievalResult for the given chunks

        """

    @abstractmethod
    async def get_chunks_by_source(
        self,
        source_id: UUID,
        user_id: UUID,
        limit: int = 100,
    ) -> list[RetrievalResult]:
        """Get all chunks for a source.

        Args:
            source_id: Source UUID
            user_id: User ID for tenant isolation
            limit: Maximum chunks to return

        Returns:
            List of RetrievalResult for the source

        """

    @abstractmethod
    async def rerank(
        self,
        query: str,
        results: list[RetrievalResult],
        top_k: int = 10,
    ) -> list[RetrievalResult]:
        """Optional reranking using cross-encoder (P1 feature).

        Args:
            query: Original query
            results: Initial retrieval results
            top_k: Number of results to rerank

        Returns:
            Reranked results

        """


class RetrievalConfig(BaseModel):
    """Configuration for retrieval operations."""

    # RRF parameters
    rrf_k: int = 60
    rrf_final_k: int = 10

    # Vector search
    vector_k: int = 60
    hnsw_ef_search: int = 100

    # FTS search
    fts_k: int = 60

    # Hybrid weights (must sum to 1.0)
    vector_weight: float = 0.5
    fts_weight: float = 0.5

    # Reranking (P1)
    enable_rerank: bool = False
    rerank_top_k: int = 20
    rerank_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    model_config = ConfigDict(extra="forbid")


class RRFusion:
    """Reciprocal Rank Fusion implementation for hybrid retrieval."""

    def __init__(self, k: int = 60):
        self.k = k

    def fuse(
        self,
        vector_results: list[Any],
        fts_results: list[Any],
        final_k: int = 10,
    ) -> list[Any]:
        """Fuse vector and FTS results using Reciprocal Rank Fusion.

        Args:
            vector_results: List of (chunk_id, score) from vector search, sorted by similarity desc
            fts_results: List of (chunk_id, score) from FTS, sorted by rank desc
            final_k: Number of final results to return

        Returns:
            List of fused results sorted by RRF score

        """
        from collections import defaultdict

        scores = defaultdict(float)

        # Vector results contribution
        for rank, (chunk_id, _) in enumerate(vector_results[: self.k]):
            scores[chunk_id] += 1.0 / (rank + 1 + self.k)

        # FTS results contribution
        for rank, (chunk_id, _) in enumerate(fts_results[: self.k]):
            scores[chunk_id] += 1.0 / (rank + 1 + self.k)

        # Sort by fused score
        fused = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [chunk_id for chunk_id, _ in fused[:final_k]]

    def fuse_with_scores(
        self,
        vector_results: list[tuple],
        fts_results: list[tuple],
        final_k: int = 10,
    ) -> list[tuple]:
        """Fuse results preserving scores.

        Returns:
            List of (chunk_id, fused_score) tuples

        """
        from collections import defaultdict

        scores = defaultdict(float)

        for rank, (chunk_id, _score) in enumerate(vector_results[: self.k]):
            scores[chunk_id] += 1.0 / (rank + 1 + self.k)

        for rank, (chunk_id, _score) in enumerate(fts_results[: self.k]):
            scores[chunk_id] += 1.0 / (rank + 1 + self.k)

        fused = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return fused[:final_k]
