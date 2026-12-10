"""Continue to the next month (FR-49, FR-12, FR-14, FR-46a, FR-46b; Story 2.6), row by row
of the spec's I/O matrix, on the `life` kernel and the engine fixtures' content.

The fixtures' four regular events (E-001, E-004, E-006 and E-007) cover every age, and
config's active months are January, April, July and October, so month 4 (April of the
first year) is the first drawn month; month 1 is the pengegave only. Each event can be
drawn once, so from the fifth active month on every month is quiet.
"""

import uuid
from typing import Any

import pytest

from app.features.life import contrib
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.life.engine.month import choice_guard, propose_drawn_events
from app.features.life.engine.section import LifeSection
from app.shared.engine.actions import ContinueAction, EndEarlyAction, StartAction
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws, DrawStore, pengegave_key, selection_key, store_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import SelectionSection, StoredItem, eligible_events
from app.shared.engine.state import LAST_MONTH, GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import REGULAR_EVENTS, content_set

SEED = 424242


@pytest.fixture
def kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("life")
    contrib.contribute(builder)
    return builder.build()


def _started(kernel: Kernel) -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 30000}))
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    return apply(state, start, content_set(), SEED, kernel)


def _past_gift(kernel: Kernel) -> Any:
    state = _started(kernel)
    for action in (
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = apply(state, action, content_set(), SEED, kernel)
    return state


def _continue(kernel: Kernel, state: Any, plan_version: int | None = None) -> Any:
    version = section(state, GameCore).plan_version if plan_version is None else plan_version
    action = ContinueAction(type="continue", plan_version=version)
    return apply(state, action, content_set(), SEED, kernel)


def _view(kernel: Kernel, state: Any) -> Any:
    return view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))


def _refused(kernel: Kernel, state: Any, action: Any) -> str:
    with pytest.raises(ActionRefused) as refused:
        apply(state, action, content_set(), SEED, kernel)
    return refused.value.code


def _first_possible(kernel: Kernel, state: Any) -> int:
    """The first option the view doesn't lock."""
    event = _view(kernel, state).event
    return next(option.option for option in event.options if not option.locked)


def _play_month(kernel: Kernel, state: Any) -> Any:
    """The month's event answered with its first possible option, if one waits; then continue."""
    if _view(kernel, state).pending == "event":
        action = EventChoiceAction(type="event_choice", option=_first_possible(kernel, state))
        state = apply(state, action, content_set(), SEED, kernel)
    return _continue(kernel, state)


def _to_month(kernel: Kernel, month: int) -> Any:
    state = _past_gift(kernel)
    while section(state, GameCore).current_month < month:
        state = _play_month(kernel, state)
    return state


# --- the matrix -------------------------------------------------------------------------


def test_continue_from_month_1_opens_a_quiet_february(kernel: Kernel) -> None:
    before = _past_gift(kernel)
    state = _continue(kernel, before)
    core = section(state, GameCore)
    assert (core.current_month, core.plan_version, core.status) == (2, 0, "active")
    assert section(state, SelectionSection) == SelectionSection(month=2, event=None)
    assert _view(kernel, state).pending == "none"
    ledger = section(state, LedgerSection)
    assert ledger.month == 2 and ledger.totals == {}
    assert [closed.month for closed in ledger.closed] == [1]
    assert ledger.closed[0].totals == section(before, LedgerSection).totals
    # The balances carry over; the new month starts with no results.
    assert ledger.current == section(before, LedgerSection).current
    assert _view(kernel, state).results == []


def test_continue_into_april_draws_one_eligible_regular_event(kernel: Kernel) -> None:
    state = _to_month(kernel, 3)
    state = _continue(kernel, state)
    selection = section(state, SelectionSection)
    assert selection.month == 4
    assert selection.event is not None
    assert selection.event.source == "library"
    assert selection.event.id in REGULAR_EVENTS
    assert selection.event.version == 1
    # The draw is stored before the player sees it, under the selection key (AD-6).
    stored = section(state, DrawStore).values[store_key(4, selection_key("event"))]
    assert sorted(REGULAR_EVENTS)[stored] == selection.event.id
    assert _view(kernel, state).pending == "event"


