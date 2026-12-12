"""`GET /api/game` and `POST /api/game/actions` through the real app on Postgres
(the I/O matrices of specs 2.2, 2.3, 2.4, 2.5, 2.6 and 3.1; AD-2, AD-4, AD-5, AD-8, AD-9,
AD-13).

Each test signs up its own user, because the test database lives for the session.
"""

import asyncio
import inspect
import json
import logging
import uuid
from collections.abc import Iterator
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
from tests.helpers import (
    add_arrived,
    avatar_body,
    borrow_car_body,
    bsu_deposit_body,
    bsu_withdraw_body,
    buy_moped_body,
    continue_body,
    end_early_body,
    event_body,
    gift_body,
    give_car_licence,
    plan_body,
    prepare_event,
    quit_job_body,
    sell_moped_body,
    set_savings,
    sign_up,
    sign_up_body,
    spending_level_body,
    start_body,
    stop_cost_body,
    take_gift_moped_body,
    take_job_body,
    take_option_body,
    transfer_body,
    work_body,
)

ACTIONS = "/api/game/actions"
NBSP = "\u00a0"


def shown_version(client: TestClient) -> str:
    version: str = client.get("/api/game").json()["state"]["start"]["library_version"]
    return version


def game_rows(sql: SqlRunner, email: str) -> tuple[list[Any], list[Any]]:
    """The user's playthrough rows and their action log, as plain tuples."""
    rows = sql(
        "SELECT p.* FROM playthroughs p JOIN users u ON u.id = p.user_id WHERE u.email = :e",
        e=email,
    )
    logs = sql(
        "SELECT a.* FROM action_log a JOIN playthroughs p ON p.id = a.playthrough_id "
        "JOIN users u ON u.id = p.user_id WHERE u.email = :e ORDER BY a.id",
        e=email,
    )
    return [tuple(r) for r in rows], [tuple(r) for r in logs]


def assert_game_refusal(
    response: Any, status: int, code: ErrorCode, state: dict[str, Any] | None
) -> None:
    assert response.status_code == status, response.text
    body = response.json()
    assert body["code"] == code.value
    assert body["message"] == MESSAGES[code]
    assert body["state"] == state


@pytest.fixture
def started(client: TestClient, sql: SqlRunner) -> Iterator[dict[str, Any]]:
    """A user with a started life: the sign-up body, the start body and its response."""
    account = sign_up(client)
    body = start_body(shown_version(client))
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 200, response.text
    yield {"account": account, "body": body, "response": response.json()}


@pytest.fixture
def gifting(client: TestClient, started: dict[str, Any]) -> dict[str, Any]:
    """`started` with a look picked (Story 2.4): on the gift step. `body` and `response`
    are the look's."""
    body = avatar_body(started["response"]["state"]["playthrough_id"], "look-2")
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 200, response.text
    return {"account": started["account"], "body": body, "response": response.json()}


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


# The options a gift shows, by index in the gift event (the fixture mirrors v1's E-000).
SAVE_ALL, HALF, PHONE, NEWEST = 0, 1, 2, 3


# --- the look (spec 2.4's I/O matrix) ----------------------------------------------------------


def _row(sql: SqlRunner, playthrough_id: str) -> Any:
    (row,) = sql("SELECT * FROM playthroughs WHERE id = :id", id=uuid.UUID(playthrough_id))
    return row


def test_the_start_opens_the_look_step_and_a_resume_shows_it_again(
    client: TestClient, started: dict[str, Any]
) -> None:
    state = started["response"]["state"]
    assert (state["pending"], state["gift"], state["start"]) == ("setup_avatar", None, None)
    avatar = state["avatar"]
    assert avatar["selected"] == "look-1"
    assert [look["id"] for look in avatar["looks"]] == [f"look-{n}" for n in range(1, 7)]
    assert avatar["looks"][0]["name"] == "Blå"
    assert avatar["heading"] == "Hvem er du?"
    assert avatar["scene"]["marker"] == started["account"]["nickname"]
    # Logging in again lands on the same step: the goal isn't asked again.
    assert client.get("/api/game").json()["state"] == state


def test_a_look_is_stored_and_opens_the_gift(
    client: TestClient, started: dict[str, Any], sql: SqlRunner
) -> None:
    playthrough_id = started["response"]["state"]["playthrough_id"]
    body = avatar_body(playthrough_id, "look-3")
    response = client.post(ACTIONS, json=body)

    assert response.status_code == 200, response.text
    envelope = response.json()
    assert envelope["result"] == {"result_id": None, "replayed": False}
    state = envelope["state"]
    assert (state["pending"], state["avatar"], state["results"]) == ("setup_gift", None, [])
    assert state["life"]["look"] == "look-3"
    assert state["state_version"] == 2
    row = _row(sql, playthrough_id)
    assert row.state["life"]["look"] == "look-3"
    assert state["gift"]["amount"] == row.state["life"]["gift_amount"]
    # No money moved: the ledger is the start's.
    assert row.state["ledger"]["current"]["parts"] == {
        "system:pengegave": row.state["life"]["gift_amount"]
    }
    assert row.state["choices"]["records"] == []
    logs = sql("SELECT * FROM action_log WHERE playthrough_id = :id ORDER BY id", id=row.id)
    assert len(logs) == 2
    log = logs[-1]
    assert log.request_id == uuid.UUID(body["request_id"])
    assert (log.month, log.state_version, log.result) == (1, 2, {"result_id": None})
    assert log.action == body["action"]
    assert client.get("/api/game").json()["state"] == state


def test_a_look_replay_is_applied_once(
    client: TestClient, started: dict[str, Any], sql: SqlRunner
) -> None:
    body = avatar_body(started["response"]["state"]["playthrough_id"], "look-5")
    first = client.post(ACTIONS, json=body).json()
    before = game_rows(sql, started["account"]["email"])
    response = client.post(ACTIONS, json=body)

    assert response.status_code == 200
    assert response.json()["result"] == {"result_id": None, "replayed": True}
    assert response.json()["state"] == first["state"]
    assert game_rows(sql, started["account"]["email"]) == before


def test_a_second_look_is_already_chosen(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = gifting["response"]["state"]
    before = game_rows(sql, gifting["account"]["email"])
    response = client.post(ACTIONS, json=avatar_body(state["playthrough_id"], "look-4"))

    assert_game_refusal(response, 409, ErrorCode.already_chosen, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


@pytest.mark.parametrize(
    ("row_kind", "code"),
    [
        ("past-the-gift", ErrorCode.already_chosen),
        # A life that isn't active is game_ended first (Story 2.6's check order).
        ("ended", ErrorCode.game_ended),
        ("completed", ErrorCode.game_ended),
    ],
)
def test_a_look_on_a_step_that_is_past_is_refused(
    client: TestClient, started: dict[str, Any], sql: SqlRunner, row_kind: str, code: ErrorCode
) -> None:
    playthrough_id = started["response"]["state"]["playthrough_id"]
    if row_kind == "past-the-gift":
        # A playthrough stored by Story 2.3 code: the gift is done and the document has
        # no `look` key at all.
        sql(
            "UPDATE playthroughs "
            "SET state = jsonb_set(state #- '{life,look}', '{life,gift_done}', 'true') "
            "WHERE id = :id",
            id=uuid.UUID(playthrough_id),
        )
    else:
        sql(
            "UPDATE playthroughs SET status = :s, "
            "state = jsonb_set(state, '{core,status}', to_jsonb(CAST(:s AS text))) "
            "WHERE id = :id",
            s=row_kind,
            id=uuid.UUID(playthrough_id),
        )
    current = client.get("/api/game").json()["state"]
    before = game_rows(sql, started["account"]["email"])
    response = client.post(ACTIONS, json=avatar_body(playthrough_id, "look-2"))

    assert_game_refusal(response, 409, code, current)
    assert game_rows(sql, started["account"]["email"]) == before
    if row_kind == "past-the-gift":
        # Never back to the look step; the scene shows the default look.
        assert (current["pending"], current["avatar"]) == ("none", None)
        assert current["life"]["look"] == "look-1"


def test_a_story_2_3_row_on_the_gift_step_gets_the_look_step_first(
    client: TestClient, started: dict[str, Any], sql: SqlRunner
) -> None:
    # Stored by Story 2.3 code before the gift: the document has no `look` key. No state
    # upgrade and no `clear-game-data`; the derived `pending` sends it to the look step.
    playthrough_id = started["response"]["state"]["playthrough_id"]
    sql(
        "UPDATE playthroughs SET state = state #- '{life,look}' WHERE id = :id",
        id=uuid.UUID(playthrough_id),
    )
    assert "look" not in _row(sql, playthrough_id).state["life"]
    current = client.get("/api/game")

    assert current.status_code == 200, current.text
    view = current.json()["state"]
    assert (view["pending"], view["gift"]) == ("setup_avatar", None)
    assert view["avatar"]["selected"] == view["life"]["look"] == "look-1"
    response = client.post(ACTIONS, json=avatar_body(playthrough_id, "look-6"))

    assert response.status_code == 200, response.text
    assert response.json()["state"]["pending"] == "setup_gift"
    assert _row(sql, playthrough_id).state["life"]["look"] == "look-6"


@pytest.mark.parametrize("look", ["look-7", ""])
def test_an_unknown_look_is_invalid_option(
    client: TestClient, started: dict[str, Any], sql: SqlRunner, look: str
) -> None:
    state = started["response"]["state"]
    before = game_rows(sql, started["account"]["email"])
    response = client.post(ACTIONS, json=avatar_body(state["playthrough_id"], look))

    assert_game_refusal(response, 422, ErrorCode.invalid_option, state)
    assert game_rows(sql, started["account"]["email"]) == before


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda b: b | {"action": b["action"] | {"look": None}}, "wrong_type"),
        (lambda b: b | {"action": {"type": "avatar_choice"}}, "missing"),
        (lambda b: b | {"action": b["action"] | {"look": 3}}, "wrong_type"),
    ],
    ids=["null", "omitted", "number"],
)
def test_a_bad_look_body_is_invalid_input_on_the_look(
    client: TestClient, started: dict[str, Any], sql: SqlRunner, change: Any, code: str
) -> None:
    before = game_rows(sql, started["account"]["email"])
    body = change(avatar_body(started["response"]["state"]["playthrough_id"]))
    response = client.post(ACTIONS, json=body)

    assert response.status_code == 422
    assert response.json() == {
        "code": "invalid_input",
        "message": MESSAGES[ErrorCode.invalid_input],
        "state": None,
        "fields": [{"field": "action.look", "code": code}],
    }
    assert game_rows(sql, started["account"]["email"]) == before


def test_a_look_for_another_month_or_playthrough_is_refused(
    client: TestClient, started: dict[str, Any], sql: SqlRunner
) -> None:
    state = started["response"]["state"]
    before = game_rows(sql, started["account"]["email"])
    wrong_month = client.post(ACTIONS, json=avatar_body(state["playthrough_id"], month=2))
    assert_game_refusal(wrong_month, 409, ErrorCode.wrong_month, state)
    foreign = client.post(ACTIONS, json=avatar_body(str(uuid.uuid4())))
    assert_game_refusal(foreign, 409, ErrorCode.game_changed, state)
    assert game_rows(sql, started["account"]["email"]) == before


def test_a_look_before_any_start_is_game_changed(client: TestClient, sql: SqlRunner) -> None:
    account = sign_up(client)
    none_view = client.get("/api/game").json()["state"]
    response = client.post(ACTIONS, json=avatar_body(str(uuid.uuid4())))

    assert_game_refusal(response, 409, ErrorCode.game_changed, none_view)
    assert game_rows(sql, account["email"]) == ([], [])


