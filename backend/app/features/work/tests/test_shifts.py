"""One-off shifts (Story 6.7, FR-47, FR-52, NFR-7, rules 1, 3, 8, 10 and 12, worked example
29 a-e): the month step's draw, placing and removing, the cap, the pay at the next income
step (also after a quit), tax and rule 8 in the month paid, free time and the evenings, and
the plan's and the job view's shifts, row by row of the spec's I/O matrix, on a test
kernel.

The test kernel is `work` and a stub slice with the setup, the life goal and next month's
spending level as facts (AD-16). Game year 1 is months 1-12 (age 15), year 3 25-36 (17),
year 4 37-48 (18), year 5 49-60 (19). The shift draws are forced by pre-filling the draw
store (AD-6). At 15 the shifts offered are, by id, `evening_shift` (4 h), `restocking`
(4 h) and `stocktaking` (6.5 h); `campaign_shift` (5 h) joins from 16.
"""

import uuid
from decimal import Decimal
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from app.features.work import contrib
from app.features.work.engine.facts import steady_monthly_wage, tax_this_year
from app.features.work.engine.income import SHIFT_CAUSE
from app.features.work.engine.jobs import QuitJobAction
from app.features.work.engine.plan import RemoveActivityAction, shifts_in
from app.features.work.engine.section import (
    Job,
    MonthPlan,
    PlannedActivity,
    PlannedShift,
    ShiftOffer,
    SummerJob,
    WorkSection,
)
from app.features.work.engine.shifts import (
    PlaceShiftAction,
    ShiftDrawError,
    apply_one_off_shifts,
    fits,
    shift_pay,
)
from app.features.work.engine.tax import year_wages
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.content_model import ContentSet
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws, DrawStore, one_off_shift_key, store_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.engine.wellbeing import evenings, free_time, school_hours
from app.shared.tests.engine_fixtures import config, figures, library

SEED = 23
NBSP = "\u00a0"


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


def _content(**values: Any) -> ContentSet:
    # The employer never offers extra shifts here, so only the one-off shifts are drawn.
    values.setdefault("extra_shift_chance", "0")
    return ContentSet(configs={"v1": config(**values)}, libraries={"v1": library()})


CONTENT = _content()
CONFIG = CONTENT.configs["v1"]


def _at(state: Any, month: int) -> Any:
    """The state moved to `month` by hand, with no month run between."""
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(state, book.model_copy(update={"month": month}))


def _started(month: int, **stub: Any) -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = apply(
        state,
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        CONTENT,
        SEED,
        KERNEL,
    )
    return _at(with_section(state, Stub(**stub)), month)


def _work(state: Any) -> WorkSection:
    return section(state, WorkSection)


def _with_work(state: Any, **update: Any) -> Any:
    return with_section(state, _work(state).model_copy(update=update))


def _job(weekly: str, start: int, option: str = "part_time_job") -> Job:
    return Job(
        option=option,  # type: ignore[arg-type]
        weekly_hours=Decimal(weekly),
        start_month=start,
        choice_seq=0,
    )


def _forced(state: Any, month: int, *indexes: int) -> Any:
    """`month`'s shift draws stored: slot n draws `indexes[n]` among the shifts left."""
    values = {store_key(month, one_off_shift_key(slot)): i for slot, i in enumerate(indexes)}
    store = section(state, DrawStore)
    return with_section(state, DrawStore(values={**store.values, **values}))


def _apply(state: Any, action: BaseModel, content: ContentSet = CONTENT) -> Any:
    return apply(state, action, content, SEED, KERNEL)


def _refused(state: Any, action: BaseModel, content: ContentSet = CONTENT) -> str:
    with pytest.raises(ActionRefused) as refused:
        _apply(state, action, content)
    return refused.value.code


def _continue(state: Any, content: ContentSet = CONTENT) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return _apply(state, action, content)


def _place(state: Any, shift: str, slot: int | None = None) -> PlaceShiftAction:
    return PlaceShiftAction(
        type="place_shift",
        shift=shift,
        slot=slot,
        plan_version=section(state, GameCore).plan_version,
    )


