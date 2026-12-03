"""`POST /api/session` through the real app on Postgres (spec 1.4's I/O matrix, login).

Each test uses its own address, and the limit tests their own network, because the
test database lives for the whole session.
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
from sqlalchemy import event, text

from app.features.account import sessions_api
from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from app.shared.api.auth import DUMMY_HASH, address_key, hmac_key
from app.shared.api.errors import ErrorCode
from app.shared.api.logging import JsonFormatter
from app.shared.persistence.db import create_null_pool_engine
from tests.conftest import TEST_SIGN_UP_LIMIT, SqlRunner
from tests.helpers import (
    PASSWORD,
    assert_refusal,
    cookie_attributes,
    sessions_of,
    set_cookie,
    sign_up_body,
    unique_email,
    unique_ip,
    user_row,
)


def signed_up(client: TestClient, **overrides: Any) -> dict[str, Any]:
    """Signs up a user, then drops the cookie, so the client starts logged out."""
    body = sign_up_body(**overrides)
    assert client.post("/api/account", json=body).status_code == 204
    client.cookies.clear()
    return body


def login_body(email: str, password: str = PASSWORD, stay: bool = False) -> dict[str, Any]:
    return {"email": email, "password": password, "stay_logged_in": stay}


def failures(sql: SqlRunner, settings: Settings, email: str, ip: str | None = None) -> int:
    network = f"net:{ip}" if ip else "net:placeholder"
    rows = sql(
        "SELECT count(*) FROM auth_attempts WHERE kind = 'login_failed'"
        " AND address_key = :a AND network_key = :n",
        a=address_key(settings, email),
        n=hmac_key(settings, network),
    )
    return int(rows[0][0])


# --- success -----------------------------------------------------------------


def test_login_makes_a_session_with_a_browser_session_cookie(
    client: TestClient, sql: SqlRunner, settings: Settings
) -> None:
    body = signed_up(client)
    user = user_row(sql, body["email"])
    assert client.get("/api/game").status_code == 401

    response = client.post("/api/session", json=login_body(body["email"]))

    assert response.status_code == 204
    assert response.content == b""
    attributes = cookie_attributes(set_cookie(response))
    assert "httponly" in attributes
    assert attributes["samesite"] == "lax"
    assert attributes["path"] == "/"
    assert "max-age" not in attributes and "expires" not in attributes
    sessions = sessions_of(sql, user.id)
    assert len(sessions) == 2  # the sign-up's and this one
    newest = max(sessions, key=lambda row: row.created_at)
    assert newest.stay_logged_in is False
    assert (newest.expires_at - newest.created_at).total_seconds() == 30 * 60
    # A login marks the user active, so a visit shorter than a slide still counts (Story 1.7).
    assert user_row(sql, body["email"]).last_active_at == newest.created_at
    assert failures(sql, settings, body["email"]) == 0

    assert client.get("/api/game").status_code == 200


def test_stay_logged_in_lasts_thirty_days(client: TestClient, sql: SqlRunner) -> None:
    body = signed_up(client)
    response = client.post("/api/session", json=login_body(body["email"], stay=True))

    assert response.status_code == 204
    assert cookie_attributes(set_cookie(response))["max-age"] == str(30 * 24 * 60 * 60)
    newest = max(sessions_of(sql, user_row(sql, body["email"]).id), key=lambda r: r.created_at)
    assert newest.stay_logged_in is True
    assert (newest.expires_at - newest.created_at).days == 30


def test_email_is_normalized(client: TestClient) -> None:
    tag = uuid.uuid4().hex[:8]
    signed_up(client, email=f"ola+{tag}@eks.no")
    response = client.post("/api/session", json=login_body(f" Ola+{tag.upper()}@Eks.no "))
    assert response.status_code == 204


# --- refusals ----------------------------------------------------------------


def test_wrong_unknown_and_malformed_addresses_answer_the_same(client: TestClient) -> None:
    body = signed_up(client)
    responses = [
        client.post("/api/session", json=login_body(body["email"], password=PASSWORD + "x")),
        client.post("/api/session", json=login_body(unique_email())),
        client.post("/api/session", json=login_body("ola@")),
    ]
    for response in responses:
        assert_refusal(response, 401, ErrorCode.login_failed, [])
    assert len({response.content for response in responses}) == 1


def test_an_unknown_address_checks_the_dummy_hash(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = signed_up(client)
    checked: list[str] = []
    real_verify = sessions_api.verify_password

    def recording(password: str, password_hash: str) -> bool:
        checked.append(password_hash)
        return real_verify(password, password_hash)

    monkeypatch.setattr(sessions_api, "verify_password", recording)
    assert client.post("/api/session", json=login_body(unique_email())).status_code == 401
    assert client.post("/api/session", json=login_body("ola@")).status_code == 401
    assert client.post("/api/session", json=login_body(body["email"])).status_code == 204
    assert checked[:2] == [DUMMY_HASH, DUMMY_HASH]
    assert checked[2] != DUMMY_HASH
    assert DUMMY_HASH.startswith("$2b$12$")  # the same cost as a real hash


# --- races with a password change or a deletion (#185, AD-4) -------------------


def test_a_password_changed_while_bcrypt_runs_refuses_the_old_password(
    client: TestClient, sql: SqlRunner, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The old password matched the hash read before the lock; the hash changes before the
    session insert, so the login must not outlive the change."""
    body = signed_up(client)
    user = user_row(sql, body["email"])
    real = sessions_api.verify_password

    def change_then_verify(password: str, password_hash: str) -> bool:
        sql("UPDATE users SET password_hash = :h WHERE id = :id", h=DUMMY_HASH, id=user.id)
        return real(password, password_hash)

    monkeypatch.setattr(sessions_api, "verify_password", change_then_verify)
    before = len(sessions_of(sql, user.id))

    response = client.post("/api/session", json=login_body(body["email"]))

    wrong = client.post("/api/session", json=login_body(unique_email()))
    assert_refusal(response, 401, ErrorCode.login_failed, [])
    assert response.content == wrong.content
    assert "set-cookie" not in response.headers
    assert len(sessions_of(sql, user.id)) == before
    assert failures(sql, settings, body["email"]) == 1