def test_a_pre_filled_draw_fixes_the_event(kernel: Kernel) -> None:
    state = _to_month(kernel, 3)
    key = store_key(4, selection_key("event"))
    state = with_section(state, DrawStore(values={**section(state, DrawStore).values, key: 2}))
    state = _continue(kernel, state)
    assert section(state, SelectionSection).event == StoredItem(id="E-006", version=1)


def test_the_same_seed_and_choices_draw_the_same_events(kernel: Kernel) -> None:
    first = _to_month(kernel, 20)
    second = _to_month(kernel, 20)
    assert section(first, ChoicesSection).records == section(second, ChoicesSection).records
    assert section(first, DrawStore) == section(second, DrawStore)


def test_with_every_event_seen_an_active_month_is_quiet(kernel: Kernel) -> None:
    # Five regular events (E-008 since Story 8.1) fill the active months 4 to 16.
    state = _to_month(kernel, 18)
    seen = {record.event_id for record in section(state, ChoicesSection).records}
    assert set(REGULAR_EVENTS) <= seen
    # Month 19 is July of the second year: active, but nothing is left.
    state = _continue(kernel, state)
    assert section(state, SelectionSection) == SelectionSection(month=19, event=None)
    assert _view(kernel, state).pending == "none"


def test_quiet_calendar_months_draw_nothing(kernel: Kernel) -> None:
    state = _past_gift(kernel)
    for month in (2, 3):
        state = _continue(kernel, state)
        assert section(state, SelectionSection) == SelectionSection(month=month, event=None)
    assert section(state, DrawStore).values.keys() == {f"1:{pengegave_key()}"}


def test_continue_with_the_event_unanswered_is_cannot_continue(kernel: Kernel) -> None:
    state = _continue(kernel, _to_month(kernel, 3))
    action = ContinueAction(type="continue", plan_version=0)
    assert _refused(kernel, state, action) == "cannot_continue"


@pytest.mark.parametrize("steps", [0, 1])
def test_continue_during_a_setup_step_is_cannot_continue(kernel: Kernel, steps: int) -> None:
    state = _started(kernel)
    if steps:
        action = AvatarChoiceAction(type="avatar_choice", look="look-1")
        state = apply(state, action, content_set(), SEED, kernel)
    with pytest.raises(ActionRefused) as refused:
        _continue(kernel, state)
    assert refused.value.code == "cannot_continue"
    assert refused.value.reason == ("setup_gift" if steps else "setup_avatar")


def test_a_stale_plan_version_is_plan_changed(kernel: Kernel) -> None:
    state = _past_gift(kernel)
    assert _refused(kernel, state, ContinueAction(type="continue", plan_version=1)) == (
        "plan_changed"
    )


def test_plan_version_is_reset_when_a_month_opens(kernel: Kernel) -> None:
    state = _past_gift(kernel)
    core = section(state, GameCore)
    # A plan action (Story 6.1) would raise it; the next month starts at 0 again.
    state = with_section(state, core.model_copy(update={"plan_version": 3}))
    state = _continue(kernel, state, plan_version=3)
    assert section(state, GameCore).plan_version == 0


def test_month_60_completes_the_life_and_keeps_month_60(kernel: Kernel) -> None:
    state = _to_month(kernel, LAST_MONTH)
    assert _view(kernel, state).hub.continue_label == "Se hvordan det gikk"
    state = _continue(kernel, state)
    core = section(state, GameCore)
    assert (core.status, core.current_month) == ("completed", LAST_MONTH)
    assert [closed.month for closed in section(state, LedgerSection).closed] == list(
        range(1, LAST_MONTH + 1)
    )
    for action in (
        ContinueAction(type="continue", plan_version=0),
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        EventChoiceAction(type="event_choice", option=0),
    ):
        assert _refused(kernel, state, action) == "game_ended"
    shown = _view(kernel, state)
    assert shown.status == "completed"
    assert shown.calendar.month == LAST_MONTH
    assert shown.hub.continue_label is None
    assert shown.hub.completed == "Livet er ferdig."


# --- end early (Story 4.6) --------------------------------------------------------------

END_EARLY = EndEarlyAction(type="end_early")


