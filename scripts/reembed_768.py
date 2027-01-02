#!/usr/bin/env python
"""Guarded re-embedding tool for LearnFlow AI.

Migrates legacy 1536-dim embeddings to 768-dim nomic-embed-text store (embeddings_768).

Requirements:
- LEARNFLOW_ALLOW_EMBEDDING_MIGRATION=true environment variable
- Explicit --confirm flag
- Resumable (skips chunks already present)
- Retryable
- Rollback subcommand to flip retrieval back to legacy store WITHOUT dropping data
- Post-run assertions: persisted vector dimensions, retrieval returns source chunk id for its own text

Usage:
    python scripts/reembed_768.py --confirm          # Run migration
    python scripts/reembed_768.py --rollback --confirm  # Rollback (flip retrieval back to legacy)
    python scripts/reembed_768.py --inventory        # Show inventory without migrating
"""

import asyncio
import os
import sys
from argparse import ArgumentParser
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import select, delete, func, text
from sqlalchemy.ext.asyncio import AsyncSession

# Add src to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.infrastructure.database.models import Embedding, Embedding768, SourceChunk, EmbeddingVersion, Source
from src.shared import get_db_session, get_logger, settings
from src.skills.embed_text.extractor import TextEmbedder
from src.shared.exceptions import ConfigurationError

logger = get_logger("reembed_768")


