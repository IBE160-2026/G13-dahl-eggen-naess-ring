"""Rule 12 and the wellbeing section (FR-33, AD-13; Story 2.7), row by row of the spec's
I/O matrix, worked examples 17a and 26, and rule 11's school months.

The step inside continue is tested in `test_month_loop.py`, and the hub's view part in
`features/life/tests/test_life_engine.py`.
"""

import uuid
from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest

from app.shared.engine.actions import StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import record_choice
from app.shared.engine.content_model import ActivityLimits, WellbeingChanges, WellbeingWeights
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerEntry, LedgerSection, interest_charged_this_month
from app.shared.engine.pipeline import apply
from app.shared.engine.state import new_state, section, with_section
from app.shared.engine.wellbeing import (
    MonthInputs,
    MonthWellbeing,
    PartTotals,
    WellbeingSection,
    activity_effects,
    activity_shares,
    add,
    apply_month,
    average_from_19,
    band,
    evenings,
    free_time,
    month_effects,
    month_figures,
    month_inputs,
    rule12,
    school_hours,
    usual,
    weekly_hours,
    weighted,
    year_average,
)
from app.shared.tests.engine_fixtures import WELLBEING_CHANGES, config, content_set

GOAL_1 = WellbeingWeights.model_validate(
    {"calm": "0.40", "free_time": "0.30", "social": "0.30"}, strict=False
)
# Config v1's monthly changes and activity caps (FR-33, OQ-8).
CHANGES = WellbeingChanges.model_validate(WELLBEING_CHANGES)
LIMITS = ActivityLimits(each=10, total=15)


def _run(
    stress: int,
    social: int,
    *effects: tuple[int, int],
    school: int = 30,
    **inputs: Any,
) -> Any:
    return rule12(
        stress=stress,
        social=social,
        school=school,
        inputs=MonthInputs(**inputs),
        effects=list(effects),
        weights=GOAL_1,
        changes=CHANGES,
        limits=LIMITS,
    )


def _usual(result: Any) -> tuple[int, int]:
    return result.usual_stress, result.usual_social


def _month(result: Any) -> tuple[int, int, int, int]:
    return result.stress, result.free_time, result.social, result.score


# --- the matrix --------------------------------------------------------------------------


def test_the_start_month_with_a_gift_of_no_effect() -> None:
    result = _run(20, 60, (0, 0))
    assert _month(result) == (20, 100, 60, 80)
    assert (band(20, 50, 10, inverted=True), band(100, 50, 10), band(60, 50, 10)) == (
        "good",
        "good",
        "good",
    )


def test_a_choice_is_no_rise_so_the_fall_still_comes() -> None:
    # 20 + 3 = 23, then the fall back to 20; social 60 − 5.
    assert _usual(_run(20, 60, (3, -5))) == (20, 55)


def test_a_choice_from_30() -> None:
    assert _usual(_run(30, 60, (3, 0)))[0] == 28


@pytest.mark.parametrize(("stress", "after"), [(30, 25), (24, 20), (22, 20), (20, 20), (10, 10)])
def test_with_no_rise_stress_falls_by_5_but_not_below_20(stress: int, after: int) -> None:
    assert _usual(_run(stress, 60))[0] == after


def test_social_life_under_20_raises_stress_and_blocks_the_fall() -> None:
    assert _usual(_run(20, 22, (0, -5))) == (25, 17)
    assert _usual(_run(48, 22, (0, -5))) == (50, 17)


def test_the_clamp_comes_after_the_rows() -> None:
    # 115, falls to 110, then clamps; clamping first would give 95.
    assert _usual(_run(95, 60, (20, 0)))[0] == 100
    assert _usual(_run(5, 10, (-20, -20))) == (0, 0)


@pytest.mark.parametrize(("stress", "after"), [(50, 50), (60, 60), (47, 50), (48, 50), (40, 45)])
def test_a_rise_stops_at_50_and_never_lowers_stress_and_blocks_the_fall(
    stress: int, after: int
) -> None:
    assert _usual(_run(stress, 60, debt_interest=True))[0] == after


