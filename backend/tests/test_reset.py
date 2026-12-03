"""`POST /api/password-reset` and `/complete` through the real app on Postgres
(spec 1.5's I/O matrix). Each test uses its own address, because the reset limits are
per address and the test database lives for the whole session."""

import asyncio
import hashlib
import json
import logging
import re
import uuid
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
import resend
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event

from app import cli
from app.features.account import reset_api
from app.features.account.email import (
    RESET_TEMPLATE,
    MockSender,
    NullSender,
    ResendSender,
    pick_sender,
)
from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from app.shared.api.auth import address_key, hmac_key
from app.shared.api.errors import MESSAGES, ErrorCode
from app.shared.api.logging import JsonFormatter
from tests.conftest import TEST_BASE_URL, TEST_SIGN_UP_LIMIT, SqlRunner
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

NEW_PASSWORD = "nytt hemmelig passord 7"
LINK = re.compile(re.escape(TEST_BASE_URL) + r"/nytt-passord#token=([A-Za-z0-9_-]{43})")


class RecordingSender:
    """A sender that keeps what it was asked to send, as the mock would log it."""

    def __init__(self, reset_by: str = "email", capped: bool = False) -> None:
        self.reset_by = reset_by
        self.capped = capped
        self.sent: list[dict[str, Any]] = []

    async def send(
        self, template: str, *, to: str, user_id: uuid.UUID, context: dict[str, Any]
    ) -> bool:
        self.sent.append({"template": template, "to": to, "user_id": user_id} | context)
        return True

    def links_to(self, email: str) -> list[str]:
        return [item["link"] for item in self.sent if item["to"] == email]


@pytest.fixture
def sender(app: FastAPI) -> RecordingSender:
    recording = RecordingSender()
    app.state.email_sender = recording
    return recording


def signed_up(client: TestClient, **overrides: Any) -> dict[str, Any]:
    """Signs up a user, then drops the cookie, so the client starts logged out."""
    body = sign_up_body(**overrides)
    assert client.post("/api/account", json=body).status_code == 204
    client.cookies.clear()
    return body


def request_link(client: TestClient, email: str) -> httpx.Response:
    return client.post("/api/password-reset", json={"email": email})


def token_of(link: str) -> str:
    match = LINK.fullmatch(link)
    assert match, link
    return match.group(1)


def new_link(client: TestClient, sender: RecordingSender, email: str) -> str:
    assert request_link(client, email).json() == {"reset_by": "email"}
    return sender.links_to(email)[-1]


def complete(client: TestClient, token: str, password: str = NEW_PASSWORD) -> httpx.Response:
    return client.post("/api/password-reset/complete", json={"token": token, "password": password})


def links_of(sql: SqlRunner, user_id: uuid.UUID) -> list[Any]:
    return list(sql("SELECT * FROM reset_links WHERE user_id = :id", id=user_id))


def requested(sql: SqlRunner, settings: Settings, email: str) -> int:
    rows = sql(
        "SELECT count(*) FROM auth_attempts WHERE kind = 'reset_requested' AND address_key = :a",
        a=address_key(settings, email),
    )
    return int(rows[0][0])


def assert_gone(response: httpx.Response, reset_by: str = "email") -> None:
    assert response.status_code == 410
    assert response.json() == {
        "code": "reset_link_invalid",
        "message": MESSAGES[ErrorCode.reset_link_invalid],
        "state": None,
        "reset_by": reset_by,
    }
    assert "set-cookie" not in response.headers


def log_in(client: TestClient, email: str, password: str, **kwargs: Any) -> httpx.Response:
    body = {"email": email, "password": password, "stay_logged_in": False}
    return client.post("/api/session", json=body, **kwargs)


# --- requesting a link ----------------------------------------------------------


