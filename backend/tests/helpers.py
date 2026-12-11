"""Helpers the account tests share: unique addresses and networks, a sign-up body,
and readers for the cookie, the user row, its sessions and a refusal envelope."""

import uuid
from typing import Any

from app.shared.api.auth import SESSION_COOKIE
from app.shared.api.errors import MESSAGES, ErrorCode
from tests.conftest import SqlRunner

PASSWORD = "riktig hest batteri"
NICKNAME = "Mak"


def unique_email() -> str:
    return f"ola.nord+{uuid.uuid4().hex[:10]}@eksempel.no"


def add_user(
    sql: SqlRunner, email: str, *, is_test: bool = False, nickname: str = NICKNAME
) -> uuid.UUID:
    """A user row straight into the database; returns its id."""
    user_id = uuid.uuid4()
    sql(
        "INSERT INTO users (id, email, password_hash, nickname, created_at, last_active_at,"
        " is_test) VALUES (:id, :email, 'x', :nickname, now(), now(), :is_test)",
        id=user_id,
        email=email,
        nickname=nickname,
        is_test=is_test,
    )
    return user_id


def unique_ip() -> str:
    raw = uuid.uuid4().int
    return f"10.{raw % 250}.{(raw >> 8) % 250}.{(raw >> 16) % 250 + 1}"


def sign_up_body(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "email": unique_email(),
        "password": PASSWORD,
        "nickname": NICKNAME,
        "stay_logged_in": False,
    }
    body.update(overrides)
    return body


def set_cookie(response: Any) -> str:
    cookies = [v for k, v in response.headers.multi_items() if k == "set-cookie"]
    assert len(cookies) == 1, cookies
    assert cookies[0].startswith(f"{SESSION_COOKIE}=")
    return cookies[0]


def cookie_attributes(header: str) -> dict[str, str]:
    parts = [part.strip() for part in header.split(";")[1:]]
    return {
        name.lower(): value for name, _, value in (part.partition("=") for part in parts) if name
    }


def user_row(sql: SqlRunner, email: str) -> Any:
    rows = sql("SELECT * FROM users WHERE email = :email", email=email)
    assert len(rows) == 1
    return rows[0]


def sessions_of(sql: SqlRunner, user_id: uuid.UUID) -> list[Any]:
    return list(sql("SELECT * FROM sessions WHERE user_id = :id", id=user_id))


def assert_refusal(response: Any, status: int, code: ErrorCode, fields: list[dict[str, str]]):
    assert response.status_code == status
    body = response.json()
    assert body == {"code": code.value, "message": MESSAGES[code], "state": None, "fields": fields}
    assert "set-cookie" not in response.headers


# --- game -------------------------------------------------------------------------------


def sign_up(client: Any, **overrides: Any) -> dict[str, Any]:
    """Signs up a new user on `client` (the cookie stays on it) and returns the body."""
    body = sign_up_body(**overrides)
    response = client.post("/api/account", json=body)
    assert response.status_code == 204, response.text
    return body


def start_body(
    library_version: str, life_goal: str = "save_big", **overrides: Any
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": None,
        "month": 1,
        "action": {"type": "start", "life_goal": life_goal, "library_version": library_version},
    }
    body.update(overrides)
    return body


def start_life(client: Any, life_goal: str = "save_big") -> Any:
    """Signs up a new user and starts a life with the versions the view shows."""
    sign_up(client)
    shown = client.get("/api/game").json()["state"]["start"]["library_version"]
    return client.post("/api/game/actions", json=start_body(shown, life_goal))


def gift_body(playthrough_id: str, option: Any = 0, **overrides: Any) -> dict[str, Any]:
    """A `gift_choice` request for month 1 on `playthrough_id` (Story 2.3)."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": 1,
        "action": {"type": "gift_choice", "option": option},
    }
    body.update(overrides)
    return body


def avatar_body(playthrough_id: str, look: Any = "look-1", **overrides: Any) -> dict[str, Any]:
    """An `avatar_choice` request for month 1 on `playthrough_id` (Story 2.4)."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": 1,
        "action": {"type": "avatar_choice", "look": look},
    }
    body.update(overrides)
    return body


