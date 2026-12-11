"""`GET /api/game/quote` (Story 7.3, FR-25, AD-13, AD-18, #123) through the real app.

The route answers the engine's quote, refuses with the same code and status `take_loan`
would get from the same eligibility function, and answers `422 invalid_input` for a bad
parameter on an eligible player. It writes nothing. The life is moved to month 37 (or 59)
by hand with a wage stored for the three months before, as the income step stores them.
"""

import json
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.shared.api.errors import MESSAGES, ErrorCode
from tests.conftest import SqlRunner
from tests.helpers import avatar_body, gift_body, plan_body, sign_up, start_body

ACTIONS = "/api/game/actions"
QUOTE = "/api/game/quote"
NBSP = " "
# Worked example 13's wage: a cap of 3 × 8 452 = 25 356 kr, 21 000 with a 4 000 kr card.
WAGE = 8452


def _gifted(client: TestClient) -> str:
    """A signed-up user past the gift in month 1; the playthrough's id."""
    sign_up(client)
    version = client.get("/api/game").json()["state"]["start"]["library_version"]
    started = client.post(ACTIONS, json=start_body(version))
    assert started.status_code == 200, started.text
    playthrough = started.json()["state"]["playthrough_id"]
    for body in (avatar_body(playthrough, "look-2"), gift_body(playthrough, 0)):
        response = client.post(ACTIONS, json=body)
        assert response.status_code == 200, response.text
    return str(playthrough)


def _at(sql: SqlRunner, playthrough: str, month: int, *, wage: int = WAGE, card: int = 0) -> None:
    """`month` open with `wage` paid in it and the two months before, and `card` owed."""
    wages = [{"month": m, "amount": wage} for m in range(month - 2, month + 1)] if wage else []
    owed = {"amount": card, "parts": {"system:card_interest": card} if card else {}}
    sql(
        "UPDATE playthroughs SET current_month = :month, state = "
        "jsonb_set(jsonb_set(jsonb_set(jsonb_set(state, '{core,current_month}', "
        "to_jsonb(CAST(:month AS int))), '{ledger,month}', to_jsonb(CAST(:month AS int))), "
        "'{work,wages}', CAST(:wages AS jsonb)), '{ledger,card}', CAST(:owed AS jsonb)) "
        "WHERE id = :id",
        month=month,
        wages=json.dumps(wages),
        owed=json.dumps(owed),
        id=uuid.UUID(playthrough),
    )


def _quote(client: TestClient, **params: Any) -> Any:
    return client.get(QUOTE, params={"kind": "loan", **params})


def _refused(response: Any, status: int, code: ErrorCode) -> None:
    assert response.status_code == status, response.text
    body = response.json()
    assert (body["code"], body["message"], body["state"]) == (code.value, MESSAGES[code], None)


def test_the_quote_is_the_engines(client: TestClient, sql: SqlRunner) -> None:
    playthrough = _gifted(client)
    _at(sql, playthrough, 37, card=4000)
    response = _quote(client, amount=20000, term=12)
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == {"quote", "server_time"}
    quote = body["quote"]
    # Worked example 3 (F1): 1 805 kr × 11 and a last 1 808 kr, 21 663 kr in total.
    assert (quote["amount"], quote["term"], quote["monthly"], quote["last"]) == (
        20000,
        12,
        1805,
        1808,
    )
    assert (quote["total"], quote["cost"]) == (21663, 1663)
    assert quote["total_text"] == f"21{NBSP}663{NBSP}kr"
    assert quote["rate_text"] == f"15{NBSP}%"
    # The view's quotes are at the most the player can borrow (worked example 13).
    offer = client.get("/api/game").json()["state"]["credit"]["loan"]["offer"]
    assert (offer["max"], [q["amount"] for q in offer["quotes"]]) == (21000, [21000] * 3)
    capped = _quote(client, amount=21000, term=36)
    assert capped.json()["quote"] == offer["quotes"][2]