def test_a_known_address_gets_one_link_through_the_mock(
    client: TestClient, sql: SqlRunner, settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    assert isinstance(client.app.state.email_sender, MockSender)  # type: ignore[attr-defined]
    body = signed_up(client)
    user = user_row(sql, body["email"])

    response = request_link(client, body["email"])

    assert response.status_code == 200
    assert response.json() == {"reset_by": "email"}
    assert "set-cookie" not in response.headers
    mocks = [r.getMessage() for r in caplog.records if "[email:mock]" in r.getMessage()]
    assert len(mocks) == 1
    assert body["email"] in mocks[0]
    links = LINK.findall(mocks[0])
    assert len(links) == 1
    token = links[0]
    rows = links_of(sql, user.id)
    assert len(rows) == 1
    assert rows[0].token_hash == hashlib.sha256(token.encode()).hexdigest()
    assert (rows[0].expires_at - rows[0].created_at).total_seconds() == 60 * 60
    stored = sql("SELECT reset_links::text FROM reset_links WHERE user_id = :id", id=user.id)
    assert token not in stored[0][0]
    assert requested(sql, settings, body["email"]) == 1


def test_the_address_is_normalized(
    client: TestClient, sender: RecordingSender, sql: SqlRunner
) -> None:
    tag = uuid.uuid4().hex[:8]
    body = signed_up(client, email=f"ola+{tag}@eks.no")
    assert request_link(client, f"  Ola+{tag.upper()}@Eks.NO ").json() == {"reset_by": "email"}
    assert len(sender.links_to(body["email"])) == 1
    assert len(links_of(sql, user_row(sql, body["email"]).id)) == 1


@pytest.mark.parametrize(
    "email",
    ["ukjent", "ola@", "ola\u0000@eks.no", "ola\ud800@eks.no", ""],
    ids=["unknown", "no-domain", "nul", "lone-surrogate", "empty"],
)
def test_unknown_and_malformed_addresses_answer_the_same(
    client: TestClient, sender: RecordingSender, sql: SqlRunner, settings: Settings, email: str
) -> None:
    address = unique_email() if email == "ukjent" else email
    # The fixed inputs are shared with other tests in the session: start them from zero.
    sql(
        "DELETE FROM auth_attempts WHERE kind = 'reset_requested' AND address_key = :a",
        a=address_key(settings, address),
    )
    before = sql("SELECT count(*) FROM reset_links")[0][0]
    raw = json.dumps({"email": address})  # keeps a lone surrogate as a \ud800 escape
    response = client.post(
        "/api/password-reset", content=raw, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 200
    assert response.json() == {"reset_by": "email"}
    assert sender.sent == []
    assert sql("SELECT count(*) FROM reset_links")[0][0] == before
    assert requested(sql, settings, address) == 1


def test_a_second_request_within_a_minute_is_held_back(
    client: TestClient, sender: RecordingSender, sql: SqlRunner, settings: Settings
) -> None:
    body = signed_up(client)
    first = request_link(client, body["email"])
    link_row = links_of(sql, user_row(sql, body["email"]).id)

    second = request_link(client, body["email"])

    assert first.content == second.content
    assert second.status_code == 200
    assert len(sender.links_to(body["email"])) == 1
    assert links_of(sql, user_row(sql, body["email"]).id) == link_row
    assert requested(sql, settings, body["email"]) == 1


def test_the_sixth_request_in_a_day_is_held_back(
    client: TestClient, sender: RecordingSender, sql: SqlRunner, settings: Settings
) -> None:
    body = signed_up(client)
    for hours in (23, 20, 10, 5, 1):
        sql(
            "INSERT INTO auth_attempts (kind, address_key, network_key, created_at)"
            " VALUES ('reset_requested', :a, 'n', now() - make_interval(hours => :h))",
            a=address_key(settings, body["email"]),
            h=hours,
        )
    response = request_link(client, body["email"])
    assert response.json() == {"reset_by": "email"}
    assert sender.sent == []
    assert links_of(sql, user_row(sql, body["email"]).id) == []
    assert requested(sql, settings, body["email"]) == 5

    # One of the five falls out of the 24 hours: the next request passes.
    sql(
        "UPDATE auth_attempts SET created_at = now() - interval '25 hours'"
        " WHERE kind = 'reset_requested' AND address_key = :a"
        " AND created_at < now() - interval '22 hours'",
        a=address_key(settings, body["email"]),
    )
    assert request_link(client, body["email"]).json() == {"reset_by": "email"}
    assert len(sender.links_to(body["email"])) == 1


def test_the_limits_are_per_address_not_per_network(
    client: TestClient, sender: RecordingSender
) -> None:
    body = signed_up(client)
    other = signed_up(client)
    ip = {"X-Client-IP": unique_ip()}
    for email in (body["email"], other["email"]):
        response = client.post("/api/password-reset", json={"email": email}, headers=ip)
        assert response.json() == {"reset_by": "email"}
    assert len(sender.links_to(body["email"])) == 1
    assert len(sender.links_to(other["email"])) == 1
    # Another network doesn't escape the address's limit.
    again = client.post(
        "/api/password-reset", json={"email": body["email"]}, headers={"X-Client-IP": unique_ip()}
    )
    assert again.status_code == 200
    assert len(sender.links_to(body["email"])) == 1


def test_reset_never_answers_429(client: TestClient, sender: RecordingSender) -> None:
    body = signed_up(client)
    statuses = {request_link(client, body["email"]).status_code for _ in range(8)}
    assert statuses == {200}
    assert len(sender.links_to(body["email"])) == 1


def test_a_new_link_cancels_the_older_one(
    client: TestClient, sender: RecordingSender, sql: SqlRunner, settings: Settings
) -> None:
    body = signed_up(client)
    first = new_link(client, sender, body["email"])
    sql(
        "UPDATE auth_attempts SET created_at = created_at - interval '2 minutes'"
        " WHERE kind = 'reset_requested' AND address_key = :a",
        a=address_key(settings, body["email"]),
    )
    second = new_link(client, sender, body["email"])
    assert first != second
    assert len(links_of(sql, user_row(sql, body["email"]).id)) == 1

    assert_gone(complete(client, token_of(first)))
    assert complete(client, token_of(second)).status_code == 204


# --- senders ---------------------------------------------------------------------


def _settings(database_url: str, **overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "app_env": "ci",
        "database_url": database_url,
        "public_base_url": TEST_BASE_URL,
        "sign_up_limit_per_hour": TEST_SIGN_UP_LIMIT,
    }
    return Settings(**(values | overrides))


def test_the_sender_is_picked_from_the_settings(database_url: str) -> None:
    assert isinstance(pick_sender(_settings(database_url)), MockSender)
    assert isinstance(pick_sender(_settings(database_url, app_env="local")), MockSender)
    resend_sender = pick_sender(_settings(database_url, resend_api_key="re_test"))
    assert isinstance(resend_sender, ResendSender)
    assert (resend_sender.reset_by, resend_sender.capped) == ("email", True)
    assert pick_sender(_settings(database_url, resend_api_key="")).__class__ is MockSender
    assert pick_sender(_settings(database_url, resend_api_key="  ")).__class__ is MockSender
    playtest = Settings(  # type: ignore[call-arg]
        app_env="playtest",
        database_url=database_url,
        public_base_url="https://lifemode.example",
        jwt_secret="j" * 32,
        hash_secret="h" * 32,
    )
    null = pick_sender(playtest)
    assert isinstance(null, NullSender)
    assert (null.reset_by, null.capped) == ("team", False)


def test_the_playtest_null_sender_says_team_and_keeps_the_teams_link(
    app: FastAPI,
    client: TestClient,
    sql: SqlRunner,
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """With the null sender a request is counted and changes nothing: the link the team
    printed with the CLI stays the only one (spec change, 2026-12-02)."""
    caplog.set_level(logging.INFO)
    app.state.email_sender = NullSender()
    body = signed_up(client)
    user = user_row(sql, body["email"])
    team_link = asyncio.run(cli._reset_link(settings, body["email"]))
    assert team_link is not None
    before = links_of(sql, user.id)
    assert len(before) == 1

    response = request_link(client, body["email"])

    assert response.status_code == 200
    assert response.json() == {"reset_by": "team"}
    assert links_of(sql, user.id) == before
    assert requested(sql, settings, body["email"]) == 1
    team = [r for r in caplog.records if r.getMessage() == "reset by team"]
    assert [r.__dict__["code"] for r in team] == ["reset_by_team"]
    assert not [r for r in caplog.records if "[email:mock]" in r.getMessage()]
    assert not [r for r in caplog.records if body["email"] in JsonFormatter().format(r)]

    assert complete(client, token_of(team_link)).status_code == 204
    assert_gone(complete(client, "ukjent-lenke"), reset_by="team")


async def test_the_null_sender_logs_only_the_template_and_user(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    user_id = uuid.uuid4()
    email = unique_email()
    context = {"link": f"{TEST_BASE_URL}/nytt-passord#token=hemmelig", "minutes": 60}
    sent = await NullSender().send(RESET_TEMPLATE, to=email, user_id=user_id, context=context)
    assert sent is False
    not_sent = [r for r in caplog.records if r.getMessage() == "email not sent"]
    assert len(not_sent) == 1
    line = json.loads(JsonFormatter().format(not_sent[0]))
    assert line["template"] == RESET_TEMPLATE
    assert line["user_id"] == str(user_id)
    assert set(line) == {"ts", "level", "logger", "msg", "template", "user_id"}
    for record in caplog.records:
        formatted = JsonFormatter().format(record)
        assert email not in formatted and "hemmelig" not in formatted


class FakeResend:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[dict[str, Any]] = []

    async def __call__(self, params: dict[str, Any], options: Any = None) -> dict[str, str]:
        self.calls.append(params)
        if self.fail:
            raise RuntimeError(f"rejected {params['to']}")
        return {"id": "fake"}


def _reset_sent(sql: SqlRunner) -> int:
    return int(
        sql(
            "SELECT count(*) FROM auth_attempts WHERE kind = 'reset_sent'"
            " AND created_at >= date_trunc('day', now() AT TIME ZONE 'utc') AT TIME ZONE 'utc'"
        )[0][0]
    )


@pytest.fixture
def no_reset_sent(sql: SqlRunner) -> Iterator[None]:
    """The daily cap counts every address, so these tests start and end without rows."""
    sql("DELETE FROM auth_attempts WHERE kind = 'reset_sent'")
    yield
    sql("DELETE FROM auth_attempts WHERE kind = 'reset_sent'")


def test_resend_sends_and_counts_toward_the_cap(
    app: FastAPI,
    client: TestClient,
    sql: SqlRunner,
    monkeypatch: pytest.MonkeyPatch,
    no_reset_sent: None,
) -> None:
    fake = FakeResend()
    monkeypatch.setattr(resend.Emails, "send_async", fake)
    app.state.email_sender = ResendSender("re_test", "LifeMode <test@lifemode.invalid>")
    body = signed_up(client)

    assert request_link(client, body["email"]).json() == {"reset_by": "email"}

    assert len(fake.calls) == 1
    call = fake.calls[0]
    assert call["to"] == [body["email"]]
    assert call["from"] == "LifeMode <test@lifemode.invalid>"
    assert call["subject"] == "Lag nytt passord i LifeMode"
    assert len(LINK.findall(call["text"])) == 1
    assert "60 minutter" in call["text"]
    assert _reset_sent(sql) == 1


def test_a_failed_resend_send_is_not_counted_and_logs_no_address(
    app: FastAPI,
    client: TestClient,
    sql: SqlRunner,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    no_reset_sent: None,
) -> None:
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(resend.Emails, "send_async", FakeResend(fail=True))
    app.state.email_sender = ResendSender("re_test", "LifeMode <test@lifemode.invalid>")
    body = signed_up(client)

    assert request_link(client, body["email"]).json() == {"reset_by": "email"}

    assert _reset_sent(sql) == 0
    failed = [r for r in caplog.records if r.getMessage() == "email not accepted"]
    assert len(failed) == 1
    assert set(json.loads(JsonFormatter().format(failed[0]))) == {
        "ts",
        "level",
        "logger",
        "msg",
        "code",
        "user_id",
    }
    assert not [r for r in caplog.records if body["email"] in JsonFormatter().format(r)]


class RaisingSender(RecordingSender):
    """Records the link it was given, then fails as a broken relay would."""

    async def send(
        self, template: str, *, to: str, user_id: uuid.UUID, context: dict[str, Any]
    ) -> bool:
        await super().send(template, to=to, user_id=user_id, context=context)
        raise RuntimeError(f"relay down for {to}")


@pytest.mark.parametrize("failure", ["sender", "reset_sent"])
def test_a_failing_background_task_answers_200_and_logs_no_address_or_link(
    app: FastAPI,
    client: TestClient,
    sql: SqlRunner,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    no_reset_sent: None,
    failure: str,
) -> None:
    """The email goes after the response, so its failure is caught and logged there, with
    no address or link (#186, NFR-3)."""
    caplog.set_level(logging.DEBUG)
    if failure == "sender":
        sending: RecordingSender = RaisingSender()
    else:
        # The sender accepts, and counting it toward the daily cap fails (NOT NULL `kind`).
        sending = RecordingSender(capped=True)
        real = reset_api.AuthAttempt

        def broken(**values: Any) -> Any:
            return real(**(values | {"kind": None}))

        monkeypatch.setattr(reset_api, "AuthAttempt", broken)
    app.state.email_sender = sending
    body = signed_up(client)

    response = request_link(client, body["email"])

    assert response.status_code == 200
    assert response.json() == {"reset_by": "email"}
    (link,) = sending.links_to(body["email"])
    assert _reset_sent(sql) == 0
    failed = [r for r in caplog.records if r.getMessage() == "reset email failed"]
    assert len(failed) == 1
    assert failed[0].levelno == logging.ERROR
    lines = [JsonFormatter().format(record) for record in caplog.records]
    lines += [record.getMessage() + repr(record.args) for record in caplog.records]
    for secret in (body["email"], link, token_of(link)):
        assert not [line for line in lines if secret in line]


def test_the_daily_cap_stops_resend_links_and_not_the_mock(
    app: FastAPI,
    client: TestClient,
    sql: SqlRunner,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    no_reset_sent: None,
) -> None:
    caplog.set_level(logging.INFO, logger="app.account")
    fake = FakeResend()
    monkeypatch.setattr(resend.Emails, "send_async", fake)
    app.state.email_sender = ResendSender("re_test", "LifeMode <test@lifemode.invalid>")
    # Yesterday's sends don't count.
    sql(
        "INSERT INTO auth_attempts (kind, address_key, network_key, created_at)"
        " SELECT 'reset_sent', 'a', 'n',"
        " (date_trunc('day', now() AT TIME ZONE 'utc') AT TIME ZONE 'utc') - interval '1 minute'"
        " FROM generate_series(1, :n)",
        n=settings.reset_daily_cap,
    )
    sql(
        "INSERT INTO auth_attempts (kind, address_key, network_key, created_at)"
        " SELECT 'reset_sent', 'a', 'n', now() FROM generate_series(1, :n)",
        n=settings.reset_daily_cap - 1,
    )
    below = signed_up(client)
    assert request_link(client, below["email"]).json() == {"reset_by": "email"}
    assert len(fake.calls) == 1
    assert _reset_sent(sql) == settings.reset_daily_cap

    capped = signed_up(client)
    caplog.clear()
    response = request_link(client, capped["email"])
    assert response.json() == {"reset_by": "email"}
    assert len(fake.calls) == 1
    capped_id = user_row(sql, capped["email"]).id
    assert links_of(sql, capped_id) == []
    # The capped request still counts toward the address's own limits.
    assert requested(sql, settings, capped["email"]) == 1
    warnings = [r for r in caplog.records if r.getMessage() == "reset daily cap reached"]
    assert [(r.levelno, r.__dict__["code"], r.__dict__["user_id"]) for r in warnings] == [
        (logging.WARNING, "reset_cap_reached", str(capped_id))
    ]

    # The mock has no cap.
    recording = RecordingSender()
    app.state.email_sender = recording
    free = signed_up(client)
    assert request_link(client, free["email"]).json() == {"reset_by": "email"}
    assert len(recording.links_to(free["email"])) == 1


# --- completing a reset ----------------------------------------------------------------


def test_complete_sets_the_password_and_logs_every_other_device_out(
    client: TestClient, sender: RecordingSender, sql: SqlRunner
) -> None:
    body = signed_up(client)
    assert log_in(client, body["email"], PASSWORD).status_code == 204
    client.cookies.clear()
    before = user_row(sql, body["email"])
    old_sessions = sessions_of(sql, before.id)
    assert len(old_sessions) == 2
    link = new_link(client, sender, body["email"])

    response = complete(client, token_of(link))

    assert response.status_code == 204
    assert response.content == b""
    attributes = cookie_attributes(set_cookie(response))
    assert "max-age" not in attributes and "expires" not in attributes
    assert "httponly" in attributes
    sessions = sessions_of(sql, before.id)
    assert len(sessions) == 1
    assert sessions[0].id not in {s.id for s in old_sessions}
    assert sessions[0].stay_logged_in is False
    after = user_row(sql, body["email"])
    assert after.password_hash != before.password_hash
    assert after.nickname == before.nickname
    # The new session marks the user active, as a login does (Story 1.7).
    assert after.last_active_at == sessions[0].created_at
    assert links_of(sql, before.id) == []

    assert client.get("/api/game").status_code == 200
    client.cookies.clear()
    assert log_in(client, body["email"], PASSWORD).status_code == 401
    assert log_in(client, body["email"], NEW_PASSWORD).status_code == 204


def test_complete_works_while_logins_are_paused(database_url: str, sql: SqlRunner) -> None:
    paused = _settings(database_url, login_failure_limit=10)
    with TestClient(create_app(build_kernel(), paused)) as client:
        sender = RecordingSender()
        client.app.state.email_sender = sender  # type: ignore[attr-defined]
        body = signed_up(client)
        ips = [unique_ip(), unique_ip()]
        for ip in ips:
            for _ in range(10):
                sql(
                    "INSERT INTO auth_attempts (kind, address_key, network_key, created_at)"
                    " VALUES ('login_failed', :a, :n, now())",
                    a=address_key(paused, body["email"]),
                    n=hmac_key(paused, f"net:{ip}"),
                )
        headers = {"X-Client-IP": ips[0]}
        assert log_in(client, body["email"], PASSWORD, headers=headers).status_code == 429

        link = new_link(client, sender, body["email"])
        assert complete(client, token_of(link)).status_code == 204

        rows = sql(
            "SELECT count(*) FROM auth_attempts WHERE kind = 'login_failed' AND address_key = :a",
            a=address_key(paused, body["email"]),
        )
        assert rows[0][0] == 0
        client.cookies.clear()
        assert log_in(client, body["email"], NEW_PASSWORD, headers=headers).status_code == 204


def test_a_used_link_is_gone(client: TestClient, sender: RecordingSender) -> None:
    body = signed_up(client)
    token = token_of(new_link(client, sender, body["email"]))
    assert complete(client, token).status_code == 204
    client.cookies.clear()
    assert_gone(complete(client, token, "et annet passord 9"))
    assert log_in(client, body["email"], NEW_PASSWORD).status_code == 204


def test_an_expired_link_is_gone(
    client: TestClient, sender: RecordingSender, sql: SqlRunner
) -> None:
    body = signed_up(client)
    token = token_of(new_link(client, sender, body["email"]))
    sql(
        "UPDATE reset_links SET expires_at = now() - interval '1 second' WHERE user_id = :id",
        id=user_row(sql, body["email"]).id,
    )
    before = user_row(sql, body["email"]).password_hash
    assert_gone(complete(client, token))
    assert user_row(sql, body["email"]).password_hash == before


@pytest.mark.parametrize(
    "token",
    ["", "tilfeldig", "A" * 43, "a\u0000b", "a\ud800b", "x" * 5000],
    ids=["empty", "random", "token-shaped", "nul", "lone-surrogate", "long"],
)
def test_an_unknown_or_malformed_token_is_gone(client: TestClient, token: str) -> None:
    raw = json.dumps({"token": token, "password": NEW_PASSWORD})
    response = client.post(
        "/api/password-reset/complete",
        content=raw,
        headers={"Content-Type": "application/json"},
    )
    assert_gone(response)


def test_an_unknown_or_expired_token_costs_no_bcrypt(
    client: TestClient,
    sender: RecordingSender,
    sql: SqlRunner,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The cheap token look comes before the hash, so random tokens can't tie up the
    threadpool with bcrypt."""
    body = signed_up(client)
    token = token_of(new_link(client, sender, body["email"]))
    sql(
        "UPDATE reset_links SET expires_at = now() - interval '1 second' WHERE user_id = :id",
        id=user_row(sql, body["email"]).id,
    )
    hashed: list[str] = []
    monkeypatch.setattr(reset_api, "hash_password", hashed.append)
    assert_gone(complete(client, "A" * 43))
    assert_gone(complete(client, token))
    assert hashed == []


async def test_the_same_link_used_twice_at_once_works_once(app: FastAPI) -> None:
    recording = RecordingSender()
    app.state.email_sender = recording
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            body = sign_up_body()
            assert (await client.post("/api/account", json=body)).status_code == 204
            client.cookies.clear()
            await client.post("/api/password-reset", json={"email": body["email"]})
            token = token_of(recording.links_to(body["email"])[-1])
            payload = {"token": token, "password": NEW_PASSWORD}
            responses = await asyncio.gather(
                *(client.post("/api/password-reset/complete", json=payload) for _ in range(2))
            )
    finally:
        await app.state.engine.dispose()
    assert sorted(r.status_code for r in responses) == [204, 410]
    gone = next(r for r in responses if r.status_code == 410)
    assert gone.json()["code"] == "reset_link_invalid"


@pytest.mark.parametrize(("length", "code"), [(7, "too_short"), (129, "too_long")])
def test_a_password_outside_the_lengths_keeps_the_link(
    client: TestClient, sender: RecordingSender, length: int, code: str
) -> None:
    body = signed_up(client)
    token = token_of(new_link(client, sender, body["email"]))
    response = complete(client, token, "p" * length)
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": "password", "code": code}])
    assert complete(client, token, "p" * 8).status_code == 204
    assert complete(client, "ukjent", "p" * 128).status_code == 410


def test_complete_locks_the_user_before_deleting_the_link(
    app: FastAPI, client: TestClient, sender: RecordingSender
) -> None:
    """AD-4's order: `users FOR UPDATE`, then the link, then the sessions."""
    body = signed_up(client)
    token = token_of(new_link(client, sender, body["email"]))
    statements: list[str] = []

    def capture(_conn: Any, _cursor: Any, statement: str, *_: Any) -> None:
        statements.append(" ".join(statement.split()).lower())

    engine = app.state.engine.sync_engine
    event.listen(engine, "before_cursor_execute", capture)
    try:
        assert complete(client, token).status_code == 204
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    lock = next(i for i, s in enumerate(statements) if "from users" in s and "for update" in s)
    link = next(i for i, s in enumerate(statements) if s.startswith("delete from reset_links"))
    sessions = next(i for i, s in enumerate(statements) if s.startswith("delete from sessions"))
    assert lock < link < sessions


def test_a_request_locks_the_user_before_replacing_the_link(
    app: FastAPI, client: TestClient, sender: RecordingSender
) -> None:
    """AD-4: `create_reset_link` locks `users FOR UPDATE` before it deletes and inserts."""
    body = signed_up(client)
    statements: list[str] = []

    def capture(_conn: Any, _cursor: Any, statement: str, *_: Any) -> None:
        statements.append(" ".join(statement.split()).lower())

    engine = app.state.engine.sync_engine
    event.listen(engine, "before_cursor_execute", capture)
    try:
        assert request_link(client, body["email"]).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    assert len(sender.links_to(body["email"])) == 1
    lock = next(i for i, s in enumerate(statements) if "from users" in s and "for update" in s)
    deletion = next(i for i, s in enumerate(statements) if s.startswith("delete from reset_links"))
    insert = next(i for i, s in enumerate(statements) if s.startswith("insert into reset_links"))
    assert lock < deletion < insert


async def test_parallel_requests_for_one_address_make_one_link(
    app: FastAPI, sql: SqlRunner, settings: Settings
) -> None:
    """The per-address advisory lock keeps count-then-insert exact."""
    recording = RecordingSender()
    app.state.email_sender = recording
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            body = sign_up_body()
            assert (await client.post("/api/account", json=body)).status_code == 204
            client.cookies.clear()
            responses = await asyncio.gather(
                *(
                    client.post("/api/password-reset", json={"email": body["email"]})
                    for _ in range(6)
                )
            )
    finally:
        await app.state.engine.dispose()
    assert [r.status_code for r in responses] == [200] * 6
    assert len(recording.links_to(body["email"])) == 1
    rows = await asyncio.to_thread(requested, sql, settings, body["email"])
    assert rows == 1


# --- request validation ----------------------------------------------------------------


ROUTES = [
    ("/api/password-reset", {"email": "ola@eks.no"}),
    ("/api/password-reset/complete", {"token": "t", "password": NEW_PASSWORD}),
]
FIELD_CASES = [(path, body, field) for path, body in ROUTES for field in body]


@pytest.mark.parametrize(("path", "body", "field"), FIELD_CASES)
def test_an_omitted_field_is_missing(
    client: TestClient, path: str, body: dict[str, Any], field: str
) -> None:
    sent = {k: v for k, v in body.items() if k != field}
    response = client.post(path, json=sent)
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": field, "code": "missing"}])


@pytest.mark.parametrize(("path", "body", "field"), FIELD_CASES)
@pytest.mark.parametrize("value", [None, 5], ids=["null", "number"])
def test_a_null_or_other_type_is_wrong_type(
    client: TestClient, path: str, body: dict[str, Any], field: str, value: Any
) -> None:
    response = client.post(path, json=body | {field: value})
    assert_refusal(response, 422, ErrorCode.invalid_input, [{"field": field, "code": "wrong_type"}])


# --- logs ------------------------------------------------------------------------------


def test_no_log_line_holds_the_address_or_token_outside_the_mock(
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Every reset path with the mock sender: known, unknown, malformed, held back, a
    password refusal, a completed reset and a used link."""
    caplog.set_level(logging.DEBUG)
    email = f"Glemt.Passord+{uuid.uuid4().hex[:8]}@Eksempel.no"
    with TestClient(create_app(build_kernel(), settings)) as client:
        signed_up(client, email=email)
        caplog.clear()
        capsys.readouterr()
        assert request_link(client, email).status_code == 200
        mocks = [r.getMessage() for r in caplog.records if "[email:mock]" in r.getMessage()]
        token = LINK.findall(mocks[0])[0]
        assert request_link(client, email).status_code == 200  # held back
        unknown = "ukjent." + email
        assert request_link(client, unknown).status_code == 200
        assert request_link(client, "ola@").status_code == 200
        assert complete(client, token, "kort").status_code == 422
        assert complete(client, token).status_code == 204
        assert complete(client, token).status_code == 410

    secrets = [email, email.lower(), email.lower().split("@")[0], unknown.lower(), token]
    secrets += [NEW_PASSWORD]
    formatter = JsonFormatter()
    lines = [formatter.format(record) for record in caplog.records]
    lines += [record.getMessage() + repr(record.args) for record in caplog.records]
    lines += capsys.readouterr().out.splitlines()
    for secret in secrets:
        leaks = [line for line in lines if secret in line and "[email:mock]" not in line]
        assert not leaks, secret
    assert NEW_PASSWORD not in "".join(lines)

    held = [r for r in caplog.records if r.getMessage() == "reset held back"]
    # At least the second request for `email`; "ola@" too, if another test just asked.
    assert held
    assert {r.__dict__["code"] for r in held} == {"reset_held_back"}

    refusals = [r for r in caplog.records if r.getMessage() == "reset refused"]
    assert [r.__dict__["code"] for r in refusals] == ["invalid_input", "reset_link_invalid"]
    for record in refusals:
        assert set(json.loads(formatter.format(record))) == {"ts", "level", "logger", "msg", "code"}
