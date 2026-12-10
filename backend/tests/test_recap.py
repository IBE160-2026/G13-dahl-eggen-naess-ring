"""The recap (FR-16, UX-DR35, Story 4.3) on the real kernel: `year.recap` for each status
and step, and `last_action_at` through the API.

`year.recap` is non-null for an active life whose `pending` isn't a setup step: the same
rule by which the client raises the recap. The client measures the break with the
envelope's `server_time` and the view's `last_action_at`, the row's `last_played_at`.
"""

import uuid
from datetime import datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.registry import build_kernel
from app.shared.engine.actions import StartAction
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.kernel import Kernel
from app.shared.engine.pipeline import apply
from app.shared.engine.selection import SelectionSection, StoredItem
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set
from tests.conftest import SqlRunner
from tests.helpers import avatar_body, continue_body, gift_body, prepare_event, sign_up, start_body

SEED = 424242
ACTIONS = "/api/game/actions"


@pytest.fixture
def kernel() -> Kernel:
    return build_kernel()


def _view(kernel: Kernel, state: Any) -> Any:
    return view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))


def _started(kernel: Kernel) -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 20000}))
    start = StartAction(type="start", life_goal="save_big", library_version="v1")  # type: ignore[arg-type]
    return apply(state, start, content_set(), SEED, kernel)


