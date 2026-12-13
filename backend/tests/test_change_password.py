"""`PUT /api/account/password` through the real app on Postgres (spec 1.10's I/O matrix,
backend).

Each test signs up its own user, because the test database lives for the whole session.
Every request carries its own `X-Client-IP`, so each test counts on a network of its own.
"""

import asyncio
import json
import logging
import uuid
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.features.account import api as account_api
from app.main import create_app
from app.settings import Settings
from app.shared.api.auth import DUMMY_HASH, SESSION_COOKIE
from app.shared.api.errors import ErrorCode
from app.shared.api.logging import JsonFormatter
from app.shared.engine.content_model import ContentSet
from tests.conftest import SqlRunner
from tests.helpers import (
    PASSWORD,
    assert_refusal,
    cookie_attributes,
    sessions_of,
    set_cookie,
    sign_up_body,
    unique_ip,
    user_row,
)
from tests.test_delete_account import (
    LIMIT,
    WRONG,
    assert_not_logged_in,
    failures,
    insert_failures,
    kernel_with,
    limited_settings,
    new_user,
)
from tests.test_logout import _unused_link, as_device, device

NEW = "nytt sterkt passord 7"


@pytest.fixture
def ip() -> str:
    return unique_ip()


@pytest.fixture
def limited(database_url: str) -> Settings:
    return limited_settings(database_url)


@pytest.fixture
def limited_client(limited: Settings, content: ContentSet) -> Iterator[TestClient]:
    app = create_app(kernel_with(), limited, content)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def change_password(
    client: TestClient, ip: str, body: Any = None, *, current: str = PASSWORD, new: str = NEW
) -> Any:
    payload = {"current_password": current, "new_password": new} if body is None else body
    return client.put("/api/account/password", json=payload, headers={"X-Client-IP": ip})


def password_hash(sql: SqlRunner, email: str) -> str:
    return str(user_row(sql, email).password_hash)


def logs_in(client: TestClient, email: str, password: str) -> int:
    """The status of a login from a fresh network, leaving the client's cookies as they were."""
    kept = dict(client.cookies)
    client.cookies.clear()
    try:
        response = client.post(
            "/api/session",
            json={"email": email, "password": password, "stay_logged_in": False},
            headers={"X-Client-IP": unique_ip()},
        )
        return response.status_code
    finally:
        client.cookies.clear()
        client.cookies.update(kept)


def reset_links(sql: SqlRunner, user_id: uuid.UUID) -> list[Any]:
    return list(sql("SELECT id FROM reset_links WHERE user_id = :id", id=user_id))


WRONG_CURRENT = [{"field": "current_password", "code": "wrong_password"}]


# --- success -------------------------------------------------------------------------


def test_a_change_keeps_this_device_and_ends_the_others_and_the_reset_link(
    client: TestClient, sql: SqlRunner, ip: str
) -> None:
    email, user_id = new_user(client, sql)
    this_session = sessions_of(sql, user_id)[0].id
    old_cookie = {"cookie": f"{SESSION_COOKIE}={client.cookies[SESSION_COOKIE]}"}
    other = device(client, email)
    assert client.post("/api/password-reset", json={"email": email}).status_code == 200
    assert len(sessions_of(sql, user_id)) == 2
    assert len(reset_links(sql, user_id)) == 1
    nickname = user_row(sql, email).nickname
    game = client.get("/api/game")
    assert game.status_code == 200

    response = change_password(client, ip)

    assert response.status_code == 204
    assert response.content == b""
    # This device goes on with a new session and cookie (session rotation, changed in the
    # code review of PR #207); its old cookie stops working like the other device's.
    header = set_cookie(response)
    assert "max-age" not in cookie_attributes(header)
    # `device()` put the old cookie back without a domain, so the jar now holds it beside
    # the new one; keep only the new one, as a browser would.
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE, header.split(";")[0].partition("=")[2])
    sessions = sessions_of(sql, user_id)
    assert len(sessions) == 1
    assert sessions[0].id != this_session
    assert sessions[0].stay_logged_in is False
    assert_not_logged_in(as_device(client, old_cookie, "GET", "/api/game"))
    assert reset_links(sql, user_id) == []
    assert user_row(sql, email).nickname == nickname
    after = client.get("/api/game")
    assert after.status_code == 200
    # The game is unchanged; only the server's clock moves.
    assert {**after.json(), "server_time": None} == {**game.json(), "server_time": None}
    assert_not_logged_in(as_device(client, other, "GET", "/api/game"))
    assert logs_in(client, email, PASSWORD) == 401
    assert logs_in(client, email, NEW) == 204


