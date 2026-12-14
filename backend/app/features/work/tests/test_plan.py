"""The month plan (Story 6.1, FR-45, FR-52, FR-53, rule 12, NFR-7, #123): the free evenings,
placing, removing and repeating activities with `plan_version`, the paying check, the
`plan` view part and the recap's row, row by row of the spec's I/O
matrix, on a test kernel.

The test kernel is `work` and a stub slice with the setup, the life goal and next month's
spending level as facts (AD-16). Month 20 is August at 16 (upper secondary school), month
31 is July at 17 (no school), month 36 is December at 17y11m and month 37 January at 18.
Balances are set on the ledger directly; work hours are prepared wage records, which are
what the evenings read.
"""

import uuid
from decimal import Decimal
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict

from app.features.work import contrib
from app.features.work.engine.plan import (
    PlaceActivityAction,
    RemoveActivityAction,
    RepeatPlanAction,
    missing_for,
    month_evenings,
)
from app.features.work.engine.plan_view import PlanPart
from app.features.work.engine.section import (
    MonthPlan,
    NotPlaced,
    PlannedActivity,
    WageRecord,
    WorkSection,
)
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import ContentSet
from app.shared.engine.context import ViewContext
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import RECAP_FACTS, view
from app.shared.engine.wellbeing import WellbeingSection
from app.shared.tests.engine_fixtures import config, content_set, library

SEED = 21
CONFIG = config()
NBSP = " "
MINUS = "−"
CAFE, GYM, SWIM = "A-005", "A-006", "A-004"
WITH_FRIENDS, OUTSIDE, REST = "A-001", "A-002", "A-003"


class Stub(BaseModel):
    """The stub slice's section: the facts other slices provide."""

    model_config = ConfigDict(frozen=True)
    gift_done: bool = True


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("work")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("gift_done", 90, lambda state: section(state, Stub).gift_done)
    builder.add_fact("life_goal", 91, lambda state: "save_big")
    builder.add_fact("next_spending_level", 92, lambda state: "normal")
    return builder.build()


KERNEL = _kernel()


def _started(month: int = 20, current: int = 500, **stub: Any) -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = apply(
        state,
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        content_set(),
        SEED,
        KERNEL,
    )
    return _money(_at(with_section(state, Stub(**stub)), month), current)


def _at(state: Any, month: int) -> Any:
    """The state moved to `month` by hand, with no month run between."""
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(state, book.model_copy(update={"month": month}))


def _balance(amount: int) -> Balance:
    """A prepared balance whose parts sum to it, so the view's copy can pay from it."""
    return Balance(amount=amount, parts={"system:wage": amount} if amount > 0 else {})


def _money(state: Any, current: int, savings: int = 0) -> Any:
    book = section(state, LedgerSection)
    update = {"current": _balance(current), "savings": _balance(savings)}
    return with_section(state, book.model_copy(update=update))


def _work(state: Any) -> WorkSection:
    return section(state, WorkSection)


def _with_work(state: Any, **update: Any) -> Any:
    return with_section(state, _work(state).model_copy(update=update))


def _hours(state: Any, weekly: str) -> Any:
    """The open month's wage record for `weekly` hours a week (the income step's record)."""
    month = section(state, GameCore).current_month
    paid = Decimal(weekly) * 52
    record = WageRecord(month=month, amount=1, paid_twelfths=paid)
    return _with_work(state, wages=(*_work(state).wages, record))


def _version(state: Any) -> int:
    return section(state, GameCore).plan_version


def _apply(state: Any, action: BaseModel, content: ContentSet | None = None) -> Any:
    return apply(state, action, content or content_set(), SEED, KERNEL)


def _place(state: Any, activity: str, slot: int | None = None, version: int | None = None) -> Any:
    action = PlaceActivityAction(
        type="place_activity",
        activity=activity,
        slot=slot,
        plan_version=_version(state) if version is None else version,
    )
    return _apply(state, action)


def _remove(state: Any, slot: int, version: int | None = None) -> Any:
    action = RemoveActivityAction(
        type="remove_activity",
        slot=slot,
        plan_version=_version(state) if version is None else version,
    )
    return _apply(state, action)


def _repeat(state: Any, version: int | None = None) -> Any:
    action = RepeatPlanAction(
        type="repeat_plan", plan_version=_version(state) if version is None else version
    )
    return _apply(state, action)


