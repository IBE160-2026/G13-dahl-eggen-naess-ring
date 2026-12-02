"""Composition root: command-line tools (AD-21).

- `python -m app.cli schema wait`: wait until the database answers.
- `python -m app.cli schema upgrade`: run the Alembic migrations to head (AD-3).
- `python -m app.cli openapi --output <path>`: write the OpenAPI schema (AD-13).
- Every command a slice registers in the kernel (`add_cli_command`, AD-21), e.g.
  `python -m app.cli playtest ...` (Story 1.8).
"""

import argparse
import asyncio
import logging
import sys
import time
from pathlib import Path

from alembic import command
from sqlalchemy import text

from app.main import create_app
from app.registry import build_kernel
from app.settings import get_settings
from app.shared.api.logging import configure_logging
from app.shared.api.schema import render_openapi
from app.shared.persistence.db import create_null_pool_engine
from migrations.config import make_alembic_config

logger = logging.getLogger("app.cli")

WAIT_ATTEMPTS = 60
WAIT_INTERVAL_S = 1.0


async def _database_error(database_url: str) -> str | None:
    """None when the database answers, else the error's type name."""
    engine = create_null_pool_engine(database_url)
    try:
        async with asyncio.timeout(5):
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        return None
    except Exception as exc:
        return type(exc).__name__
    finally:
        await engine.dispose()


def schema_wait() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    for attempt in range(1, WAIT_ATTEMPTS + 1):
        error = asyncio.run(_database_error(settings.database_url))
        if error is None:
            logger.info("database answers")
            return 0
        logger.info(
            "waiting for the database (attempt %d of %d)",
            attempt,
            WAIT_ATTEMPTS,
            extra={"error": error},
        )
        time.sleep(WAIT_INTERVAL_S)
    logger.error("database did not answer")
    return 1


def schema_upgrade() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    command.upgrade(make_alembic_config(settings.database_url), "head")
    logger.info("schema at head")
    return 0


def openapi(output: Path) -> int:
    app = create_app(build_kernel())
    output.write_text(render_openapi(app), encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    schema = commands.add_parser("schema", help="database schema")
    schema_commands = schema.add_subparsers(dest="schema_command", required=True)
    schema_commands.add_parser("wait", help="wait until the database answers")
    schema_commands.add_parser("upgrade", help="run the migrations to head")

    openapi_parser = commands.add_parser("openapi", help="write the OpenAPI schema")
    openapi_parser.add_argument("--output", type=Path, required=True)

    # The slices' own commands, registered in the kernel (AD-21).
    registered = {entry.name: entry for entry in build_kernel().cli_commands}
    for entry in registered.values():
        entry.configure(commands.add_parser(entry.name, help=entry.help))

    args = parser.parse_args(argv)
    if args.command in registered:
        settings = get_settings()
        configure_logging(settings.log_level)
        return registered[args.command].run(args, settings)
    if args.command == "schema":
        return schema_wait() if args.schema_command == "wait" else schema_upgrade()
    return openapi(args.output)


if __name__ == "__main__":
    sys.exit(main())