def test_a_change_keeps_stay_logged_in(client: TestClient, sql: SqlRunner, ip: str) -> None:
    """The new session keeps this device's «Forbli innlogget» choice and its cookie's
    Max-Age."""
    body = sign_up_body(stay_logged_in=True)
    assert client.post("/api/account", json=body).status_code == 204
    user_id = user_row(sql, body["email"]).id

    response = change_password(client, ip)

    assert response.status_code == 204
    assert "max-age" in cookie_attributes(set_cookie(response))
    [session] = sessions_of(sql, user_id)
    assert session.stay_logged_in is True
    assert client.get("/api/game").status_code == 200


def test_only_the_callers_password_changes(client: TestClient, sql: SqlRunner, ip: str) -> None:
    stranger, stranger_id = new_user(client, sql)
    before = password_hash(sql, stranger)
    _unused_link(client, sql, stranger_id)
    client.cookies.clear()
    new_user(client, sql)
    assert change_password(client, ip).status_code == 204
    assert password_hash(sql, stranger) == before
    assert len(sessions_of(sql, stranger_id)) == 1
    # Only the caller's reset links go; the stranger's unused one stays.
    assert len(reset_links(sql, stranger_id)) == 1


def test_a_change_locks_the_user_before_it_writes(
    app: FastAPI, client: TestClient, sql: SqlRunner, ip: str
) -> None:
    """AD-4's order: `users FOR UPDATE`, this session re-read, then the hash, the other
    sessions and the reset links."""
    new_user(client, sql)
    statements: list[str] = []

    def capture(_conn: Any, _cursor: Any, statement: str, *_: Any) -> None:
        statements.append(" ".join(statement.split()).lower())

    engine = app.state.engine.sync_engine
    event.listen(engine, "before_cursor_execute", capture)
    try:
        assert change_password(client, ip).status_code == 204
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    lock = next(i for i, s in enumerate(statements) if "from users" in s and "for update" in s)
    reread = next(
        i for i, s in enumerate(statements) if s.startswith("select sessions.id from sessions")
    )
    hashed = next(i for i, s in enumerate(statements) if s.startswith("update users set"))
    sessions = next(i for i, s in enumerate(statements) if s.startswith("delete from sessions"))
    links = next(i for i, s in enumerate(statements) if s.startswith("delete from reset_links"))
    cleared = max(i for i, s in enumerate(statements) if s.startswith("delete from auth_attempts"))
    assert lock < reread < hashed < sessions < links < cleared
    # Nothing in the request session writes before the lock.
    writes = ("update ", "delete ", "insert ")
    assert not [s for s in statements[:lock] if s.startswith(writes) and "auth_attempts" not in s]


# --- a wrong current password ----------------------------------------------------------


def test_a_wrong_current_password_is_refused_and_counted(
    client: TestClient, settings: Settings, sql: SqlRunner, ip: str
) -> None:
    email, user_id = new_user(client, sql)
    before = password_hash(sql, email)

    response = change_password(client, ip, current=WRONG)

    assert_refusal(response, 403, ErrorCode.wrong_password, WRONG_CURRENT)
    assert response.json()["message"] == "Feil passord."
    assert password_hash(sql, email) == before
    assert len(sessions_of(sql, user_id)) == 1
    assert failures(sql, settings, email, ip) == 1
    assert client.get("/api/game").status_code == 200


def test_at_the_limit_a_wrong_current_password_is_refused_and_the_session_stays(
    limited_client: TestClient, limited: Settings, sql: SqlRunner, ip: str
) -> None:
    """#246: the wrong password that reaches the limit is an ordinary `403`; the session
    stays, and the next change here, with the right password too, is paused with `429`."""
    email, user_id = new_user(limited_client, sql)
    other = device(limited_client, email)
    before = password_hash(sql, email)
    insert_failures(sql, limited, email, ip, [10 * s for s in range(1, LIMIT)])

    response = change_password(limited_client, ip, current=WRONG)

    assert_refusal(response, 403, ErrorCode.wrong_password, WRONG_CURRENT)
    assert len(sessions_of(sql, user_id)) == 2
    assert limited_client.get("/api/game").status_code == 200
    assert as_device(limited_client, other, "GET", "/api/game").status_code == 200
    assert_refusal(change_password(limited_client, ip), 429, ErrorCode.rate_limited, [])
    assert password_hash(sql, email) == before
    assert limited_client.get("/api/game").status_code == 200
    limited_client.cookies.clear()
    login = {"email": email, "password": PASSWORD, "stay_logged_in": False}
    paused = limited_client.post("/api/session", json=login, headers={"X-Client-IP": ip})
    assert paused.status_code == 429


