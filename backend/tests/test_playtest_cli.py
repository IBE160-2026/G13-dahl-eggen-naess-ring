"""`python -m app.cli playtest load-codes|mark-test` against the test database
(FR-50, FR-44, AD-15; spec 1.8's I/O matrix).

`tester_codes` is shared by the whole test session and `load-codes` replaces it, so
every test here starts and ends with an empty list.
"""

import asyncio
import io
import logging
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import text

from app import cli
from app.features.playtest import cli as playtest_cli
from app.shared.persistence.db import create_null_pool_engine
from tests.conftest import SqlRunner
from tests.helpers import unique_email


@pytest.fixture
def tester_codes(sql: SqlRunner) -> Iterator[None]:
    sql("DELETE FROM tester_codes")
    yield
    sql("DELETE FROM tester_codes")


@pytest.fixture
def cli_env(
    clean_env: pytest.MonkeyPatch, database_url: str, tester_codes: None
) -> pytest.MonkeyPatch:
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", database_url)
    clean_env.setenv("PLAYTEST_RECORDS", "true")
    return clean_env


def rows(sql: SqlRunner) -> dict[str, str]:
    return {r.normalized_address: r.code for r in sql("SELECT * FROM tester_codes")}


def code() -> str:
    return uuid.uuid4().hex


def load(tmp_path: Path, content: str | bytes) -> int:
    path = tmp_path / f"{uuid.uuid4().hex}.csv"
    path.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
    return cli.main(["playtest", "load-codes", str(path)])


def add_user(sql: SqlRunner, email: str, *, is_test: bool = False) -> None:
    sql(
        "INSERT INTO users (id, email, password_hash, nickname, created_at, last_active_at,"
        " is_test) VALUES (:id, :email, 'x', 'Mak', now(), now(), :is_test)",
        id=uuid.uuid4(),
        email=email,
        is_test=is_test,
    )


def is_test(sql: SqlRunner, email: str) -> bool:
    return bool(sql("SELECT is_test FROM users WHERE email = :e", e=email)[0][0])


# --- load-codes ----------------------------------------------------------------


