"""`DELETE /api/session` and `DELETE /api/sessions` through the real app on Postgres
(spec 1.4's I/O matrix, logout)."""

import asyncio
import uuid
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event, text

from app.shared.api.auth import SESSION_COOKIE
from app.shared.api.errors import MESSAGES, ErrorCode
from app.shared.persistence.db import create_null_pool_engine
from tests.conftest import SqlRunner
from tests.helpers import (
    PASSWORD,
    cookie_attributes,
    sessions_of,
    set_cookie,
    sign_up_body,
    user_row,
)


def assert_not_logged_in(response: Any) -> None:
    assert response.status_code == 401
    assert response.json() == {
        "code": "not_logged_in",
        "message": MESSAGES[ErrorCode.not_logged_in],
        "state": None,
    }
    assert "set-cookie" not in response.headers


def assert_cleared(response: Any) -> None:
    """Exactly one Set-Cookie: the clear, with the attributes the cookie was set with."""
    header = set_cookie(response)
    assert header.startswith(f'{SESSION_COOKIE}=""') or header.startswith(f"{SESSION_COOKIE}=;")
    attributes = cookie_attributes(header)
    assert attributes["max-age"] == "0"
    assert attributes["path"] == "/"
    assert "httponly" in attributes
    assert attributes["samesite"] == "lax"
    assert "secure" not in attributes  # ci


def device(client: TestClient, email: str) -> dict[str, str]:
    """Another device logged in as `email`: its cookie, to send as a header.

    One TestClient (one event loop) for every device, since the app's pool is bound to
    the loop; the client's own cookie jar is left as it was.
    """
    kept = dict(client.cookies)
    client.cookies.clear()
    response = client.post(
        "/api/session", json={"email": email, "password": PASSWORD, "stay_logged_in": False}
    )
    assert response.status_code == 204
    token = client.cookies[SESSION_COOKIE]
    client.cookies.clear()
    client.cookies.update(kept)
    return {"Cookie": f"{SESSION_COOKIE}={token}"}


def as_device(client: TestClient, cookie: dict[str, str], method: str, path: str) -> Any:
    """A request with only `cookie`, not the client's own."""
    kept = dict(client.cookies)
    client.cookies.clear()
    try:
        return client.request(method, path, headers=cookie)
    finally:
        client.cookies.update(kept)


@pytest.fixture
def user(client: TestClient, sql: SqlRunner) -> Iterator[tuple[str, uuid.UUID]]:
    """A signed-up user; `client` holds its session."""
    body = sign_up_body()
    assert client.post("/api/account", json=body).status_code == 204
    yield body["email"], user_row(sql, body["email"]).id


# --- this device -----------------------------------------------------------------


def test_logout_ends_this_session_only(
    client: TestClient, sql: SqlRunner, user: tuple[str, uuid.UUID]
) -> None:
    email, user_id = user
    other = device(client, email)
    assert len(sessions_of(sql, user_id)) == 2
    response = client.delete("/api/session")

    assert response.status_code == 204
    assert response.content == b""
    assert_cleared(response)
    assert len(sessions_of(sql, user_id)) == 1
    assert_not_logged_in(client.get("/api/game"))
    assert as_device(client, other, "GET", "/api/game").status_code == 200


def test_logout_without_a_session_is_not_logged_in(client: TestClient) -> None:
    assert_not_logged_in(client.delete("/api/session"))
    assert_not_logged_in(client.delete("/api/sessions"))


def test_a_logged_out_cookie_replayed_is_not_logged_in(
    client: TestClient, user: tuple[str, uuid.UUID]
) -> None:
    token = client.cookies.get(SESSION_COOKIE)
    assert client.delete("/api/session").status_code == 204
    client.cookies.set(SESSION_COOKIE, token)
    assert_not_logged_in(client.get("/api/game"))
    assert_not_logged_in(client.delete("/api/session"))


# --- every device ------------------------------------------------------------------


def test_logout_everywhere_ends_every_session_of_the_user_only(
    client: TestClient, sql: SqlRunner, user: tuple[str, uuid.UUID]
) -> None:
    email, user_id = user
    stranger = sign_up_body()
    kept = dict(client.cookies)
    client.cookies.clear()
    assert client.post("/api/account", json=stranger).status_code == 204
    stranger_cookie = {"Cookie": f"{SESSION_COOKIE}={client.cookies[SESSION_COOKIE]}"}
    client.cookies.clear()
    client.cookies.update(kept)
    stranger_id = user_row(sql, stranger["email"]).id
    second, third = device(client, email), device(client, email)
    assert len(sessions_of(sql, user_id)) == 3

    response = client.delete("/api/sessions")

    assert response.status_code == 204
    assert_cleared(response)
    assert sessions_of(sql, user_id) == []
    assert len(sessions_of(sql, stranger_id)) == 1
    assert_not_logged_in(client.get("/api/game"))
    for cookie in (second, third):
        assert_not_logged_in(as_device(client, cookie, "GET", "/api/game"))
    assert as_device(client, stranger_cookie, "GET", "/api/game").status_code == 200


