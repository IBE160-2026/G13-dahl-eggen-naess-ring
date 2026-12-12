"""`GET /api/game` and `POST /api/game/actions` through the real app on Postgres. No
playthrough, the start, bad bodies, no login or content, reads and refusals that write
nothing, the pipeline's write order and the start override (specs 2.2, 2.9; AD-2, AD-4,
AD-5, AD-8, AD-9).

Each test signs up its own user, because the test database lives for the session.
"""

import asyncio
import inspect
import json
import logging
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event, text

from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from app.shared.api import game as game_api
from app.shared.api.auth import create_session
from app.shared.api.errors import MESSAGES, AppError, ErrorCode
from app.shared.content.loader import load_content
from app.shared.engine.content_model import ContentSet
from app.shared.persistence.db import create_null_pool_engine, create_sessionmaker
from app.shared.persistence.game import StartOverride, run_game_request
from tests.conftest import SqlRunner
from tests.content_fixtures import EFFECTS, Tree
from tests.game_api.support import (
    ACTIONS,
    NBSP,
    assert_game_refusal,
    game_rows,
    shown_version,
)
from tests.helpers import (
    sign_up,
    sign_up_body,
    start_body,
)

# --- no playthrough ------------------------------------------------------------------------


def test_no_playthrough_answers_status_none_with_the_start_screen(
    client: TestClient, sql: SqlRunner
) -> None:
    account = sign_up(client, nickname="Ola")
    response = client.get("/api/game")

    assert response.status_code == 200
    envelope = response.json()
    assert set(envelope) == {"result", "state", "server_time", "recap_threshold", "client_times"}
    assert envelope["result"] is None
    assert envelope["recap_threshold"] == 3600
    assert envelope["client_times"] == {"saving_notice_s": 5, "idle_refetch_s": 300}
    state = envelope["state"]
    assert state["status"] == "none"
    assert state["playthrough_id"] is None
    assert state["pending"] == "none"
    assert state["nickname"] == "Ola"
    assert state["life"] == {"goal": None, "look": "look-1"}
    assert state["avatar"] is None
    # The room's default states, from the library a start would pin (Story 8.1).
    assert state["room"] == {
        "layers": [{"layer": "moped", "state": "none", "picture": "none"}],
        "alt": "Rommet: moped none.",
        "results": [],
    }
    start = state["start"]
    assert start["heading"] == "Hei, Ola"
    assert start["question"] == "Hva er målet?"
    assert start["library_version"] == "v1"
    assert start["goals"] == [
        {
            "id": "save_big",
            "name": "Spare stort",
            "target": 100000,
            "target_text": f"100{NBSP}000{NBSP}kr",
            "meaning": "Spart ved 20",
        },
        {
            "id": "debt_free",
            "name": "Uten gjeld",
            "target": 30000,
            "target_text": f"30{NBSP}000{NBSP}kr",
            "meaning": "Buffer og ingen gjeld",
        },
        {
            "id": "experience",
            "name": "Opplevelse",
            "target": 60000,
            "target_text": f"60{NBSP}000{NBSP}kr",
            "meaning": "En lang tur",
        },
    ]
    assert game_rows(sql, account["email"]) == ([], [])


# --- start ---------------------------------------------------------------------------------


