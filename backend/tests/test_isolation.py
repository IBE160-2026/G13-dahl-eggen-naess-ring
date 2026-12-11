"""Two players, one app: each reaches only their own game and account (Story 2.10, spec
2.10's I/O matrix; FR-2, NFR-3, NFR-7, AD-4, AD-10).

Both players share one TestClient, because the app's pool is bound to the client's
event loop (see `tests.test_logout.device`); each player's cookie jar is swapped in for
their requests. Every case checks both sides: the caller gets only their own data, and
the other player's user, sessions, playthrough, action log and seen disclosures are
unchanged.

`test_every_route_is_covered` reads the routes from the app's own OpenAPI document. A
story that adds a route adds it to `CASES` (with a two-player test) or to `PUBLIC`.
"""

import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.shared.api.errors import MESSAGES, ErrorCode
from tests.conftest import SqlRunner
from tests.helpers import (
    PASSWORD,
    avatar_body,
    bsu_deposit_body,
    bsu_withdraw_body,
    end_early_body,
    gift_body,
    sign_up_body,
    spending_level_body,
    start_body,
    stop_cost_body,
    transfer_body,
    unique_ip,
)
from tests.test_loan_quote import WAGE as LOAN_WAGE
from tests.test_loan_quote import _at as loan_month

ACTIONS = "/api/game/actions"
NEW_PASSWORD = "et helt annet passord"


@dataclass
class Player:
    email: str
    nickname: str
    cookies: httpx.Cookies = field(default_factory=httpx.Cookies)
    playthrough_id: str | None = None


@contextmanager
def playing_as(client: TestClient, player: Player) -> Iterator[TestClient]:
    """The client with only `player`'s cookies; a re-issued cookie is kept for them."""
    kept = httpx.Cookies(client.cookies)
    client.cookies = httpx.Cookies(player.cookies)
    try:
        yield client
    finally:
        player.cookies = httpx.Cookies(client.cookies)
        client.cookies = kept


def join(client: TestClient, nickname: str, *, start: bool = True) -> Player:
    """Signs up a new player and, by default, starts a life (the look is then pending)."""
    body = sign_up_body(nickname=nickname)
    player = Player(email=body["email"], nickname=nickname)
    with playing_as(client, player) as c:
        assert c.post("/api/account", json=body).status_code == 204
        if start:
            shown = c.get("/api/game").json()["state"]["start"]["library_version"]
            response = c.post(ACTIONS, json=start_body(shown))
            assert response.status_code == 200, response.text
            player.playthrough_id = response.json()["state"]["playthrough_id"]
    return player


def footprint(sql: SqlRunner, player: Player) -> dict[str, Any]:
    """Everything stored for `player`: user row, sessions, playthrough, action log and the
    «Forenklet» disclosures marked as seen (Story 9.3).
    The activity columns slide when `player` makes a request, so compare it before the
    player's own requests, never after."""
    (user,) = sql(
        "SELECT id, email, nickname, password_hash, last_active_at, is_test FROM users "
        "WHERE email = :e",
        e=player.email,
    )
    sessions = sql(
        "SELECT id, stay_logged_in, last_seen_at, expires_at FROM sessions "
        "WHERE user_id = :u ORDER BY id",
        u=user.id,
    )
    rows = sql("SELECT * FROM playthroughs WHERE user_id = :u", u=user.id)
    logs = sql(
        "SELECT a.* FROM action_log a JOIN playthroughs p ON p.id = a.playthrough_id "
        "WHERE p.user_id = :u ORDER BY a.id",
        u=user.id,
    )
    seen = sql(
        "SELECT disclosure_id, seen_at FROM seen_disclosures WHERE user_id = :u "
        "ORDER BY disclosure_id",
        u=user.id,
    )
    return {
        "user": tuple(user),
        "sessions": [tuple(s) for s in sessions],
        "rows": [tuple(r) for r in rows],
        "logs": [tuple(r) for r in logs],
        "seen": [tuple(r) for r in seen],
    }


def game_state(client: TestClient, player: Player) -> dict[str, Any]:
    with playing_as(client, player) as c:
        response = c.get("/api/game")
    assert response.status_code == 200, response.text
    state: dict[str, Any] = response.json()["state"]
    return state


