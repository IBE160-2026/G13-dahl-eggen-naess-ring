"""The session check behind `GET /api/game`, the cookie per environment, the network key,
the password hash and the request session (AD-4, AD-10)."""

import asyncio
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from starlette.requests import Request
from starlette.types import Message, Receive, Scope, Send

from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from app.shared.api.auth import (
    PLACEHOLDER_NETWORK,
    SESSION_COOKIE,
    CurrentSession,
    client_network,
    hash_password,
    verify_password,
)
from app.shared.api.errors import MESSAGES, AppError, ErrorCode
from app.shared.persistence.db import DbSession, create_null_pool_engine
from app.shared.persistence.models import AuthAttempt
from tests.conftest import SqlRunner
from tests.helpers import cookie_attributes, set_cookie, sign_up_body, start_body, user_row


def assert_not_logged_in(response) -> None:  # type: ignore[no-untyped-def]
    assert response.status_code == 401
    assert response.json() == {
        "code": "not_logged_in",
        "message": MESSAGES[ErrorCode.not_logged_in],
        "state": None,
    }


def signed_up(client: TestClient, sql: SqlRunner) -> uuid.UUID:
    """Signs up through the client (which keeps the cookie) and returns the session id."""
    body = sign_up_body()
    assert client.post("/api/account", json=body).status_code == 204
    user = user_row(sql, body["email"])
    (session_id,) = sql("SELECT id FROM sessions WHERE user_id = :id", id=user.id)[0]
    return session_id


# --- the session check -------------------------------------------------------


def test_no_cookie_is_not_logged_in(client: TestClient) -> None:
    assert_not_logged_in(client.get("/api/game"))


@pytest.mark.parametrize(
    "token",
    [
        "not-a-jwt",
        jwt.encode({"sid": str(uuid.uuid4()), "exp": 9999999999}, "x" * 32, algorithm="HS256"),
    ],
    ids=["garbage", "other-secret"],
)
def test_bad_jwt_is_not_logged_in(client: TestClient, token: str) -> None:
    client.cookies.set(SESSION_COOKIE, token)
    assert_not_logged_in(client.get("/api/game"))


def test_jwt_without_sid_or_expired_is_not_logged_in(
    client: TestClient, settings: Settings, sql: SqlRunner
) -> None:
    session_id = signed_up(client, sql)
    secret = settings.jwt_secret
    past = datetime.now(UTC) - timedelta(minutes=1)
    for claims in (
        {"exp": 9999999999},
        {"sid": str(session_id)},
        {"sid": str(session_id), "exp": past},
        {"sid": "not-a-uuid", "exp": 9999999999},
    ):
        client.cookies.clear()
        client.cookies.set(SESSION_COOKIE, jwt.encode(claims, secret, algorithm="HS256"))
        assert_not_logged_in(client.get("/api/game"))


def test_deleted_session_row_is_not_logged_in(client: TestClient, sql: SqlRunner) -> None:
    session_id = signed_up(client, sql)
    assert client.get("/api/game").status_code == 200
    sql("DELETE FROM sessions WHERE id = :id", id=session_id)
    assert_not_logged_in(client.get("/api/game"))


def test_expired_session_row_is_not_logged_in(client: TestClient, sql: SqlRunner) -> None:
    session_id = signed_up(client, sql)
    sql(
        "UPDATE sessions SET expires_at = now() - interval '1 second' WHERE id = :id",
        id=session_id,
    )
    assert_not_logged_in(client.get("/api/game"))


def test_deleting_the_user_cascades_to_its_sessions(client: TestClient, sql: SqlRunner) -> None:
    session_id = signed_up(client, sql)
    sql("DELETE FROM users WHERE id = (SELECT user_id FROM sessions WHERE id = :id)", id=session_id)
    assert sql("SELECT count(*) FROM sessions WHERE id = :id", id=session_id)[0][0] == 0
    assert_not_logged_in(client.get("/api/game"))


# --- the slide (FR-5, AD-10) ----------------------------------------------------


