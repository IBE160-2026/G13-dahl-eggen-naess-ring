"""Engine and session factories, and the one request session (AD-4, AD-14)."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.shared.api.errors import AppError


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


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    """The request's one `AsyncSession` (AD-4).

    It commits on a normal exit and on an `AppError` refusal, so rows a refusal
    must keep (a counted attempt) survive it, and rolls back on anything else.
    Handlers never commit or roll back themselves.
    """
    sessionmaker: async_sessionmaker[AsyncSession] = request.app.state.sessionmaker
    async with sessionmaker() as session:
        try:
            yield session
        except AppError:
            await session.commit()
            raise
        except BaseException:
            await session.rollback()
            raise
        else:
            await session.commit()


# `scope="function"`: the commit runs before the response is sent, so a client that
# sees the response also sees what it wrote. Use this alias everywhere, so the auth
# check and the handler share the one session.
DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]