@pytest.mark.parametrize(
    "row",
    [
        {"debt_interest": True},
        {"weekly_hours": Fraction(26)},  # free time 48, under 50
        {"postponed_instalment": True},
    ],
)
def test_each_rise_stops_at_50(row: dict[str, Any]) -> None:
    assert _usual(_run(48, 60, **row))[0] == 50
    assert _usual(_run(60, 60, **row))[0] == 60


def test_free_time_under_50_raises_stress_and_lowers_social_life() -> None:
    result = _run(30, 60, weekly_hours=Fraction(26))
    assert result.free_time == 48
    assert _usual(result) == (35, 55)


def test_two_rises_in_one_month_each_stop_at_50() -> None:
    assert _usual(_run(30, 60, debt_interest=True, postponed_instalment=True))[0] == 40
    assert _usual(_run(45, 60, debt_interest=True, postponed_instalment=True))[0] == 50


@pytest.mark.parametrize(("stress", "after"), [(30, 40), (48, 58), (95, 100)])
def test_a_crisis_adds_10_with_no_stop_at_50(stress: int, after: int) -> None:
    assert _usual(_run(stress, 60, crisis=True))[0] == after


def test_a_crisis_after_a_rise_that_stopped_at_50() -> None:
    assert _usual(_run(48, 60, debt_interest=True, crisis=True))[0] == 60


# --- spending (rule 16) ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("spending", "interest", "social"),
    [
        (None, False, 60),
        ("normal", False, 60),
        ("low", False, 58),
        ("high", False, 62),
        ("high", True, 60),
        ("low", True, 58),
    ],
)
def test_the_spending_rows(spending: Any, interest: bool, social: int) -> None:
    assert _usual(_run(20, 60, spending=spending, debt_interest=interest))[1] == social


def test_the_spending_rows_dont_stop_the_fall() -> None:
    assert _usual(_run(30, 60, spending="low"))[0] == 25
    assert _usual(_run(30, 60, spending="high"))[0] == 25


def test_low_spending_can_bring_social_life_under_20() -> None:
    assert _usual(_run(30, 21, spending="low")) == (35, 19)


# --- worked example 17a ------------------------------------------------------------------

# (school, weekly hours, spending, interest, choice effects, stress, free time, social, score)
EXAMPLE_17A: list[tuple[int, int, str, bool, list[tuple[int, int]], int, int, int, int]] = [
    (30, 10, "high", True, [(0, -5)], 25, 80, 55, 71),  # W
    (30, 12, "normal", True, [], 30, 76, 55, 67),  # W+1
    (0, 12, "normal", True, [(0, -5)], 35, 100, 50, 71),  # W+2, July
    (30, 12, "normal", True, [], 40, 76, 50, 62),  # W+3
    (30, 12, "normal", True, [], 45, 76, 50, 60),  # W+4
    (30, 12, "normal", True, [], 50, 76, 50, 58),  # W+5, the rise stops at 50
    (30, 20, "low", False, [(0, 10)], 45, 60, 58, 57),  # W+6, the party
    (30, 20, "low", False, [], 40, 60, 56, 59),  # W+7
    (30, 20, "low", False, [], 35, 60, 54, 60),  # W+8
    (30, 20, "low", False, [], 30, 60, 52, 62),  # W+9
]


def test_worked_example_17a_row_by_row() -> None:
    stress, social = 20, 60
    for row, (school, hours, spending, interest, effects, *expected) in enumerate(EXAMPLE_17A):
        result = rule12(
            stress=stress,
            social=social,
            school=school,
            inputs=MonthInputs(
                weekly_hours=Fraction(hours), spending=spending, debt_interest=interest
            ),  # type: ignore[arg-type]
            effects=effects,
            weights=GOAL_1,
            changes=CHANGES,
            limits=LIMITS,
        )
        assert list(_month(result)) == expected, f"W+{row}"
        stress, social = _usual(result)


