"""The fixtures the `tests/game_api/` files share: a started life, and one on the gift step."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import SqlRunner
from tests.game_api.support import ACTIONS, shown_version
from tests.helpers import (
    avatar_body,
    sign_up,
    start_body,
)


@pytest.fixture
def started(client: TestClient, sql: SqlRunner) -> Iterator[dict[str, Any]]:
    """A user with a started life: the sign-up body, the start body and its response."""
    account = sign_up(client)
    body = start_body(shown_version(client))
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 200, response.text
    yield {"account": account, "body": body, "response": response.json()}


@pytest.fixture
def gifting(client: TestClient, started: dict[str, Any]) -> dict[str, Any]:
    """`started` with a look picked (Story 2.4): on the gift step. `body` and `response`
    are the look's."""
    body = avatar_body(started["response"]["state"]["playthrough_id"], "look-2")
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 200, response.text
    return {"account": started["account"], "body": body, "response": response.json()}