@pytest.mark.parametrize("path", ["/api/session", "/api/sessions"])
def test_a_logout_with_a_slide_due_only_clears_the_cookie(
    client: TestClient, sql: SqlRunner, user: tuple[str, uuid.UUID], path: str
) -> None:
    email, user_id = user
    sql(
        "UPDATE sessions SET last_seen_at = now() - interval '2 minutes' WHERE user_id = :id",
        id=user_id,
    )
    before = user_row(sql, email).last_active_at

    response = client.delete(path)

    assert response.status_code == 204
    assert_cleared(response)  # one Set-Cookie: no re-issue from a slide
    assert user_row(sql, email).last_active_at == before


def _unused_link(client: TestClient, sql: SqlRunner, user_id: uuid.UUID) -> None:
    """Asks for a reset link for the logged-in user, keeping the client's session."""
    email = sql("SELECT email FROM users WHERE id = :id", id=user_id)[0][0]
    assert client.post("/api/password-reset", json={"email": email}).status_code == 200
    assert len(sql("SELECT id FROM reset_links WHERE user_id = :id", id=user_id)) == 1


def test_logout_everywhere_deletes_unused_reset_links(
    client: TestClient, sql: SqlRunner, user: tuple[str, uuid.UUID]
) -> None:
    _, user_id = user
    stranger = sign_up_body()
    kept = dict(client.cookies)
    client.cookies.clear()
    assert client.post("/api/account", json=stranger).status_code == 204
    stranger_id = user_row(sql, stranger["email"]).id
    _unused_link(client, sql, stranger_id)
    client.cookies.clear()
    client.cookies.update(kept)
    _unused_link(client, sql, user_id)

    assert client.delete("/api/sessions").status_code == 204

    assert sql("SELECT id FROM reset_links WHERE user_id = :id", id=user_id) == []
    assert len(sql("SELECT id FROM reset_links WHERE user_id = :id", id=stranger_id)) == 1


def test_logout_this_device_keeps_the_reset_link(
    client: TestClient, sql: SqlRunner, user: tuple[str, uuid.UUID]
) -> None:
    _, user_id = user
    _unused_link(client, sql, user_id)
    assert client.delete("/api/session").status_code == 204
    assert len(sql("SELECT id FROM reset_links WHERE user_id = :id", id=user_id)) == 1


def test_logout_everywhere_locks_the_user_before_deleting(
    app: FastAPI, client: TestClient, sql: SqlRunner, user: tuple[str, uuid.UUID]
) -> None:
    """AD-4's order: `users FOR UPDATE`, then the sessions, then the reset links."""
    _unused_link(client, sql, user[1])
    statements: list[str] = []

    def capture(_conn: Any, _cursor: Any, statement: str, *_: Any) -> None:
        statements.append(" ".join(statement.split()).lower())

    engine = app.state.engine.sync_engine
    event.listen(engine, "before_cursor_execute", capture)
    try:
        assert client.delete("/api/sessions").status_code == 204
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    lock = next(i for i, s in enumerate(statements) if "from users" in s and "for update" in s)
    reread = next(
        i for i, s in enumerate(statements) if s.startswith("select sessions.id from sessions")
    )
    deletion = next(i for i, s in enumerate(statements) if s.startswith("delete from sessions"))
    links = next(i for i, s in enumerate(statements) if s.startswith("delete from reset_links"))
    assert lock < reread < deletion < links


async def _signed_up_with_two_sessions(client: httpx.AsyncClient) -> tuple[str, str, str]:
    """Signs up and logs in once more; returns the email and both session cookies."""
    body = sign_up_body()
    assert (await client.post("/api/account", json=body)).status_code == 204
    first = client.cookies[SESSION_COOKIE]
    client.cookies.clear()
    login = {"email": body["email"], "password": PASSWORD, "stay_logged_in": False}
    assert (await client.post("/api/session", json=login)).status_code == 204
    second = client.cookies[SESSION_COOKIE]
    client.cookies.clear()
    return body["email"], first, second


async def test_concurrent_logouts_everywhere_one_wins(app: FastAPI) -> None:
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            _, first, second = await _signed_up_with_two_sessions(client)
            responses = await asyncio.gather(
                *(
                    client.delete("/api/sessions", headers={"Cookie": f"{SESSION_COOKIE}={token}"})
                    for token in (first, second)
                )
            )
    finally:
        await app.state.engine.dispose()
    statuses = sorted(response.status_code for response in responses)
    assert statuses == [204, 401]
    refused = next(r for r in responses if r.status_code == 401)
    assert refused.json()["code"] == "not_logged_in"


async def test_logout_everywhere_rereads_its_session_after_the_lock(
    app: FastAPI, database_url: str
) -> None:
    """A logout everywhere that waited on the user's lock while another one deleted the
    sessions finds its own session gone, and is `401 not_logged_in` (AD-4)."""
    transport = httpx.ASGITransport(app=app)
    holder = create_null_pool_engine(database_url)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            email, first, _ = await _signed_up_with_two_sessions(client)
            async with holder.connect() as lock:
                transaction = await lock.begin()
                user_id = await lock.scalar(
                    text("SELECT id FROM users WHERE email = :email FOR UPDATE"), {"email": email}
                )
                request = asyncio.create_task(
                    client.delete("/api/sessions", headers={"Cookie": f"{SESSION_COOKIE}={first}"})
                )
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
    finally:
        await holder.dispose()
        await app.state.engine.dispose()
    assert response.status_code == 401
    assert response.json()["code"] == "not_logged_in"
    assert "set-cookie" not in response.headers
