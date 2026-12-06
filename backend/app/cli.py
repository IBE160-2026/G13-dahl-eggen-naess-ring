"""Composition root: command-line tools (AD-21).

- `python -m app.cli schema wait`: wait until the database answers.
- `python -m app.cli schema upgrade`: run the Alembic migrations to head (AD-3).
- `python -m app.cli schema check-head`: exit 1 if the database is behind the code's
  Alembic head (or never migrated). A database at a revision the code doesn't know is
  ahead of it, from a later deploy, and passes with a warning, since migrations only add.
  Read-only. The playtest entrypoint runs it before Uvicorn, so a skipped `preDeploy`
  can't start new code on an old schema, and an older deployment can still restart or be
  rolled back to after a newer one migrated (AD-14, Story 1.9).
- `python -m app.cli openapi --output <path>`: write the OpenAPI schema (AD-13).
- `python -m app.cli reset-link <email>`: print a one-time reset link for the user
  (FR-3, NFR-11). The team uses it in the playtest, where no email is sent. Neither the
  address nor the link is ever logged (NFR-3).
- `python -m app.cli content check [--root <path>]`: the content check (FR-58, AD-7).
- `python -m app.cli content fingerprint [--root <path>]`: each version's fingerprint,
  for the manifest of a version being frozen (AD-7).
- `python -m app.cli clear-game-data [--yes]`: delete every playthrough and action log
  row; accounts are kept (AD-7, #123). Outside `local`/`ci` it needs `--yes`.
- Every command a slice registers in the kernel (`add_cli_command`, AD-21), e.g.
  `python -m app.cli playtest ...` (Story 1.8).
"""

import argparse
import asyncio
import logging
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from alembic import command
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import select, text

from app.features.account.reset_links import create_reset_link
from app.features.account.validation import is_valid_email, normalize_email
from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings, get_settings
from app.shared.api.logging import configure_logging
from app.shared.api.schema import render_openapi
from app.shared.content.check_runner import run_content_check
from app.shared.content.loader import collect_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import ContentSet
from app.shared.persistence.db import create_null_pool_engine, create_sessionmaker
from app.shared.persistence.models import User
from migrations.config import make_alembic_config

logger = logging.getLogger("app.cli")

WAIT_ATTEMPTS = 60
WAIT_INTERVAL_S = 1.0
NO_SUCH_USER = "Ingen bruker med den e-posten."
NO_BASE_URL = "PUBLIC_BASE_URL må være satt for å lage en lenke."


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


async def _database_heads(database_url: str) -> set[str]:
    """The revisions in the database's alembic_version table; empty when there is none."""
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.connect() as connection:
            heads = await connection.run_sync(
                lambda sync: MigrationContext.configure(sync).get_current_heads()
            )
            return set(heads)
    finally:
        await engine.dispose()


def _code_heads() -> set[str]:
    return set(ScriptDirectory.from_config(make_alembic_config()).get_heads())


def _code_revisions() -> set[str]:
    """Every revision the code's migrations know, heads included."""
    script = ScriptDirectory.from_config(make_alembic_config())
    return {revision.revision for revision in script.walk_revisions()}


def schema_check_head() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    database = asyncio.run(_database_heads(settings.database_url))
    code = _code_heads()
    if database - _code_revisions():
        # A revision this code doesn't know was written by newer code: a later deploy's
        # preDeploy migrated, and this is the older deployment Railway kept or rolled
        # back to. Migrations only add (AD-14), so older code runs on the newer schema.
        logger.warning(
            "schema ahead of the code: database %s, code %s",
            ", ".join(sorted(database)),
            ", ".join(sorted(code)),
        )
        return 0
    if database != code:
        # Revision ids only: no data, nothing personal. In the message, since the log
        # writes only the fields it allows (FIELDS in app.shared.api.logging).
        logger.error(
            "schema not at head: database %s, code %s",
            ", ".join(sorted(database)) or "none",
            ", ".join(sorted(code)),
        )
        return 1
    logger.info("schema at head")
    return 0


def openapi(output: Path) -> int:
    # The schema doesn't depend on content, so it is written without loading any.
    app = create_app(build_kernel(), content=ContentSet(configs={}, libraries={}))
    output.write_text(render_openapi(app), encoding="utf-8")
    return 0