def _refused(run: Any) -> str:
    with pytest.raises(ActionRefused) as refused:
        run()
    return refused.value.code


def _placed(state: Any) -> list[tuple[int, str, int]]:
    month = section(state, GameCore).current_month
    plan = next((p for p in _work(state).plans if p.month == month), None)
    return [(p.slot, p.activity, p.cost) for p in plan.placed] if plan is not None else []


def _plan(state: Any) -> PlanPart:
    part = view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1")).plan  # type: ignore[attr-defined]
    assert part is not None
    return part


def _activity(part: PlanPart, id: str) -> Any:
    return next(a for a in part.activities if a.id == id)


def _prepared_plan(state: Any, month: int, *placed: tuple[int, str, int]) -> Any:
    plan = MonthPlan(
        month=month,
        placed=tuple(
            PlannedActivity(slot=slot, activity=id, version=1, cost=cost)
            for slot, id, cost in placed
        ),
    )
    return _with_work(state, plans=(*_work(state).plans, plan))


def kr(text: str) -> str:
    """The engine's kroner: a no-break space before «kr» and U+2212 for the minus."""
    return text.replace(" kr", f"{NBSP}kr").replace("-", MINUS)


# --- evenings (rule 12) ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("month", "weekly", "count"),
    [(20, None, 4), (20, "10", 4), (20, "25", 2), (31, None, 4), (31, "25", 4)],
)
def test_the_evenings_come_from_rule_12s_free_time(
    month: int, weekly: str | None, count: int
) -> None:
    state = _started(month)
    if weekly is not None:
        state = _hours(state, weekly)
    assert month_evenings(state, month, CONFIG) == count
    part = _plan(state)
    assert [row.label for row in part.evenings] == [f"Kveld {n}" for n in range(1, count + 1)]
    assert {row.title for row in part.evenings} == {"Tom"}
    assert part.free == count


def test_the_locked_line_names_school_and_work() -> None:
    assert _plan(_started(20)).locked_line == "Skole tar resten av uka"
    assert _plan(_hours(_started(20), "10")).locked_line == "Skole og jobb tar resten av uka"
    assert _plan(_hours(_started(31), "10")).locked_line == "Jobb tar resten av uka"
    assert _plan(_started(31)).locked_line is None


# --- placing -----------------------------------------------------------------------------------


def test_placing_without_a_slot_takes_the_first_free_evening_and_moves_no_money() -> None:
    state = _started(20, current=500)
    before_ledger = section(state, LedgerSection)
    after = _place(state, CAFE)
    assert _placed(after) == [(1, CAFE, 129)]
    assert section(after, LedgerSection) == before_ledger
    assert section(after, ChoicesSection) == section(state, ChoicesSection)
    assert section(after, WellbeingSection) == section(state, WellbeingSection)
    assert _version(after) == 1
    part = _plan(after)
    assert part.title == "Kveldene i august"
    assert part.summary == "4 frie kvelder · 1 planlagt"
    first = part.evenings[0]
    assert (first.label, first.activity, first.title) == ("Kveld 1", CAFE, "Kafé med en venn")
    assert first.meta == kr("-129 kr · Sosialt +4 · Stress -1")
    assert (part.total_label, part.total, part.total_text) == (
        "Aktivitetene koster",
        129,
        kr("129 kr"),
    )
    assert part.free == 3
    assert _activity(part, CAFE).placed


def test_placing_on_a_named_evening() -> None:
    after = _place(_started(), REST, slot=3)
    assert _placed(after) == [(3, REST, 0)]
    assert _plan(after).evenings[2].meta == kr("Gratis · Stress -5")
    # The next one without a slot takes the first free evening.
    assert _placed(_place(after, CAFE)) == [(1, CAFE, 129), (3, REST, 0)]


def test_placing_the_same_activity_twice_is_refused() -> None:
    state = _place(_started(), CAFE)
    assert _refused(lambda: _place(state, CAFE)) == "invalid_option"
    assert _placed(state) == [(1, CAFE, 129)]


def test_with_every_evening_filled_placing_is_refused_and_the_list_says_why() -> None:
    state = _started(20, current=500)
    for id in (WITH_FRIENDS, OUTSIDE, REST, CAFE):
        state = _place(state, id)
    assert _refused(lambda: _place(state, SWIM)) == "invalid_option"
    part = _plan(state)
    assert part.free == 0
    assert _activity(part, SWIM).locked_reason == (
        "Alle de frie kveldene er fylt opp. Fjern en aktivitet først."
    )
    # A placed one isn't locked: it shows its check.
    assert _activity(part, CAFE).locked_reason is None


