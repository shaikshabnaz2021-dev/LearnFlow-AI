# LearnFlow AI - Skills Package
# All agent skills for the 5-agent architecture

from src.skills.extract_pdf.extractor import PDFExtractor, execute as extract_pdf_execute
from src.skills.extract_text.extractor import TextExtractor, execute as extract_text_execute
from src.skills.extract_youtube.extractor import YouTubeExtractor, execute as extract_youtube_execute
from src.skills.chunk_text.extractor import TextChunker, execute as chunk_text_execute
from src.skills.embed_text.extractor import TextEmbedder, execute as embed_text_execute
from src.skills.generate_notes.extractor import NotesGenerator, execute as generate_notes_execute
from src.skills.generate_concepts.extractor import ConceptExtractor, execute as generate_concepts_execute

# Skill registry for dynamic loading
SKILL_REGISTRY = {
    "extract_pdf": {
        "class": PDFExtractor,
        "execute": extract_pdf_execute,
        "manifest": "src/skills/extract_pdf/skill.yaml",
    },
    "extract_text": {
        "class": TextExtractor,
        "execute": extract_text_execute,
        "manifest": "src/skills/extract_text/skill.yaml",
    },
    "extract_youtube": {
        "class": YouTubeExtractor,
        "execute": extract_youtube_execute,
        "manifest": "src/skills/extract_youtube/skill.yaml",
    },
    "chunk_text": {
        "class": TextChunker,
        "execute": chunk_text_execute,
        "manifest": "src/skills/chunk_text/skill.yaml",
    },
    "embed_text": {
        "class": TextEmbedder,
        "execute": embed_text_execute,
        "manifest": "src/skills/embed_text/skill.yaml",
    },
    "generate_notes": {
        "class": NotesGenerator,
        "execute": generate_notes_execute,
        "manifest": "src/skills/generate_notes/skill.yaml",
    },
    "generate_concepts": {
        "class": ConceptExtractor,
        "execute": generate_concepts_execute,
        "manifest": "src/skills/generate_concepts/skill.yaml",
    },
}


def get_skill(skill_name: str):
    """Get skill by name."""
    return SKILL_REGISTRY.get(skill_name)


def list_skills() -> List[str]:
    """List all available skills."""
    return list(SKILL_REGISTRY.keys())


async def execute_skill(skill_name: str, input_data: dict) -> dict:
    """Execute a skill by name."""
    skill = get_skill(skill_name)
    if not skill:
        raise ValueError(f"Unknown skill: {skill_name}")
    return await skill["execute"](input_data)


__all__ = [
    "PDFExtractor",
    "TextExtractor",
    "YouTubeExtractor",
    "TextChunker",
    "TextEmbedder",
    "NotesGenerator",
    "ConceptExtractor",
    "extract_pdf_execute",
    "extract_text_execute",
    "extract_youtube_execute",
    "chunk_text_execute",
    "embed_text_execute",
    "generate_notes_execute",
    "generate_concepts_execute",
    "SKILL_REGISTRY",
    "get_skill",
    "list_skills",
    "execute_skill",
]