def test_start_creates_the_playthrough_and_one_log_row(
    client: TestClient, started: dict[str, Any], sql: SqlRunner
) -> None:
    envelope = started["response"]
    assert envelope["result"] == {"result_id": None, "replayed": False}
    state = envelope["state"]
    assert state["status"] == "active"
    # The look step comes first; the pengegave is drawn now but not shown (Story 2.4).
    assert state["pending"] == "setup_avatar"
    assert state["state_version"] == 1
    assert state["plan_version"] == 0
    assert state["life"] == {"goal": {"id": "save_big", "name": "Spare stort"}, "look": "look-1"}
    assert state["start"] is None
    assert state["gift"] is None
    assert state["avatar"]["selected"] == "look-1"

    rows, logs = game_rows(sql, started["account"]["email"])
    assert len(rows) == 1 and len(logs) == 1
    (row,) = sql("SELECT * FROM playthroughs WHERE id = :id", id=uuid.UUID(state["playthrough_id"]))
    assert (row.status, row.current_month, row.state_version) == ("active", 1, 1)
    assert (row.config_version, row.library_version, row.state_schema) == ("v1", "v1", 3)
    assert 0 <= row.seed < 2**63
    assert row.state["core"]["state_version"] == 1
    amount = row.state["life"]["gift_amount"]
    assert amount in range(10000, 30001, 1000)
    assert row.state["life"] == {
        "life_goal": "save_big",
        "look": None,
        "gift_amount": amount,
        "gift_done": False,
        "costs": [],
        "flags": [],
    }
    assert row.state["selection"] == {"month": 0, "event": None, "crisis": None}
    assert row.state["draws"] == {"values": {"1:pengegave:start": amount}}
    assert row.state["ledger"]["current"] == {
        "amount": amount,
        "parts": {"system:pengegave": amount},
    }
    assert row.state["ledger"]["totals"] == {"in": {"other": amount}}
    assert "seed" not in str(row.state)
    # The view never holds the seed: neither the start's answer nor a later read (AD-13).
    assert str(row.seed) not in json.dumps(envelope)
    assert str(row.seed) not in client.get("/api/game").text
    (log,) = sql("SELECT * FROM action_log WHERE playthrough_id = :id", id=row.id)
    body = started["body"]
    assert log.request_id == uuid.UUID(body["request_id"])
    assert (log.month, log.state_version, log.result) == (1, 1, None)
    assert log.action == body["action"]
    assert log.created_at == row.last_played_at


def test_replay_answers_the_same_view_and_writes_nothing(
    client: TestClient, started: dict[str, Any], sql: SqlRunner
) -> None:
    before = game_rows(sql, started["account"]["email"])
    response = client.post(ACTIONS, json=started["body"])

    assert response.status_code == 200
    assert response.json()["result"] == {"result_id": None, "replayed": True}
    assert response.json()["state"] == started["response"]["state"]
    assert game_rows(sql, started["account"]["email"]) == before


def test_a_reused_request_id_with_another_action_is_refused_with_the_view(
    client: TestClient, started: dict[str, Any], sql: SqlRunner
) -> None:
    before = game_rows(sql, started["account"]["email"])
    body = started["body"] | {"action": started["body"]["action"] | {"life_goal": "experience"}}
    response = client.post(ACTIONS, json=body)

    assert_game_refusal(response, 422, ErrorCode.request_id_reused, started["response"]["state"])
    assert game_rows(sql, started["account"]["email"]) == before


def test_a_stale_library_version_is_game_changed(client: TestClient, sql: SqlRunner) -> None:
    account = sign_up(client)
    none_view = client.get("/api/game").json()["state"]
    response = client.post(ACTIONS, json=start_body("v0"))

    assert_game_refusal(response, 409, ErrorCode.game_changed, none_view)
    assert game_rows(sql, account["email"]) == ([], [])


def test_a_second_start_on_an_existing_row_is_game_changed(
    client: TestClient, started: dict[str, Any], sql: SqlRunner
) -> None:
    before = game_rows(sql, started["account"]["email"])
    playthrough_id = started["response"]["state"]["playthrough_id"]
    for body in (start_body("v1"), start_body("v1", playthrough_id=playthrough_id)):
        response = client.post(ACTIONS, json=body)
        assert_game_refusal(response, 409, ErrorCode.game_changed, started["response"]["state"])
    assert game_rows(sql, started["account"]["email"]) == before


def test_an_unknown_playthrough_id_is_game_changed(client: TestClient, sql: SqlRunner) -> None:
    account = sign_up(client)
    body = start_body(shown_version(client), playthrough_id=str(uuid.uuid4()))
    response = client.post(ACTIONS, json=body)

    assert response.status_code == 409
    assert response.json()["code"] == "game_changed"
    assert response.json()["state"]["status"] == "none"
    assert game_rows(sql, account["email"]) == ([], [])


def test_a_start_for_another_month_is_wrong_month(client: TestClient, sql: SqlRunner) -> None:
    account = sign_up(client)
    response = client.post(ACTIONS, json=start_body(shown_version(client), month=2))

    assert response.status_code == 409
    assert response.json()["code"] == "wrong_month"
    assert response.json()["state"]["status"] == "none"
    assert game_rows(sql, account["email"]) == ([], [])


# --- bad bodies ------------------------------------------------------------------------------


def _without_request_id(body: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in body.items() if k != "request_id"}