def test_the_quote_writes_nothing(client: TestClient, sql: SqlRunner) -> None:
    playthrough = _gifted(client)
    _at(sql, playthrough, 37)
    before = sql(
        "SELECT state, state_version FROM playthroughs WHERE id = :id", id=uuid.UUID(playthrough)
    )
    assert _quote(client, amount=5000, term=24).status_code == 200
    after = sql(
        "SELECT state, state_version FROM playthroughs WHERE id = :id", id=uuid.UUID(playthrough)
    )
    assert [tuple(r) for r in before] == [tuple(r) for r in after]


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"amount": 20000, "term": 18}, None),
        ({"amount": 5500, "term": 12}, None),
        ({"amount": 4000, "term": 12}, None),
        ({"amount": 26000, "term": 12}, None),
        ({"amount": 20000, "term": 12, "kind": "card"}, "kind"),
        ({"term": 12}, "amount"),
        ({"amount": 20000}, "term"),
        ({"amount": "5000.5", "term": 12}, "amount"),
    ],
)
def test_a_bad_parameter_is_invalid_input(
    client: TestClient, sql: SqlRunner, params: dict[str, Any], field: str | None
) -> None:
    playthrough = _gifted(client)
    _at(sql, playthrough, 37)
    response = _quote(client, **params)
    _refused(response, 422, ErrorCode.invalid_input)
    if field is not None:
        assert field in [item["field"] for item in response.json()["fields"]]


def test_no_session_no_playthrough_and_an_ended_life(client: TestClient, sql: SqlRunner) -> None:
    _refused(_quote(client, amount=5000, term=12), 401, ErrorCode.not_logged_in)
    sign_up(client)
    _refused(_quote(client, amount=5000, term=12), 404, ErrorCode.not_found)
    client.cookies.clear()
    playthrough = _gifted(client)
    _at(sql, playthrough, 37)
    sql(
        "UPDATE playthroughs SET status = 'ended', state = jsonb_set(state, '{core,status}', "
        "'\"ended\"') WHERE id = :id",
        id=uuid.UUID(playthrough),
    )
    _refused(_quote(client, amount=5000, term=12), 409, ErrorCode.game_ended)


@pytest.mark.parametrize(
    ("month", "wage", "card", "status", "code"),
    [
        (36, WAGE, 0, 422, ErrorCode.invalid_option),
        (59, WAGE, 0, 422, ErrorCode.invalid_option),
        (37, 0, 0, 409, ErrorCode.no_steady_wage),
        (37, 2000, 1500, 409, ErrorCode.loan_cap_too_low),
    ],
)
def test_an_ineligible_player_gets_take_loans_refusal(
    client: TestClient,
    sql: SqlRunner,
    month: int,
    wage: int,
    card: int,
    status: int,
    code: ErrorCode,
) -> None:
    playthrough = _gifted(client)
    _at(sql, playthrough, month, wage=wage, card=card)
    # Even a bad amount gets the eligibility refusal first.
    _refused(_quote(client, amount=5500, term=12), status, code)
    take = client.post(
        ACTIONS,
        json=plan_body(playthrough, {"type": "take_loan", "amount": 5000, "term": 12}, month),
    )
    assert (take.status_code, take.json()["code"]) == (status, code.value)
    # The view says why, with no quotes.
    offer = client.get("/api/game").json()["state"]["credit"]["loan"]
    if month >= 37:
        assert offer["offer"]["quotes"] == [] and offer["offer"]["locked_reason"]
    else:
        assert offer is None


def test_a_running_loan_is_loan_held(client: TestClient, sql: SqlRunner) -> None:
    playthrough = _gifted(client)
    _at(sql, playthrough, 37)
    take = {"type": "take_loan", "amount": 5000, "term": 12}
    taken = client.post(ACTIONS, json=plan_body(playthrough, take, 37))
    assert taken.status_code == 200, taken.text
    state = taken.json()["state"]
    assert state["credit"]["loan"]["current"]["left"] == 5000
    _refused(_quote(client, amount=5000, term=12), 409, ErrorCode.loan_held)
    again = client.post(ACTIONS, json=plan_body(playthrough, take, 37))
    assert (again.status_code, again.json()["code"]) == (409, "loan_held")


def test_the_setup_steps_open_is_wrong_step(client: TestClient) -> None:
    # Started, the look and the gift not chosen: `take_loan` would be `409 wrong_step`.
    sign_up(client)
    version = client.get("/api/game").json()["state"]["start"]["library_version"]
    started = client.post(ACTIONS, json=start_body(version))
    assert started.status_code == 200, started.text
    _refused(_quote(client, amount=5000, term=12), 409, ErrorCode.wrong_step)