def test_the_design_notes_example_is_17a_w6() -> None:
    result = rule12(
        stress=50,
        social=50,
        school=30,
        inputs=MonthInputs(weekly_hours=Fraction(20), spending="low"),
        effects=[(0, 10)],
        weights=GOAL_1,
        changes=CHANGES,
        limits=LIMITS,
    )
    assert _usual(result) == (45, 58)
    assert _month(result) == (45, 60, 58, 57)


# --- worked example 26 -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("activities", "stress", "social", "score"),
    [
        (((0, 8), (0, 5), (-5, 0)), 20, 68, 74),  # a
        (((0, 8), (0, 5), (-2, 4)), 23, 70, 73),  # b: social +17 capped at +15
        ((), 25, 55, 68),  # none
    ],
)
def test_worked_example_26(
    activities: tuple[tuple[int, int], ...], stress: int, social: int, score: int
) -> None:
    result = _run(30, 55, weekly_hours=Fraction(14), spending="normal", activities=activities)
    assert _month(result) == (stress, 72, social, score)
    # December starts from stress 25 and social life 55 in every case.
    assert _usual(result) == (25, 55)


def test_each_activity_within_10_and_their_sum_within_15_then_0_100() -> None:
    assert _run(30, 55, activities=((-14, 0),)).stress == 15  # 25 − 10
    assert _run(30, 55, activities=((-10, 10), (-10, 10))).stress == 10  # 25 − 15
    assert _run(30, 95, activities=((0, 10), (0, 10))).social == 100  # 95 + 15, clamped
    assert _usual(_run(30, 95, activities=((0, 10),))) == (25, 95)


# --- free time and rule 11 ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("month", "hours"),
    [(1, 30), (7, 0), (8, 30), (18, 30), (19, 0), (20, 30), (31, 0), (54, 30), (55, 0), (60, 0)],
)
def test_school_hours_follow_rule_11(month: int, hours: int) -> None:
    assert school_hours(month) == hours


def test_free_time_is_exact_and_rounded_half_up_once() -> None:
    assert weekly_hours(Fraction(520, 12)) == 10
    assert free_time(30, Fraction(41, 4)) == 80  # 79.5 rounds up
    assert free_time(30, weekly_hours(43)) == 80  # 80.15…
    assert free_time(0, 0) == 100  # 160, within 0-100
    assert free_time(30, 80) == 0


# --- bands -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"), [(49, "bad"), (50, "warn"), (59, "warn"), (60, "good"), (100, "good")]
)
def test_the_band_of_a_figure(value: int, expected: str) -> None:
    assert band(value, 50, 10) == expected


@pytest.mark.parametrize(
    ("stress", "expected"), [(41, "warn"), (40, "good"), (51, "bad"), (50, "warn")]
)
def test_the_band_of_stress_is_on_100_minus_stress(stress: int, expected: str) -> None:
    assert band(stress, 50, 10, inverted=True) == expected


# --- the section -------------------------------------------------------------------------


def _goal_kernel(goal: str | None = "save_big") -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("goal")
    builder.add_fact("life_goal", 10, lambda state: goal)
    return builder.build()


def _state(kernel: Kernel) -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    return apply(state, start, content_set(), 1, kernel)


def _ctx(kernel: Kernel, state: Any) -> KernelContext:
    library = content_set().libraries["v1"]
    return KernelContext(
        content=library, config=config(), facts=merged_facts(state, kernel), draws=Draws(1)
    )


def _with_months(state: Any, scores: dict[int, int]) -> Any:
    months = [
        MonthWellbeing(month=month, stress=20, free_time=100, social=60, score=score)
        for month, score in scores.items()
    ]
    return with_section(state, WellbeingSection(months=months))


def test_a_section_with_no_values_reads_as_configs_start_values() -> None:
    state = _state(_goal_kernel())
    assert section(state, WellbeingSection) == WellbeingSection()
    assert usual(state, config()) == (20, 60)
    assert usual(state, config(wellbeing_start_stress=30, wellbeing_start_social=50)) == (30, 50)


