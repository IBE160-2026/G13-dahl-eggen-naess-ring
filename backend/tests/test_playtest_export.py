"""`python -m app.cli playtest export <file|->` against the test database (FR-50, NFR-3,
AD-15; spec 10.2's I/O matrix).

`tester_codes`, `playtest_records` and `playtest_counters` are shared by the whole test
session. `cli_env` empties the tester list before and after each test, so only the codes
a test adds are exported; records other tests left behind have no code and are skipped.
Skip counts and `testers_left` are therefore compared before and after, never with a
fixed number, and a test that writes a bad row removes it again.
"""

import asyncio
import json
import logging
import os
import stat
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any, TextIO

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, InvalidRequestError
from sqlalchemy.ext.asyncio import AsyncConnection

from app import cli
from app.features.playtest import cli as playtest_cli
from app.features.playtest.export import (
    ENTRY_WORKING_FIELDS,
    WORKING_FIELDS,
    Snapshot,
    build,
    read_snapshot,
)
from app.features.playtest.records import PlaythroughEntry, Record
from app.shared.api.logging import JsonFormatter
from app.shared.persistence.db import create_null_pool_engine
from tests.conftest import SqlRunner
from tests.helpers import add_user, unique_email

SECRET_NICKNAME = "Hemmelignavn"


def add_code(sql: SqlRunner, email: str, code: str) -> None:
    sql("INSERT INTO tester_codes VALUES (:a, :c)", a=email, c=code)


def playthrough(**overrides: Any) -> dict[str, Any]:
    entry = PlaythroughEntry(
        started="first", highest_month=14, goal="save_big", year_seconds=(300, 120, 0, 0, 0)
    )
    # As the export writes it: without the hook's working field (#299).
    return entry.model_copy(update=overrides).model_dump(
        mode="json", exclude=set(ENTRY_WORKING_FIELDS)
    )


def add_record(
    sql: SqlRunner,
    account_id: uuid.UUID,
    *,
    first_choice_s: int | None = 42,
    play_days: list[str] | None = None,
    playthroughs: list[dict[str, Any]] | None = None,
) -> None:
    sql(
        "INSERT INTO playtest_records (account_id, first_choice_s, play_days, last_action_at,"
        " last_month, playthroughs) VALUES (:id, :first, CAST(:days AS jsonb), now(), 14,"
        " CAST(:runs AS jsonb))",
        id=account_id,
        first=first_choice_s,
        days=json.dumps(["2026-12-08"] if play_days is None else play_days),
        runs=json.dumps([playthrough()] if playthroughs is None else playthroughs),
    )


def add_tester(sql: SqlRunner, code: str, **record: Any) -> tuple[str, uuid.UUID]:
    """A recorded tester with a code: their address and account id."""
    email = unique_email()
    account_id = add_user(sql, email, nickname=SECRET_NICKNAME)
    add_code(sql, email, code)
    add_record(sql, account_id, **record)
    return email, account_id


def counter(sql: SqlRunner) -> int:
    return int(sql("SELECT testers_left FROM playtest_counters WHERE id = 1")[0][0])


def export(target: Path | str) -> int:
    return cli.main(["playtest", "export", str(target)])


def read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def counts(caplog: pytest.LogCaptureFixture) -> tuple[int, int, int]:
    """The last export's (exported, skipped_test, skipped_no_code), from its log line."""
    done = [r for r in caplog.records if r.msg.startswith("playtest records exported")]
    record = done[-1].__dict__
    return record["exported"], record["skipped_test"], record["skipped_no_code"]


def total_records(sql: SqlRunner) -> int:
    return int(sql("SELECT count(*) FROM playtest_records")[0][0])


# --- happy path and the file's shape -----------------------------------------------


