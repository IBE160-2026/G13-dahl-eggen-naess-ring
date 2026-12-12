"""Boomerang follow-ups in the selection step (FR-46c, FR-46b; Story 5.5), row by row of
the spec's I/O matrix, on the kernel alone and the engine fixtures' pair: E-010 lends
money (its follow-up comes 2-6 months later) and E-011 requires `lent_money`.

The proposers are stand-ins here; the phone's is tested in
`features/phone/tests/test_proposers.py`. Config's active months are January, April, July
and October, so the active game months are 4, 7, 10, ... 58, and 58 is the last.
"""

import uuid
from collections.abc import Sequence
from types import MappingProxyType
from typing import Any

import pytest
from pydantic import BaseModel

from app.shared.engine.choices import record_choice
from app.shared.engine.content_model import EffectParams
from app.shared.engine.context import NO_EFFECTS, EffectTable, KernelContext
from app.shared.engine.draws import Draws, DrawStore, follow_up_delay_key, selection_key, store_key
from app.shared.engine.facts import default_facts
from app.shared.engine.follow_ups import (
    FollowUpCandidate,
    FollowUpsSection,
    ScheduledFollowUp,
    drop_waiting,
    first_active_from,
    last_active_month,
    may_take,
    waiting,
)
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.selection import (
    EVENT_ORDER,
    Candidate,
    SelectionError,
    SelectionSection,
    eligible_events,
    select_month,
)
from app.shared.engine.state import new_state, section, with_section
from app.shared.engine.view import teaser_for
from app.shared.tests.engine_fixtures import (
    FOLLOW_UP_PAIR,
    figures,
    flag_set,
    library,
    regular_event,
    regular_option,
)
from app.shared.tests.engine_fixtures import config as fixture_config

SEED = 515151
KERNEL = KernelBuilder().build()
LIB = library(extra_events=FOLLOW_UP_PAIR)
LENT = frozenset({"lent_money"})
# A second pair for the collision rows: E-012 lends a game, E-013 gets it back.
SECOND_PAIR: dict[str, dict[str, Any]] = {
    "E-012": regular_event(
        "E-012",
        regular_option("Låne bort spillet", flag_set("lent_game", "Emma har spillet ditt.")),
        regular_option("Si nei"),
        boomerang={"pair": "game", "role": "opener", "delay": {"min": 2, "max": 4}},
    ),
    "E-013": regular_event(
        "E-013",
        regular_option("Få det tilbake"),
        regular_option("La henne beholde det"),
        requires_flags=["lent_game"],
        boomerang={"pair": "game", "role": "follow_up"},
    ),
}
BOTH = library(extra_events={**FOLLOW_UP_PAIR, **SECOND_PAIR})
BOTH_SET = frozenset({"lent_money", "lent_game"})


def _ctx(
    flags: frozenset[str] = LENT, lib: Any = LIB, effects: EffectTable = NO_EFFECTS
) -> KernelContext:
    facts = dict(default_facts()) | {"content_flags": flags}
    return KernelContext(
        content=lib,
        config=fixture_config(),
        facts=MappingProxyType(facts),
        draws=Draws(SEED),
        effects=effects,
    )


def _state(*items: ScheduledFollowUp, draws: dict[str, int] | None = None) -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, FollowUpsSection(items=list(items)))
    return with_section(state, DrawStore(values=draws or {}))


def _drawn_events(state: BaseModel, ctx: KernelContext, month: int) -> list[Candidate]:
    """Every regular event, as `life`'s proposer proposes them."""
    return [Candidate(id=event.id, version=event.version) for event in ctx.content.regular_events]


def _proposing(*candidates: FollowUpCandidate) -> Any:
    def propose(state: BaseModel, ctx: KernelContext, month: int) -> Sequence[FollowUpCandidate]:
        return candidates

    return propose


def _select(
    state: Any,
    month: int,
    *candidates: FollowUpCandidate,
    flags: frozenset[str] = LENT,
    lib: Any = LIB,
) -> Any:
    return select_month(
        state, _ctx(flags, lib), month, [_drawn_events], [], [_proposing(*candidates)]
    )


