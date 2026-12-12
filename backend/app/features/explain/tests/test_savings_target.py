"""The savings target and «Aktiviteter i år» (Story 9.5, FR-57, FR-55), row by row of the
spec's I/O matrix, on a stub kernel. A stub slice owns the facts the target reads (the life
goal, the setup, the held flags and the year's activity spend) in its own section, and an
action that takes an option the way `take_option` and `buy_moped` do (a choice record of
kind `option`, and its held flag), so the pipeline runs `explain`'s after-action hook and
checks that it writes only `explain`'s section. A slice's tests never import another slice
(AD-21); the real kernel is `backend/tests/test_savings_target.py`."""

import uuid
from typing import Any, Literal

import pytest
from pydantic import BaseModel, ConfigDict

from app.features.explain import contrib
from app.features.explain.engine.activity_spend import build_activity_spend
from app.features.explain.engine.savings_target import (
    ExplainSection,
    PinSavingsTargetAction,
    SavingsTargetView,
    after_savings_action,
    apply_pin_savings_target,
    build_savings_target,
    catalogue,
    percent_text,
    progress_tenths,
    propose_savings_target_messages,
)
from app.features.explain.engine.view import ExplainPart
from app.shared.engine.actions import ActionModel, StartAction
from app.shared.engine.choices import ChoicesSection, record_choice
from app.shared.engine.content_model import ContentSet, LibraryVersion, OptionCondition
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws
from app.shared.engine.facts import merged_facts
from app.shared.engine.format import NBSP
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.results import ResultsSection
from app.shared.engine.selection import (
    ArrivedMessage,
    MessageCandidate,
    MessagesSection,
    select_messages,
)
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import (
    config,
    library,
    open_option,
    savings_target_messages,
)

PCT = f"{NBSP}%"


def kr(amount: int) -> str:
    sign = "−" if amount < 0 else ""
    return f"{sign}{abs(amount):,}{NBSP}kr".replace(",", NBSP)


# --- the stub slice ----------------------------------------------------------------------------


class FakeSection(BaseModel):
    """What the stub slice's facts read."""

    model_config = ConfigDict(frozen=True)

    life_goal: str = "save_big"
    gift_done: bool = True
    held: tuple[str, ...] = ()
    spend: tuple[tuple[str, int], ...] = ()
    last_year: int | None = None


class FakeTakeAction(ActionModel):
    """Take `option` as `take_option` and `buy_moped` do: a choice record and its flag."""

    type: Literal["fake_take"]
    option: str
    flag: str


def _take[S: BaseModel](state: S, action: FakeTakeAction, ctx: KernelContext) -> S:
    month = section(state, GameCore).current_month
    state, _ = record_choice(
        state,
        month=month,
        event_id=action.option,
        event_version=1,
        option=0,
        stress=0,
        social=0,
        kind="option",
    )
    fake = section(state, FakeSection)
    return with_section(state, fake.model_copy(update={"held": (*fake.held, action.flag)}))


def _flag(name: str) -> Any:
    return lambda state: name in section(state, FakeSection).held


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("fake")
    builder.add_state_section("fake", FakeSection, 90)
    builder.add_fact("life_goal", 10, lambda state: section(state, FakeSection).life_goal)
    builder.add_fact("avatar_done", 11, lambda state: True)
    builder.add_fact("gift_done", 12, lambda state: section(state, FakeSection).gift_done)
    for order, flag in enumerate(("has_moped_licence", "has_car_licence", "owns_moped"), 13):
        builder.add_fact(flag, order, _flag(flag))
    builder.add_fact(
        "activity_spend_this_year", 20, lambda state: section(state, FakeSection).spend
    )
    builder.add_fact(
        "activity_spend_last_year", 21, lambda state: section(state, FakeSection).last_year
    )
    builder.add_action(FakeTakeAction, _take, starts_next_month=False)
    builder.add_slice("explain")
    contrib.contribute(builder)
    return builder.build()


