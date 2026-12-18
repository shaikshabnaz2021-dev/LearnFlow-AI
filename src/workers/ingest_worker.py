# LearnFlow AI - Ingest Worker
# Processes source import jobs: extract → chunk → embed

import asyncio
import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from src.shared import get_logger, get_db, get_settings
from src.shared.exceptions import InternalError
from src.infrastructure.database.models import Source, SourceChunk, Embedding, Job
from src.infrastructure.repositories.source_repository import SourceRepository
from src.infrastructure.repositories.job_repository import JobRepository
from src.infrastructure.storage.s3_client import get_s3_client
from src.skills.extract_pdf.extractor import PDFExtractor
from src.skills.extract_text.extractor import TextExtractor
from src.skills.extract_youtube.extractor import YouTubeExtractor
from src.skills.chunk_text.extractor import TextChunker
from src.skills.embed_text.extractor import TextEmbedder

logger = get_logger("ingest_worker")


class IngestWorker:
    """Worker for processing source ingestion jobs."""

    def __init__(self):
        self.pdf_extractor = PDFExtractor()
        self.text_extractor = TextExtractor()
        self.youtube_extractor = YouTubeExtractor()
        self.chunker = TextChunker()
        self.embedder = TextEmbedder()

    async def process_job(self, job) -> Dict:
        """Process an ingestion job."""
        logger.info("Processing ingest job", job_id=str(job.id), job_type=job.job_type)

        try:
            if job.job_type == "ingest_extract":
                return await self._process_extract(job)
            elif job.job_type == "ingest_chunk":
                return await self._process_chunk(job)
            elif job.job_type == "ingest_embed":
                return await self._process_embed(job)
            else:
                raise ValueError(f"Unknown job type: {job.job_type}")

        except Exception as e:
            logger.error("Job processing failed", job_id=str(job.id), error=str(e))
            raise

    async def _process_extract(self, job) -> Dict:
        """Extract content from source (PDF, YouTube, text, etc.)."""
        payload = job.payload
        source_id = payload.get("source_id")
        source_type = payload.get("source_type")

        logger.info("Extracting content", source_id=source_id, type=source_type)

        # Get source from database
        async with get_db() as session:
            from src.infrastructure.repositories.source_repository import SourceRepository
            source_repo = SourceRepository(session)
            source = await source_repo.get_by_id(source_id, job.user_id)

        if not source:
            raise ValueError(f"Source {source_id} not found")

        # Extract based on source type
        extracted_chunks = []
        extraction_method = ""

        if source.type == "pdf":
            result = await PDFExtractor().extract({
                "file_path": source.s3_key or "",
                "s3_bucket": source.s3_bucket,
                "s3_key": source.s3_key,
            })
            extracted_chunks = result.get("chunks", [])
            extraction_method = result.get("extraction_method", "pdfplumber")

        elif source.type == "youtube":
            result = await YouTubeExtractor().extract({
                "url": source.original_url,
                "prefer_captions": True,
            })
            extracted_chunks = result.get("chunks", [])
            extraction_method = result.get("extraction_method", "youtube-transcript-api")

        elif source.type in ["text", "markdown"]:
            # Get content from S3 or metadata
            content = ""
            if source.s3_key and source.s3_bucket:
                from src.infrastructure.storage.s3_client import get_s3_client
                s3_client = get_s3_client()
                content = (await s3_client.download_file(source.s3_bucket, source.s3_key)).decode("utf-8")
            else:
                content = source.metadata.get("content", "")

            result = await TextExtractor().extract({
                "content": content,
                "source_type": source.type,
            })
            extracted_chunks = result.get("chunks", [])
            extraction_method = "text-extraction"

        else:
            raise ValueError(f"Unsupported source type: {source.type}")

        if not extracted_chunks:
            raise ValueError("No content extracted from source")

        # Update source status
        from src.infrastructure.repositories.source_repository import SourceRepository
        async with get_db() as session:
            source_repo = SourceRepository(session)
            await source_repo.update_status(
                UUID(source_id),
                "extracting",
            )
            await session.commit()

        logger.info("Extraction completed", source_id=source_id, chunks=len(extracted_chunks))

        # Chunk the extracted text
        all_chunks = []
        for chunk in extracted_chunks:
            chunk_result = await TextChunker().chunk({
                "text": chunk["content"],
                "target_tokens": 500,
                "overlap_ratio": 0.15,
            })
            all_chunks.extend(chunk_result["chunks"])

        # Store chunks in database
        await self._store_chunks(source_id, job.user_id, all_chunks)

        # Update source with chunk count
        async with get_db() as session:
            from src.infrastructure.repositories.source_repository import SourceRepository
            source_repo = SourceRepository(session)
            await source_repo.update_chunk_count(source_id, len(all_chunks))
            await source_repo.update_status(UUID(source_id), "embedding")
            await session.commit()

        # Enqueue chunking jobs (or proceed to embedding)
        # For now, proceed directly to embedding
        logger.info("Extraction phase complete", source_id=source_id, chunks=len(all_chunks))

        return {
            "status": "success",
            "chunks_extracted": len(extracted_chunks),
            "chunks_after_chunking": len(all_chunks),
            "extraction_method": extraction_method,
        }

    async def _process_chunk(self, job) -> Dict:
        """Chunk extracted text (if separate step)."""
        # This is now handled in _process_extract
        # But could be a separate step for very large documents
        return {"status": "success", "message": "Chunking handled in extract phase"}

    async def _process_embed(self, job) -> Dict:
        """Generate embeddings for source chunks."""
        source_id = job.payload.get("source_id")

        logger.info("Generating embeddings", source_id=source_id)

        # Get chunks for source
        from src.infrastructure.repositories.source_repository import SourceRepository
        async with get_db() as session:
            source_repo = SourceRepository(session)
            chunks, _ = await source_repo.list_chunks_paginated(source_id, limit=10000)

        if not chunks:
            raise ValueError(f"No chunks found for source {source_id}")

        # Prepare chunks for embedding
        chunks_data = []
        for chunk in chunks:
            chunks_data.append({
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "token_count": chunk.token_count,
            })

        # Generate embeddings
        embed_result = await TextEmbedder().embed({
            "chunks": chunks_data,
            "model_id": "text-embedding-3-small",
            "dimensions": 1536,
        })

        embeddings = embed_result.get("embeddings", [])

        # Store embeddings
        await self._store_embeddings(source_id, job.user_id, embeddings, embed_result["model_id"])

        # Update source status
        async with get_db() as session:
            from src.infrastructure.repositories.source_repository import SourceRepository
            source_repo = SourceRepository(session)
            await source_repo.update_status(UUID(source_id), "ready", completed_at=datetime.utcnow())
            await session.commit()

        logger.info("Embedding completed", source_id=source_id, embeddings=len(embeddings))

        return {
            "status": "success",
            "embeddings_generated": len(embeddings),
            "model": embed_result.get("model_id"),
        }

    async def _store_chunks(self, source_id: UUID, user_id: UUID, chunks: List[Dict]) -> None:
        """Store chunks in database."""
        async with get_db() as session:
            for chunk_data in chunks:
                chunk = SourceChunk(
                    source_id=source_id,
                    user_id=user_id,
                    chunk_index=chunk_data["chunk_index"],
                    content=chunk_data["content"],
                    token_count=chunk_data["token_count"],
                    metadata=chunk_data.get("metadata", {}),
                )
                session.add(chunk)
            await session.commit()

    async def _store_embeddings(
        self,
        source_id: UUID,
        user_id: UUID,
        embeddings: List[Dict],
        model_id: str,
    ) -> None:
        """Store embeddings in database."""
        async with get_db() as session:
            from src.infrastructure.database.models import Embedding, SourceChunk
            for emb_data in embeddings:
                # Get chunk by index
                result = await session.execute(
                    select(SourceChunk).where(
                        SourceChunk.source_id == source_id,
                        SourceChunk.chunk_index == emb_data["chunk_index"]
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
                session.add(embedding)

                # Update chunk with embedding_id
                chunk.embedding_id = embedding.id

            await session.commit()


# Job handler for Celery/asyncio
async def process_ingest_job(job_data: dict) -> dict:
    """Entry point for job processing."""
    from src.infrastructure.database.models import Job
    from src.shared import get_db

    job = Job(**job_data)

    async with get_db() as session:
        worker = IngestWorker()
        result = await worker.process_job(job)
        return result


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        # Test extraction
        from src.skills.extract_pdf.extractor import PDFExtractor
        # Test would require actual PDF file
        pass

    asyncio.run(test())