def _opened(opened: int = 4) -> FollowUpCandidate:
    return FollowUpCandidate(id="E-011", version=1, opener="E-010", opened=opened)


def _waiting(
    due: int, id: str = "E-011", opener: str = "E-010", opened: int = 4
) -> ScheduledFollowUp:
    return ScheduledFollowUp(id=id, version=1, opener=opener, opened=opened, due=due)


def _items(state: Any) -> list[ScheduledFollowUp]:
    return section(state, FollowUpsSection).items


def _event(state: Any) -> str | None:
    stored = section(state, SelectionSection).event
    return stored.id if stored is not None else None


DELAY_4 = {store_key(4, follow_up_delay_key("E-011")): 4}


# --- the months -------------------------------------------------------------------------


def test_the_months_a_follow_up_may_take() -> None:
    shown = figures()
    assert last_active_month(shown) == 58
    assert (first_active_from(shown, 8), first_active_from(shown, 58)) == (10, 58)
    assert first_active_from(shown, 59) is None
    assert [m for m in range(50, 61) if may_take(shown, m)] == [52, 55, 58, 59, 60]


def test_follow_ups_come_before_the_drawn_event() -> None:
    # The crisis (Story 7.7) comes first, then the card warning (Story 7.6), then
    # `follow_up`.
    assert EVENT_ORDER == ("crisis", "card_warning", "follow_up", "event")


# --- Opened -----------------------------------------------------------------------------


def test_an_opened_follow_up_waits_and_arrives_in_the_first_active_month_at_or_after_due() -> None:
    """Opener picked in month 4, delay drawn 4: month 5 stores it waiting, due 8; month 7
    is before it is due; month 10, the first active month at or after 8, gets it."""
    state = _select(_state(draws=DELAY_4), 5, _opened())
    assert _items(state) == [_waiting(8)]
    assert _event(state) is None  # month 5 is quiet
    state = _select(state, 7, _opened())
    assert _event(state) not in (None, "E-011")
    assert _items(state) == [_waiting(8)]
    state = _select(state, 10, _opened())
    assert _event(state) == "E-011"
    assert _items(state) == [_waiting(8).model_copy(update={"status": "arrived", "month": 10})]
    assert waiting(state) == []
    # A month a follow-up took gets no drawn event.
    assert store_key(10, selection_key("event")) not in section(state, DrawStore).values


def test_the_delay_is_drawn_once_at_the_openers_month_whatever_month_schedules_it() -> None:
    early = _select(_state(), 5, _opened())
    late = _select(_state(), 9, _opened())
    key = store_key(4, follow_up_delay_key("E-011"))
    delay = section(early, DrawStore).values[key]
    # The store holds the delay in months, from the opener's range 2-6.
    assert 2 <= delay <= 6
    assert section(late, DrawStore).values[key] == delay
    assert _items(early) == _items(late) == [_waiting(4 + delay)]


def test_a_follow_up_already_scheduled_isnt_scheduled_again() -> None:
    state = _select(_state(draws=DELAY_4), 5, _opened())
    state = _select(state, 6, _opened())
    assert _items(state) == [_waiting(8)]


def test_a_candidate_the_library_doesnt_pair_is_not_scheduled() -> None:
    wrong_version = FollowUpCandidate(id="E-011", version=2, opener="E-010", opened=4)
    wrong_opener = FollowUpCandidate(id="E-011", version=1, opener="E-001", opened=4)
    not_a_follow_up = FollowUpCandidate(id="E-001", version=1, opener="E-010", opened=4)
    state = _select(_state(), 5, wrong_version, wrong_opener, not_a_follow_up)
    assert _items(state) == []
    assert section(state, DrawStore).values == {}


# --- Flag cleared, Out of range ---------------------------------------------------------


def test_a_cleared_flag_drops_it_and_the_month_gets_a_drawn_event() -> None:
    state = _select(_state(_waiting(8)), 10, flags=frozenset())
    assert _items(state) == [
        _waiting(8).model_copy(update={"status": "dropped", "month": 10, "reason": "flag_cleared"})
    ]
    assert _event(state) not in (None, "E-011")


