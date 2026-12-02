"""`python -m app.cli reset-link <email>` (FR-3, NFR-11): the team's way to give a
playtester a link. It prints the link and logs neither the address nor the link."""

import hashlib
import logging
import re

import pytest
from fastapi.testclient import TestClient

from app import cli
from tests.conftest import TEST_BASE_URL, SqlRunner
from tests.helpers import sign_up_body, user_row

LINK = re.compile(re.escape(TEST_BASE_URL) + r"/nytt-passord#token=([A-Za-z0-9_-]{43})")


@pytest.fixture
def cli_env(clean_env: pytest.MonkeyPatch, database_url: str) -> pytest.MonkeyPatch:
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", database_url)
    clean_env.setenv("PUBLIC_BASE_URL", TEST_BASE_URL)
    return clean_env


def test_a_known_address_prints_a_working_link(
    cli_env: pytest.MonkeyPatch,
    client: TestClient,
    sql: SqlRunner,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    body = sign_up_body()
    assert client.post("/api/account", json=body).status_code == 204
    user_id = user_row(sql, body["email"]).id
    capsys.readouterr()
    caplog.clear()

    assert cli.main(["reset-link", "  " + body["email"].upper() + " "]) == 0

    out, err = capsys.readouterr()
    assert err == ""
    match = LINK.fullmatch(out.strip())
    assert match, out
    token = match.group(1)
    rows = sql("SELECT token_hash FROM reset_links WHERE user_id = :id", id=user_id)
    assert [row.token_hash for row in rows] == [hashlib.sha256(token.encode()).hexdigest()]
    for record in caplog.records:
        line = record.getMessage() + repr(record.__dict__)
        assert body["email"] not in line and token not in line

    # A second link replaces the first.
    assert cli.main(["reset-link", body["email"]]) == 0
    second = LINK.fullmatch(capsys.readouterr().out.strip())
    assert second and second.group(1) != token
    gone = client.post(
        "/api/password-reset/complete", json={"token": token, "password": "nytt passord 1"}
    )
    assert gone.status_code == 410
    ok = client.post(
        "/api/password-reset/complete",
        json={"token": second.group(1), "password": "nytt passord 1"},
    )
    assert ok.status_code == 204


@pytest.mark.parametrize(
    "email", ["ingen.bruker@eksempel.no", "ola@", "ola\u0000@eks.no"], ids=["unknown", "bad", "nul"]
)
def test_an_unknown_address_prints_the_refusal(
    cli_env: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    email: str,
) -> None:
    caplog.set_level(logging.DEBUG)
    assert cli.main(["reset-link", email]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err == "Ingen bruker med den e-posten.\n"
    assert not [r for r in caplog.records if email in r.getMessage() + repr(r.__dict__)]


def test_without_a_base_url_it_refuses(
    cli_env: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cli_env.delenv("PUBLIC_BASE_URL")
    assert cli.main(["reset-link", "ola@eksempel.no"]) == 1
    out, err = capsys.readouterr()
    assert out == "" and "PUBLIC_BASE_URL" in err
