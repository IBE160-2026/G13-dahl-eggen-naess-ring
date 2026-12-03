"""`PATCH /api/account` and the nickname in `GET /api/game` (spec 1.6's I/O matrix, backend).

Each test signs up its own user, because the test database lives for the whole session.
"""

import json
import logging
import unicodedata
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from app.shared.api.auth import current_session
from app.shared.api.errors import MESSAGES, ErrorCode
from app.shared.api.logging import JsonFormatter
from app.shared.persistence.models import UserSession
from tests.conftest import TEST_SIGN_UP_LIMIT, SqlRunner
from tests.helpers import (
    PASSWORD,
    assert_refusal,
    cookie_attributes,
    set_cookie,
    sign_up_body,
    user_row,
)

OLD = "Kari"


def signed_up(client: TestClient, nickname: str = OLD) -> str:
    """Signs up through the client, which keeps the session cookie; returns the email."""
    body = sign_up_body(nickname=nickname)
    assert client.post("/api/account", json=body).status_code == 204
    return str(body["email"])


def change(client: TestClient, body: Any) -> Any:
    return client.patch("/api/account", json=body)


def assert_not_logged_in(response: Any) -> None:
    assert response.status_code == 401
    assert response.json() == {
        "code": "not_logged_in",
        "message": MESSAGES[ErrorCode.not_logged_in],
        "state": None,
    }


# --- success -----------------------------------------------------------------


def test_a_valid_nickname_is_trimmed_stored_and_in_the_game_view(
    client: TestClient, sql: SqlRunner
) -> None:
    email = signed_up(client)

    response = change(client, {"nickname": " Mak "})

    assert response.status_code == 204
    assert response.content == b""
    assert user_row(sql, email).nickname == "Mak"
    game = client.get("/api/game")
    assert game.status_code == 200
    assert game.json()["state"]["status"] == "none"
    assert game.json()["state"]["nickname"] == "Mak"


def test_another_device_sees_the_new_nickname(client: TestClient) -> None:
    email = signed_up(client)
    assert change(client, {"nickname": "Mak"}).status_code == 204

    client.cookies.clear()
    login = {"email": email, "password": PASSWORD, "stay_logged_in": False}
    assert client.post("/api/session", json=login).status_code == 204
    assert client.get("/api/game").json()["state"]["status"] == "none"
    assert client.get("/api/game").json()["state"]["nickname"] == "Mak"


def test_combining_letters_are_stored_as_nfc(client: TestClient, sql: SqlRunner) -> None:
    email = signed_up(client)
    # An escape, not a literal: an editor that normalises the file can't turn it into «å».
    typed = "a\u030ase"  # a + combining ring
    assert typed != unicodedata.normalize("NFC", typed)
    assert change(client, {"nickname": typed}).status_code == 204
    assert user_row(sql, email).nickname == "\u00e5se"


def test_boundary_lengths_are_accepted(client: TestClient, sql: SqlRunner) -> None:
    email = signed_up(client)
    assert change(client, {"nickname": "Ål"}).status_code == 204
    assert user_row(sql, email).nickname == "Ål"
    assert change(client, {"nickname": "  " + "ø" * 16 + "  "}).status_code == 204
    assert user_row(sql, email).nickname == "ø" * 16


def test_only_the_callers_nickname_changes(client: TestClient, sql: SqlRunner) -> None:
    other = signed_up(client)
    mine = signed_up(client)  # the client now holds this user's session

    assert change(client, {"nickname": "Mak"}).status_code == 204

    assert user_row(sql, mine).nickname == "Mak"
    assert user_row(sql, other).nickname == OLD
    client.cookies.clear()
    login = {"email": other, "password": PASSWORD, "stay_logged_in": False}
    assert client.post("/api/session", json=login).status_code == 204
    assert client.get("/api/game").json()["state"]["status"] == "none"
    assert client.get("/api/game").json()["state"]["nickname"] == OLD


def test_unknown_fields_are_ignored(client: TestClient, sql: SqlRunner) -> None:
    email = signed_up(client)
    response = change(client, {"nickname": "Mak", "email": "annen@eksempel.no"})
    assert response.status_code == 204
    row = user_row(sql, email)
    assert row.nickname == "Mak"
    assert row.email == email


def test_nothing_else_is_written(client: TestClient, sql: SqlRunner) -> None:
    """Within a minute of the last request the session check writes nothing, so neither
    does the change: no session, cookie, email, password or `last_active_at` write."""
    email = signed_up(client)
    user = user_row(sql, email)
    sql(
        "UPDATE sessions SET last_seen_at = now() - interval '10 seconds' WHERE user_id = :id",
        id=user.id,
    )
    sessions = sql("SELECT * FROM sessions WHERE user_id = :id", id=user.id)

    response = change(client, {"nickname": "Mak"})

    assert response.status_code == 204
    assert "set-cookie" not in response.headers
    after = user_row(sql, email)._asdict()
    assert after.pop("nickname") == "Mak"
    before = user._asdict()
    before.pop("nickname")
    assert after == before
    assert sql("SELECT * FROM sessions WHERE user_id = :id", id=user.id) == sessions


def test_a_slide_re_issues_the_cookie_on_the_change(client: TestClient, sql: SqlRunner) -> None:
    """The handler returns `None`, so the session check's re-issued cookie still reaches
    the client (AD-10)."""
    email = signed_up(client)
    sql(
        "UPDATE sessions SET last_seen_at = now() - interval '2 minutes'"
        " WHERE user_id = (SELECT id FROM users WHERE email = :email)",
        email=email,
    )
    response = change(client, {"nickname": "Mak"})
    assert response.status_code == 204
    assert "httponly" in cookie_attributes(set_cookie(response))


