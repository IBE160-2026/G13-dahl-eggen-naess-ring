"""`GET /api/game` and `POST /api/game/actions` through the real app on Postgres. The contract:
every action's refusals and replays (AD-8, AD-9).

Each test signs up its own user, because the test database lives for the session.
"""

import json
import uuid
from collections.abc import Iterator
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.conftest import SqlRunner
from tests.game_api.support import (
    ACTIONS,
    ANSWER_YES,
    ASK_MORE,
    END_SHIFTS,
    HOURS_OFFER,
    _place,
    _play_to,
    _store_cost,
    _store_work,
    shown_version,
)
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
    spending_level_body,
    start_body,
    stop_cost_body,
    take_gift_moped_body,
    take_job_body,
    take_option_body,
    transfer_body,
    work_body,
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
    """Story 7.6: the card owes 3 000 kr (stored by hand) on «minstebeløpet», so month 38's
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


def _valid_pin_savings_target(client: TestClient, sql: SqlRunner) -> dict[str, Any]:
    """Story 9.5: pinning the moped licence (an open option of the API content) in month 1,
    before it opens."""
    gifted = client.post(ACTIONS, json=_valid_gift_choice(client, sql)).json()["state"]
    action = {"type": "pin_savings_target", "target": "moped_licence"}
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
    "pin_savings_target": _valid_pin_savings_target,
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
