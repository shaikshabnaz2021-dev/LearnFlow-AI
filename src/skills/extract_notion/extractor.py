# LearnFlow AI - Notion Extraction Skill
# Extracts content from Notion pages and databases

import asyncio
import time
from typing import Any

import httpx

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError
from src.skills.extract_notion.models import (
    ExtractNotionInput,
    NotionDatabaseOutput,
    NotionPageOutput,
)

logger = get_logger("extract_notion")


class NotionExtractionError(SkillExecutionError):
    """Notion extraction specific error."""


class NotionExtractor:
    """Notion content extraction using Notion API."""

    def __init__(self):
        self.http_client = None

    def _get_http_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client with Notion API configuration."""
        if self.http_client is None:
            self.http_client = httpx.AsyncClient(
                timeout=httpx.Timeout(60.0, connect=10.0),
                headers={
                    "User-Agent": "LearnFlow/1.0 (+https://learnflow.ai)",
                    "Notion-Version": "2022-06-28",
                },
            )
        return self.http_client

    async def extract(self, input_data: dict) -> dict:
        """Extract content from Notion pages/databases."""
        from src.skills.extract_notion.models import ExtractNotionInput

        input_model = ExtractNotionInput(**input_data)

        logger.info("Starting Notion extraction")

        try:
            if not input_model.page_id and not input_model.database_id:
                raise NotionExtractionError("Either page_id or database_id must be provided")

            pages_output = []
            databases_output = []

            if input_model.page_id:
                pages = await self._extract_pages(input_model)
                pages_output = pages

            if input_model.database_id:
                databases = await self._extract_database(input_model)
                databases_output = databases

            logger.info(
                "Notion extraction completed",
                pages=len(pages_output),
                databases=len(databases_output),
            )

            return {
                "pages": [p.model_dump() for p in pages_output],
                "databases": [d.model_dump() for d in databases_output],
                "metadata": {
                    "extracted_at": time.time(),
                    "total_pages": len(pages_output),
                    "total_databases": len(databases_output),
                },
            }

        except NotionExtractionError:
            raise
        except Exception as e:
            logger.error("Notion extraction failed", error=str(e))
            raise NotionExtractionError(f"Notion extraction failed: {e!s}")

    async def _extract_pages(self, input_model: "ExtractNotionInput") -> list[NotionPageOutput]:
        """Extract pages from Notion."""
        pages = []
        visited = set()
        to_visit = [(input_model.page_id, 0)] if input_model.page_id else []

        while to_visit:
            page_id, depth = to_visit.pop(0)

            if page_id in visited or depth > input_model.max_depth:
                continue
            visited.add(page_id)

            # Fetch page
            page_data = await self._fetch_page(page_id)
            if not page_data:
                continue

            # Extract title
            title = self._extract_title(page_data)

            # Extract content blocks
            blocks = await self._fetch_block_children(page_data["id"])
            content = self._blocks_to_text(blocks)

            # Extract child pages if recursive
            child_pages = self._extract_child_pages(blocks)
            for child in child_pages:
                if input_model.recursive and child not in visited:
                    to_visit.append((child, depth + 1))

            # Chunk content
            chunks = self._chunk_text(content)

            chunks_output = []
            for i, chunk in enumerate(chunks):
                chunks_output.append(
                    {
                        "chunk_index": i,
                        "content": chunk,
                        "token_count": self._estimate_tokens(chunk),
                        "metadata": {"page_id": page_data["id"]},
                    }
                )

            pages.append(
                NotionPageOutput(
                    page_id=page_data["id"],
                    title=title,
                    content=content,
                    chunks=chunks_output,
                    metadata={
                        "url": page_data.get("url"),
                        "created_time": page_data.get("created_time"),
                        "last_edited_time": page_data.get("last_edited_time"),
                    },
                )
            )

        return pages

    async def _extract_database(
        self, input_model: "ExtractNotionInput"
    ) -> list[NotionDatabaseOutput]:
        """Extract database from Notion."""
        # Query database
        database = await self._fetch_database(input_model.database_id)
        if not database:
            return []

        # Query database rows
        rows = await self._query_database(input_model.database_id)

        rows_output = []
        for row in rows:
            row_props = self._extract_properties(row.get("properties", {}))
            rows_output.append(
                {
                    "row_id": row["id"],
                    "properties": row_props,
                }
            )

        title = (
            database.get("title", [{}])[0].get("plain_text", "") if database.get("title") else ""
        )

        return [
            NotionDatabaseOutput(
                database_id=database["id"],
                title=title,
                rows=rows_output,
            )
        ]

    def _extract_title(self, page_data: dict) -> str:
        """Extract title from page properties."""
        props = page_data.get("properties", {})
        for _prop_name, prop_data in props.items():
            if prop_data.get("type") == "title":
                title_array = prop_data.get("title", [])
                return "".join([t.get("plain_text", "") for t in title_array])
        return "Untitled"

    async def _fetch_page(self, page_id: str) -> dict | None:
        """Fetch page from Notion API."""
        client = self._get_http_client()
        try:
            response = await client.get(
                f"https://api.notion.com/v1/pages/{page_id}",
                headers={"Authorization": f"Bearer {self.access_token}"},
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            logger.error("Failed to fetch page", page_id=page_id, error=str(e))
            return None

    async def _fetch_block_children(self, block_id: str) -> list[dict]:
        """Fetch block children from Notion API."""
        self._get_http_client()
        all_blocks = []
        start_cursor = None

        while True:
            params = {"block_id": block_id}
            if start_cursor:
                params["start_cursor"] = start_cursor

            try:
                response = await self.http_client.get(
                    f"https://api.notion.com/v1/blocks/{block_id}/children",
                    headers={"Authorization": f"Bearer {self.access_token}"},
                    params=params,
                )
                response.raise_for_status()
                data = response.json()
                all_blocks.extend(data.get("results", []))

                if not data.get("has_more"):
                    break
                start_cursor = data.get("next_cursor")
            except Exception as e:
                logger.error("Failed to fetch block children", block_id=block_id, error=str(e))
                break

        return all_blocks

    def _blocks_to_text(self, blocks: list[dict]) -> str:
        """Convert Notion blocks to plain text."""
        text_parts = []
        for block in blocks:
            block_type = block.get("type")
            if not block_type:
                continue

            data = block.get(block_type, {})

            if block_type == "paragraph":
                text = self._rich_text_to_text(data.get("rich_text", []))
                if text:
                    text_parts.append(text)
            elif block_type in ["heading_1", "heading_2", "heading_3"]:
                text = self._rich_text_to_text(data.get("rich_text", []))
                if text:
                    prefix = "#" * int(block_type[-1]) + " "
                    text_parts.append(prefix + text)
            elif block_type == "bulleted_list_item":
                text = self._rich_text_to_text(data.get("rich_text", []))
                if text:
                    text_parts.append(f"• {text}")
            elif block_type == "numbered_list_item":
                text = self._rich_text_to_text(data.get("rich_text", []))
                if text:
                    text_parts.append(f"1. {text}")
            elif block_type == "to_do":
                text = self._rich_text_to_text(data.get("rich_text", []))
                checked = data.get("checked", False)
                prefix = "[x] " if checked else "[ ] "
                if text:
                    text_parts.append(prefix + text)
            elif block_type == "code":
                text = self._rich_text_to_text(data.get("rich_text", []))
                if text:
                    text_parts.append(f"```\n{text}\n```")
            elif block_type == "quote":
                text = self._rich_text_to_text(data.get("rich_text", []))
                if text:
                    text_parts.append(f"> {text}")
            elif block_type == "callout":
                text = self._rich_text_to_text(data.get("rich_text", []))
                if text:
                    text_parts.append(f"💡 {text}")
            elif block_type == "divider":
                text_parts.append("---")

        return "\n\n".join(text_parts)

    def _rich_text_to_text(self, rich_text: list[dict]) -> str:
        """Convert Notion rich text array to plain text."""
        return "".join([t.get("plain_text", "") for t in rich_text])

    def _extract_child_pages(self, blocks: list[dict]) -> list[str]:
        """Extract child page IDs from blocks."""
        child_pages = []
        for block in blocks:
            if block.get("type") == "child_page":
                child_pages.append(block["id"])
        return child_pages

    def _extract_properties(self, properties: dict) -> dict[str, Any]:
        """Extract database properties to simple values."""
        result = {}
        for prop_name, prop_data in properties.items():
            prop_type = prop_data.get("type")
            if prop_type == "title":
                result[prop_name] = self._rich_text_to_text(prop_data.get("title", []))
            elif prop_type == "rich_text":
                result[prop_name] = self._rich_text_to_text(prop_data.get("rich_text", []))
            elif prop_type == "number":
                result[prop_name] = prop_data.get("number")
            elif prop_type == "select":
                select = prop_data.get("select")
                result[prop_name] = select.get("name") if select else None
            elif prop_type == "multi_select":
                result[prop_name] = [s.get("name") for s in prop_data.get("multi_select", [])]
            elif prop_type == "date":
                date_obj = prop_data.get("date")
                result[prop_name] = date_obj.get("start") if date_obj else None
            elif prop_type == "checkbox":
                result[prop_name] = prop_data.get("checkbox", False)
            elif prop_type == "url":
                result[prop_name] = prop_data.get("url")
            elif prop_type == "email":
                result[prop_name] = prop_data.get("email")
            elif prop_type == "phone_number":
                result[prop_name] = prop_data.get("phone_number")
            elif prop_type == "formula":
                formula = prop_data.get("formula")
                result[prop_name] = formula.get("string") if formula else None
            elif prop_type == "relation":
                result[prop_name] = [r.get("id") for r in prop_data.get("relation", [])]
            elif prop_type == "rollup":
                rollup = prop_data.get("rollup")
                result[prop_name] = (
                    rollup.get("array", [{}])[0].get("plain_text") if rollup else None
                )
            else:
                result[prop_name] = str(prop_data)
        return result

    async def _fetch_database(self, database_id: str) -> dict | None:
        """Fetch database metadata."""
        client = self._get_http_client()
        try:
            response = await client.get(
                f"https://api.notion.com/v1/databases/{database_id}",
                headers={"Authorization": f"Bearer {self.access_token}"},
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            logger.error("Failed to fetch database", database_id=database_id, error=str(e))
            return None

    async def _query_database(self, database_id: str) -> list[dict]:
        """Query database for all rows."""
        client = self._get_http_client()
        all_rows = []
        start_cursor = None

        while True:
            payload = {"page_size": 100}
            if start_cursor:
                payload["start_cursor"] = start_cursor

            try:
                response = await client.post(
                    f"https://api.notion.com/v1/databases/{database_id}/query",
                    headers={"Authorization": f"Bearer {self.access_token}"},
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                all_rows.extend(data.get("results", []))

                if not data.get("has_more"):
                    break
                start_cursor = data.get("next_cursor")
            except Exception as e:
                logger.error("Failed to query database", database_id=database_id, error=str(e))
                break

        return all_rows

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
        int(50 / 1.3)  # ~38 words minimum

        chunks = []
        start = 0

        while start < len(words):
            end = min(start + target_words, len(words))
            chunk_words = words[start:end]
            chunk_text = " ".join(chunk_words)

            # Skip chunks that are too small (unless it's the last chunk)
            chunk_word_count = len(chunk_words)
            if chunk_word_count < int(50 / 1.3) and end < len(words):
                # Extend chunk if possible
                extended_end = min(start + int(50 / 1.3), len(words))
                chunk_words = words[start:extended_end]
                chunk_text = " ".join(chunk_words)
            else:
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
    extractor = NotionExtractor()
    try:
        return await extractor.extract(input_data)
    except Exception:
        raise


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        print("Notion Extractor - Ready for integration")
        print("Requires: page_id or database_id, access_token with notion:read scope")

    asyncio.run(test())