def test_a_dropped_follow_up_is_never_scheduled_again() -> None:
    """The proposer keeps proposing it; the flag set again later doesn't bring it back."""
    state = _select(_state(_waiting(8)), 10, _opened(), flags=frozenset())
    state = _select(state, 13, _opened())
    assert _items(state) == [
        _waiting(8).model_copy(update={"status": "dropped", "month": 10, "reason": "flag_cleared"})
    ]
    assert _event(state) != "E-011"


def test_an_age_out_of_range_drops_it_and_never_shows_it() -> None:
    short = {
        **FOLLOW_UP_PAIR,
        "E-011": FOLLOW_UP_PAIR["E-011"] | {"age": {"from": "15y0m", "to": "15y8m"}},
    }
    state = _select(_state(_waiting(8)), 10, lib=library(extra_events=short))
    assert _items(state)[0].status == "dropped" and _items(state)[0].reason == "no_fit"
    assert _event(state) != "E-011"


def test_a_blocking_flag_set_drops_it_as_no_fit() -> None:
    blocked = {
        **FOLLOW_UP_PAIR,
        "E-011": FOLLOW_UP_PAIR["E-011"] | {"blocks_flags": ["phone_cracked"]},
    }
    flags = frozenset({"lent_money", "phone_cracked"})
    state = _select(_state(_waiting(8)), 10, flags=flags, lib=library(extra_events=blocked))
    assert (_items(state)[0].status, _items(state)[0].reason) == ("dropped", "no_fit")


def test_a_due_follow_up_waits_through_a_quiet_month() -> None:
    state = _select(_state(_waiting(8)), 9)
    assert _items(state) == [_waiting(8)]
    assert _event(state) is None


# --- Two due, None left -----------------------------------------------------------------


def test_two_due_by_58_the_earlier_due_takes_58_and_the_other_makes_59_active() -> None:
    game = _waiting(56, id="E-013", opener="E-012", opened=52)
    money = _waiting(57, opened=51)
    state = _select(_state(money, game), 58, flags=BOTH_SET, lib=BOTH)
    assert _event(state) == "E-013"
    assert [(i.id, i.status, i.month) for i in _items(state)] == [
        ("E-011", "waiting", None),
        ("E-013", "arrived", 58),
    ]
    state = _select(state, 59, flags=BOTH_SET, lib=BOTH)
    assert _event(state) == "E-011"
    assert [(i.id, i.status, i.month) for i in _items(state)] == [
        ("E-011", "arrived", 59),
        ("E-013", "arrived", 58),
    ]


def test_one_waiting_behind_the_months_follow_up_isnt_checked_until_its_own_month() -> None:
    """Behind the one that takes 58, a follow-up with its flag cleared stays waiting; it
    is checked (and dropped) only in 59, the month it may take."""
    game = _waiting(56, id="E-013", opener="E-012", opened=52)
    money = _waiting(57, opened=51)
    state = _select(_state(money, game), 58, flags=frozenset({"lent_game"}), lib=BOTH)
    assert _event(state) == "E-013"
    assert [(i.id, i.status) for i in _items(state)] == [("E-011", "waiting"), ("E-013", "arrived")]


def test_month_60_takes_one_and_drops_the_rest_as_no_month() -> None:
    """Both due 59 (59 took a third one): the same due month goes by the opener's month,
    then the id."""
    game = _waiting(59, id="E-013", opener="E-012", opened=55)
    money = _waiting(59, opened=54)
    state = _select(_state(game, money), 60, flags=BOTH_SET, lib=BOTH)
    assert _event(state) == "E-011"
    assert [(i.id, i.status, i.month, i.reason) for i in _items(state)] == [
        ("E-013", "dropped", 60, "no_month"),
        ("E-011", "arrived", 60, None),
    ]


