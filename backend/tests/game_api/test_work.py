"""`GET /api/game` and `POST /api/game/actions` through the real app on Postgres. A job and a
wage, and the month plan (spec 6.3, Story 6.1).

Each test signs up its own user, because the test database lives for the session.
"""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.shared.api.errors import ErrorCode
from tests.conftest import SqlRunner
from tests.game_api.support import (
    ACTIONS,
    ANSWER_YES,
    ASK_MORE,
    END_SHIFTS,
    HOURS_OFFER,
    _continue,
    _gift_state,
    _past_gift,
    _place,
    _play_to,
    _row,
    _store_work,
    assert_game_refusal,
    game_rows,
)
from tests.helpers import (
    plan_body,
    quit_job_body,
    take_job_body,
    work_body,
)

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