KERNEL = _kernel()
OPTIONS = {
    "moped_licence": open_option(
        "moped_licence", held_flag="has_moped_licence", name="Mopedlappen"
    ),
    "moped": open_option("moped", "one_at_a_time", held_flag="owns_moped", name="Egen moped"),
    "car_licence": open_option("car_licence", held_flag="has_car_licence", name="Billappen"),
    "experience": open_option("experience", name="Den store opplevelsen"),
}


def _library() -> LibraryVersion:
    lib = library(options=OPTIONS)
    return lib.model_copy(update={"messages": {**lib.messages, **savings_target_messages()}})


CONTENT = ContentSet(configs={"v1": config()}, libraries={"v1": _library()})
LIBRARY = CONTENT.libraries["v1"]
CONFIG = CONTENT.configs["v1"]


def _started(goal: str = "save_big") -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    start = StartAction(type="start", life_goal=goal, library_version="v1")  # type: ignore[arg-type]
    state = apply(state, start, CONTENT, 7, KERNEL)
    return with_section(state, FakeSection(life_goal=goal))


def _at(state: Any, month: int) -> Any:
    core = section(state, GameCore)
    return with_section(state, core.model_copy(update={"current_month": month}))


def _money(state: Any, current: int, savings: int) -> Any:
    book = section(state, LedgerSection)
    update = {"current": Balance(amount=current), "savings": Balance(amount=savings)}
    return with_section(state, book.model_copy(update=update))


def _ctx(state: Any) -> KernelContext:
    return KernelContext(
        content=LIBRARY,
        config=CONFIG,
        facts=merged_facts(state, KERNEL),
        draws=Draws(seed=7),
        effects=KERNEL.effects,
    )


def _pin(state: Any, target: str) -> Any:
    action = PinSavingsTargetAction(type="pin_savings_target", target=target)  # type: ignore[arg-type]
    return apply(state, action, CONTENT, 7, KERNEL)


def _refused(state: Any, target: str) -> str:
    action = PinSavingsTargetAction(type="pin_savings_target", target=target)  # type: ignore[arg-type]
    with pytest.raises(ActionRefused) as refused:
        apply_pin_savings_target(state, action, _ctx(state))
    return refused.value.code


def _take(state: Any, option: str, flag: str) -> Any:
    action = FakeTakeAction(type="fake_take", option=option, flag=flag)
    return apply(state, action, CONTENT, 7, KERNEL)