def event_body(playthrough_id: str, option: Any = 0, **overrides: Any) -> dict[str, Any]:
    """An `event_choice` request for month 1 on `playthrough_id` (Story 2.5)."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": 1,
        "action": {"type": "event_choice", "option": option},
    }
    body.update(overrides)
    return body


def continue_body(
    playthrough_id: str, month: Any, plan_version: Any = 0, **overrides: Any
) -> dict[str, Any]:
    """A `continue` request for `month` on `playthrough_id` (Story 2.6)."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "continue", "plan_version": plan_version},
    }
    body.update(overrides)
    return body


def end_early_body(playthrough_id: str, month: Any = 1, **overrides: Any) -> dict[str, Any]:
    """An `end_early` request for `month` on `playthrough_id` (Story 4.6)."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "end_early"},
    }
    body.update(overrides)
    return body


def complete(sql: SqlRunner, playthrough_id: str) -> None:
    """A prepared completed life (Story 4.6): the row's status and the state's `core.status`,
    since playing 60 months through the API is beyond these tests."""
    sql(
        "UPDATE playthroughs SET status = 'completed', "
        "state = jsonb_set(state, '{core,status}', '\"completed\"') WHERE id = :id",
        id=uuid.UUID(playthrough_id),
    )


def prepare_event(sql: SqlRunner, playthrough_id: str, event_id: str, version: int = 1) -> None:
    """Stores `event_id` as the current month's event in AD-8's stored-item shape, as the
    selection step (Story 2.6) stores a drawn one; for tests that need a given event in
    month 1, which is never drawn."""
    sql(
        "UPDATE playthroughs SET state = jsonb_set(state, '{selection}', jsonb_build_object("
        "'month', (state->'core'->>'current_month')::int, "
        "'event', jsonb_build_object('source', 'library', 'id', CAST(:event AS text), "
        "'version', CAST(:version AS int)))) WHERE id = :id",
        event=event_id,
        version=version,
        id=uuid.UUID(playthrough_id),
    )


def transfer_body(
    playthrough_id: str, source: str, amount: Any, month: Any = 1, **overrides: Any
) -> dict[str, Any]:
    """A `transfer` request (Story 3.1): `amount` from `source` to the other account."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "transfer", "source": source, "amount": amount},
    }
    body.update(overrides)
    return body


def bsu_deposit_body(
    playthrough_id: str, amount: Any, month: Any = 1, **overrides: Any
) -> dict[str, Any]:
    """A `bsu_deposit` request (Story 3.2): `amount` from the current account."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "bsu_deposit", "amount": amount},
    }
    body.update(overrides)
    return body


def spending_level_body(
    playthrough_id: str, level: Any, month: Any = 1, **overrides: Any
) -> dict[str, Any]:
    """A `set_spending_level` request (Story 3.3): the level for next month."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "set_spending_level", "level": level},
    }
    body.update(overrides)
    return body


def stop_cost_body(
    playthrough_id: str, cost: Any, month: Any = 1, **overrides: Any
) -> dict[str, Any]:
    """A `stop_cost` request (Story 3.3): stop the running everyday cost `cost`."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "stop_cost", "cost": cost},
    }
    body.update(overrides)
    return body


def take_job_body(
    playthrough_id: str, option: Any, month: Any = 1, **overrides: Any
) -> dict[str, Any]:
    """A `take_job` request (Story 6.3): the open job `option`, from next month."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "take_job", "option": option},
    }
    body.update(overrides)
    return body


def work_body(
    playthrough_id: str, action: dict[str, Any], month: Any = 1, **overrides: Any
) -> dict[str, Any]:
    """A request for one of Story 6.6's work actions (`ask_hours`, `answer_work_offer`,
    `end_extra_shifts`), all from next month."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": action,
    }
    body.update(overrides)
    return body


def quit_job_body(playthrough_id: str, month: Any = 1, **overrides: Any) -> dict[str, Any]:
    """A `quit_job` request (Story 6.3): the job held ends this month."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "quit_job"},
    }
    body.update(overrides)
    return body


