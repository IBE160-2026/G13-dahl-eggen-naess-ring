"""Engine and session factories (AD-4, AD-14)."""

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool


def create_app_engine(database_url: str, pool_size: int) -> AsyncEngine:
    """The app's pool: `pool_size` connections and no overflow (AD-14)."""
    return create_async_engine(
        database_url, pool_size=pool_size, max_overflow=0, pool_pre_ping=True
    )


def create_null_pool_engine(database_url: str) -> AsyncEngine:
    """For Alembic and CLI commands, which must not hold pooler clients (AD-14)."""
    return create_async_engine(database_url, poolclass=NullPool)


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """One `AsyncSession` per request, `expire_on_commit=False` (AD-4)."""
    return async_sessionmaker(engine, expire_on_commit=False)
