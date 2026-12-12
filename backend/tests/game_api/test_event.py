"""`GET /api/game` and `POST /api/game/actions` through the real app on Postgres. A choice in
an event (spec 2.5).

Each test signs up its own user, because the test database lives for the session.
"""

import json
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.shared.api.errors import MESSAGES, ErrorCode
from tests.conftest import SqlRunner
from tests.game_api.support import (
    ACTIONS,
    NBSP,
    _past_gift,
    _row,
    _with_event,
    assert_game_refusal,
    game_rows,
)
from tests.helpers import (
    event_body,
    prepare_event,
)

# --- a choice in an event (spec 2.5's I/O matrix) ----------------------------------------------
#
# The content fixtures' events: E-001 costs 100 or nothing, E-002's first option pays 100
# and sets the flag `lent_money`. Saving the whole gift leaves 0 on the current account;
# the gift's last shown option is a purchase that leaves at least 1 505. Since Story 3.4
# savings pay for an option too (FR-45), so a locked option needs savings set low by hand
# (`_set_savings`).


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