def test_load_codes_normalizes_and_stores_the_list(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert load(tmp_path, "\ufeffEmail,Code\n Ola@Eks.NO ,A1\n\nkari@eks.no,B1\n") == 0
    assert rows(sql) == {"ola@eks.no": "A1", "kari@eks.no": "B1"}
    assert "Loaded 2 tester code(s); removed 0." in capsys.readouterr().out


def test_load_codes_reads_stdin(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, capsys: pytest.CaptureFixture[str]
) -> None:
    # As `railway ssh` pipes it from Windows: a BOM and CRLF.
    stdin = io.TextIOWrapper(io.BytesIO(b"\xef\xbb\xbfola@eks.no,A1\r\n"), encoding="utf-8")
    cli_env.setattr("sys.stdin", stdin)
    assert cli.main(["playtest", "load-codes", "-"]) == 0
    assert rows(sql) == {"ola@eks.no": "A1"}


def test_a_reload_replaces_the_list(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert load(tmp_path, "a@eks.no,A1\nb@eks.no,B1\n") == 0
    capsys.readouterr()
    assert load(tmp_path, "a@eks.no,A2\nc@eks.no,C1\n") == 0
    assert rows(sql) == {"a@eks.no": "A2", "c@eks.no": "C1"}
    # Upsert then delete: only b is removed, and a is updated in place.
    assert "Loaded 2 tester code(s); removed 1." in capsys.readouterr().out


def test_a_code_moves_to_another_address(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path
) -> None:
    assert load(tmp_path, "b@eks.no,B1\n") == 0
    assert load(tmp_path, "c@eks.no,B1\n") == 0
    assert rows(sql) == {"c@eks.no": "B1"}


def test_two_addresses_swap_codes(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path
) -> None:
    assert load(tmp_path, "a@eks.no,A1\nb@eks.no,B1\n") == 0
    assert load(tmp_path, "a@eks.no,B1\nb@eks.no,A1\n") == 0
    assert rows(sql) == {"a@eks.no": "B1", "b@eks.no": "A1"}


def test_an_empty_list_empties_the_table(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert load(tmp_path, "a@eks.no,A1\nb@eks.no,B1\n") == 0
    assert load(tmp_path, "email,code\n") == 0
    assert rows(sql) == {}
    assert "Loaded 0 tester code(s); removed 2." in capsys.readouterr().out


async def _reload_during_another(database_url: str) -> tuple[int, int]:
    """Another reload is mid-transaction: it has written a row it hasn't committed. This
    reload must wait for it, then delete that row too, or the two files would merge."""
    other = create_null_pool_engine(database_url)
    try:
        async with other.begin() as connection:
            await connection.execute(text("INSERT INTO tester_codes VALUES ('d@eks.no', 'D1')"))
            reload = asyncio.create_task(
                playtest_cli._replace_codes(database_url, {"c@eks.no": "C1"})
            )
            done, _ = await asyncio.wait({reload}, timeout=0.3)
            assert not done, "the reload did not wait for the reload in progress"
        return await reload
    finally:
        await other.dispose()


def test_a_reload_waits_for_a_reload_in_progress(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, database_url: str, tmp_path: Path
) -> None:
    assert load(tmp_path, "a@eks.no,A1\nb@eks.no,B1\n") == 0
    # Without the table lock the reload would finish at once, removing only a and b,
    # and the other reload's d would survive its commit: the union of both files.
    assert asyncio.run(_reload_during_another(database_url)) == (1, 3)
    assert rows(sql) == {"c@eks.no": "C1"}


@pytest.mark.parametrize(
    ("content", "problem"),
    [
        ("x@eks.no,X1\nOLA@eks.no,Y1\nola@eks.no,Y2\n", "line 3: address repeats line 2"),
        ("x@eks.no,X1\ny@eks.no,X1\n", "line 2: code repeats line 1"),
        ("x@eks.no,X1\nola@,Y1\n", "line 2: invalid email address"),
        ("x@eks.no,X1\ny@eks.no,\n", "line 2: empty code"),
        ("x@eks.no,X1\ny@eks.no\n", "line 2: expected 2 columns, found 1"),
    ],
)
def test_a_bad_file_changes_nothing(
    cli_env: pytest.MonkeyPatch,
    sql: SqlRunner,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    content: str,
    problem: str,
) -> None:
    assert load(tmp_path, "keep@eks.no,K1\n") == 0
    capsys.readouterr()
    assert load(tmp_path, content) == 1
    assert rows(sql) == {"keep@eks.no": "K1"}
    err = capsys.readouterr().err
    assert problem in err
    for secret in ("eks.no", "ola", "X1", "Y1", "Y2"):
        assert secret not in err


def test_an_unreadable_file_changes_nothing(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert load(tmp_path, "ola@eks.no,\xe6\n".encode("latin-1")) == 1
    assert cli.main(["playtest", "load-codes", str(tmp_path / "missing.csv")]) == 1
    assert rows(sql) == {}
    assert capsys.readouterr().err.splitlines() == [playtest_cli.UNREADABLE] * 2


# --- mark-test -----------------------------------------------------------------


def test_mark_test_marks_every_given_user(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, capsys: pytest.CaptureFixture[str]
) -> None:
    first, second, marked = unique_email(), unique_email(), unique_email()
    add_user(sql, first)
    add_user(sql, second)
    add_user(sql, marked, is_test=True)
    args = [first, f" {second.upper()} ", second, marked]
    assert cli.main(["playtest", "mark-test", *args]) == 0
    assert [is_test(sql, e) for e in (first, second, marked)] == [True, True, True]
    assert "Marked 3 user(s) as test accounts." in capsys.readouterr().out


def test_mark_test_with_an_unknown_address_marks_nobody(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, capsys: pytest.CaptureFixture[str]
) -> None:
    known, unknown = unique_email(), unique_email()
    add_user(sql, known)
    assert cli.main(["playtest", "mark-test", known, unknown]) == 1
    assert is_test(sql, known) is False
    err = capsys.readouterr().err
    assert "argument 2: no user has this address" in err
    assert "argument 1" not in err
    assert known not in err and unknown not in err


def test_mark_test_with_an_invalid_address_marks_nobody(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, capsys: pytest.CaptureFixture[str]
) -> None:
    known = unique_email()
    add_user(sql, known)
    assert cli.main(["playtest", "mark-test", known, "ola@"]) == 1
    assert is_test(sql, known) is False
    err = capsys.readouterr().err
    assert "argument 2: invalid email address" in err
    assert known not in err and "ola@" not in err


# --- the switch and database errors ----------------------------------------------


def test_switch_off_refuses_both_commands(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cli_env.setenv("PLAYTEST_RECORDS", "false")
    known = unique_email()
    add_user(sql, known)
    assert load(tmp_path, "ola@eks.no,A1\n") == 1
    assert cli.main(["playtest", "mark-test", known]) == 1
    assert rows(sql) == {}
    assert is_test(sql, known) is False
    assert capsys.readouterr().err.splitlines() == [playtest_cli.SWITCH_OFF] * 2


async def _duplicate_insert(database_url: str, codes: dict[str, str]) -> tuple[int, int]:
    """A real database error whose DETAIL names the address (a repeated primary key)."""
    address = next(iter(codes))
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text("INSERT INTO tester_codes VALUES (:a, 'x1'), (:a, 'x2')"), {"a": address}
            )
    finally:
        await engine.dispose()
    return 0, 0


async def _failing_mark(database_url: str, addresses: list[str]) -> set[str] | int:
    await _duplicate_insert(database_url, {addresses[0]: ""})
    return 0


def test_a_database_error_prints_one_fixed_line(
    cli_env: pytest.MonkeyPatch, sql: SqlRunner, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    secret = unique_email()
    cli_env.setattr(playtest_cli, "_replace_codes", _duplicate_insert)
    cli_env.setattr(playtest_cli, "_mark", _failing_mark)
    assert load(tmp_path, f"{secret},HEMMELIGKODE\n") == 1
    assert cli.main(["playtest", "mark-test", secret]) == 1
    captured = capsys.readouterr()
    assert captured.err.splitlines() == [playtest_cli.DATABASE_ERROR] * 2
    assert secret not in captured.out + captured.err
    assert rows(sql) == {}


def test_an_unreachable_database_prints_one_fixed_line(
    cli_env: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cli_env.setenv("DATABASE_URL", "postgresql://nobody:nothing@127.0.0.1:1/none")
    secret = unique_email()
    assert load(tmp_path, f"{secret},HEMMELIGKODE\n") == 1
    assert cli.main(["playtest", "mark-test", secret]) == 1
    captured = capsys.readouterr()
    assert captured.err.splitlines() == [playtest_cli.DATABASE_ERROR] * 2
    assert secret not in captured.out + captured.err


# --- logs ------------------------------------------------------------------------


def test_logs_and_output_carry_counts_only(
    cli_env: pytest.MonkeyPatch,
    sql: SqlRunner,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level(logging.DEBUG)
    listed, user = unique_email(), unique_email()
    add_user(sql, user)
    secret_code = f"KODE{code()}"
    assert load(tmp_path, f"{listed},{secret_code}\n") == 0
    assert cli.main(["playtest", "mark-test", user]) == 0

    captured = capsys.readouterr()
    lines = [r.getMessage() + repr(r.args) + repr(r.__dict__) for r in caplog.records]
    lines += (captured.out + captured.err).splitlines()
    for secret in (listed, user, secret_code, listed.split("@")[0], user.split("@")[0]):
        assert not [line for line in lines if secret in line], secret
    playtest = [r for r in caplog.records if r.name == "app.playtest"]
    assert [
        (r.getMessage(), r.__dict__.get("loaded"), r.__dict__.get("count")) for r in playtest
    ] == [
        ("tester codes loaded", 1, None),
        ("users marked as test", None, 1),
    ]
