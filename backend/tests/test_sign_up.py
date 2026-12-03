"""`POST /api/account` through the real app on Postgres (spec 1.3's I/O matrix, backend side).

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
from sqlalchemy import text

from app.features.account import api as account_api
from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from app.shared.api.auth import hmac_key, verify_password
from app.shared.api.errors import ErrorCode
from app.shared.api.logging import JsonFormatter
from app.shared.persistence.db import create_app_engine, create_null_pool_engine
from tests.conftest import TEST_SIGN_UP_LIMIT, SqlRunner
from tests.helpers import (
    NICKNAME,
    PASSWORD,
    assert_refusal,
    cookie_attributes,
    sessions_of,
    set_cookie,
    sign_up_body,
    unique_ip,
    user_row,
)

# --- success -----------------------------------------------------------------


def test_sign_up_creates_user_and_session_with_a_browser_session_cookie(
    client: TestClient, sql: SqlRunner
) -> None:
    body = sign_up_body()
    response = client.post("/api/account", json=body)

    assert response.status_code == 204
    assert response.content == b""
    attributes = cookie_attributes(set_cookie(response))
    assert "httponly" in attributes
    assert attributes["samesite"] == "lax"
    assert attributes["path"] == "/"
    assert "max-age" not in attributes and "expires" not in attributes
    assert "secure" not in attributes  # ci

    user = user_row(sql, body["email"])
    assert user.nickname == NICKNAME
    assert user.password_hash.startswith("$2b$")
    assert verify_password(PASSWORD, user.password_hash)
    assert not verify_password(PASSWORD + "x", user.password_hash)
    assert user.last_active_at == user.created_at

    (session,) = sessions_of(sql, user.id)
    assert session.stay_logged_in is False
    assert session.created_at == session.last_seen_at == user.created_at
    assert (session.expires_at - session.created_at).total_seconds() == 30 * 60

    game = client.get("/api/game")
    assert game.status_code == 200
    assert game.json()["state"]["status"] == "none"
    assert game.json()["state"]["nickname"] == NICKNAME


def test_stay_logged_in_lasts_thirty_days(client: TestClient, sql: SqlRunner) -> None:
    body = sign_up_body(stay_logged_in=True)
    response = client.post("/api/account", json=body)

    assert response.status_code == 204
    attributes = cookie_attributes(set_cookie(response))
    assert attributes["max-age"] == str(30 * 24 * 60 * 60)
    (session,) = sessions_of(sql, user_row(sql, body["email"]).id)
    assert session.stay_logged_in is True
    assert (session.expires_at - session.created_at).days == 30
    assert client.get("/api/game").status_code == 200


def test_email_is_normalized_keeping_dots_and_tags(client: TestClient, sql: SqlRunner) -> None:
    tag = uuid.uuid4().hex[:8]
    response = client.post("/api/account", json=sign_up_body(email=f"  Ola.Nord+{tag}@Eks.NO "))
    assert response.status_code == 204
    user_row(sql, f"ola.nord+{tag}@eks.no")


def test_boundary_lengths_are_accepted(client: TestClient, sql: SqlRunner) -> None:
    body = sign_up_body(password=" " * 8 + "x" * 120, nickname="  " + "Å" * 16 + "  ")
    assert client.post("/api/account", json=body).status_code == 204
    user = user_row(sql, body["email"])
    assert user.nickname == "Å" * 16
    assert verify_password(" " * 8 + "x" * 120, user.password_hash)  # never trimmed


def test_short_password_of_spaces_is_kept_as_typed(client: TestClient) -> None:
    response = client.post("/api/account", json=sign_up_body(password=" " * 8))
    assert response.status_code == 204


def test_combining_letters_are_stored_as_nfc(client: TestClient, sql: SqlRunner) -> None:
    body = sign_up_body(nickname="Bjo\u0308rn")
    assert client.post("/api/account", json=body).status_code == 204
    assert user_row(sql, body["email"]).nickname == "Björn"


def test_nfc_comes_before_counting(client: TestClient) -> None:
    # 16 letters typed as 32 code points (a + combining ring above).
    nickname = "a\u030a" * 16
    assert client.post("/api/account", json=sign_up_body(nickname=nickname)).status_code == 204


def test_no_email_is_sent(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    assert client.post("/api/account", json=sign_up_body()).status_code == 204
    assert not [r for r in caplog.records if "email" in r.name or "mail" in r.getMessage()]


# --- refusals ----------------------------------------------------------------


def test_address_taken_is_email_in_use(client: TestClient, sql: SqlRunner) -> None:
    tag = uuid.uuid4().hex[:8]
    first = sign_up_body(email=f"ola+x{tag}@eks.no")
    assert client.post("/api/account", json=first).status_code == 204
    user_id = user_row(sql, first["email"]).id

    second = client.post(
        "/api/account", json=sign_up_body(email=f" Ola+X{tag.upper()}@Eks.no ", nickname="Kari")
    )
    assert_refusal(
        second, 409, ErrorCode.email_in_use, [{"field": "email", "code": "email_in_use"}]
    )
    assert user_row(sql, first["email"]).nickname == NICKNAME
    assert len(sessions_of(sql, user_id)) == 1


def test_several_invalid_fields_come_at_once(client: TestClient, sql: SqlRunner) -> None:
    before = sql("SELECT count(*) FROM users")[0][0]
    response = client.post(
        "/api/account", json=sign_up_body(email="ola@", password="x" * 7, nickname="a")
    )
    assert_refusal(
        response,
        422,
        ErrorCode.invalid_input,
        [
            {"field": "email", "code": "invalid_email"},
            {"field": "password", "code": "too_short"},
            {"field": "nickname", "code": "too_short"},
        ],
    )
    assert sql("SELECT count(*) FROM users")[0][0] == before


def test_too_long_nickname_and_password(client: TestClient) -> None:
    response = client.post(
        "/api/account", json=sign_up_body(password="x" * 129, nickname=" " + "a" * 17 + " ")
    )
    assert_refusal(
        response,
        422,
        ErrorCode.invalid_input,
        [{"field": "password", "code": "too_long"}, {"field": "nickname", "code": "too_long"}],
    )


@pytest.mark.parametrize("nickname", ["Ola!", "Ola_Nord", "Ola\tNord", "😀😀"])
def test_bad_nickname_characters(client: TestClient, nickname: str) -> None:
    response = client.post("/api/account", json=sign_up_body(nickname=nickname))
    assert_refusal(
        response, 422, ErrorCode.invalid_input, [{"field": "nickname", "code": "invalid_chars"}]
    )


@pytest.mark.parametrize(
    "email",
    [
        "ola",
        "ola@eks",
        "@eks.no",
        "ola@.no",
        "ola@eks.",
        "o la@eks.no",
        "a@b@eks.no",
        "ola\u0000@eks.no",  # Postgres can't store NUL: a refusal, not a 500
    ],
)
def test_invalid_email(client: TestClient, email: str) -> None:
    response = client.post("/api/account", json=sign_up_body(email=email))
    assert_refusal(
        response, 422, ErrorCode.invalid_input, [{"field": "email", "code": "invalid_email"}]
    )


FIELDS = ["email", "password", "nickname", "stay_logged_in"]


@pytest.mark.parametrize("field", FIELDS)
def test_omitted_field_is_missing(client: TestClient, field: str) -> None:
    body = sign_up_body()
    del body[field]
    response = client.post("/api/account", json=body)
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": field, "code": "missing"}])


@pytest.mark.parametrize("field", FIELDS)
def test_null_field_is_wrong_type(client: TestClient, field: str) -> None:
    response = client.post("/api/account", json=sign_up_body(**{field: None}))
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": field, "code": "wrong_type"}])


@pytest.mark.parametrize(
    ("field", "value"),
    [("email", 5), ("password", 12345678), ("nickname", ["Mak"]), ("stay_logged_in", "true")],
)
def test_other_json_type_is_wrong_type(client: TestClient, field: str, value: Any) -> None:
    response = client.post("/api/account", json=sign_up_body(**{field: value}))
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": field, "code": "wrong_type"}])


# --- the per-network limit ---------------------------------------------------


@pytest.fixture
def limited_client(database_url: str) -> Iterator[TestClient]:
    settings = Settings(  # type: ignore[call-arg]
        app_env="ci", database_url=database_url, sign_up_limit_per_hour=3
    )
    with TestClient(create_app(build_kernel(), settings)) as client:
        yield client


def test_limit_refuses_above_the_hourly_count(
    limited_client: TestClient, sql: SqlRunner, settings: Settings
) -> None:
    ip = unique_ip()
    headers = {"X-Client-IP": ip}
    # Refused requests use the budget too: the limit counts requests, not accounts.
    first = limited_client.post("/api/account", json=sign_up_body(nickname="a"), headers=headers)
    assert first.status_code == 422
    for _ in range(2):
        response = limited_client.post("/api/account", json=sign_up_body(), headers=headers)
        assert response.status_code == 204

    refused = limited_client.post("/api/account", json=sign_up_body(), headers=headers)
    assert_refusal(refused, 429, ErrorCode.rate_limited, [])

    # Every request was counted, the refused one included, under the HMAC of the network.
    key = hmac_key(settings, f"net:{ip}")
    rows = sql("SELECT * FROM auth_attempts WHERE network_key = :key", key=key)
    assert len(rows) == 4
    assert {row.kind for row in rows} == {"sign_up"}
    assert {row.address_key for row in rows} == {None}
    stored = sql("SELECT string_agg(auth_attempts::text, ' ') FROM auth_attempts")[0][0]
    assert ip not in stored

    # Another network still gets in.
    other = limited_client.post(
        "/api/account", json=sign_up_body(), headers={"X-Client-IP": unique_ip()}
    )
    assert other.status_code == 204


def test_limit_ignores_attempts_older_than_an_hour(
    limited_client: TestClient, sql: SqlRunner, settings: Settings
) -> None:
    ip = unique_ip()
    key = hmac_key(settings, f"net:{ip}")
    for _ in range(3):
        sql(
            "INSERT INTO auth_attempts (kind, network_key, created_at)"
            " VALUES ('sign_up', :key, now() - interval '61 minutes')",
            key=key,
        )
    response = limited_client.post("/api/account", json=sign_up_body(), headers={"X-Client-IP": ip})
    assert response.status_code == 204


def test_an_ipv6_slash_64_is_one_network(limited_client: TestClient) -> None:
    prefix = f"2001:db8:{uuid.uuid4().int % 65535:x}:1"
    for host in ("1", "2", "ffff"):
        response = limited_client.post(
            "/api/account",
            json=sign_up_body(nickname="a"),
            headers={"X-Client-IP": f"{prefix}::{host}"},
        )
        assert response.status_code == 422
    refused = limited_client.post(
        "/api/account", json=sign_up_body(), headers={"X-Client-IP": f"{prefix}::abcd"}
    )
    assert refused.status_code == 429


async def test_concurrent_sign_ups_from_one_network_respect_the_limit(
    database_url: str, settings: Settings
) -> None:
    """The advisory lock keeps count-then-insert exact when requests arrive at once."""
    limited = Settings(  # type: ignore[call-arg]
        app_env="ci", database_url=database_url, sign_up_limit_per_hour=3
    )
    app = create_app(build_kernel(), limited)
    ip = unique_ip()
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            responses = await asyncio.gather(
                *(
                    client.post("/api/account", json=sign_up_body(), headers={"X-Client-IP": ip})
                    for _ in range(6)
                )
            )
        engine = create_null_pool_engine(database_url)
        try:
            async with engine.connect() as connection:
                attempts = await connection.scalar(
                    text("SELECT count(*) FROM auth_attempts WHERE network_key = :key"),
                    {"key": hmac_key(limited, f"net:{ip}")},
                )
        finally:
            await engine.dispose()
    finally:
        await app.state.engine.dispose()

    statuses = sorted(response.status_code for response in responses)
    assert statuses == [204, 204, 204, 429, 429, 429]
    assert attempts == 6


async def _lock_and_attempts(database_url: str, key: str) -> tuple[bool, int]:
    """From another connection: is the network's lock free, and how many attempts
    are committed for it?"""
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.begin() as connection:
            free = await connection.scalar(
                text("SELECT pg_try_advisory_xact_lock(hashtext(:key))"), {"key": key}
            )
            attempts = await connection.scalar(
                text("SELECT count(*) FROM auth_attempts WHERE network_key = :key"),
                {"key": key},
            )
        return bool(free), int(attempts or 0)
    finally:
        await engine.dispose()


def test_the_attempt_is_committed_and_the_lock_released_before_bcrypt(
    client: TestClient, settings: Settings, database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A class on one network mustn't queue behind bcrypt holding pool connections (FR-1)."""
    ip = unique_ip()
    key = hmac_key(settings, f"net:{ip}")
    seen: list[tuple[bool, int]] = []
    real_hash = account_api.hash_password

    def hash_and_probe(password: str) -> str:
        # Runs in the worker thread, which has no event loop of its own.
        seen.append(asyncio.run(_lock_and_attempts(database_url, key)))
        return real_hash(password)

    monkeypatch.setattr(account_api, "hash_password", hash_and_probe)
    response = client.post("/api/account", json=sign_up_body(), headers={"X-Client-IP": ip})

    assert response.status_code == 204
    assert seen == [(True, 1)]


