# LearnFlow AI - FastAPI Application
# Main application entry point

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.middleware.rate_limit import RateLimitMiddleware
from src.api.middleware.security import (
    AuditLoggingMiddleware,
    RequestSizeLimitMiddleware,
    RequestValidationMiddleware,
    SecurityHeadersMiddleware,
)
from src.api.middleware.tenant_context import TenantContextMiddleware
from src.api.routes import (
    analytics,
    auth,
    concepts,
    exercises,
    memory,
    notes,
    plans,
    qa,
    recommendations,
    sessions,
    sources,
    users,
    visual,
    webhooks,
)
from src.shared import (
    InternalError,
    LearnFlowError,
    LoggingMiddleware,
    close_db,
    get_logger,
    get_trace_id,
    init_db,
    settings,
    setup_logging,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler."""
    # Startup
    setup_logging()
    logger = get_logger("startup")
    logger.info(
        "Application starting", version=settings.APP_VERSION, environment=settings.ENVIRONMENT
    )

    # LEARNFLOW-22: fail fast on invalid auth configuration (e.g. missing
    # COGNITO_CLIENT_SECRET in production, or local dev auth left enabled).
    from src.infrastructure.auth.cognito import validate_auth_configuration

    try:
        validate_auth_configuration()
    except Exception as e:
        logger.error("Auth configuration validation failed", error=str(e))
        raise

    try:
        await init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.error("Database initialization failed", error=str(e))
        raise

    yield

    # Shutdown
    logger.info("Application shutting down")
    await close_db()
    logger.info("Application stopped")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="LearnFlow AI - Your Personal AI Learning and Memory Companion",
        docs_url="/docs" if settings.ENVIRONMENT != "production" else None,
        redoc_url="/redoc" if settings.ENVIRONMENT != "production" else None,
        openapi_url=f"{settings.API_PREFIX}/openapi.json"
        if settings.ENVIRONMENT != "production"
        else None,
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Security middleware (should be first after CORS)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestValidationMiddleware)
    app.add_middleware(AuditLoggingMiddleware)
    app.add_middleware(RequestSizeLimitMiddleware)

    # Rate limiting middleware (order matters - should be after CORS)
    app.add_middleware(RateLimitMiddleware)

    # Tenant context middleware
    app.add_middleware(TenantContextMiddleware)

    # Logging middleware
    app.add_middleware(LoggingMiddleware)

    # Exception handlers
    @app.exception_handler(LearnFlowError)
    async def learnflow_error_handler(request: Request, exc: LearnFlowError) -> JSONResponse:
        trace_id = get_trace_id()
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_problem_detail(str(request.url), trace_id),
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        trace_id = get_trace_id()
        logger = get_logger("exception")
        logger.error("Unhandled exception", path=request.url.path, trace_id=trace_id)

        error = InternalError(message="An unexpected error occurred", trace_id=trace_id)
        return JSONResponse(
            status_code=500,
            content=error.to_problem_detail(str(request.url), trace_id),
        )

    # Health check endpoints (no auth required)
    @app.get("/health", tags=["Health"])
    async def health_check() -> dict:
        return {
            "status": "healthy",
            "version": settings.APP_VERSION,
            "environment": settings.ENVIRONMENT,
        }

    @app.get("/ready", tags=["Health"])
    async def readiness_check() -> dict:
        # Could add database connectivity check here
        return {
            "status": "ready",
            "version": settings.APP_VERSION,
        }

    @app.get("/metrics", tags=["Monitoring"])
    async def metrics() -> Response:
        # Placeholder for Prometheus metrics
        return Response(
            content="# Metrics endpoint - implement with prometheus-client", media_type="text/plain"
        )

    # Include API routers
    app.include_router(auth.router, prefix=settings.API_PREFIX)
    app.include_router(sources.router, prefix=settings.API_PREFIX)
    app.include_router(notes.router, prefix=settings.API_PREFIX)
    app.include_router(concepts.router, prefix=settings.API_PREFIX)
    app.include_router(qa.router, prefix=settings.API_PREFIX)
    app.include_router(memory.router, prefix=settings.API_PREFIX)
    app.include_router(plans.router, prefix=settings.API_PREFIX)
    app.include_router(analytics.router, prefix=settings.API_PREFIX)
    app.include_router(exercises.router, prefix=settings.API_PREFIX)
    app.include_router(visual.router, prefix=settings.API_PREFIX)
    app.include_router(webhooks.router, prefix=settings.API_PREFIX)
    app.include_router(sessions.router, prefix=settings.API_PREFIX)
    app.include_router(recommendations.router, prefix=settings.API_PREFIX)
    app.include_router(users.router, prefix=settings.API_PREFIX)
    # TODO: add jobs, admin routers

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.api.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        workers=settings.API_WORKERS,
        reload=settings.DEBUG,
    )
