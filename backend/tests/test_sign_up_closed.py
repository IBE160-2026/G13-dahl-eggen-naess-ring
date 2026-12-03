"""The playtest's sign-up guard through the real app (FR-50, AD-15; spec 1.8's I/O matrix).

`tester_codes` is shared by the whole test session and `load-codes` deletes rows,
so every test here starts and ends with an empty list.
"""

import asyncio
import json
import logging
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.features.playtest.guard import sign_up_guard
from app.main import create_app
from app.registry import SLICES, build_kernel
from app.settings import Settings
from app.shared.api.auth import hmac_key
from app.shared.api.email import normalize_email
from app.shared.api.errors import AppError, ErrorCode, FieldCode, FieldError
from app.shared.api.logging import JsonFormatter
from app.shared.engine.content_model import ContentSet
from app.shared.engine.kernel import Kernel, KernelBuilder, SignUpGuard
from app.shared.persistence.db import create_null_pool_engine, create_sessionmaker
from tests.conftest import SqlRunner
from tests.helpers import (
    assert_refusal,
    sessions_of,
    set_cookie,
    sign_up_body,
    unique_email,
    unique_ip,
    user_row,
)

# Postgres's lock_not_available: the statement waited past lock_timeout.
LOCK_TIMEOUT = "55P03"
CLOSED_FIELDS = [{"field": "email", "code": "sign_up_closed"}]


@pytest.fixture
def tester_codes(sql: SqlRunner) -> Iterator[None]:
    sql("DELETE FROM tester_codes")
    yield
    sql("DELETE FROM tester_codes")


@pytest.fixture
def playtest_settings(settings: Settings) -> Settings:
    """The test settings with the playtest switch on."""
    return settings.model_copy(update={"playtest_records": True})


@pytest.fixture
def playtest_client(
    playtest_settings: Settings, content: ContentSet, tester_codes: None
) -> Iterator[TestClient]:
    app = create_app(build_kernel(), playtest_settings, content)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def invite(sql: SqlRunner, *addresses: str) -> None:
    for address in addresses:
        sql(
            "INSERT INTO tester_codes (normalized_address, code) VALUES (:a, :c)",
            a=normalize_email(address),
            c=uuid.uuid4().hex,
        )


def user_count(sql: SqlRunner, email: str) -> int:
    return int(sql("SELECT count(*) FROM users WHERE email = :e", e=normalize_email(email))[0][0])


# --- the matrix ----------------------------------------------------------------


def test_listed_address_signs_up(playtest_client: TestClient, sql: SqlRunner) -> None:
    body = sign_up_body()
    invite(sql, body["email"])
    response = playtest_client.post("/api/account", json=body)
    assert response.status_code == 204
    set_cookie(response)
    assert user_row(sql, body["email"]).is_test is False


def test_unlisted_address_is_refused(playtest_client: TestClient, sql: SqlRunner) -> None:
    invite(sql, unique_email())
    body = sign_up_body()
    response = playtest_client.post("/api/account", json=body)
    assert_refusal(response, 403, ErrorCode.sign_up_closed, CLOSED_FIELDS)
    assert user_count(sql, body["email"]) == 0


def test_unlisted_address_with_a_user_is_refused_never_409(
    client: TestClient, playtest_client: TestClient, sql: SqlRunner
) -> None:
    body = sign_up_body()
    assert client.post("/api/account", json=body).status_code == 204  # switch off: open

    response = playtest_client.post("/api/account", json=sign_up_body(email=body["email"]))
    assert_refusal(response, 403, ErrorCode.sign_up_closed, CLOSED_FIELDS)


def test_switch_off_is_open(client: TestClient, sql: SqlRunner, tester_codes: None) -> None:
    invite(sql, unique_email())
    body = sign_up_body()
    assert client.post("/api/account", json=body).status_code == 204
    user_row(sql, body["email"])


def test_an_empty_list_lets_nobody_in(playtest_client: TestClient) -> None:
    response = playtest_client.post("/api/account", json=sign_up_body())
    assert_refusal(response, 403, ErrorCode.sign_up_closed, CLOSED_FIELDS)


