"""`DELETE /api/account` and `delete_account` through the real app on Postgres
(spec 1.7's I/O matrix, backend).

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
from sqlalchemy import event, select

from app.features.account import api as account_api
from app.main import create_app
from app.registry import SLICES
from app.settings import Settings
from app.shared.api.auth import SESSION_COOKIE, address_key, hmac_key
from app.shared.api.errors import AppError, ErrorCode
from app.shared.api.logging import JsonFormatter
from app.shared.engine.content_model import ContentSet
from app.shared.engine.kernel import DeletedUser, Kernel, KernelBuilder, OnAccountDeleted
from app.shared.persistence.models import User
from tests.conftest import TEST_SIGN_UP_LIMIT, SqlRunner
from tests.helpers import PASSWORD, assert_refusal, sessions_of, sign_up_body, unique_ip, user_row
from tests.test_logout import as_device, assert_cleared, device

WRONG = "feil passord her"
LIMIT = 10


def kernel_with(*hooks: tuple[int, OnAccountDeleted]) -> Kernel:
    """The real kernel, plus on-account-deleted hooks registered as the last slice."""
    builder = KernelBuilder()
    for name, contribute in SLICES:
        builder.add_slice(name)
        contribute(builder)
    for order, hook in hooks:
        builder.add_on_account_deleted(order, hook)
    return builder.build()


def limited_settings(database_url: str, **overrides: Any) -> Settings:
    return Settings(  # type: ignore[call-arg]
        app_env="ci",
        database_url=database_url,
        sign_up_limit_per_hour=TEST_SIGN_UP_LIMIT,
        login_failure_limit=LIMIT,
        jobs_enabled=False,
        **overrides,
    )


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


def delete_account(client: TestClient, ip: str, body: Any = None, **kwargs: Any) -> Any:
    payload = {"password": PASSWORD} if body is None else body
    return client.request(
        "DELETE", "/api/account", json=payload, headers={"X-Client-IP": ip}, **kwargs
    )


def failures(sql: SqlRunner, settings: Settings, email: str, ip: str) -> int:
    rows = sql(
        "SELECT count(*) FROM auth_attempts WHERE kind = 'login_failed'"
        " AND address_key = :a AND network_key = :n",
        a=address_key(settings, email),
        n=hmac_key(settings, f"net:{ip}"),
    )
    return int(rows[0][0])


def insert_failures(
    sql: SqlRunner, settings: Settings, email: str, ip: str, seconds: list[int]
) -> None:
    for s in seconds:
        sql(
            "INSERT INTO auth_attempts (kind, address_key, network_key, created_at)"
            " VALUES ('login_failed', :a, :n, now() - make_interval(secs => :s))",
            a=address_key(settings, email),
            n=hmac_key(settings, f"net:{ip}"),
            s=s,
        )


def user_exists(sql: SqlRunner, email: str) -> bool:
    return bool(sql("SELECT id FROM users WHERE email = :email", email=email))


def assert_not_logged_in(response: Any) -> None:
    assert response.status_code == 401
    assert response.json()["code"] == "not_logged_in"


def new_user(client: TestClient, sql: SqlRunner) -> tuple[str, uuid.UUID]:
    body = sign_up_body()
    assert client.post("/api/account", json=body).status_code == 204
    return body["email"], user_row(sql, body["email"]).id


# --- success -------------------------------------------------------------------------


def test_delete_removes_the_user_every_session_and_the_reset_link(
    database_url: str, content: ContentSet, settings: Settings, sql: SqlRunner, ip: str
) -> None:
    calls: list[DeletedUser] = []

    async def record(session: Any, deleted: DeletedUser) -> None:
        # Runs after the user row is gone, in the same transaction.
        gone = await session.scalar(select(User.id).where(User.id == deleted.user_id))
        assert gone is None
        calls.append(deleted)

    app = create_app(kernel_with((110, record)), settings, content)
    with TestClient(app, raise_server_exceptions=False) as client:
        email, user_id = new_user(client, sql)
        other = device(client, email)
        assert client.post("/api/password-reset", json={"email": email}).status_code == 200
        assert len(sessions_of(sql, user_id)) == 2
        assert len(sql("SELECT id FROM reset_links WHERE user_id = :id", id=user_id)) == 1

        response = delete_account(client, ip)

        assert response.status_code == 204
        assert response.content == b""
        assert_cleared(response)
        assert not user_exists(sql, email)
        assert sessions_of(sql, user_id) == []
        assert sql("SELECT id FROM reset_links WHERE user_id = :id", id=user_id) == []
        assert calls == [DeletedUser(user_id, email, is_test=False, playtest_records=False)]
        assert_not_logged_in(client.get("/api/game"))
        assert_not_logged_in(as_device(client, other, "GET", "/api/game"))

        client.cookies.clear()
        login = {"email": email, "password": PASSWORD, "stay_logged_in": False}
        assert client.post("/api/session", json=login).status_code == 401


def test_a_marked_test_user_is_passed_on_as_is_test(
    database_url: str, content: ContentSet, settings: Settings, sql: SqlRunner, ip: str
) -> None:
    """`users.is_test` (Story 1.8, `playtest mark-test`) reaches the hooks (AD-15)."""
    calls: list[DeletedUser] = []

    async def record(session: Any, deleted: DeletedUser) -> None:
        calls.append(deleted)

    app = create_app(kernel_with((110, record)), settings, content)
    with TestClient(app, raise_server_exceptions=False) as client:
        email, user_id = new_user(client, sql)
        sql("UPDATE users SET is_test = true WHERE id = :id", id=user_id)
        assert delete_account(client, ip).status_code == 204
    assert calls == [DeletedUser(user_id, email, is_test=True, playtest_records=False)]


def test_the_same_address_can_sign_up_again(client: TestClient, sql: SqlRunner, ip: str) -> None:
    body = sign_up_body()
    assert client.post("/api/account", json=body).status_code == 204
    assert delete_account(client, ip).status_code == 204
    assert client.post("/api/account", json=body).status_code == 204
    assert user_exists(sql, body["email"])


def test_only_the_callers_user_is_deleted(client: TestClient, sql: SqlRunner, ip: str) -> None:
    stranger, stranger_id = new_user(client, sql)
    client.cookies.clear()
    mine, _ = new_user(client, sql)
    assert delete_account(client, ip).status_code == 204
    assert not user_exists(sql, mine)
    assert user_exists(sql, stranger)
    assert len(sessions_of(sql, stranger_id)) == 1


def test_delete_locks_the_user_before_the_sessions_and_the_delete(
    app: FastAPI, client: TestClient, sql: SqlRunner, ip: str
) -> None:
    """AD-4's order: `users FOR UPDATE`, this session re-read, the sessions locked, then the
    user deleted."""
    new_user(client, sql)
    statements: list[str] = []

    def capture(_conn: Any, _cursor: Any, statement: str, *_: Any) -> None:
        statements.append(" ".join(statement.split()).lower())

    engine = app.state.engine.sync_engine
    event.listen(engine, "before_cursor_execute", capture)
    try:
        assert delete_account(client, ip).status_code == 204
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    lock = next(i for i, s in enumerate(statements) if "from users" in s and "for update" in s)
    reread = next(
        i for i, s in enumerate(statements) if s.startswith("select sessions.id from sessions")
    )
    sessions = next(
        i for i, s in enumerate(statements) if "from sessions" in s and "for update" in s
    )
    deletion = next(i for i, s in enumerate(statements) if s.startswith("delete from users"))
    assert lock < reread < sessions < deletion


# --- a wrong password ------------------------------------------------------------------


def test_a_wrong_password_is_refused_and_counted(
    client: TestClient, settings: Settings, sql: SqlRunner, ip: str
) -> None:
    email, user_id = new_user(client, sql)

    response = delete_account(client, ip, {"password": WRONG})

    assert_refusal(
        response,
        403,
        ErrorCode.wrong_password,
        [{"field": "password", "code": "wrong_password"}],
    )
    assert response.json()["message"] == "Feil passord."
    assert user_exists(sql, email)
    assert len(sessions_of(sql, user_id)) == 1
    assert failures(sql, settings, email, ip) == 1
    assert client.get("/api/game").status_code == 200


def test_at_the_limit_a_wrong_password_is_refused_and_the_session_stays(
    limited_client: TestClient, limited: Settings, sql: SqlRunner, ip: str
) -> None:
    """#246: the wrong password that reaches the limit is an ordinary `403`; the session
    stays, and the next attempt here, the right password too, is paused with `429`, as a
    login would be."""
    email, user_id = new_user(limited_client, sql)
    other = device(limited_client, email)
    insert_failures(sql, limited, email, ip, [10 * s for s in range(1, LIMIT)])

    response = delete_account(limited_client, ip, {"password": WRONG})

    assert_refusal(
        response,
        403,
        ErrorCode.wrong_password,
        [{"field": "password", "code": "wrong_password"}],
    )
    assert len(sessions_of(sql, user_id)) == 2
    assert limited_client.get("/api/game").status_code == 200
    assert as_device(limited_client, other, "GET", "/api/game").status_code == 200
    assert_refusal(delete_account(limited_client, ip), 429, ErrorCode.rate_limited, [])
    assert user_exists(sql, email)
    assert limited_client.get("/api/game").status_code == 200
    limited_client.cookies.clear()
    login = {"email": email, "password": PASSWORD, "stay_logged_in": False}
    paused = limited_client.post("/api/session", json=login, headers={"X-Client-IP": ip})
    assert paused.status_code == 429


def test_below_the_limit_a_wrong_password_is_only_refused(
    limited_client: TestClient, limited: Settings, sql: SqlRunner, ip: str
) -> None:
    email, user_id = new_user(limited_client, sql)
    insert_failures(sql, limited, email, ip, [10 * s for s in range(1, LIMIT - 1)])
    response = delete_account(limited_client, ip, {"password": WRONG})
    assert response.status_code == 403
    assert len(sessions_of(sql, user_id)) == 1


def test_failures_spread_wider_than_the_window_are_not_at_the_limit(
    limited_client: TestClient, limited: Settings, sql: SqlRunner, ip: str
) -> None:
    """`limit - 1` earlier failures, the oldest 16 minutes ago: with the new one the newest
    `limit` span more than the 15-minute window, so the answer is only `403`."""
    email, user_id = new_user(limited_client, sql)
    insert_failures(sql, limited, email, ip, [16 * 60] + [10 * s for s in range(1, LIMIT - 1)])
    response = delete_account(limited_client, ip, {"password": WRONG})
    assert_refusal(
        response,
        403,
        ErrorCode.wrong_password,
        [{"field": "password", "code": "wrong_password"}],
    )
    assert len(sessions_of(sql, user_id)) == 1


def test_while_paused_the_answer_is_429_and_the_session_stays(
    limited_client: TestClient,
    limited: Settings,
    sql: SqlRunner,
    ip: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """#246: someone else's failed logins for the address from this network pause it; the
    player's deletion then gets `429 rate_limited`, even with the right password, and stays
    logged in. Nothing is counted or deleted."""
    email, user_id = new_user(limited_client, sql)
    other = device(limited_client, email)
    insert_failures(sql, limited, email, ip, [10 * s for s in range(1, LIMIT + 1)])
    caplog.set_level(logging.INFO)

    response = delete_account(limited_client, ip)

    assert_refusal(response, 429, ErrorCode.rate_limited, [])
    assert user_exists(sql, email)
    assert len(sessions_of(sql, user_id)) == 2
    assert limited_client.get("/api/game").status_code == 200
    assert as_device(limited_client, other, "GET", "/api/game").status_code == 200
    assert failures(sql, limited, email, ip) == LIMIT  # a paused request inserts nothing
    refusals = [r for r in caplog.records if r.getMessage() == "account deletion refused"]
    assert [r.__dict__["code"] for r in refusals] == ["rate_limited"]
    assert not [r for r in caplog.records if r.getMessage() == "password change refused"]


def test_at_the_limit_the_right_password_still_deletes(
    limited_client: TestClient, limited: Settings, sql: SqlRunner, ip: str
) -> None:
    email, _ = new_user(limited_client, sql)
    insert_failures(sql, limited, email, ip, [10 * s for s in range(1, LIMIT)])
    assert delete_account(limited_client, ip).status_code == 204
    assert not user_exists(sql, email)
    assert failures(sql, limited, email, ip) == 0


def test_the_right_password_clears_the_pairs_count(
    client: TestClient, settings: Settings, sql: SqlRunner, ip: str
) -> None:
    email, _ = new_user(client, sql)
    other_ip = unique_ip()
    for _ in range(3):
        assert delete_account(client, ip, {"password": WRONG}).status_code == 403
    assert delete_account(client, other_ip, {"password": WRONG}).status_code == 403
    assert failures(sql, settings, email, ip) == 3

    assert delete_account(client, ip).status_code == 204

    assert not user_exists(sql, email)
    assert failures(sql, settings, email, ip) == 0
    assert failures(sql, settings, email, other_ip) == 1


def test_a_paused_deletion_answers_429_whatever_the_password(
    limited_client: TestClient, limited: Settings, sql: SqlRunner, ip: str
) -> None:
    """#246: while paused, a wrong and a right password get the same `429`, the user is
    kept, and the same session can try again: it was never ended."""
    email, _ = new_user(limited_client, sql)
    insert_failures(sql, limited, email, ip, [10 * s for s in range(1, LIMIT + 1)])
    for body in ({"password": WRONG}, {"password": PASSWORD}):
        response = delete_account(limited_client, ip, body)
        assert_refusal(response, 429, ErrorCode.rate_limited, [])
    assert user_exists(sql, email)
    assert limited_client.get("/api/game").status_code == 200


# --- revoked, missing, malformed ---------------------------------------------------


def test_a_session_revoked_after_the_first_read_is_not_logged_in(
    client: TestClient, sql: SqlRunner, ip: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The session is deleted while bcrypt runs (after step 1, before the user's lock)."""
    email, user_id = new_user(client, sql)
    real = account_api.verify_password

    def revoke_then_verify(password: str, password_hash: str) -> bool:
        sql("DELETE FROM sessions WHERE user_id = :id", id=user_id)
        return real(password, password_hash)

    monkeypatch.setattr(account_api, "verify_password", revoke_then_verify)

    assert_not_logged_in(delete_account(client, ip))
    assert user_exists(sql, email)