def test_below_the_limit_a_wrong_current_password_is_only_refused(
    limited_client: TestClient, limited: Settings, sql: SqlRunner, ip: str
) -> None:
    email, user_id = new_user(limited_client, sql)
    insert_failures(sql, limited, email, ip, [10 * s for s in range(1, LIMIT - 1)])
    response = change_password(limited_client, ip, current=WRONG)
    assert_refusal(response, 403, ErrorCode.wrong_password, WRONG_CURRENT)
    assert len(sessions_of(sql, user_id)) == 1


def test_while_paused_the_answer_is_429_and_the_session_stays(
    limited_client: TestClient,
    limited: Settings,
    sql: SqlRunner,
    ip: str,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """#246: someone else's failed logins for the address from this network pause it; the
    player's change then gets `429 rate_limited`, even with the right password, runs no
    bcrypt and stays logged in. Nothing is counted or changed."""
    email, user_id = new_user(limited_client, sql)
    other = device(limited_client, email)
    before = password_hash(sql, email)
    insert_failures(sql, limited, email, ip, [10 * s for s in range(1, LIMIT + 1)])

    def no_bcrypt(*_: Any) -> Any:
        raise AssertionError("a paused change runs no bcrypt")

    monkeypatch.setattr(account_api, "verify_password", no_bcrypt)
    monkeypatch.setattr(account_api, "hash_password", no_bcrypt)
    caplog.set_level(logging.INFO)

    response = change_password(limited_client, ip)

    assert_refusal(response, 429, ErrorCode.rate_limited, [])
    assert password_hash(sql, email) == before
    assert len(sessions_of(sql, user_id)) == 2
    assert limited_client.get("/api/game").status_code == 200
    assert as_device(limited_client, other, "GET", "/api/game").status_code == 200
    assert failures(sql, limited, email, ip) == LIMIT  # a paused request inserts nothing
    refusals = [r for r in caplog.records if r.getMessage() == "password change refused"]
    assert [r.__dict__["code"] for r in refusals] == ["rate_limited"]
    assert not [r for r in caplog.records if r.getMessage() == "account deletion refused"]


def test_at_the_limit_the_right_current_password_still_changes_it(
    limited_client: TestClient, limited: Settings, sql: SqlRunner, ip: str
) -> None:
    email, _ = new_user(limited_client, sql)
    insert_failures(sql, limited, email, ip, [10 * s for s in range(1, LIMIT)])
    assert change_password(limited_client, ip).status_code == 204
    assert failures(sql, limited, email, ip) == 0
    assert logs_in(limited_client, email, NEW) == 204


def test_the_right_current_password_clears_the_pairs_count(
    client: TestClient, settings: Settings, sql: SqlRunner, ip: str
) -> None:
    email, _ = new_user(client, sql)
    other_ip = unique_ip()
    for _ in range(3):
        assert change_password(client, ip, current=WRONG).status_code == 403
    assert change_password(client, other_ip, current=WRONG).status_code == 403
    assert failures(sql, settings, email, ip) == 3

    assert change_password(client, ip).status_code == 204

    assert failures(sql, settings, email, ip) == 0
    assert failures(sql, settings, email, other_ip) == 1


def test_a_paused_password_change_answers_429_whatever_the_password(
    limited_client: TestClient, limited: Settings, sql: SqlRunner, ip: str
) -> None:
    """#246: while paused, a wrong and a right current password get the same `429`, and the
    same session can try again: it was never ended."""
    email, _ = new_user(limited_client, sql)
    insert_failures(sql, limited, email, ip, [10 * s for s in range(1, LIMIT + 1)])
    for current in (WRONG, PASSWORD):
        response = change_password(limited_client, ip, current=current)
        assert_refusal(response, 429, ErrorCode.rate_limited, [])
    assert limited_client.get("/api/game").status_code == 200


# --- the new password ------------------------------------------------------------------


@pytest.mark.parametrize(("length", "code"), [(7, "too_short"), (129, "too_long")])
def test_a_new_password_out_of_bounds_is_refused_and_not_counted(
    client: TestClient,
    settings: Settings,
    sql: SqlRunner,
    ip: str,
    length: int,
    code: str,
) -> None:
    email, user_id = new_user(client, sql)
    before = password_hash(sql, email)
    response = change_password(client, ip, current=WRONG, new="x" * length)
    assert_refusal(
        response, 422, ErrorCode.invalid_input, [{"field": "new_password", "code": code}]
    )
    assert password_hash(sql, email) == before
    assert failures(sql, settings, email, ip) == 0
    assert len(sessions_of(sql, user_id)) == 1


def test_a_new_password_at_the_bounds_is_accepted(
    client: TestClient, sql: SqlRunner, ip: str
) -> None:
    email, _ = new_user(client, sql)
    assert change_password(client, ip, new="y" * 8).status_code == 204
    assert change_password(client, ip, current="y" * 8, new="z" * 128).status_code == 204
    assert logs_in(client, email, "z" * 128) == 204


# --- revoked, missing, malformed ---------------------------------------------------


def test_a_session_revoked_after_the_first_read_is_not_logged_in(
    client: TestClient, sql: SqlRunner, ip: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The session is deleted while bcrypt runs (after step 1, before the user's lock)."""
    email, user_id = new_user(client, sql)
    before = password_hash(sql, email)
    real = account_api.verify_password

    def revoke_then_verify(password: str, hashed: str) -> bool:
        sql("DELETE FROM sessions WHERE user_id = :id", id=user_id)
        return real(password, hashed)

    monkeypatch.setattr(account_api, "verify_password", revoke_then_verify)

    assert_not_logged_in(change_password(client, ip))
    assert password_hash(sql, email) == before


def test_a_hash_changed_after_the_first_read_is_not_overwritten(
    client: TestClient, sql: SqlRunner, ip: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A concurrent change sets a new hash while bcrypt runs and keeps this session (#185):
    the current password matched the old hash, so it may no longer be current."""
    email, user_id = new_user(client, sql)
    real = account_api.verify_password

    def change_then_verify(password: str, hashed: str) -> bool:
        sql("UPDATE users SET password_hash = :h WHERE id = :id", h=DUMMY_HASH, id=user_id)
        return real(password, hashed)

    monkeypatch.setattr(account_api, "verify_password", change_then_verify)

    assert_not_logged_in(change_password(client, ip))
    assert password_hash(sql, email) == DUMMY_HASH
    assert len(sessions_of(sql, user_id)) == 1


@pytest.mark.parametrize("field", ["current_password", "new_password"])
@pytest.mark.parametrize(
    ("value", "code"), [(..., "missing"), (None, "wrong_type"), (5, "wrong_type")]
)
def test_a_missing_or_wrongly_typed_field_is_refused(
    client: TestClient,
    settings: Settings,
    sql: SqlRunner,
    ip: str,
    field: str,
    value: Any,
    code: str,
) -> None:
    email, _ = new_user(client, sql)
    before = password_hash(sql, email)
    body: dict[str, Any] = {"current_password": PASSWORD, "new_password": NEW}
    if value is ...:
        del body[field]
    else:
        body[field] = value
    response = change_password(client, ip, body)
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": field, "code": code}])
    assert password_hash(sql, email) == before
    assert failures(sql, settings, email, ip) == 0


def test_without_a_session_it_is_not_logged_in_and_nothing_is_counted(
    client: TestClient, sql: SqlRunner, ip: str
) -> None:
    before = sql("SELECT count(*) FROM auth_attempts")[0][0]
    response = change_password(client, ip)
    assert_not_logged_in(response)
    assert "set-cookie" not in response.headers
    assert sql("SELECT count(*) FROM auth_attempts")[0][0] == before


def test_a_logged_out_cookie_is_not_logged_in(client: TestClient, sql: SqlRunner, ip: str) -> None:
    email, _ = new_user(client, sql)
    before = password_hash(sql, email)
    token = client.cookies.get(SESSION_COOKIE)
    assert client.delete("/api/session").status_code == 204
    client.cookies.set(SESSION_COOKIE, token)
    assert_not_logged_in(change_password(client, ip))
    assert password_hash(sql, email) == before


def test_an_expired_session_is_not_logged_in(client: TestClient, sql: SqlRunner, ip: str) -> None:
    email, user_id = new_user(client, sql)
    before = password_hash(sql, email)
    sql(
        "UPDATE sessions SET expires_at = now() - interval '1 second' WHERE user_id = :id",
        id=user_id,
    )
    assert_not_logged_in(change_password(client, ip))
    assert password_hash(sql, email) == before


# --- the pool ----------------------------------------------------------------------


async def test_as_many_changes_as_the_pool_has_connections_never_stall(
    database_url: str, content: ContentSet
) -> None:
    """Each request holds one pool connection at a time (AD-4): the short read, then the
    count, then the request session. Holding two would stall a full pool."""
    pool = 2
    settings = limited_settings(database_url, db_pool_size=pool)
    app = create_app(kernel_with(), settings, content)
    ip = unique_ip()
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            cookies = []
            for _ in range(pool):
                body = sign_up_body()
                assert (await client.post("/api/account", json=body)).status_code == 204
                cookies.append(client.cookies[SESSION_COOKIE])
                client.cookies.clear()

            def send(token: str, current: str) -> Any:
                return client.put(
                    "/api/account/password",
                    json={"current_password": current, "new_password": NEW},
                    headers={"X-Client-IP": ip, "Cookie": f"{SESSION_COOKIE}={token}"},
                )

            wrong = await asyncio.wait_for(
                asyncio.gather(*(send(token, WRONG) for token in cookies)), timeout=20
            )
            right = await asyncio.wait_for(
                asyncio.gather(*(send(token, PASSWORD) for token in cookies)), timeout=20
            )
    finally:
        await app.state.engine.dispose()
    assert [r.status_code for r in wrong] == [403] * pool
    assert [r.status_code for r in right] == [204] * pool


# --- logs ----------------------------------------------------------------------------


def test_no_log_line_holds_the_email_or_a_password(
    limited: Settings,
    content: ContentSet,
    sql: SqlRunner,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level(logging.DEBUG)
    ip = unique_ip()
    email = f"Bytt.Meg+{uuid.uuid4().hex[:8]}@Eksempel.no"
    nickname = f"Byttnavn{uuid.uuid4().hex[:4]}"
    password = "hemmelig-gammelt-passord-42"
    wrong = "feil-gammelt-passord-43"
    new = "hemmelig-nytt-passord-44"
    short = "kort-45"
    with TestClient(create_app(kernel_with(), limited, content)) as client:
        body = sign_up_body(email=email, password=password, nickname=nickname)
        assert client.post("/api/account", json=body).status_code == 204
        user_id = user_row(sql, email.lower()).id
        caplog.clear()

        def put(current: Any, new_password: Any, at: str = ip) -> int:
            payload = {"current_password": current, "new_password": new_password}
            response = client.put(
                "/api/account/password", json=payload, headers={"X-Client-IP": at}
            )
            return response.status_code

        assert put(wrong, new) == 403
        assert put(password, short) == 422
        assert put(None, new) == 422
        insert_failures(sql, limited, email.lower(), ip, [10 * s for s in range(1, LIMIT)])
        assert put(wrong, new) == 429
        other_ip = unique_ip()
        login = {"email": email, "password": password, "stay_logged_in": False}
        again = client.post("/api/session", json=login, headers={"X-Client-IP": other_ip})
        assert again.status_code == 204
        assert put(password, new, other_ip) == 204

    formatter = JsonFormatter()
    lines = [formatter.format(record) for record in caplog.records]
    lines += [record.getMessage() + repr(record.args) for record in caplog.records]
    lines += capsys.readouterr().out.splitlines()
    secrets = (email, email.lower(), email.lower().split("@")[0], nickname, password, wrong, new)
    for secret in (*secrets, short):
        assert not [line for line in lines if secret in line], secret

    assert not [r for r in caplog.records if r.getMessage() == "login refused"]
    assert not [r for r in caplog.records if r.getMessage() == "account deletion refused"]
    refusals = [r for r in caplog.records if r.getMessage() == "password change refused"]
    assert [r.__dict__["code"] for r in refusals] == [
        "wrong_password",
        "invalid_input",
        "rate_limited",
    ]
    for record in refusals:
        assert record.__dict__["user_id"] == str(user_id)
        assert set(json.loads(formatter.format(record))) == {
            "ts",
            "level",
            "logger",
            "msg",
            "code",
            "user_id",
        }
    changed = [r for r in caplog.records if r.getMessage() == "password changed"]
    assert [r.__dict__["user_id"] for r in changed] == [str(user_id)]
