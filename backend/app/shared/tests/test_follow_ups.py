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

from pydantic import BaseModel

from app.shared.engine.context import KernelContext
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
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.selection import (
    EVENT_ORDER,
    Candidate,
    SelectionSection,
    eligible_events,
    select_month,
)
from app.shared.engine.state import new_state, section, with_section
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


def _ctx(flags: frozenset[str] = LENT, lib: Any = LIB) -> KernelContext:
    facts = dict(default_facts()) | {"content_flags": flags}
    return KernelContext(
        content=lib,
        config=fixture_config(),
        facts=MappingProxyType(facts),
        draws=Draws(SEED),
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