def test_month_60_taken_by_another_kind_drops_as_take_follow_up_checks() -> None:
    """Story 7.6: the card warning took month 60. The due ones are checked in
    `take_follow_up`'s order until the first that fits: E-013 (its flag cleared) gets its
    reason, E-011 fits and loses the month (`no_month`), and E-099 after it is never
    checked (`no_month`, though it isn't in the library)."""
    game = _waiting(58, id="E-013", opener="E-012", opened=55)
    money = _waiting(59, opened=54)
    later = _waiting(60, id="E-099", opener="E-098", opened=56)
    state = drop_waiting(_state(later, game, money), _ctx(LENT, BOTH), 60)
    assert [(i.id, i.status, i.month, i.reason) for i in _items(state)] == [
        ("E-099", "dropped", 60, "no_month"),
        ("E-013", "dropped", 60, "flag_cleared"),
        ("E-011", "dropped", 60, "no_month"),
    ]
    # Before month 60 nothing changes: they are pushed out.
    before = _state(later, game, money)
    assert drop_waiting(before, _ctx(LENT, BOTH), 59) is before


def _crisis_proposer(state: BaseModel, ctx: KernelContext, month: int) -> list[Candidate]:
    """A stand-in for `credit`'s crisis proposer (Story 7.7): always one crisis event."""
    return [Candidate(id="E-130", version=1)]


def _select_crisis(state: Any, month: int) -> Any:
    return select_month(state, _ctx(), month, [_drawn_events], [], [], [], [_crisis_proposer])


def test_a_crisis_month_pushes_a_due_follow_up_out_and_stores_no_event() -> None:
    """Story 7.7: the crisis takes the month first; the due follow-up waits, as for the
    card warning, and arrives in the next active month."""
    state = _select_crisis(_state(_waiting(7)), 7)
    stored = section(state, SelectionSection)
    assert stored.crisis is not None and stored.crisis.id == "E-130"
    assert stored.event is None
    assert [(i.id, i.status, i.due) for i in _items(state)] == [("E-011", "waiting", 7)]
    assert _event(_select(state, 10)) == "E-011"


def test_a_crisis_in_month_60_drops_the_waiting_follow_ups_as_no_month() -> None:
    state = _select_crisis(_state(_waiting(59, opened=54)), 60)
    assert section(state, SelectionSection).crisis is not None
    assert [(i.id, i.status, i.month, i.reason) for i in _items(state)] == [
        ("E-011", "dropped", 60, "no_month"),
    ]


def test_a_month_after_58_with_nothing_waiting_stays_quiet() -> None:
    state = _select(_state(), 59)
    assert _event(state) is None
    assert store_key(59, selection_key("event")) not in section(state, DrawStore).values


# --- Not drawn, Late opener -------------------------------------------------------------


def _drawable(month: int, flags: frozenset[str] = LENT) -> list[str]:
    ctx = _ctx(flags)
    state = _state()
    return [c.id for c in eligible_events(state, ctx, month, _drawn_events(state, ctx, month))]


def test_a_follow_up_is_never_in_the_drawn_pool() -> None:
    assert "E-011" not in _drawable(10)
    assert "E-011" not in _drawable(10, frozenset())


def test_an_opener_is_drawable_only_while_its_longest_delay_lands_by_58() -> None:
    # E-010's longest delay is 6: 52 + 6 = 58 lands, 55 + 6 = 61 doesn't.
    assert "E-010" in _drawable(52)
    assert "E-010" not in _drawable(55)
    assert "E-010" not in _drawable(58)


# --- Which flag was cleared (#378) ------------------------------------------------------


class _Money(EffectParams):
    amount: int


class _Flag(EffectParams):
    flag: str
    text: str

    def flags_set(self) -> frozenset[str]:
        return frozenset({self.flag})


def _effects_kernel() -> Kernel:
    """The fixtures' pair's effect kinds, typed by stand-in handlers (the real ones are
    `life`'s): only `flag_set` sets a flag."""
    builder = KernelBuilder()
    builder.add_slice("stub")
    for kind, params in (("money", _Money), ("flag_set", _Flag), ("flag_clear", _Flag)):
        builder.add_effect_handler(kind, params, lambda *_: True, lambda state, *_: state)
    return builder.build()


EFFECTS = _effects_kernel().effects
# E-011 requires a second flag E-010 never sets.
TWO_FLAGS = library(
    extra_events={
        **FOLLOW_UP_PAIR,
        "E-011": FOLLOW_UP_PAIR["E-011"] | {"requires_flags": ["lent_money", "asked_back"]},
    }
)


