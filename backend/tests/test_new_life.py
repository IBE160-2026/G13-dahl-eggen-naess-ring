"""A new life and ending one early through the real app on Postgres (spec 4.6's I/O
matrix; FR-43, FR-9, FR-11; AD-4, AD-5, AD-17).

A completed life is prepared by setting the row's status and the state's `core.status`
(playing 60 months through the API is beyond these tests); the ending is then worked out
on read (Story 4.4's fallback). Each test signs up its own user.
"""

import uuid
from typing import Any

from fastapi.testclient import TestClient

from app.shared.api.errors import MESSAGES, ErrorCode
from tests.conftest import SqlRunner
from tests.helpers import avatar_body, end_early_body, gift_body, sign_up, start_body

ACTIONS = "/api/game/actions"


def post(client: TestClient, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 200, response.text
    state: dict[str, Any] = response.json()["state"]
    return state


def started(client: TestClient) -> dict[str, Any]:
    """A new user's life on the look step."""
    sign_up(client)
    shown = client.get("/api/game").json()["state"]["start"]["library_version"]
    return post(client, start_body(shown))


def past_gift(client: TestClient) -> dict[str, Any]:
    """A new user's life on month 1's hub: a look and the pengegave saved in full."""
    state = started(client)
    state = post(client, avatar_body(state["playthrough_id"]))
    return post(client, gift_body(state["playthrough_id"], 0))


def complete(sql: SqlRunner, playthrough_id: str) -> None:
    sql(
        "UPDATE playthroughs SET status = 'completed', "
        "state = jsonb_set(state, '{core,status}', '\"completed\"') WHERE id = :id",
        id=uuid.UUID(playthrough_id),
    )


def snapshot(sql: SqlRunner, playthrough_id: str) -> tuple[Any, ...]:
    """The user's playthrough rows and the action log of `playthrough_id`."""
    rows = sql(
        "SELECT * FROM playthroughs WHERE user_id = "
        "(SELECT user_id FROM playthroughs WHERE id = :id)",
        id=uuid.UUID(playthrough_id),
    )
    logs = sql(
        "SELECT * FROM action_log WHERE playthrough_id = :id ORDER BY id",
        id=uuid.UUID(playthrough_id),
    )
    return [tuple(r) for r in rows], [tuple(r) for r in logs]


def log_count(sql: SqlRunner, playthrough_id: str) -> int:
    (row,) = sql(
        "SELECT count(*) FROM action_log WHERE playthrough_id = :id", id=uuid.UUID(playthrough_id)
    )
    return int(row[0])


def assert_refused(response: Any, status: int, code: ErrorCode, state: Any) -> None:
    assert response.status_code == status, response.text
    body = response.json()
    assert (body["code"], body["message"], body["state"]) == (code.value, MESSAGES[code], state)


def play_again(client: TestClient, old: str, **overrides: Any) -> Any:
    shown = client.get("/api/game").json()["state"]
    assert shown["start"] is not None
    body = start_body(shown["start"]["library_version"], "debt_free", playthrough_id=old)
    body.update(overrides)
    return client.post(ACTIONS, json=body), body


# --- play again and start over -------------------------------------------------------------


def test_a_start_naming_a_completed_life_replaces_it(client: TestClient, sql: SqlRunner) -> None:
    old = past_gift(client)["playthrough_id"]
    complete(sql, old)
    shown = client.get("/api/game").json()["state"]
    # A completed view carries the start texts for play again (AD-17).
    assert shown["status"] == "completed" and shown["start"] is not None
    (old_row,) = sql("SELECT seed FROM playthroughs WHERE id = :id", id=uuid.UUID(old))

    response, _ = play_again(client, old)

    assert response.status_code == 200, response.text
    assert response.json()["result"] == {"result_id": None, "replayed": False}
    state = response.json()["state"]
    assert state["playthrough_id"] != old
    assert (state["status"], state["pending"]) == ("active", "setup_avatar")
    assert state["calendar"]["month"] == 1
    assert state["life"]["goal"]["id"] == "debt_free"
    # The old row and its log are gone; the new row has its own seed and the start's log.
    assert sql("SELECT 1 FROM playthroughs WHERE id = :id", id=uuid.UUID(old)) == []
    assert log_count(sql, old) == 0
    (new_row,) = sql(
        "SELECT * FROM playthroughs WHERE id = :id", id=uuid.UUID(state["playthrough_id"])
    )
    assert new_row.status == "active" and new_row.current_month == 1
    assert new_row.seed != old_row.seed
    assert log_count(sql, state["playthrough_id"]) == 1
    # A new pengegave is drawn for the new life: the gift step shows it after the look.
    looked = post(client, avatar_body(state["playthrough_id"]))
    assert looked["pending"] == "setup_gift" and looked["gift"] is not None
    assert client.get("/api/game").json()["state"]["playthrough_id"] == state["playthrough_id"]


def test_a_start_naming_an_ended_life_replaces_it(client: TestClient, sql: SqlRunner) -> None:
    old = past_gift(client)["playthrough_id"]
    ended = post(client, end_early_body(old))
    assert ended["status"] == "ended"

    response, _ = play_again(client, old)

    assert response.status_code == 200, response.text
    state = response.json()["state"]
    assert (state["status"], state["pending"]) == ("active", "setup_avatar")
    assert sql("SELECT 1 FROM playthroughs WHERE id = :id", id=uuid.UUID(old)) == []
    assert log_count(sql, old) == 0


def test_a_repeated_start_after_a_replace_is_replayed(client: TestClient, sql: SqlRunner) -> None:
    old = past_gift(client)["playthrough_id"]
    complete(sql, old)
    response, body = play_again(client, old)
    assert response.status_code == 200, response.text
    new = response.json()["state"]
    before = snapshot(sql, new["playthrough_id"])

    again = client.post(ACTIONS, json=body)

    assert again.status_code == 200, again.text
    assert again.json()["result"] == {"result_id": None, "replayed": True}
    assert again.json()["state"]["playthrough_id"] == new["playthrough_id"]
    assert snapshot(sql, new["playthrough_id"]) == before


def test_a_start_on_an_active_life_is_game_changed(client: TestClient, sql: SqlRunner) -> None:
    state = past_gift(client)
    before = snapshot(sql, state["playthrough_id"])
    response = client.post(ACTIONS, json=start_body("v1", playthrough_id=state["playthrough_id"]))
    assert_refused(response, 409, ErrorCode.game_changed, state)
    assert snapshot(sql, state["playthrough_id"]) == before


def test_a_start_not_naming_the_finished_life_is_game_changed(
    client: TestClient, sql: SqlRunner
) -> None:
    old = past_gift(client)["playthrough_id"]
    complete(sql, old)
    shown = client.get("/api/game").json()["state"]
    before = snapshot(sql, old)
    for named in (None, str(uuid.uuid4())):
        response, _ = play_again(client, old, playthrough_id=named)
        assert_refused(response, 409, ErrorCode.game_changed, shown)
    # The month is checked after the row, the naming and the version.
    response, _ = play_again(client, old, month=2)
    assert_refused(response, 409, ErrorCode.wrong_month, shown)
    stale = start_body("v0", playthrough_id=old, month=2)
    assert_refused(client.post(ACTIONS, json=stale), 409, ErrorCode.game_changed, shown)
    assert snapshot(sql, old) == before


# --- end early -----------------------------------------------------------------------------


def test_end_early_past_setup_ends_the_life_and_a_login_shows_the_start(
    client: TestClient, sql: SqlRunner
) -> None:
    state = past_gift(client)
    response = client.post(ACTIONS, json=end_early_body(state["playthrough_id"]))

    assert response.status_code == 200, response.text
    assert response.json()["result"] == {"result_id": None, "replayed": False}
    ended = response.json()["state"]
    assert (ended["status"], ended["playthrough_id"]) == ("ended", state["playthrough_id"])
    assert ended["hub"] is None
    assert ended["start"]["heading"].startswith("Hei, ")
    assert ended["year"]["ending"] is None
    (row,) = sql("SELECT * FROM playthroughs WHERE id = :id", id=uuid.UUID(state["playthrough_id"]))
    assert (row.status, row.current_month, row.state["core"]["status"]) == ("ended", 1, "ended")
    # The row is kept; the end-early action is logged on it.
    assert log_count(sql, state["playthrough_id"]) == 4
    assert client.get("/api/game").json()["state"] == ended


def test_end_early_during_setup_is_the_wrong_step(client: TestClient, sql: SqlRunner) -> None:
    def refused_on(state: dict[str, Any]) -> None:
        before = snapshot(sql, state["playthrough_id"])
        response = client.post(ACTIONS, json=end_early_body(state["playthrough_id"]))
        assert_refused(response, 409, ErrorCode.wrong_step, state)
        assert snapshot(sql, state["playthrough_id"]) == before

    looking = started(client)
    refused_on(looking)
    # The gift step too: the pengegave can't be drawn again.
    refused_on(post(client, avatar_body(looking["playthrough_id"])))


def test_end_early_on_a_finished_life_is_game_ended_and_a_repeat_replays(
    client: TestClient, sql: SqlRunner
) -> None:
    state = past_gift(client)
    body = end_early_body(state["playthrough_id"])
    ended = post(client, body)
    before = snapshot(sql, state["playthrough_id"])

    again = client.post(ACTIONS, json=body)
    assert again.status_code == 200, again.text
    assert again.json()["result"] == {"result_id": None, "replayed": True}
    response = client.post(ACTIONS, json=end_early_body(state["playthrough_id"]))
    assert_refused(response, 409, ErrorCode.game_ended, ended)

    complete(sql, state["playthrough_id"])
    completed = client.get("/api/game").json()["state"]
    response = client.post(ACTIONS, json=end_early_body(state["playthrough_id"]))
    assert_refused(response, 409, ErrorCode.game_ended, completed)
    rows, logs = snapshot(sql, state["playthrough_id"])
    assert logs == before[1]