def test_a_reused_request_id_with_a_look_is_refused_with_the_view(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = gifting["response"]["state"]
    before = game_rows(sql, gifting["account"]["email"])
    body = gifting["body"] | {"action": gifting["body"]["action"] | {"look": "look-6"}}
    response = client.post(ACTIONS, json=body)

    assert_game_refusal(response, 422, ErrorCode.request_id_reused, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_gift_choice_on_the_look_step_is_the_wrong_step(
    client: TestClient, started: dict[str, Any], sql: SqlRunner
) -> None:
    state = started["response"]["state"]
    before = game_rows(sql, started["account"]["email"])
    response = client.post(ACTIONS, json=gift_body(state["playthrough_id"], SAVE_ALL))

    assert_game_refusal(response, 409, ErrorCode.wrong_step, state)
    assert game_rows(sql, started["account"]["email"]) == before


# --- the pengegave choice (spec 2.3's I/O matrix) ---------------------------------------------


def _gift_state(gifting: dict[str, Any]) -> dict[str, Any]:
    state: dict[str, Any] = gifting["response"]["state"]
    return state


def _out_of_range_purchase(amount: int) -> int:
    """A purchase this gift doesn't show: the newest phone below 16 000, else the new one."""
    return NEWEST if amount < 16000 else PHONE


def test_the_start_shows_the_gift_and_a_resume_shows_the_same_amount(
    client: TestClient, gifting: dict[str, Any]
) -> None:
    state = _gift_state(gifting)
    gift = state["gift"]
    assert gift["amount"] in range(10000, 30001, 1000)
    assert gift["heading"] == f"Du har fått {gift['amount'] // 1000}{NBSP}000{NBSP}kr"
    assert [o["option"] for o in gift["options"]][:2] == [SAVE_ALL, HALF]
    assert len(gift["options"]) == 4
    assert state["calendar"]["heading"] == "Januar · 15 år · 2026"
    assert state["results"] == []
    assert client.get("/api/game").json()["state"] == state


def test_a_gift_choice_moves_the_money_and_shows_the_result(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _gift_state(gifting)
    amount = state["gift"]["amount"]
    body = gift_body(state["playthrough_id"], SAVE_ALL)
    response = client.post(ACTIONS, json=body)

    assert response.status_code == 200, response.text
    envelope = response.json()
    assert envelope["result"] == {"result_id": "1-1", "replayed": False}
    after = envelope["state"]
    # The start is version 1 and the look version 2.
    assert (after["pending"], after["gift"], after["state_version"]) == ("none", None, 3)
    assert after["life"]["look"] == "look-2"
    (entry,) = after["results"]
    assert entry["id"] == "1-1"
    assert entry["heading"] == "Du sparte alt."
    # Saving all: stress −2 and social −2 show as wellbeing chips after the money (Story 2.7).
    assert [(c["kind"], c["text"]) for c in entry["chips"]][1:] == [
        ("stress", "Stress \u22122"),
        ("social", "Sosialt \u22122"),
    ]
    assert entry["chips"][0]["kind"] == "saved"
    assert [o["direction"] for o in entry["outcomes"]] == ["up", "down"]
    # The room's line for the result comes from the `belongings` slice (Story 8.1).
    assert after["room"]["results"] == [
        {
            "result_id": "1-1",
            "outcomes": [{"direction": "same", "text": "Rommet er likt."}],
            "alt": "Rommet: moped none.",
        }
    ]
    # The hub's wellbeing tile moves with the choice before continue: 18 (no fall at or
    # under 20), free time 100, social 58; 0.4 × 82 + 30 + 17.4 = 80.2.
    tile = after["wellbeing"]
    assert (tile["score"]["value"], tile["score"]["band"]) == (80, "good")
    assert [tile[part]["value"] for part in ("stress", "free_time", "social")] == [18, 100, 58]
    assert tile["average"] is None
    assert tile["footer"] == "Trivselsmålet er 50."

    (row,) = sql("SELECT * FROM playthroughs WHERE id = :id", id=uuid.UUID(state["playthrough_id"]))
    assert row.state_version == 3
    assert row.state["ledger"]["current"] == {"amount": 0, "parts": {}}
    assert row.state["ledger"]["savings"] == {"amount": amount, "parts": {"choice:1": amount}}
    assert row.state["life"]["gift_done"] is True
    assert row.state["choices"]["records"][0]["option"] == SAVE_ALL
    logs = sql("SELECT * FROM action_log WHERE playthrough_id = :id ORDER BY id", id=row.id)
    assert len(logs) == 3
    log = logs[-1]
    assert log.request_id == uuid.UUID(body["request_id"])
    assert (log.month, log.state_version, log.result) == (1, 3, {"result_id": "1-1"})
    assert log.action == body["action"]
    assert log.created_at == row.last_played_at


def test_a_gift_choice_replay_answers_the_result_id_and_writes_nothing(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    body = gift_body(_gift_state(gifting)["playthrough_id"], HALF)
    first = client.post(ACTIONS, json=body).json()
    before = game_rows(sql, gifting["account"]["email"])
    response = client.post(ACTIONS, json=body)

    assert response.status_code == 200
    assert response.json()["result"] == {"result_id": "1-1", "replayed": True}
    assert response.json()["state"] == first["state"]
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_replay_after_its_result_left_the_open_month_has_no_result_id(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    body = gift_body(_gift_state(gifting)["playthrough_id"], SAVE_ALL)
    assert client.post(ACTIONS, json=body).status_code == 200
    # As if the month had moved on: the open month's results no longer hold 1-1.
    sql(
        "UPDATE playthroughs SET state = jsonb_set(state, '{results,entries}', '[]') "
        "WHERE id = :id",
        id=uuid.UUID(body["playthrough_id"]),
    )
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 200
    assert response.json()["result"] == {"result_id": None, "replayed": True}


def test_a_second_gift_choice_is_already_chosen(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    playthrough_id = _gift_state(gifting)["playthrough_id"]
    done = client.post(ACTIONS, json=gift_body(playthrough_id, SAVE_ALL)).json()["state"]
    before = game_rows(sql, gifting["account"]["email"])
    response = client.post(ACTIONS, json=gift_body(playthrough_id, HALF))

    assert_game_refusal(response, 409, ErrorCode.already_chosen, done)
    assert game_rows(sql, gifting["account"]["email"]) == before


@pytest.mark.parametrize("option", ["seven", "minus-one", "out-of-range"])
def test_a_missing_or_hidden_option_is_invalid_option(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, option: str
) -> None:
    state = _gift_state(gifting)
    index = {
        "seven": 7,
        "minus-one": -1,
        "out-of-range": _out_of_range_purchase(state["gift"]["amount"]),
    }[option]
    before = game_rows(sql, gifting["account"]["email"])
    response = client.post(ACTIONS, json=gift_body(state["playthrough_id"], index))

    assert_game_refusal(response, 422, ErrorCode.invalid_option, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda b: b | {"action": b["action"] | {"option": "1"}}, "wrong_type"),
        (lambda b: b | {"action": b["action"] | {"option": None}}, "wrong_type"),
        (lambda b: b | {"action": {"type": "gift_choice"}}, "missing"),
    ],
    ids=["string", "null", "omitted"],
)
def test_a_bad_gift_body_is_invalid_input_on_the_option(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, change: Any, code: str
) -> None:
    before = game_rows(sql, gifting["account"]["email"])
    body = change(gift_body(_gift_state(gifting)["playthrough_id"]))
    response = client.post(ACTIONS, json=body)

    assert response.status_code == 422
    assert response.json() == {
        "code": "invalid_input",
        "message": MESSAGES[ErrorCode.invalid_input],
        "state": None,
        "fields": [{"field": "action.option", "code": code}],
    }
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_gift_choice_for_another_month_or_playthrough_is_refused(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _gift_state(gifting)
    before = game_rows(sql, gifting["account"]["email"])
    wrong_month = client.post(ACTIONS, json=gift_body(state["playthrough_id"], month=2))
    assert_game_refusal(wrong_month, 409, ErrorCode.wrong_month, state)
    foreign = client.post(ACTIONS, json=gift_body(str(uuid.uuid4())))
    assert_game_refusal(foreign, 409, ErrorCode.game_changed, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_gift_choice_before_any_start_is_game_changed(client: TestClient, sql: SqlRunner) -> None:
    account = sign_up(client)
    none_view = client.get("/api/game").json()["state"]
    response = client.post(ACTIONS, json=gift_body(str(uuid.uuid4())))

    assert_game_refusal(response, 409, ErrorCode.game_changed, none_view)
    assert game_rows(sql, account["email"]) == ([], [])


def test_the_gift_choice_updates_the_row_before_it_logs(app: FastAPI) -> None:
    writes: list[str] = []

    def record(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        verb = statement.lstrip().split(" ", 1)[0].upper()
        if verb in ("INSERT", "UPDATE", "DELETE"):
            writes.append(" ".join(statement.split()[:3]))

    with TestClient(app, raise_server_exceptions=False) as client:
        sign_up(client)
        started = client.post(ACTIONS, json=start_body(shown_version(client))).json()["state"]
        look = client.post(ACTIONS, json=avatar_body(started["playthrough_id"]))
        assert look.status_code == 200, look.text
        event.listen(app.state.engine.sync_engine, "before_cursor_execute", record)
        try:
            response = client.post(ACTIONS, json=gift_body(started["playthrough_id"]))
        finally:
            event.remove(app.state.engine.sync_engine, "before_cursor_execute", record)
    assert response.status_code == 200, response.text
    game_writes = [w for w in writes if "playthroughs" in w or "action_log" in w]
    assert game_writes == ["UPDATE playthroughs SET", "INSERT INTO action_log"]
    assert writes[-1] == "INSERT INTO action_log"


# --- a choice in an event (spec 2.5's I/O matrix) ----------------------------------------------
#
# The content fixtures' events: E-001 costs 100 or nothing, E-002's first option pays 100
# and sets the flag `lent_money`. Saving the whole gift leaves 0 on the current account;
# the gift's last shown option is a purchase that leaves at least 1 505. Since Story 3.4
# savings pay for an option too (FR-45), so a locked option needs savings set low by hand
# (`_set_savings`).


def _past_gift(client: TestClient, gifting: dict[str, Any], *, spend: bool) -> dict[str, Any]:
    """The gift chosen: saved in full (`spend=False`), or its last shown purchase."""
    state = _gift_state(gifting)
    option = state["gift"]["options"][-1]["option"] if spend else SAVE_ALL
    response = client.post(ACTIONS, json=gift_body(state["playthrough_id"], option))
    assert response.status_code == 200, response.text
    after: dict[str, Any] = response.json()["state"]
    return after


def _with_event(
    client: TestClient, sql: SqlRunner, state: dict[str, Any], event_id: str = "E-001"
) -> dict[str, Any]:
    prepare_event(sql, state["playthrough_id"], event_id)
    shown: dict[str, Any] = client.get("/api/game").json()["state"]
    return shown


def _set_savings(sql: SqlRunner, state: dict[str, Any], amount: int) -> None:
    """Savings set to `amount`, all of it the gift's (`choice:1`): a state no action
    reaches as quickly, for an option the current account and savings can't cover."""
    balance = {"amount": amount, "parts": {"choice:1": amount} if amount else {}}
    sql(
        "UPDATE playthroughs SET state = jsonb_set(state, '{ledger,savings}', "
        "CAST(:balance AS jsonb)) WHERE id = :id",
        balance=json.dumps(balance),
        id=uuid.UUID(state["playthrough_id"]),
    )


def test_a_stored_event_is_shown_with_the_facts_and_locked_options(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _past_gift(client, gifting, spend=False)
    # 0 on the current account and 40 in savings: the option's 100 lacks 60 (Story 3.4).
    _set_savings(sql, state, 40)
    state = _with_event(client, sql, state)
    assert state["pending"] == "event"
    event_part = state["event"]
    assert (event_part["event_id"], event_part["title"]) == ("E-001", "En hendelse")
    assert (event_part["heading"], event_part["text"]) == ("Hva nå?", "Noe skjer.")
    assert event_part["scene"] == {"alt": "Speil i skygge: Mak", "marker": "Mak"}
    assert [(f["key"], f["label"], f["amount"]) for f in event_part["facts"]] == [
        ("current", "Bruk", 0),
        ("savings", "Spar", 40),
        ("debt", "Gjeld", 0),
        ("fixed", "Faste", 0),
    ]
    assert event_part["facts"][3]["text"] == f"0{NBSP}kr i mnd."
    assert event_part["options"] == [
        {
            "option": 0,
            "text": "Betale",
            "amount": -100,
            "amount_text": f"\u2212100{NBSP}kr",
            "locked": True,
            "missing_text": f"Mangler 60{NBSP}kr",
            "action": None,
        },
        {
            "option": 1,
            "text": "La være",
            "amount": 0,
            "amount_text": f"0{NBSP}kr",
            "locked": False,
            "missing_text": None,
            "action": None,
        },
    ]
    # No wellbeing effect of an option before the pick (FR-13, AD-13): the event part's
    # options carry no stress or social field (the wellbeing tile and the gift's result
    # chips name them, so the whole view can't be searched).
    shown = client.get("/api/game").json()["state"]
    event = json.dumps(shown["event"])
    assert "stress" not in event and "social" not in event
    # No other part names them either: only the tile and the results do.
    rest = json.dumps({k: v for k, v in shown.items() if k not in ("wellbeing", "results")})
    assert "stress" not in rest and "social" not in rest


def test_an_event_choice_pays_records_and_shows_the_result(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _with_event(client, sql, _past_gift(client, gifting, spend=True))
    current = state["event"]["facts"][0]["amount"]
    assert state["event"]["options"][0]["locked"] is False
    body = event_body(state["playthrough_id"], 0)
    response = client.post(ACTIONS, json=body)

    assert response.status_code == 200, response.text
    envelope = response.json()
    assert envelope["result"] == {"result_id": "1-2", "replayed": False}
    after = envelope["state"]
    assert (after["pending"], after["event"], after["state_version"]) == ("none", None, 4)
    entry = after["results"][-1]
    assert entry["id"] == "1-2"
    assert entry["heading"] == "Du valgte: Betale."
    assert entry["chips"] == [
        {"kind": "spent", "amount": -100, "text": f"\u2212100{NBSP}kr brukt"},
        # The option's stress is 0, so only social life gets a chip (Story 2.7).
        {"kind": "social", "amount": 1, "text": "Sosialt +1"},
    ]
    assert [o["direction"] for o in entry["outcomes"]] == ["down"]

    row = _row(sql, state["playthrough_id"])
    assert row.state_schema == 3
    assert row.state["ledger"]["current"]["amount"] == current - 100
    assert row.state["ledger"]["choice_money"]["choice:2"] == -100
    record = row.state["choices"]["records"][-1]
    assert (record["seq"], record["event_id"], record["option"]) == (2, "E-001", 0)
    assert (record["stress"], record["social"]) == (0, 1)
    assert row.state["results"]["entries"][-1]["lines"] == [
        {"kind": "spent", "amount": -100, "cause": "choice:2", "effect": 0}
    ]
    logs = sql("SELECT * FROM action_log WHERE playthrough_id = :id ORDER BY id", id=row.id)
    assert (logs[-1].action, logs[-1].result) == (body["action"], {"result_id": "1-2"})


def test_several_effects_apply_in_content_order_over_http(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _with_event(client, sql, _past_gift(client, gifting, spend=True), "E-002")
    response = client.post(ACTIONS, json=event_body(state["playthrough_id"], 0))

    assert response.status_code == 200, response.text
    row = _row(sql, state["playthrough_id"])
    assert row.state["life"]["flags"] == ["lent_money"]
    assert [
        (line["kind"], line["effect"]) for line in row.state["results"]["entries"][-1]["lines"]
    ] == [
        ("spent", 0),
        ("flag_set", 1),
    ]
    entry = response.json()["state"]["results"][-1]
    assert [o["text"] for o in entry["outcomes"]][-1:] == ["Emma skylder deg penger."]
    room = response.json()["state"]["room"]
    assert room["results"][-1]["outcomes"] == [{"direction": "same", "text": "Rommet er likt."}]
    # A reload (or another device) gets the same room: it follows the stored state.
    assert client.get("/api/game").json()["state"]["room"] == room


def test_an_option_the_account_cant_cover_is_invalid_option_and_saves_nothing(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _past_gift(client, gifting, spend=False)
    _set_savings(sql, state, 99)
    state = _with_event(client, sql, state)
    before = game_rows(sql, gifting["account"]["email"])
    response = client.post(ACTIONS, json=event_body(state["playthrough_id"], 0))

    assert_game_refusal(response, 422, ErrorCode.invalid_option, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_second_event_choice_is_already_chosen_and_a_double_tap_replays(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _with_event(client, sql, _past_gift(client, gifting, spend=False))
    body = event_body(state["playthrough_id"], 1)
    first = client.post(ACTIONS, json=body)
    assert first.status_code == 200, first.text
    done = first.json()["state"]
    before = game_rows(sql, gifting["account"]["email"])

    replay = client.post(ACTIONS, json=body)
    assert replay.status_code == 200
    assert replay.json()["result"] == {"result_id": "1-2", "replayed": True}
    assert replay.json()["state"] == done
    again = client.post(ACTIONS, json=event_body(state["playthrough_id"], 0))
    assert_game_refusal(again, 409, ErrorCode.already_chosen, done)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_an_event_choice_during_setup_is_the_wrong_step(
    client: TestClient, started: dict[str, Any], sql: SqlRunner
) -> None:
    state = started["response"]["state"]
    prepare_event(sql, state["playthrough_id"], "E-001")
    before = game_rows(sql, started["account"]["email"])
    response = client.post(ACTIONS, json=event_body(state["playthrough_id"], 1))

    assert_game_refusal(
        response, 409, ErrorCode.wrong_step, client.get("/api/game").json()["state"]
    )
    assert game_rows(sql, started["account"]["email"]) == before


def test_an_event_choice_with_no_event_this_month_is_already_chosen(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _past_gift(client, gifting, spend=False)
    before = game_rows(sql, gifting["account"]["email"])
    response = client.post(ACTIONS, json=event_body(state["playthrough_id"], 1))

    assert_game_refusal(response, 409, ErrorCode.already_chosen, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


@pytest.mark.parametrize("option", [9, 2, -1])
def test_an_event_option_outside_the_list_is_invalid_option(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, option: int
) -> None:
    state = _with_event(client, sql, _past_gift(client, gifting, spend=True))
    before = game_rows(sql, gifting["account"]["email"])
    response = client.post(ACTIONS, json=event_body(state["playthrough_id"], option))

    assert_game_refusal(response, 422, ErrorCode.invalid_option, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda b: b | {"action": b["action"] | {"option": None}}, "wrong_type"),
        (lambda b: b | {"action": {"type": "event_choice"}}, "missing"),
        (lambda b: b | {"action": b["action"] | {"option": "0"}}, "wrong_type"),
    ],
    ids=["null", "omitted", "string"],
)
def test_a_bad_event_body_is_invalid_input_on_the_option(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, change: Any, code: str
) -> None:
    state = _with_event(client, sql, _past_gift(client, gifting, spend=True))
    before = game_rows(sql, gifting["account"]["email"])
    response = client.post(ACTIONS, json=change(event_body(state["playthrough_id"])))

    assert response.status_code == 422
    assert response.json() == {
        "code": "invalid_input",
        "message": MESSAGES[ErrorCode.invalid_input],
        "state": None,
        "fields": [{"field": "action.option", "code": code}],
    }
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_schema_1_row_is_upgraded_on_read_and_stored_at_the_next_action(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _past_gift(client, gifting, spend=False)
    playthrough_id = state["playthrough_id"]
    document = _row(sql, playthrough_id).state
    # As Story 2.4 code stored it: no `selection`, and the gift's result as saved/spent.
    del document["selection"]
    document["core"]["state_schema"] = 1
    for entry in document["results"]["entries"]:
        lines = entry.pop("lines")
        entry.pop("flags_before", None)
        entry["saved"] = sum(line["amount"] for line in lines if line["kind"] == "saved")
        entry["spent"] = -sum(line["amount"] for line in lines if line["kind"] == "spent")
    sql(
        "UPDATE playthroughs SET state = CAST(:doc AS jsonb), state_schema = 1 WHERE id = :id",
        doc=json.dumps(document),
        id=uuid.UUID(playthrough_id),
    )

    read = client.get("/api/game")
    assert read.status_code == 200, read.text
    assert read.json()["state"] == state
    assert _row(sql, playthrough_id).state_schema == 1  # a read never writes back
    shown = _with_event(client, sql, state)
    response = client.post(ACTIONS, json=event_body(playthrough_id, 1))
    assert response.status_code == 200, response.text
    assert shown["pending"] == "event"
    row = _row(sql, playthrough_id)
    assert (row.state_schema, row.state["core"]["state_schema"]) == (3, 3)


# --- continue to the next month (Story 2.6) -------------------------------------------------


def _continue(client: TestClient, state: dict[str, Any]) -> Any:
    body = continue_body(state["playthrough_id"], state["calendar"]["month"], state["plan_version"])
    return client.post(ACTIONS, json=body)


def _play_to(client: TestClient, state: dict[str, Any], month: int) -> dict[str, Any]:
    """Months played until `month` is open: each drawn event answered with its first
    option the view doesn't lock, then continue."""
    while state["calendar"]["month"] < month:
        if state["pending"] == "event":
            option = next(o["option"] for o in state["event"]["options"] if not o["locked"])
            body = event_body(state["playthrough_id"], option, month=state["calendar"]["month"])
            chosen = client.post(ACTIONS, json=body)
            assert chosen.status_code == 200, chosen.text
            state = chosen.json()["state"]
        response = _continue(client, state)
        assert response.status_code == 200, response.text
        state = response.json()["state"]
    return state


def test_continue_from_month_1_opens_a_quiet_february(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _past_gift(client, gifting, spend=False)
    assert state["hub"] == {
        "heading": "Hjem, januar",
        "scene": {"alt": "Selfie: Mak", "marker": "Mak"},
        "summary": "Første valg.",
        # January opened before the gift: no savings yet, so no interest chip (Story 3.1).
        "chips": [],
        # Nothing spent and no costs before 18: no month summary (Story 3.3).
        "month_summary": [],
        "continue_label": "Fortsett til februar",
        "completed": None,
    }
    response = _continue(client, state)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["result"] == {"result_id": None, "replayed": False}
    shown = body["state"]
    assert (shown["calendar"]["month"], shown["calendar"]["month_name"]) == (2, "Februar")
    assert (shown["plan_version"], shown["pending"], shown["results"]) == (0, "none", [])
    assert shown["state_version"] == state["state_version"] + 1
    assert shown["hub"]["continue_label"] == "Fortsett til mars"
    row = _row(sql, state["playthrough_id"])
    assert row.current_month == 2
    assert row.state["selection"] == {"month": 2, "event": None, "crisis": None}
    (logged,) = sql(
        "SELECT month, action, result FROM action_log WHERE playthrough_id = :id "
        "ORDER BY id DESC LIMIT 1",
        id=uuid.UUID(state["playthrough_id"]),
    )
    assert (logged.month, logged.action, logged.result) == (
        1,
        {"type": "continue", "plan_version": 0},
        {"result_id": None},
    )


def test_continue_into_april_draws_and_shows_a_stored_event(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _play_to(client, _past_gift(client, gifting, spend=False), 4)
    assert state["pending"] == "event"
    stored = _row(sql, state["playthrough_id"]).state["selection"]
    assert stored["month"] == 4
    assert stored["event"]["source"] == "library"
    assert stored["event"]["id"] in ("E-001", "E-002")  # E-003 needs a flag
    assert stored["event"]["version"] == 1
    assert state["event"]["event_id"] == stored["event"]["id"]


def test_year_end_is_true_in_december_only(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    # Story 4.1 (FR-15): the view's `year_end` and `year.end` in November, December and
    # January; the test content's December is quiet, so nothing is pending.
    state = _play_to(client, _past_gift(client, gifting, spend=False), 11)
    assert (state["year_end"], state["year"]["end"]) == (False, None)
    # Året's months (Story 4.2) come with every month: November is open.
    assert [m["open"] for m in state["year"]["months"][:11]] == [False] * 10 + [True]
    state = _play_to(client, state, 12)
    assert (state["pending"], state["year_end"]) == ("none", True)
    end = state["year"]["end"]
    assert (end["year"], end["heading"]) == (2026, "2026 er over")
    # The gift saved in full earns interest on savings (Story 3.1), so the interest chip
    # shows; it shows only above 0.
    assert [chip["kind"] for chip in end["chips"]] == ["in", "out", "interest"]
    assert (end["teaser"]["option"], end["teaser"]["price_text"]) == (
        "moped_licence",
        "12 000 kr",
    )
    # A read shows it again: the frontend's page session alone closes it.
    assert client.get("/api/game").json()["state"]["year_end"] is True
    state = _play_to(client, state, 13)
    assert (state["year_end"], state["year"]["end"]) == (False, None)


def test_continue_before_the_months_choice_is_cannot_continue_with_the_view(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _play_to(client, _past_gift(client, gifting, spend=False), 4)
    before = game_rows(sql, gifting["account"]["email"])
    response = _continue(client, state)

    assert_game_refusal(response, 409, ErrorCode.cannot_continue, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_continue_on_a_setup_step_is_cannot_continue(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = gifting["response"]["state"]
    before = game_rows(sql, gifting["account"]["email"])
    response = _continue(client, state)

    assert_game_refusal(response, 409, ErrorCode.cannot_continue, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda body: body | {"month": 2}, ErrorCode.wrong_month),
        (
            lambda body: body | {"action": body["action"] | {"plan_version": 1}},
            ErrorCode.plan_changed,
        ),
        (
            lambda body: body | {"playthrough_id": str(uuid.uuid4())},
            ErrorCode.game_changed,
        ),
    ],
    ids=["wrong-month", "stale-plan", "other-playthrough"],
)
def test_a_stale_continue_is_refused_with_the_view(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, change: Any, code: ErrorCode
) -> None:
    state = _past_gift(client, gifting, spend=False)
    before = game_rows(sql, gifting["account"]["email"])
    body = change(continue_body(state["playthrough_id"], 1, 0))
    response = client.post(ACTIONS, json=body)

    assert_game_refusal(response, 409, code, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_the_same_continue_twice_opens_one_month(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _past_gift(client, gifting, spend=False)
    body = continue_body(state["playthrough_id"], 1, 0)
    first = client.post(ACTIONS, json=body)
    assert first.status_code == 200, first.text
    after = game_rows(sql, gifting["account"]["email"])
    again = client.post(ACTIONS, json=body)

    assert again.status_code == 200, again.text
    assert again.json()["result"] == {"result_id": None, "replayed": True}
    assert again.json()["state"] == first.json()["state"]
    assert again.json()["state"]["calendar"]["month"] == 2
    assert game_rows(sql, gifting["account"]["email"]) == after


@pytest.mark.parametrize(
    ("action", "fields"),
    [
        ({"type": "continue"}, [{"field": "action.plan_version", "code": "missing"}]),
        (
            {"type": "continue", "plan_version": None},
            [{"field": "action.plan_version", "code": "wrong_type"}],
        ),
        (
            {"type": "continue", "plan_version": "0"},
            [{"field": "action.plan_version", "code": "wrong_type"}],
        ),
    ],
    ids=["omitted", "null", "string"],
)
def test_a_bad_continue_body_is_invalid_input_on_the_plan_version(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, action: Any, fields: Any
) -> None:
    state = _past_gift(client, gifting, spend=False)
    before = game_rows(sql, gifting["account"]["email"])
    body = continue_body(state["playthrough_id"], 1) | {"action": action}
    response = client.post(ACTIONS, json=body)

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "invalid_input"
    assert response.json()["state"] is None
    assert response.json()["fields"] == fields
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_month_60_completes_the_life_and_later_actions_are_game_ended(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _play_to(client, _past_gift(client, gifting, spend=False), 60)
    assert state["hub"]["continue_label"] == "Se hvordan det gikk"
    assert state["calendar"]["next_month_name"] is None
    last = continue_body(state["playthrough_id"], 60, state["plan_version"])
    response = client.post(ACTIONS, json=last)
    assert response.status_code == 200, response.text
    shown = response.json()["state"]
    assert (shown["status"], shown["calendar"]["month"], shown["pending"]) == (
        "completed",
        60,
        "none",
    )
    assert shown["hub"]["continue_label"] is None
    assert shown["hub"]["completed"] == "Livet er ferdig."
    row = _row(sql, state["playthrough_id"])
    assert (row.status, row.current_month) == ("completed", 60)

    before = game_rows(sql, gifting["account"]["email"])
    # The identical month-60 continue again: the replayed answer, before game_ended.
    again = client.post(ACTIONS, json=last)
    assert again.status_code == 200, again.text
    assert again.json()["result"] == {"result_id": None, "replayed": True}
    assert again.json()["state"] == shown
    assert game_rows(sql, gifting["account"]["email"]) == before
    for body in (
        continue_body(state["playthrough_id"], 60),
        event_body(state["playthrough_id"], 0, month=60),
        avatar_body(state["playthrough_id"], month=60),
        # The game-ended check comes before the month check.
        continue_body(state["playthrough_id"], 61),
    ):
        refused = client.post(ACTIONS, json=body)
        assert_game_refusal(refused, 409, ErrorCode.game_ended, shown)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_continue_refusals_are_logged_with_the_guards_reason(
    client: TestClient, gifting: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    assert _continue(client, gifting["response"]["state"]).status_code == 409
    (refusal,) = [r for r in caplog.records if r.getMessage() == "game request refused"]
    assert (refusal.__dict__["code"], refusal.__dict__["reason"]) == (
        "cannot_continue",
        "setup_gift",
    )


# --- the contract ------------------------------------------------------------------------------


# One valid request per action member (AD-4); a new member must add its own. Each makes
# its body from the client, after the steps it needs (the look needs a start, the gift
# choice a start and a look).
def _valid_start(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    return start_body(shown_version(client), "debt_free")


def _valid_avatar_choice(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    started = client.post(ACTIONS, json=start_body(shown_version(client))).json()["state"]
    return avatar_body(started["playthrough_id"], "look-6")


def _valid_gift_choice(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    looked = client.post(ACTIONS, json=_valid_avatar_choice(client, sql)).json()["state"]
    return gift_body(looked["playthrough_id"], 0)


def _valid_event_choice(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    prepare_event(sql, gifted["playthrough_id"], "E-001")
    return event_body(gifted["playthrough_id"], 1)


def _valid_continue(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    return continue_body(gifted["playthrough_id"], 1, gifted["plan_version"])


def _valid_transfer(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    return transfer_body(gifted["playthrough_id"], "savings", 100)


def _valid_bsu_deposit(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    moved = client.post(ACTIONS, json=transfer_body(gifted["playthrough_id"], "savings", 100))
    return bsu_deposit_body(moved.json()["state"]["playthrough_id"], 100)


def _valid_bsu_withdraw(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    deposited = client.post(ACTIONS, json=_valid_bsu_deposit(client, sql)).json()["state"]
    return bsu_withdraw_body(deposited["playthrough_id"])


def _valid_set_spending_level(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    return spending_level_body(gifted["playthrough_id"], "high")


def _valid_stop_cost(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    _store_cost(sql, gifted)
    return stop_cost_body(gifted["playthrough_id"], "choice:1")


def _valid_take_job(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    march = _play_to(client, gifted, 3)
    return take_job_body(march["playthrough_id"], "part_time_job", 3)


def _valid_quit_job(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    taken = client.post(ACTIONS, json=_valid_take_job(client, sql)).json()["state"]
    return quit_job_body(taken["playthrough_id"], 3)


def _month_13_with_money(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Month 13 open, with 30 000 kr on savings whatever the gift was."""
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    state = _play_to(client, gifted, 13)
    set_savings(sql, state["playthrough_id"], 30_000)
    return state


def _valid_take_option(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """The moped licence (an open option of the API content, Story 5.4) in month 13. A job
    is taken with `take_job` (Story 6.3) and the moped with `buy_moped` (Story 8.3), so
    `take_option` refuses both."""
    state = _month_13_with_money(client, sql)
    return take_option_body(state["playthrough_id"], "moped_licence", month=13)


def _valid_buy_moped(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 8.3: a used moped in month 13 (the API content's item needs no licence)."""
    state = _month_13_with_money(client, sql)
    return buy_moped_body(state["playthrough_id"], "used", month=13)


def _valid_sell_moped(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    bought = client.post(ACTIONS, json=_valid_buy_moped(client, sql)).json()["state"]
    return sell_moped_body(bought["playthrough_id"], month=13)


def _valid_take_gift_moped(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 8.4: the gift moped in month 13, its offer M-081 put among the arrivals."""
    state = _month_13_with_money(client, sql)
    add_arrived(sql, state["playthrough_id"], "M-081", 13)
    return take_gift_moped_body(state["playthrough_id"], month=13)


def _valid_borrow_car(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 8.5: borrowing the car from next month, with the car licence stored."""
    state = _month_13_with_money(client, sql)
    give_car_licence(sql, state["playthrough_id"], 13)
    return borrow_car_body(state["playthrough_id"], True, month=13)


def _valid_end_early(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """A life past the gift (Story 4.6: end early is refused during setup)."""
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    return end_early_body(gifted["playthrough_id"])


def _valid_take_card(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 7.1: the part-time job from month 3, so months 35-37 each pay a wage (a steady
    wage, rule 8), then the card in month 37, the whole bill each month."""
    taken = client.post(ACTIONS, json=_valid_take_job(client, sql)).json()["state"]
    state = _play_to(client, taken, 37)
    action = {"type": "take_card", "payment": {"mode": "full"}}
    return plan_body(state["playthrough_id"], action, 37)


def _with_card(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """The card taken in month 37 (Story 7.1)."""
    response = client.post(ACTIONS, json=_valid_take_card(client, sql))
    assert response.status_code == 200, response.text
    return response.json()["state"]


def _valid_set_card_payment(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    state = _with_card(client, sql)
    action = {"type": "set_card_payment", "payment": {"mode": "fixed", "amount": 500}}
    return plan_body(state["playthrough_id"], action, 37)


def _valid_pay_card(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """An extra payment on a card that owes 1 000 kr (stored by hand: card use is Story
    7.2's), from the wages on the current account."""
    state = _with_card(client, sql)
    owed = {"amount": 1000, "parts": {"system:card_interest": 1000}}
    sql(
        "UPDATE playthroughs SET state = jsonb_set(state, '{ledger,card}', "
        "CAST(:owed AS jsonb)) WHERE id = :id",
        owed=json.dumps(owed),
        id=uuid.UUID(state["playthrough_id"]),
    )
    return plan_body(state["playthrough_id"], {"type": "pay_card", "amount": 100}, 37)


def _valid_set_card_use(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 7.2: «Bruk kortet» on, on the card taken in month 37."""
    state = _with_card(client, sql)
    return plan_body(state["playthrough_id"], {"type": "set_card_use", "on": True}, 37)


def _valid_answer_card_warning(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 7.6: the card owes 3 000 kr (stored by hand) on «det minste», so month 38's
    bill isn't paid in full and brings the card warning; «Ikke gjør noe nå» answers it."""
    state = _with_card(client, sql)
    owed = {"amount": 3000, "parts": {"system:spending": 3000}}
    sql(
        "UPDATE playthroughs SET state = jsonb_set(jsonb_set(state, '{ledger,card}', "
        "CAST(:owed AS jsonb)), '{credit,card,payment}', CAST(:payment AS jsonb)) "
        "WHERE id = :id",
        owed=json.dumps(owed),
        payment=json.dumps({"mode": "minimum", "amount": None}),
        id=uuid.UUID(state["playthrough_id"]),
    )
    warned = _play_to(client, state, 38)
    assert warned["pending"] == "event"
    assert warned["credit"]["card"]["warning"] is not None
    action = {"type": "answer_card_warning", "option": "nothing"}
    return plan_body(warned["playthrough_id"], action, 38)


def _valid_ask_family(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 7.4: asking family in the API content's family event (E-090), stored as month
    1's event."""
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    prepare_event(sql, gifted["playthrough_id"], "E-090")
    return plan_body(gifted["playthrough_id"], {"type": "ask_family", "option": 1}, 1)


def _valid_pay_family_loan(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 7.4: 100 kr of a family loan of 1 000 kr (stored by hand) paid back from the
    gift on the current account."""
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    owed = {"amount": 1000, "parts": {"system:family": 1000}}
    loan = {"taken_month": 1, "amount": 1000, "instalments": [500, 500]}
    sql(
        "UPDATE playthroughs SET state = jsonb_set(jsonb_set(state, '{ledger,family_loan}', "
        "CAST(:owed AS jsonb)), '{credit,family_loan}', CAST(:loan AS jsonb)) "
        "WHERE id = :id",
        owed=json.dumps(owed),
        loan=json.dumps(loan),
        id=uuid.UUID(gifted["playthrough_id"]),
    )
    action = {"type": "pay_family_loan", "amount": 100}
    return plan_body(gifted["playthrough_id"], action, 1)


def _valid_take_loan(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 7.3: the part-time job's steady wage, then the smallest consumer loan in month
    37."""
    taken = client.post(ACTIONS, json=_valid_take_job(client, sql)).json()["state"]
    state = _play_to(client, taken, 37)
    action = {"type": "take_loan", "amount": 5000, "term": 12}
    return plan_body(state["playthrough_id"], action, 37)


def _valid_pay_loan(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 7.3: 100 kr of a consumer loan of 1 000 kr (stored by hand) paid back from the
    gift on the current account."""
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    owed = {"amount": 1000, "parts": {"system:consumer_loan": 1000}}
    loan = {"taken_month": 1, "amount": 1000, "term": 12, "payment": 90, "choice_seq": 1}
    sql(
        "UPDATE playthroughs SET state = jsonb_set(jsonb_set(state, '{ledger,consumer_loan}', "
        "CAST(:owed AS jsonb)), '{credit,loan}', CAST(:loan AS jsonb)) "
        "WHERE id = :id",
        owed=json.dumps(owed),
        loan=json.dumps(loan),
        id=uuid.UUID(gifted["playthrough_id"]),
    )
    return plan_body(gifted["playthrough_id"], {"type": "pay_loan", "amount": 100}, 1)


def _valid_pay_payment_plan(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 7.8: 100 kr of a payment plan of 1 000 kr (stored by hand) paid back from the
    gift on the current account."""
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    owed = {"amount": 1000, "parts": {"system:payment_plan": 1000}}
    plan = {"taken_month": 1, "amount": 1000, "term": 12, "payment": 94}
    sql(
        "UPDATE playthroughs SET state = jsonb_set(jsonb_set(state, '{ledger,payment_plan}', "
        "CAST(:owed AS jsonb)), '{credit,plan}', CAST(:plan AS jsonb)) "
        "WHERE id = :id",
        owed=json.dumps(owed),
        plan=json.dumps(plan),
        id=uuid.UUID(gifted["playthrough_id"]),
    )
    return plan_body(gifted["playthrough_id"], {"type": "pay_payment_plan", "amount": 100}, 1)


def _place(state: dict[str, Any], activity: str = "A-005", **extra: Any) -> dict[str, Any]:
    action = {"type": "place_activity", "activity": activity}
    action |= {"plan_version": state["plan_version"]} | extra
    return plan_body(state["playthrough_id"], action, state["calendar"]["month"])


def _valid_place_activity(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 6.1: «Kafé med en venn» on the first free evening, paid from the gift."""
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    return _place(gifted)


def _valid_remove_activity(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    placed = client.post(ACTIONS, json=_valid_place_activity(client, sql)).json()["state"]
    action = {"type": "remove_activity", "slot": 1, "plan_version": placed["plan_version"]}
    return plan_body(placed["playthrough_id"], action)


def _valid_repeat_plan(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    placed = client.post(ACTIONS, json=_valid_place_activity(client, sql)).json()["state"]
    february = _play_to(client, placed, 2)
    action = {"type": "repeat_plan", "plan_version": february["plan_version"]}
    return plan_body(february["playthrough_id"], action, 2)


ASK_MORE = {"type": "ask_hours", "direction": "more"}
ANSWER_YES = {"type": "answer_work_offer", "offer": "hours", "answer": "yes"}
END_SHIFTS = {"type": "end_extra_shifts"}


def _store_work(sql: SqlRunner, state: dict[str, Any], key: str, items: list[Any]) -> None:
    """Story 6.6: the `work` section's `key` (`offers`, `extra_shifts`) stored as given."""
    sql(
        "UPDATE playthroughs SET state = jsonb_set(state, ARRAY['work', :key], "
        "CAST(:items AS jsonb)) WHERE id = :id",
        key=key,
        items=json.dumps(items),
        id=uuid.UUID(state["playthrough_id"]),
    )


# Month 3's open hours offer, and extra shifts from month 4 (Story 6.6), as stored.
HOURS_OFFER = {
    "month": 3,
    "kind": "hours",
    "direction": "more",
    "weekly_hours": "12",
    "extra_hours": "2",
}
EXTRA_SHIFTS = {"start_month": 4, "end_month": 6, "hours": "2", "offered_month": 3}


def _taken_in_march(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    taken: dict[str, Any] = client.post(ACTIONS, json=_valid_take_job(client, sql)).json()["state"]
    return taken


def _valid_ask_hours(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    taken = _taken_in_march(client, sql)
    return work_body(taken["playthrough_id"], ASK_MORE, 3)


def _valid_answer_work_offer(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    taken = _taken_in_march(client, sql)
    _store_work(sql, taken, "offers", [HOURS_OFFER])
    return work_body(taken["playthrough_id"], ANSWER_YES, 3)


def _valid_end_extra_shifts(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    taken = _taken_in_march(client, sql)
    _store_work(sql, taken, "extra_shifts", [EXTRA_SHIFTS])
    return work_body(taken["playthrough_id"], END_SHIFTS, 3)


# Story 6.7: a job running in month 1 and a one-off shift offered then, as stored.
JOB_FROM_JANUARY = {
    "option": "part_time_job",
    "weekly_hours": "10",
    "start_month": 1,
    "choice_seq": 1,
}
SHIFT_OFFER = {"month": 1, "shift": "evening_shift", "hours": "4"}


def _valid_place_shift(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    _store_work(sql, gifted, "jobs", [JOB_FROM_JANUARY])
    _store_work(sql, gifted, "shift_offers", [SHIFT_OFFER])
    action = {"type": "place_shift", "shift": "evening_shift"}
    action |= {"plan_version": gifted["plan_version"]}
    return plan_body(gifted["playthrough_id"], action, gifted["calendar"]["month"])


CRISIS_ITEM = {"source": "library", "id": "E-130", "version": 1}


def _valid_crisis_choice(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 7.7: month 1 stored as a crisis month (a crisis run, the below-zero crisis
    event in `selection.crisis`), so `crisis_choice` with ignore takes its step."""
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    snapshot = {"current": 0, "savings": 0, "card": 0, "overdue": 0, "net_debt": 0}
    run = {"month": 1, "start": snapshot}
    sql(
        "UPDATE playthroughs SET state = jsonb_set(jsonb_set(jsonb_set(state, "
        "'{selection}', CAST(:selection AS jsonb)), '{credit,crises}', "
        "CAST(:runs AS jsonb)), '{triggers,crisis}', CAST(:crisis AS jsonb)) WHERE id = :id",
        selection=json.dumps({"month": 1, "event": None, "crisis": CRISIS_ITEM}),
        runs=json.dumps([run]),
        crisis=json.dumps({"month": 1, "true": ["below_zero"]}),
        id=uuid.UUID(gifted["playthrough_id"]),
    )
    action = {"type": "crisis_choice", "option": "ignore"}
    return plan_body(gifted["playthrough_id"], action, 1)


VALID_ACTIONS = {
    "start": _valid_start,
    "avatar_choice": _valid_avatar_choice,
    "gift_choice": _valid_gift_choice,
    "event_choice": _valid_event_choice,
    "continue": _valid_continue,
    "transfer": _valid_transfer,
    "bsu_deposit": _valid_bsu_deposit,
    "bsu_withdraw": _valid_bsu_withdraw,
    "set_spending_level": _valid_set_spending_level,
    "stop_cost": _valid_stop_cost,
    "take_job": _valid_take_job,
    "quit_job": _valid_quit_job,
    "take_option": _valid_take_option,
    "buy_moped": _valid_buy_moped,
    "sell_moped": _valid_sell_moped,
    "take_gift_moped": _valid_take_gift_moped,
    "borrow_car": _valid_borrow_car,
    "end_early": _valid_end_early,
    "place_activity": _valid_place_activity,
    "remove_activity": _valid_remove_activity,
    "repeat_plan": _valid_repeat_plan,
    "ask_hours": _valid_ask_hours,
    "answer_work_offer": _valid_answer_work_offer,
    "end_extra_shifts": _valid_end_extra_shifts,
    "place_shift": _valid_place_shift,
    "take_card": _valid_take_card,
    "set_card_payment": _valid_set_card_payment,
    "pay_card": _valid_pay_card,
    "set_card_use": _valid_set_card_use,
    "answer_card_warning": _valid_answer_card_warning,
    "ask_family": _valid_ask_family,
    "pay_family_loan": _valid_pay_family_loan,
    "take_loan": _valid_take_loan,
    "pay_loan": _valid_pay_loan,
    "crisis_choice": _valid_crisis_choice,
    "pay_payment_plan": _valid_pay_payment_plan,
}


def test_one_valid_request_per_action_member(app: FastAPI, sql: SqlRunner) -> None:
    assert set(VALID_ACTIONS) == app.state.kernel.action_tags
    for make in VALID_ACTIONS.values():
        with TestClient(app, raise_server_exceptions=False) as client:
            sign_up(client)
            response = client.post(ACTIONS, json=make(client, sql))
            assert response.status_code == 200, response.text


def _refs(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "$ref" and isinstance(value, str):
                yield value
            else:
                yield from _refs(value)
    elif isinstance(node, list):
        for item in node:
            yield from _refs(item)


def test_every_openapi_ref_resolves(app: FastAPI) -> None:
    schema = app.openapi()
    refs = set(_refs(schema))
    assert "#/components/schemas/GameRequest" in refs
    assert "#/components/schemas/StartAction" in refs
    schemas = schema["components"]["schemas"]
    for ref in refs:
        assert ref.startswith("#/components/schemas/"), ref
        assert ref.removeprefix("#/components/schemas/") in schemas, ref


def test_the_game_routes_declare_their_refusals_with_the_game_envelope(app: FastAPI) -> None:
    paths = app.openapi()["paths"]
    for path, method in (("/api/game", "get"), (ACTIONS, "post")):
        responses = paths[path][method]["responses"]
        for status in ("401", "409", "422", "500"):
            schema = responses[status]["content"]["application/json"]["schema"]
            assert schema == {"$ref": "#/components/schemas/GameErrorEnvelope"}


# --- the bank and the transfer (spec 3.1's I/O matrix) -----------------------------------------


def _saved(client: TestClient, gifting: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """The gift saved in full: the state, and what is on the savings account."""
    state = _past_gift(client, gifting, spend=False)
    savings = state["bank"]["accounts"][1]["amount"]
    assert savings > 0
    return state, savings


def _transfer(client: TestClient, state: dict[str, Any], source: str, amount: Any) -> Any:
    body = transfer_body(state["playthrough_id"], source, amount, state["calendar"]["month"])
    return client.post(ACTIONS, json=body)


def test_a_transfer_moves_the_money_and_shows_it_in_the_bank(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state, savings = _saved(client, gifting)
    choices = _row(sql, state["playthrough_id"]).state["choices"]
    moved = _transfer(client, state, "savings", 1000)
    assert moved.status_code == 200, moved.text
    assert moved.json()["result"] == {"result_id": None, "replayed": False}
    back = _transfer(client, moved.json()["state"], "current", 400)
    assert back.status_code == 200, back.text
    bank = back.json()["state"]["bank"]
    assert [(a["key"], a["amount"]) for a in bank["accounts"]] == [
        ("current", 600),
        ("savings", savings - 600),
    ]
    assert bank["accounts"][0]["amount_text"] == f"600{NBSP}kr"
    # Newest first: the two transfers, then the gift's own move and the pengegave.
    assert [(e["key"], e["text"], e["amount"]) for e in bank["entries"][:2]] == [
        ("move", "Post to_savings", 400),
        ("move", "Post to_current", 1000),
    ]
    to_savings, to_current, _ = bank["directions"]
    assert (to_savings["max"], to_savings["range_hint"]) == (600, f"Fra 1{NBSP}kr til 600{NBSP}kr")
    assert to_current["max"] == savings - 600
    row = _row(sql, state["playthrough_id"])
    # No choice is used, and the gift's choice still owns the savings (carried causes).
    assert row.state["choices"] == choices
    assert set(row.state["ledger"]["savings"]["parts"]) == {"choice:1"}
    assert row.state["ledger"]["entries"][-1]["cause"] == "system:transfer"


def test_a_transfer_above_the_source_is_out_of_range_with_the_view(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state, savings = _saved(client, gifting)
    before = game_rows(sql, gifting["account"]["email"])
    shown = client.get("/api/game").json()["state"]
    response = _transfer(client, state, "savings", savings + 1)
    assert_game_refusal(response, 422, ErrorCode.amount_out_of_range, shown)
    error = response.json()["state"]["bank"]["directions"][1]["range_error"]
    assert error == f"Velg et beløp fra 1{NBSP}kr til {savings:,}{NBSP}kr.".replace(",", NBSP)
    assert game_rows(sql, gifting["account"]["email"]) == before


@pytest.mark.parametrize(
    ("amount", "code"),
    [
        (0, ErrorCode.amount_not_positive),
        (-5, ErrorCode.amount_not_positive),
        (12.5, ErrorCode.amount_not_whole),
        (12.0, ErrorCode.amount_not_whole),
    ],
)
def test_a_zero_negative_or_fractional_amount_is_refused_with_the_view(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, amount: Any, code: ErrorCode
) -> None:
    state, _ = _saved(client, gifting)
    before = game_rows(sql, gifting["account"]["email"])
    shown = client.get("/api/game").json()["state"]
    assert_game_refusal(_transfer(client, state, "savings", amount), 422, code, shown)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_fractional_amount_reaches_the_server_as_a_json_float(
    client: TestClient, gifting: dict[str, Any]
) -> None:
    """`12.0` stays a float on the wire, so it is `amount_not_whole`, never 12 kroner."""
    state, _ = _saved(client, gifting)
    body = transfer_body(state["playthrough_id"], "savings", 0)
    raw = json.dumps(body).replace('"amount": 0', '"amount": 12.0')
    response = client.post(ACTIONS, content=raw, headers={"content-type": "application/json"})
    assert response.json()["code"] == "amount_not_whole"


@pytest.mark.parametrize("amount", ["12", True, None])
def test_a_transfer_amount_of_another_type_is_invalid_input(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, amount: Any
) -> None:
    state, _ = _saved(client, gifting)
    before = game_rows(sql, gifting["account"]["email"])
    response = _transfer(client, state, "savings", amount)
    assert response.status_code == 422, response.text
    assert (response.json()["code"], response.json()["state"]) == ("invalid_input", None)
    assert {f["field"].split(".")[1] for f in response.json()["fields"]} == {"amount"}
    assert game_rows(sql, gifting["account"]["email"]) == before


@pytest.mark.parametrize("source", ["bsu", "loan"])
def test_a_transfer_from_an_account_that_isnt_a_source_is_invalid_input(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, source: str
) -> None:
    """Only the current account and savings are transfer sources, also after Story 3.2
    adds `bsu` to the ledger's accounts (spec 3.1 review fixes' matrix)."""
    state, _ = _saved(client, gifting)
    before = game_rows(sql, gifting["account"]["email"])
    response = _transfer(client, state, source, 1)
    assert response.status_code == 422, response.text
    assert (response.json()["code"], response.json()["state"]) == ("invalid_input", None)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_transfer_before_the_gift_is_the_wrong_step(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _gift_state(gifting)
    # The bank offers none: both directions are locked with the setup's reason.
    reasons = {d["locked_reason"] for d in state["bank"]["directions"]}
    assert reasons == {"Du kan flytte penger når oppstarten er ferdig."}
    before = game_rows(sql, gifting["account"]["email"])
    response = _transfer(client, state, "current", 1)
    assert_game_refusal(response, 409, ErrorCode.wrong_step, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_stale_ended_or_repeated_transfer(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state, _ = _saved(client, gifting)
    stale = transfer_body(state["playthrough_id"], "savings", 10, month=2)
    assert_game_refusal(client.post(ACTIONS, json=stale), 409, ErrorCode.wrong_month, state)
    body = transfer_body(state["playthrough_id"], "savings", 10)
    first = client.post(ACTIONS, json=body)
    assert first.status_code == 200, first.text
    before = game_rows(sql, gifting["account"]["email"])
    again = client.post(ACTIONS, json=body)
    assert again.json()["result"] == {"result_id": None, "replayed": True}
    assert again.json()["state"] == first.json()["state"]
    assert game_rows(sql, gifting["account"]["email"]) == before
    sql(
        "UPDATE playthroughs SET status = 'completed', "
        "state = jsonb_set(state, '{core,status}', '\"completed\"') WHERE id = :id",
        id=uuid.UUID(state["playthrough_id"]),
    )
    ended = client.get("/api/game").json()["state"]
    locked = {d["locked_reason"] for d in ended["bank"]["directions"]}
    assert locked == {"Livet er ferdig, så du kan ikke flytte penger."}
    refused = client.post(ACTIONS, json=transfer_body(state["playthrough_id"], "savings", 10))
    assert_game_refusal(refused, 409, ErrorCode.game_ended, ended)


def test_an_empty_source_is_locked_in_the_view(client: TestClient, gifting: dict[str, Any]) -> None:
    state, _ = _saved(client, gifting)
    to_savings = state["bank"]["directions"][0]
    assert (to_savings["min"], to_savings["max"]) == (1, 0)
    assert to_savings["locked_reason"] == "Du har ingen penger å flytte herfra."


def test_a_transfer_works_while_the_months_event_waits(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    """Under the event gate the bank still works (AD-17). Since Story 3.4 an option counts
    the current account and savings together, so moving money between them doesn't change
    whether it can be picked."""
    state, _ = _saved(client, gifting)
    state = _with_event(client, sql, state, "E-001")
    assert state["pending"] == "event"
    assert state["event"]["options"][0]["locked"] is False
    moved = _transfer(client, state, "savings", 100)
    assert moved.status_code == 200, moved.text
    shown = moved.json()["state"]
    assert shown["pending"] == "event"
    assert shown["event"]["options"][0]["locked"] is False


def test_an_option_is_paid_from_savings_and_hjem_and_the_bank_show_the_move(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    """0 on the current account: savings cover the option's 100 (FR-45, Story 3.4)."""
    state, savings = _saved(client, gifting)
    state = _with_event(client, sql, state, "E-001")
    response = client.post(ACTIONS, json=event_body(state["playthrough_id"], 0))
    assert response.status_code == 200, response.text
    shown = response.json()["state"]
    assert [a["amount"] for a in shown["bank"]["accounts"][:2]] == [0, savings - 100]
    entries = [(e["key"], e["kind"], e["amount"]) for e in shown["bank"]["entries"]]
    assert entries[:2] == [("out", "out_purchases", -100), ("move", "savings_cover", 100)]
    cover = [row for row in shown["hub"]["month_summary"] if row["id"] == "money.cover"]
    assert [(r["amount"], r["amount_text"], r["key"]) for r in cover] == [
        (100, f"100{NBSP}kr", "move")
    ]


def test_continue_credits_interest_and_the_hub_shows_the_chip(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state, savings = _saved(client, gifting)
    assert state["hub"]["chips"] == []
    response = _continue(client, state)
    assert response.status_code == 200, response.text
    shown = response.json()["state"]
    (chip,) = shown["hub"]["chips"]
    row = _row(sql, state["playthrough_id"])
    earned = row.state["ledger"]["totals"]["interest"]["earned"]
    assert chip["kind"] == "interest" and chip["amount"] == earned
    assert chip["text"] == f"+{earned}{NBSP}kr rente"
    # The gift's savings × 2,87 % ÷ 12 isn't whole kroner, so the last line says «≈».
    assert (savings * 287) % 120_000 != 0
    assert chip["sheet"]["lines"][-1] == f"≈ {earned}{NBSP}kr denne måneden"
    assert row.state["ledger"]["savings"]["amount"] == savings + earned
    # The record keeps the rate it used, as a quoted string (AD-6).
    assert row.state["money"]["interest"] == {
        "month": 2,
        "basis": savings,
        "amount": earned,
        "rate": "0.0287",
    }


def test_a_document_from_before_story_3_1_loads_and_plays_on(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    """No `money` section and no ledger entries: the defaults read it (no schema bump)."""
    state, _ = _saved(client, gifting)
    sql(
        "UPDATE playthroughs SET state = (state - 'money') #- '{ledger,entries}' WHERE id = :id",
        id=uuid.UUID(state["playthrough_id"]),
    )
    shown = client.get("/api/game").json()["state"]
    assert shown["bank"]["entries"] == [] and shown["hub"]["chips"] == []
    response = _transfer(client, shown, "savings", 10)
    assert response.status_code == 200, response.text


# --- the BSU (spec 3.2's I/O matrix) -------------------------------------------------------------


def _bsu_ready(
    client: TestClient, gifting: dict[str, Any], current: int
) -> tuple[dict[str, Any], int]:
    """The gift saved in full, then `current` moved back to the current account: the
    state, and what stays on savings."""
    state, savings = _saved(client, gifting)
    assert savings >= current
    moved = _transfer(client, state, "savings", current)
    assert moved.status_code == 200, moved.text
    return moved.json()["state"], savings - current


def _deposit(client: TestClient, state: dict[str, Any], amount: Any) -> Any:
    body = bsu_deposit_body(state["playthrough_id"], amount, state["calendar"]["month"])
    return client.post(ACTIONS, json=body)


def _withdraw(client: TestClient, state: dict[str, Any]) -> Any:
    body = bsu_withdraw_body(state["playthrough_id"], state["calendar"]["month"])
    return client.post(ACTIONS, json=body)


def _set_deposited(sql: SqlRunner, state: dict[str, Any], deposited: int) -> None:
    """This year's deposits set to `deposited` (only a 27 500 kr gift could reach the cap
    by playing in month 1)."""
    sql(
        "UPDATE playthroughs SET state = jsonb_set(state, '{money,bsu,deposited}', "
        "to_jsonb(CAST(:deposited AS integer))) WHERE id = :id",
        deposited=deposited,
        id=uuid.UUID(state["playthrough_id"]),
    )


def _to_bsu(state: dict[str, Any]) -> dict[str, Any]:
    (direction,) = [d for d in state["bank"]["directions"] if d["id"] == "to_bsu"]
    return direction


def test_a_first_deposit_opens_the_bsu_and_shows_it_in_the_bank(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state, savings = _bsu_ready(client, gifting, 5000)
    assert _to_bsu(state)["locked_reason"] is None
    assert _to_bsu(state)["cap_left"] == 27_500
    assert state["bank"]["bsu_withdraw"] is None
    choices = _row(sql, state["playthrough_id"]).state["choices"]
    response = _deposit(client, state, 2000)
    assert response.status_code == 200, response.text
    assert response.json()["result"] == {"result_id": None, "replayed": False}
    bank = response.json()["state"]["bank"]
    assert [(a["key"], a["amount"]) for a in bank["accounts"]] == [
        ("current", 3000),
        ("savings", savings),
        ("bsu", 2000),
    ]
    assert bank["accounts"][2]["sub"] == f"5,61{NBSP}% rente i året"
    assert bank["entries"][0]["kind"] == "to_bsu" and bank["entries"][0]["amount"] == 2000
    assert bank["bsu_withdraw"]["payout"] == 2000 and bank["bsu_withdraw"]["clawback"] == 0
    assert bank["bsu_withdraw"]["sentence"] == "BSU-en avsluttes for resten av spillet."
    assert bank["bsu_note"] is None
    assert _to_bsu(response.json()["state"])["cap_left"] == 25_500
    row = _row(sql, state["playthrough_id"])
    # A money action is never a choice, and the BSU still traces back to the gift choice.
    assert row.state["choices"] == choices
    assert set(row.state["ledger"]["bsu"]["parts"]) == {"choice:1"}
    assert row.state["ledger"]["entries"][-1]["cause"] == "system:bsu_deposit"
    assert row.state["money"]["bsu"]["opened"] is True


def test_a_deposit_above_the_cap_left_is_cut_with_a_note(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    """Worked example 14 over HTTP: 20 000 deposited, a 10 000 deposit puts in 7 500."""
    state, _ = _bsu_ready(client, gifting, 10_000)
    opened = _deposit(client, state, 1)
    assert opened.status_code == 200, opened.text
    _set_deposited(sql, state, 20_000)
    shown = client.get("/api/game").json()["state"]
    assert _to_bsu(shown)["cap_left"] == 7500
    response = _deposit(client, shown, 9999)
    assert response.status_code == 200, response.text
    bank = response.json()["state"]["bank"]
    assert bank["accounts"][0]["amount"] == 9999 - 7500
    assert bank["accounts"][2]["amount"] == 1 + 7500
    assert bank["bsu_note"] == (
        f"Bare 7{NBSP}500{NBSP}kr fikk plass under årets BSU-tak. "
        f"2{NBSP}499{NBSP}kr ble igjen på brukskontoen."
    )
    assert _to_bsu(response.json()["state"])["locked_reason"] == "Årets BSU-tak er brukt opp."


def test_a_deposit_when_the_cap_is_used_is_refused_with_the_view(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state, _ = _bsu_ready(client, gifting, 1000)
    assert _deposit(client, state, 10).status_code == 200
    _set_deposited(sql, state, 27_500)
    shown = client.get("/api/game").json()["state"]
    assert _to_bsu(shown)["cap_left"] == 0
    before = game_rows(sql, gifting["account"]["email"])
    response = _deposit(client, shown, 1)
    assert_game_refusal(response, 422, ErrorCode.bsu_cap_used, shown)
    assert response.json()["message"] == "Årets BSU-tak er brukt opp."
    assert game_rows(sql, gifting["account"]["email"]) == before


@pytest.mark.parametrize(
    ("amount", "code"),
    [
        (801, ErrorCode.amount_out_of_range),
        (0, ErrorCode.amount_not_positive),
        (-5, ErrorCode.amount_not_positive),
        (12.5, ErrorCode.amount_not_whole),
        (12.0, ErrorCode.amount_not_whole),
    ],
)
def test_a_deposit_with_a_bad_amount_is_refused_with_the_view(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, amount: Any, code: ErrorCode
) -> None:
    state, _ = _bsu_ready(client, gifting, 800)
    before = game_rows(sql, gifting["account"]["email"])
    shown = client.get("/api/game").json()["state"]
    assert_game_refusal(_deposit(client, state, amount), 422, code, shown)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_deposit_from_an_empty_current_account_is_out_of_range_and_locked(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state, _ = _saved(client, gifting)
    assert _to_bsu(state)["locked_reason"] == "Du har ingen penger å sette inn."
    before = game_rows(sql, gifting["account"]["email"])
    assert_game_refusal(_deposit(client, state, 1), 422, ErrorCode.amount_out_of_range, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


@pytest.mark.parametrize("amount", ["12", True, None])
def test_a_deposit_amount_of_another_type_is_invalid_input(
    client: TestClient, gifting: dict[str, Any], amount: Any
) -> None:
    state, _ = _bsu_ready(client, gifting, 800)
    response = _deposit(client, state, amount)
    assert response.status_code == 422, response.text
    assert (response.json()["code"], response.json()["state"]) == ("invalid_input", None)


def test_a_deposit_with_the_amount_omitted_is_invalid_input_on_the_amount(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state, _ = _bsu_ready(client, gifting, 800)
    before = game_rows(sql, gifting["account"]["email"])
    body = bsu_deposit_body(state["playthrough_id"], 100, state["calendar"]["month"])
    del body["action"]["amount"]
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 422, response.text
    assert (response.json()["code"], response.json()["state"]) == ("invalid_input", None)
    assert response.json()["fields"] == [{"field": "action.amount", "code": "missing"}]
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_deposit_or_withdrawal_before_the_gift_is_the_wrong_step(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _gift_state(gifting)
    assert _to_bsu(state)["locked_reason"] == "Du kan flytte penger når oppstarten er ferdig."
    before = game_rows(sql, gifting["account"]["email"])
    assert_game_refusal(_deposit(client, state, 1), 409, ErrorCode.wrong_step, state)
    assert_game_refusal(_withdraw(client, state), 409, ErrorCode.wrong_step, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_withdrawal_with_no_bsu_is_refused(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state, _ = _saved(client, gifting)
    before = game_rows(sql, gifting["account"]["email"])
    response = _withdraw(client, state)
    assert_game_refusal(response, 409, ErrorCode.no_bsu, state)
    assert response.json()["message"] == "Du har ingen BSU å ta ut."
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_withdrawal_pays_out_closes_the_bsu_and_locks_the_deposit(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state, _ = _bsu_ready(client, gifting, 5000)
    deposited = _deposit(client, state, 5000).json()["state"]
    # 124 kr received in deductions: the withdrawal takes them back.
    sql(
        "UPDATE playthroughs SET state = jsonb_set(state, '{money,bsu,deductions_received}', "
        "'124') WHERE id = :id",
        id=uuid.UUID(state["playthrough_id"]),
    )
    shown = client.get("/api/game").json()["state"]
    withdraw = shown["bank"]["bsu_withdraw"]
    assert (withdraw["payout"], withdraw["clawback"]) == (4876, 124)
    assert (withdraw["payout_text"], withdraw["clawback_text"]) == (
        f"4{NBSP}876{NBSP}kr",
        f"124{NBSP}kr",
    )
    assert deposited["bank"]["accounts"][0]["amount"] == 0
    response = _withdraw(client, shown)
    assert response.status_code == 200, response.text
    after = response.json()["state"]
    bank = after["bank"]
    assert [(a["key"], a["amount"]) for a in bank["accounts"]][::2] == [
        ("current", 4876),
        ("bsu", 0),
    ]
    assert bank["accounts"][2]["sub"] == "Avsluttet"
    assert [(e["kind"], e["amount"]) for e in bank["entries"][:2]] == [
        ("from_bsu", 4876),
        ("out_bsu_deduction", -124),
    ]
    assert bank["bsu_withdraw"] is None
    assert _to_bsu(after)["locked_reason"] == "BSU-en er avsluttet."
    row = _row(sql, state["playthrough_id"])
    assert row.state["money"]["bsu"]["closed_month"] == 1
    assert row.state["ledger"]["entries"][-1]["cause"] == "system:bsu_withdrawal"
    # Closed for the rest of the game: both actions are refused.
    before = game_rows(sql, gifting["account"]["email"])
    refused = _deposit(client, after, 1)
    assert_game_refusal(refused, 409, ErrorCode.bsu_closed, after)
    assert refused.json()["message"] == "BSU-en er avsluttet."
    assert_game_refusal(_withdraw(client, after), 409, ErrorCode.bsu_closed, after)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_bsu_interest_comes_when_the_month_opens(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state, _ = _bsu_ready(client, gifting, 10_000)
    deposited = _deposit(client, state, 10_000).json()["state"]
    response = _continue(client, deposited)
    assert response.status_code == 200, response.text
    bank = response.json()["state"]["bank"]
    assert bank["accounts"][2]["amount"] == 10_047
    bsu_rows = [e for e in bank["entries"] if e["kind"] == "interest_earned_bsu"]
    assert [(e["key"], e["amount"]) for e in bsu_rows] == [("rate", 47)]
    entries = _row(sql, state["playthrough_id"]).state["ledger"]["entries"]
    assert {"cause": "system:bsu_interest", "amount": 47}.items() <= next(
        e for e in entries if e["target"] == "bsu"
    ).items()


def test_a_document_from_before_story_3_2_loads_and_plays_on(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    """No `money.bsu` and no `ledger.bsu`: the defaults read it (no schema bump)."""
    state, _ = _bsu_ready(client, gifting, 1000)
    sql(
        "UPDATE playthroughs SET state = (state #- '{money,bsu}') #- '{ledger,bsu}' WHERE id = :id",
        id=uuid.UUID(state["playthrough_id"]),
    )
    shown = client.get("/api/game").json()["state"]
    assert [a["key"] for a in shown["bank"]["accounts"]] == ["current", "savings"]
    assert shown["bank"]["bsu_withdraw"] is None
    response = _deposit(client, shown, 10)
    assert response.status_code == 200, response.text
    assert response.json()["state"]["bank"]["accounts"][2]["amount"] == 10


# --- costs and spending (spec 3.3's I/O matrix) ----------------------------------------------


def _level(client: TestClient, state: dict[str, Any], level: Any) -> Any:
    body = spending_level_body(state["playthrough_id"], level, state["calendar"]["month"])
    return client.post(ACTIONS, json=body)


def _stop(client: TestClient, state: dict[str, Any], cost: Any) -> Any:
    body = stop_cost_body(state["playthrough_id"], cost, state["calendar"]["month"])
    return client.post(ACTIONS, json=body)


def _store_cost(
    sql: SqlRunner, state: dict[str, Any], *, binding: int = 0, from_month: int = 1
) -> None:
    """A running everyday cost under the gift's choice (`choice:1`), stored as an option's
    `monthly_cost` stores it (the API tests' content has no `monthly_cost` option)."""
    cost = {
        "amount": 139,
        "card_payable": True,
        "binding_months": binding,
        "cause": "choice:1",
        "from_month": from_month,
    }
    sql(
        "UPDATE playthroughs SET state = jsonb_set(state, '{life,costs}', "
        "jsonb_build_array(CAST(:cost AS jsonb))) WHERE id = :id",
        cost=json.dumps(cost),
        id=uuid.UUID(state["playthrough_id"]),
    )


def test_a_spending_level_applies_from_next_month_and_is_no_choice(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _past_gift(client, gifting, spend=False)
    spending = state["bank"]["spending"]
    assert [(lv["level"], lv["name"], lv["current"]) for lv in spending["levels"]] == [
        ("low", "Lite", False),
        ("normal", "Vanlig", True),
        ("high", "Mye", False),
    ]
    # No wage until Epic 6: every level is 0 kr, and the bank says why.
    assert [lv["amount"] for lv in spending["levels"]] == [0, 0, 0]
    assert spending["note"] == "Du har ingen lønn ennå, så du bruker ingenting."
    response = _level(client, state, "high")
    assert response.status_code == 200, response.text
    shown = response.json()["state"]["bank"]["spending"]
    assert [(lv["level"], lv["current"], lv["chosen"]) for lv in shown["levels"]] == [
        ("low", False, False),
        ("normal", True, False),
        ("high", False, True),
    ]
    assert shown["applies_from"] == "Gjelder fra februar"
    row = _row(sql, state["playthrough_id"])
    assert row.state["money"]["spending"] == {"level": "normal", "chosen": "high"}
    assert [r["seq"] for r in row.state["choices"]["records"]] == [1]
    after = _continue(client, response.json()["state"]).json()["state"]["bank"]["spending"]
    assert [lv["level"] for lv in after["levels"] if lv["current"]] == ["high"]
    assert after["applies_from"] is None


def test_choosing_the_level_in_use_again_clears_the_change(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _past_gift(client, gifting, spend=False)
    changed = _level(client, state, "low").json()["state"]
    back = _level(client, changed, "normal")
    assert back.status_code == 200, back.text
    assert back.json()["state"]["bank"]["spending"]["applies_from"] is None
    row = _row(sql, state["playthrough_id"])
    assert row.state["money"]["spending"] == {"level": "normal", "chosen": None}


@pytest.mark.parametrize("level", ["lots", None, 1])
def test_a_level_outside_the_three_is_invalid_input(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, level: Any
) -> None:
    state = _past_gift(client, gifting, spend=False)
    before = game_rows(sql, gifting["account"]["email"])
    response = _level(client, state, level)
    assert response.status_code == 422, response.text
    assert (response.json()["code"], response.json()["state"]) == ("invalid_input", None)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_level_omitted_is_invalid_input_on_the_level(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _past_gift(client, gifting, spend=False)
    before = game_rows(sql, gifting["account"]["email"])
    body = spending_level_body(state["playthrough_id"], "high", state["calendar"]["month"])
    del body["action"]["level"]
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 422, response.text
    assert (response.json()["code"], response.json()["state"]) == ("invalid_input", None)
    assert response.json()["fields"] == [{"field": "action.level", "code": "missing"}]
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_level_or_a_stop_before_the_gift_is_the_wrong_step(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _gift_state(gifting)
    assert state["bank"]["spending"]["locked_reason"] == (
        "Du kan flytte penger når oppstarten er ferdig."
    )
    before = game_rows(sql, gifting["account"]["email"])
    assert_game_refusal(_level(client, state, "high"), 409, ErrorCode.wrong_step, state)
    assert_game_refusal(_stop(client, state, "choice:1"), 409, ErrorCode.wrong_step, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


def _with_cost(
    client: TestClient,
    gifting: dict[str, Any],
    sql: SqlRunner,
    *,
    binding: int = 0,
    from_month: int = 1,
) -> dict[str, Any]:
    state = _past_gift(client, gifting, spend=False)
    _store_cost(sql, state, binding=binding, from_month=from_month)
    shown: dict[str, Any] = client.get("/api/game").json()["state"]
    return shown


def test_a_free_cost_stops_and_leaves_the_list(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _with_cost(client, gifting, sql)
    (cost,) = state["bank"]["everyday_costs"]
    assert cost == {
        "id": "choice:1",
        "title": "Hva gjør du med pengegaven?",
        "amount": 139,
        "amount_text": f"139{NBSP}kr",
        "stop_locked_reason": None,
    }
    response = _stop(client, state, "choice:1")
    assert response.status_code == 200, response.text
    assert response.json()["state"]["bank"]["everyday_costs"] == []
    row = _row(sql, state["playthrough_id"])
    assert row.state["life"]["costs"][0]["stopped_month"] == 1
    # A stop is no choice.
    assert [r["seq"] for r in row.state["choices"]["records"]] == [1]


def test_a_bound_cost_is_refused_with_its_binding_reason(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _with_cost(client, gifting, sql, binding=12)
    (cost,) = state["bank"]["everyday_costs"]
    assert cost["stop_locked_reason"] == "Bindingstiden varer ut desember."
    before = game_rows(sql, gifting["account"]["email"])
    response = _stop(client, state, "choice:1")
    assert_game_refusal(response, 409, ErrorCode.cost_bound, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_cost_that_isnt_running_is_refused(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _with_cost(client, gifting, sql)
    before = game_rows(sql, gifting["account"]["email"])
    assert_game_refusal(_stop(client, state, "choice:9"), 409, ErrorCode.cost_not_running, state)
    assert game_rows(sql, gifting["account"]["email"]) == before
    stopped = _stop(client, state, "choice:1").json()["state"]
    twice = _stop(client, stopped, "choice:1")
    assert_game_refusal(twice, 409, ErrorCode.cost_not_running, stopped)


def test_a_stop_with_the_cost_null_is_invalid_input(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _with_cost(client, gifting, sql)
    before = game_rows(sql, gifting["account"]["email"])
    response = _stop(client, state, None)
    assert response.status_code == 422, response.text
    assert (response.json()["code"], response.json()["state"]) == ("invalid_input", None)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_stop_with_the_cost_omitted_is_invalid_input_on_the_cost(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _with_cost(client, gifting, sql)
    before = game_rows(sql, gifting["account"]["email"])
    body = stop_cost_body(state["playthrough_id"], "choice:1", state["calendar"]["month"])
    del body["action"]["cost"]
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 422, response.text
    assert (response.json()["code"], response.json()["state"]) == ("invalid_input", None)
    assert response.json()["fields"] == [{"field": "action.cost", "code": "missing"}]
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_document_from_before_story_3_3_with_a_stored_cost_charges_it_once(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    """#338: a cost stored before this story, with no `stopped_month` and no money
    spending fields, loads with the defaults and is charged from the next month that
    opens, once; the months it missed are never charged back."""
    state = _past_gift(client, gifting, spend=False)
    _store_cost(sql, state, from_month=1)
    sql(
        "UPDATE playthroughs SET state = ((state #- '{money,spending}') #- '{money,spent}') "
        "#- '{money,bills}' WHERE id = :id",
        id=uuid.UUID(state["playthrough_id"]),
    )
    shown = client.get("/api/game").json()["state"]
    assert [lv["level"] for lv in shown["bank"]["spending"]["levels"] if lv["current"]] == [
        "normal"
    ]
    assert [c["id"] for c in shown["bank"]["everyday_costs"]] == ["choice:1"]
    response = _continue(client, shown)
    assert response.status_code == 200, response.text
    entries = response.json()["state"]["bank"]["entries"]
    assert [(e["kind"], e["amount"]) for e in entries if e["kind"] == "out_costs"] == [
        ("out_costs", -139)
    ]


# --- a job and a wage (spec 6.3's I/O matrix) ---------------------------------------------------


def _take(client: TestClient, state: dict[str, Any], option: Any = "part_time_job") -> Any:
    body = take_job_body(state["playthrough_id"], option, state["calendar"]["month"])
    return client.post(ACTIONS, json=body)


def _quit(client: TestClient, state: dict[str, Any]) -> Any:
    body = quit_job_body(state["playthrough_id"], state["calendar"]["month"])
    return client.post(ACTIONS, json=body)


def _in_march(client: TestClient, gifting: dict[str, Any]) -> dict[str, Any]:
    return _play_to(client, _past_gift(client, gifting, spend=False), 3)


def test_a_part_time_job_taken_in_march_pays_its_wage_in_april(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _in_march(client, gifting)
    (offer,) = state["job"]["offers"]
    assert (offer["option"], offer["locked_reason"], offer["starts_text"]) == (
        "part_time_job",
        None,
        "Starter i april",
    )
    response = _take(client, state)
    assert response.status_code == 200, response.text
    assert response.json()["result"] == {"result_id": None, "replayed": False}
    taken = response.json()["state"]
    assert taken["job"]["current"]["starts_text"] == "Starter i april"
    # The sticker shows while the job runs, from April.
    assert taken["job"]["sticker"] is None
    row = _row(sql, state["playthrough_id"])
    (job,) = row.state["work"]["jobs"]
    assert (job["option"], job["start_month"], job["end_month"]) == ("part_time_job", 4, None)
    record = row.state["choices"]["records"][-1]
    # Story 5.4's record model: kind `option`, the job and its item's version (the API
    # content has a part-time job item).
    assert (record["kind"], record["event_id"], record["event_version"], record["month"]) == (
        "option",
        "part_time_job",
        1,
        3,
    )
    april = _continue(client, taken).json()["state"]
    assert [(c["kind"], c["amount"]) for c in april["hub"]["chips"]][:1] == [("wage", 5911)]
    assert april["hub"]["summary"] is None
    assert april["job"]["sticker"] == "Jobb 10 t i uka"
    entries = _row(sql, state["playthrough_id"]).state["ledger"]["entries"]
    assert [e["amount"] for e in entries if e["cause"] == "system:wage"] == [5911]


def test_a_second_job_is_refused_while_one_is_held(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    taken = _take(client, _in_march(client, gifting)).json()["state"]
    before = game_rows(sql, gifting["account"]["email"])
    assert_game_refusal(_take(client, taken), 409, ErrorCode.job_held, taken)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_quit_then_quit_again_is_no_job(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _in_march(client, gifting)
    assert_game_refusal(_quit(client, state), 409, ErrorCode.no_job, state)
    april = _continue(client, _take(client, state).json()["state"]).json()["state"]
    response = _quit(client, april)
    assert response.status_code == 200, response.text
    quit = response.json()["state"]
    assert quit["job"]["current"]["ends_text"] == (
        "Du har sagt opp. Siste måned i jobben er april."
    )
    (job,) = _row(sql, state["playthrough_id"]).state["work"]["jobs"]
    assert job["end_month"] == 4
    before = game_rows(sql, gifting["account"]["email"])
    assert_game_refusal(_quit(client, quit), 409, ErrorCode.no_job, quit)
    assert game_rows(sql, gifting["account"]["email"]) == before


def _work_action(client: TestClient, state: dict[str, Any], action: dict[str, Any]) -> Any:
    body = work_body(state["playthrough_id"], action, state["calendar"]["month"])
    return client.post(ACTIONS, json=body)


def test_asking_for_hours_refuses_no_job_then_a_second_request_over_http(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    """Story 6.6: `no_job` with no job, then the request and its pending line, then
    `request_pending` (409) for a second one; nothing is written by a refusal."""
    state = _in_march(client, gifting)
    assert_game_refusal(_work_action(client, state, ASK_MORE), 409, ErrorCode.no_job, state)
    taken = _take(client, state).json()["state"]
    response = _work_action(client, taken, ASK_MORE)
    assert response.status_code == 200, response.text
    asked = response.json()["state"]
    assert asked["job"]["hours"]["pending_text"] == (
        "Du har spurt om flere timer. Sjefen svarer i april."
    )
    before = game_rows(sql, gifting["account"]["email"])
    refused = {"type": "ask_hours", "direction": "fewer"}
    assert_game_refusal(_work_action(client, asked, refused), 409, ErrorCode.request_pending, asked)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_answering_and_ending_refuse_what_isnt_open_over_http(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    """Story 6.6: `offer_not_open` with no offer this month, `no_extra_shifts` with none
    running (both 409); a stored offer is answered, and its answer stored."""
    taken = _take(client, _in_march(client, gifting)).json()["state"]
    before = game_rows(sql, gifting["account"]["email"])
    assert_game_refusal(
        _work_action(client, taken, ANSWER_YES), 409, ErrorCode.offer_not_open, taken
    )
    assert_game_refusal(
        _work_action(client, taken, END_SHIFTS), 409, ErrorCode.no_extra_shifts, taken
    )
    assert game_rows(sql, gifting["account"]["email"]) == before
    _store_work(sql, taken, "offers", [HOURS_OFFER])
    response = _work_action(client, taken, ANSWER_YES)
    assert response.status_code == 200, response.text
    answered = response.json()["state"]
    (card,) = answered["job"]["employer_offers"]
    assert (card["status"], card["status_text"]) == ("accepted", "Du sa ja takk.")
    assert answered["job"]["dot"] is False
    (offer,) = _row(sql, taken["playthrough_id"]).state["work"]["offers"]
    assert offer["answer"] == "yes"


def test_a_job_before_it_opens_is_an_invalid_option(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _past_gift(client, gifting, spend=False)
    assert state["job"]["offers"] == []
    assert state["job"]["next_text"] is not None
    before = game_rows(sql, gifting["account"]["email"])
    assert_game_refusal(_take(client, state), 422, ErrorCode.invalid_option, state)
    full = _take(client, state, "full_time_job")
    assert_game_refusal(full, 422, ErrorCode.invalid_option, state)
    # Story 6.4: the summer job outside its offer months.
    summer = _take(client, state, "summer_job")
    assert_game_refusal(summer, 422, ErrorCode.invalid_option, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_job_action_before_the_gift_is_the_wrong_step(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _gift_state(gifting)
    before = game_rows(sql, gifting["account"]["email"])
    assert_game_refusal(_take(client, state), 409, ErrorCode.wrong_step, state)
    assert_game_refusal(_quit(client, state), 409, ErrorCode.wrong_step, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


@pytest.mark.parametrize("option", [None, "moped", "hoverboard", 1])
def test_a_job_option_outside_the_work_options_is_invalid_input(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, option: Any
) -> None:
    state = _past_gift(client, gifting, spend=False)
    before = game_rows(sql, gifting["account"]["email"])
    response = _take(client, state, option)
    assert response.status_code == 422, response.text
    assert (response.json()["code"], response.json()["state"]) == ("invalid_input", None)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_job_option_omitted_is_invalid_input_on_the_option(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _past_gift(client, gifting, spend=False)
    before = game_rows(sql, gifting["account"]["email"])
    body = take_job_body(state["playthrough_id"], "part_time_job", state["calendar"]["month"])
    del body["action"]["option"]
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 422, response.text
    assert response.json()["fields"] == [{"field": "action.option", "code": "missing"}]
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_document_from_before_story_6_3_loads_with_no_job(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    """No `work` section: the default reads it (no schema bump), and the player can take a
    job."""
    state = _in_march(client, gifting)
    sql(
        "UPDATE playthroughs SET state = state - 'work' WHERE id = :id",
        id=uuid.UUID(state["playthrough_id"]),
    )
    shown = client.get("/api/game").json()["state"]
    assert shown["job"]["current"] is None
    response = _take(client, shown)
    assert response.status_code == 200, response.text


# --- the month plan (Story 6.1, FR-49, #123) -------------------------------------------------


@pytest.mark.parametrize("member", ["place_activity", "remove_activity", "repeat_plan"])
def test_a_plan_action_from_an_older_plan_is_plan_changed_with_the_view(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, member: str
) -> None:
    """Two devices on one plan: one places, then the other sends a plan action with the
    plan it showed (version 0); it gets 409 `plan_changed` with the current view and
    nothing changes."""
    state = _past_gift(client, gifting, spend=False)
    first = client.post(ACTIONS, json=_place(state))
    assert first.status_code == 200, first.text
    placed = first.json()["state"]
    assert placed["plan_version"] == 1
    assert placed["plan"]["evenings"][0]["title"] == "Kafé med en venn"
    assert placed["plan"]["free"] == 3
    before = game_rows(sql, gifting["account"]["email"])
    actions = {
        "place_activity": {"type": "place_activity", "activity": "A-001", "plan_version": 0},
        "remove_activity": {"type": "remove_activity", "slot": 1, "plan_version": 0},
        "repeat_plan": {"type": "repeat_plan", "plan_version": 0},
    }
    response = client.post(ACTIONS, json=plan_body(state["playthrough_id"], actions[member]))

    assert_game_refusal(response, 409, ErrorCode.plan_changed, placed)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_plan_action_that_fails_its_checks_is_invalid_option(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    state = _past_gift(client, gifting, spend=False)
    placed = client.post(ACTIONS, json=_place(state)).json()["state"]
    before = game_rows(sql, gifting["account"]["email"])
    response = client.post(ACTIONS, json=_place(placed))

    assert_game_refusal(response, 422, ErrorCode.invalid_option, placed)
    assert game_rows(sql, gifting["account"]["email"]) == before
