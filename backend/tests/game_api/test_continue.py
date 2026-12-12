"""`GET /api/game` and `POST /api/game/actions` through the real app on Postgres. Continue to
the next month (Story 2.6).

Each test signs up its own user, because the test database lives for the session.
"""

import logging
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.shared.api.errors import ErrorCode
from tests.conftest import SqlRunner
from tests.game_api.support import (
    ACTIONS,
    _answer_pending,
    _continue,
    _past_gift,
    _play_to,
    _row,
    assert_game_refusal,
    game_rows,
)
from tests.helpers import (
    avatar_body,
    borrow_car_body,
    continue_body,
    event_body,
    give_car_licence,
)

# --- continue to the next month (Story 2.6) -------------------------------------------------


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
    state = _answer_pending(client, state)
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


def test_borrowing_the_car_in_month_60_is_invalid_option_and_saves_nothing(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    """#458: a pick in month 60 would only apply from month 61, so `borrow_car` is refused
    either way with the view, as the bank already locks it."""
    state = _play_to(client, _past_gift(client, gifting, spend=False), 60)
    state = _answer_pending(client, state)
    give_car_licence(sql, state["playthrough_id"], 37)
    shown = client.get("/api/game").json()["state"]
    assert shown["belongings"]["car"]["locked"] is True
    before = game_rows(sql, gifting["account"]["email"])
    for borrow in (True, False):
        body = borrow_car_body(state["playthrough_id"], borrow, month=60)
        response = client.post(ACTIONS, json=body)
        assert_game_refusal(response, 422, ErrorCode.invalid_option, shown)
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