def test_the_lengths_come_from_settings(database_url: str, sql: SqlRunner) -> None:
    custom = Settings(  # type: ignore[call-arg]
        app_env="ci",
        database_url=database_url,
        sign_up_limit_per_hour=TEST_SIGN_UP_LIMIT,
        nickname_min_length=3,
        nickname_max_length=4,
    )
    with TestClient(create_app(build_kernel(), custom)) as client:
        email = signed_up(client, nickname="Kari")
        assert_refusal(
            change(client, {"nickname": "Ma"}),
            422,
            ErrorCode.invalid_input,
            [{"field": "nickname", "code": "too_short"}],
        )
        assert_refusal(
            change(client, {"nickname": "Marit"}),
            422,
            ErrorCode.invalid_input,
            [{"field": "nickname", "code": "too_long"}],
        )
        assert change(client, {"nickname": "Mak"}).status_code == 204
        assert user_row(sql, email).nickname == "Mak"


# --- refusals ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("nickname", "code"),
    [
        ("M", "too_short"),
        ("  M  ", "too_short"),
        ("", "too_short"),
        ("a" * 17, "too_long"),
        ("Mak!", "invalid_chars"),
        ("Mak_1", "invalid_chars"),
        ("Ma\tk", "invalid_chars"),
        ("Ma\u0000k", "invalid_chars"),  # Postgres can't store NUL: a refusal, not a 500
        ("😀😀", "invalid_chars"),
    ],
)
def test_an_invalid_nickname_is_refused_and_the_row_unchanged(
    client: TestClient, sql: SqlRunner, nickname: str, code: str
) -> None:
    email = signed_up(client)
    response = change(client, {"nickname": nickname})
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": "nickname", "code": code}])
    assert user_row(sql, email).nickname == OLD
    assert client.get("/api/game").json()["state"]["nickname"] == OLD


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({}, "missing"),
        ({"nickname": None}, "wrong_type"),
        ({"nickname": 5}, "wrong_type"),
        ({"nickname": ["Mak"]}, "wrong_type"),
    ],
)
def test_a_missing_or_wrongly_typed_nickname_is_refused(
    client: TestClient, sql: SqlRunner, body: dict[str, Any], code: str
) -> None:
    email = signed_up(client)
    response = change(client, body)
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": "nickname", "code": code}])
    assert user_row(sql, email).nickname == OLD


def test_without_a_session_it_is_not_logged_in(client: TestClient) -> None:
    assert_not_logged_in(change(client, {"nickname": "Mak"}))


def test_a_logged_out_session_is_not_logged_in(client: TestClient, sql: SqlRunner) -> None:
    email = signed_up(client)
    sql("DELETE FROM sessions WHERE user_id = (SELECT id FROM users WHERE email = :e)", e=email)
    assert_not_logged_in(change(client, {"nickname": "Mak"}))
    assert user_row(sql, email).nickname == OLD


def _deleted_after_the_session_check(app: FastAPI) -> None:
    """The session check passes for a user that is gone by the time the handler reads it,
    as when `DELETE /api/account` commits in between (Story 1.7, issue #188)."""
    now = datetime.now(UTC)
    ghost = UserSession(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        created_at=now,
        last_seen_at=now,
        stay_logged_in=False,
        expires_at=now + timedelta(minutes=30),
    )
    app.dependency_overrides[current_session] = lambda: ghost


def test_a_user_deleted_after_the_session_check_is_not_logged_in(
    app: FastAPI, client: TestClient
) -> None:
    _deleted_after_the_session_check(app)
    assert_not_logged_in(change(client, {"nickname": "Mak"}))
    assert_not_logged_in(client.get("/api/game"))


# --- the game view -------------------------------------------------------------


def test_the_game_view_carries_the_nickname(client: TestClient) -> None:
    signed_up(client, nickname="Åse Marie")
    game = client.get("/api/game")
    assert game.status_code == 200
    assert game.json()["state"]["status"] == "none"
    assert game.json()["state"]["nickname"] == "Åse Marie"


def test_the_game_view_without_a_session_is_not_logged_in(client: TestClient) -> None:
    assert_not_logged_in(client.get("/api/game"))


# --- logs ----------------------------------------------------------------------


def test_no_log_line_holds_the_nickname(
    app: FastAPI, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    caplog.set_level(logging.DEBUG)
    old = f"Gammel{uuid.uuid4().hex[:6]}"
    new = "Nyttnavnsjekk"
    with TestClient(app) as client:
        signed_up(client, nickname=old)
        caplog.clear()
        assert change(client, {"nickname": f" {new} "}).status_code == 204
        assert client.get("/api/game").status_code == 200
        assert change(client, {"nickname": new + "!"}).status_code == 422
        assert change(client, {"nickname": "N"}).status_code == 422
        assert change(client, {"nickname": None}).status_code == 422

    formatter = JsonFormatter()
    lines = [formatter.format(record) for record in caplog.records]
    lines += [record.getMessage() + repr(record.args) for record in caplog.records]
    lines += capsys.readouterr().out.splitlines()
    for secret in (old, new):
        assert not [line for line in lines if secret in line], secret

    refusals = [r for r in caplog.records if r.getMessage() == "nickname change refused"]
    assert [r.__dict__["code"] for r in refusals] == ["invalid_input", "invalid_input"]
    for record in refusals:
        assert set(json.loads(formatter.format(record))) == {"ts", "level", "logger", "msg", "code"}