@pytest.mark.parametrize("slot", [0, 5, -1])
def test_a_slot_outside_the_evenings_is_refused(slot: int) -> None:
    state = _started()
    assert _refused(lambda: _place(state, CAFE, slot=slot)) == "invalid_option"


def test_a_filled_slot_is_refused() -> None:
    state = _place(_started(), CAFE, slot=2)
    assert _refused(lambda: _place(state, REST, slot=2)) == "invalid_option"


def test_an_unknown_activity_is_refused() -> None:
    assert _refused(lambda: _place(_started(), "A-999")) == "invalid_option"


def test_an_activity_past_its_age_is_refused_and_not_listed() -> None:
    # Month 37 is January at 18: the swimming pool's youth ticket ends at 17y11m.
    state = _started(37)
    assert _refused(lambda: _place(state, SWIM)) == "invalid_option"
    assert SWIM not in [a.id for a in _plan(state).activities]
    assert SWIM in [a.id for a in _plan(_started(36)).activities]


def test_an_activity_whose_flags_dont_hold_is_refused() -> None:
    needs_car = {
        **content_set().libraries["v1"].activities[CAFE].model_dump(by_alias=True),
        "requires_flags": ["borrows_car"],
    }
    raws = {
        id: activity.model_dump(by_alias=True)
        for id, activity in content_set().libraries["v1"].activities.items()
    }
    content = ContentSet(
        configs={"v1": CONFIG},
        libraries={"v1": library(activities={**raws, CAFE: needs_car})},
    )
    state = _started()
    with pytest.raises(ActionRefused) as refused:
        _apply(
            state,
            PlaceActivityAction(type="place_activity", activity=CAFE, plan_version=0),
            content,
        )
    assert refused.value.code == "invalid_option"


def test_an_activity_that_cant_be_paid_shows_what_is_missing_and_is_refused() -> None:
    state = _started(20, current=100)
    assert _activity(_plan(state), GYM).locked_reason == kr("Mangler 249 kr")
    assert _refused(lambda: _place(state, GYM)) == "invalid_option"
    assert _placed(state) == []


def test_the_paying_check_counts_the_activities_already_placed() -> None:
    state = _place(_started(20, current=400), GYM)
    month = section(state, GameCore).current_month
    placed = _work(state).plans[0].placed
    assert month == 20
    assert missing_for(state, placed, 129) == 78
    assert _activity(_plan(state), CAFE).locked_reason == kr("Mangler 78 kr")
    assert _refused(lambda: _place(state, CAFE)) == "invalid_option"


def test_the_paying_check_counts_savings_and_skips_one_that_no_longer_fits() -> None:
    state = _money(_started(20), 100, savings=300)
    assert _activity(_plan(state), GYM).locked_reason is None
    # A placed one that no longer fits (the money fell after it was placed) is skipped.
    prepared = _prepared_plan(_started(20, current=200), 20, (1, GYM, 349))
    assert missing_for(prepared, _work(prepared).plans[0].placed, 129) == 0
    assert missing_for(prepared, _work(prepared).plans[0].placed, 201) == 1


def test_a_free_activity_is_placed_at_0_kr() -> None:
    state = _started(20, current=0)
    after = _place(state, WITH_FRIENDS)
    assert _placed(after) == [(1, WITH_FRIENDS, 0)]
    assert _activity(_plan(state), CAFE).locked_reason == kr("Mangler 129 kr")


# --- removing ----------------------------------------------------------------------------------


def test_removing_empties_the_evening_and_moves_no_money() -> None:
    state = _place(_started(20, current=500), CAFE)
    after = _remove(state, 1)
    assert _placed(after) == []
    assert section(after, LedgerSection) == section(state, LedgerSection)
    assert _version(after) == _version(state) + 1 == 2
    assert _plan(after).evenings[0].title == "Tom"


@pytest.mark.parametrize("slot", [2, 0, 5])
def test_removing_an_empty_or_unknown_evening_is_refused(slot: int) -> None:
    state = _place(_started(), CAFE)
    assert _refused(lambda: _remove(state, slot)) == "invalid_option"


