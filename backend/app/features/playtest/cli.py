"""`python -m app.cli playtest ...`: the team's playtest tools (FR-50, FR-44, AD-15).

- `load-codes <file|->` replaces `tester_codes` with the file (`-` reads stdin, for
  `railway ssh`).
- `mark-test <email>...` sets `users.is_test` on the team's own accounts.
- `export <file|->` writes the records by tester code (Story 10.2, `export.py`) to a new
  local file, or to stdout with `-` (for `railway ssh`). It reads one `REPEATABLE READ`,
  read-only snapshot, builds the whole document in memory, and only then opens the file
  with `open(path, "x")`: an existing file is never overwritten, and a file whose write
  fails is removed. With `-`, stdout carries only the JSON document: the counts go to
  stderr, and so does any log line while the command runs.

All three refuse while PLAYTEST_RECORDS is off, and all are all-or-nothing. Output and
logs name line or argument numbers and counts, never an address or a code (NFR-3); the
export file holds codes and metric fields only. A database error, or a database that
can't be reached, prints one fixed line: Postgres's DETAIL would name the value.
"""

import argparse
import asyncio
import logging
import os
import sys
from typing import TextIO

from sqlalchemy import Text, any_, bindparam, delete, select, text, update
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from app.features.playtest.codes import CodeFileError, parse_codes
from app.features.playtest.export import Export, InvalidRow, Snapshot, build, read_snapshot
from app.features.playtest.models import TesterCode
from app.settings import Settings
from app.shared.api.email import is_valid_email, normalize_email
from app.shared.persistence.db import create_null_pool_engine
from app.shared.persistence.models import User

logger = logging.getLogger("app.playtest")

COMMAND = "playtest"
HELP = "the playtest's tester list and records export (needs PLAYTEST_RECORDS)"

SWITCH_OFF = "PLAYTEST_RECORDS is off: nothing changed."
DATABASE_ERROR = "The database refused the change: nothing changed."
UNREADABLE = "The file could not be opened or read as UTF-8: nothing changed."
# The export's failures. Each is one fixed line, with no Postgres DETAIL, pydantic text
# or path.
READ_ERROR = "The database could not be read: nothing exported."
INVALID_ROW = "A record failed validation: nothing exported."
FILE_EXISTS = "The file already exists: nothing exported."
WRITE_ERROR = "The file could not be written: nothing exported."


def configure(parser: argparse.ArgumentParser) -> None:
    commands = parser.add_subparsers(dest="playtest_command", required=True)
    load = commands.add_parser("load-codes", help="replace the tester list with a CSV file")
    load.add_argument("file", help="UTF-8 CSV with the columns email,code, or - for stdin")
    mark = commands.add_parser("mark-test", help="mark the team's own users as test accounts")
    mark.add_argument("emails", nargs="+", metavar="email")
    export = commands.add_parser("export", help="write the records by tester code to a new file")
    export.add_argument("file", help="a new file (never overwritten), or - for stdout")


def run(args: argparse.Namespace, settings: Settings) -> int:
    if not settings.playtest_records:
        print(SWITCH_OFF, file=sys.stderr)
        return 1
    if args.playtest_command == "load-codes":
        return load_codes(args.file, settings, sys.stdin)
    if args.playtest_command == "export":
        return export_records(args.file, settings)
    return mark_test(args.emails, settings)


# --- load-codes ----------------------------------------------------------------


def _read(source: str, stdin: TextIO) -> str | None:
    try:
        if source == "-":
            return stdin.buffer.read().decode("utf-8-sig")
        with open(source, "rb") as file:
            return file.read().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None


async def _replace_codes(database_url: str, codes: dict[str, str]) -> tuple[int, int]:
    """Upserts every row, then deletes the rest, in one transaction. Returns the
    number of rows the file has and the number removed."""
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.begin() as connection:
            # Two reloads at once would each delete only what their own snapshot saw and
            # leave the union of both files. This mode conflicts with itself, not with
            # the guard's FOR SHARE, so the table lock never stops a sign-up. The upsert
            # and the delete still row-lock every address they touch, so a sign-up for
            # one of those waits, briefly, for the reload to commit.
            await connection.execute(text("LOCK TABLE tester_codes IN SHARE ROW EXCLUSIVE MODE"))
            if codes:
                rows = [{"normalized_address": a, "code": c} for a, c in codes.items()]
                upsert = insert(TesterCode).values(rows)
                await connection.execute(
                    upsert.on_conflict_do_update(
                        index_elements=[TesterCode.normalized_address],
                        set_={"code": upsert.excluded.code},
                    )
                )
                stale = delete(TesterCode).where(TesterCode.normalized_address.not_in(list(codes)))
            else:
                stale = delete(TesterCode)
            removed = await connection.execute(stale)
        return len(codes), removed.rowcount
    finally:
        await engine.dispose()


def load_codes(source: str, settings: Settings, stdin: TextIO) -> int:
    content = _read(source, stdin)
    if content is None:
        print(UNREADABLE, file=sys.stderr)
        return 1
    try:
        codes = parse_codes(content)
    except CodeFileError as error:
        for problem in error.problems:
            print(problem, file=sys.stderr)
        print(f"{len(error.problems)} problem(s): nothing changed.", file=sys.stderr)
        return 1
    try:
        loaded, removed = asyncio.run(_replace_codes(settings.database_url, codes))
    except (DBAPIError, OSError, TimeoutError):
        print(DATABASE_ERROR, file=sys.stderr)
        return 1
    logger.info("tester codes loaded", extra={"loaded": loaded, "removed": removed})
    print(f"Loaded {loaded} tester code(s); removed {removed}.")
    return 0


