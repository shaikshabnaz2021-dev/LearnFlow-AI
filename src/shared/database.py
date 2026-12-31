# LearnFlow AI - Database Configuration
# Async SQLAlchemy 2.x with pgvector support

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from contextvars import ContextVar

from sqlalchemy import text as _sql_text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from src.shared.config import get_settings

settings = get_settings()

# ContextVar that carries the current user_id across async tasks within a request.
# Set by TenantContextMiddleware; consumed by get_db_session() to apply the RLS GUC.
_current_user_id: ContextVar[str | None] = ContextVar("current_user_id", default=None)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""


# Global engine and session factory
_engine: AsyncEngine | None = None
_async_session_maker: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Get or create the async database engine."""
    global _engine
    if _engine is None:
        _engine = create_async_engine(
            settings.DATABASE_URL,
            pool_size=settings.DATABASE_POOL_SIZE,
            max_overflow=settings.DATABASE_MAX_OVERFLOW,
            pool_timeout=settings.DATABASE_POOL_TIMEOUT,
            echo=settings.DATABASE_ECHO,
            pool_pre_ping=True,
            # NullPool for testing, otherwise QueuePool
            poolclass=NullPool if settings.ENVIRONMENT == "testing" else None,
        )
    return _engine


def get_session_maker() -> async_sessionmaker[AsyncSession]:
    """Get or create the async session factory."""
    global _async_session_maker
    if _async_session_maker is None:
        _async_session_maker = async_sessionmaker(
            get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _async_session_maker


async def init_db() -> None:
    """Initialize database connection and create tables if needed."""
    engine = get_engine()
    # Tables are created via Alembic migrations, not here
    # This just verifies connectivity
    async with engine.begin() as conn:
        await conn.run_sync(lambda _sync: None)


async def close_db() -> None:
    """Close database connections."""
    global _engine
    if _engine is not None:
        await _engine.dispose()
        _engine = None


@asynccontextmanager
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Get a database session with automatic transaction management.

    If _current_user_id is set (via TenantContextMiddleware), automatically
    runs SET app.current_user_id inside this session so RLS policies work.

    Usage:
        async with get_db_session() as session:
            # Use session
            await session.commit()  # or rollback on exception
    """
    session_maker = get_session_maker()
    async with session_maker() as session:
        try:
            uid = _current_user_id.get()
            if uid:
                await session.execute(
                    _sql_text("SELECT set_config('app.current_user_id', :uid, true)"),
                    {"uid": uid},
                )
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# Dependency for FastAPI
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency for database session."""
    async with get_db_session() as session:
        yield session



@asynccontextmanager
async def get_db_session_for_user(user_id: str | None = None) -> AsyncGenerator[AsyncSession, None]:
    """Get a database session with tenant GUC set for the given user_id.

    ``user_id`` is optional so callers and test doubles that patch this name
    with zero-argument factories keep working.
    """
    async with get_db_session() as session:
        if user_id:
            try:
                await session.execute(
                    _sql_text("SELECT set_config('app.current_user_id', :uid, true)"),
                    {"uid": str(user_id)},
                )
            except Exception:
                pass
        yield session