@pytest.mark.parametrize(
    ("change", "fields"),
    [
        (
            lambda b: b | {"action": b["action"] | {"life_goal": "be_rich"}},
            [{"field": "action.life_goal", "code": "wrong_type"}],
        ),
        (lambda b: b | {"month": "1"}, [{"field": "month", "code": "wrong_type"}]),
        (lambda b: b | {"month": None}, [{"field": "month", "code": "wrong_type"}]),
        (_without_request_id, [{"field": "request_id", "code": "missing"}]),
        (
            lambda b: b | {"action": {"type": "start", "library_version": "v1"}},
            [{"field": "action.life_goal", "code": "missing"}],
        ),
        (
            lambda b: b | {"action": b["action"] | {"life_goal": None}},
            [{"field": "action.life_goal", "code": "wrong_type"}],
        ),
        (
            lambda b: b | {"action": b["action"] | {"type": "fly"}},
            [{"field": "action", "code": "wrong_type"}],
        ),
        (
            lambda b: b | {"action": {k: v for k, v in b["action"].items() if k != "type"}},
            [{"field": "action", "code": "missing"}],
        ),
        (lambda b: b | {"playthrough_id": 5}, [{"field": "playthrough_id", "code": "wrong_type"}]),
    ],
)
def test_a_bad_body_is_invalid_input_with_state_null(
    client: TestClient, sql: SqlRunner, change: Any, fields: list[dict[str, str]]
) -> None:
    account = sign_up(client)
    response = client.post(ACTIONS, json=change(start_body(shown_version(client))))

    assert response.status_code == 422
    assert response.json() == {
        "code": "invalid_input",
        "message": MESSAGES[ErrorCode.invalid_input],
        "state": None,
        "fields": fields,
    }
    assert game_rows(sql, account["email"]) == ([], [])