def test_the_export_holds_each_tester_by_code_sorted(
    cli_env: pytest.MonkeyPatch,
    sql: SqlRunner,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    add_tester(sql, "T02", first_choice_s=None, play_days=["2026-12-08", "2026-12-09"])
    add_tester(
        sql, "T01", playthroughs=[playthrough(completed=True), playthrough(started="play_again")]
    )
    target = tmp_path / "playtest-export-2026-12-09.json"

    assert export(target) == 0

    document = read(target)
    assert document["testers_left"] == counter(sql)
    assert [t["code"] for t in document["testers"]] == ["T01", "T02"]
    first, second = document["testers"]
    assert first == {
        "code": "T01",
        "first_choice_s": 42,
        "play_days": ["2026-12-08"],
        "playthroughs": [playthrough(completed=True), playthrough(started="play_again")],
    }
    assert second["first_choice_s"] is None
    assert second["play_days"] == ["2026-12-08", "2026-12-09"]
    # As `render_fixture` writes JSON: indent 2, sorted keys, a final newline.
    raw = target.read_text(encoding="utf-8")
    assert raw == json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    # Owner-only, whatever the umask: the file is playtest data. Windows has no such mode
    # and always reports 0o666 (#340).
    if os.name != "nt":
        assert stat.S_IMODE(target.stat().st_mode) == 0o600

    captured = capsys.readouterr()
    exported, skipped_test, skipped_no_code = counts(caplog)
    assert exported == 2
    assert exported + skipped_test + skipped_no_code == total_records(sql)
    assert (
        f"Exported 2 tester(s); skipped {skipped_test} test account(s) and"
        f" {skipped_no_code} record(s) with no code ({total_records(sql)} read)."
    ) in captured.out
    assert captured.err == ""


def test_exported_keys_are_the_record_fields_without_the_working_fields(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path
) -> None:
    add_tester(sql, "K01")
    target = tmp_path / "export.json"
    assert export(target) == 0
    (entry,) = read(target)["testers"]
    assert set(read(target)) == {"testers_left", "testers"}
    assert set(entry) == {"code"} | (set(Record.model_fields) - WORKING_FIELDS)
    assert (
        set(entry["playthroughs"][0]) == set(PlaythroughEntry.model_fields) - ENTRY_WORKING_FIELDS
    )


# The fields #299 added to a playthrough (CM-4 and the plan time).
CM_4 = (
    "months_with_activities",
    "months_activities_changed",
    "invitations_received",
    "invitations_applied",
    "plan_seconds",
    "months_planned",
)


def test_a_record_stored_before_299_exports_with_the_new_fields_null(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path
) -> None:
    old = {key: value for key, value in playthrough().items() if key not in CM_4}
    add_tester(sql, "O01", playthroughs=[old])
    target = tmp_path / "export.json"
    assert export(target) == 0
    (entry,) = read(target)["testers"]
    (run,) = entry["playthroughs"]
    assert {key: run[key] for key in CM_4} == dict.fromkeys(CM_4)
    assert {key: value for key, value in run.items() if key not in CM_4} == old
    assert "planned_month" not in run


def test_the_working_field_planned_month_is_never_exported(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path
) -> None:
    stored = PlaythroughEntry(started="first", highest_month=3, months_planned=1, planned_month=3)
    add_tester(sql, "W01", playthroughs=[stored.model_dump(mode="json")])
    target = tmp_path / "export.json"
    assert export(target) == 0
    (run,) = read(target)["testers"][0]["playthroughs"]
    assert "planned_month" not in run
    assert run["months_planned"] == 1


def test_no_records_gives_an_empty_list() -> None:
    export_ = build(Snapshot(rows=[], testers_left=3))
    assert json.loads(export_.document) == {"testers": [], "testers_left": 3}
    assert (export_.exported, export_.skipped_test, export_.skipped_no_code) == (0, 0, 0)


def test_testers_left_is_read_from_the_counter(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path
) -> None:
    # The counter is shared by the session: raised by two here, and put back afterwards.
    sql("UPDATE playtest_counters SET testers_left = testers_left + 2 WHERE id = 1")
    try:
        left = counter(sql)
        assert left >= 2
        target = tmp_path / "export.json"
        assert export(target) == 0
        assert read(target)["testers_left"] == left
    finally:
        sql("UPDATE playtest_counters SET testers_left = testers_left - 2 WHERE id = 1")


def test_no_coded_tester_exports_an_empty_list(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path
) -> None:
    target = tmp_path / "export.json"
    assert export(target) == 0
    assert read(target) == {"testers": [], "testers_left": counter(sql)}


# --- skips ---------------------------------------------------------------------------


def test_test_accounts_and_records_with_no_code_are_skipped(
    cli_env: pytest.MonkeyPatch,
    sql: SqlRunner,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    assert export(tmp_path / "before.json") == 0
    _, test_before, no_code_before = counts(caplog)

    add_tester(sql, "C01")
    # A test account with a code: the test check comes first, so it is skipped as a test.
    coded_test = unique_email()
    add_code(sql, coded_test, "C02")
    add_record(sql, add_user(sql, coded_test, is_test=True))
    # A test account with no code.
    add_record(sql, add_user(sql, unique_email(), is_test=True))
    # An address that isn't on the tester list.
    add_record(sql, add_user(sql, unique_email()))
    # A record whose user is gone.
    add_record(sql, uuid.uuid4())

    target = tmp_path / "after.json"
    assert export(target) == 0
    assert [t["code"] for t in read(target)["testers"]] == ["C01"]
    exported, skipped_test, skipped_no_code = counts(caplog)
    assert (exported, skipped_test - test_before, skipped_no_code - no_code_before) == (1, 2, 2)
    assert exported + skipped_test + skipped_no_code == total_records(sql)


def test_a_returning_tester_is_one_entry_with_the_same_code(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path
) -> None:
    email, old_account = add_tester(sql, "R01", first_choice_s=10)
    # The account is deleted (its record with it) and made again with the same address.
    sql("DELETE FROM playtest_records WHERE account_id = :id", id=old_account)
    sql("DELETE FROM users WHERE id = :id", id=old_account)
    add_record(sql, add_user(sql, email), first_choice_s=99)

    target = tmp_path / "export.json"
    assert export(target) == 0
    (entry,) = read(target)["testers"]
    assert (entry["code"], entry["first_choice_s"]) == ("R01", 99)


# --- stdout --------------------------------------------------------------------------


def test_dash_writes_only_the_document_to_stdout(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, capsys: pytest.CaptureFixture[str]
) -> None:
    add_tester(sql, "S01")
    assert export("-") == 0
    captured = capsys.readouterr()
    document = json.loads(captured.out)
    assert [t["code"] for t in document["testers"]] == ["S01"]
    # The counts and the JSON log line went to stderr.
    assert "Exported 1 tester(s)" in captured.err
    assert '"msg": "playtest records exported: 1 exported' in captured.err
    assert "S01" not in captured.err
    assert json_log_streams() == [sys.stdout]


def json_log_streams() -> list[object]:
    """Where the app's JSON log handlers write (`cli.main` sets one up on stdout)."""
    return [
        handler.stream
        for handler in logging.getLogger().handlers
        if isinstance(handler, logging.StreamHandler)
        and isinstance(handler.formatter, JsonFormatter)
    ]


class _BrokenPipe:
    def write(self, data: bytes) -> int:
        raise OSError(32, "Broken pipe", "/hemmelig/sti")

    def flush(self) -> None:
        pass


class _StdoutWithBrokenBytes:
    """stdout whose text side works but whose bytes can't be written (a closed pipe)."""

    def __init__(self, real: TextIO) -> None:
        self.real = real
        self.buffer = _BrokenPipe()

    def write(self, content: str) -> int:
        return self.real.write(content)

    def flush(self) -> None:
        self.real.flush()


def test_dash_with_a_stdout_that_fails_prints_the_write_error(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, capsys: pytest.CaptureFixture[str]
) -> None:
    add_tester(sql, "P01")
    stdout = _StdoutWithBrokenBytes(sys.stdout)
    cli_env.setattr(sys, "stdout", stdout)
    assert export("-") == 1
    captured = capsys.readouterr()
    assert captured.err.splitlines() == [playtest_cli.WRITE_ERROR]
    assert captured.out == ""
    assert "hemmelig" not in captured.err
    # The log handler is back on stdout.
    assert json_log_streams() == [stdout]


def test_dash_with_the_switch_off_leaves_stdout_empty(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, capsys: pytest.CaptureFixture[str]
) -> None:
    cli_env.setenv("PLAYTEST_RECORDS", "false")
    add_tester(sql, "P02")
    assert export("-") == 1
    captured = capsys.readouterr()
    assert captured.err.splitlines() == [playtest_cli.SWITCH_OFF]
    assert captured.out == ""
    # The switch refuses in `run()`, before any handler moves.
    assert json_log_streams() == [sys.stdout]


def test_dash_with_a_failed_read_leaves_stdout_empty(
    cli_env: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    during: list[list[object]] = []

    async def failing(database_url: str) -> Snapshot:
        during.append(json_log_streams())
        raise InvalidRequestError("hemmelig@eks.no")

    cli_env.setattr(playtest_cli, "_read_snapshot", failing)
    assert export("-") == 1
    captured = capsys.readouterr()
    assert captured.err.splitlines() == [playtest_cli.READ_ERROR]
    assert captured.out == ""
    # On stderr while the command ran, and back on stdout afterwards.
    assert during == [[sys.stderr]]
    assert json_log_streams() == [sys.stdout]


# --- refusals and failures -------------------------------------------------------------


def test_switch_off_refuses(
    cli_env: pytest.MonkeyPatch,
    sql: SqlRunner,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cli_env.setenv("PLAYTEST_RECORDS", "false")
    add_tester(sql, "O01")
    target = tmp_path / "export.json"
    assert export(target) == 1
    assert not target.exists()
    assert capsys.readouterr().err.splitlines() == [playtest_cli.SWITCH_OFF]


def test_an_existing_file_is_never_overwritten(
    cli_env: pytest.MonkeyPatch,
    sql: SqlRunner,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    add_tester(sql, "E01")
    target = tmp_path / "export.json"
    target.write_text("keep", encoding="utf-8")
    assert export(target) == 1
    assert target.read_text(encoding="utf-8") == "keep"
    captured = capsys.readouterr()
    assert captured.err.splitlines() == [playtest_cli.FILE_EXISTS]
    assert captured.out == ""


async def _refused_read(database_url: str) -> Snapshot:
    """A real database error whose DETAIL names an address (a repeated primary key)."""
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("INSERT INTO tester_codes VALUES (:a, 'x1'), (:a, 'x2')"),
                {"a": "hemmelig@eks.no"},
            )
    finally:
        await engine.dispose()
    return Snapshot(rows=[], testers_left=0)


def test_a_refused_read_prints_one_fixed_line(
    cli_env: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cli_env.setattr(playtest_cli, "_read_snapshot", _refused_read)
    target = tmp_path / "export.json"
    assert export(target) == 1
    assert not target.exists()
    captured = capsys.readouterr()
    assert captured.err.splitlines() == [playtest_cli.READ_ERROR]
    assert "hemmelig" not in captured.out + captured.err


def test_an_unreachable_database_prints_one_fixed_line(
    cli_env: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cli_env.setenv("DATABASE_URL", "postgresql://nobody:nothing@127.0.0.1:1/none")
    target = tmp_path / "export.json"
    assert export(target) == 1
    assert not target.exists()
    assert capsys.readouterr().err.splitlines() == [playtest_cli.READ_ERROR]


@pytest.mark.parametrize(
    "error",
    [InvalidRequestError("hemmelig@eks.no"), KeyError("hemmelig")],
    ids=["sqlalchemy-error", "key-error"],
)
def test_a_read_that_fails_before_postgres_answers_prints_one_fixed_line(
    cli_env: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    error: Exception,
) -> None:
    # Not a DBAPIError: SQLAlchemy's own errors, and a row missing a column the read expects.
    assert not isinstance(error, DBAPIError)

    async def failing(database_url: str) -> Snapshot:
        raise error

    cli_env.setattr(playtest_cli, "_read_snapshot", failing)
    target = tmp_path / "export.json"
    assert export(target) == 1
    assert not target.exists()
    captured = capsys.readouterr()
    assert captured.err.splitlines() == [playtest_cli.READ_ERROR]
    assert "hemmelig" not in captured.out + captured.err


@pytest.fixture
def bad_row(sql: SqlRunner) -> Iterator[uuid.UUID]:
    """A record that fails `Record` validation, removed again after the test."""
    account_id = add_user(sql, unique_email())
    yield account_id
    sql("DELETE FROM playtest_records WHERE account_id = :id", id=account_id)


def test_a_bad_row_exports_nothing(
    cli_env: pytest.MonkeyPatch,
    sql: SqlRunner,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    bad_row: uuid.UUID,
) -> None:
    add_tester(sql, "B01")
    add_record(sql, bad_row, playthroughs=[{"started": "HEMMELIGVERDI", "highest_month": 1}])
    target = tmp_path / "export.json"
    assert export(target) == 1
    assert not target.exists()
    captured = capsys.readouterr()
    assert captured.err.splitlines() == [playtest_cli.INVALID_ROW]
    assert "HEMMELIGVERDI" not in captured.out + captured.err


class _FailingFile:
    """Writes part of the document, then fails as a full disk would."""

    def __init__(self, file: Any) -> None:
        self.file = file

    def write(self, content: str) -> int:
        self.file.write(content[:10])
        self.file.flush()
        raise OSError(28, "No space left on device", "/hemmelig/sti")

    def __enter__(self) -> "_FailingFile":
        return self

    def __exit__(self, *exc: object) -> None:
        self.file.close()


def test_a_failed_write_removes_the_partial_file(
    cli_env: pytest.MonkeyPatch,
    sql: SqlRunner,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    add_tester(sql, "W01")
    real_open = open
    cli_env.setattr(
        playtest_cli,
        "open",
        lambda *args, **kwargs: _FailingFile(real_open(*args, **kwargs)),
        raising=False,
    )
    target = tmp_path / "export.json"
    assert export(target) == 1
    assert not target.exists()
    captured = capsys.readouterr()
    assert captured.err.splitlines() == [playtest_cli.WRITE_ERROR]
    assert "hemmelig" not in captured.err and str(tmp_path) not in captured.err


def test_a_file_that_cannot_be_made_prints_one_fixed_line(
    cli_env: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "missing-folder" / "export.json"
    assert export(target) == 1
    captured = capsys.readouterr()
    assert captured.err.splitlines() == [playtest_cli.WRITE_ERROR]
    assert str(tmp_path) not in captured.err


# --- the snapshot ------------------------------------------------------------------


def test_the_read_is_one_repeatable_read_read_only_transaction(
    cli_env: pytest.MonkeyPatch, database_url: str
) -> None:
    seen: list[tuple[str, str]] = []

    async def spy(connection: AsyncConnection) -> Snapshot:
        isolation = await connection.scalar(text("SHOW transaction_isolation"))
        read_only = await connection.scalar(text("SHOW transaction_read_only"))
        seen.append((isolation, read_only))
        return Snapshot(rows=[], testers_left=0)

    cli_env.setattr(playtest_cli, "read_snapshot", spy)
    asyncio.run(playtest_cli._read_snapshot(database_url))
    assert seen == [("repeatable read", "on")]


async def _snapshot_fields(database_url: str) -> set[str]:
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.begin() as connection:
            snapshot = await read_snapshot(connection)
    finally:
        await engine.dispose()
    assert snapshot.rows
    return set(snapshot.rows[0]._fields)


def test_the_snapshot_reads_every_record_field(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, database_url: str
) -> None:
    # A field a later story adds to `Record` must come from its column, never its default.
    add_tester(sql, "F01")
    fields = asyncio.run(_snapshot_fields(database_url))
    assert set(Record.model_fields) <= fields
    assert {"is_test", "code"} <= fields


# --- privacy ---------------------------------------------------------------------------


@pytest.mark.parametrize("to_stdout", [False, True])
def test_output_and_logs_name_no_one(
    cli_env: pytest.MonkeyPatch,
    sql: SqlRunner,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    to_stdout: bool,
) -> None:
    caplog.set_level(logging.DEBUG)
    code = f"KODE{uuid.uuid4().hex}"
    email, account_id = add_tester(sql, code)
    target = tmp_path / "export.json"
    assert export("-" if to_stdout else target) == 0

    captured = capsys.readouterr()
    document = captured.out if to_stdout else target.read_text(encoding="utf-8")
    terminal = captured.err if to_stdout else captured.out + captured.err
    logs = [r.getMessage() + repr(r.args) + repr(r.__dict__) for r in caplog.records]
    assert code in document
    for secret in (email, email.split("@")[0], SECRET_NICKNAME, str(account_id)):
        assert secret not in document, secret
        assert secret not in terminal, secret
        assert not [line for line in logs if secret in line], secret
    assert code not in terminal
    assert not [line for line in logs if code in line]
    assert not [r for r in caplog.records if "code" in r.__dict__]
