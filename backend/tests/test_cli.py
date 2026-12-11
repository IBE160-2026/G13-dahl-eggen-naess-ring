"""`python -m app.cli` (AD-3, AD-13)."""

import asyncio
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import cli
from tests.conftest import SqlRunner
from tests.helpers import start_life

COMMITTED = Path(__file__).resolve().parents[2] / "openapi.json"


@pytest.fixture
def cli_env(clean_env: pytest.MonkeyPatch, database_url: str) -> pytest.MonkeyPatch:
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", database_url)
    return clean_env


def test_schema_upgrade_against_the_test_database(cli_env: pytest.MonkeyPatch) -> None:
    assert cli.main(["schema", "upgrade"]) == 0


def test_schema_check_head_passes_at_head(cli_env: pytest.MonkeyPatch) -> None:
    # The session database is migrated to head (conftest).
    assert cli.main(["schema", "check-head"]) == 0


def test_schema_check_head_refuses_a_database_behind_the_code(
    cli_env: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # As if the code had a migration the database hasn't run (a skipped preDeploy).
    cli_env.setattr(cli, "_code_heads", lambda: {"a_newer_revision"})
    assert cli.main(["schema", "check-head"]) == 1
    refusal = [r for r in caplog.records if r.getMessage().startswith("schema not at head")]
    assert len(refusal) == 1
    database = asyncio.run(cli._database_heads(os.environ["DATABASE_URL"]))
    assert refusal[0].getMessage() == (
        f"schema not at head: database {', '.join(database)}, code a_newer_revision"
    )


def test_schema_check_head_accepts_a_database_ahead_of_the_code(
    cli_env: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # As if a later deploy's preDeploy had migrated and Railway kept (or rolled back to)
    # this older code: the database's revision is one this code doesn't know. Faked, so
    # the shared session database is never touched.
    cli_env.setattr(cli, "_database_heads", lambda _url: _heads("a_revision_from_newer_code"))
    assert cli.main(["schema", "check-head"]) == 0
    assert any(
        r.getMessage().startswith("schema ahead of the code: database a_revision_from_newer_code")
        for r in caplog.records
    )
    assert not any(r.getMessage().startswith("schema not at head") for r in caplog.records)


def test_schema_check_head_reads_the_real_heads(cli_env: pytest.MonkeyPatch) -> None:
    # Not a tautology: the database has exactly one revision, and it is the code's head.
    database = asyncio.run(cli._database_heads(os.environ["DATABASE_URL"]))
    assert len(database) == 1
    assert database == cli._code_heads()


def test_schema_check_head_refuses_a_database_never_migrated(
    cli_env: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # Alembic reads no revision from a database without alembic_version. Faked, so the
    # shared session database is never touched.
    cli_env.setattr(cli, "_database_heads", lambda _url: _no_heads())
    assert cli.main(["schema", "check-head"]) == 1
    assert any(
        r.getMessage().startswith("schema not at head: database none,") for r in caplog.records
    )


async def _no_heads() -> set[str]:
    return set()


async def _heads(*revisions: str) -> set[str]:
    return set(revisions)


def test_schema_wait_returns_when_the_database_answers(cli_env: pytest.MonkeyPatch) -> None:
    assert cli.main(["schema", "wait"]) == 0


def test_schema_wait_gives_up_when_nothing_answers(
    cli_env: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    cli_env.setenv("DATABASE_URL", "postgresql://nobody:nothing@127.0.0.1:1/none")
    cli_env.setattr(cli, "WAIT_ATTEMPTS", 2)
    cli_env.setattr(cli, "WAIT_INTERVAL_S", 0.01)
    assert cli.main(["schema", "wait"]) == 1
    waiting = [r for r in caplog.records if r.getMessage().startswith("waiting for the database")]
    assert len(waiting) == 2
    assert all(r.__dict__.get("error") for r in waiting)


def test_openapi_writes_the_committed_schema(cli_env: pytest.MonkeyPatch, tmp_path: Path) -> None:
    output = tmp_path / "openapi.json"
    assert cli.main(["openapi", "--output", str(output)]) == 0
    assert output.read_text(encoding="utf-8") == COMMITTED.read_text(encoding="utf-8")


def _game_rows(sql: SqlRunner) -> tuple[int, int]:
    played = sql("SELECT count(*) FROM playthroughs")[0][0]
    logged = sql("SELECT count(*) FROM action_log")[0][0]
    return played, logged


def test_clear_game_data_empties_both_tables_and_keeps_accounts(
    cli_env: pytest.MonkeyPatch, client: TestClient, sql: SqlRunner
) -> None:
    started = start_life(client)
    assert started.status_code == 200
    users_before = sql("SELECT count(*) FROM users")[0][0]
    assert _game_rows(sql) >= (1, 1)

    assert cli.main(["clear-game-data"]) == 0

    assert _game_rows(sql) == (0, 0)
    assert sql("SELECT count(*) FROM users")[0][0] == users_before


def test_clear_game_data_also_empties_the_seen_disclosures(
    cli_env: pytest.MonkeyPatch, client: TestClient, sql: SqlRunner
) -> None:
    """Story 9.3: after the freeze's clear the testers meet every «Forenklet» note again."""
    assert start_life(client).status_code == 200
    assert client.post("/api/disclosures/seen", json={"disclosure_id": "D26"}).status_code == 204
    assert sql("SELECT count(*) FROM seen_disclosures")[0][0] == 1
    users_before = sql("SELECT count(*) FROM users")[0][0]

    assert cli.main(["clear-game-data"]) == 0

    assert sql("SELECT count(*) FROM seen_disclosures")[0][0] == 0
    assert sql("SELECT count(*) FROM users")[0][0] == users_before


def test_clear_game_data_refuses_in_playtest_without_yes(
    cli_env: pytest.MonkeyPatch,
    client: TestClient,
    sql: SqlRunner,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert start_life(client).status_code == 200
    cli_env.setenv("APP_ENV", "playtest")
    cli_env.setenv("PUBLIC_BASE_URL", "https://lifemode.example")
    cli_env.setenv("JWT_SECRET", "j" * 32)
    cli_env.setenv("HASH_SECRET", "h" * 32)
    before = _game_rows(sql)

    assert cli.main(["clear-game-data"]) == 1
    assert "--yes" in capsys.readouterr().err
    assert _game_rows(sql) == before

    assert cli.main(["clear-game-data", "--yes"]) == 0
    assert _game_rows(sql) == (0, 0)
