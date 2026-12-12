"""The game action's access line names the action and the replay (#485, NFR-9, NFR-3).

`POST /api/game/actions` writes its one `app.access` line with `action`, the validated
action's `type`, and `replayed` once the pipeline answered, so the month p90 can be read
from the playtest traffic (`frontend/e2e/manual-checks.md` section F). A refusal keeps
`action` without `replayed`; a malformed body and every other route have neither. No line
carries the player's email, nickname or `user_id`.
"""

import json
import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.shared.api.logging import JsonFormatter
from tests.conftest import SqlRunner
from tests.helpers import avatar_body, continue_body, gift_body, sign_up, start_body, user_row

ACTIONS = "/api/game/actions"
# The fields every access line had before #485.
BASE_FIELDS = {
    "ts",
    "level",
    "logger",
    "msg",
    "request_id",
    "method",
    "path",
    "status",
    "duration_ms",
}


def _post(client: TestClient, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 200, response.text
    state: dict[str, Any] = response.json()["state"]
    return state


def _one_line(caplog: pytest.LogCaptureFixture) -> dict[str, Any]:
    """The one access record since the last clear, as its formatted JSON line."""
    records = [r for r in caplog.records if r.name == "app.access"]
    assert len(records) == 1, [r.__dict__.get("path") for r in records]
    line: dict[str, Any] = json.loads(JsonFormatter().format(records[0]))
    caplog.clear()
    return line


def test_the_access_lines_name_the_action_and_the_replay_only(
    client: TestClient, caplog: pytest.LogCaptureFixture, sql: SqlRunner
) -> None:
    caplog.set_level(logging.INFO)
    account = sign_up(client)
    shown = client.get("/api/game").json()["state"]["start"]["library_version"]
    state = _post(client, start_body(shown))
    playthrough = state["playthrough_id"]
    state = _post(client, avatar_body(playthrough))
    state = _post(client, gift_body(playthrough, 0))
    assert state["pending"] == "none", state["pending"]
    lines: list[dict[str, Any]] = []

    # A month: the first continue.
    caplog.clear()
    body = continue_body(playthrough, 1, state["plan_version"])
    assert client.post(ACTIONS, json=body).status_code == 200
    # Only the access line names the action; the game's own lines don't (NFR-3).
    named = [r.name for r in caplog.records if "action" in json.loads(JsonFormatter().format(r))]
    assert named == ["app.access"]
    month = _one_line(caplog)
    assert month["path"] == ACTIONS
    assert month["status"] == 200
    assert month["action"] == "continue"
    assert month["replayed"] is False
    assert set(month) == BASE_FIELDS | {"action", "replayed"}
    lines.append(month)

    # The same request again is answered from the action log.
    assert client.post(ACTIONS, json=body).status_code == 200
    replay = _one_line(caplog)
    assert replay["status"] == 200
    assert replay["action"] == "continue"
    assert replay["replayed"] is True
    lines.append(replay)

    # A refusal: month 1 again after the month moved on.
    refused = client.post(ACTIONS, json=continue_body(playthrough, 1, state["plan_version"]))
    assert refused.status_code == 409, refused.text
    refusal = _one_line(caplog)
    assert refusal["status"] == 409
    assert refusal["action"] == "continue"
    assert "replayed" not in refusal
    lines.append(refusal)

    # A malformed body never reaches the type.
    malformed = client.post(ACTIONS, json={"request_id": "x", "action": {"type": "continue"}})
    assert malformed.status_code == 422
    invalid = _one_line(caplog)
    assert invalid["status"] == 422
    assert "action" not in invalid
    assert "replayed" not in invalid
    lines.append(invalid)

    # Another route.
    assert client.get("/api/game").status_code == 200
    game = _one_line(caplog)
    assert game["path"] == "/api/game"
    assert set(game) == BASE_FIELDS
    lines.append(game)

    user_id = str(user_row(sql, account["email"]).id)
    for line in lines:
        assert "user_id" not in line
        text = json.dumps(line, ensure_ascii=False)
        for secret in (account["email"], account["nickname"], account["password"], user_id):
            assert secret not in text
        assert user_id.replace("-", "") not in text
