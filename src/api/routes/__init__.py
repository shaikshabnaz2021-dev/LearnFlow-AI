# LearnFlow AI - API Routes Package
# All API route modules

from src.api.routes.analytics import router as analytics_router
from src.api.routes.auth import router as auth_router
from src.api.routes.memory import router as memory_router
from src.api.routes.plans import router as plans_router
from src.api.routes.sources import router as sources_router

__all__ = [
    "analytics_router",
    "auth_router",
    "memory_router",
    "plans_router",
    "sources_router",
]