def test_end_early_past_setup_sets_the_life_ended_and_keeps_its_month(kernel: Kernel) -> None:
    before = _to_month(kernel, 3)
    state = apply(before, END_EARLY, content_set(), SEED, kernel)
    core = section(state, GameCore)
    assert (core.status, core.current_month) == ("ended", 3)
    # Nothing but the status changes.
    assert state.model_dump(exclude={"core"}) == before.model_dump(exclude={"core"})
    shown = _view(kernel, state)
    assert (shown.status, shown.hub, shown.pending) == ("ended", None, "none")
    # An ended life shows the start texts again (FR-9).
    assert shown.start is not None and shown.start.library_version == "v1"


@pytest.mark.parametrize("steps", [0, 1])
def test_end_early_during_setup_is_the_wrong_step(kernel: Kernel, steps: int) -> None:
    state = _started(kernel)
    if steps:
        action = AvatarChoiceAction(type="avatar_choice", look="look-1")
        state = apply(state, action, content_set(), SEED, kernel)
    assert _refused(kernel, state, END_EARLY) == "wrong_step"


def test_end_early_on_an_ended_or_completed_life_is_game_ended(kernel: Kernel) -> None:
    ended = apply(_past_gift(kernel), END_EARLY, content_set(), SEED, kernel)
    core = section(ended, GameCore)
    completed = with_section(ended, core.model_copy(update={"status": "completed"}))
    for state in (ended, completed):
        assert _refused(kernel, state, END_EARLY) == "game_ended"


# --- the hub's texts --------------------------------------------------------------------


def test_the_hub_names_the_month_and_the_next_one(kernel: Kernel) -> None:
    shown = _view(kernel, _past_gift(kernel))
    assert shown.hub.model_dump() == {
        "heading": "Hjem, januar",
        "scene": {"alt": "Selfie: Ola", "marker": "Ola"},
        "summary": "Første valg.",
        "continue_label": "Fortsett til februar",
        "completed": None,
        "chips": [],
        "month_summary": [],
    }
    assert shown.calendar.next_month_name == "Februar"
    assert shown.no_effect_actions == []


def test_a_month_that_held_an_event_says_something_happened(kernel: Kernel) -> None:
    drawn = _continue(kernel, _to_month(kernel, 3))
    assert section(drawn, SelectionSection).event is not None
    # #273: while the event waits, nothing has happened yet: the quiet sentence.
    assert _view(kernel, drawn).pending == "event"
    assert _view(kernel, drawn).hub.summary == "Rolig måned."
    option = EventChoiceAction(type="event_choice", option=_first_possible(kernel, drawn))
    chosen = apply(drawn, option, content_set(), SEED, kernel)
    assert _view(kernel, chosen).hub.summary == "Noe skjedde."
    # The next month is quiet again: the quiet sentence.
    assert _view(kernel, _continue(kernel, chosen)).hub.summary == "Rolig måned."


def test_a_quiet_month_says_it_was_quiet(kernel: Kernel) -> None:
    quiet = _continue(kernel, _past_gift(kernel))
    assert section(quiet, SelectionSection) == SelectionSection(month=2, event=None)
    assert _view(kernel, quiet).hub.summary == "Rolig måned."
    # An event stored for another month doesn't count for this one.
    stale = with_section(quiet, SelectionSection(month=1, event=StoredItem(id="E-004", version=1)))
    assert _view(kernel, stale).hub.summary == "Rolig måned."


def test_month_1_says_the_gift_was_the_first_choice(kernel: Kernel) -> None:
    # #257: month 1 never draws an event, so its sentence names the pengegave instead.
    january = _past_gift(kernel)
    assert section(january, SelectionSection).event is None
    assert _view(kernel, january).hub.summary == "Første valg."
    assert _view(kernel, _continue(kernel, january)).hub.summary == "Rolig måned."