def _past_gift(kernel: Kernel) -> Any:
    state = _started(kernel)
    for action in (
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        # «Spar alt»: the whole gift moves to savings.
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = apply(state, action, content_set(), SEED, kernel)
    return state


# --- year.recap by status and step -----------------------------------------------------------


def test_no_life_has_no_year_part(kernel: Kernel) -> None:
    shown = _view(kernel, None)
    assert shown.year is None
    assert shown.last_action_at is None


def test_the_setup_steps_have_no_recap(kernel: Kernel) -> None:
    state = _started(kernel)
    assert _view(kernel, state).pending == "setup_avatar"
    assert _view(kernel, state).year.recap is None
    state = apply(
        state, AvatarChoiceAction(type="avatar_choice", look="look-1"), content_set(), SEED, kernel
    )
    assert _view(kernel, state).pending == "setup_gift"
    assert _view(kernel, state).year.recap is None


def test_an_active_hub_has_the_recap_with_the_current_account_and_the_teaser(
    kernel: Kernel,
) -> None:
    state = _past_gift(kernel)
    shown = _view(kernel, state)
    assert shown.pending == "none"
    recap = shown.year.recap
    assert recap.heading == "Hei, Ola"
    assert recap.continue_label == "Videre i januar"
    assert [(row.id, row.label) for row in recap.facts] == [
        ("year.where", "Her"),
        ("year.current", "Bruk"),
        ("phone.messages", "Nye"),
        ("work.plan", "Planlagt"),
    ]
    assert recap.facts[0].text == shown.calendar.heading
    # Story 6.1: nothing is planned in January's four free evenings.
    assert recap.facts[3].text == "0 av 4 frie kvelder"
    # The whole gift went to savings, so the current account is empty.
    assert recap.facts[1].text == "0 kr"
    # January's next unlock, the part-time job, has no price: no «Du har».
    assert recap.teaser.option == "part_time_job"
    assert recap.have is None


def test_a_month_with_an_event_waiting_has_the_recap(kernel: Kernel) -> None:
    state = _past_gift(kernel)
    shown = _view(kernel, state)
    assert shown.pending == "none"
    # A month whose event waits: the recap shows before the event gate.
    month = section(state, GameCore).current_month
    stored = StoredItem(source="library", id="E-001", version=1)
    state = with_section(state, SelectionSection(month=month, event=stored))
    shown = _view(kernel, state)
    assert shown.pending == "event"
    assert shown.year.recap is not None


def test_a_completed_life_has_no_recap(kernel: Kernel) -> None:
    state = _past_gift(kernel)
    core = section(state, GameCore)
    done = core.model_copy(update={"current_month": 60, "status": "completed"})
    state = with_section(state, done)
    assert _view(kernel, state).year.recap is None


# --- last_action_at through the API ----------------------------------------------------------


def _played_at(sql: SqlRunner, playthrough_id: str) -> datetime:
    (row,) = sql(
        "SELECT last_played_at FROM playthroughs WHERE id = :id", id=uuid.UUID(playthrough_id)
    )
    played_at: datetime = row.last_played_at
    return played_at


def _when(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def test_no_row_has_no_last_action(client: TestClient) -> None:
    sign_up(client)
    envelope = client.get("/api/game").json()
    assert envelope["state"]["last_action_at"] is None


def test_last_action_at_is_the_rows_last_played_at(client: TestClient, sql: SqlRunner) -> None:
    sign_up(client)
    version = client.get("/api/game").json()["state"]["start"]["library_version"]
    started = client.post(ACTIONS, json=start_body(version)).json()
    state = started["state"]
    pid = state["playthrough_id"]
    # An action's answer: the time it was applied, which is also its `server_time`.
    assert _when(state["last_action_at"]) == _when(started["server_time"])
    assert _when(state["last_action_at"]) == _played_at(sql, pid)

    looked = client.post(ACTIONS, json=avatar_body(pid)).json()["state"]
    gifted = client.post(ACTIONS, json=gift_body(pid)).json()["state"]
    assert _when(gifted["last_action_at"]) >= _when(looked["last_action_at"])

    # A GET reads it and writes nothing: the same state, however long the break.
    first = client.get("/api/game").json()
    second = client.get("/api/game").json()
    assert first["state"] == second["state"]
    assert _when(first["state"]["last_action_at"]) == _played_at(sql, pid)
    assert first["state"]["state_version"] == gifted["state_version"]
    assert first["state"]["year"]["recap"] is not None


def test_a_long_break_changes_nothing(client: TestClient, sql: SqlRunner) -> None:
    """AC 3: after a break of any length the view is the stored state, nothing ran."""
    sign_up(client)
    version = client.get("/api/game").json()["state"]["start"]["library_version"]
    pid = client.post(ACTIONS, json=start_body(version)).json()["state"]["playthrough_id"]
    client.post(ACTIONS, json=avatar_body(pid))
    client.post(ACTIONS, json=gift_body(pid))
    before = client.get("/api/game").json()["state"]
    # Ninety days away: the row's last action moves back, nothing else changes.
    sql(
        "UPDATE playthroughs SET last_played_at = last_played_at - interval '90 days' "
        "WHERE id = :id",
        id=uuid.UUID(pid),
    )
    after = client.get("/api/game").json()
    gap = _when(after["server_time"]) - _when(after["state"]["last_action_at"])
    assert gap.days >= 90
    assert after["state"]["year"]["recap"] is not None
    # The same game and the same recap: no interest, event or month ran in the break.
    moved = {**before, "last_action_at": after["state"]["last_action_at"]}
    assert after["state"] == moved
    assert _when(after["state"]["last_action_at"]) == _played_at(sql, pid)


def test_a_refusal_carries_the_stored_last_action(client: TestClient, sql: SqlRunner) -> None:
    sign_up(client)
    version = client.get("/api/game").json()["state"]["start"]["library_version"]
    pid = client.post(ACTIONS, json=start_body(version)).json()["state"]["playthrough_id"]
    client.post(ACTIONS, json=avatar_body(pid))
    client.post(ACTIONS, json=gift_body(pid))
    prepare_event(sql, pid, "E-001")
    # A continue while the month's event waits is refused with the current view.
    refused = client.post(ACTIONS, json=continue_body(pid, 1))
    assert refused.status_code == 409, refused.text
    assert _when(refused.json()["state"]["last_action_at"]) == _played_at(sql, pid)
