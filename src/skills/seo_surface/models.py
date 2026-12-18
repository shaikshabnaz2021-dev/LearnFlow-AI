# LearnFlow AI - SEO Surface Skill Models
# Pydantic models for SEO-optimized public content surface

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ResourceType(str, Enum):
    NOTE = "note"
    CARD = "card"
    PLAN = "plan"
    PROFILE = "profile"
    CONCEPT = "concept"


class SEOAction(str, Enum):
    GENERATE_META = "generate_meta"
    GENERATE_SITEMAP = "generate_sitemap"
    GENERATE_ROBOTS = "generate_robots"
    GENERATE_STRUCTURED_DATA = "generate_structured_data"


class SEOSurfaceInput(BaseModel):
    """Input for SEO surface skill."""

    action: str = Field(
        ..., pattern="^(generate_meta|generate_sitemap|generate_robots|generate_structured_data)$"
    )
    resource_type: str | None = Field(None, pattern="^(note|card|plan|profile|concept)$")
    resource_id: str | None = Field(None, description="Resource ID for metadata generation")
    user_id: str | None = Field(None, description="User ID for profile/share pages")
    include_schema: bool = Field(True, description="Include Schema.org structured data")
    include_og: bool = Field(True, description="Include Open Graph tags")
    include_twitter: bool = Field(True, description="Include Twitter Card tags")

    model_config = ConfigDict(extra="forbid")


class MetaTag(BaseModel):
    """HTML meta tag."""

    name: str | None = Field(None, description="Meta name attribute")
    content: str = Field(..., description="Meta content attribute")
    property: str | None = Field(None, description="Meta property attribute (for OG)")

    model_config = ConfigDict(extra="forbid")


class StructuredData(BaseModel):
    """Schema.org structured data (JSON-LD)."""

    context: str = "https://schema.org"
    type: str
    properties: dict[str, Any] = {}

    model_config = ConfigDict(extra="forbid")


class SitemapEntry(BaseModel):
    """Sitemap entry."""

    url: str = Field(..., description="Absolute URL")
    lastmod: datetime | None = Field(None, description="Last modification date")
    changefreq: str | None = Field(
        None, pattern="^(always|hourly|daily|weekly|monthly|yearly|never)$"
    )
    priority: float | None = Field(None, ge=0.0, le=1.0, description="Priority 0.0-1.0")

    model_config = ConfigDict(extra="forbid")


class MetaTagOutput(BaseModel):
    """HTML meta tags output."""

    meta_tags: list[MetaTag] = Field(default_factory=list, description="HTML meta tags")
    structured_data: StructuredData | None = Field(
        None, description="Schema.org structured data (JSON-LD)"
    )
    canonical_url: str | None = Field(None, description="Canonical URL")
    sitemap_entries: list[SitemapEntry] | None = None
    robots_txt: str | None = None
    rss_feed: str | None = None

    model_config = ConfigDict(extra="forbid")


class SEOSurfaceInput(BaseModel):
    """Input for SEO surface skill."""

    action: str = Field(
        ..., pattern="^(generate_meta|generate_sitemap|generate_robots|generate_structured_data)$"
    )
    resource_type: str | None = Field(None, pattern="^(note|card|plan|profile|concept)$")
    resource_id: str | None = Field(None, description="Resource ID for metadata generation")
    user_id: str | None = Field(None, description="User ID for profile/share pages")
    include_schema: bool = Field(True, description="Include Schema.org structured data")
    include_og: bool = Field(True, description="Include Open Graph tags")
    include_twitter: bool = Field(True, description="Include Twitter Card tags")

    model_config = ConfigDict(extra="forbid")


class SEOSurfaceOutput(BaseModel):
    """Output from SEO surface skill."""

    meta_tags: list[MetaTag] = Field(default_factory=list, description="HTML meta tags")
    structured_data: dict[str, Any] | None = Field(
        None, description="Schema.org structured data (JSON-LD)"
    )
    canonical_url: str | None = Field(None, description="Canonical URL for the resource")
    sitemap_entries: list[SitemapEntry] | None = None
    robots_txt: str | None = None
    rss_feed: str | None = None

    model_config = ConfigDict(extra="forbid")