def test_database_errors_never_carry_the_bound_values() -> None:
    """A failed insert's traceback would otherwise hold the email, nickname and hash (NFR-3)."""
    engine = create_app_engine("postgresql+asyncpg://u:p@localhost/x", pool_size=1)
    assert engine.sync_engine.hide_parameters is True


def test_lengths_and_session_lifetimes_come_from_settings(
    database_url: str, sql: SqlRunner
) -> None:
    custom = Settings(  # type: ignore[call-arg]
        app_env="ci",
        database_url=database_url,
        sign_up_limit_per_hour=TEST_SIGN_UP_LIMIT,
        password_min_length=12,
        nickname_max_length=4,
        session_idle_minutes=5,
        session_stay_days=2,
    )
    with TestClient(create_app(build_kernel(), custom)) as client:
        refused = client.post(
            "/api/account", json=sign_up_body(password="x" * 11, nickname="Kalle")
        )
        assert_refusal(
            refused,
            422,
            ErrorCode.invalid_input,
            [{"field": "password", "code": "too_short"}, {"field": "nickname", "code": "too_long"}],
        )

        for stay, lifetime, max_age in ((False, 5 * 60, None), (True, 2 * 86400, "172800")):
            body = sign_up_body(password="x" * 12, nickname="Kari", stay_logged_in=stay)
            response = client.post("/api/account", json=body)
            assert response.status_code == 204
            assert cookie_attributes(set_cookie(response)).get("max-age") == max_age
            (session,) = sessions_of(sql, user_row(sql, body["email"]).id)
            assert (session.expires_at - session.created_at).total_seconds() == lifetime


