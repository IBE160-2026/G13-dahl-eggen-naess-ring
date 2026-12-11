"""The room through the whole kernel (FR-34, AD-16, AD-21; Story 8.1): a choice in a real
`life` event changes a content flag, and the `belongings` slice's `room` part shows it in
the same view, as the spec's I/O matrix rows «Choice cracks phone» and «Choice with no
room flag» say. The slice's own tests stub the facts; these run `build_kernel()`.

The fixtures' E-008 option 0 sets `phone_cracked`; option 1 only costs money.
"""

import uuid
from typing import Any

from app.registry import build_kernel
from app.shared.engine.actions import StartAction
from app.shared.engine.content_model import ContentSet
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel
from app.shared.engine.pipeline import apply
from app.shared.engine.results import ResultsSection
from app.shared.engine.state import new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import (
    REGULAR_EVENTS,
    config,
    content_set,
    library,
    with_event,
)

SEED = 12345
GAMING_PC = 6


def _past_gift(kernel: Kernel) -> Any:
    """Started, a look picked and a gift of 30 000 spent on the gaming PC."""
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 30000}))
    content = content_set()
    for action in (
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        {"type": "avatar_choice", "look": "look-2"},
        {"type": "gift_choice", "option": GAMING_PC},
    ):
        if isinstance(action, dict):
            model = next(a.model for a in kernel.actions if a.type == action["type"])
            action = model.model_validate(action)
        state = apply(state, action, content, SEED, kernel)
    return state


def _choose(kernel: Kernel, state: Any, option: int) -> Any:
    model = next(a.model for a in kernel.actions if a.type == "event_choice")
    action = model.model_validate({"type": "event_choice", "option": option})
    return apply(with_event(state, "E-008"), action, content_set(), SEED, kernel)


def _view(kernel: Kernel, state: Any) -> Any:
    return view(state, content_set(), kernel, nickname="Ola", start_versions=None)


def test_a_choice_that_cracks_the_phone_shows_the_crack_and_says_so_in_the_same_view() -> None:
    kernel = build_kernel()
    state = _choose(kernel, _past_gift(kernel), 0)
    assert merged_facts(state, kernel)["content_flags"] == frozenset({"phone_cracked"})
    shown = _view(kernel, state)
    room = shown.room
    assert [(layer.layer, layer.state) for layer in room.layers] == [
        ("moped", "none"),
        ("licence", "none"),
        ("phone", "cracked"),
    ]
    # One room entry per result, in the same order; the gift's result changed nothing.
    assert [r.result_id for r in room.results] == [r.id for r in shown.results] == ["1-1", "1-2"]
    gift, event = room.results
    assert [o.text for o in gift.outcomes] == ["Rommet er likt."]
    assert [o.text for o in event.outcomes] == ["Mobilen er sprukket nå."]
    assert event.alt.startswith("Mobilen er sprukket nå. ")
    assert event.alt.endswith("Mobilen er sprukket.")
    # The kernel's own outcome list keeps the flag's text and no room line.
    assert [o.text for o in shown.results[-1].outcomes] == ["Skjermen sprakk."]


def test_a_money_only_choice_leaves_the_room_as_before() -> None:
    kernel = build_kernel()
    state = _choose(kernel, _past_gift(kernel), 1)
    room = _view(kernel, state).room
    assert [layer.state for layer in room.layers] == ["none", "none", "whole"]
    assert [o.text for o in room.results[-1].outcomes] == ["Rommet er likt."]
    assert room.results[-1].alt == room.alt


# --- before and after (Story 8.6) -------------------------------------------------------------

# A second phone event (E-012, E-008's options under another id), so one month can hold two
# phone choices: an event chosen this month is never the month's open event again.
SECOND_PHONE = {"E-012": {**REGULAR_EVENTS["E-008"], "id": "E-012"}}
TWO_PHONES = ContentSet(
    configs={"v1": config()}, libraries={"v1": library(extra_events=SECOND_PHONE)}
)


def _choose_both(kernel: Kernel, first: int, second: int) -> Any:
    """Past the gift, E-008's option `first`, then E-012's option `second`, in month 1."""
    model = next(a.model for a in kernel.actions if a.type == "event_choice")
    state = _past_gift(kernel)
    for event_id, option in (("E-008", first), ("E-012", second)):
        action = model.model_validate({"type": "event_choice", "option": option})
        state = apply(with_event(state, event_id), action, TWO_PHONES, SEED, kernel)
    return state


def _outcomes(kernel: Kernel, state: Any) -> tuple[Any, list[list[str]]]:
    room = view(state, TWO_PHONES, kernel, nickname="Ola", start_versions=None).room
    return room, [[o.text for o in r.outcomes] for r in room.results]


def test_each_result_stores_the_flags_from_before_its_choice() -> None:
    """`life`'s gift and event choices store `flags_before` (the facts merged before the
    action), sorted, so the room can compare (AD-5)."""
    kernel = build_kernel()
    state = _choose_both(kernel, 0, 2)  # crack, then mend: phone_cracked was set before
    entries = section(state, ResultsSection).entries
    assert [entry.flags_before for entry in entries] == [[], [], ["phone_cracked"]]


def test_cracking_an_already_cracked_phone_says_the_room_is_as_before() -> None:
    """Matrix «No-op» through the kernel: the second crack changes no state, and the first
    result still says what it changed."""
    kernel = build_kernel()
    room, outcomes = _outcomes(kernel, _choose_both(kernel, 0, 0))
    assert [layer.state for layer in room.layers] == ["none", "none", "cracked"]
    assert outcomes == [["Rommet er likt."], ["Mobilen er sprukket nå."], ["Rommet er likt."]]


def test_cracking_then_mending_in_a_month_shows_each_results_own_state() -> None:
    """Matrix «Two changes in a month» through the kernel: the crack's «after» is the
    mend's «before», so the crack still says the phone cracked."""
    kernel = build_kernel()
    room, outcomes = _outcomes(kernel, _choose_both(kernel, 0, 2))
    assert [layer.state for layer in room.layers] == ["none", "none", "whole"]
    assert outcomes[1:] == [["Mobilen er sprukket nå."], ["Mobilen er hel nå."]]
