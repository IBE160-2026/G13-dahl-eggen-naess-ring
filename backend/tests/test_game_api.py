"""`GET /api/game` and `POST /api/game/actions` through the real app on Postgres
(spec 2.2's I/O matrix; AD-2, AD-4, AD-5, AD-13).

Each test signs up its own user, because the test database lives for the session.
"""

import asyncio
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
from app.shared.api.errors import MESSAGES, AppError, ErrorCode
from app.shared.engine.content_model import ContentSet
from app.shared.persistence.db import create_null_pool_engine, create_sessionmaker
from app.shared.persistence.game import run_game_request
from tests.conftest import SqlRunner
from tests.helpers import sign_up, sign_up_body, start_body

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
    assert state["life"] == {"goal": None}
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
    assert state["pending"] == "setup_gift"
    assert state["state_version"] == 1
    assert state["plan_version"] == 0
    assert state["life"] == {"goal": {"id": "save_big", "name": "Spare stort"}}
    assert state["start"] is None

    rows, logs = game_rows(sql, started["account"]["email"])
    assert len(rows) == 1 and len(logs) == 1
    (row,) = sql("SELECT * FROM playthroughs WHERE id = :id", id=uuid.UUID(state["playthrough_id"]))
    assert (row.status, row.current_month, row.state_version) == ("active", 1, 1)
    assert (row.config_version, row.library_version, row.state_schema) == ("v1", "v1", 1)
    assert 0 <= row.seed < 2**63
    assert row.state["core"]["state_version"] == 1
    assert row.state["life"] == {"life_goal": "save_big"}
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


# --- the contract ------------------------------------------------------------------------------

# One valid request per action member (AD-4); a new member must add its own.
VALID_ACTIONS = {
    "start": lambda version: {
        "type": "start",
        "life_goal": "debt_free",
        "library_version": version,
    },
}


def test_one_valid_request_per_action_member(app: FastAPI) -> None:
    assert set(VALID_ACTIONS) == app.state.kernel.action_tags
    for make in VALID_ACTIONS.values():
        with TestClient(app, raise_server_exceptions=False) as client:
            sign_up(client)
            body = start_body(shown_version(client)) | {"action": make(shown_version(client))}
            response = client.post(ACTIONS, json=body)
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