def test_month_figures_include_the_months_choices() -> None:
    kernel = _goal_kernel()
    state, _ = record_choice(
        _state(kernel), month=1, event_id="E-000", event_version=1, option=0, stress=-2, social=4
    )
    figures = month_figures(state, config(), merged_facts(state, kernel), 1)
    assert figures is not None
    assert (figures.stress, figures.social) == (18, 64)
    # A choice of another month isn't in this month's figures.
    assert month_figures(state, config(), merged_facts(state, kernel), 2).social == 60  # type: ignore[union-attr]


def _spending_kernel(level: str | None) -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("goal")
    builder.add_fact("life_goal", 10, lambda state: "save_big")
    builder.add_fact("spending_this_month", 20, lambda state: level)
    return builder.build()


def _with_debt_interest(state: Any) -> Any:
    """The open month with an `interest/charged` entry (Epic 7 books it; built here)."""
    book = section(state, LedgerSection)
    entry = LedgerEntry(
        flow_class="interest",
        part="charged",
        amount=12,
        source="current",
        target=None,
        cause="system:pengegave",
    )
    return with_section(state, book.model_copy(update={"entries": [*book.entries, entry]}))


@pytest.mark.parametrize(
    ("level", "debt", "social"),
    [
        ("low", False, 58),
        ("normal", False, 60),
        ("high", False, 62),
        ("high", True, 60),
        (None, False, 60),
    ],
)
def test_the_spending_row_reads_the_months_spending_and_debt_interest(
    level: str | None, debt: bool, social: int
) -> None:
    """Rule 12's spending row (Story 3.3): Lite −2, Mye +2, Mye nothing with debt interest,
    and no spending (no wage) changes nothing."""
    kernel = _spending_kernel(level)
    state = _state(kernel)
    if debt:
        state = _with_debt_interest(state)
    assert interest_charged_this_month(state) is debt
    figures = month_figures(state, config(), merged_facts(state, kernel), 1)
    assert figures is not None
    assert figures.usual_social == social
    # The step uses the same inputs, and spending isn't a choice cause (AD-9).
    after = apply_month(state, _ctx(kernel, state), 1)
    assert section(after, WellbeingSection).social == social
    assert section(after, WellbeingSection).choice_totals == {}


def test_with_no_life_goal_there_are_no_figures_and_the_step_does_nothing() -> None:
    kernel = _goal_kernel(None)
    state = _state(kernel)
    assert month_figures(state, config(), merged_facts(state, kernel), 1) is None
    assert apply_month(state, _ctx(kernel, state), 1) == state


def test_the_step_stores_the_usual_values_the_month_and_each_choices_totals() -> None:
    kernel = _goal_kernel()
    state = _state(kernel)
    state, seq = record_choice(
        state, month=1, event_id="E-000", event_version=1, option=0, stress=3, social=-5
    )
    after = apply_month(state, _ctx(kernel, state), 1)
    own = section(after, WellbeingSection)
    assert (own.stress, own.social) == (20, 55)
    assert own.months == [MonthWellbeing(month=1, stress=20, free_time=100, social=55, score=79)]
    assert own.choice_totals == {f"choice:{seq}": PartTotals(stress=3, social=-5)}
    assert cause_link_errors(after) == []


def test_add_keeps_a_running_total_per_cause() -> None:
    state = _state(_goal_kernel())
    state = add(state, "stress", 3, "choice:1")
    state = add(state, "stress", -5, "choice:1")
    state = add(state, "social", 4, "choice:2")
    assert section(state, WellbeingSection).choice_totals == {
        "choice:1": PartTotals(stress=-2, social=0),
        "choice:2": PartTotals(stress=0, social=4),
    }


def test_a_total_with_no_choice_record_is_a_cause_link_error() -> None:
    state = add(_state(_goal_kernel()), "stress", 3, "choice:9")
    assert cause_link_errors(state) == [
        "wellbeing.choice_totals: 'choice:9' points to no choice and no rule"
    ]


def test_the_average_counts_the_closed_months_from_19() -> None:
    state = _state(_goal_kernel())
    assert average_from_19(_with_months(state, {17: 70, 18: 70})) is None  # month 19 open
    assert average_from_19(_with_months(state, {18: 70, 19: 61})) == 61  # month 20 open
    assert average_from_19(_with_months(state, {18: 70, 19: 61, 20: 62})) == 62  # 61.5 up
    assert average_from_19(_with_months(state, {19: 61, 20: 61, 21: 62})) == 61  # 61.33


