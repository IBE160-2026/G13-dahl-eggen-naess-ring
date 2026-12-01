"""`python -m app.cli` (AD-3, AD-13)."""

from pathlib import Path

import pytest

from app import cli

COMMITTED = Path(__file__).resolve().parents[2] / "openapi.json"


@pytest.fixture
def cli_env(clean_env: pytest.MonkeyPatch, database_url: str) -> pytest.MonkeyPatch:
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", database_url)
    return clean_env


def test_schema_upgrade_against_the_test_database(cli_env: pytest.MonkeyPatch) -> None:
    assert cli.main(["schema", "upgrade"]) == 0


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