def take_option_body(
    playthrough_id: str, option: Any, month: Any = 1, **overrides: Any
) -> dict[str, Any]:
    """A `take_option` request (Story 5.4): take the open option `option`."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "take_option", "option": option},
    }
    body.update(overrides)
    return body


def buy_moped_body(
    playthrough_id: str, model: Any = "used", month: Any = 1, **overrides: Any
) -> dict[str, Any]:
    """A `buy_moped` request (Story 8.3): buy the `model` moped now."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "buy_moped", "model": model},
    }
    body.update(overrides)
    return body


def sell_moped_body(playthrough_id: str, month: Any = 1, **overrides: Any) -> dict[str, Any]:
    """A `sell_moped` request (Story 8.3): sell the moped owned."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "sell_moped"},
    }
    body.update(overrides)
    return body


def take_gift_moped_body(playthrough_id: str, month: Any = 1, **overrides: Any) -> dict[str, Any]:
    """A `take_gift_moped` request (Story 8.4): take the gift moped offered this month."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "take_gift_moped"},
    }
    body.update(overrides)
    return body


def borrow_car_body(
    playthrough_id: str, borrow: Any = True, month: Any = 1, **overrides: Any
) -> dict[str, Any]:
    """A `borrow_car` request (Story 8.5): borrow the parents' car from next month, or stop."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "borrow_car", "borrow": borrow},
    }
    body.update(overrides)
    return body


def give_car_licence(sql: SqlRunner, playthrough_id: str, month: int) -> None:
    """Stores the car licence as got in `month` in `belongings`' section (Story 8.5), for a
    test that needs it before month 37's draw could give it."""
    sql(
        "UPDATE playthroughs SET state = jsonb_set(state, '{belongings,car_licence_month}', "
        "to_jsonb(CAST(:month AS int))) WHERE id = :id",
        month=month,
        id=uuid.UUID(playthrough_id),
    )


def add_arrived(sql: SqlRunner, playthrough_id: str, message_id: str, month: int) -> None:
    """Appends `message_id` to the messages that arrived, in `month`, as the selection step
    stores it, for a test that needs a drawn message the draw may not bring (Story 8.4)."""
    sql(
        "UPDATE playthroughs SET state = jsonb_set(state, '{messages,arrived}', "
        "(state #> '{messages,arrived}') || jsonb_build_array(jsonb_build_object("
        "'source', 'library', 'id', CAST(:message AS text), 'version', 1, "
        "'month', CAST(:month AS int), 'params', '{}'::jsonb))) WHERE id = :id",
        message=message_id,
        month=month,
        id=uuid.UUID(playthrough_id),
    )


def set_savings(sql: SqlRunner, playthrough_id: str, amount: int) -> None:
    """Puts `amount` on the savings account under the pengegave's cause, for a test that
    needs money a played life may not have (Story 8.3)."""
    sql(
        "UPDATE playthroughs SET state = jsonb_set(state, '{ledger,savings}', "
        "jsonb_build_object('amount', CAST(:amount AS int), 'parts', "
        "jsonb_build_object('system:pengegave', CAST(:amount AS int)))) WHERE id = :id",
        amount=amount,
        id=uuid.UUID(playthrough_id),
    )


def bsu_withdraw_body(playthrough_id: str, month: Any = 1, **overrides: Any) -> dict[str, Any]:
    """A `bsu_withdraw` request (Story 3.2): the whole BSU out."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": {"type": "bsu_withdraw"},
    }
    body.update(overrides)
    return body


def plan_body(
    playthrough_id: str, action: dict[str, Any], month: Any = 1, **overrides: Any
) -> dict[str, Any]:
    """A month-plan request (Story 6.1): `place_activity`, `remove_activity` or
    `repeat_plan`, with its `plan_version` in `action`."""
    body: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": playthrough_id,
        "month": month,
        "action": action,
    }
    body.update(overrides)
    return body