# --- plan_version (#123) -----------------------------------------------------------------------


def test_a_stale_plan_version_is_plan_changed_for_every_plan_action() -> None:
    last_month = _prepared_plan(_started(21), 20, (1, CAFE, 129))
    state = _place(last_month, REST)
    assert _version(state) == 1
    stale = 0
    before = state.model_dump()
    assert _refused(lambda: _place(state, OUTSIDE, version=stale)) == "plan_changed"
    assert _refused(lambda: _remove(state, 1, version=stale)) == "plan_changed"
    assert _refused(lambda: _repeat(state, version=stale)) == "plan_changed"
    assert state.model_dump() == before


def test_continue_with_a_stale_plan_version_is_refused_and_the_next_month_starts_at_0() -> None:
    state = _place(_started(20), CAFE)
    stale = ContinueAction(type="continue", plan_version=0)
    assert _refused(lambda: _apply(state, stale)) == "plan_changed"
    after = _apply(state, ContinueAction(type="continue", plan_version=1))
    assert _version(after) == 0
    assert _placed(after) == []
    assert _plan(after).free == 4


# --- repeat («Samme kvelder som i <måned>») -------------------------------------------------


def test_repeat_places_last_months_activities_in_its_evening_order_until_they_run_out() -> None:
    state = _hours(_started(21, current=1000), "25")
    state = _prepared_plan(
        state, 20, (1, REST, 0), (2, WITH_FRIENDS, 0), (3, CAFE, 129), (4, OUTSIDE, 0)
    )
    assert _plan(state).repeat_text == "Samme kvelder som i august"
    after = _repeat(state)
    assert _placed(after) == [(1, REST, 0), (2, WITH_FRIENDS, 0)]
    plan = next(p for p in _work(after).plans if p.month == 21)
    assert plan.not_placed == (
        NotPlaced(activity=CAFE, reason="no_evening"),
        NotPlaced(activity=OUTSIDE, reason="no_evening"),
    )
    part = _plan(after)
    assert [(n.title, n.text) for n in part.not_placed] == [
        ("Kafé med en venn", "Ingen fri kveld igjen."),
        ("Tur eller trening ute", "Ingen fri kveld igjen."),
    ]
    assert part.repeat_text is None
    assert _version(after) == 1
    # The next place or remove clears the list.
    assert next(p for p in _work(_remove(after, 2)).plans if p.month == 21).not_placed == ()


def test_repeat_lists_an_activity_past_its_age_as_not_available() -> None:
    state = _prepared_plan(_started(37, current=1000), 36, (1, SWIM, 40), (2, CAFE, 129))
    after = _repeat(state)
    assert _placed(after) == [(1, CAFE, 129)]
    plan = next(p for p in _work(after).plans if p.month == 37)
    assert plan.not_placed == (NotPlaced(activity=SWIM, reason="not_available"),)
    assert _plan(after).not_placed[0].text == "Kan ikke planlegges nå."


def test_a_repeat_that_placed_nothing_isnt_offered_again_until_the_plan_changes() -> None:
    state = _prepared_plan(_started(37, current=1000), 36, (1, SWIM, 40))
    after = _repeat(state)
    assert _placed(after) == []
    assert [item.activity for item in _plan(after).not_placed] == [SWIM]
    assert _plan(after).repeat_text is None
    assert _refused(lambda: _repeat(after)) == "invalid_option"
    changed = _place(after, REST)
    assert _plan(changed).not_placed == []
    assert _plan(changed).repeat_text is not None


def test_repeat_lists_one_it_cant_pay_with_what_is_missing() -> None:
    state = _prepared_plan(_started(21, current=400), 20, (1, GYM, 349), (2, CAFE, 129))
    after = _repeat(state)
    assert _placed(after) == [(1, GYM, 349)]
    plan = next(p for p in _work(after).plans if p.month == 21)
    assert plan.not_placed == (NotPlaced(activity=CAFE, reason="missing", missing=78),)
    assert _plan(after).not_placed[0].text == kr("Mangler 78 kr.")


def test_repeat_skips_one_already_placed_and_takes_the_free_evenings() -> None:
    state = _prepared_plan(_started(21, current=1000), 20, (1, CAFE, 129), (2, REST, 0))
    state = _place(state, CAFE)
    after = _repeat(state)
    assert _placed(after) == [(1, CAFE, 129), (2, REST, 0)]
    assert next(p for p in _work(after).plans if p.month == 21).not_placed == ()


