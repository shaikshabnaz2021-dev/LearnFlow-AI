# LearnFlow AI - PDF Extraction Skill
# Extracts text from PDF files using pypdf/pdfplumber

import io
from pathlib import Path

import pdfplumber
import pypdf

from src.infrastructure.storage.s3_client import get_s3_client
from src.shared import get_logger
from src.shared.exceptions import DomainValidationError, SkillExecutionError
from src.skills.extract_pdf.models import ExtractPDFInput, ExtractPDFOutput

logger = get_logger("extract_pdf")


class PDFExtractionError(SkillExecutionError):
    """PDF extraction specific error."""


class PDFExtractor:
    """PDF text extraction with page-level chunking."""

    def __init__(self):
        self.s3_client = get_s3_client()

    async def extract(self, input_data: ExtractPDFInput) -> ExtractPDFOutput:
        """Extract text from PDF file.
        Supports local files, S3 files, and file-like objects.
        """
        logger.info("Starting PDF extraction", file_path=input_data.file_path)

        try:
            # Get file content
            file_content = await self._get_file_content(input_data)

            # Extract text using pdfplumber (better for layout preservation)
            chunks = await self._extract_with_pdfplumber(
                file_content,
                max_pages=input_data.max_pages,
            )

            if not chunks:
                # Fallback to pypdf
                logger.warning("pdfplumber extracted no chunks, trying pypdf")
                chunks = await self._extract_with_pypdf(
                    file_content,
                    max_pages=input_data.max_pages,
                )

            total_pages = max((c.get("page_number", 0) for c in chunks), default=0)
            total_chunks = len(chunks)

            logger.info(
                "PDF extraction completed",
                total_pages=total_pages,
                total_chunks=total_chunks,
            )

            return ExtractPDFOutput(
                chunks=chunks,
                total_pages=total_pages,
                total_chunks=total_chunks,
                extraction_method="pdfplumber"
                if chunks and chunks[0].get("metadata", {}).get("extractor") == "pdfplumber"
                else "pypdf",
            )

        except Exception as e:
            logger.error("PDF extraction failed", error=str(e))
            raise PDFExtractionError(f"PDF extraction failed: {e!s}")

    async def _get_file_content(self, input_data: ExtractPDFInput) -> bytes:
        """Get file content from local path or S3."""
        # If S3 bucket and key provided, download from S3
        if input_data.s3_bucket and input_data.s3_key:
            s3_client = get_s3_client()
            return await s3_client.download_file(
                bucket=input_data.s3_bucket,
                key=input_data.s3_key,
            )

        # Otherwise treat file_path as local path
        try:
            with Path(input_data.file_path).open("rb") as f:
                return f.read()
        except FileNotFoundError:
            raise DomainValidationError(
                code="FILE_NOT_FOUND",
                message=f"File not found: {input_data.file_path}",
                field="file_path",
            )

    async def _extract_with_pdfplumber(
        self,
        file_content: bytes,
        max_pages: int = 0,
    ) -> list[dict]:
        """Extract text using pdfplumber (better layout preservation)."""
        chunks = []
        chunk_index = 0

        try:
            pdf_stream = io.BytesIO(file_content)
            with pdfplumber.open(pdf_stream) as pdf:
                total_pages = len(pdf.pages)
                pages_to_process = total_pages if max_pages == 0 else min(max_pages, total_pages)

                for page_num in range(pages_to_process):
                    page = pdf.pages[page_num]
                    text = page.extract_text()

                    if not text or not text.strip():
                        continue

                    # Split page text into chunks (~400-800 tokens with 15% overlap)
                    page_chunks = self._chunk_text(
                        text=text,
                        page_number=page_num + 1,
                    )

                    for chunk_text in page_chunks:
                        chunks.append(
                            {
                                "chunk_index": chunk_index,
                                "content": chunk_text,
                                "token_count": self._estimate_tokens(chunk_text),
                                "page_number": page_num + 1,
                                "metadata": {"extractor": "pdfplumber"},
                            }
                        )
                        chunk_index += 1

        except Exception as e:
            logger.warning("pdfplumber extraction failed", error=str(e))
            raise

        return chunks

    async def _extract_with_pypdf(self, file_content: bytes, max_pages: int = 0) -> list[dict]:
        """Fallback extraction using pypdf."""
        chunks = []
        chunk_index = 0

        try:
            pdf_stream = io.BytesIO(file_content)
            reader = pypdf.PdfReader(pdf_stream)
            total_pages = len(reader.pages)
            pages_to_process = total_pages if max_pages == 0 else min(max_pages, total_pages)

            for page_num in range(pages_to_process):
                page = reader.pages[page_num]
                text = page.extract_text()

                if not text or not text.strip():
                    continue

                page_chunks = self._chunk_text(text=text, page_number=page_num + 1)

                for chunk_text in page_chunks:
                    chunks.append(
                        {
                            "chunk_index": chunk_index,
                            "content": chunk_text,
                            "token_count": self._estimate_tokens(chunk_text),
                            "page_number": page_num + 1,
                            "metadata": {"extractor": "pypdf"},
                        }
                    )
                    chunk_index += 1

        except Exception as e:
            logger.error("pypdf extraction failed", error=str(e))
            raise

        return chunks

    def _chunk_text(
        self,
        text: str,
        page_number: int,
        target_tokens: int = 500,
        overlap_ratio: float = 0.15,
    ) -> list[str]:
        """Split text into chunks with target token count and overlap.
        Target: 400-800 tokens, 15% overlap.
        """
        # Simple word-based chunking (approximate tokens ~ words * 1.3)
        words = text.split()
        if not words:
            return []

        target_words = int(target_tokens / 1.3)
        overlap_words = int(target_words * 0.15)

        chunks = []
        start = 0

        while start < len(words):
            end = min(start + target_words, len(words))
            chunk_words = words[start:end]
            chunk_text = " ".join(chunk_words)

            if chunk_text.strip():
                chunks.append(chunk_text)

            if end >= len(words):
                break

            # Move start with overlap
            start = end - overlap_words
            start = max(start, 0)

        return chunks

    def _estimate_tokens(self, text: str) -> int:
        """Estimate token count (rough approximation: words * 1.3)."""
        return int(len(text.split()) * 1.3)


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    ExtractPDFInput(**input_data)
    extractor = PDFExtractor()
    result = await extractor.extract(input_data)
    return result.model_dump()