def test_month_60_says_continuing_ends_this_life_and_month_59_is_quiet(kernel: Kernel) -> None:
    month_59 = _to_month(kernel, LAST_MONTH - 1)
    assert section(month_59, SelectionSection).event is None
    assert _view(kernel, month_59).hub.summary == "Rolig måned."
    month_60 = _continue(kernel, month_59)
    assert _view(kernel, month_60).hub.summary == "Siste måned."
    # A month-60 event (stored by hand) doesn't change it: the last sentence wins.
    drawn = with_section(
        month_60, SelectionSection(month=60, event=StoredItem(id="E-004", version=1))
    )
    assert _view(kernel, drawn).hub.summary == "Siste måned."
    # A completed life keeps the quiet sentence beside the completed text.
    completed = _view(kernel, _continue(kernel, month_60)).hub
    assert (completed.summary, completed.completed) == ("Rolig måned.", "Livet er ferdig.")


def test_the_hub_in_december_continues_to_january(kernel: Kernel) -> None:
    shown = _view(kernel, _to_month(kernel, 12))
    assert shown.calendar.heading == "Desember · 15 år · 2026"
    assert shown.hub.heading == "Hjem, desember"
    assert shown.hub.continue_label == "Fortsett til januar"


# --- life's registrations -------------------------------------------------------------


def _ctx(kernel: Kernel, state: Any) -> KernelContext:
    content = content_set()
    return KernelContext(
        content=content.libraries["v1"],
        config=content.configs["v1"],
        facts=merged_facts(state, kernel),
        draws=Draws(SEED),
        effects=kernel.effects,
    )


def test_the_proposer_proposes_every_regular_event_and_never_the_gift(kernel: Kernel) -> None:
    state = _past_gift(kernel)
    candidates = propose_drawn_events(state, _ctx(kernel, state), 4)
    assert candidates == [StoredItem(id=id, version=1) for id in sorted(REGULAR_EVENTS)]


def test_the_guard_names_the_pending_step_and_lets_a_finished_month_go(kernel: Kernel) -> None:
    assert choice_guard(_started(kernel), _ctx(kernel, _started(kernel))) == "setup_avatar"
    done = _past_gift(kernel)
    assert choice_guard(done, _ctx(kernel, done)) is None
    drawn = _continue(kernel, _to_month(kernel, 3))
    assert choice_guard(drawn, _ctx(kernel, drawn)) == "event"


# --- content flags (Story 2.6, option a: the `content_flags` fact) ----------------------


def _flag_ctx(kernel: Kernel, state: Any) -> KernelContext:
    """The context with E-007 requiring and E-001 blocking the content flag `lent_money`."""
    content = content_set()
    library = content.libraries["v1"]
    events = dict(library.events)
    events["E-007"] = events["E-007"].model_copy(update={"requires_flags": ["lent_money"]})
    events["E-001"] = events["E-001"].model_copy(update={"blocks_flags": ["lent_money"]})
    return KernelContext(
        content=library.model_copy(update={"events": events}),
        config=content.configs["v1"],
        facts=merged_facts(state, kernel),
        draws=Draws(SEED),
        effects=kernel.effects,
    )


def _with_flags(state: Any, *flags: str) -> Any:
    return with_section(
        state, section(state, LifeSection).model_copy(update={"flags": list(flags)})
    )


def _eligible_ids(kernel: Kernel, state: Any) -> list[str]:
    ctx = _flag_ctx(kernel, state)
    return [c.id for c in eligible_events(state, ctx, 4, propose_drawn_events(state, ctx, 4))]


def test_life_provides_the_content_flags_that_are_set(kernel: Kernel) -> None:
    state = _past_gift(kernel)
    assert merged_facts(state, kernel)["content_flags"] == frozenset()
    flagged = _with_flags(state, "lent_money")
    assert merged_facts(flagged, kernel)["content_flags"] == frozenset({"lent_money"})


def test_an_event_that_requires_a_content_flag_is_eligible_once_it_is_set(kernel: Kernel) -> None:
    state = _past_gift(kernel)
    assert "E-007" not in _eligible_ids(kernel, state)
    assert "E-007" in _eligible_ids(kernel, _with_flags(state, "lent_money"))


def test_an_event_blocked_by_a_content_flag_is_not_eligible(kernel: Kernel) -> None:
    state = _past_gift(kernel)
    assert "E-001" in _eligible_ids(kernel, state)
    assert "E-001" not in _eligible_ids(kernel, _with_flags(state, "lent_money"))