def test_the_address_is_matched_normalized(playtest_client: TestClient, sql: SqlRunner) -> None:
    tag = uuid.uuid4().hex[:8]
    invite(sql, f" Ola+{tag}@Eks.NO ")
    response = playtest_client.post("/api/account", json=sign_up_body(email=f"ola+{tag}@eks.no "))
    assert response.status_code == 204
    user_row(sql, f"ola+{tag}@eks.no")


def test_listed_address_with_a_user_is_email_in_use(
    playtest_client: TestClient, sql: SqlRunner
) -> None:
    body = sign_up_body()
    invite(sql, body["email"])
    assert playtest_client.post("/api/account", json=body).status_code == 204

    again = playtest_client.post("/api/account", json=sign_up_body(email=body["email"]))
    assert_refusal(again, 409, ErrorCode.email_in_use, [{"field": "email", "code": "email_in_use"}])


def test_omitted_email_is_missing(playtest_client: TestClient) -> None:
    body = sign_up_body()
    del body["email"]
    response = playtest_client.post("/api/account", json=body)
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": "email", "code": "missing"}])


def test_null_email_is_wrong_type(playtest_client: TestClient) -> None:
    response = playtest_client.post("/api/account", json=sign_up_body(email=None))
    assert_refusal(
        response, 422, ErrorCode.invalid_input, [{"field": "email", "code": "wrong_type"}]
    )


def test_invalid_email_is_invalid_email(playtest_client: TestClient) -> None:
    response = playtest_client.post("/api/account", json=sign_up_body(email="ola@"))
    assert_refusal(
        response, 422, ErrorCode.invalid_input, [{"field": "email", "code": "invalid_email"}]
    )


def test_a_refusal_still_counts_and_changes_no_user(
    client: TestClient, playtest_client: TestClient, sql: SqlRunner, playtest_settings: Settings
) -> None:
    body = sign_up_body()
    assert client.post("/api/account", json=body).status_code == 204
    before = user_row(sql, body["email"])
    sessions_before = sessions_of(sql, before.id)

    ip = unique_ip()
    response = playtest_client.post(
        "/api/account",
        json=sign_up_body(email=body["email"], nickname="Kari"),
        headers={"X-Client-IP": ip},
    )
    assert_refusal(response, 403, ErrorCode.sign_up_closed, CLOSED_FIELDS)

    key = hmac_key(playtest_settings, f"net:{ip}")
    rows = sql("SELECT kind FROM auth_attempts WHERE network_key = :key", key=key)
    assert [row.kind for row in rows] == ["sign_up"]
    assert user_row(sql, body["email"]) == before
    assert sessions_of(sql, before.id) == sessions_before


# --- the guards' contract ------------------------------------------------------


async def _bad_guard(session: object, normalized_email: str) -> Exception | None:
    return ValueError("not an AppError")


async def _closed(session: object, normalized_email: str) -> Exception | None:
    return AppError(
        ErrorCode.sign_up_closed, 403, [FieldError(field="email", code=FieldCode.sign_up_closed)]
    )


def kernel_with_guards(*guards: tuple[int, SignUpGuard]) -> Kernel:
    """The real kernel without the playtest slice, plus these guards from a test slice."""
    builder = KernelBuilder()
    for name, contribute in SLICES:
        if name != "playtest":
            builder.add_slice(name)
            contribute(builder)
    builder.add_slice("test")
    for order, guard in guards:
        builder.add_sign_up_guard(order, guard)
    return builder.build()


def _client_with(
    settings: Settings, content: ContentSet, *guards: tuple[int, SignUpGuard]
) -> TestClient:
    app = create_app(kernel_with_guards(*guards), settings, content)
    return TestClient(app, raise_server_exceptions=False)


def test_a_guard_returning_another_exception_is_a_500(
    playtest_settings: Settings, content: ContentSet, sql: SqlRunner
) -> None:
    body = sign_up_body()
    with _client_with(playtest_settings, content, (10, _bad_guard)) as client:
        response = client.post("/api/account", json=body)
    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"
    assert user_count(sql, body["email"]) == 0