@pytest.mark.parametrize(
    ("body", "code"),
    [({}, "missing"), ({"password": None}, "wrong_type"), ({"password": 5}, "wrong_type")],
)
def test_a_missing_or_wrongly_typed_password_is_refused(
    client: TestClient, settings: Settings, sql: SqlRunner, ip: str, body: Any, code: str
) -> None:
    email, _ = new_user(client, sql)
    response = delete_account(client, ip, body)
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": "password", "code": code}])
    assert user_exists(sql, email)
    assert failures(sql, settings, email, ip) == 0


def test_without_a_session_it_is_not_logged_in_and_nothing_is_counted(
    client: TestClient, sql: SqlRunner, ip: str
) -> None:
    before = sql("SELECT count(*) FROM auth_attempts")[0][0]
    response = delete_account(client, ip)
    assert_not_logged_in(response)
    assert "set-cookie" not in response.headers
    assert sql("SELECT count(*) FROM auth_attempts")[0][0] == before


def test_a_logged_out_cookie_is_not_logged_in(client: TestClient, sql: SqlRunner, ip: str) -> None:
    email, _ = new_user(client, sql)
    token = client.cookies.get(SESSION_COOKIE)
    assert client.delete("/api/session").status_code == 204
    client.cookies.set(SESSION_COOKIE, token)
    assert_not_logged_in(delete_account(client, ip))
    assert user_exists(sql, email)


