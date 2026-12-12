"""`POST /api/disclosures/seen`, `GET /api/disclosures` and the view's `seen` (spec 9.3's
I/O matrix; FR-40, FR-43, AD-5, AD-13) through the real app on Postgres.

Each test signs up its own user, because the test database lives for the whole session.
A completed life is prepared as in `test_new_life.py` (`helpers.complete`).
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from app.shared.api.errors import ErrorCode
from app.shared.engine.content_model import DISCLOSURE_IDS, ContentSet, TextItem
from tests.conftest import SqlRunner
from tests.helpers import (
    PASSWORD,
    assert_refusal,
    avatar_body,
    complete,
    continue_body,
    end_early_body,
    gift_body,
    sign_up,
    start_body,
    user_row,
)

ACTIONS = "/api/game/actions"
SEEN = "/api/disclosures/seen"
PAGE = "/api/disclosures"
# The fixture's wording (`engine_fixtures.DISCLOSURE_TEXTS`); v2 below rewrites D26.
D26_V1 = "Forenklet D26."
D26_V2 = "Forenklet D26 i v2."


def post(client: TestClient, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 200, response.text
    state: dict[str, Any] = response.json()["state"]
    return state


def past_gift(client: TestClient) -> tuple[dict[str, Any], str]:
    """A new user's life on month 1's hub; the state and the user's email."""
    body = sign_up(client)
    shown = client.get("/api/game").json()["state"]["start"]["library_version"]
    state = post(client, start_body(shown))
    state = post(client, avatar_body(state["playthrough_id"]))
    return post(client, gift_body(state["playthrough_id"], 0)), str(body["email"])


def disclosures(state: dict[str, Any]) -> dict[str, bool]:
    """The view's active disclosures: id → seen."""
    return {item["id"]: item["seen"] for item in state["explain"]["disclosures"]}


def seen_rows(sql: SqlRunner, email: str) -> list[str]:
    user_id = user_row(sql, email).id
    rows = sql(
        "SELECT disclosure_id FROM seen_disclosures WHERE user_id = :id ORDER BY disclosure_id",
        id=user_id,
    )
    return [row.disclosure_id for row in rows]


# --- POST /api/disclosures/seen -------------------------------------------------------


def test_skjonner_stores_the_id_and_the_view_shows_it_seen(
    client: TestClient, sql: SqlRunner
) -> None:
    state, email = past_gift(client)
    assert disclosures(state)["D26"] is False

    response = client.post(SEEN, json={"disclosure_id": "D26"})

    assert response.status_code == 204
    assert response.content == b""
    assert seen_rows(sql, email) == ["D26"]
    shown = client.get("/api/game").json()["state"]
    assert disclosures(shown)["D26"] is True
    assert disclosures(shown)["D17"] is False
    # An action's view reads the record too.
    after = post(client, continue_body(state["playthrough_id"], 1))
    assert disclosures(after)["D26"] is True


def test_a_repeat_is_204_and_still_one_row(client: TestClient, sql: SqlRunner) -> None:
    _, email = past_gift(client)
    assert client.post(SEEN, json={"disclosure_id": "D26"}).status_code == 204
    assert client.post(SEEN, json={"disclosure_id": "D26"}).status_code == 204
    assert seen_rows(sql, email) == ["D26"]


def test_any_of_the_26_can_be_marked_even_without_a_life(
    client: TestClient, sql: SqlRunner
) -> None:
    body = sign_up(client)
    for id in DISCLOSURE_IDS:
        assert client.post(SEEN, json={"disclosure_id": id}).status_code == 204
    assert sorted(seen_rows(sql, str(body["email"]))) == sorted(DISCLOSURE_IDS)


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"disclosure_id": "D27"}, "wrong_type"),
        ({"disclosure_id": "D0"}, "wrong_type"),
        ({"disclosure_id": "d26"}, "wrong_type"),
        ({"disclosure_id": None}, "wrong_type"),
        ({"disclosure_id": 26}, "wrong_type"),
        ({}, "missing"),
    ],
)
def test_an_unknown_or_malformed_id_is_invalid_input(
    client: TestClient, sql: SqlRunner, body: dict[str, Any], code: str
) -> None:
    email = str(sign_up(client)["email"])
    response = client.post(SEEN, json=body)
    assert_refusal(
        response, 422, ErrorCode.invalid_input, [{"field": "disclosure_id", "code": code}]
    )
    assert seen_rows(sql, email) == []


def test_logged_out_is_401(client: TestClient) -> None:
    response = client.post(SEEN, json={"disclosure_id": "D26"})
    assert response.status_code == 401
    assert response.json()["code"] == "not_logged_in"
    assert client.get(PAGE).json()["code"] == "not_logged_in"


# --- the record per account -----------------------------------------------------------


def test_a_new_life_keeps_the_record(client: TestClient, sql: SqlRunner) -> None:
    state, email = past_gift(client)
    assert client.post(SEEN, json={"disclosure_id": "D26"}).status_code == 204
    old = state["playthrough_id"]
    post(client, end_early_body(old))
    shown = client.get("/api/game").json()["state"]
    start = start_body(shown["start"]["library_version"], playthrough_id=old)
    new = post(client, start)
    new = post(client, avatar_body(new["playthrough_id"]))
    new = post(client, gift_body(new["playthrough_id"], 0))

    assert new["playthrough_id"] != old
    assert disclosures(new)["D26"] is True
    assert seen_rows(sql, email) == ["D26"]