def test_the_first_refusal_wins_and_later_guards_do_not_run(
    playtest_settings: Settings, content: ContentSet
) -> None:
    ran: list[str] = []

    async def first(session: object, normalized_email: str) -> Exception | None:
        ran.append("first")
        return None

    async def last(session: object, normalized_email: str) -> Exception | None:
        ran.append("last")
        return None

    async def refusing(session: object, normalized_email: str) -> Exception | None:
        ran.append("refusing")
        return await _closed(session, normalized_email)

    guards = ((10, first), (20, refusing), (30, last))
    with _client_with(playtest_settings, content, *guards) as client:
        response = client.post("/api/account", json=sign_up_body())
    assert_refusal(response, 403, ErrorCode.sign_up_closed, CLOSED_FIELDS)
    assert ran == ["first", "refusing"]


def test_the_switch_off_runs_no_guard(settings: Settings, content: ContentSet) -> None:
    with _client_with(settings, content, (10, _bad_guard)) as client:
        assert client.post("/api/account", json=sign_up_body()).status_code == 204


def test_the_kernel_registers_the_playtest_guard() -> None:
    (entry,) = build_kernel().sign_up_guards
    assert (entry.order, entry.owner, entry.guard) == (10, "playtest", sign_up_guard)


def test_the_guard_holds_the_row_for_share(
    database_url: str, sql: SqlRunner, tester_codes: None
) -> None:
    """A reload that removes the address waits for the in-flight sign-up (FOR SHARE)."""
    address = unique_email()
    invite(sql, address)
    asyncio.run(_guard_then_delete(database_url, normalize_email(address)))
    assert sql("SELECT count(*) FROM tester_codes")[0][0] == 1


async def _guard_then_delete(database_url: str, address: str) -> None:
    engine = create_null_pool_engine(database_url)
    other = create_null_pool_engine(database_url)
    try:
        async with create_sessionmaker(engine)() as session, session.begin():
            assert await sign_up_guard(session, address) is None
            async with other.connect() as connection:
                await connection.execute(text("SET lock_timeout = '200ms'"))
                with pytest.raises(DBAPIError) as caught:
                    await connection.execute(
                        text("DELETE FROM tester_codes WHERE normalized_address = :a"),
                        {"a": address},
                    )
                assert getattr(caught.value.orig, "sqlstate", None) == LOCK_TIMEOUT
    finally:
        await engine.dispose()
        await other.dispose()


# --- logs ----------------------------------------------------------------------


def test_no_log_line_holds_the_address(
    playtest_client: TestClient,
    sql: SqlRunner,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level(logging.DEBUG)
    listed = f"Inv.Tester+{uuid.uuid4().hex[:8]}@Eksempel.no"
    unlisted = f"Ikke.Invitert+{uuid.uuid4().hex[:8]}@Eksempel.no"
    invite(sql, listed)
    assert playtest_client.post("/api/account", json=sign_up_body(email=listed)).status_code == 204
    refused = playtest_client.post("/api/account", json=sign_up_body(email=unlisted))
    assert refused.status_code == 403

    formatter = JsonFormatter()
    lines = [formatter.format(record) for record in caplog.records]
    lines += [record.getMessage() + repr(record.args) for record in caplog.records]
    lines += capsys.readouterr().out.splitlines()
    for secret in (listed, listed.lower(), unlisted, unlisted.lower(), "ikke.invitert"):
        assert not [line for line in lines if secret in line], secret

    refusals = [r for r in caplog.records if r.getMessage() == "sign-up refused"]
    assert [r.__dict__["code"] for r in refusals] == ["sign_up_closed"]
    assert set(json.loads(formatter.format(refusals[0]))) == {
        "ts",
        "level",
        "logger",
        "msg",
        "code",
    }


def test_the_null_pool_engine_hides_bound_values() -> None:
    engine = create_null_pool_engine("postgresql+asyncpg://u:p@localhost/x")
    assert engine.sync_engine.hide_parameters is True
    asyncio.run(engine.dispose())
