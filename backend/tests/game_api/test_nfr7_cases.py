"""NFR-7 cases that had no test of their own before Story 10.4 compared the list with the
suite (the table is in `frontend/e2e/nfr-7-coverage.md`): an event choice and a month-plan
change for a month that isn't the current one, a plan change after the player continued, an
action on a life a new one has replaced, and a refused game action's log lines, which carry
neither the email address nor the password.

Each test signs up its own user, because the test database lives for the session.
"""

import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.shared.api.errors import ErrorCode
from app.shared.api.logging import JsonFormatter
from tests.conftest import SqlRunner
from tests.game_api.support import (
    ACTIONS,
    _continue,
    _past_gift,
    _place,
    _play_to,
    _with_event,
    assert_game_refusal,
    game_rows,
)
from tests.helpers import end_early_body, event_body, start_body


@pytest.mark.parametrize("month", [1, 3])
def test_an_event_choice_for_a_month_that_isnt_open_is_wrong_month_with_the_view(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner, month: int
) -> None:
    """Month 2 is open with its event waiting; a choice sent for month 1 (an old device) or
    month 3 gets 409 `wrong_month` with the current view, and nothing changes."""
    state = _play_to(client, _past_gift(client, gifting, spend=False), 2)
    shown = _with_event(client, sql, state)
    assert (shown["calendar"]["month"], shown["pending"]) == (2, "event")
    before = game_rows(sql, gifting["account"]["email"])

    response = client.post(ACTIONS, json=event_body(shown["playthrough_id"], 0, month=month))

    assert_game_refusal(response, 409, ErrorCode.wrong_month, shown)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_plan_change_for_a_month_that_isnt_open_is_wrong_month_with_the_view(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    """Placing an activity in month 2 while month 1 is open, with the current plan version:
    409 `wrong_month` with the view, and nothing is placed."""
    state = _past_gift(client, gifting, spend=False)
    before = game_rows(sql, gifting["account"]["email"])

    response = client.post(ACTIONS, json=_place(state) | {"month": 2})

    assert_game_refusal(response, 409, ErrorCode.wrong_month, state)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_a_plan_change_after_continuing_is_wrong_month_with_the_view(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    """A device still showing month 1's plan places an activity after the player continued
    on another: the month check comes first, so it is 409 `wrong_month` with month 2's view,
    and month 1's closed plan isn't changed."""
    january = _past_gift(client, gifting, spend=False)
    stale = _place(january)
    continued = _continue(client, january)
    assert continued.status_code == 200, continued.text
    february = continued.json()["state"]
    assert february["calendar"]["month"] == 2
    before = game_rows(sql, gifting["account"]["email"])

    response = client.post(ACTIONS, json=stale)

    assert_game_refusal(response, 409, ErrorCode.wrong_month, february)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_an_action_on_a_life_a_new_one_replaced_is_game_changed_with_the_new_view(
    client: TestClient, gifting: dict[str, Any], sql: SqlRunner
) -> None:
    """A life ended early and replaced by a new start no longer exists: an event choice that
    still names it gets 409 `game_changed` with the new life's view, and nothing changes."""
    old = _past_gift(client, gifting, spend=False)
    ended = client.post(ACTIONS, json=end_early_body(old["playthrough_id"]))
    assert ended.status_code == 200, ended.text
    version = client.get("/api/game").json()["state"]["start"]["library_version"]
    again = start_body(version, "debt_free", playthrough_id=old["playthrough_id"])
    started = client.post(ACTIONS, json=again)
    assert started.status_code == 200, started.text
    new = started.json()["state"]
    assert new["playthrough_id"] != old["playthrough_id"]
    before = game_rows(sql, gifting["account"]["email"])

    response = client.post(ACTIONS, json=event_body(old["playthrough_id"], 0))

    assert_game_refusal(response, 409, ErrorCode.game_changed, new)
    assert game_rows(sql, gifting["account"]["email"]) == before


def test_no_log_line_of_a_refused_game_action_holds_the_email_or_the_password(
    client: TestClient,
    gifting: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """NFR-7's last consequence: refusals are logged without the email address or the
    password. Two `wrong_month` refusals (a choice and a plan change), an `invalid_option`
    and a malformed request; each of the first three writes one «game request refused»
    record, and the malformed one only its access line (the 422 never reaches the game)."""
    state = _past_gift(client, gifting, spend=False)
    caplog.clear()
    caplog.set_level(logging.DEBUG)
    playthrough = state["playthrough_id"]
    refused = [
        client.post(ACTIONS, json=event_body(playthrough, 0, month=2)),
        client.post(ACTIONS, json=_place(state) | {"month": 2}),
        client.post(ACTIONS, json=_place(state, "A-999")),
        client.post(ACTIONS, json=event_body(playthrough, None)),
    ]
    assert [r.status_code for r in refused] == [409, 409, 422, 422]

    refusals = [r for r in caplog.records if r.getMessage() == "game request refused"]
    assert [r.__dict__["code"] for r in refusals] == [
        "wrong_month",
        "wrong_month",
        "invalid_option",
    ]
    email, password = gifting["account"]["email"], gifting["account"]["password"]
    secrets = [email, email.lower(), email.split("@")[0].lower(), password]
    formatter = JsonFormatter()
    lines = [formatter.format(record) for record in caplog.records]
    lines += [record.getMessage() + repr(record.args) for record in caplog.records]
    for line in lines:
        for secret in secrets:
            assert secret.lower() not in line.lower(), line