def _chose(state: Any, option: int = 0, month: int = 4) -> Any:
    """The state with E-010 chosen with `option` in `month` (option 0 sets `lent_money`)."""
    state, _ = record_choice(
        state, month=month, event_id="E-010", event_version=1, option=option, stress=0, social=0
    )
    return state


def _select_with(state: Any, month: int, flags: frozenset[str], lib: Any) -> Any:
    ctx = _ctx(flags, lib, EFFECTS)
    return select_month(state, ctx, month, [_drawn_events], [], [_proposing()])


def test_a_required_flag_the_opener_never_set_drops_it_as_no_fit() -> None:
    """E-010 set `lent_money`, which is still set; `asked_back` was never set, so the
    follow-up doesn't fit, but no flag was cleared."""
    state = _select_with(_chose(_state(_waiting(8))), 10, LENT, TWO_FLAGS)
    assert (_items(state)[0].status, _items(state)[0].reason) == ("dropped", "no_fit")


def test_the_openers_flag_cleared_drops_it_as_flag_cleared_with_two_flags() -> None:
    state = _select_with(_chose(_state(_waiting(8))), 10, frozenset(), TWO_FLAGS)
    assert (_items(state)[0].status, _items(state)[0].reason) == ("dropped", "flag_cleared")


def test_with_no_record_for_the_opener_any_required_flag_not_set_is_flag_cleared() -> None:
    state = _select_with(_state(_waiting(8)), 10, LENT, TWO_FLAGS)
    assert (_items(state)[0].status, _items(state)[0].reason) == ("dropped", "flag_cleared")


def test_both_flags_set_it_arrives() -> None:
    flags = frozenset({"lent_money", "asked_back"})
    state = _select_with(_chose(_state(_waiting(8))), 10, flags, TWO_FLAGS)
    assert _event(state) == "E-011"


def test_drop_waiting_in_60_tells_no_fit_from_flag_cleared() -> None:
    state = _chose(_state(_waiting(58)))
    dropped = drop_waiting(state, _ctx(LENT, TWO_FLAGS, EFFECTS), 60)
    assert [(i.status, i.reason) for i in _items(dropped)] == [("dropped", "no_fit")]


def _teaser_kind(state: Any, flags: frozenset[str], month: int = 56) -> str | None:
    facts = MappingProxyType(dict(default_facts()) | {"content_flags": flags})
    teaser = teaser_for(
        LIB, fixture_config(), month, "save_big", state, facts=facts, effects=EFFECTS
    )
    return teaser.kind if teaser is not None else None


def test_the_boomerang_hint_shows_while_the_openers_flag_is_set() -> None:
    assert _teaser_kind(_chose(_state(_waiting(57))), LENT) == "boomerang"


def test_no_boomerang_hint_once_the_openers_flag_is_cleared() -> None:
    """#378: the follow-up will be dropped `flag_cleared`, so nothing is coming back: the
    ending's teaser shows in 56, and nothing in 54."""
    state = _chose(_state(_waiting(57)))
    assert _teaser_kind(state, frozenset()) == "ending"
    assert _teaser_kind(state, frozenset(), month=54) is None


def test_the_hint_shows_while_one_waiting_follow_up_still_can_come_back() -> None:
    other = _waiting(57, id="E-013", opener="E-012")
    state = _chose(_state(_waiting(57), other))
    facts = MappingProxyType(dict(default_facts()) | {"content_flags": frozenset({"lent_game"})})
    teaser = teaser_for(BOTH, fixture_config(), 56, "save_big", state, facts=facts, effects=EFFECTS)
    # E-011's flag is cleared; E-013 has no record for its opener and its flag is set.
    assert teaser is not None and teaser.kind == "boomerang"


def test_a_follow_up_proposer_giving_another_candidate_raises() -> None:
    """#378: a `follow_up` proposer that gives something else than a `FollowUpCandidate`
    is a bug, so the step raises instead of losing the follow-up without a word."""

    def wrong(state: BaseModel, ctx: KernelContext, month: int) -> list[Candidate]:
        return [Candidate(id="E-011", version=1)]

    with pytest.raises(SelectionError, match="gave a StoredItem, not a follow-up"):
        select_month(_state(), _ctx(), 10, [_drawn_events], [], [wrong])