# --- mark-test -------------------------------------------------------------------


async def _mark(database_url: str, addresses: list[str]) -> set[str] | int:
    """In one transaction: the addresses without a user, or, when every one has a
    user, the number of users now marked."""
    listed = User.email == any_(bindparam("addresses", addresses, type_=ARRAY(Text)))
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.begin() as connection:
            rows = await connection.execute(select(User.email).where(listed).with_for_update())
            found = set(rows.scalars())
            missing = set(addresses) - found
            if missing:
                return missing
            await connection.execute(update(User).where(listed).values(is_test=True))
            return len(found)
    finally:
        await engine.dispose()


def mark_test(raw_addresses: list[str], settings: Settings) -> int:
    normalized = [normalize_email(raw) for raw in raw_addresses]
    invalid = [i for i, address in enumerate(normalized, 1) if not is_valid_email(address)]
    if invalid:
        for position in invalid:
            print(f"argument {position}: invalid email address", file=sys.stderr)
        print(f"{len(invalid)} problem(s): nobody marked.", file=sys.stderr)
        return 1
    addresses = list(dict.fromkeys(normalized))
    try:
        result = asyncio.run(_mark(settings.database_url, addresses))
    except (DBAPIError, OSError, TimeoutError):
        print(DATABASE_ERROR, file=sys.stderr)
        return 1
    if isinstance(result, set):
        positions = [i for i, address in enumerate(normalized, 1) if address in result]
        for position in positions:
            print(f"argument {position}: no user has this address", file=sys.stderr)
        print(f"{len(positions)} problem(s): nobody marked.", file=sys.stderr)
        return 1
    logger.info("users marked as test", extra={"count": result})
    print(f"Marked {result} user(s) as test accounts.")
    return 0


# --- export ----------------------------------------------------------------------


async def _read_snapshot(database_url: str) -> Snapshot:
    """The records, codes and `testers_left` from one consistent, read-only snapshot."""
    engine = create_null_pool_engine(database_url)
    try:
        snapshot_engine = engine.execution_options(
            isolation_level="REPEATABLE READ", postgresql_readonly=True
        )
        async with snapshot_engine.begin() as connection:
            return await read_snapshot(connection)
    finally:
        await engine.dispose()


def _write_file(path: str, document: str) -> str | None:
    """Writes a new file; the failure line, or None. A partial file is removed."""
    try:
        # Owner-only from the start, like the fallback dump: the file is playtest data.
        file = open(
            path,
            "x",
            encoding="utf-8",
            newline="\n",
            opener=lambda name, flags: os.open(name, flags, 0o600),
        )
    except FileExistsError:
        return FILE_EXISTS
    except OSError:
        return WRITE_ERROR
    try:
        with file:
            file.write(document)
    except OSError:
        try:
            os.remove(path)
        except OSError:
            pass
        return WRITE_ERROR
    return None


def _write_stdout(document: str) -> str | None:
    """The document as UTF-8 bytes, whatever stdout's own encoding is."""
    try:
        sys.stdout.flush()
        sys.stdout.buffer.write(document.encode("utf-8"))
        sys.stdout.buffer.flush()
    except OSError:
        return WRITE_ERROR
    return None


def _counts(export: Export) -> str:
    return (
        f"Exported {export.exported} tester(s); skipped {export.skipped_test} test"
        f" account(s) and {export.skipped_no_code} record(s) with no code"
        f" ({export.read} read)."
    )


def _export(target: str, settings: Settings) -> int:
    try:
        snapshot = asyncio.run(_read_snapshot(settings.database_url))
    except (SQLAlchemyError, KeyError, OSError, TimeoutError):
        # SQLAlchemyError covers DBAPIError and the errors raised before Postgres answers;
        # KeyError, a row without a column the read expects. Neither text is printed.
        print(READ_ERROR, file=sys.stderr)
        return 1
    try:
        export = build(snapshot)
    except InvalidRow:
        print(INVALID_ROW, file=sys.stderr)
        return 1
    to_stdout = target == "-"
    failure = _write_stdout(export.document) if to_stdout else _write_file(target, export.document)
    if failure is not None:
        print(failure, file=sys.stderr)
        return 1
    # Counts only, in the line itself too: `FIELDS` doesn't write these names, and `code`
    # is a log field, so no code is ever passed (NFR-3).
    logger.info(
        "playtest records exported: %d exported, %d test account(s) and %d with no code skipped",
        export.exported,
        export.skipped_test,
        export.skipped_no_code,
        extra={
            "exported": export.exported,
            "skipped_test": export.skipped_test,
            "skipped_no_code": export.skipped_no_code,
        },
    )
    print(_counts(export), file=sys.stderr if to_stdout else sys.stdout)
    return 0


def export_records(target: str, settings: Settings) -> int:
    if target != "-":
        return _export(target, settings)
    # The JSON log handler writes to stdout; with `-`, stdout is the document alone, so
    # every handler on stdout writes to stderr while the command runs.
    moved = [
        handler
        for handler in logging.getLogger().handlers
        if isinstance(handler, logging.StreamHandler) and handler.stream is sys.stdout
    ]
    for handler in moved:
        handler.setStream(sys.stderr)
    try:
        return _export(target, settings)
    finally:
        for handler in moved:
            handler.setStream(sys.stdout)
