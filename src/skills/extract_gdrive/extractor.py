# LearnFlow AI - Google Drive Extraction Skill
# Extracts content from Google Drive files (Docs, Sheets, Slides, PDFs)

import asyncio

import httpx
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError
from src.skills.extract_gdrive.models import ExtractGDriveInput

logger = get_logger("extract_gdrive")


class GDriveExtractionError(SkillExecutionError):
    """Google Drive extraction specific error."""


class GDriveExtractor:
    """Google Drive content extraction using Google Drive API."""

    # MIME type mappings for Google Workspace files
    GOOGLE_MIME_TYPES = {
        "application/vnd.google-apps.document": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.google-apps.spreadsheet": "text/csv",
        "application/vnd.google-apps.presentation": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/vnd.google-apps.drawing": "application/pdf",
        "application/vnd.google-apps.script": "text/plain",
        "application/vnd.google-apps.form": "application/pdf",
        "application/vnd.google-apps.site": "text/html",
        "application/vnd.google-apps.folder": "application/x-directory",
    }

    # Export formats for Google Workspace types
    EXPORT_FORMATS = {
        "application/vnd.google-apps.document": ["pdf", "docx", "txt", "html", "rtf", "odt", "zip"],
        "application/vnd.google-apps.spreadsheet": ["xlsx", "csv", "tsv", "ods", "pdf", "html"],
        "application/vnd.google-apps.presentation": ["pdf", "pptx", "odp", "txt"],
        "application/vnd.google-apps.drawing": ["png", "jpg", "svg", "pdf"],
    }

    def __init__(self):
        self.http_client = None

    def _get_http_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client with OAuth credentials."""
        if self.http_client is None:
            self.http_client = httpx.AsyncClient(
                timeout=httpx.Timeout(60.0, connect=10.0),
                headers={"User-Agent": "LearnFlow/1.0 (+https://learnflow.ai)"},
            )
        return self.http_client

    async def extract(self, input_data: dict) -> dict:
        """Extract content from Google Drive file."""
        input_model = ExtractGDriveInput(**input_data)

        logger.info("Starting Google Drive extraction", file_id=input_model.file_id)

        try:
            # Create credentials from access token
            credentials = Credentials(token=input_model.access_token)

            # Build Drive service
            service = build("drive", "v3", credentials=credentials, cache_discovery=False)

            # Get file metadata
            file_metadata = await self._get_file_metadata(service, input_model.file_id)

            # Determine export format
            mime_type = file_metadata.get("mimeType", "")
            export_format = input_model.export_format

            if mime_type in self.GOOGLE_MIME_TYPES:
                # Google Workspace file - needs export
                self.GOOGLE_MIME_TYPES.get(mime_type, "application/pdf")
                export_format = self._resolve_export_format(mime_type, input_model.export_format)

                # Export file content
                content_bytes = await self._export_file(service, input_model.file_id, export_format)

                # Convert to text based on format
                if export_format == "pdf":
                    content = await self._extract_pdf_text(content_bytes)
                elif export_format in ["docx", "txt", "html"] or export_format in ["csv", "tsv"]:
                    content = content_bytes.decode("utf-8", errors="ignore")
                else:
                    content = content_bytes.decode("utf-8", errors="ignore")

            else:
                # Regular file - download directly
                content_bytes = await self._download_file(service, input_model.file_id)
                content = content_bytes.decode("utf-8", errors="ignore")

            if not content or not content.strip():
                raise GDriveExtractionError("No content extracted from file")

            # Chunk the content
            chunks = self._chunk_text(
                text=content,
                target_tokens=500,
                overlap_ratio=0.15,
            )

            # Build chunks output
            chunks_output = []
            for i, chunk in enumerate(chunks):
                chunks_output.append(
                    {
                        "chunk_index": i,
                        "content": chunk,
                        "token_count": self._estimate_tokens(chunk),
                        "metadata": {"source_file_id": input_model.file_id, "mime_type": mime_type},
                    }
                )

            # Prepare metadata

            logger.info(
                "Google Drive extraction completed",
                file_id=input_model.file_id,
                title=file_metadata.get("name"),
                mime_type=mime_type,
                chunks=len(chunks_output),
                word_count=len(content.split()),
            )

            return {
                "title": file_metadata.get("name", ""),
                "mime_type": mime_type,
                "content": content,
                "chunks": chunks_output,
                "file_size": file_metadata.get("size", 0),
                "export_format": export_format,
                "modified_time": file_metadata.get("modifiedTime"),
            }

        except GDriveExtractionError:
            raise
        except Exception as e:
            logger.error(
                "Google Drive extraction failed", file_id=input_model.file_id, error=str(e)
            )
            raise GDriveExtractionError(f"Google Drive extraction failed: {e!s}")

    def _resolve_export_format(self, mime_type: str, requested_format: str) -> str:
        """Resolve the best export format for a Google Workspace file type."""
        available = self.EXPORT_FORMATS.get(mime_type, ["pdf"])

        if requested_format in available:
            return requested_format
        if "pdf" in available:
            return "pdf"
        if available:
            return available[0]
        return "pdf"

    async def _get_file_metadata(self, service, file_id: str) -> dict:
        """Get file metadata from Google Drive."""
        try:
            return (
                service.files()
                .get(
                    fileId=file_id,
                    fields="id,name,mimeType,size,modifiedTime,parents,description",
                    supportsAllDrives=True,
                )
                .execute()
            )
        except Exception as e:
            logger.error("Failed to get file metadata", file_id=file_id, error=str(e))
            raise GDriveExtractionError(f"Failed to get file metadata: {e!s}")

    async def _export_file(self, service, file_id: str, export_format: str) -> bytes:
        """Export Google Workspace file in specified format."""
        try:
            # Map format to MIME type
            format_mime_map = {
                "pdf": "application/pdf",
                "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "csv": "text/csv",
                "txt": "text/plain",
                "html": "text/html",
                "odt": "application/vnd.oasis.opendocument.text",
                "ods": "application/vnd.oasis.opendocument.spreadsheet",
                "odp": "application/vnd.oasis.opendocument.presentation",
                "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                "rtf": "application/rtf",
                "zip": "application/zip",
                "png": "image/png",
                "jpg": "image/jpeg",
                "svg": "image/svg+xml",
            }

            mime_type = format_mime_map.get(export_format, "application/pdf")

            request = service.files().export_media(fileId=file_id, mimeType=mime_type)

            # Download in chunks
            request.execute()
            # Actually, the export_media returns bytes directly
            return request.execute()

        except Exception as e:
            logger.error(
                "Failed to export file", file_id=file_id, format=export_format, error=str(e)
            )
            raise GDriveExtractionError(f"Failed to export file: {e!s}")

    async def _download_file(self, service, file_id: str) -> bytes:
        """Download regular (non-Google Workspace) file."""
        try:
            request = service.files().get_media(fileId=file_id)
            return request.execute()
        except Exception as e:
            logger.error("Failed to download file", file_id=file_id, error=str(e))
            raise GDriveExtractionError(f"Failed to download file: {e!s}")

    def _chunk_text(
        self,
        text: str,
        target_tokens: int = 500,
        overlap_ratio: float = 0.15,
    ) -> list[str]:
        """Split text into chunks with overlap."""
        if not text or not text.strip():
            return []

        words = text.split()
        if not words:
            return []

        words_per_token = 1.3  # rough approximation
        target_words = int(target_tokens / words_per_token)
        overlap_words = int(target_words * 0.15)
        min_words = int(50 / 1.3)  # ~38 words minimum

        chunks = []
        start = 0

        while start < len(words):
            end = min(start + target_words, len(words))
            chunk_words = words[start:end]
            chunk_text = " ".join(chunk_words)

            # Skip chunks that are too small (unless it's the last chunk)
            chunk_word_count = len(chunk_words)
            if chunk_word_count < min_words and end < len(words):
                # Extend chunk if possible
                extended_end = min(start + min_words, len(words))
                chunk_words = words[start:extended_end]
                chunk_text = " ".join(chunk_words)
                end = extended_end

            chunk_text = " ".join(chunk_words)
            chunks.append(chunk_text)

            # Move start with overlap
            if end >= len(words):
                break

            start = end - overlap_words
            start = max(start, 0)

        return chunks

    def _estimate_tokens(self, text: str) -> int:
        """Estimate token count (rough approximation: words * 1.3)."""
        return int(len(text.split()) * 1.3)


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    extractor = GDriveExtractor()
    try:
        return await extractor.extract(input_data)
    except Exception:
        raise


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        # This would require valid OAuth token and file ID
        print("Google Drive Extractor - Ready for integration")
        print("Requires: file_id, access_token with drive.readonly scope")

    asyncio.run(test())