def test_a_login_locks_the_user_before_clearing_failures_and_making_a_session(
    app: FastAPI, client: TestClient
) -> None:
    """AD-4's order (#185): `users FOR UPDATE` and the hash re-read come before the
    failures are cleared and the session row is inserted."""
    body = signed_up(client)
    statements: list[str] = []

    def capture(_conn: Any, _cursor: Any, statement: str, *_: Any) -> None:
        statements.append(" ".join(statement.split()).lower())

    engine = app.state.engine.sync_engine
    event.listen(engine, "before_cursor_execute", capture)
    try:
        assert client.post("/api/session", json=login_body(body["email"])).status_code == 204
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    lock = next(i for i, s in enumerate(statements) if "from users" in s and "for update" in s)
    clear = next(i for i, s in enumerate(statements) if s.startswith("delete from auth_attempts"))
    insert = next(i for i, s in enumerate(statements) if s.startswith("insert into sessions"))
    assert lock < clear < insert


def test_a_user_deleted_while_bcrypt_runs_is_login_failed_not_a_500(
    client: TestClient,
    sql: SqlRunner,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    body = signed_up(client)
    user = user_row(sql, body["email"])
    real = sessions_api.verify_password

    def delete_then_verify(password: str, password_hash: str) -> bool:
        sql("DELETE FROM users WHERE id = :id", id=user.id)
        return real(password, password_hash)

    monkeypatch.setattr(sessions_api, "verify_password", delete_then_verify)
    caplog.set_level(logging.INFO)

    response = client.post("/api/session", json=login_body(body["email"]))

    assert_refusal(response, 401, ErrorCode.login_failed, [])
    assert "set-cookie" not in response.headers
    assert sessions_of(sql, user.id) == []
    assert failures(sql, settings, body["email"]) == 1
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []


@pytest.mark.parametrize(
    "email", ["ola\ud800@eks.no", "ola\u0000@eks.no"], ids=["lone-surrogate", "nul"]
)
def test_a_malformed_address_is_counted_and_refused_without_a_500(
    client: TestClient, sql: SqlRunner, settings: Settings, email: str
) -> None:
    # ensure_ascii keeps the lone surrogate as a \ud800 escape, as a browser would send it.
    raw = json.dumps(login_body(email))
    response = client.post(
        "/api/session", content=raw, headers={"Content-Type": "application/json"}
    )
    assert_refusal(response, 401, ErrorCode.login_failed, [])
    assert failures(sql, settings, email) == 1


FIELDS = ["email", "password", "stay_logged_in"]


@pytest.mark.parametrize("field", FIELDS)
def test_omitted_field_is_missing(client: TestClient, field: str) -> None:
    body = login_body(unique_email())
    del body[field]
    response = client.post("/api/session", json=body)
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": field, "code": "missing"}])


@pytest.mark.parametrize("field", FIELDS)
def test_null_field_is_wrong_type(client: TestClient, field: str) -> None:
    body = login_body(unique_email()) | {field: None}
    response = client.post("/api/session", json=body)
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": field, "code": "wrong_type"}])


@pytest.mark.parametrize(
    ("field", "value"), [("email", 5), ("password", 12345678), ("stay_logged_in", "true")]
)
def test_other_json_type_is_wrong_type(client: TestClient, field: str, value: Any) -> None:
    body = login_body(unique_email()) | {field: value}
    response = client.post("/api/session", json=body)
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": field, "code": "wrong_type"}])


# --- the failure pause --------------------------------------------------------


def _limited(database_url: str, **overrides: Any) -> Settings:
    return Settings(  # type: ignore[call-arg]
        app_env="ci",
        database_url=database_url,
        sign_up_limit_per_hour=TEST_SIGN_UP_LIMIT,
        login_failure_limit=3,
        **overrides,
    )


@pytest.fixture
def limited_settings(database_url: str) -> Settings:
    return _limited(database_url)


@pytest.fixture
def limited_client(limited_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(build_kernel(), limited_settings)) as client:
        yield client


def test_the_pair_pauses_after_the_limit(
    limited_client: TestClient, sql: SqlRunner, limited_settings: Settings
) -> None:
    body = signed_up(limited_client)
    ip = unique_ip()
    headers = {"X-Client-IP": ip}
    wrong = login_body(body["email"], password="feil passord")
    for _ in range(3):
        response = limited_client.post("/api/session", json=wrong, headers=headers)
        assert_refusal(response, 401, ErrorCode.login_failed, [])
    assert failures(sql, limited_settings, body["email"], ip) == 3

    # Paused: even the right password is refused, and the refusal adds no row.
    for attempt in (wrong, login_body(body["email"])):
        refused = limited_client.post("/api/session", json=attempt, headers=headers)
        assert_refusal(refused, 429, ErrorCode.rate_limited, [])
    assert failures(sql, limited_settings, body["email"], ip) == 3

    # Only the HMAC keys are stored, never the address or the IP.
    stored = sql("SELECT string_agg(auth_attempts::text, ' ') FROM auth_attempts")[0][0]
    assert body["email"] not in stored and ip not in stored

    # Another network is not paused for the address.
    other = {"X-Client-IP": unique_ip()}
    assert limited_client.post("/api/session", json=wrong, headers=other).status_code == 401
    ok = limited_client.post("/api/session", json=login_body(body["email"]), headers=other)
    assert ok.status_code == 204


def test_forged_forwarding_headers_do_not_escape_the_pause(limited_client: TestClient) -> None:
    body = signed_up(limited_client)
    ip = unique_ip()
    wrong = login_body(body["email"], password="feil passord")
    statuses = []
    for n in range(5):
        forged = {
            "X-Client-IP": ip,
            "X-Forwarded-For": f"198.51.100.{n}",
            "X-Real-IP": f"198.51.101.{n}",
            "x-vercel-forwarded-for": f"198.51.102.{n}",
        }
        statuses.append(limited_client.post("/api/session", json=wrong, headers=forged).status_code)
    assert statuses == [401, 401, 401, 429, 429]


def test_the_pause_ends_after_its_length(
    limited_client: TestClient, sql: SqlRunner, limited_settings: Settings
) -> None:
    body = signed_up(limited_client)
    ip = unique_ip()
    for _ in range(3):
        sql(
            "INSERT INTO auth_attempts (kind, address_key, network_key, created_at)"
            " VALUES ('login_failed', :a, :n, now() - interval '16 minutes')",
            a=address_key(limited_settings, body["email"]),
            n=hmac_key(limited_settings, f"net:{ip}"),
        )
    response = limited_client.post(
        "/api/session", json=login_body(body["email"]), headers={"X-Client-IP": ip}
    )
    assert response.status_code == 204


def test_failures_spread_wider_than_the_window_do_not_pause(
    limited_client: TestClient, sql: SqlRunner, limited_settings: Settings
) -> None:
    body = signed_up(limited_client)
    ip = unique_ip()
    for minutes in (20, 1, 0):
        sql(
            "INSERT INTO auth_attempts (kind, address_key, network_key, created_at)"
            " VALUES ('login_failed', :a, :n, now() - make_interval(mins => :m))",
            a=address_key(limited_settings, body["email"]),
            n=hmac_key(limited_settings, f"net:{ip}"),
            m=minutes,
        )
    response = limited_client.post(
        "/api/session", json=login_body(body["email"]), headers={"X-Client-IP": ip}
    )
    assert response.status_code == 204


def _insert_failures(
    sql: SqlRunner, settings: Settings, email: str, ip: str, minutes: list[int]
) -> None:
    for m in minutes:
        sql(
            "INSERT INTO auth_attempts (kind, address_key, network_key, created_at)"
            " VALUES ('login_failed', :a, :n, now() - make_interval(mins => :m))",
            a=address_key(settings, email),
            n=hmac_key(settings, f"net:{ip}"),
            m=m,
        )


def test_the_pause_runs_from_the_newest_failure(
    limited_client: TestClient, sql: SqlRunner, limited_settings: Settings
) -> None:
    """16, 9 and 2 minutes ago span 14 minutes; the newest is 2 minutes old: paused."""
    body = signed_up(limited_client)
    ip = unique_ip()
    _insert_failures(sql, limited_settings, body["email"], ip, [16, 9, 2])
    response = limited_client.post(
        "/api/session", json=login_body(body["email"]), headers={"X-Client-IP": ip}
    )
    assert_refusal(response, 429, ErrorCode.rate_limited, [])


def test_the_pause_reads_the_newest_failures_first(
    limited_client: TestClient, sql: SqlRunner, limited_settings: Settings
) -> None:
    """Three old failures don't hide the three newest, which are within the window."""
    body = signed_up(limited_client)
    ip = unique_ip()
    _insert_failures(sql, limited_settings, body["email"], ip, [60, 60, 60, 2, 1, 0])
    response = limited_client.post(
        "/api/session", json=login_body(body["email"]), headers={"X-Client-IP": ip}
    )
    assert_refusal(response, 429, ErrorCode.rate_limited, [])


def test_success_clears_the_pairs_failures(
    limited_client: TestClient, sql: SqlRunner, limited_settings: Settings
) -> None:
    body = signed_up(limited_client)
    ip = unique_ip()
    headers = {"X-Client-IP": ip}
    wrong = login_body(body["email"], password="feil passord")
    other_ip = unique_ip()
    assert (
        limited_client.post(
            "/api/session", json=wrong, headers={"X-Client-IP": other_ip}
        ).status_code
        == 401
    )
    for _ in range(2):
        assert limited_client.post("/api/session", json=wrong, headers=headers).status_code == 401

    # The limit's third attempt, and the right password: the up-front row goes too.
    ok = limited_client.post("/api/session", json=login_body(body["email"]), headers=headers)
    assert ok.status_code == 204
    assert failures(sql, limited_settings, body["email"], ip) == 0
    assert failures(sql, limited_settings, body["email"], other_ip) == 1


def test_the_limits_come_from_settings(database_url: str, sql: SqlRunner) -> None:
    custom = _limited(database_url, login_failure_window_minutes=60, login_pause_minutes=120)
    with TestClient(create_app(build_kernel(), custom)) as client:
        body = signed_up(client)
        ip = unique_ip()
        for minutes in (100, 50, 45):  # within 60 minutes of each other, newest under 120
            sql(
                "INSERT INTO auth_attempts (kind, address_key, network_key, created_at)"
                " VALUES ('login_failed', :a, :n, now() - make_interval(mins => :m))",
                a=address_key(custom, body["email"]),
                n=hmac_key(custom, f"net:{ip}"),
                m=minutes,
            )
        response = client.post(
            "/api/session", json=login_body(body["email"]), headers={"X-Client-IP": ip}
        )
        assert response.status_code == 429


async def test_parallel_guesses_respect_the_limit(
    database_url: str, limited_settings: Settings
) -> None:
    """The per-pair advisory lock keeps count-then-insert exact."""
    app = create_app(build_kernel(), limited_settings)
    ip = unique_ip()
    email = unique_email()
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            signup = await client.post("/api/account", json=sign_up_body(email=email))
            assert signup.status_code == 204
            client.cookies.clear()
            wrong = login_body(email, password="feil passord")
            responses = await asyncio.gather(
                *(
                    client.post("/api/session", json=wrong, headers={"X-Client-IP": ip})
                    for _ in range(6)
                )
            )
        engine = create_null_pool_engine(database_url)
        try:
            async with engine.connect() as connection:
                rows = await connection.scalar(
                    text(
                        "SELECT count(*) FROM auth_attempts WHERE kind = 'login_failed'"
                        " AND address_key = :a"
                    ),
                    {"a": address_key(limited_settings, email)},
                )
        finally:
            await engine.dispose()
    finally:
        await app.state.engine.dispose()

    assert sorted(response.status_code for response in responses) == [401] * 3 + [429] * 3
    assert rows == 3


# --- logs ----------------------------------------------------------------------


def test_no_log_line_holds_the_email_or_password(
    limited_settings: Settings,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Success, failures, a validation refusal and a pause (limit 3), on one network."""
    caplog.set_level(logging.DEBUG)
    email = f"Logg.Inn+{uuid.uuid4().hex[:8]}@Eksempel.no"
    password = "hemmelig-login-passord-42"
    headers = {"X-Client-IP": unique_ip()}
    with TestClient(create_app(build_kernel(), limited_settings)) as client:
        signed_up(client, email=email, password=password)
        caplog.clear()
        ok = client.post("/api/session", json=login_body(email, password), headers=headers)
        assert ok.status_code == 204
        client.cookies.clear()
        wrong = login_body(email, "feil-login-passord-43")
        unknown = login_body("ukjent." + email, password)
        assert client.post("/api/session", json=unknown, headers=headers).status_code == 401
        assert (
            client.post("/api/session", json={"email": email}, headers=headers).status_code == 422
        )
        for _ in range(3):
            assert client.post("/api/session", json=wrong, headers=headers).status_code == 401
        assert client.post("/api/session", json=wrong, headers=headers).status_code == 429

    secrets = [email, email.lower(), email.lower().split("@")[0], password, wrong["password"]]
    formatter = JsonFormatter()
    lines = [formatter.format(record) for record in caplog.records]
    lines += [record.getMessage() + repr(record.args) for record in caplog.records]
    lines += capsys.readouterr().out.splitlines()
    for secret in secrets:
        assert not [line for line in lines if secret in line], secret

    refusals = [r for r in caplog.records if r.getMessage() == "login refused"]
    assert [r.__dict__["code"] for r in refusals] == ["login_failed"] * 4 + ["rate_limited"]
    for record in refusals:
        assert set(json.loads(formatter.format(record))) == {"ts", "level", "logger", "msg", "code"}
