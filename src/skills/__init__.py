# LearnFlow AI - Skills Package
# All agent skills for the 5-agent architecture

from src.skills.chunk_text.extractor import TextChunker
from src.skills.chunk_text.extractor import execute as chunk_text_execute
from src.skills.embed_text.extractor import TextEmbedder
from src.skills.embed_text.extractor import execute as embed_text_execute
from src.skills.evaluate_exercise.extractor import ExerciseEvaluator
from src.skills.evaluate_exercise.extractor import execute as evaluate_exercise_execute
from src.skills.extract_pdf.extractor import PDFExtractor
from src.skills.extract_pdf.extractor import execute as extract_pdf_execute
from src.skills.extract_text.extractor import TextExtractor
from src.skills.extract_text.extractor import execute as extract_text_execute
from src.skills.extract_youtube.extractor import YouTubeExtractor
from src.skills.extract_youtube.extractor import execute as extract_youtube_execute
from src.skills.generate_concepts.extractor import ConceptExtractor
from src.skills.generate_concepts.extractor import execute as generate_concepts_execute
from src.skills.generate_exercise.extractor import ExerciseGenerator
from src.skills.generate_exercise.extractor import execute as generate_exercise_execute
from src.skills.generate_infographic.extractor import InfographicGenerator
from src.skills.generate_infographic.extractor import execute as generate_infographic_execute
from src.skills.generate_mindmap.extractor import MindmapGenerator
from src.skills.generate_mindmap.extractor import execute as generate_mindmap_execute
from src.skills.generate_notes.extractor import NotesGenerator
from src.skills.generate_notes.extractor import execute as generate_notes_execute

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
    "generate_mindmap": {
        "class": MindmapGenerator,
        "execute": generate_mindmap_execute,
        "manifest": "src/skills/generate_mindmap/skill.yaml",
    },
    "generate_infographic": {
        "class": InfographicGenerator,
        "execute": generate_infographic_execute,
        "manifest": "src/skills/generate_infographic/skill.yaml",
    },
    "generate_exercise": {
        "class": ExerciseGenerator,
        "execute": generate_exercise_execute,
        "manifest": "src/skills/generate_exercise/skill.yaml",
    },
    "evaluate_exercise": {
        "class": ExerciseEvaluator,
        "execute": evaluate_exercise_execute,
        "manifest": "src/skills/evaluate_exercise/skill.yaml",
    },
}


def get_skill(skill_name: str):
    """Get skill by name."""
    return SKILL_REGISTRY.get(skill_name)


def list_skills() -> list[str]:
    """List all available skills."""
    return list(SKILL_REGISTRY.keys())


async def execute_skill(skill_name: str, input_data: dict) -> dict:
    """Execute a skill by name."""
    skill = get_skill(skill_name)
    if not skill:
        raise ValueError(f"Unknown skill: {skill_name}")
    return await skill["execute"](input_data)


__all__ = [
    "SKILL_REGISTRY",
    "ConceptExtractor",
    "ExerciseEvaluator",
    "ExerciseGenerator",
    "InfographicGenerator",
    "MindmapGenerator",
    "NotesGenerator",
    "PDFExtractor",
    "TextChunker",
    "TextEmbedder",
    "TextExtractor",
    "YouTubeExtractor",
    "chunk_text_execute",
    "embed_text_execute",
    "evaluate_exercise_execute",
    "execute_skill",
    "extract_pdf_execute",
    "extract_text_execute",
    "extract_youtube_execute",
    "generate_concepts_execute",
    "generate_exercise_execute",
    "generate_infographic_execute",
    "generate_mindmap_execute",
    "generate_notes_execute",
    "get_skill",
    "list_skills",
]