def test_repeat_with_nothing_left_to_place_or_no_free_evening_is_refused() -> None:
    nothing = _started(21)
    assert _plan(nothing).repeat_text is None
    assert _refused(lambda: _repeat(nothing)) == "invalid_option"
    state = _prepared_plan(_started(21), 20, (1, CAFE, 129))
    done = _place(state, CAFE)
    assert _plan(done).repeat_text is None
    assert _refused(lambda: _repeat(done)) == "invalid_option"
    full = _hours(_prepared_plan(_started(21), 20, (1, REST, 0)), "25")
    full = _place(_place(full, CAFE), OUTSIDE)
    assert _plan(full).repeat_text is None
    assert _refused(lambda: _repeat(full)) == "invalid_option"


def test_the_repeat_text_names_last_month_with_its_year_across_a_new_year() -> None:
    state = _prepared_plan(_started(37), 36, (1, CAFE, 129))
    assert _plan(state).repeat_text == "Samme kvelder som i desember 2028"


# --- turn refusals ---------------------------------------------------------------------------


def test_during_the_setup_every_plan_action_is_wrong_step_and_the_plan_is_locked() -> None:
    state = _prepared_plan(_started(2, gift_done=False), 1, (1, CAFE, 129))
    assert _refused(lambda: _place(state, CAFE)) == "wrong_step"
    assert _refused(lambda: _remove(state, 1)) == "wrong_step"
    assert _refused(lambda: _repeat(state)) == "wrong_step"
    part = _plan(state)
    assert part.locked_reason == "Du kan planlegge kveldene når oppstarten er ferdig."
    assert {a.locked_reason for a in part.activities} == {part.locked_reason}


def test_a_life_that_is_over_is_game_ended_before_the_plan_version() -> None:
    state = _place(_started(), CAFE)
    core = section(state, GameCore)
    ended = with_section(state, core.model_copy(update={"status": "ended"}))
    assert _refused(lambda: _place(ended, REST, version=0)) == "game_ended"
    assert _refused(lambda: _remove(ended, 1)) == "game_ended"
    assert _refused(lambda: _repeat(ended)) == "game_ended"
    assert _plan(ended).locked_reason == "Spillet er avsluttet, så du kan ikke planlegge kveldene."


# --- the recap ----------------------------------------------------------------------


def _recap(state: Any) -> list[tuple[str, str]]:
    vctx = ViewContext(
        state=state,
        content=library(),
        config=CONFIG,
        facts=merged_facts(state, KERNEL),
        nickname="Ola",
        start_content=None,
        start_config=None,
        pending="none",
    )
    return [(row.label, row.text) for row in KERNEL.build_rows(vctx)[RECAP_FACTS]]


def test_the_recap_says_what_is_planned() -> None:
    state = _started(20)
    assert _recap(state) == [("Planlagt", "0 av 4 frie kvelder")]
    assert _recap(_place(state, CAFE)) == [("Planlagt", "1 av 4 frie kvelder")]
    assert _recap(_hours(_started(20), "35")) == [("Planlagt", "0 av 1 fri kveld")]


def test_an_activity_before_its_age_is_refused() -> None:
    """NFR-7 (Story 10.4): an activity that hasn't unlocked yet. The café is given a from-age
    of 18y0m: in month 36 (17y11m) placing it is refused, and in month 37 (18y0m) it is
    placed."""
    from_18 = {
        **content_set().libraries["v1"].activities[CAFE].model_dump(by_alias=True),
        "age": {"from": "18y0m", "to": "19y11m"},
    }
    raws = {
        id: activity.model_dump(by_alias=True)
        for id, activity in content_set().libraries["v1"].activities.items()
    }
    content = ContentSet(
        configs={"v1": CONFIG},
        libraries={"v1": library(activities={**raws, CAFE: from_18})},
    )
    place = PlaceActivityAction(type="place_activity", activity=CAFE, plan_version=0)
    with pytest.raises(ActionRefused) as refused:
        _apply(_started(36), place, content)
    assert refused.value.code == "invalid_option"
    placed = _apply(_started(37), place, content)
    assert [p.activity for p in _work(placed).plans[-1].placed] == [CAFE]