# --- logs ----------------------------------------------------------------------


def test_no_log_line_holds_email_password_or_nickname(
    app: FastAPI, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    caplog.set_level(logging.DEBUG)
    email = f"Logg.Sjekk+{uuid.uuid4().hex[:8]}@Eksempel.no"
    secrets = [
        email,
        email.lower(),
        email.lower().split("@")[0],
        "hemmelig-passord-123",
        "Sjekkenavn",
    ]
    body = sign_up_body(email=email, password=secrets[3], nickname=secrets[4])
    with TestClient(app) as client:
        assert client.post("/api/account", json=body).status_code == 204
        assert client.post("/api/account", json=body).status_code == 409
        bad = dict(body, password="kort", nickname="Sjekkenavn!")
        assert client.post("/api/account", json=bad).status_code == 422

    formatter = JsonFormatter()
    lines = [formatter.format(record) for record in caplog.records]
    lines += [record.getMessage() + repr(record.args) for record in caplog.records]
    lines += capsys.readouterr().out.splitlines()
    for secret in secrets:
        assert not [line for line in lines if secret in line], secret

    refusals = [r for r in caplog.records if r.getMessage() == "sign-up refused"]
    assert [r.__dict__["code"] for r in refusals] == ["email_in_use", "invalid_input"]
    for record in refusals:
        assert set(json.loads(formatter.format(record))) == {"ts", "level", "logger", "msg", "code"}
