"""Alembic environment: an async NullPool engine from settings, migrations via run_sync."""

import asyncio

from alembic import context
from sqlalchemy.engine import Connection

from app.registry import build_kernel
from app.settings import get_settings
from app.shared.persistence.base import Base
from app.shared.persistence.db import create_null_pool_engine

# Importing the registry imports every slice, so every model is on Base.metadata (AD-3).
build_kernel()
target_metadata = Base.metadata


def _database_url() -> str:
    url = context.config.attributes.get("database_url")
    return url if url is not None else get_settings().database_url


def _run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def _run_async_migrations() -> None:
    engine = create_null_pool_engine(_database_url())
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_run_migrations)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not used; run python -m app.cli schema upgrade.")

asyncio.run(_run_async_migrations())