def assert_game_refusal(response: Any, status: int, code: ErrorCode, state: Any) -> None:
    assert response.status_code == status, response.text
    body = response.json()
    assert (body["code"], body["message"], body["state"]) == (code.value, MESSAGES[code], state)


def can_log_in(client: TestClient, player: Player, password: str) -> bool:
    """A login from a fresh network, leaving every jar as it was."""
    fresh = Player(email=player.email, nickname=player.nickname)
    with playing_as(client, fresh) as c:
        response = c.post(
            "/api/session",
            json={"email": player.email, "password": password, "stay_logged_in": False},
            headers={"X-Client-IP": unique_ip()},
        )
    return response.status_code == 204


@pytest.fixture
def two(client: TestClient) -> tuple[Player, Player]:
    """A and B, each signed up with a started life."""
    return join(client, "Anna"), join(client, "Bent")


# --- the game ------------------------------------------------------------------------------


def test_each_player_reads_only_their_own_game(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    a, b = two
    before = footprint(sql, a)
    state = game_state(client, b)

    assert (state["playthrough_id"], state["nickname"]) == (b.playthrough_id, "Bent")
    assert a.playthrough_id not in str(state) and "Anna" not in str(state)
    assert footprint(sql, a) == before
    assert game_state(client, a)["playthrough_id"] == a.playthrough_id


def test_an_action_on_the_other_players_game_is_game_changed(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    a, b = two
    assert a.playthrough_id is not None
    own = game_state(client, b)
    before_a, before_b = footprint(sql, a), footprint(sql, b)
    with playing_as(client, b) as c:
        # The look is the step B's own game is waiting for, so only the id is wrong.
        response = c.post(ACTIONS, json=avatar_body(a.playthrough_id, "look-2"))

    assert_game_refusal(response, 409, ErrorCode.game_changed, own)
    assert (footprint(sql, a), footprint(sql, b)) == (before_a, before_b)


def _past_the_gift(client: TestClient, player: Player) -> dict[str, Any]:
    """The look and the gift (saved in full) for `player`: the bank is open."""
    assert player.playthrough_id is not None
    with playing_as(client, player) as c:
        assert c.post(ACTIONS, json=avatar_body(player.playthrough_id)).status_code == 200
        response = c.post(ACTIONS, json=gift_body(player.playthrough_id, 0))
    assert response.status_code == 200, response.text
    state: dict[str, Any] = response.json()["state"]
    return state


def test_a_transfer_moves_only_my_money_and_naming_the_other_game_is_game_changed(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    """Story 3.1: the bank and the transfer are per player."""
    a, b = two
    assert a.playthrough_id is not None and b.playthrough_id is not None
    _past_the_gift(client, a)
    own = _past_the_gift(client, b)
    before_a = footprint(sql, a)
    with playing_as(client, b) as c:
        wrong = c.post(ACTIONS, json=transfer_body(a.playthrough_id, "savings", 10))
        assert_game_refusal(wrong, 409, ErrorCode.game_changed, own)
        moved = c.post(ACTIONS, json=transfer_body(b.playthrough_id, "savings", 10))
    assert moved.status_code == 200, moved.text
    assert moved.json()["state"]["bank"]["accounts"][0]["amount"] == 10
    assert footprint(sql, a) == before_a
    assert game_state(client, a)["bank"]["accounts"][0]["amount"] == 0


def test_a_bsu_deposit_and_withdrawal_touch_only_my_bsu(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    """Story 3.2: the BSU is per player; naming the other game is game_changed."""
    a, b = two
    assert a.playthrough_id is not None and b.playthrough_id is not None
    _past_the_gift(client, a)
    own = _past_the_gift(client, b)
    before_a = footprint(sql, a)
    with playing_as(client, b) as c:
        moved = c.post(ACTIONS, json=transfer_body(b.playthrough_id, "savings", 10))
        assert moved.status_code == 200, moved.text
        own = moved.json()["state"]
        wrong = c.post(ACTIONS, json=bsu_deposit_body(a.playthrough_id, 10))
        assert_game_refusal(wrong, 409, ErrorCode.game_changed, own)
        wrong = c.post(ACTIONS, json=bsu_withdraw_body(a.playthrough_id))
        assert_game_refusal(wrong, 409, ErrorCode.game_changed, own)
        deposited = c.post(ACTIONS, json=bsu_deposit_body(b.playthrough_id, 10))
        assert deposited.status_code == 200, deposited.text
        withdrawn = c.post(ACTIONS, json=bsu_withdraw_body(b.playthrough_id))
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["state"]["bank"]["accounts"][2]["sub"] == "Avsluttet"
    assert footprint(sql, a) == before_a
    assert [x["key"] for x in game_state(client, a)["bank"]["accounts"]] == ["current", "savings"]


def test_a_spending_level_and_a_cost_stop_touch_only_my_game(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    """Story 3.3: the spending level and the everyday costs are per player; naming the
    other game is game_changed, and my stop finds only my own costs."""
    a, b = two
    assert a.playthrough_id is not None and b.playthrough_id is not None
    _past_the_gift(client, a)
    own = _past_the_gift(client, b)
    # A running cost in A's game only (the test content has no `monthly_cost` option).
    sql(
        "UPDATE playthroughs SET state = jsonb_set(state, '{life,costs}', "
        '\'[{"amount": 139, "card_payable": false, "binding_months": 0, '
        '"cause": "choice:1", "from_month": 1}]\'::jsonb) WHERE id = :id',
        id=uuid.UUID(a.playthrough_id),
    )
    before_a = footprint(sql, a)
    with playing_as(client, b) as c:
        wrong = c.post(ACTIONS, json=spending_level_body(a.playthrough_id, "high"))
        assert_game_refusal(wrong, 409, ErrorCode.game_changed, own)
        wrong = c.post(ACTIONS, json=stop_cost_body(a.playthrough_id, "choice:1"))
        assert_game_refusal(wrong, 409, ErrorCode.game_changed, own)
        # B has no running cost: A's cost id is no cost of B's.
        mine = c.post(ACTIONS, json=stop_cost_body(b.playthrough_id, "choice:1"))
        assert_game_refusal(mine, 409, ErrorCode.cost_not_running, own)
        changed = c.post(ACTIONS, json=spending_level_body(b.playthrough_id, "high"))
    assert changed.status_code == 200, changed.text
    assert changed.json()["state"]["bank"]["spending"]["applies_from"] == "Gjelder fra februar"
    assert footprint(sql, a) == before_a
    shown = game_state(client, a)
    assert shown["bank"]["spending"]["applies_from"] is None
    assert [cost["id"] for cost in shown["bank"]["everyday_costs"]] == ["choice:1"]


def test_a_start_naming_the_other_players_game_is_game_changed(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    a, _ = two
    fresh = join(client, "Cato", start=False)
    none_view = game_state(client, fresh)
    before_a, before_fresh = footprint(sql, a), footprint(sql, fresh)
    with playing_as(client, fresh) as c:
        shown = none_view["start"]["library_version"]
        response = c.post(ACTIONS, json=start_body(shown, playthrough_id=a.playthrough_id))

    assert_game_refusal(response, 409, ErrorCode.game_changed, none_view)
    assert (footprint(sql, a), footprint(sql, fresh)) == (before_a, before_fresh)


def test_ending_early_or_starting_again_naming_the_other_players_game_is_game_changed(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    """Story 4.6: end early names only my game, and a new life replaces only my finished
    one, even when the other player's life is finished too."""
    a, b = two
    assert a.playthrough_id is not None and b.playthrough_id is not None
    _past_the_gift(client, a)
    own = _past_the_gift(client, b)
    before_a, before_b = footprint(sql, a), footprint(sql, b)
    with playing_as(client, b) as c:
        response = c.post(ACTIONS, json=end_early_body(a.playthrough_id))
    assert_game_refusal(response, 409, ErrorCode.game_changed, own)
    assert (footprint(sql, a), footprint(sql, b)) == (before_a, before_b)

    for player in (a, b):
        with playing_as(client, player) as c:
            ended = c.post(ACTIONS, json=end_early_body(player.playthrough_id))
        assert ended.status_code == 200, ended.text
    b_ended = game_state(client, b)
    before_a, before_b = footprint(sql, a), footprint(sql, b)
    with playing_as(client, b) as c:
        shown = b_ended["start"]["library_version"]
        response = c.post(ACTIONS, json=start_body(shown, playthrough_id=a.playthrough_id))
    assert_game_refusal(response, 409, ErrorCode.game_changed, b_ended)
    assert (footprint(sql, a), footprint(sql, b)) == (before_a, before_b)


def test_a_request_id_the_other_player_used_is_applied_to_my_own_game(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    a, b = two
    assert a.playthrough_id is not None and b.playthrough_id is not None
    # The look is each game's first step since Story 2.4.
    used = avatar_body(a.playthrough_id, "look-2")
    with playing_as(client, a) as c:
        assert c.post(ACTIONS, json=used).status_code == 200
    before_a = footprint(sql, a)
    with playing_as(client, b) as c:
        response = c.post(
            ACTIONS, json=avatar_body(b.playthrough_id, "look-3", request_id=used["request_id"])
        )

    assert response.status_code == 200, response.text
    envelope = response.json()
    assert envelope["result"]["replayed"] is False
    assert envelope["state"]["playthrough_id"] == b.playthrough_id
    assert footprint(sql, a) == before_a
    logged = sql(
        "SELECT playthrough_id, action FROM action_log WHERE request_id = :r ORDER BY id",
        r=uuid.UUID(used["request_id"]),
    )
    assert [(str(r.playthrough_id), r.action["look"]) for r in logged] == [
        (a.playthrough_id, "look-2"),
        (b.playthrough_id, "look-3"),
    ]


# --- the account ---------------------------------------------------------------------------


def test_a_nickname_change_naming_the_other_player_changes_only_mine(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    a, b = two
    before = footprint(sql, a)
    (a_id,) = sql("SELECT id FROM users WHERE email = :e", e=a.email)
    with playing_as(client, b) as c:
        response = c.patch(
            "/api/account", json={"nickname": "Bjørn", "user_id": str(a_id.id), "email": a.email}
        )

    assert response.status_code == 204, response.text
    assert footprint(sql, a) == before
    assert game_state(client, b)["nickname"] == "Bjørn"
    assert game_state(client, a)["nickname"] == "Anna"


def test_a_deletion_naming_the_other_player_deletes_only_me(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    a, b = two
    before = footprint(sql, a)
    (a_id,) = sql("SELECT id FROM users WHERE email = :e", e=a.email)
    with playing_as(client, b) as c:
        response = c.request(
            "DELETE",
            "/api/account",
            json={"password": PASSWORD, "user_id": str(a_id.id), "email": a.email},
            headers={"X-Client-IP": unique_ip()},
        )

    assert response.status_code == 204, response.text
    assert sql("SELECT id FROM users WHERE email = :e", e=b.email) == []
    assert footprint(sql, a) == before
    assert game_state(client, a)["playthrough_id"] == a.playthrough_id


def test_a_password_change_naming_the_other_player_changes_only_mine(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    a, b = two
    before = footprint(sql, a)
    (a_id,) = sql("SELECT id FROM users WHERE email = :e", e=a.email)
    with playing_as(client, b) as c:
        response = c.put(
            "/api/account/password",
            json={
                "current_password": PASSWORD,
                "new_password": NEW_PASSWORD,
                "user_id": str(a_id.id),
                "email": a.email,
            },
            headers={"X-Client-IP": unique_ip()},
        )

    assert response.status_code == 204, response.text
    assert footprint(sql, a) == before
    assert can_log_in(client, a, PASSWORD) and not can_log_in(client, a, NEW_PASSWORD)
    assert can_log_in(client, b, NEW_PASSWORD)


@pytest.mark.parametrize("route", ["delete", "password"])
def test_the_other_players_password_is_wrong_password_on_my_session(
    client: TestClient, sql: SqlRunner, route: str
) -> None:
    a = join(client, "Anna", start=False)
    b = join(client, "Bent", start=False)
    # A's password differs from B's, so B sending it proves it is checked against B.
    with playing_as(client, a) as c:
        assert (
            c.put(
                "/api/account/password",
                json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
                headers={"X-Client-IP": unique_ip()},
            ).status_code
            == 204
        )
    before_a, before_b = footprint(sql, a), footprint(sql, b)
    with playing_as(client, b) as c:
        if route == "delete":
            response = c.request(
                "DELETE",
                "/api/account",
                json={"password": NEW_PASSWORD},
                headers={"X-Client-IP": unique_ip()},
            )
            field_name = "password"
        else:
            response = c.put(
                "/api/account/password",
                json={"current_password": NEW_PASSWORD, "new_password": "enda et nytt passord"},
                headers={"X-Client-IP": unique_ip()},
            )
            field_name = "current_password"

    assert response.status_code == 403, response.text
    assert response.json()["code"] == ErrorCode.wrong_password.value
    assert response.json()["fields"][0]["field"] == field_name
    assert footprint(sql, a) == before_a
    assert footprint(sql, b)["user"] == before_b["user"]


@pytest.mark.parametrize("path", ["/api/session", "/api/sessions"])
def test_a_logout_ends_only_my_sessions(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player], path: str
) -> None:
    a, b = two
    before = footprint(sql, a)
    with playing_as(client, b) as c:
        assert c.delete(path).status_code == 204
        assert c.get("/api/game").status_code == 401

    assert footprint(sql, a) == before
    assert game_state(client, a)["playthrough_id"] == a.playthrough_id


# --- the «Forenklet» disclosures (Story 9.3) ------------------------------------------------


def _disclosure_ids(state: dict[str, Any], *, seen: bool) -> set[str]:
    return {d["id"] for d in state["explain"]["disclosures"] if d["seen"] is seen}


def test_a_disclosure_marked_seen_is_only_mine(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    a, b = two
    before = footprint(sql, a)
    with playing_as(client, b) as c:
        response = c.post("/api/disclosures/seen", json={"disclosure_id": "D6"})

    assert response.status_code == 204, response.text
    assert footprint(sql, a) == before
    assert "D6" in _disclosure_ids(game_state(client, b), seen=True)
    assert "D6" in _disclosure_ids(game_state(client, a), seen=False)


def test_a_disclosure_naming_the_other_player_marks_only_mine(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    """The player is the session's: a `user_id` in the body is ignored, as on the account."""
    a, b = two
    before = footprint(sql, a)
    (a_id,) = sql("SELECT id FROM users WHERE email = :e", e=a.email)
    with playing_as(client, b) as c:
        response = c.post(
            "/api/disclosures/seen", json={"disclosure_id": "D6", "user_id": str(a_id.id)}
        )

    assert response.status_code == 204, response.text
    assert footprint(sql, a) == before
    assert [r[0] for r in footprint(sql, b)["seen"]] == ["D6"]


def test_om_tallene_reads_my_own_library(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    """GET /api/disclosures stores nothing and reads no other player's data."""
    a, b = two
    before = footprint(sql, a)
    with playing_as(client, b) as c:
        response = c.get("/api/disclosures")

    assert response.status_code == 200, response.text
    assert sum(len(g["items"]) for g in response.json()["groups"]) == 26
    assert footprint(sql, a) == before


def test_a_loan_quote_prices_only_my_own_life(
    client: TestClient, sql: SqlRunner, two: tuple[Player, Player]
) -> None:
    """Story 7.3: GET /api/game/quote takes the life from the session. A can borrow; B,
    still in month 1, gets B's own refusal, and A's game is untouched."""
    a, b = two
    assert a.playthrough_id is not None
    _past_the_gift(client, a)
    _past_the_gift(client, b)
    loan_month(sql, a.playthrough_id, 37, wage=LOAN_WAGE)
    before = footprint(sql, a)
    with playing_as(client, b) as c:
        mine = c.get("/api/game/quote", params={"kind": "loan", "amount": 5000, "term": 12})
    assert_game_refusal(mine, 422, ErrorCode.invalid_option, None)
    assert footprint(sql, a) == before
    with playing_as(client, a) as c:
        theirs = c.get("/api/game/quote", params={"kind": "loan", "amount": 5000, "term": 12})
    assert theirs.status_code == 200, theirs.text
    assert theirs.json()["quote"]["amount"] == 5000


# --- no session ------------------------------------------------------------------------------


def _game_get(c: TestClient, p: Player) -> Any:
    return c.get("/api/game")


def _game_action(c: TestClient, p: Player) -> Any:
    return c.post(ACTIONS, json=gift_body(p.playthrough_id or str(uuid.uuid4())))


def _nickname(c: TestClient, p: Player) -> Any:
    return c.patch("/api/account", json={"nickname": "Navn"})


def _delete(c: TestClient, p: Player) -> Any:
    return c.request("DELETE", "/api/account", json={"password": PASSWORD})


def _password(c: TestClient, p: Player) -> Any:
    return c.put(
        "/api/account/password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )


def _log_out(c: TestClient, p: Player) -> Any:
    return c.delete("/api/session")


def _log_out_everywhere(c: TestClient, p: Player) -> Any:
    return c.delete("/api/sessions")


def _disclosure_seen(c: TestClient, p: Player) -> Any:
    return c.post("/api/disclosures/seen", json={"disclosure_id": "D6"})


def _disclosure_page(c: TestClient, p: Player) -> Any:
    return c.get("/api/disclosures")


def _loan_quote(c: TestClient, p: Player) -> Any:
    return c.get("/api/game/quote", params={"kind": "loan", "amount": 5000, "term": 12})


# Every route that takes the player from the session, with its two-player tests above
# and the request the 401 test sends. A later story adds its route here and a test above.
CASES: dict[tuple[str, str], Callable[[TestClient, Player], Any]] = {
    ("GET", "/api/game"): _game_get,
    ("POST", "/api/game/actions"): _game_action,
    ("PATCH", "/api/account"): _nickname,
    ("DELETE", "/api/account"): _delete,
    ("PUT", "/api/account/password"): _password,
    ("DELETE", "/api/session"): _log_out,
    ("DELETE", "/api/sessions"): _log_out_everywhere,
    ("POST", "/api/disclosures/seen"): _disclosure_seen,
    ("GET", "/api/disclosures"): _disclosure_page,
    ("GET", "/api/game/quote"): _loan_quote,
}

# Routes that run without a session, so there is no player to take from it.
PUBLIC = {
    ("GET", "/api/health"),  # no player data at all
    ("POST", "/api/account"),  # sign-up: makes the player
    ("POST", "/api/session"),  # login: the email and password name the player
    ("POST", "/api/password-reset"),  # same answer for every address (FR-3)
    ("POST", "/api/password-reset/complete"),  # the link's token names the player
}


@pytest.mark.parametrize("session", ["none", "ended", "expired"])
@pytest.mark.parametrize("route", sorted(CASES), ids=lambda r: f"{r[0]} {r[1]}")
def test_every_session_route_without_a_live_session_is_not_logged_in(
    client: TestClient, sql: SqlRunner, route: tuple[str, str], session: str
) -> None:
    player = join(client, "Dina")
    before = footprint(sql, player)
    caller = Player(
        email=player.email, nickname=player.nickname, playthrough_id=player.playthrough_id
    )
    if session == "ended":
        caller.cookies = httpx.Cookies(player.cookies)
        with playing_as(client, player) as c:
            assert c.delete("/api/session").status_code == 204
        before = footprint(sql, player)
    elif session == "expired":
        caller.cookies = httpx.Cookies(player.cookies)
        sql(
            "UPDATE sessions SET expires_at = now() - interval '1 second' "
            "WHERE user_id = (SELECT id FROM users WHERE email = :e) RETURNING id",
            e=player.email,
        )
        before = footprint(sql, player)
    with playing_as(client, caller) as c:
        response = CASES[route](c, caller)

    assert_game_refusal(response, 401, ErrorCode.not_logged_in, None)
    assert footprint(sql, player) == before


def test_every_route_is_covered(app: FastAPI) -> None:
    paths: dict[str, dict[str, Any]] = app.openapi()["paths"]
    routes = {(method.upper(), path) for path, ops in paths.items() for method in ops}
    missing = routes - set(CASES) - PUBLIC
    assert not missing, (
        f"{sorted(missing)} has no two-player test: add it to CASES in "
        "tests/test_isolation.py with a test that the other player can't reach it, "
        "or to PUBLIC if it runs without a session (Story 2.10)"
    )
    assert routes >= set(CASES) | PUBLIC, sorted((set(CASES) | PUBLIC) - routes)


@pytest.mark.parametrize("route", sorted(PUBLIC), ids=lambda r: f"{r[0]} {r[1]}")
def test_a_public_route_answers_without_a_session(
    client: TestClient, route: tuple[str, str]
) -> None:
    """A route in PUBLIC must not need a session: with no cookie and an empty body it gets
    an answer or a body refusal, never 401, so an authenticated route can't hide there."""
    method, path = route
    response = client.request(method, path, json={}, headers={"X-Client-IP": unique_ip()})
    # A body refusal (422) is fine; a missing route, a wrong method or a crash is not.
    assert response.status_code not in (401, 404, 405), response.text
    assert response.status_code < 500, response.text
