# LearnFlow AI - Q&A Service
# Grounded question-answering: hybrid retrieval → RRF → context assembly → ModelGateway

# TODO OD-3: This endpoint is synchronous JSON (option a per contract §2.4).
# When streaming is approved, upgrade to SSE (text/event-stream) emitting token deltas
# and a final citations event. See OD-3 in knowledge-engine.md.

# TODO OD-5: Q&A interaction persistence. Currently answers are ephemeral (by design,
# D-026). When approved, write each exchange to audit_logs JSONB with
# event_type='qa_ask' or a dedicated qa_interactions table.

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.ports.retrieval_port import RetrievalResult, RRFusion
from src.infrastructure.ai.model_gateway import ModelGateway, get_model_gateway
from src.infrastructure.retrieval.pgvector_retrieval import PgvectorRetrievalPort
from src.shared import get_logger

logger = get_logger("qa_service")

_INSUFFICIENT_ANSWER = "I couldn't find enough information in your sources to answer this question."


def _build_model_profile(result_model: str) -> str:
    """Return capability profile label used for the response field."""
    return "text-gen/standard"


def _normalize_rrf_score(score: float, max_score: float) -> float:
    """Normalize an RRF score to [0, 1]."""
    if max_score <= 0:
        return 0.0
    return min(1.0, score / max_score)


class QAService:
    """Service for grounded Q&A via hybrid retrieval and ModelGateway."""

    def __init__(
        self,
        session: AsyncSession,
        model_gateway: ModelGateway | None = None,
    ) -> None:
        self.session = session
        self._model_gateway = model_gateway

    def _get_model_gateway(self) -> ModelGateway:
        if self._model_gateway is None:
            self._model_gateway = get_model_gateway()
        return self._model_gateway

    async def ask(
        self,
        question: str,
        user_id: UUID,
        source_ids: list[UUID] | None = None,
        k: int = 10,
    ) -> dict:
        """Grounded Q&A pipeline.

        Steps:
        1. hybrid_search (with FTS fallback for OD-7 defect)
        2. RRF fusion to pick top-k chunks
        3. Context assembly
        4. ModelGateway.complete
        5. Answer validation and citation mapping
        6. Degrade to insufficient_evidence if no supported claims remain
        """
        retrieval_port = PgvectorRetrievalPort(self.session)
        model_gateway = self._get_model_gateway()
        rrf = RRFusion(k=60)

        filters: dict | None = None
        if source_ids:
            filters = {"source_ids": [str(sid) for sid in source_ids]}

        # Step 1: Hybrid search with OD-7 fallback
        # TODO: Remove the vector_search fallback once the stabilization branch merges
        # the fix for OD-7 (fts_vector column missing in source_chunks).
        raw_results: list[RetrievalResult] = []
        try:
            raw_results = await retrieval_port.hybrid_search(
                query=question,
                user_id=user_id,
                k=k * 6,  # Retrieve generously for RRF
                filters=filters,
            )
        except Exception as hybrid_err:
            logger.warning(
                "hybrid_search failed (OD-7 FTS defect); falling back to vector_search",
                error=str(hybrid_err),
            )
            try:
                # For vector-only fallback we need to embed the query first
                query_embedding = await model_gateway.embed(
                    texts=[question],
                    capability="embedding/default",
                )
                raw_results = await retrieval_port.vector_search(
                    query_embedding=query_embedding[0],
                    user_id=user_id,
                    k=k * 6,
                    filters=filters,
                )
            except Exception as vec_err:
                logger.error("vector_search also failed", error=str(vec_err))
                raw_results = []

        # Filter to requested source_ids (non-owned are silently excluded per contract)
        if source_ids:
            source_id_set = set(source_ids)
            raw_results = [r for r in raw_results if r.source_id in source_id_set]

        retrieved_chunk_count = len(raw_results)

        if retrieved_chunk_count == 0:
            return _insufficient_response(question)

        # Step 2: RRF fusion — build (chunk_id, score) tuples from raw results
        # hybrid_search already applies RRF internally; use raw scores for final fusion
        scored_pairs = [(r.chunk_id, r.score) for r in raw_results]
        # Apply RRF on a single list (vector-only or already fused); take top-k
        fused = rrf.fuse_with_scores(scored_pairs, [], final_k=k)

        # Build lookup from chunk_id to result
        result_map: dict[UUID, RetrievalResult] = {r.chunk_id: r for r in raw_results}

        top_chunks: list[tuple[UUID, float]] = []
        for chunk_id, score in fused:
            if chunk_id in result_map:
                top_chunks.append((chunk_id, score))

        if not top_chunks:
            return _insufficient_response(question)

        # Step 3: Context assembly
        context_lines: list[str] = []
        for idx, (chunk_id, _score) in enumerate(top_chunks):
            chunk = result_map[chunk_id]
            context_lines.append(f"[{idx}] {chunk.content}")
        context_text = "\n\n".join(context_lines)

        # Step 4: ModelGateway.complete
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a helpful tutor. Answer the user's question using ONLY the "
                    "provided context chunks. For every claim in your answer, include a "
                    "citation marker [N] referencing the chunk index. "
                    "If the context does not contain enough information, say so explicitly "
                    "and do not fabricate an answer."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Context:\n{context_text}\n\n"
                    f"Question: {question}\n\n"
                    "Answer (with [N] citation markers for each claim):"
                ),
            },
        ]

        try:
            model_result = await model_gateway.complete(
                messages=messages,
                capability="text-gen/standard",
                temperature=0.3,
                max_tokens=1024,
            )
            answer_text = model_result.content
            model_profile = _build_model_profile(model_result.model)
        except Exception as exc:
            from src.shared.exceptions import ProviderUnavailableError

            raise ProviderUnavailableError(f"ModelGateway unavailable: {exc}") from exc

        # Step 5: Answer validation — map cited [N] markers to chunk_ids
        import re

        cited_indices: set[int] = set()
        for match in re.finditer(r"\[(\d+)\]", answer_text):
            idx = int(match.group(1))
            if 0 <= idx < len(top_chunks):
                cited_indices.add(idx)

        # Build citation list from cited indices
        max_rrf_score = max((s for _, s in top_chunks), default=1.0)
        citations = []
        for idx in sorted(cited_indices):
            chunk_id, rrf_score = top_chunks[idx]
            chunk = result_map[chunk_id]
            citations.append(
                {
                    "chunk_id": str(chunk_id),
                    "source_id": str(chunk.source_id),
                    "source_title": chunk.metadata.get("source_title", ""),
                    "passage": chunk.content,
                    "confidence": round(_normalize_rrf_score(rrf_score, max_rrf_score), 4),
                }
            )

        # Degrade to insufficient_evidence if no supported claims remain
        if not citations:
            return _insufficient_response(question)

        return {
            "answer": answer_text,
            "citations": citations,
            "retrieved_chunk_count": retrieved_chunk_count,
            "model_profile": model_profile,
            "insufficient_evidence": False,
            "question": question,
        }


def _insufficient_response(question: str) -> dict:
    return {
        "answer": _INSUFFICIENT_ANSWER,
        "citations": [],
        "retrieved_chunk_count": 0,
        "model_profile": "text-gen/standard",
        "insufficient_evidence": True,
        "question": question,
    }
