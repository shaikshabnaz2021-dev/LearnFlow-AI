# LearnFlow AI - API Routes Package
# All API route modules

from src.api.routes.analytics import router as analytics_router
from src.api.routes.auth import router as auth_router
from src.api.routes.concepts import router as concepts_router
from src.api.routes.exercises import router as exercises_router
from src.api.routes.memory import router as memory_router
from src.api.routes.notes import router as notes_router
from src.api.routes.plans import router as plans_router
from src.api.routes.qa import router as qa_router
from src.api.routes.recommendations import router as recommendations_router
from src.api.routes.sessions import router as sessions_router
from src.api.routes.sources import router as sources_router
from src.api.routes.users import router as users_router
from src.api.routes.visual import router as visual_router
from src.api.routes.webhooks import router as webhooks_router

__all__ = [
    "analytics_router",
    "auth_router",
    "concepts_router",
    "exercises_router",
    "memory_router",
    "notes_router",
    "plans_router",
    "qa_router",
    "recommendations_router",
    "sessions_router",
    "sources_router",
    "users_router",
    "visual_router",
    "webhooks_router",
]