def _explain(state: Any) -> ExplainPart:
    shown = view(state, CONTENT, KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    part = shown.explain  # type: ignore[attr-defined]
    assert isinstance(part, ExplainPart)
    return part


def _panel(state: Any) -> SavingsTargetView:
    panel = _explain(state).savings_target
    assert panel is not None
    return panel


def _proposed(state: Any) -> list[MessageCandidate]:
    month = section(state, GameCore).current_month
    return propose_savings_target_messages(state, _ctx(state), month)


def _arrive(state: Any, candidates: list[MessageCandidate]) -> Any:
    """The candidates arrived in the open month, as the selection step stores them."""
    month = section(state, GameCore).current_month
    stored = section(state, MessagesSection)
    arrived = [
        ArrivedMessage(id=c.id, version=c.version, month=month, params=c.params) for c in candidates
    ]
    return with_section(state, stored.model_copy(update={"arrived": [*stored.arrived, *arrived]}))


# --- the catalogue -----------------------------------------------------------------------------


def test_the_targets_are_the_goals_priced_rows_with_the_moped_as_two() -> None:
    state = _started()
    keys = list(catalogue(LIBRARY, CONFIG, merged_facts(state, KERNEL)))
    assert keys == ["moped_licence", "moped_used", "moped_new", "car_licence"]
    goal_3 = list(catalogue(LIBRARY, CONFIG, merged_facts(_started("experience"), KERNEL)))
    assert goal_3 == [*keys, "experience"]
    targets = catalogue(LIBRARY, CONFIG, merged_facts(state, KERNEL))
    assert [(t.name, t.price) for t in targets.values()] == [
        ("Mopedlappen", 12000),
        ("Brukt moped", 11645),
        ("Ny moped", 29000),
        ("Billappen", 32500),
    ]


@pytest.mark.parametrize("goal", ["save_big", "debt_free"])
def test_goal_1_or_2_never_sees_the_experience_in_the_sheet(goal: str) -> None:
    """AC 2: the sheet's list for goal 1 or 2 has no experience."""
    choices = [choice.key for choice in _panel(_at(_started(goal), 20)).choices]
    assert "experience" not in choices
    assert choices == ["moped_licence", "moped_used", "moped_new", "car_licence"]


# --- pinning (matrix rows 1, goal 1, setup) ----------------------------------------------------


def test_pinning_an_unopened_target_sets_it_and_moves_nothing() -> None:
    """Pin unopened: month 20, `car_licence`."""
    before = _money(_at(_started(), 20), 500, 1000)
    after = _pin(before, "car_licence")
    assert section(after, ExplainSection).savings_target == "car_licence"
    for model in (LedgerSection, ChoicesSection, ResultsSection):
        assert section(after, model) == section(before, model)
    panel = _panel(after)
    assert panel.heading == "Sparemål: Billappen"
    assert panel.target == "car_licence"
    assert panel.status_text == "Kan kjøpes fra januar 2029."
    rows = [(row.label, row.amount_text) for row in panel.rows]
    assert rows == [
        ("Pris", kr(32500)),
        ("Brukskonto og sparekonto", kr(1500)),
        ("Mangler", kr(31000)),
    ]
    assert panel.percent_text == f"4,6{PCT}"
    assert [c.key for c in panel.choices if c.pinned] == ["car_licence"]


def test_with_none_pinned_the_panel_has_the_line_and_the_sheet() -> None:
    panel = _panel(_at(_started(), 20))
    assert panel.heading == "Sparemål"
    assert panel.target is None and panel.tenths is None and panel.rows == []
    assert panel.empty == "Velg noe du vil spare til, så ser du hvor langt du har kommet."
    assert panel.sheet_intro.startswith("Sparemålet viser")
    assert not panel.locked
    licence = next(c for c in panel.choices if c.key == "moped_licence")
    assert (licence.status, licence.status_text) == ("open", "Kan kjøpes nå.")
    assert licence.price_text == kr(12000)


def test_with_nothing_left_to_pick_the_panel_says_so() -> None:
    """Every target taken: no choice left, so the card doesn't ask for a pick."""
    held = ("has_moped_licence", "owns_moped", "has_car_licence")
    panel = _panel(with_section(_at(_started(), 40), FakeSection(held=held)))
    assert panel.target is None and panel.choices == []
    assert panel.empty == "Det er ikke noe mer å spare til nå."


def test_an_open_target_with_an_unmet_condition_shows_the_conditions_line() -> None:
    """The moped needs the moped licence: open, but its line says what is missing, as the
    bank's row does, and «Kan kjøpes nå.» once the licence is held."""
    needs = OptionCondition(flag="has_moped_licence", missing="Du trenger mopedlappen først.")
    moped = LIBRARY.options["moped"].model_copy(update={"requires": [needs]})
    lib = LIBRARY.model_copy(update={"options": {**LIBRARY.options, "moped": moped}})
    state = _pin(_at(_started(), 20), "moped_used")
    panel = build_savings_target(state, state, lib, CONFIG, merged_facts(state, KERNEL))
    assert panel is not None
    assert panel.status_text == "Du trenger mopedlappen først."
    used = next(c for c in panel.choices if c.key == "moped_used")
    assert (used.status, used.status_text) == ("open", "Du trenger mopedlappen først.")
    licensed = with_section(state, FakeSection(held=("has_moped_licence",)))
    panel = build_savings_target(licensed, licensed, lib, CONFIG, merged_facts(licensed, KERNEL))
    assert panel is not None and panel.status_text == "Kan kjøpes nå."


def test_goal_1_cant_pin_the_experience() -> None:
    assert _refused(_at(_started(), 50), "experience") == "invalid_option"


def test_a_life_that_is_over_locks_the_pin() -> None:
    state = _started()
    core = section(state, GameCore)
    assert _panel(with_section(state, core.model_copy(update={"status": "ended"}))).locked


def test_pinning_during_the_setup_is_the_wrong_step() -> None:
    state = with_section(_started(), FakeSection(gift_done=False))
    assert _refused(state, "car_licence") == "wrong_step"
    assert _panel(state).locked


def test_a_taken_or_closed_target_cant_be_pinned() -> None:
    taken = _take(_at(_started(), 20), "moped_licence", "has_moped_licence")
    assert _refused(taken, "moped_licence") == "invalid_option"
    closed = _at(_started("experience"), 57)
    assert _refused(closed, "experience") == "invalid_option"
    assert "experience" not in [c.key for c in _panel(closed).choices]


# --- progress (example 25, negative, the cap, after the plan) ----------------------------------


def test_worked_example_25_shows_79_8_percent() -> None:
    state = _money(_pin(_at(_started(), 35), "car_licence"), 2364, 23556)
    panel = _panel(state)
    assert panel.tenths == 798
    assert panel.percent_text == f"79,8{PCT}"
    assert progress_tenths(25920, 32500) == 798


def test_a_negative_sum_shows_0_percent_and_sends_nothing() -> None:
    state = _money(_pin(_at(_started(), 20), "car_licence"), -3000, 1000)
    panel = _panel(state)
    assert (panel.tenths, panel.percent_text) == (0, f"0{PCT}")
    assert ("Brukskonto og sparekonto", kr(-2000)) in [(r.label, r.amount_text) for r in panel.rows]
    assert _proposed(state) == []


def test_the_percentage_never_reads_100_before_the_price_is_reached() -> None:
    assert progress_tenths(32499, 32500) == 999
    assert percent_text(999) == f"99,9{PCT}"
    assert progress_tenths(32500, 32500) == 1000
    assert percent_text(1000) == f"100{PCT}"


def _debt(state: Any, card: int, family_loan: int) -> Any:
    book = section(state, LedgerSection)
    update = {"card": Balance(amount=card), "family_loan": Balance(amount=family_loan)}
    return with_section(state, book.model_copy(update=update))


def test_the_experience_counts_money_after_debt() -> None:
    """Rule 13 (FR-48): 65 000 kr on the accounts covers the experience's 60 000 kr, but
    7 000 kr of debt leaves 58 000 kr: below 100 %, «Mangler» as the bank's row has it, and
    no 100 % message."""
    pinned = _pin(_at(_started("experience"), 50), "experience")
    state = _debt(_money(pinned, 50000, 15000), card=3000, family_loan=4000)
    available = 65000 - 7000
    panel = _panel(state)
    assert (panel.tenths, panel.percent_text) == (967, f"96,7{PCT}")
    rows = [(row.label, row.amount_text) for row in panel.rows]
    assert rows == [
        ("Pris", kr(60000)),
        ("Brukskonto og sparekonto minus gjeld", kr(available)),
        ("Mangler", kr(60000 - available)),
    ]
    (proposed,) = _proposed(state)
    assert proposed.rank == 75
    # With more debt than money the row shows the minus, and the progress is 0 %.
    deep = _debt(_money(pinned, 1000, 0), card=3000, family_loan=0)
    panel = _panel(deep)
    assert (panel.tenths, panel.percent_text) == (0, f"0{PCT}")
    assert ("Brukskonto og sparekonto minus gjeld", kr(-2000)) in [
        (row.label, row.amount_text) for row in panel.rows
    ]
    assert _proposed(deep) == []


def test_the_other_targets_count_the_accounts_and_ignore_debt() -> None:
    """The licences and the moped count the current account plus savings (FR-45)."""
    pinned = _pin(_at(_started(), 20), "moped_licence")
    state = _debt(_money(pinned, 9000, 3000), card=3000, family_loan=4000)
    panel = _panel(state)
    assert (panel.tenths, panel.percent_text) == (1000, f"100{PCT}")
    rows = [(row.label, row.amount_text) for row in panel.rows]
    assert rows == [("Pris", kr(12000)), ("Brukskonto og sparekonto", kr(12000))]
    (proposed,) = _proposed(state)
    assert proposed.rank == 100


def test_before_continuing_progress_is_after_the_planned_activities() -> None:
    """AC 1: worked example 25's 919 kr of activities: 79,8 % before, 76,9 % after."""
    before = _money(_pin(_at(_started(), 35), "car_licence"), 2364, 23556)
    after = _money(before, 1445, 23556)
    facts = merged_facts(before, KERNEL)
    panel = build_savings_target(before, after, LIBRARY, CONFIG, facts)
    assert panel is not None
    assert (panel.tenths, panel.percent_text) == (769, f"76,9{PCT}")
    assert panel.after_plan == "Etter planlagte aktiviteter"
    assert panel.before_plan == f"Før planen: 79,8{PCT}."
    rows = [(row.label, row.amount_text) for row in panel.rows]
    assert ("Planlagte aktiviteter", f"−919{NBSP}kr") in rows
    assert ("Brukskonto og sparekonto", kr(25001)) in rows
    same = build_savings_target(before, before, LIBRARY, CONFIG, facts)
    assert same is not None and same.after_plan is None and same.before_plan is None


# --- the bank messages (climb back, several passed, re-pin) ------------------------------------


def test_climbing_back_from_below_0_sends_25_percent_once() -> None:
    state = _money(_pin(_at(_started(), 20), "car_licence"), -500, 0)
    assert _proposed(state) == []
    state = _money(state, 8125, 0)
    (proposed,) = _proposed(state)
    assert proposed.id == "M-170"
    assert proposed.params == {"key": "car_licence", "target": "Billappen", "amount": kr(32500)}
    assert (proposed.category, proposed.group, proposed.rank) == ("bank", "savings_target", 25)
    state = _arrive(state, [proposed])
    assert _proposed(_money(state, 9000, 0)) == []


def test_just_under_a_threshold_sends_nothing() -> None:
    state = _money(_pin(_at(_started(), 20), "car_licence"), 8124, 0)
    assert _proposed(state) == []


def test_several_thresholds_passed_send_only_the_highest() -> None:
    state = _money(_pin(_at(_started(), 20), "car_licence"), 26000, 0)
    assert [c.id for c in _proposed(state)] == ["M-172"]


def test_re_pinning_the_same_target_never_resends() -> None:
    state = _money(_pin(_at(_started(), 20), "moped_licence"), 6000, 0)
    (half,) = _proposed(state)
    assert half.id == "M-171"
    state = _arrive(state, [half])
    state = _pin(state, "car_licence")
    assert _proposed(state) == []
    state = _pin(state, "moped_licence")
    assert _proposed(state) == []
    # Another target's thresholds are its own: the car licence still gets its 25 % later.
    car = _money(_pin(state, "car_licence"), 8125, 0)
    assert [c.id for c in _proposed(car)] == ["M-170"]


def test_a_threshold_carried_in_an_older_document_counts_as_sent() -> None:
    """The proposer's messages are never carried now (#473), but a document from before
    the flag may hold one; it still counts as sent."""
    state = _money(_pin(_at(_started(), 20), "car_licence"), 8125, 0)
    (quarter,) = _proposed(state)
    assert quarter.carry is False
    older = quarter.model_copy(update={"carry": True})
    stored = section(state, MessagesSection)
    state = with_section(state, stored.model_copy(update={"carried": [older]}))
    assert _proposed(state) == []


# --- no room in the month (#473) ---------------------------------------------------------------

# Cap 1: one bank message fills the month.
CAPPED = config(messages_per_month=1, invitations_per_month=1, info_messages_per_month=0)


def _filler(state: Any, ctx: KernelContext, month: int) -> list[MessageCandidate]:
    """Another bank message, proposed first, that takes the month's one slot."""
    return [MessageCandidate(id="M-003", version=1, category="bank", drawn=False)]


def _selected(state: Any, *, full: bool) -> Any:
    """The open month's selection step with cap 1, the filler first when `full`."""
    month = section(state, GameCore).current_month
    ctx = KernelContext(
        content=LIBRARY,
        config=CAPPED,
        facts=merged_facts(state, KERNEL),
        draws=Draws(seed=7),
        effects=KERNEL.effects,
    )
    proposers = [_filler] if full else []
    return select_messages(state, ctx, month, [*proposers, propose_savings_target_messages])


def _arrived_in(state: Any, month: int) -> list[tuple[str, str | None]]:
    stored = section(state, MessagesSection)
    return [(m.id, m.params.get("key")) for m in stored.arrived if m.month == month]


def test_a_threshold_with_no_room_is_dropped_and_proposed_again_next_month() -> None:
    """Cap 1 and a bank message fill month 20; the car licence passes 50 %: nothing is
    carried, and month 21 proposes its 50 % again, which arrives."""
    state = _money(_pin(_at(_started(), 20), "car_licence"), 16250, 0)
    state = _selected(state, full=True)
    assert _arrived_in(state, 20) == [("M-003", None)]
    assert section(state, MessagesSection).carried == []
    state = _selected(_at(state, 21), full=False)
    assert _arrived_in(state, 21) == [("M-171", "car_licence")]


def test_a_replaced_target_is_never_named_next_month() -> None:
    """Cap 1 and a bank message fill month 20 while the car licence passes 50 %; the player
    pins the moped licence before month 21: month 21 names only the moped licence, with its
    own threshold."""
    state = _money(_pin(_at(_started(), 20), "car_licence"), 16250, 0)
    state = _selected(state, full=True)
    assert section(state, MessagesSection).carried == []
    state = _pin(_at(state, 21), "moped_licence")
    (own,) = _proposed(state)
    state = _selected(state, full=False)
    assert _arrived_in(state, 21) == [(own.id, "moped_licence")]


# --- cleared (taken, gift, closed) -------------------------------------------------------------


def test_taking_the_target_clears_it_with_a_note_and_only_explain_changes() -> None:
    """Taken, and AC 3: the hook runs after the slice action; the pipeline checks it
    wrote only `explain`'s section."""
    pinned = _money(_pin(_at(_started(), 37), "car_licence"), 40000, 0)
    taken = _take(pinned, "car_licence", "has_car_licence")
    stored = section(taken, ExplainSection)
    assert stored.savings_target is None
    assert stored.cleared is not None and stored.cleared.reason == "taken"
    panel = _panel(taken)
    assert panel.target is None
    assert panel.cleared == "Du har Billappen nå, så sparemålet er fjernet."
    assert _proposed(taken) == []
    # The note stays until the player pins again.
    assert _panel(_at(taken, 38)).cleared == panel.cleared
    assert _panel(_pin(taken, "moped_licence")).cleared is None


def test_the_hook_changes_nothing_while_the_target_stays() -> None:
    pinned = _pin(_at(_started(), 20), "car_licence")
    after = _take(pinned, "moped_licence", "has_moped_licence")
    assert section(after, ExplainSection) == section(pinned, ExplainSection)


def test_a_gift_with_no_action_reads_as_cleared() -> None:
    """Gift: the car licence given at month 37 by a month step, which no hook sees."""
    pinned = _pin(_at(_started(), 30), "car_licence")
    given = with_section(_at(pinned, 37), FakeSection(held=("has_car_licence",)))
    assert section(given, ExplainSection).savings_target == "car_licence"
    panel = _panel(given)
    assert panel.target is None
    assert panel.cleared == "Du har Billappen nå, så sparemålet er fjernet."
    assert _proposed(_money(given, 40000, 0)) == []


def test_a_closed_target_reads_as_cleared_with_its_own_note() -> None:
    """Closed: the experience after month 56."""
    pinned = _pin(_at(_started("experience"), 50), "experience")
    closed = _money(_at(pinned, 57), 90000, 0)
    panel = _panel(closed)
    assert panel.target is None
    assert (
        panel.cleared == "Den store opplevelsen kan ikke kjøpes lenger, så sparemålet er fjernet."
    )
    assert _proposed(closed) == []


def test_the_hook_stores_a_closed_target_after_any_action() -> None:
    """Closed: after its last month, the next slice action's hook stores the clear."""
    pinned = _pin(_at(_started("experience"), 50), "experience")
    closed = _at(pinned, 57)
    action = FakeTakeAction(type="fake_take", option="moped_licence", flag="has_moped_licence")
    stored = section(after_savings_action(closed, action, _ctx(closed)), ExplainSection)
    assert stored.savings_target is None
    assert stored.cleared is not None
    assert (stored.cleared.target, stored.cleared.reason) == ("experience", "closed")


def test_buying_a_moped_clears_its_target_and_a_sale_brings_nothing_back() -> None:
    pinned = _pin(_at(_started(), 20), "moped_used")
    bought = _take(pinned, "moped", "owns_moped")
    assert section(bought, ExplainSection).savings_target is None
    assert _panel(bought).cleared == "Du har Egen moped nå, så sparemålet er fjernet."
    sold = with_section(bought, section(bought, FakeSection).model_copy(update={"held": ()}))
    assert _panel(sold).target is None
    # Not taken any more, so it can be pinned again.
    assert section(_pin(sold, "moped_used"), ExplainSection).savings_target == "moped_used"


# --- «Aktiviteter i år» ------------------------------------------------------------------------


def test_activity_spend_lists_the_kinds_in_list_order_with_the_years_sum() -> None:
    """Worked example 25: 750 kr of concerts and 169 kr with friends applied in November."""
    facts = {"activity_spend_this_year": (("concerts", 750), ("friends", 169))}
    shown = build_activity_spend(LIBRARY, facts)
    assert [(row.name, row.amount_text) for row in shown.rows] == [
        ("Venner", kr(169)),
        ("Konserter og arrangementer", kr(750)),
    ]
    assert (shown.total, shown.total_text, shown.total_label) == (919, kr(919), "Sum i år")
    assert shown.empty is None


def test_activity_spend_is_empty_with_no_paid_activity() -> None:
    shown = build_activity_spend(LIBRARY, {"activity_spend_this_year": ()})
    assert shown.rows == [] and shown.total is None and shown.total_text is None
    assert shown.empty == "Du har ikke betalt for noen aktiviteter i år ennå."


def test_last_years_line_is_carried_in_january_and_null_otherwise() -> None:
    facts = {"activity_spend_this_year": (), "activity_spend_last_year": 919}
    shown = build_activity_spend(LIBRARY, facts)
    assert shown.last_year == f"I fjor brukte du {kr(919)} på aktiviteter."
    assert shown.last_year_total == 919
    for last_year in (None, 0):
        facts = {"activity_spend_this_year": (), "activity_spend_last_year": last_year}
        shown = build_activity_spend(LIBRARY, facts)
        assert (shown.last_year, shown.last_year_total) == (None, None)


def test_the_view_reads_the_activity_spend_fact() -> None:
    state = _started()
    state = with_section(state, FakeSection(spend=(("friends", 169),)))
    shown = _explain(state).activity_spend
    assert [(row.kind, row.amount) for row in shown.rows] == [("friends", 169)]
    assert (shown.last_year, shown.last_year_total) == (None, None)


def test_the_view_carries_last_years_line_from_the_fact() -> None:
    state = with_section(_started(), FakeSection(last_year=919))
    shown = _explain(state).activity_spend
    assert shown.last_year == f"I fjor brukte du {kr(919)} på aktiviteter."
    assert shown.last_year_total == 919
