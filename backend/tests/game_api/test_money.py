"""`GET /api/game` and `POST /api/game/actions` through the real app on Postgres. The bank and
the transfer, the BSU, and costs and spending (specs 3.1, 3.2, 3.3).

Each test signs up its own user, because the test database lives for the session.
"""

import json
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.shared.api.errors import ErrorCode
from tests.conftest import SqlRunner
from tests.game_api.support import (
    ACTIONS,
    NBSP,
    _continue,
    _gift_state,
    _past_gift,
    _row,
    _store_cost,
    _with_event,
    assert_game_refusal,
    game_rows,
)
from tests.helpers import (
    bsu_deposit_body,
    bsu_withdraw_body,
    event_body,
    spending_level_body,
    stop_cost_body,
    transfer_body,
)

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
    assert locked == {"Spillet er avsluttet, så du kan ikke flytte penger."}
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