def _session(sql: SqlRunner, session_id: uuid.UUID):  # type: ignore[no-untyped-def]
    return sql(
        "SELECT s.*, u.last_active_at FROM sessions s JOIN users u ON u.id = s.user_id"
        " WHERE s.id = :id",
        id=session_id,
    )[0]


@pytest.mark.parametrize(("stay", "lifetime"), [(False, timedelta(minutes=30)), (True, None)])
def test_a_request_a_minute_after_the_last_slides_the_session(
    client: TestClient, settings: Settings, sql: SqlRunner, stay: bool, lifetime: timedelta | None
) -> None:
    body = sign_up_body(stay_logged_in=stay)
    assert client.post("/api/account", json=body).status_code == 204
    (session_id,) = sql(
        "SELECT id FROM sessions WHERE user_id = :id", id=user_row(sql, body["email"]).id
    )[0]
    sql(
        "UPDATE sessions SET last_seen_at = now() - interval '2 minutes',"
        " expires_at = now() + interval '5 minutes' WHERE id = :id",
        id=session_id,
    )
    sql(
        "UPDATE users SET last_active_at = now() - interval '2 minutes'"
        " WHERE id = (SELECT user_id FROM sessions WHERE id = :id)",
        id=session_id,
    )
    before = datetime.now(UTC)

    response = client.get("/api/game")

    after = datetime.now(UTC)
    assert response.status_code == 200
    row = _session(sql, session_id)
    assert before <= row.last_seen_at <= after
    assert row.last_active_at == row.last_seen_at
    expected = lifetime or timedelta(days=30)
    assert row.expires_at - row.last_seen_at == expected

    header = set_cookie(response)
    attributes = cookie_attributes(header)
    assert "httponly" in attributes and attributes["samesite"] == "lax"
    assert attributes.get("max-age") == (None if not stay else str(30 * 24 * 60 * 60))
    token = header.split(";")[0].split("=", 1)[1]
    claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    assert claims["sid"] == str(session_id)
    assert claims["exp"] == int(row.expires_at.timestamp())


def test_a_request_within_a_minute_writes_nothing(client: TestClient, sql: SqlRunner) -> None:
    session_id = signed_up(client, sql)
    sql(
        "UPDATE sessions SET last_seen_at = now() - interval '10 seconds' WHERE id = :id",
        id=session_id,
    )
    before = _session(sql, session_id)

    response = client.get("/api/game")

    assert response.status_code == 200
    assert "set-cookie" not in response.headers
    after = _session(sql, session_id)
    assert after.last_seen_at == before.last_seen_at
    assert after.expires_at == before.expires_at
    assert after.last_active_at == before.last_active_at


def test_an_idle_unticked_session_ends(client: TestClient, sql: SqlRunner) -> None:
    session_id = signed_up(client, sql)
    sql(
        "UPDATE sessions SET last_seen_at = now() - interval '31 minutes',"
        " expires_at = now() - interval '1 minute' WHERE id = :id",
        id=session_id,
    )
    before = _session(sql, session_id)
    assert_not_logged_in(client.get("/api/game"))
    assert _session(sql, session_id).last_active_at == before.last_active_at


def test_the_slide_keeps_a_session_alive_past_its_first_expiry(
    client: TestClient, sql: SqlRunner
) -> None:
    session_id = signed_up(client, sql)
    for _ in range(2):
        sql(
            "UPDATE sessions SET last_seen_at = now() - interval '29 minutes',"
            " expires_at = now() + interval '1 minute' WHERE id = :id",
            id=session_id,
        )
        assert client.get("/api/game").status_code == 200
    row = _session(sql, session_id)
    assert row.expires_at - row.last_seen_at == timedelta(minutes=30)


def _slide_due(sql: SqlRunner, session_id: uuid.UUID) -> None:
    sql(
        "UPDATE sessions SET last_seen_at = now() - interval '2 minutes',"
        " expires_at = now() + interval '5 minutes' WHERE id = :id",
        id=session_id,
    )


