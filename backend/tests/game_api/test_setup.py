"""`GET /api/game` and `POST /api/game/actions` through the real app on Postgres. The look and
the pengegave choice (specs 2.3, 2.4).

Each test signs up its own user, because the test database lives for the session.
"""

import uuid
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.shared.api.errors import MESSAGES, ErrorCode
from tests.conftest import SqlRunner
from tests.game_api.support import (
    ACTIONS,
    HALF,
    NBSP,
    NEWEST,
    PHONE,
    SAVE_ALL,
    _gift_state,
    _row,
    assert_game_refusal,
    game_rows,
    shown_version,
)
from tests.helpers import (
    avatar_body,
    gift_body,
    sign_up,
    start_body,
)

# --- the look (spec 2.4's I/O matrix) ----------------------------------------------------------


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
