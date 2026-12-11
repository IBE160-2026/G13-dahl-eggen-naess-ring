"""The replay check (FR-12, AD-6, AD-7): a seeded run to month 60 replays identically.

A life is played through the engine from the start to the end of month 60 on the play
library, choosing the first possible option at every step: the first look, the first gift
option the view shows, each drawn event's first option the view doesn't lock, and each
crisis step's first option (Story 7.7). Every
action is kept as the action log stores it (`model_dump(mode="json")`). The log is then
validated back through the one action union in JSON mode and replayed from the same start
state and seed, and the state after every action must equal the first run's.

AD-7 lets the replay check load a play library; replays run on logs made by the same
build (AD-6).
"""

import json
import uuid
from typing import Any

from pydantic import BaseModel, TypeAdapter

from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import ContentSet
from app.shared.engine.kernel import Kernel
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.selection import SelectionSection
from app.shared.engine.state import LAST_MONTH, GameCore, new_state, section
from app.shared.engine.view import view

SEED = 20_261_206
PLAYTHROUGH = uuid.UUID("00000000-0000-4000-8000-000000002606")


def _start_state(kernel: Kernel, content: ContentSet) -> BaseModel:
    library = content.candidate_libraries[-1]
    return new_state(
        kernel,
        playthrough_id=PLAYTHROUGH,
        config_version=library.manifest.config,
        library_version=library.name,
    )


def _next_action(kernel: Kernel, content: ContentSet, state: BaseModel) -> dict[str, Any]:
    """The first possible action for the state, as the action log stores it."""
    core = section(state, GameCore)
    shown: Any = view(state, content, kernel, nickname="Replay", start_versions=None)
    if shown.pending == "setup_avatar":
        return {"type": "avatar_choice", "look": shown.avatar.looks[0].id}
    if shown.pending == "setup_gift":
        return {"type": "gift_choice", "option": shown.gift.options[0].option}
    if shown.pending == "event":
        option = next(o.option for o in shown.event.options if not o.locked)
        return {"type": "event_choice", "option": option}
    if shown.pending == "crisis_step":
        # Story 7.7: the crisis step's first option offered, so the replay meets its draws
        # (family's answer) and its effects.
        return {"type": "crisis_choice", "option": shown.crisis.step.options[0].id}
    return {"type": "continue", "plan_version": core.plan_version}


def _play(kernel: Kernel, content: ContentSet) -> tuple[list[dict[str, Any]], list[BaseModel]]:
    """A whole life: the action log and the state after each action."""
    adapter: TypeAdapter[Any] = TypeAdapter(kernel.action_type)
    library = content.candidate_libraries[-1]
    log: list[dict[str, Any]] = [
        {"type": "start", "life_goal": "save_big", "library_version": library.name}
    ]
    state = apply(
        _start_state(kernel, content), adapter.validate_python(log[0]), content, SEED, kernel
    )
    states = [state]
    while section(state, GameCore).status == "active":
        action = adapter.validate_python(_next_action(kernel, content, state))
        log.append(action.model_dump(mode="json"))
        state = apply(state, action, content, SEED, kernel)
        states.append(state)
    return log, states


def test_a_seeded_60_month_run_replays_identically() -> None:
    kernel = build_kernel()
    content = load_content(CONTENT_ROOT, kernel.effect_table)
    log, states = _play(kernel, content)

    last = states[-1]
    core = section(last, GameCore)
    assert (core.status, core.current_month) == ("completed", LAST_MONTH)
    closed = [month.month for month in section(last, LedgerSection).closed]
    assert closed == list(range(1, LAST_MONTH + 1))
    selections = [section(state, SelectionSection) for state in states]
    drawn = {selection.event.id for selection in selections if selection.event is not None}
    assert drawn, "the run drew no event"

    # The replay: the stored log, read back as JSON through the one action union.
    adapter: TypeAdapter[Any] = TypeAdapter(kernel.action_type)
    state = _start_state(kernel, content)
    for index, stored in enumerate(log):
        action = adapter.validate_json(json.dumps(stored))
        state = apply(state, action, content, SEED, kernel)
        assert state == states[index], f"the replay differs after action {index}: {stored}"