def test_a_refused_game_action_after_a_slide_keeps_the_refreshed_cookie(
    client: TestClient, settings: Settings, sql: SqlRunner
) -> None:
    """The slide is committed with an `AppError` refusal, so the refusal must carry the
    cookie with the new `exp` (#184)."""
    session_id = signed_up(client, sql)
    unslid = client.post("/api/game/actions", json=start_body("v0"))
    # No slide due: the refusal carries no cookie.
    assert unslid.status_code == 409
    assert "set-cookie" not in unslid.headers
    expected = unslid.json()
    _slide_due(sql, session_id)

    response = client.post("/api/game/actions", json=start_body("v0"))

    assert response.status_code == 409
    assert response.json() == expected
    assert response.json()["code"] == "game_changed"
    assert len(response.headers.get_list("set-cookie")) == 1
    row = _session(sql, session_id)
    assert row.expires_at - row.last_seen_at == timedelta(minutes=30)
    token = set_cookie(response).split(";")[0].split("=", 1)[1]
    claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    assert claims["sid"] == str(session_id)
    assert claims["exp"] == int(row.expires_at.timestamp())


def test_a_not_logged_in_after_a_slide_carries_no_cookie(app: FastAPI, sql: SqlRunner) -> None:
    """A route that slides the session and then answers `401 not_logged_in` must not hand
    the client a fresh cookie for a session it refused (#184)."""

    async def slide_then_refuse(session: CurrentSession) -> None:
        raise AppError(ErrorCode.not_logged_in, 401)

    app.add_api_route("/api/test-slide-refuse", slide_then_refuse, methods=["POST"])
    with TestClient(app, raise_server_exceptions=False) as client:
        session_id = signed_up(client, sql)
        _slide_due(sql, session_id)
        before = _session(sql, session_id)

        response = client.post("/api/test-slide-refuse")

    assert_not_logged_in(response)
    assert "set-cookie" not in response.headers
    # The slide itself ran and was committed with the refusal.
    assert _session(sql, session_id).last_seen_at > before.last_seen_at


def test_a_validation_error_after_a_slide_rolls_it_back_and_sets_no_cookie(
    client: TestClient, sql: SqlRunner
) -> None:
    session_id = signed_up(client, sql)
    _slide_due(sql, session_id)
    before = _session(sql, session_id)

    response = client.post("/api/game/actions", json={"month": 1})

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_input"
    assert "set-cookie" not in response.headers
    after = _session(sql, session_id)
    assert after.last_seen_at == before.last_seen_at
    assert after.expires_at == before.expires_at


def test_a_slide_locks_the_user_before_writing_either_row(
    app: FastAPI, client: TestClient, sql: SqlRunner
) -> None:
    """AD-4's order: `users FOR UPDATE`, the session re-read, then the two updates."""
    session_id = signed_up(client, sql)
    sql(
        "UPDATE sessions SET last_seen_at = now() - interval '2 minutes' WHERE id = :id",
        id=session_id,
    )
    statements: list[str] = []

    def capture(_conn: Any, _cursor: Any, statement: str, *_: Any) -> None:
        statements.append(" ".join(statement.split()).lower())

    engine = app.state.engine.sync_engine
    event.listen(engine, "before_cursor_execute", capture)
    try:
        assert client.get("/api/game").status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    lock = next(i for i, s in enumerate(statements) if "from users" in s and "for update" in s)
    reread = next(
        i for i, s in enumerate(statements) if s.startswith("select sessions.id from sessions")
    )
    users = next(i for i, s in enumerate(statements) if s.startswith("update users"))
    sessions = next(i for i, s in enumerate(statements) if s.startswith("update sessions"))
    assert lock < reread < users < sessions