def test_an_expired_session_is_not_logged_in(client: TestClient, sql: SqlRunner, ip: str) -> None:
    email, user_id = new_user(client, sql)
    sql(
        "UPDATE sessions SET expires_at = now() - interval '1 second' WHERE user_id = :id",
        id=user_id,
    )
    assert_not_logged_in(delete_account(client, ip))
    assert user_exists(sql, email)


# --- the pool ----------------------------------------------------------------------


async def test_as_many_deletes_as_the_pool_has_connections_never_stall(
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

            def send(token: str, password: str) -> Any:
                return client.request(
                    "DELETE",
                    "/api/account",
                    json={"password": password},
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


# --- hooks ---------------------------------------------------------------------------


def test_hooks_run_in_order_after_the_delete(
    database_url: str, content: ContentSet, settings: Settings, sql: SqlRunner, ip: str
) -> None:
    order: list[int] = []

    async def later(session: Any, deleted: DeletedUser) -> None:
        order.append(120)

    async def earlier(session: Any, deleted: DeletedUser) -> None:
        order.append(110)

    # The playtest slice's own hook takes order 10, so the test hooks use 110 and 120.
    app = create_app(kernel_with((120, later), (110, earlier)), settings, content)
    with TestClient(app, raise_server_exceptions=False) as client:
        new_user(client, sql)
        assert delete_account(client, ip).status_code == 204
    assert order == [110, 120]


@pytest.mark.parametrize(
    "error",
    [RuntimeError("hook failed"), AppError(ErrorCode.not_logged_in, 401)],
    ids=["RuntimeError", "AppError"],
)
def test_a_raising_hook_rolls_the_deletion_back(
    database_url: str,
    content: ContentSet,
    settings: Settings,
    sql: SqlRunner,
    ip: str,
    error: Exception,
) -> None:
    """An `AppError` too: `get_db` commits on one, so `delete_account` re-raises it as a
    `RuntimeError` and the request session rolls back."""

    async def fail(session: Any, deleted: DeletedUser) -> None:
        raise error

    app = create_app(kernel_with((110, fail)), settings, content)
    with TestClient(app, raise_server_exceptions=False) as client:
        email, user_id = new_user(client, sql)
        response = delete_account(client, ip)
        assert response.status_code == 500
        assert response.json()["code"] == "internal_error"
        assert user_exists(sql, email)
        assert len(sessions_of(sql, user_id)) == 1
        assert client.get("/api/game").status_code == 200


# --- logs ----------------------------------------------------------------------------


def test_no_log_line_holds_the_email_password_or_nickname(
    limited: Settings,
    content: ContentSet,
    sql: SqlRunner,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level(logging.DEBUG)
    ip = unique_ip()
    email = f"Slett.Meg+{uuid.uuid4().hex[:8]}@Eksempel.no"
    nickname = f"Slettnavn{uuid.uuid4().hex[:4]}"
    password = "hemmelig-slette-passord-42"
    wrong = "feil-slette-passord-43"
    with TestClient(create_app(kernel_with(), limited, content)) as client:
        body = sign_up_body(email=email, password=password, nickname=nickname)
        assert client.post("/api/account", json=body).status_code == 204
        user_id = user_row(sql, email.lower()).id
        caplog.clear()
        assert delete_account(client, ip, {"password": wrong}).status_code == 403
        assert delete_account(client, ip, {"password": None}).status_code == 422
        insert_failures(sql, limited, email.lower(), ip, [10 * s for s in range(1, LIMIT)])
        assert delete_account(client, ip, {"password": wrong}).status_code == 429
        other_ip = unique_ip()
        login = {"email": email, "password": password, "stay_logged_in": False}
        again = client.post("/api/session", json=login, headers={"X-Client-IP": other_ip})
        assert again.status_code == 204
        assert delete_account(client, other_ip, {"password": password}).status_code == 204
        assert delete_account(client, other_ip, {"password": password}).status_code == 401

    formatter = JsonFormatter()
    lines = [formatter.format(record) for record in caplog.records]
    lines += [record.getMessage() + repr(record.args) for record in caplog.records]
    lines += capsys.readouterr().out.splitlines()
    for secret in (email, email.lower(), email.lower().split("@")[0], nickname, password, wrong):
        assert not [line for line in lines if secret in line], secret

    assert not [r for r in caplog.records if r.getMessage() == "login refused"]
    refusals = [r for r in caplog.records if r.getMessage() == "account deletion refused"]
    assert [r.__dict__["code"] for r in refusals] == ["wrong_password", "rate_limited"]
    assert refusals[0].__dict__["user_id"] == str(user_id)
    for record in refusals:
        assert set(json.loads(formatter.format(record))) == {
            "ts",
            "level",
            "logger",
            "msg",
            "code",
            "user_id",
        }
    assert [r for r in caplog.records if r.getMessage() == "account deleted"]
