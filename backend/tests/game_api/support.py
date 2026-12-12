"""What the `tests/game_api/` files share: the action path, the helpers for rows and
refusals, and the setups more than one file uses (D6 in the Epic 4 retro, 2026-12-11:
`test_game_api.py` was split by action).
"""

import json
import uuid
from typing import Any

from fastapi.testclient import TestClient

from app.shared.api.errors import MESSAGES, ErrorCode
from tests.conftest import SqlRunner
from tests.helpers import (
    continue_body,
    event_body,
    gift_body,
    plan_body,
    prepare_event,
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


# The options a gift shows, by index in the gift event (the fixture mirrors v1's E-000).
SAVE_ALL, HALF, PHONE, NEWEST = 0, 1, 2, 3


def _row(sql: SqlRunner, playthrough_id: str) -> Any:
    (row,) = sql("SELECT * FROM playthroughs WHERE id = :id", id=uuid.UUID(playthrough_id))
    return row


def _gift_state(gifting: dict[str, Any]) -> dict[str, Any]:
    state: dict[str, Any] = gifting["response"]["state"]
    return state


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


def _continue(client: TestClient, state: dict[str, Any]) -> Any:
    body = continue_body(state["playthrough_id"], state["calendar"]["month"], state["plan_version"])
    return client.post(ACTIONS, json=body)


def _answer_pending(client: TestClient, state: dict[str, Any]) -> dict[str, Any]:
    """The open month's waits answered, so continue can go on: a drawn event with its
    first option the view doesn't lock, then a crisis step (Story 7.7) ignored."""
    month = state["calendar"]["month"]
    if state["pending"] == "event":
        option = next(o["option"] for o in state["event"]["options"] if not o["locked"])
        chosen = client.post(ACTIONS, json=event_body(state["playthrough_id"], option, month=month))
        assert chosen.status_code == 200, chosen.text
        state = chosen.json()["state"]
    if state["pending"] == "crisis_step":
        action = {"type": "crisis_choice", "option": "ignore"}
        stepped = client.post(ACTIONS, json=plan_body(state["playthrough_id"], action, month))
        assert stepped.status_code == 200, stepped.text
        state = stepped.json()["state"]
    return state


def _play_to(client: TestClient, state: dict[str, Any], month: int) -> dict[str, Any]:
    """Months played until `month` is open: each month's waits answered, then continue."""
    while state["calendar"]["month"] < month:
        response = _continue(client, _answer_pending(client, state))
        assert response.status_code == 200, response.text
        state = response.json()["state"]
    return state


def _place(state: dict[str, Any], activity: str = "A-005", **extra: Any) -> dict[str, Any]:
    action = {"type": "place_activity", "activity": activity}
    action |= {"plan_version": state["plan_version"]} | extra
    return plan_body(state["playthrough_id"], action, state["calendar"]["month"])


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
