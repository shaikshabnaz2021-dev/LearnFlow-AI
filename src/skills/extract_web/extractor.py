# LearnFlow AI - Web Extraction Skill
# Extracts article content from web URLs using trafilatura

import asyncio
import time
from urllib.parse import urlparse

import httpx

try:
    import trafilatura
    from trafilatura.settings import use_config
except ImportError:  # pragma: no cover - exercised only when optional dep absent
    trafilatura = None  # type: ignore[assignment]
    use_config = None  # type: ignore[assignment]

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError
from src.skills.extract_web.models import ExtractWebInput

logger = get_logger("extract_web")


class WebExtractionError(SkillExecutionError):
    """Web extraction specific error."""


class WebExtractor:
    """Web article extraction using trafilatura."""

    def __init__(self):
        if trafilatura is None or use_config is None:
            raise ImportError(
                "trafilatura is required for web extraction; "
                "install with `pip install trafilatura` (phase2 extra)"
            )
        # Configure trafilatura
        self.config = use_config()
        self.config.set("DEFAULT", "EXTRACTION_TIMEOUT", "30")
        self.http_client = None

    def _get_http_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self.http_client is None:
            self.http_client = httpx.AsyncClient(
                timeout=httpx.Timeout(30.0, connect=10.0),
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; LearnFlow/1.0; +https://learnflow.ai/bot)"
                },
                follow_redirects=True,
            )
        return self.http_client

    async def extract(self, input_data: dict) -> dict:
        """Extract article content from web URL."""
        input_model = ExtractWebInput(**input_data)

        logger.info("Starting web extraction", url=str(input_model.url))

        try:
            # Validate URL
            url = str(input_model.url)
            if not self._is_valid_url(url):
                raise WebExtractionError("Invalid URL format")

            # Fetch content with retries
            html_content = await self._fetch_with_retry(
                url,
                timeout=input_model.timeout_seconds,
                max_retries=input_model.max_retries,
            )

            if not html_content:
                raise WebExtractionError("Failed to fetch content")

            # Extract with trafilatura
            extracted = trafilatura.extract(
                html_content,
                include_comments=False,
                include_tables=True,
                include_images=input_data.get("include_images", False),
                include_links=input_data.get("include_links", False),
                output_format="json",
                with_metadata=True,
                date_extraction_params={"extensive_search": True},
            )

            if not extracted:
                raise WebExtractionError("Failed to extract content from HTML")

            # Parse JSON output from trafilatura
            import json

            extracted_data = json.loads(extracted)

            # Extract chunks for embedding
            content = extracted_data.get("text", "")
            chunks = self._chunk_text(
                text=content,
                target_tokens=500,
                overlap_ratio=0.15,
            )

            # Build metadata
            metadata = {
                "url": url,
                "hostname": urlparse(url).hostname,
                "extracted_at": time.time(),
                "word_count": len(content.split()),
                "reading_time_minutes": max(1, len(content.split()) // 200),
            }

            # Add optional metadata from trafilatura
            for key in ["author", "date", "description", "categories", "tags"]:
                if extracted_data.get(key):
                    metadata[key] = extracted_data[key]

            # Build chunks with metadata
            chunks_output = []
            for i, chunk in enumerate(chunks):
                chunks_output.append(
                    {
                        "chunk_index": i,
                        "content": chunk,
                        "token_count": self._estimate_tokens(chunk),
                        "metadata": {"source_url": url},
                    }
                )

            logger.info(
                "Web extraction completed",
                url=url,
                title=extracted_data.get("title"),
                chunks=len(chunks_output),
                word_count=metadata["word_count"],
            )

            return {
                "title": extracted_data.get("title", ""),
                "author": extracted_data.get("author"),
                "date_published": extracted_data.get("date"),
                "content": content,
                "chunks": chunks_output,
                "metadata": metadata,
                "extraction_method": "trafilatura",
            }

        except WebExtractionError:
            raise
        except Exception as e:
            logger.error("Web extraction failed", url=str(input_data.get("url")), error=str(e))
            raise WebExtractionError(f"Web extraction failed: {e!s}")

    def _is_valid_url(self, url: str) -> bool:
        """Validate URL format."""
        try:
            result = urlparse(url)
            return all([result.scheme in ("http", "https"), result.netloc])
        except Exception:
            return False

    async def _fetch_with_retry(
        self,
        url: str,
        timeout: int = 30,
        max_retries: int = 2,
    ) -> str | None:
        """Fetch HTML content with retry logic."""
        if self.http_client is None:
            self.http_client = httpx.AsyncClient(
                timeout=httpx.Timeout(timeout, connect=10.0),
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; LearnFlow/1.0; +https://learnflow.ai/bot)",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                    "Accept-Encoding": "gzip, deflate, br",
                    "Connection": "keep-alive",
                },
                follow_redirects=True,
                max_redirects=5,
            )

        last_error = None
        for attempt in range(max_retries + 1):
            try:
                response = await self.http_client.get(url)
                response.raise_for_status()

                # Check content type
                content_type = response.headers.get("content-type", "")
                if "text/html" not in content_type and "application/xhtml" not in content_type:
                    logger.warning("Non-HTML content type", url=url, content_type=content_type)

                return response.text

            except httpx.HTTPStatusError as e:
                last_error = e
                if e.response.status_code == 404:
                    raise WebExtractionError(f"Page not found: {url}")
                if e.response.status_code == 403:
                    raise WebExtractionError(f"Access forbidden: {url}")
                if e.response.status_code == 429:
                    # Rate limited - wait and retry
                    if attempt < max_retries:
                        await asyncio.sleep(2**attempt)
                        continue
                    raise WebExtractionError(f"Rate limited: {url}")
                if e.response.status_code >= 500:
                    # Server error - retry
                    if attempt < max_retries:
                        await asyncio.sleep(2**attempt)
                        continue
                    raise WebExtractionError(f"Server error: {e.response.status_code}")
                raise WebExtractionError(f"HTTP error: {e.response.status_code}")

            except httpx.TimeoutException as e:
                last_error = e
                if attempt < max_retries:
                    await asyncio.sleep(2**attempt)
                    continue
                raise WebExtractionError(f"Timeout fetching {url}")

            except httpx.RequestError as e:
                last_error = e
                if attempt < max_retries:
                    await asyncio.sleep(2**attempt)
                    continue
                raise WebExtractionError(f"Request failed: {e!s}")

        raise WebExtractionError(f"Failed after {max_retries + 1} attempts: {last_error}")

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
        min_words = 50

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

    async def close(self):
        """Close HTTP client."""
        if self.http_client:
            await self.http_client.aclose()
            self.http_client = None


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    extractor = WebExtractor()
    try:
        result = await extractor.extract(input_data)
        await extractor.close()
        return result
    except Exception:
        await extractor.close()
        raise


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        test_input = {
            "url": "https://blog.langchain.dev/agentic-rag-with-langgraph/",
            "include_images": False,
            "include_links": False,
            "timeout_seconds": 30,
            "max_retries": 2,
        }
        try:
            result = await execute(test_input)
            print(f"Title: {result['title']}")
            print(f"Author: {result['author']}")
            print(f"Date: {result['date_published']}")
            print(f"Word count: {result['metadata']['word_count']}")
            print(f"Chunks: {len(result['chunks'])}")
            print(f"First chunk: {result['chunks'][0]['content'][:100]}...")
        except Exception as e:
            print(f"Error: {e}")

    asyncio.run(test())