def test_play_again_from_a_completed_life_keeps_the_record(
    client: TestClient, sql: SqlRunner
) -> None:
    # «Spill på nytt» (Story 4.6) replaces a completed life; the seen record is the
    # account's, so it survives (Story 9.3, #383).
    state, email = past_gift(client)
    assert client.post(SEEN, json={"disclosure_id": "D26"}).status_code == 204
    old = state["playthrough_id"]
    complete(sql, old)
    shown = client.get("/api/game").json()["state"]
    assert shown["status"] == "completed" and shown["start"] is not None
    # D15 is the ending's, unseen; marked as its «Skjønner» does, the ending shows it seen.
    assert disclosures(shown)["D15"] is False
    assert client.post(SEEN, json={"disclosure_id": "D15"}).status_code == 204
    assert disclosures(client.get("/api/game").json()["state"])["D15"] is True
    start = start_body(shown["start"]["library_version"], playthrough_id=old)
    new = post(client, start)
    new = post(client, avatar_body(new["playthrough_id"]))
    new = post(client, gift_body(new["playthrough_id"], 0))

    assert new["playthrough_id"] != old
    assert new["status"] == "active"
    assert sql("SELECT 1 FROM playthroughs WHERE id = :id", id=uuid.UUID(old)) == []
    assert seen_rows(sql, email) == ["D15", "D26"]
    assert disclosures(new)["D26"] is True


def test_another_device_sees_the_record(client: TestClient) -> None:
    _, email = past_gift(client)
    assert client.post(SEEN, json={"disclosure_id": "D26"}).status_code == 204
    # A new login is a new session, as on another device.
    client.cookies.clear()
    login = {"email": email, "password": PASSWORD, "stay_logged_in": False}
    assert client.post("/api/session", json=login).status_code == 204
    assert disclosures(client.get("/api/game").json()["state"])["D26"] is True


def test_deleting_the_account_deletes_the_record(client: TestClient, sql: SqlRunner) -> None:
    _, email = past_gift(client)
    assert client.post(SEEN, json={"disclosure_id": "D26"}).status_code == 204
    user_id = user_row(sql, email).id
    sql("DELETE FROM users WHERE id = :id", id=user_id)
    assert sql("SELECT 1 FROM seen_disclosures WHERE user_id = :id", id=user_id) == []


# --- GET /api/disclosures -------------------------------------------------------------


@pytest.fixture
def two_libraries(content: ContentSet) -> ContentSet:
    """The session's content with a v2 library: v1 with D26 rewritten. The start versions
    are then v2's, while a life started before keeps its pinned v1."""
    v1 = content.libraries["v1"]
    texts: dict[str, TextItem] = {}
    for id, item in v1.texts.items():
        if (item.kind, item.key) == ("disclosure", "d26"):
            item = item.model_copy(update={"text": D26_V2})
        texts[id] = item
    v2 = v1.model_copy(update={"name": "v2", "texts": texts})
    return ContentSet(configs=content.configs, libraries={"v1": v1, "v2": v2})


@pytest.fixture
def client_v2(settings: Settings, two_libraries: ContentSet) -> Iterator[TestClient]:
    app = create_app(build_kernel(), settings, two_libraries)
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def page_d26(client: TestClient) -> str:
    response = client.get(PAGE)
    assert response.status_code == 200, response.text
    groups = response.json()["groups"]
    items = {item["id"]: item for group in groups for item in group["items"]}
    return str(items["D26"]["text"])


def test_the_page_lists_all_26_in_their_groups(client: TestClient) -> None:
    sign_up(client)
    response = client.get(PAGE)
    assert response.status_code == 200
    groups = response.json()["groups"]
    assert [group["name"] for group in groups] == ["Penger", "Resten"]
    ids = [item["id"] for group in groups for item in group["items"]]
    assert ids == list(DISCLOSURE_IDS)
    first = groups[0]["items"][0]
    assert first == {"id": "D1", "title": "Tittel D1", "text": "Forenklet D1."}


def test_the_page_follows_the_shown_playthroughs_library(
    client: TestClient, client_v2: TestClient, sql: SqlRunner
) -> None:
    # No life: the start versions (v2 on the two-library app).
    sign_up(client_v2)
    assert page_d26(client_v2) == D26_V2

    # An active life pinned to v1 (started while v1 was the newest) shows v1's text.
    state, _ = past_gift(client)
    cookie = client.cookies
    client_v2.cookies = cookie
    assert page_d26(client_v2) == D26_V1
    # Completed: still the pinned library.
    complete(sql, state["playthrough_id"])
    assert page_d26(client_v2) == D26_V1
    # Ended: the start versions again.
    sql(
        "UPDATE playthroughs SET status = 'ended', "
        "state = jsonb_set(state, '{core,status}', '\"ended\"') WHERE id = :id",
        id=uuid.UUID(state["playthrough_id"]),
    )
    assert page_d26(client_v2) == D26_V2