class ReembedTool:
    """Guarded re-embedding tool for 768-dim migration."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.embedder = TextEmbedder()

    async def inventory(self) -> dict:
        """Inventory legacy embeddings and source chunks by source/model."""
        # Count legacy embeddings
        legacy_count = await self.session.execute(
            select(func.count()).select_from(Embedding)
        )
        legacy_total = legacy_count.scalar()

        # Count 768 embeddings
        embeddings_768_count = await self.session.execute(
            select(func.count()).select_from(Embedding768)
        )
        embeddings_768_total = embeddings_768_count.scalar()

        # Count source chunks
        chunks_count = await self.session.execute(
            select(func.count()).select_from(SourceChunk)
        )
        chunks_total = chunks_count.scalar()

        # Legacy embeddings by model
        legacy_by_model = await self.session.execute(
            select(Embedding.model_id, func.count())
            .group_by(Embedding.model_id)
        )
        legacy_models = {row[0]: row[1] for row in legacy_by_model}

        # 768 embeddings by model
        embeddings_768_by_model = await self.session.execute(
            select(Embedding768.model_id, func.count())
            .group_by(Embedding768.model_id)
        )
        embeddings_768_models = {row[0]: row[1] for row in embeddings_768_by_model}

        # Sources with legacy embeddings but no 768
        sources_with_legacy = await self.session.execute(
            text("""
                SELECT s.id, s.title, s.embedding_model_version, COUNT(e.id) as emb_count
                FROM sources s
                JOIN source_chunks sc ON sc.source_id = s.id
                JOIN embeddings e ON e.chunk_id = sc.id
                LEFT JOIN embeddings_768 e768 ON e768.chunk_id = sc.id
                WHERE e768.id IS NULL
                GROUP BY s.id, s.title, s.embedding_model_version
                ORDER BY emb_count DESC
            """)
        )
        sources_legacy_only = [
            {"source_id": str(row[0]), "title": row[1], "embedding_version": row[2], "legacy_embeddings": row[3]}
            for row in sources_with_legacy
        ]

        # Sources with both legacy and 768
        sources_both = await self.session.execute(
            text("""
                SELECT s.id, s.title, COUNT(e.id) as legacy_count, COUNT(e768.id) as embeddings_768_count
                FROM sources s
                JOIN source_chunks sc ON sc.source_id = s.id
                JOIN embeddings e ON e.chunk_id = sc.id
                JOIN embeddings_768 e768 ON e768.chunk_id = sc.id
                GROUP BY s.id, s.title
            """)
        )
        sources_both_list = [
            {"source_id": str(row[0]), "title": row[1], "legacy_count": row[2], "embeddings_768_count": row[3]}
            for row in sources_both
        ]

        return {
            "legacy_embeddings_total": legacy_total,
            "embeddings_768_total": embeddings_768_total,
            "source_chunks_total": chunks_total,
            "legacy_by_model": legacy_models,
            "embeddings_768_by_model": embeddings_768_models,
            "sources_legacy_only": sources_legacy_only,
            "sources_both": sources_both_list,
        }

    async def reembed(
        self,
        source_id: Optional[UUID] = None,
        batch_size: int = 10,
    ) -> dict:
        """Re-embed eligible chunks via Ollama nomic-embed-text into embeddings_768."""
        # Verify Ollama is configured
        if settings.EMBEDDING_PROVIDER != "ollama":
            raise ConfigurationError("Re-embedding requires EMBEDDING_PROVIDER=ollama")

        if settings.OLLAMA_EMBED_MODEL != "nomic-embed-text":
            raise ConfigurationError("Re-embedding requires OLLAMA_EMBED_MODEL=nomic-embed-text")

        # Get active embedding version for nomic-embed-text
        active_version = await self.session.execute(
            select(EmbeddingVersion).where(
                EmbeddingVersion.model_id == "nomic-embed-text",
                EmbeddingVersion.is_active == True
            )
        )
        version = active_version.scalars().first()
        if not version:
            raise ConfigurationError("No active nomic-embed-text embedding version found")

        # Find chunks that have legacy embeddings but no 768 embedding
        if source_id:
            query = text("""
                SELECT sc.id, sc.source_id, sc.chunk_index, sc.content, sc.token_count
                FROM source_chunks sc
                JOIN embeddings e ON e.chunk_id = sc.id
                LEFT JOIN embeddings_768 e768 ON e768.chunk_id = sc.id
                WHERE e768.id IS NULL
                AND sc.source_id = :source_id
                ORDER BY sc.chunk_index
            """)
            params = {"source_id": source_id}
        else:
            query = text("""
                SELECT sc.id, sc.source_id, sc.chunk_index, sc.content, sc.token_count
                FROM source_chunks sc
                JOIN embeddings e ON e.chunk_id = sc.id
                LEFT JOIN embeddings_768 e768 ON e768.chunk_id = sc.id
                WHERE e768.id IS NULL
                ORDER BY sc.source_id, sc.chunk_index
            """)
            params = {}

        result = await self.session.execute(query, params)
        chunks = [
            {
                "chunk_id": row[0],
                "source_id": row[1],
                "chunk_index": row[2],
                "content": row[3],
                "token_count": row[4],
            }
            for row in result
        ]

        if not chunks:
            return {
                "status": "success",
                "message": "No eligible chunks found for re-embedding",
                "reembedded": 0,
                "skipped": 0,
            }

        logger.info("Found eligible chunks for re-embedding", count=len(chunks))

        # Process in batches
        reembedded = 0
        skipped = 0
        errors = []

        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]

            # Prepare for embedding
            chunks_data = [
                {
                    "chunk_index": c["chunk_index"],
                    "content": c["content"],
                    "token_count": c["token_count"],
                }
                for c in batch
            ]

            try:
                embed_result = await self.embedder.embed({
                    "chunks": chunks_data,
                    "model_id": "nomic-embed-text",
                    "dimensions": 768,
                })

                embeddings = embed_result.get("embeddings", [])

                # Store in embeddings_768
                for emb_data in embeddings:
                    chunk_idx = emb_data["chunk_index"]
                    chunk = next((c for c in batch if c["chunk_index"] == chunk_idx), None)
                    if not chunk:
                        logger.warning("Chunk not found for embedding result", chunk_index=chunk_idx)
                        continue

                    # Double-check not already embedded (race condition guard)
                    existing = await self.session.execute(
                        select(Embedding768).where(Embedding768.chunk_id == chunk["chunk_id"])
                    )
                    if existing.scalars().first():
                        skipped += 1
                        continue

                    embedding = Embedding768(
                        chunk_id=chunk["chunk_id"],
                        embedding=emb_data["embedding"],
                        model_id=emb_data["model_id"],
                        dimension=emb_data["dimension"],
                    )
                    self.session.add(embedding)
                    reembedded += 1

                await self.session.commit()
                logger.info("Batch re-embedded", batch=i // batch_size + 1, count=len(embeddings))

            except Exception as e:
                await self.session.rollback()
                logger.error("Batch re-embedding failed", error=str(e), batch=i // batch_size + 1)
                errors.append({"batch": i // batch_size + 1, "error": str(e)})
                # Continue with next batch

        return {
            "status": "success" if not errors else "partial",
            "reembedded": reembedded,
            "skipped": skipped,
            "errors": errors,
        }

    async def rollback(self) -> dict:
        """Flip retrieval back to legacy store by deactivating nomic-embed-text version."""
        # Get nomic-embed-text version
        nomic_version = await self.session.execute(
            select(EmbeddingVersion).where(EmbeddingVersion.model_id == "nomic-embed-text")
        )
        nomic = nomic_version.scalars().first()

        if not nomic:
            return {"status": "success", "message": "nomic-embed-text version not found, nothing to rollback"}

        # Get text-embedding-3-small version
        openai_version = await self.session.execute(
            select(EmbeddingVersion).where(
                EmbeddingVersion.model_id == "text-embedding-3-small",
                EmbeddingVersion.dimension == 1536
            )
        )
        openai = openai_version.scalars().first()

        if not openai:
            raise ConfigurationError("text-embedding-3-small (1536) version not found for rollback")

        # Deactivate nomic-embed-text, activate text-embedding-3-small
        nomic.is_active = False
        nomic.activated_at = None
        openai.is_active = True
        openai.activated_at = datetime.utcnow()

        await self.session.commit()

        logger.warning("Rollback completed: retrieval flipped to legacy embeddings (text-embedding-3-small)")

        return {
            "status": "success",
            "message": "Rollback completed. Active embedding is now text-embedding-3-small (1536). "
                       "embeddings_768 table and data preserved.",
            "active_model": "text-embedding-3-small",
            "active_dimension": 1536,
        }

    async def validate(self) -> dict:
        """Post-run validation: check dimensions and retrieval round-trip."""
        # Check all embeddings_768 have dimension 768
        dim_check = await self.session.execute(
            select(func.count()).select_from(Embedding768).where(Embedding768.dimension != 768)
        )
        bad_dims = dim_check.scalar()

        # Check vector dimensions match stored dimension
        # (pgvector returns vectors as strings, need to parse)
        sample_check = await self.session.execute(
            text("SELECT chunk_id, embedding FROM embeddings_768 LIMIT 10")
        )
        samples = []
        for row in sample_check:
            chunk_id = str(row[0])
            vec = row[1]
            if isinstance(vec, str):
                import ast
                vec = ast.literal_eval(vec)
            samples.append((chunk_id, vec))

        vector_mismatches = 0
        for chunk_id, vec in samples:
            if vec is not None and len(vec) != 768:
                vector_mismatches += 1

        # Retrieval round-trip test: for each sample chunk, query with its own text
        # and verify the chunk_id is in results
        retrieval_ok = 0
        retrieval_failed = 0

        if samples:
            from src.infrastructure.ai.model_gateway import get_model_gateway
            model_gateway = get_model_gateway()

            for chunk_id, vec in samples:
                # Get chunk content
                chunk = await self.session.execute(
                    select(SourceChunk).where(SourceChunk.id == UUID(chunk_id))
                )
                chunk_obj = chunk.scalars().first()
                if not chunk_obj:
                    retrieval_failed += 1
                    continue

                # Generate query embedding
                query_emb = await model_gateway.embed(
                    texts=[chunk_obj.content],
                    capability="embedding/default"
                )
                query_vec = query_emb[0]

                # Search
                from src.infrastructure.retrieval.pgvector_retrieval import PgvectorRetrievalPort
                port = PgvectorRetrievalPort(self.session)
                results = await port.vector_search(query_vec, chunk_obj.user_id, k=5)

                # Check if our chunk is in results
                found = any(r.chunk_id == chunk_obj.id for r in results)
                if found:
                    retrieval_ok += 1
                else:
                    retrieval_failed += 1
                    logger.warning("Retrieval round-trip failed", chunk_id=chunk_id)

        return {
            "embeddings_768_bad_dimension_count": bad_dims,
            "vector_mismatches": vector_mismatches,
            "retrieval_roundtrip_ok": retrieval_ok,
            "retrieval_roundtrip_failed": retrieval_failed,
            "all_passed": bad_dims == 0 and vector_mismatches == 0 and retrieval_failed == 0,
        }


async def main():
    parser = ArgumentParser(description="Guarded re-embedding tool for 768-dim migration")
    parser.add_argument("--inventory", action="store_true", help="Show inventory only")
    parser.add_argument("--confirm", action="store_true", help="Confirm migration/rollback (required)")
    parser.add_argument("--rollback", action="store_true", help="Rollback: flip retrieval to legacy store")
    parser.add_argument("--validate", action="store_true", help="Run post-migration validation")
    parser.add_argument("--source-id", type=str, help="Specific source ID to re-embed")
    parser.add_argument("--batch-size", type=int, default=10, help="Batch size for re-embedding")

    args = parser.parse_args()

    # Check environment guard
    if not args.inventory and not args.validate:
        if os.environ.get("LEARNFLOW_ALLOW_EMBEDDING_MIGRATION") != "true":
            print("ERROR: LEARNFLOW_ALLOW_EMBEDDING_MIGRATION=true required (set in environment)")
            sys.exit(1)
        if not args.confirm:
            print("ERROR: --confirm flag required for migration/rollback")
            sys.exit(1)

    # Database session
    async with get_db_session() as session:
        tool = ReembedTool(session)

        if args.inventory:
            inv = await tool.inventory()
            print("=== Inventory ===")
            print(f"Legacy embeddings (1536): {inv['legacy_embeddings_total']}")
            print(f"  By model: {inv['legacy_by_model']}")
            print(f"Embeddings_768: {inv['embeddings_768_total']}")
            print(f"  By model: {inv['embeddings_768_by_model']}")
            print(f"Source chunks total: {inv['source_chunks_total']}")
            print(f"Sources with legacy only: {len(inv['sources_legacy_only'])}")
            print(f"Sources with both: {len(inv['sources_both'])}")
            if inv['sources_legacy_only']:
                print("\nSources needing migration:")
                for s in inv['sources_legacy_only'][:10]:
                    print(f"  {s['source_id']} - {s['title']} - {s['legacy_embeddings']} chunks")

        elif args.rollback:
            result = await tool.rollback()
            print(f"Rollback: {result}")

        elif args.validate:
            result = await tool.validate()
            print(f"Validation: {result}")
            if not result['all_passed']:
                sys.exit(1)

        else:
            source_id = UUID(args.source_id) if args.source_id else None
            result = await tool.reembed(source_id=source_id, batch_size=args.batch_size)
            print(f"Re-embedding: {result}")
            if result['status'] == 'partial' and result.get('errors'):
                sys.exit(1)

            # Auto-run validation
            print("\nRunning validation...")
            val = await tool.validate()
            print(f"Validation: {val}")
            if not val['all_passed']:
                sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
