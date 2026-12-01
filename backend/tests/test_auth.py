"""The session check behind `GET /api/game`, the cookie per environment, the network key,
the password hash and the request session (AD-4, AD-10)."""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from starlette.requests import Request
from starlette.types import Message, Receive, Scope, Send

from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from app.shared.api.auth import (
    PLACEHOLDER_NETWORK,
    SESSION_COOKIE,
    client_network,
    hash_password,
    verify_password,
)
from app.shared.api.errors import MESSAGES, AppError, ErrorCode
from app.shared.persistence.db import DbSession, create_null_pool_engine
from app.shared.persistence.models import AuthAttempt
from tests.conftest import SqlRunner
from tests.test_sign_up import cookie_attributes, set_cookie, sign_up_body, user_row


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
