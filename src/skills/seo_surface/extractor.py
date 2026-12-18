# LearnFlow AI - SEO Surface Skill
# SEO-optimized public content surface for sharing notes, cards, and plans

import asyncio
from datetime import datetime

from src.shared import get_logger, get_settings

logger = get_logger("seo_surface")


class SEOError(Exception):
    """SEO surface specific error."""


class SEOSurface:
    """SEO-optimized public content surface for sharing."""

    def __init__(self):
        self.settings = get_settings()
        self.base_url = self.settings.FRONTEND_URL or "https://learnflow.ai"

    def _get_base_url(self) -> str:
        """Get base URL for canonical URLs."""
        return self.base_url.rstrip("/")

    async def generate_meta(self, input_data: dict) -> dict:
        """Generate meta tags for a resource."""
        from src.skills.seo_surface.models import (
            MetaTagOutput,
            SEOSurfaceInput,
        )

        input_model = SEOSurfaceInput(**input_data)

        resource_type = input_data.get("resource_type")
        resource_id = input_data.get("resource_id")
        user_id = input_data.get("user_id")
        include_schema = input_data.get("include_schema", True)
        include_og = input_data.get("include_og", True)
        include_twitter = input_data.get("include_twitter", True)

        meta_tags = []
        structured_data = None
        canonical_url = None

        if input_data.get("resource_type") == "note":
            meta_tags, structured_data, canonical_url = await self._generate_note_meta(input_data)
        elif input_data.get("resource_type") == "card":
            meta_tags, structured_data, canonical_url = await self._generate_card_meta(input_data)
        elif input_data.get("resource_type") == "plan":
            meta_tags, structured_data, canonical_url = await self._generate_plan_meta(input_data)
        elif input_data.get("resource_type") == "profile":
            meta_tags, structured_data, canonical_url = await self._generate_profile_meta(
                input_data
            )
        elif input_data.get("resource_type") == "concept":
            meta_tags, structured_data, canonical_url = await self._generate_concept_meta(
                input_data
            )
        elif input_data.get("resource_type") == "profile":
            meta_tags, structured_data, canonical_url = await self._generate_profile_meta(
                input_data
            )
        else:
            # Generic page meta
            meta_tags, structured_data, canonical_url = await self._generate_generic_meta(
                input_data
            )

        return MetaTagOutput(
            meta_tags=meta_tags,
            structured_data=structured_data,
            canonical_url=canonical_url,
            sitemap_entries=None,
            robots_txt=None,
            rss_feed=None,
        ).model_dump(exclude_none=True)

    async def _generate_note_meta(self, input_data: dict) -> tuple:
        """Generate meta tags for a note."""
        resource_id = input_data.get("resource_id")
        base_url = self._get_base_url()
        canonical_url = f"{self._get_base_url()}/n/{resource_id}"

        # In production, would fetch note from database
        title = "Sample Note Title"
        description = "AI-generated notes from your learning sources"
        image_url = "https://learnflow.ai/og-note.png"

        meta_tags = [
            {"name": "description", "content": description},
            {"name": "keywords", "content": "learning, notes, AI, education"},
            {"name": "author", "content": "LearnFlow AI"},
        ]

        if True:  # include_og
            meta_tags.extend(
                [
                    {"property": "og:type", "content": "article"},
                    {"property": "og:title", "content": "LearnFlow Note"},
                    {"property": "og:description", "content": description},
                    {"property": "og:url", "content": canonical_url},
                    {"property": "og:image", "content": image_url},
                    {"property": "og:site_name", "content": "LearnFlow AI"},
                    {
                        "property": "article:published_time",
                        "content": datetime.utcnow().isoformat(),
                    },
                    {"property": "article:author", "content": "LearnFlow AI"},
                ]
            )

        if True:  # include_twitter
            meta_tags.extend(
                [
                    {"name": "twitter:card", "content": "summary_large_image"},
                    {"name": "twitter:title", "content": "LearnFlow Note"},
                    {"name": "twitter:description", "content": description},
                    {"name": "twitter:image", "content": image_url},
                ]
            )

        structured_data = {
            "@context": "https://schema.org",
            "@type": "LearningResource",
            "name": "LearnFlow Note",
            "description": description,
            "url": canonical_url,
            "image": image_url,
            "author": {"@type": "Organization", "name": "LearnFlow AI"},
            "educationalLevel": "HigherEducation",
            "teaches": "Various topics",
            "educationalAlignment": {
                "@type": "AlignmentObject",
                "educationalFramework": "LearnFlow Taxonomy",
            },
        }

        return (
            [
                (
                    {"name": m["name"], "content": m["content"]}
                    if "name" in m
                    else {"property": m["property"], "content": m["content"]}
                )
                for m in meta_tags
            ],
            structured_data,
            canonical_url,
        )

    async def _generate_card_meta(self, input_data: dict) -> tuple:
        """Generate meta tags for a memory card."""
        resource_id = input_data.get("resource_id")
        canonical_url = f"{self._get_base_url()}/c/{resource_id}"

        title = "Memory Card"
        description = "Test your knowledge with this memory card"
        image_url = "https://learnflow.ai/og-card.png"

        meta_tags = [
            {"name": "description", "content": description},
            {"name": "keywords", "content": "memory, flashcard, spaced repetition, learning"},
        ]

        meta_tags.extend(
            [
                {"property": "og:type", "content": "website"},
                {"property": "og:title", "content": "LearnFlow Memory Card"},
                {"property": "og:description", "content": description},
                {"property": "og:url", "content": f"{self._get_base_url()}/c/{resource_id}"},
                {"property": "og:image", "content": "https://learnflow.ai/og-card.png"},
            ]
        )

        structured_data = {
            "@context": "https://schema.org",
            "@type": "LearningResource",
            "name": "LearnFlow Memory Card",
            "description": "Test your knowledge with spaced repetition",
            "url": f"{self._get_base_url()}/c/{resource_id}",
        }

        return (
            [
                {"name": m["name"], "content": m["content"]}
                if "name" in m
                else {"property": m["property"], "content": m["content"]}
                for m in meta_tags
            ],
            structured_data,
            f"{self._get_base_url()}/c/{resource_id}",
        )

    async def _generate_plan_meta(self, input_data: dict) -> tuple:
        """Generate meta tags for a study plan."""
        resource_id = input_data.get("resource_id")
        canonical_url = f"{self._get_base_url()}/plan/{resource_id}"

        title = "Study Plan"
        description = "Your personalized study plan with spaced repetition"
        image_url = "https://learnflow.ai/og-plan.png"

        meta_tags = [
            {"name": "description", "content": description},
            {"name": "keywords", "content": "study plan, spaced repetition, learning schedule"},
        ]

        meta_tags.extend(
            [
                {"property": "og:type", "content": "website"},
                {"property": "og:title", "content": "LearnFlow Study Plan"},
                {"property": "og:description", "content": description},
                {"property": "og:url", "content": canonical_url},
                {"property": "og:image", "content": image_url},
            ]
        )

        structured_data = {
            "@context": "https://schema.org",
            "@type": "Course",
            "name": "LearnFlow Study Plan",
            "description": description,
            "url": canonical_url,
            "provider": {"@type": "Organization", "name": "LearnFlow AI"},
        }

        return (
            [
                {"name": m["name"], "content": m["content"]}
                if "name" in m
                else {"property": m["property"], "content": m["content"]}
                for m in meta_tags
            ],
            structured_data,
            canonical_url,
        )

    async def _generate_profile_meta(self, input_data: dict) -> tuple:
        """Generate meta tags for user profile."""
        user_id = input_data.get("user_id")
        canonical_url = f"{self._get_base_url()}/u/{user_id}"

        title = "LearnFlow Profile"
        description = "View my learning journey on LearnFlow AI"
        image_url = "https://learnflow.ai/og-profile.png"

        meta_tags = [
            {"name": "description", "content": description},
            {"name": "keywords", "content": "learning, profile, AI, education"},
        ]

        meta_tags.extend(
            [
                {"property": "og:type", "content": "profile"},
                {"property": "og:title", "content": "LearnFlow Profile"},
                {"property": "og:description", "content": description},
                {"property": "og:url", "content": canonical_url},
                {"property": "og:image", "content": image_url},
                {"property": "profile:username", "content": f"learnflow_{user_id}"},
            ]
        )

        structured_data = {
            "@context": "https://schema.org",
            "@type": "ProfilePage",
            "name": f"LearnFlow Profile - {user_id}",
            "description": description,
            "url": canonical_url,
            "mainEntity": {
                "@type": "Person",
                "name": f"LearnFlow User {user_id}",
                "url": canonical_url,
            },
        }

        return (
            [
                {"name": m["name"], "content": m["content"]}
                if "name" in m
                else {"property": m["property"], "content": m["content"]}
                for m in meta_tags
            ],
            structured_data,
            canonical_url,
        )

    async def _generate_concept_meta(self, input_data: dict) -> tuple:
        """Generate meta tags for a concept."""
        resource_id = input_data.get("resource_id")
        canonical_url = f"{self._get_base_url()}/concept/{resource_id}"

        title = "Concept"
        description = "Learn about this concept with LearnFlow AI"
        image_url = "https://learnflow.ai/og-concept.png"

        meta_tags = [
            {"name": "description", "content": description},
            {"name": "keywords", "content": "concept, learning, AI, education"},
        ]

        meta_tags.extend(
            [
                {"property": "og:type", "content": "website"},
                {"property": "og:title", "content": "LearnFlow Concept"},
                {"property": "og:description", "content": description},
                {"property": "og:url", "content": canonical_url},
                {"property": "og:image", "content": image_url},
            ]
        )

        structured_data = {
            "@context": "https://schema.org",
            "@type": "DefinedTerm",
            "name": "Concept",
            "description": description,
            "url": canonical_url,
        }

        return (
            [
                {"name": m["name"], "content": m["content"]}
                if "name" in m
                else {"property": m["property"], "content": m["content"]}
                for m in meta_tags
            ],
            structured_data,
            canonical_url,
        )

    async def _generate_generic_meta(self, input_data: dict) -> tuple:
        """Generate generic meta tags for pages without specific resource."""
        canonical_url = self._get_base_url()

        meta_tags = [
            {
                "name": "description",
                "content": "LearnFlow AI - Your Personal AI Learning and Memory Companion",
            },
            {
                "name": "keywords",
                "content": "learning, AI, education, spaced repetition, memory, notes",
            },
        ]

        meta_tags.extend(
            [
                {"property": "og:type", "content": "website"},
                {
                    "property": "og:title",
                    "content": "LearnFlow AI - Learn Anything. Understand Deeply. Remember Longer. Apply Confidently.",
                },
                {
                    "property": "og:description",
                    "content": "LearnFlow AI - Your Personal AI Learning and Memory Companion",
                },
                {"property": "og:url", "content": self._get_base_url()},
                {"property": "og:image", "content": "https://learnflow.ai/og-default.png"},
            ]
        )

        structured_data = {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": "LearnFlow AI",
            "url": self._get_base_url(),
            "description": "Your Personal AI Learning and Memory Companion",
        }

        return (
            [
                {"name": m["name"], "content": m["content"]}
                if "name" in m
                else {"property": m["property"], "content": m["content"]}
                for m in meta_tags
            ],
            structured_data,
            canonical_url,
        )

    def _get_base_url(self) -> str:
        """Get base URL for canonical URLs."""
        return get_settings().FRONTEND_URL.rstrip("/")

    async def generate_sitemap(self, input_data: dict) -> dict:
        """Generate sitemap.xml entries."""
        from src.skills.seo_surface.models import SitemapEntry

        # In production, would fetch all public resources from database
        entries = [
            SitemapEntry(
                url=f"{self._get_base_url()}/",
                lastmod=datetime.utcnow(),
                changefreq="daily",
                priority=1.0,
            ),
            SitemapEntry(
                url=f"{self._get_base_url()}/features",
                lastmod=datetime.utcnow(),
                changefreq="weekly",
                priority=0.8,
            ),
            SitemapEntry(
                url=f"{self._get_base_url()}/pricing",
                lastmod=datetime.utcnow(),
                changefreq="monthly",
                priority=0.8,
            ),
        ]

        # Add user content if available
        # In production, would query database for public resources
        return {
            "sitemap_entries": [e.model_dump() for e in entries],
            "generated_at": datetime.utcnow().isoformat(),
        }

    def generate_robots_txt(self) -> str:
        """Generate robots.txt content."""
        return f"""User-agent: *
Allow: /

Disallow: /api/
Disallow: /admin/
Disallow: /dashboard/
Disallow: /settings/
Disallow: /api/

Sitemap: {self._get_base_url()}/sitemap.xml
"""

    def generate_structured_data(self, input_data: dict) -> dict:
        """Generate Schema.org structured data (JSON-LD)."""
        # This would be called for specific resources
        # Returns JSON-LD structured data
        return {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": "LearnFlow AI",
            "url": self._get_base_url(),
            "description": "Your Personal AI Learning and Memory Companion",
            "potentialAction": {
                "@type": "SearchAction",
                "target": {
                    "@type": "EntryPoint",
                    "urlTemplate": f"{self._get_base_url()}/search?q={{search_term_string}}",
                },
                "query-input": "required name=search_term_string",
            },
        }

    def generate_robots_txt(self) -> str:
        """Generate robots.txt content."""
        return self.generate_robots_txt({})

    def generate_rss_feed(self, input_data: dict) -> str:
        """Generate RSS/Atom feed for public content."""
        # Would generate RSS/Atom feed for recent public notes, plans, etc.
        return """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>LearnFlow AI - Recent Public Content</title>
    <link>https://learnflow.ai</link>
    <description>Recent public notes, plans, and insights from LearnFlow AI users</link>
    <language>en</language>
    <atom:link href="https://learnflow.ai/feed.xml" rel="self" type="application/rss+xml"/>
  </channel>
</rss>"""


# Skill entry points
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    seo = SEOSurface()

    action = input_data.get("action", "generate_meta")

    if action == "generate_meta":
        return await seo.generate_meta(input_data)
    if action == "generate_sitemap":
        return await seo.generate_sitemap(input_data)
    if action == "generate_robots":
        return {"robots_txt": seo.generate_robots_txt({})}
    if action == "generate_structured_data":
        return seo.generate_structured_data(input_data)
    raise ValueError(f"Unknown action: {input_data.get('action')}")


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        seo = SEOSurface()

        # Test generic meta
        result = await seo.generate_meta(
            {
                "action": "generate_meta",
                "resource_type": "note",
                "resource_id": "550e8400-e29b-41d4-a716-446655440000",
            }
        )
        print("Meta tags:", len(result.get("meta_tags", [])))
        print("Structured data:", bool(result.get("structured_data")))
        print("Canonical URL:", result.get("canonical_url"))

        # Test sitemap
        sitemap = await seo.generate_sitemap({})
        print("Sitemap entries:", len(sitemap.get("sitemap_entries", [])))

        # Test robots.txt
        robots = seo.generate_robots_txt({})
        print("Robots.txt length:", len(robots))

    asyncio.run(test())