def test_the_score_uses_the_life_goals_own_weights() -> None:
    # Distinct weights per goal, so the wrong goal's weights would give another score.
    weights = config(
        wellbeing_weights={
            "save_big": {"calm": "0.40", "free_time": "0.30", "social": "0.30"},
            "debt_free": {"calm": "0.50", "free_time": "0.25", "social": "0.25"},
            "experience": {"calm": "0.30", "free_time": "0.30", "social": "0.40"},
        }
    )
    scores = {}
    for goal in ("save_big", "debt_free", "experience"):
        kernel = _goal_kernel(goal)
        state = with_section(_state(kernel), WellbeingSection(stress=50, social=70))
        figures = month_figures(state, weights, merged_facts(state, kernel), 1)
        assert figures is not None
        scores[goal] = figures.score
    # Stress 50 falls to 45 (calm 55), free time 100, social 70: 22 + 30 + 21 = 73;
    # 27.5 + 25 + 17.5 = 70; 16.5 + 30 + 28 = 74.5, rounded up to 75.
    assert scores == {"save_big": 73, "debt_free": 70, "experience": 75}


def test_the_monthly_changes_and_activity_caps_come_from_config() -> None:
    # FR-33: the monthly changes are configuration (OQ-8). Other sizes than v1's change
    # the figures, so a size left in code would fail here.
    kernel = _goal_kernel()
    state = with_section(_state(kernel), WellbeingSection(stress=40, social=60))
    facts = merged_facts(state, kernel)
    v1 = month_figures(state, config(), facts, 1)
    assert v1 is not None and v1.stress == 35  # the fall of 5
    tuned = config(wellbeing_changes=WELLBEING_CHANGES | {"fall": 3, "fall_floor": 38})
    figures = month_figures(state, tuned, facts, 1)
    assert figures is not None and figures.stress == 38  # 37, but not below 38
    # Social life 18 is under v1's 20 (a rise blocks the fall), but not under 15.
    low = with_section(_state(kernel), WellbeingSection(stress=40, social=18))
    assert month_figures(low, config(), facts, 1).stress == 45  # type: ignore[union-attr]
    raised = config(wellbeing_changes=WELLBEING_CHANGES | {"social_low": 15, "rise": 2})
    assert month_figures(low, raised, facts, 1).stress == 35  # type: ignore[union-attr]
    assert (
        month_figures(
            with_section(low, WellbeingSection(stress=40, social=10)), raised, facts, 1
        ).stress
        == 42
    )  # type: ignore[union-attr]


def test_the_activity_caps_come_from_config() -> None:
    capped = ActivityLimits(each=4, total=6)
    result = rule12(
        stress=30,
        social=55,
        school=30,
        inputs=MonthInputs(activities=((-10, 10), (-10, 10))),
        effects=[],
        weights=GOAL_1,
        changes=CHANGES,
        limits=capped,
    )
    assert (result.stress, result.social) == (25 - 6, 55 + 6)  # each 4, together 6


# --- the year's average (Story 4.1) ---------------------------------------------------------


def test_the_year_average_counts_this_calendar_years_stored_months_rounded_half_up() -> None:
    state = _with_months(_state(_goal_kernel()), {12: 0, 13: 60, 14: 61})
    # 60.5 → 61; month 12 is last year.
    assert year_average(state, 24) == 61
    assert year_average(state, 12) == 0
    assert year_average(state, 36) is None


# --- Story 6.3: work hours and evenings ----------------------------------------------------


@pytest.mark.parametrize(
    ("free", "count"), [(0, 1), (19, 1), (39, 1), (40, 2), (60, 3), (80, 4), (100, 4)]
)
def test_evenings_are_free_time_over_20_from_1_to_4(free: int, count: int) -> None:
    # Worked example 24: free time ÷ 20, rounded down, at least 1 and at most 4.
    assert evenings(free, config()) == count