def _remove(state: Any, slot: int) -> RemoveActivityAction:
    return RemoveActivityAction(
        type="remove_activity", slot=slot, plan_version=section(state, GameCore).plan_version
    )


def _view(state: Any, content: ContentSet = CONTENT) -> Any:
    return view(state, content, KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _ctx(content: ContentSet = CONTENT) -> KernelContext:
    return KernelContext(
        content=content.libraries["v1"],
        config=content.configs["v1"],
        facts={},
        draws=Draws(SEED),
    )


def _opened(month: int, weekly: str, start: int, *draws: int, before: int = 1, **job: Any) -> Any:
    """A job held from `start`, moved to `month` − `before` and continued into `month`, with
    the shift draws of `month` forced: the income steps paid the wages from `month` −
    `before` + 1 and the month step drew `month`'s shifts."""
    state = _with_work(_started(month - before), jobs=(_job(weekly, start, **job),))
    state = _forced(state, month, *draws)
    for _ in range(before):
        state = _continue(state)
    return state


def _offered(state: Any) -> list[str]:
    month = section(state, GameCore).current_month
    return [offer.shift for offer in _work(state).shift_offers if offer.month == month]


def _shift_entries(state: Any) -> list[int]:
    return [e.amount for e in section(state, LedgerSection).entries if e.cause == SHIFT_CAUSE]


def _wage(state: Any, month: int) -> Any:
    return next(record for record in _work(state).wages if record.month == month)


# --- the draw -----------------------------------------------------------------------------


def test_two_shifts_are_drawn_in_id_order_among_those_offered_at_the_age() -> None:
    """Month 10 (15): the pool is evening_shift, restocking, stocktaking; slot 0 draws index
    2 (stocktaking), slot 1 index 0 among the two left (evening_shift)."""
    october = _opened(10, "10", 4, 2, 0)
    assert _work(october).shift_offers == (
        ShiftOffer(month=10, shift="evening_shift", hours=Decimal(4)),
        ShiftOffer(month=10, shift="stocktaking", hours=Decimal("6.5")),
    )


def test_campaign_shift_is_offered_only_from_16() -> None:
    """At 15 (month 10) no draw can give campaign_shift; at 16 (month 20) it is first by id."""
    assert "campaign_shift" not in _offered(_opened(10, "10", 4, 0, 0))
    assert _offered(_opened(20, "10", 4, 0, 0)) == ["campaign_shift", "evening_shift"]


def test_no_shifts_without_a_job_in_month_60_or_once_drawn() -> None:
    assert _offered(_continue(_started(9))) == []
    # A job taken in month 9 starts in 10, so month 10 already offers shifts.
    assert _offered(_opened(60, "37.5", 55, 0, 0, option="full_time_job")) == []
    october = _opened(10, "10", 4, 0, 0)
    again = apply_one_off_shifts(october, _ctx(), 10)
    assert _work(again).shift_offers == _work(october).shift_offers


def test_fewer_eligible_than_the_month_takes_and_a_stored_draw_out_of_range() -> None:
    """With one shift a month offered at 15 only one is drawn; a stored index outside the
    pool stops the step."""
    one = _content(one_off_shifts_per_month=1)
    state = _with_work(_started(9), jobs=(_job("10", 4),))
    october = _continue(_forced(state, 10, 1), one)
    assert _offered(october) == ["restocking"]
    with pytest.raises(ShiftDrawError):
        _continue(_forced(state, 10, 3))


# --- worked example 29 --------------------------------------------------------------------


def test_worked_example_29_c_two_4_h_shifts_fit_at_15_and_a_third_is_refused() -> None:
    """Month 10, 10 h: 520 + 12 × 8 = 616 ≤ 624; each pays 4 × 136.41 = 545.64, 546; a
    third shift (the month offering three) would be 664 > 624."""
    three = _content(
        one_off_shifts=[
            {"id": "campaign_shift", "hours": "4", "from_age": 15, "to_age": 19},
            {"id": "evening_shift", "hours": "4", "from_age": 15, "to_age": 19},
            {"id": "restocking", "hours": "4", "from_age": 15, "to_age": 19},
        ],
        one_off_shifts_per_month=3,
    )
    state = _with_work(_started(9), jobs=(_job("10", 4),))
    october = _continue(_forced(state, 10, 0, 0, 0), three)
    october = _apply(october, _place(october, "campaign_shift"), three)
    october = _apply(october, _place(october, "evening_shift"), three)
    (plan,) = _work(october).plans
    assert plan.shifts == (
        PlannedShift(slot=1, shift="campaign_shift", hours=Decimal(4), pay=546),
        PlannedShift(slot=2, shift="evening_shift", hours=Decimal(4), pay=546),
    )
    assert _refused(october, _place(october, "restocking"), three) == "invalid_option"
    november = _continue(october, three)
    # 10 h at 15: 520 × 136.41 / 12 = 5 911.10, so 5 911; the shifts 546 + 546 = 1 092,
    # each rounded on its own (the sum rounded, 1 091.28, would be 1 091).
    assert _wage(november, 11).amount == 5911 + 1092
    assert _shift_entries(november) == [1092]


def test_worked_example_29_d_free_time_and_the_evenings_leave_the_shifts_out() -> None:
    """Month 10 with both 4 h shifts placed: free time 100 − 2 × (30 + 10 − 30) = 80, 4
    evenings as when the month opened, 2 taken by the shifts and 2 left."""
    october = _opened(10, "10", 4, 0, 0)
    october = _apply(october, _place(october, "evening_shift"))
    october = _apply(october, _place(october, "restocking"))
    facts = merged_facts(october, KERNEL)
    assert free_time(school_hours(10), facts["weekly_work_hours"]) == 80
    assert evenings(80, CONFIG) == 4
    plan = _view(october).plan
    assert plan.summary == "4 frie kvelder · 2 planlagt"
    assert plan.free == 2
    assert [evening.shift for evening in plan.evenings] == [
        "evening_shift",
        "restocking",
        None,
        None,
    ]
    assert plan.evenings[0].title == "Vakt evening_shift"
    assert plan.evenings[0].meta == f"4 t · +546{NBSP}kr lønn i november"
    assert plan.evenings[0].activity is None
    assert plan.total == 0  # «Aktivitetene koster» counts activities only (FR-52)


def test_worked_example_29_a_and_a2_a_december_shift_keeps_decembers_rate() -> None:
    """Month 36 (December, 17): «Varetelling» 6.5 h × 139.40 = 906.10, so 906, stored when
    placed and shown as «906 kr lønn i januar»; month 37 (18) pays 8 452 + 906 = 9 358. At
    January's rate it would have been 1 268."""
    december = _opened(36, "10", 20, 3, 0, before=3)  # stocktaking, then campaign_shift
    assert _offered(december) == ["campaign_shift", "stocktaking"]
    december = _apply(december, _place(december, "stocktaking"))
    assert _work(december).plans[-1].shifts[0].pay == 906
    (row,) = [s for s in _view(december).plan.shifts if s.id == "stocktaking"]
    assert row.meta.startswith(f"6,5 t · +906{NBSP}kr lønn i januar")
    assert row.placed and row.locked_reason is None
    january = _continue(december)
    assert _wage(january, 37).amount == 9358
    assert _wage(january, 37).paid_twelfths == Decimal(520)  # the shift's hours left out
    assert _shift_entries(january) == [906]
    assert shift_pay(Decimal("6.5"), 37, CONFIG) == 1268
    assert cause_link_errors(january) == []
    # Rule 8: the steady wage counts the 906 in month 37, not 36.
    assert steady_monthly_wage(january) == 9358


def test_worked_example_29_b_the_december_shift_is_taxed_in_year_4() -> None:
    """Year 4: 12 × 8 452 + 23 405 (the summer job in July, month 43) = 124 829, tax 6 295;
    with December's 906 paid in January, 125 735 and 6 521. Year 3 pays no tax either way."""

    def year_4(placed: bool) -> Any:
        state = _with_work(
            _started(35),
            jobs=(_job("10", 20),),
            summer_jobs=(SummerJob(month=43, hours=Decimal(120), choice_seq=0),),
        )
        state = _continue(_forced(state, 36, 3, 0))
        if placed:
            state = _apply(state, _place(state, "stocktaking"))
        assert tax_this_year(state) == 0  # year 3
        for _ in range(12):
            state = _continue(state)
        assert section(state, GameCore).current_month == 48
        return state

    assert tax_this_year(year_4(placed=False)) == 6295
    with_shift = year_4(placed=True)
    assert year_wages(with_shift, 48) == 125_735
    assert tax_this_year(with_shift) == 6521


def test_worked_example_29_c2_the_173_h_cap_out_of_school() -> None:
    """Month 56 (19), full-time 37.5 h: 162.5 h + 6.5 = 169 ≤ 173 fits, paid 1 268 in month
    57; a second shift (5 h, 174 h) is refused, and the view says why. At 40 h a week the
    month is already paid for 173 h, so none fits."""
    august = _opened(56, "37.5", 55, 3, 0, option="full_time_job")
    assert _offered(august) == ["campaign_shift", "stocktaking"]
    august = _apply(august, _place(august, "stocktaking"))
    assert _refused(august, _place(august, "campaign_shift")) == "invalid_option"
    (row,) = [s for s in _view(august).plan.shifts if s.id == "campaign_shift"]
    assert row.locked_reason == "For mange timer: du kan jobbe høyst 173 t i august."
    september = _continue(august)
    assert _shift_entries(september) == [1268]
    forty = _opened(56, "40", 55, 3, 0, option="full_time_job")
    assert not fits(_work(forty), 56, Decimal(3), CONFIG)
    assert _refused(forty, _place(forty, "stocktaking")) == "invalid_option"


def test_worked_example_29_e_month_59_is_paid_in_60_and_month_60_offers_none() -> None:
    november = _opened(59, "37.5", 55, 0, 0, option="full_time_job")
    november = _apply(november, _place(november, "campaign_shift"))
    december = _continue(november)
    assert section(december, GameCore).current_month == 60
    assert _shift_entries(december) == [shift_pay(Decimal(5), 59, CONFIG)]
    assert _offered(december) == []
    # Placing a shift in month 60 is refused, even one stored as offered then.
    offered = _with_work(
        december,
        shift_offers=(
            *_work(december).shift_offers,
            ShiftOffer(month=60, shift="stocktaking", hours=Decimal("6.5")),
        ),
    )
    assert _refused(offered, _place(offered, "stocktaking")) == "invalid_option"


# --- placing, removing, quitting ------------------------------------------------------------


def test_a_quit_keeps_the_placed_shifts_and_the_next_income_step_pays_them() -> None:
    october = _opened(10, "10", 4, 0, 0)
    october = _apply(october, _place(october, "evening_shift"))
    october = _apply(october, QuitJobAction(type="quit_job"))
    assert _work(october).plans[-1].shifts[0].shift == "evening_shift"
    november = _continue(october)
    wage = _wage(november, 11)
    assert (wage.amount, wage.paid_twelfths) == (546, Decimal(0))
    assert _shift_entries(november) == [546]
    assert _offered(november) == []  # no job runs in November


def test_the_place_refusals() -> None:
    october = _opened(10, "10", 4, 0, 0)  # evening_shift, restocking
    assert _refused(october, _place(october, "stocktaking")) == "invalid_option"  # not offered
    assert _refused(october, _place(october, "nope")) == "invalid_option"
    assert _refused(october, _place(october, "evening_shift", slot=5)) == "invalid_option"
    placed = _apply(october, _place(october, "evening_shift", slot=3))
    assert _work(placed).plans[-1].shifts[0].slot == 3
    assert _refused(placed, _place(placed, "evening_shift")) == "invalid_option"  # placed
    assert _refused(placed, _place(placed, "restocking", slot=3)) == "invalid_option"  # taken
    setup = with_section(october, Stub(gift_done=False))
    assert _refused(setup, _place(setup, "evening_shift")) == "wrong_step"


def test_no_free_evening_refuses_and_the_view_says_why() -> None:
    october = _opened(10, "10", 4, 0, 0)
    full = tuple(
        PlannedActivity(slot=slot, activity=f"A-00{slot}", version=1, cost=0)
        for slot in range(1, 5)
    )
    october = _with_work(october, plans=(MonthPlan(month=10, placed=full),))
    assert _refused(october, _place(october, "evening_shift")) == "invalid_option"
    (row, _) = _view(october).plan.shifts
    assert row.locked_reason == "Alle de frie kveldene er fylt opp. Fjern en aktivitet først."


def test_removing_a_shift_frees_its_evening_and_keeps_the_activities() -> None:
    october = _opened(10, "10", 4, 0, 0)
    activity = PlannedActivity(slot=1, activity="A-001", version=1, cost=0)
    october = _with_work(october, plans=(MonthPlan(month=10, placed=(activity,)),))
    october = _apply(october, _place(october, "restocking"))
    (plan,) = _work(october).plans
    assert (plan.placed, [s.slot for s in plan.shifts]) == ((activity,), [2])
    removed = _apply(october, _remove(october, 2))
    (plan,) = _work(removed).plans
    assert (plan.placed, plan.shifts) == ((activity,), ())
    assert _refused(removed, _remove(removed, 2)) == "invalid_option"
    # A shift alone, removed, leaves no plan.
    fresh = _opened(10, "10", 4, 0, 0)
    alone = _apply(fresh, _place(fresh, "restocking"))
    assert _work(_apply(alone, _remove(alone, 1))).plans == ()


def test_no_job_lists_no_shifts() -> None:
    september = _continue(_started(8))
    shown = _view(september)
    assert shown.plan.shifts == []
    assert shown.job.shifts is None
    assert _refused(september, _place(september, "evening_shift")) == "invalid_option"


# --- the job view -----------------------------------------------------------------------------


def test_the_job_view_lists_the_months_shifts_with_in_the_plan() -> None:
    october = _opened(10, "10", 4, 0, 0)
    october = _apply(october, _place(october, "restocking"))
    shifts = _view(october).job.shifts
    assert shifts.heading == "Vakter du kan ta i oktober"
    assert [(item.id, item.title, item.meta, item.placed) for item in shifts.items] == [
        ("evening_shift", "Vakt evening_shift", f"4 t · +546{NBSP}kr lønn i november", False),
        ("restocking", "Vakt restocking", f"4 t · +546{NBSP}kr lønn i november", True),
    ]


def test_the_job_views_shift_rows_carry_the_plans_lock() -> None:
    """F6 (#529): «Til planen» is locked with the plan's own reason when the plan can't take
    the shift (the monthly cap, the setup, a finished life), so /jobb never sends the player
    to a shift that can't be placed. Full evenings lock nothing on /jobb: the plan is where
    an activity is removed to make room."""
    october = _opened(10, "10", 4, 0, 0)
    assert [item.locked_reason for item in _view(october).job.shifts.items] == [None, None]
    full = tuple(
        PlannedActivity(slot=slot, activity=f"A-00{slot}", version=1, cost=0)
        for slot in range(1, 5)
    )
    filled = _view(_with_work(october, plans=(MonthPlan(month=10, placed=full),)))
    assert [row.locked_reason for row in filled.plan.shifts] == [
        "Alle de frie kveldene er fylt opp. Fjern en aktivitet først."
    ] * 2
    assert [item.locked_reason for item in filled.job.shifts.items] == [None, None]

    def locks(state: Any) -> tuple[dict[str, str | None], dict[str, str | None]]:
        shown = _view(state)
        job = {item.id: item.locked_reason for item in shown.job.shifts.items}
        return job, {row.id: row.locked_reason for row in shown.plan.shifts}

    august = _opened(56, "37.5", 55, 3, 0, option="full_time_job")
    august = _apply(august, _place(august, "stocktaking"))
    job, plan = locks(august)
    assert (
        job["campaign_shift"]
        == plan["campaign_shift"]
        == ("For mange timer: du kan jobbe høyst 173 t i august.")
    )
    assert job["stocktaking"] is None
    # Full evenings and over the cap at once: the plan says the evenings are full, /jobb
    # names the cap, since freeing an evening wouldn't make room for the shift (review of
    # #557).
    work = _work(august)
    taken = {p.slot for p in shifts_in(work, 56)}
    count = len(_view(august).plan.evenings)
    rest = tuple(
        PlannedActivity(slot=slot, activity=f"A-00{slot}", version=1, cost=0)
        for slot in range(1, count + 1)
        if slot not in taken
    )
    crowded = _with_work(
        august,
        plans=tuple(
            p.model_copy(update={"placed": rest}) if p.month == 56 else p for p in work.plans
        ),
    )
    job, plan = locks(crowded)
    assert _view(crowded).plan.free == 0
    assert plan["campaign_shift"] == "Alle de frie kveldene er fylt opp. Fjern en aktivitet først."
    assert job["campaign_shift"] == "For mange timer: du kan jobbe høyst 173 t i august."
    setup = with_section(october, Stub(gift_done=False))
    job, plan = locks(setup)
    assert (
        list(job.values())
        == list(plan.values())
        == ["Du kan planlegge kveldene når oppstarten er ferdig."] * 2
    )
    core = section(october, GameCore)
    ended = with_section(october, core.model_copy(update={"status": "completed"}))
    job, plan = locks(ended)
    assert (
        list(job.values())
        == list(plan.values())
        == ["Spillet er avsluttet, så du kan ikke planlegge kveldene."] * 2
    )


def test_next_months_previews_count_the_shifts_placed_this_month() -> None:
    """#408 review: a placed shift is paid next month whatever the player does with the
    job, so the quit preview's kroner left grow by its pay after tax and spending, and
    its free time and evenings stay the same (rule 12 leaves the shift's hours out)."""
    october = _opened(10, "10", 4, 0, 0)
    before = _view(october).job.current.quit_preview
    placed = _apply(october, _place(october, "restocking"))
    after = _view(placed).job.current.quit_preview
    assert after.left > before.left
    assert (after.evenings, after.evenings_text) == (before.evenings, before.evenings_text)
    # No tax at this year's wages: 546 kr, less the spending share.
    share = CONFIG.figures.spending_shares.value["normal"]
    assert abs(after.left - before.left - (546 - share * 546)) <= 1


# --- config -----------------------------------------------------------------------------------


def test_the_shift_figures_are_checked() -> None:
    shift = {"id": "stocktaking", "hours": "6.5", "from_age": 15, "to_age": 19}
    with pytest.raises(ValidationError, match="distinct ids"):
        figures(one_off_shifts=[shift, shift])
    with pytest.raises(ValidationError, match="over the monthly cap"):
        figures(one_off_shifts=[shift | {"hours": "53"}])
    # From 17 the cap is 173 h, so 53 h fits there.
    figures(one_off_shifts=[shift | {"hours": "53", "from_age": 17}])
    with pytest.raises(ValidationError, match="ages must be 15-19"):
        figures(one_off_shifts=[shift | {"from_age": 18, "to_age": 17}])
    with pytest.raises(ValidationError, match="above 0"):
        figures(one_off_shifts=[shift | {"hours": "0"}])
    with pytest.raises(ValidationError, match="one_off_shifts_per_month"):
        figures(one_off_shifts_per_month=0)


def test_a_shift_offered_this_month_is_refused_with_no_job() -> None:
    """NFR-7 (Story 10.4): a one-off shift with no job is refused even with an offer for it
    stored this month, so the no-job check itself refuses it; with a job the same offer is
    placed."""
    offer = ShiftOffer(month=10, shift="evening_shift", hours=Decimal(4))
    no_job = _with_work(_started(10), shift_offers=(offer,))
    assert _refused(no_job, _place(no_job, "evening_shift")) == "invalid_option"
    with_job = _with_work(no_job, jobs=(_job("10", 4),))
    placed = _apply(with_job, _place(with_job, "evening_shift"))
    assert [shift.shift for shift in _work(placed).plans[-1].shifts] == ["evening_shift"]