async def test_a_slide_whose_session_ends_meanwhile_is_not_logged_in(
    app: FastAPI, database_url: str
) -> None:
    """A slide that waited on the user's lock while a logout everywhere deleted the
    sessions writes nothing and is `401 not_logged_in` (AD-4)."""
    transport = httpx.ASGITransport(app=app)
    holder = create_null_pool_engine(database_url)
    body = sign_up_body()
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            assert (await client.post("/api/account", json=body)).status_code == 204
            async with holder.connect() as lock:
                transaction = await lock.begin()
                user_id = await lock.scalar(
                    text("SELECT id FROM users WHERE email = :email"), {"email": body["email"]}
                )
                await lock.execute(
                    text(
                        "UPDATE sessions SET last_seen_at = now() - interval '2 minutes'"
                        " WHERE user_id = :id"
                    ),
                    {"id": user_id},
                )
                await transaction.commit()
                before = await lock.scalar(
                    text("SELECT last_active_at FROM users WHERE id = :id"), {"id": user_id}
                )
                await lock.commit()

                transaction = await lock.begin()
                await lock.execute(
                    text("SELECT id FROM users WHERE id = :id FOR UPDATE"), {"id": user_id}
                )
                request = asyncio.create_task(client.get("/api/game"))
                # Wait until the request is blocked on the user's row lock.
                for _ in range(200):
                    waiting = await holder.connect()
                    try:
                        blocked = await waiting.scalar(
                            text(
                                "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type"
                                " = 'Lock' AND query ILIKE '%FROM users%FOR UPDATE%'"
                                " AND pid <> pg_backend_pid()"
                            )
                        )
                    finally:
                        await waiting.close()
                    if blocked:
                        break
                    await asyncio.sleep(0.02)
                else:
                    pytest.fail("the request never waited on the user's lock")
                await lock.execute(
                    text("DELETE FROM sessions WHERE user_id = :id"), {"id": user_id}
                )
                await transaction.commit()
                response = await request
                after = await lock.scalar(
                    text("SELECT last_active_at FROM users WHERE id = :id"), {"id": user_id}
                )
    finally:
        await holder.dispose()
        await app.state.engine.dispose()
    assert_not_logged_in(response)
    assert "set-cookie" not in response.headers
    assert after == before


# --- the cookie per environment ------------------------------------------------


def _app_in(app_env: str, database_url: str) -> FastAPI:
    extra: dict[str, str] = {}
    if app_env == "local":
        extra = {"public_base_url": "http://localhost:8080"}
    if app_env == "playtest":
        extra = {
            "public_base_url": "https://lifemode.example",
            "jwt_secret": "j" * 32,
            "hash_secret": "h" * 32,
        }
    settings = Settings(app_env=app_env, database_url=database_url, **extra)  # type: ignore[arg-type]
    return create_app(build_kernel(), settings)


@pytest.mark.parametrize(
    ("app_env", "secure"), [("local", False), ("ci", False), ("playtest", True)]
)
def test_cookie_is_secure_only_outside_local_and_ci(
    database_url: str, app_env: str, secure: bool
) -> None:
    with TestClient(_app_in(app_env, database_url)) as client:
        response = client.post(
            "/api/account", json=sign_up_body(), headers={"X-Client-IP": "192.0.2.7"}
        )
    assert response.status_code == 204
    attributes = cookie_attributes(set_cookie(response))
    assert ("secure" in attributes) is secure
    assert "httponly" in attributes
    assert attributes["samesite"] == "lax"


def test_playtest_without_client_ip_is_internal_error(database_url: str) -> None:
    with TestClient(_app_in("playtest", database_url), raise_server_exceptions=False) as client:
        response = client.post("/api/account", json=sign_up_body())
    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"


# --- the network --------------------------------------------------------------


def _request(headers: dict[str, str]) -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in headers.items()]
    return Request({"type": "http", "headers": raw})


@pytest.fixture
def ci_settings() -> Settings:
    return Settings(app_env="ci", database_url="postgresql://u:p@h/db")  # type: ignore[call-arg]


