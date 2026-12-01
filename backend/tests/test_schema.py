"""The migrated schema (AD-3): RLS on every table, one Alembic head."""

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncConnection

from app.registry import build_kernel
from app.shared.persistence.base import Base
from app.shared.persistence.db import create_null_pool_engine
from migrations.config import make_alembic_config

TABLES_WITHOUT_RLS = text(
    """
    SELECT c.relname
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
      AND (NOT c.relrowsecurity OR c.relforcerowsecurity)
    ORDER BY c.relname
    """
)
PUBLIC_TABLES = text("SELECT count(*) FROM pg_tables WHERE schemaname = 'public'")


async def tables_without_rls(connection: AsyncConnection) -> list[str]:
    """Tables in `public` with RLS off, or forced (the owner must bypass it)."""
    return list((await connection.execute(TABLES_WITHOUT_RLS)).scalars())


async def test_every_public_table_has_rls(database_url: str) -> None:
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.connect() as connection:
            assert (await connection.execute(PUBLIC_TABLES)).scalar_one() >= 1
            assert await tables_without_rls(connection) == []
    finally:
        await engine.dispose()


async def test_rls_check_catches_a_table_without_rls(database_url: str) -> None:
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            try:
                await connection.execute(text("CREATE TABLE no_rls_probe (id int)"))
                await connection.execute(text("CREATE TABLE forced_rls_probe (id int)"))
                await connection.execute(
                    text("ALTER TABLE forced_rls_probe ENABLE ROW LEVEL SECURITY")
                )
                await connection.execute(
                    text("ALTER TABLE forced_rls_probe FORCE ROW LEVEL SECURITY")
                )
                assert await tables_without_rls(connection) == [
                    "forced_rls_probe",
                    "no_rls_probe",
                ]
            finally:
                await transaction.rollback()
    finally:
        await engine.dispose()


def test_single_alembic_head() -> None:
    heads = ScriptDirectory.from_config(make_alembic_config()).get_heads()
    assert len(heads) == 1, f"more than one Alembic head: {heads}"


def _model_diff(connection: Connection) -> list[object]:
    context = MigrationContext.configure(connection, opts={"compare_type": True})
    return list(compare_metadata(context, Base.metadata))


async def test_migrations_match_the_models(database_url: str) -> None:
    """Autogenerate against the migrated database finds nothing to add or change."""
    build_kernel()  # imports every model onto Base.metadata
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.connect() as connection:
            assert await connection.run_sync(_model_diff) == []
    finally:
        await engine.dispose()