async def _reset_link(settings: Settings, email: str) -> str | None:
    """A new link for the user with this normalized address, or None when there is none."""
    engine = create_null_pool_engine(settings.database_url)
    try:
        async with create_sessionmaker(engine)() as db, db.begin():
            user_id = await db.scalar(select(User.id).where(User.email == email))
            if user_id is None:
                return None
            return await create_reset_link(db, user_id, datetime.now(UTC), settings)
    finally:
        await engine.dispose()


def reset_link(raw_email: str) -> int:
    """Prints the link to stdout, or a refusal to stderr. Logs nothing about either."""
    settings = get_settings()
    if not settings.public_base_url:
        print(NO_BASE_URL, file=sys.stderr)
        return 1
    email = normalize_email(raw_email)
    # A malformed address (NUL, a lone surrogate) never reaches Postgres.
    link = asyncio.run(_reset_link(settings, email)) if is_valid_email(email) else None
    if link is None:
        print(NO_SUCH_USER, file=sys.stderr)
        return 1
    print(link)
    return 0


def content_check(root: Path) -> int:
    report = run_content_check(root, build_kernel().effect_table)
    for line in report.lines():
        print(line)
    return 0 if report.ok else 1


def content_fingerprint(root: Path) -> int:
    result = collect_content(root, build_kernel().effect_table)
    for version, value in result.fingerprints.items():
        print(f"{version} {value}")
    for error in result.errors:
        print(f"ERROR {error}", file=sys.stderr)
    return 1 if result.errors else 0


async def _clear_game_data(database_url: str) -> tuple[int, int]:
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.begin() as connection:
            logged = await connection.execute(text("DELETE FROM action_log"))
            played = await connection.execute(text("DELETE FROM playthroughs"))
            return played.rowcount, logged.rowcount
    finally:
        await engine.dispose()


def clear_game_data(yes: bool) -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    if settings.app_env not in ("local", "ci") and not yes:
        print(
            f"clear-game-data deletes every playthrough in {settings.app_env}; "
            "run it again with --yes to go ahead",
            file=sys.stderr,
        )
        return 1
    played, logged = asyncio.run(_clear_game_data(settings.database_url))
    logger.info("game data cleared", extra={"playthroughs": played, "action_log": logged})
    print(f"deleted {played} playthroughs and {logged} action log rows")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    schema = commands.add_parser("schema", help="database schema")
    schema_commands = schema.add_subparsers(dest="schema_command", required=True)
    schema_commands.add_parser("wait", help="wait until the database answers")
    schema_commands.add_parser("upgrade", help="run the migrations to head")
    schema_commands.add_parser(
        "check-head", help="exit 1 unless the database is at the code's head (read-only)"
    )

    openapi_parser = commands.add_parser("openapi", help="write the OpenAPI schema")
    openapi_parser.add_argument("--output", type=Path, required=True)

    reset_parser = commands.add_parser("reset-link", help="print a one-time reset link")
    reset_parser.add_argument("email")

    content = commands.add_parser("content", help="game content (AD-7)")
    content_commands = content.add_subparsers(dest="content_command", required=True)
    for name, summary in (
        ("check", "run the content check (FR-58)"),
        ("fingerprint", "print each version's fingerprint"),
    ):
        sub = content_commands.add_parser(name, help=summary)
        sub.add_argument("--root", type=Path, default=CONTENT_ROOT)

    clear = commands.add_parser(
        "clear-game-data", help="delete every playthrough and action log row"
    )
    clear.add_argument("--yes", action="store_true", help="required outside local and ci")

    # The slices' own commands, registered in the kernel (AD-21).
    registered = {entry.name: entry for entry in build_kernel().cli_commands}
    for entry in registered.values():
        entry.configure(commands.add_parser(entry.name, help=entry.help))

    args = parser.parse_args(argv)
    if args.command in registered:
        settings = get_settings()
        configure_logging(settings.log_level)
        return registered[args.command].run(args, settings)
    if args.command == "clear-game-data":
        return clear_game_data(args.yes)
    if args.command == "schema":
        if args.schema_command == "wait":
            return schema_wait()
        if args.schema_command == "check-head":
            return schema_check_head()
        return schema_upgrade()
    if args.command == "reset-link":
        return reset_link(args.email)
    if args.command == "content":
        if args.content_command == "check":
            return content_check(args.root)
        return content_fingerprint(args.root)
    return openapi(args.output)


if __name__ == "__main__":
    sys.exit(main())