def test_the_weekly_work_hours_fact_feeds_rule_12() -> None:
    state = _state(_goal_kernel())
    facts = {"weekly_work_hours": Fraction(10), "spending_this_month": None}
    inputs = month_inputs(state, facts)
    assert inputs.weekly_hours == 10
    assert free_time(school_hours(4), inputs.weekly_hours) == 80
    # No fact, or a value of another type, is 0 hours.
    assert month_inputs(state, {}).weekly_hours == 0
    assert month_inputs(state, {"weekly_work_hours": True}).weekly_hours == 0


# --- Story 6.2: applied activities ----------------------------------------------------------


def _with_activities(state: Any, month: int, *effects: tuple[int, int]) -> Any:
    for slot, (stress, social) in enumerate(effects, start=1):
        state, _ = record_choice(
            state,
            month=month,
            event_id=f"A-00{slot}",
            event_version=1,
            option=slot,
            stress=stress,
            social=social,
            kind="activity",
        )
    return state


def test_activity_records_are_rule_12s_activities_not_choice_effects() -> None:
    kernel = _goal_kernel()
    state = _with_activities(_state(kernel), 1, (0, 8), (0, 5), (-5, 0))
    state, _ = record_choice(
        state, month=1, event_id="E-000", event_version=1, option=0, stress=2, social=0
    )
    assert month_effects(state, 1) == [(2, 0)]
    assert activity_effects(state, 1) == ((0, 8), (0, 5), (-5, 0))
    assert activity_effects(state, 2) == ()
    assert month_inputs(state, {}, 1).activities == ((0, 8), (0, 5), (-5, 0))
    assert month_inputs(state, {}).activities == ()


def test_four_evenings_over_the_cap_share_what_rule_12_let_through() -> None:
    """Review of #389: four activities of social +8 (32) pass only the total cap of 15 to
    the month, so each record's cause gets its share of 15 (4, 4, 4, 3, the earliest
    taking the extra points), not its full +8; the shares sum to what the month got."""
    builder = KernelBuilder()
    builder.add_slice("goal")
    builder.add_fact("life_goal", 10, lambda state: "save_big")
    builder.add_fact("weekly_work_hours", 20, lambda state: Fraction(14))
    kernel = builder.build()
    state = with_section(_state(kernel), WellbeingSection(stress=30, social=55))
    state = _with_activities(state, 35, (0, 8), (0, 8), (0, 8), (0, 8))
    after = apply_month(state, _ctx(kernel, state), 35)
    own = section(after, WellbeingSection)
    assert own.months[-1].social == 70
    shares = [own.choice_totals[f"choice:{seq}"].social for seq in (1, 2, 3, 4)]
    assert shares == [4, 4, 4, 3]
    assert sum(shares) == own.months[-1].social - own.social


@pytest.mark.parametrize(
    ("values", "used", "shares"),
    [
        ([8, 5], 13, [8, 5]),  # under the caps: each its own effect
        ([8, 8, 8, 8], 15, [4, 4, 4, 3]),
        ([12, 3], 13, [10, 3]),  # each capped at 10 first
        ([-8, -8, -8, -8], -15, [-4, -4, -4, -3]),
        ([10, -4], 6, [10, -4]),
        ([8, 8], 0, [0, 0]),  # the part was already at its edge
        ([0, 0], 0, [0, 0]),
        ([], 0, []),
    ],
)
def test_activity_shares_sum_to_what_was_used(
    values: list[int], used: int, shares: list[int]
) -> None:
    assert activity_shares(values, used, 10) == shares
    assert sum(shares) == used