@pytest.mark.parametrize(
    ("header", "network"),
    [
        ("203.0.113.9", "net:203.0.113.9"),
        (" 203.0.113.9 ", "net:203.0.113.9"),
        ("2001:db8:a:b:1:2:3:4", "net:2001:db8:a:b::/64"),
        ("2001:db8:a:b::ffff", "net:2001:db8:a:b::/64"),
        ("::ffff:203.0.113.9", "net:203.0.113.9"),
    ],
)
def test_network_is_the_ipv4_address_or_the_ipv6_slash_64(
    ci_settings: Settings, header: str, network: str
) -> None:
    assert client_network(_request({"X-Client-IP": header}), ci_settings) == network


@pytest.mark.parametrize("headers", [{}, {"X-Client-IP": ""}, {"X-Client-IP": "not-an-ip"}])
def test_without_a_usable_header_local_and_ci_use_the_placeholder(
    ci_settings: Settings, headers: dict[str, str]
) -> None:
    assert client_network(_request(headers), ci_settings) == PLACEHOLDER_NETWORK


def test_forwarding_headers_are_never_read(ci_settings: Settings) -> None:
    forged = {"X-Forwarded-For": "198.51.100.1", "X-Real-IP": "198.51.100.2"}
    assert client_network(_request(forged), ci_settings) == PLACEHOLDER_NETWORK
    with_caddy = forged | {"X-Client-IP": "203.0.113.9"}
    assert client_network(_request(with_caddy), ci_settings) == "net:203.0.113.9"


# --- passwords -------------------------------------------------------------------


def test_password_hash_covers_more_than_bcrypts_72_bytes() -> None:
    long = "å" * 100  # 200 bytes
    hashed = hash_password(long)
    assert verify_password(long, hashed)
    assert not verify_password("å" * 99 + "a", hashed)


# --- the request session ---------------------------------------------------------


@pytest.fixture
def probe_client(app: FastAPI) -> Iterator[TestClient]:
    """Routes that write an attempt row, then succeed, refuse or crash."""

    async def write(db: DbSession, outcome: str, key: str) -> None:
        db.add(AuthAttempt(kind="probe", network_key=key, created_at=datetime.now(UTC)))
        await db.flush()
        if outcome == "refuse":
            raise AppError(ErrorCode.invalid_input, 422, [])
        if outcome == "crash":
            raise RuntimeError("boom")

    app.add_api_route("/api/test-db/{outcome}/{key}", write, methods=["POST"])
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


@pytest.mark.parametrize(
    ("outcome", "status", "kept"), [("ok", 200, 1), ("refuse", 422, 1), ("crash", 500, 0)]
)
def test_request_session_commits_on_success_and_refusal_only(
    probe_client: TestClient, sql: SqlRunner, outcome: str, status: int, kept: int
) -> None:
    key = uuid.uuid4().hex
    assert probe_client.post(f"/api/test-db/{outcome}/{key}").status_code == status
    rows = sql("SELECT count(*) FROM auth_attempts WHERE network_key = :key", key=key)
    assert rows[0][0] == kept


def test_sign_up_is_committed_before_the_response_starts(app: FastAPI, database_url: str) -> None:
    """`DbSession` uses `scope="function"`, so a client that sees the 204 also sees the
    session row: `/hjem`'s first `GET /api/game` follows straight after it (AD-4)."""
    body = sign_up_body()
    seen: list[int] = []

    async def wrapped(scope: Scope, receive: Receive, send: Send) -> None:
        async def watch(message: Message) -> None:
            if message["type"] == "http.response.start" and scope["path"] == "/api/account":
                engine = create_null_pool_engine(database_url)
                try:
                    async with engine.connect() as connection:
                        count = await connection.scalar(
                            text(
                                "SELECT count(*) FROM sessions s JOIN users u"
                                " ON u.id = s.user_id WHERE u.email = :email"
                            ),
                            {"email": body["email"]},
                        )
                finally:
                    await engine.dispose()
                seen.append(int(count or 0))
            await send(message)

        await app(scope, receive, watch)

    with TestClient(wrapped) as client:
        assert client.post("/api/account", json=body).status_code == 204
    assert seen == [1]