def test_a_body_that_isnt_json_is_invalid_input_on_body(client: TestClient) -> None:
    sign_up(client)
    response = client.post(
        ACTIONS, content=b"{not json", headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    assert response.json()["fields"] == [{"field": "body", "code": "wrong_type"}]


def test_unknown_fields_are_ignored(client: TestClient, sql: SqlRunner) -> None:
    account = sign_up(client)
    body = start_body(shown_version(client), colour="red")
    body["action"]["extra"] = 1
    response = client.post(ACTIONS, json=body)

    assert response.status_code == 200
    assert len(game_rows(sql, account["email"])[0]) == 1


# --- not logged in, no content ---------------------------------------------------------------


def test_the_game_routes_need_a_session(client: TestClient) -> None:
    for response in (client.get("/api/game"), client.post(ACTIONS, json=start_body("v1"))):
        assert_game_refusal(response, 401, ErrorCode.not_logged_in, None)


def test_without_a_play_library_the_game_routes_are_internal_error(settings: Settings) -> None:
    app = create_app(build_kernel(), settings, ContentSet(configs={}, libraries={}))
    with TestClient(app, raise_server_exceptions=False) as client:
        sign_up(client)
        for response in (client.get("/api/game"), client.post(ACTIONS, json=start_body("v1"))):
            assert_game_refusal(response, 500, ErrorCode.internal_error, None)


@pytest.mark.parametrize("session", ["gone", "expired"])
def test_a_gone_or_expired_session_is_not_logged_in_after_the_locks(
    app: FastAPI, client: TestClient, sql: SqlRunner, database_url: str, session: str
) -> None:
    """The pipeline re-reads the session after locking the user (AD-4)."""
    account = sign_up(client)
    (user,) = sql("SELECT id FROM users WHERE email = :e", e=account["email"])
    if session == "gone":
        session_id = uuid.uuid4()
    else:
        # The user's real session, expired after the route's own check would have passed.
        (expired,) = sql(
            "UPDATE sessions SET expires_at = now() - interval '1 second' "
            "WHERE user_id = :u RETURNING id",
            u=user.id,
        )
        session_id = expired.id
    body = app.state.kernel.game_request_type.model_validate(
        start_body("v1") | {"request_id": uuid.uuid4()}, strict=False
    )

    async def run() -> AppError:
        engine = create_null_pool_engine(database_url)
        try:
            async with create_sessionmaker(engine)() as db:
                with pytest.raises(AppError) as raised:
                    await run_game_request(
                        db,
                        user_id=user.id,
                        session_id=session_id,
                        body=body,
                        content=app.state.content,
                        kernel=app.state.kernel,
                        settings=app.state.settings,
                        now=datetime.now(UTC),
                    )
                await db.rollback()
                return raised.value
        finally:
            await engine.dispose()

    error = asyncio.run(run())
    assert (error.code, error.status, error.state) == (ErrorCode.not_logged_in, 401, None)
    assert game_rows(sql, account["email"]) == ([], [])


# --- reads and refusals write nothing --------------------------------------------------------


@pytest.mark.parametrize(
    ("request_", "status", "code"),
    [
        (lambda c, s: c.get("/api/game"), 200, None),
        (lambda c, s: c.post(ACTIONS, json=s["body"]), 200, None),
        (
            lambda c, s: c.post(
                ACTIONS,
                json=s["body"] | {"action": s["body"]["action"] | {"life_goal": "debt_free"}},
            ),
            422,
            "request_id_reused",
        ),
        (lambda c, s: c.post(ACTIONS, json=start_body("v1")), 409, "game_changed"),
        (lambda c, s: c.post(ACTIONS, json=start_body("v0")), 409, "game_changed"),
        (
            lambda c, s: c.post(ACTIONS, json=start_body("v1", playthrough_id=str(uuid.uuid4()))),
            409,
            "game_changed",
        ),
        # The row exists, so the start is game_changed before the month is looked at.
        (lambda c, s: c.post(ACTIONS, json=start_body("v1", month=7)), 409, "game_changed"),
        (lambda c, s: c.post(ACTIONS, json=start_body("v1", month="1")), 422, "invalid_input"),
    ],
    ids=["get", "replay", "reused", "row-exists", "stale", "unknown-id", "month", "bad-body"],
)
def test_reads_and_refusals_leave_the_row_and_log_unchanged(
    client: TestClient,
    started: dict[str, Any],
    sql: SqlRunner,
    request_: Any,
    status: int,
    code: str | None,
) -> None:
    before = game_rows(sql, started["account"]["email"])
    response = request_(client, started)
    assert response.status_code == status, response.text
    assert response.json().get("code") == code
    assert game_rows(sql, started["account"]["email"]) == before


def test_game_refusals_are_logged_with_the_user_and_the_code(
    client: TestClient,
    started: dict[str, Any],
    sql: SqlRunner,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The spine's Errors row: refusals are logged with `user_id` and `code`."""
    (user,) = sql("SELECT id FROM users WHERE email = :e", e=started["account"]["email"])
    caplog.set_level(logging.INFO)
    reused = started["body"] | {"action": started["body"]["action"] | {"life_goal": "debt_free"}}
    assert client.post(ACTIONS, json=start_body("v0")).status_code == 409
    assert client.post(ACTIONS, json=reused).status_code == 422

    refusals = [r for r in caplog.records if r.getMessage() == "game request refused"]
    assert [(r.__dict__["user_id"], r.__dict__["code"]) for r in refusals] == [
        (str(user.id), "game_changed"),
        (str(user.id), "request_id_reused"),
    ]


# --- the pipeline's write order ----------------------------------------------------------------


def test_the_action_log_row_is_the_last_write(app: FastAPI, sql: SqlRunner) -> None:
    writes: list[str] = []

    def record(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        verb = statement.lstrip().split(" ", 1)[0].upper()
        if verb in ("INSERT", "UPDATE", "DELETE"):
            writes.append(statement.split("(", 1)[0].strip())

    with TestClient(app, raise_server_exceptions=False) as client:
        sign_up(client)
        version = shown_version(client)
        event.listen(app.state.engine.sync_engine, "before_cursor_execute", record)
        try:
            response = client.post(ACTIONS, json=start_body(version))
        finally:
            event.remove(app.state.engine.sync_engine, "before_cursor_execute", record)
    assert response.status_code == 200
    game_writes = [w for w in writes if "playthroughs" in w or "action_log" in w]
    assert game_writes == ["INSERT INTO playthroughs", "INSERT INTO action_log"]
    assert writes[-1] == "INSERT INTO action_log"


async def test_two_concurrent_starts_make_one_life(app: FastAPI, database_url: str) -> None:
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            account = sign_up_body()
            assert (await client.post("/api/account", json=account)).status_code == 204
            version = (await client.get("/api/game")).json()["state"]["start"]["library_version"]
            responses = await asyncio.gather(
                *(client.post(ACTIONS, json=start_body(version)) for _ in range(2))
            )
    finally:
        await app.state.engine.dispose()
    assert sorted(r.status_code for r in responses) == [200, 409]
    refused = next(r for r in responses if r.status_code == 409)
    assert refused.json()["code"] == "game_changed"
    assert refused.json()["state"]["status"] == "active"
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.connect() as connection:
            counts = (
                await connection.execute(
                    text(
                        "SELECT count(DISTINCT p.id), count(a.id) FROM playthroughs p "
                        "JOIN users u ON u.id = p.user_id "
                        "LEFT JOIN action_log a ON a.playthrough_id = p.id WHERE u.email = :e"
                    ),
                    {"e": account["email"]},
                )
            ).one()
    finally:
        await engine.dispose()
    assert tuple(counts) == (1, 1)


# --- the start override (Story 2.9, AD-4) ---------------------------------------------------


def test_a_route_cant_reach_the_start_override(client: TestClient, sql: SqlRunner) -> None:
    # The body's extra fields are ignored, and the route never passes an override.
    assert "start_override" not in inspect.getsource(game_api)
    account = sign_up(client)
    pinned = uuid.UUID("00000000-0000-4000-8000-000000002909")
    body = start_body(shown_version(client)) | {
        "seed": 7,
        "start_override": {"seed": 7, "library_version": "test-v1", "playthrough_id": str(pinned)},
    }
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 200, response.text
    rows, _ = game_rows(sql, account["email"])
    (row,) = sql("SELECT id, library_version FROM playthroughs WHERE id = :id", id=rows[0][0])
    assert row.id != pinned
    assert row.library_version == "v1"


async def test_the_start_override_pins_the_seed_versions_and_id(
    settings: Settings, database_url: str, tmp_path: Any
) -> None:
    tree = Tree(tmp_path / "content")
    tree.libraries["test-v1"] = {**tree.library, "manifest": {"config": "test-v1", "frozen": False}}
    content = load_content(tree.write(), EFFECTS)
    kernel = build_kernel()
    app = create_app(kernel, settings, content)
    pinned = uuid.UUID("00000000-0000-4000-8000-000000002910")
    override = StartOverride(seed=4242, library_version="test-v1", playthrough_id=pinned)
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            account = sign_up_body()
            assert (await client.post("/api/account", json=account)).status_code == 204
    finally:
        await app.state.engine.dispose()
    engine = create_null_pool_engine(database_url)
    sessionmaker = create_sessionmaker(engine)
    request = kernel.game_request_type.model_validate_json(
        json.dumps(
            {
                "request_id": str(uuid.uuid4()),
                "playthrough_id": None,
                "month": 1,
                "action": {"type": "start", "life_goal": "save_big", "library_version": "test-v1"},
            }
        )
    )
    try:
        async with sessionmaker() as db, db.begin():
            user_id = (
                await db.execute(
                    text("SELECT id FROM users WHERE email = :e"), {"e": account["email"]}
                )
            ).scalar_one()
            session, _ = await create_session(
                db, user_id=user_id, stay_logged_in=False, now=datetime.now(UTC), settings=settings
            )
        async with sessionmaker() as db, db.begin():
            answer = await run_game_request(
                db,
                user_id=user_id,
                session_id=session.id,
                body=request,
                content=content,
                kernel=kernel,
                settings=settings,
                now=datetime.now(UTC),
                start_override=override,
            )
        async with engine.connect() as connection:
            row = (
                await connection.execute(
                    text(
                        "SELECT id, seed, library_version, config_version FROM playthroughs "
                        "WHERE user_id = :u"
                    ),
                    {"u": user_id},
                )
            ).one()
        # An unknown library is a programming error, not a refusal.
        unknown = StartOverride(seed=1, library_version="v9", playthrough_id=uuid.uuid4())
        with pytest.raises(ValueError, match="v9"):
            async with sessionmaker() as db, db.begin():
                await run_game_request(
                    db,
                    user_id=user_id,
                    session_id=session.id,
                    body=request,
                    content=content,
                    kernel=kernel,
                    settings=settings,
                    now=datetime.now(UTC),
                    start_override=unknown,
                )
    finally:
        await engine.dispose()
    assert tuple(row) == (pinned, 4242, "test-v1", "test-v1")
    assert answer.view.playthrough_id == pinned  # type: ignore[attr-defined]