def test_worked_example_26_applied_activities_count_for_the_month_only() -> None:
    """Case a through the step: stress 30, social 55, free time 72 (14 h a week). The
    month is 20/68 and 74; the usual values that carry over are 25 and 55."""
    builder = KernelBuilder()
    builder.add_slice("goal")
    builder.add_fact("life_goal", 10, lambda state: "save_big")
    builder.add_fact("weekly_work_hours", 20, lambda state: Fraction(14))
    kernel = builder.build()
    state = with_section(_state(kernel), WellbeingSection(stress=30, social=55))
    state = _with_activities(state, 35, (0, 8), (0, 5), (-5, 0))
    after = apply_month(state, _ctx(kernel, state), 35)
    own = section(after, WellbeingSection)
    assert own.months[-1] == MonthWellbeing(month=35, stress=20, free_time=72, social=68, score=74)
    assert (own.stress, own.social) == (25, 55)
    # Each activity still adds to its own cause's totals (FR-42).
    assert own.choice_totals["choice:1"] == PartTotals(stress=0, social=8)
    assert own.choice_totals["choice:3"] == PartTotals(stress=-5, social=0)


# --- rule rows and rule totals (Story 4.5) -------------------------------------------------


def _rows(result: Any) -> dict[str, tuple[int, int]]:
    return {name: (row.stress, row.social) for name, row in result.rows.items()}


@pytest.mark.parametrize(
    ("stress", "social", "inputs", "rows"),
    [
        # No rise: the fall, as much as it took.
        (30, 60, {}, {"fall": (-5, 0)}),
        (22, 60, {}, {"fall": (-2, 0)}),
        (20, 60, {}, {}),
        # Spending moves social life; high spending with debt interest doesn't.
        (20, 60, {"spending": "low"}, {"spending": (0, -2), "fall": (0, 0)}),
        (30, 60, {"spending": "high"}, {"spending": (0, 2), "fall": (-5, 0)}),
        (30, 60, {"spending": "high", "debt_interest": True}, {"debt_interest": (5, 0)}),
        # Free time under 50: the rise (as far as it went) and the social cost.
        (30, 60, {"weekly_hours": Fraction(26)}, {"free_time": (5, -5)}),
        (48, 60, {"weekly_hours": Fraction(26)}, {"free_time": (2, -5)}),
        (60, 60, {"weekly_hours": Fraction(26)}, {"free_time": (0, -5)}),
        # Social life under 20, after a choice took it there.
        (20, 22, {}, {"social_low": (5, 0)}),
        (30, 60, {"postponed_instalment": True}, {"postponed_instalment": (5, 0)}),
        (
            48,
            60,
            {"debt_interest": True, "crisis": True},
            {"debt_interest": (2, 0), "crisis": (10, 0)},
        ),
        # Measured after clamping to 0-100 (#388): only what the row moved the part.
        (98, 60, {"crisis": True}, {"crisis": (2, 0)}),
        (20, 1, {"spending": "low"}, {"spending": (0, -1), "social_low": (5, 0)}),
    ],
)
def test_rule12_reports_what_each_row_changed(
    stress: int, social: int, inputs: dict[str, Any], rows: dict[str, tuple[int, int]]
) -> None:
    effects = [(0, -5)] if social == 22 else []
    expected = {name: change for name, change in rows.items() if change != (0, 0)}
    assert _rows(_run(stress, social, *effects, **inputs)) == expected


def test_the_step_adds_the_months_rows_to_the_rule_totals() -> None:
    """`apply_month` keeps each row's running total by name (FR-36)."""
    kernel = _spending_kernel("low")
    state = _state(kernel)
    state = with_section(state, WellbeingSection(stress=30, social=60))
    state = apply_month(state, _ctx(kernel, state), 1)
    state = apply_month(state, _ctx(kernel, state), 2)
    totals = section(state, WellbeingSection).rule_totals
    assert totals == {
        "spending": PartTotals(stress=0, social=-4),
        "fall": PartTotals(stress=-10, social=0),
    }
    # A document from before Story 4.5 has no rule totals.
    assert WellbeingSection().rule_totals == {}


def test_weighted_puts_a_total_on_rule_12s_scale() -> None:
    """`social × w.social − stress × w.calm`, exact (goal 1: 0.30 and 0.40)."""
    assert weighted(PartTotals(stress=10, social=0), GOAL_1) == Decimal("-4.00")
    assert weighted(PartTotals(stress=20, social=-20), GOAL_1) == Decimal("-14.00")
    assert weighted(PartTotals(stress=0, social=5), GOAL_1) == Decimal("1.50")
