"""Wellbeing (rule 12, FR-33, AD-13): the one writer of its parts and their figures. Pure.

The kernel section `wellbeing` holds the usual stress and social life, the values that
carry over from month to month, each closed month's figures, and a running stress and
social total per choice cause for FR-42's ranking (Story 2.7). The usual values are
`None` until the first wellbeing step, and `None` reads as config's start values, so a
document from before this story needs no upgrade step. `rule12` is rule 12 as one pure
function over every input it names: weekly work hours, the spending level, debt
interest, a postponed family-loan instalment, a crisis and the planned activities. The
order is the rule's: the month's choice effects, then the rows (spending; debt interest;
free time under 50; social life under 20; a postponed instalment; each rise stops at 50
and never lowers stress; a crisis with no stop), then the fall of 5 when no rise's
condition held, then 0-100 on each part. Activities after that count for the month only.
Free time is worked out exactly (`Fraction`) and rounded half up once; the score is
rounded half up (rule 2, `rounding.round_half_up`). The sizes (5, 50, 10, 20 …) and the
activity caps are config's `wellbeing_changes` and `wellbeing_activity_limits` (FR-33:
the monthly changes are configuration, OQ-8); the numbers above are v1's.

The continue phase's kernel step `apply_month` (after `planned_activities`) writes month
M's figures once and the usual values that carry over; the view calls `month_figures`
for the open month on the live state, so the tile and the step use the one function.
The inputs are school hours (rule 11), the month's choice effects, and (Story 3.3) the
spending row: the fact `spending_this_month` (the level of the open month's spending, or
None with none) and whether the open month booked any `interest/charged`
(`ledger.interest_charged_this_month`). Spending's social change is a rule 12 row, not a
choice cause, so it never goes through `add()` (AD-9). Story 6.3 adds the weekly work
hours, the fact `weekly_work_hours` (`work`: the open month's paid hours, exact), and
`evenings`, rule 12's free time as free evenings (Rule Set «Activity slots»), which the job
view's previews and Story 6.1's plan read. Story 7.4 adds the postponed family-loan
instalment, the fact `family_instalment_postponed` (`credit`: the open month's instalment
moved to the end of the loan). Story 7.7 turns the crisis row on: a month whose selection
step stored a crisis event (`selection.crisis`) is a crisis month.

Story 4.5: `rule12` also reports what each of its rows changed (`Rule12Result.rows`, by
row name: `spending`, `debt_interest`, `free_time`, `social_low`, `postponed_instalment`,
`crisis`, `fall`), and `apply_month` adds them to `rule_totals`. A row's change is
measured after clamping to 0-100 (the clamped value after it minus the clamped value
before it, #388), so a row that pushed a part past the edge counts only what it moved;
the ending can link a wellbeing change to a rule (FR-36) and name
the largest one in a hollow win with no choice that lowered wellbeing (FR-42).
`weighted` turns a stress and social total into points on rule 12's score with the goal's
weights, exact, so choices and rules compare on one scale.

Story 6.2 applies the planned activities: the `planned_activities` step (`work`) records
each applied one as a choice of kind `activity`. `month_effects` leaves those records out
(they are no choice effect), and `month_figures` passes their effects as
`MonthInputs.activities`, so rule 12's capped sum (config `wellbeing_activity_limits`)
counts them for the month only and the usual values never include them. `apply_month`
still adds every record's effect to its cause's totals (FR-42). The record's kind says
which is which, so `add()` needs no scope. The view runs the step on a copy of the state
(`pipeline.apply_plan`), so the tile reads the copy's stored month and usual values.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.shared.engine.choices import ACTIVITY_CHOICE, ChoicesSection
from app.shared.engine.content_model import (
    GRUNNSKOLE_LAST,
    ActivityLimits,
    ConfigVersion,
    LifeGoal,
    WellbeingChanges,
    WellbeingWeights,
)
from app.shared.engine.context import KernelContext
from app.shared.engine.ledger import choice_cause, interest_charged_this_month
from app.shared.engine.rounding import round_half_up
from app.shared.engine.selection import crisis_item
from app.shared.engine.state import GameCore, section, with_section

Part = Literal["stress", "social"]
Band = Literal["good", "warn", "bad"]
Spending = Literal["low", "normal", "high"]
# Rule 12's rows, in the rule's order (Story 4.5): the keys of `Rule12Result.rows` and
# `WellbeingSection.rule_totals`.
RuleRow = Literal[
    "spending",
    "debt_interest",
    "free_time",
    "social_low",
    "postponed_instalment",
    "crisis",
    "fall",
]

LOW, HIGH = 0, 100
# Free time = 100 − 2 × (school hours + weekly work hours − 30).
FREE_TIME_BASE = 30
FREE_TIME_FACTOR = 2
# Rule 11: school counts 30 h a week in school months.
SCHOOL_HOURS = 30
JULY = 7
UPPER_SECONDARY = (20, 54)
# The average shown on the hub counts the closed months from here (FR-33, AD-13).
AVERAGE_FROM = 19


class MonthWellbeing(BaseModel):
    """One closed month's figures: this month's parts (activities included) and score."""

    model_config = ConfigDict(frozen=True)

    month: int
    stress: int
    free_time: int
    social: int
    score: int


class PartTotals(BaseModel):
    """A cause's running stress and social total, before clamping."""

    model_config = ConfigDict(frozen=True)

    stress: int = 0
    social: int = 0


class WellbeingSection(BaseModel):
    """The kernel section `wellbeing`, written only through this module."""

    model_config = ConfigDict(frozen=True)

    # The usual values that carry over; None until the first step (config's start values).
    stress: int | None = None
    social: int | None = None
    # Every closed month's figures, oldest first, never rewritten.
    months: list[MonthWellbeing] = []
    # Each choice's stress and social total by cause key (`choice:<seq>`).
    choice_totals: dict[str, PartTotals] = {}
    # Each rule 12 row's stress and social total by row name (Story 4.5), before clamping;
    # a row that never changed anything has none. A document from before it starts empty.
    rule_totals: dict[str, PartTotals] = {}


@dataclass(frozen=True, slots=True)
class MonthInputs:
    """Rule 12's inputs besides the parts, school and the choice effects. All off by
    default; later stories feed their own (work hours, spending, debt, crises, activities).

    `weekly_hours` is the month's paid work hours × 12/52, kept exact, without one-off
    shifts (the fact `weekly_work_hours`, Story 6.3).
    `spending` is the month's spending level, or None in a month with no spending
    (rule 16). `activities` are this month's activity effects, (stress, social) each.
    """

    weekly_hours: Fraction = Fraction(0)
    spending: Spending | None = None
    debt_interest: bool = False
    postponed_instalment: bool = False
    crisis: bool = False
    activities: tuple[tuple[int, int], ...] = ()


@dataclass(frozen=True, slots=True)
class Rule12Result:
    """The usual values that carry over, and this month's parts and score; `rows` is what
    each rule 12 row changed this month, before clamping (Story 4.5), a row with no change
    left out."""

    usual_stress: int
    usual_social: int
    stress: int
    free_time: int
    social: int
    score: int
    rows: Mapping[str, PartTotals] = field(default_factory=dict)


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def weekly_hours(monthly_hours: Fraction | int) -> Fraction:
    """A month's hours as weekly hours, exact: × 12 / 52 (rule 12)."""
    return Fraction(monthly_hours) * 12 / 52


def school_hours(month: int) -> int:
    """Rule 11: 30 h a week in grunnskole (months 1-18) and upper secondary school
    (months 20-54), July excepted; 0 in July and from month 55."""
    in_school = 1 <= month <= GRUNNSKOLE_LAST or UPPER_SECONDARY[0] <= month <= UPPER_SECONDARY[1]
    calendar_month = (month - 1) % 12 + 1
    return SCHOOL_HOURS if in_school and calendar_month != JULY else 0


def free_time(school: int, weekly: Fraction | int) -> int:
    """100 − 2 × (school + weekly − 30), rounded half up once, within 0-100."""
    exact = Fraction(100) - FREE_TIME_FACTOR * (school + Fraction(weekly) - FREE_TIME_BASE)
    return _clamp(round_half_up(exact), LOW, HIGH)


def score(stress: int, free: int, social: int, weights: WellbeingWeights) -> int:
    """Weights × (100 − stress, free time, social life), rounded half up (rule 2)."""
    total = weights.calm * (HIGH - stress) + weights.free_time * free + weights.social * social
    return round_half_up(total)


def _capped_sum(values: Sequence[int], limits: ActivityLimits) -> int:
    each = [_clamp(value, -limits.each, limits.each) for value in values]
    return _clamp(sum(each), -limits.total, limits.total)


def rule12(
    *,
    stress: int,
    social: int,
    school: int,
    inputs: MonthInputs,
    effects: Sequence[tuple[int, int]],
    weights: WellbeingWeights,
    changes: WellbeingChanges,
    limits: ActivityLimits,
) -> Rule12Result:
    """Rule 12 for one month from the usual `stress` and `social`: `effects` are the
    month's choice effects, (stress, social) each. `changes` and `limits` are config's
    monthly changes and activity caps (FR-33, OQ-8)."""
    free = free_time(school, inputs.weekly_hours)
    s = stress + sum(effect[0] for effect in effects)
    so = social + sum(effect[1] for effect in effects)
    rows: dict[str, PartTotals] = {}

    def row(name: RuleRow, stress: tuple[int, int], social: tuple[int, int]) -> None:
        # What the row changed after clamping (#388): each part's clamped value after the
        # row minus its clamped value before it.
        stress_change = _clamp(stress[1], LOW, HIGH) - _clamp(stress[0], LOW, HIGH)
        social_change = _clamp(social[1], LOW, HIGH) - _clamp(social[0], LOW, HIGH)
        if stress_change or social_change:
            rows[name] = PartTotals(stress=stress_change, social=social_change)

    if inputs.spending == "low":
        before, so = so, so - changes.spending_social
        row("spending", (s, s), (before, so))
    elif inputs.spending == "high" and not inputs.debt_interest:
        before, so = so, so + changes.spending_social
        row("spending", (s, s), (before, so))

    rose = False

    def rise(value: int) -> int:
        # A rise stops at `rise_stop` (50) and never lowers stress already above it.
        if value >= changes.rise_stop:
            return value
        return min(changes.rise_stop, value + changes.rise)

    if inputs.debt_interest:
        before, s, rose = s, rise(s), True
        row("debt_interest", (before, s), (so, so))
    if free < changes.free_time_low:
        before, s, rose = s, rise(s), True
        social_before, so = so, so - changes.free_time_social
        row("free_time", (before, s), (social_before, so))
    if so < changes.social_low:
        before, s, rose = s, rise(s), True
        row("social_low", (before, s), (so, so))
    if inputs.postponed_instalment:
        before, s, rose = s, rise(s), True
        row("postponed_instalment", (before, s), (so, so))
    if inputs.crisis:
        before, s, rose = s, s + changes.crisis_rise, True
        row("crisis", (before, s), (so, so))
    if not rose and s > changes.fall_floor:
        before, s = s, max(changes.fall_floor, s - changes.fall)
        row("fall", (before, s), (so, so))

    usual_stress, usual_social = _clamp(s, LOW, HIGH), _clamp(so, LOW, HIGH)
    month_stress = _clamp(
        usual_stress + _capped_sum([a[0] for a in inputs.activities], limits), LOW, HIGH
    )
    month_social = _clamp(
        usual_social + _capped_sum([a[1] for a in inputs.activities], limits), LOW, HIGH
    )
    return Rule12Result(
        usual_stress=usual_stress,
        usual_social=usual_social,
        stress=month_stress,
        free_time=free,
        social=month_social,
        score=score(month_stress, free, month_social, weights),
        rows=rows,
    )


def usual(state: BaseModel, config: ConfigVersion) -> tuple[int, int]:
    """The usual stress and social life; config's start values before the first step."""
    own = section(state, WellbeingSection)
    figures = config.figures
    stress = own.stress if own.stress is not None else figures.wellbeing_start_stress.value
    social = own.social if own.social is not None else figures.wellbeing_start_social.value
    return stress, social


def weights_for(config: ConfigVersion, goal: LifeGoal) -> WellbeingWeights:
    return config.figures.wellbeing_weights.value[goal]


def weighted(totals: PartTotals, weights: WellbeingWeights) -> Decimal:
    """A stress and social total as points on rule 12's score (Story 4.5): `social × w.social
    − stress × w.calm`, exact; only a display rounds it (rule 2)."""
    return weights.social * totals.social - weights.calm * totals.stress


def month_effects(state: BaseModel, month: int) -> list[tuple[int, int]]:
    """The (stress, social) effect of each choice recorded in `month`, in order; an
    applied activity's record isn't a choice effect (`activity_effects`)."""
    records = section(state, ChoicesSection).records
    return [
        (record.stress, record.social)
        for record in records
        if record.month == month and record.kind != ACTIVITY_CHOICE
    ]


def activity_effects(state: BaseModel, month: int) -> tuple[tuple[int, int], ...]:
    """The (stress, social) effect of each activity applied in `month` (Story 6.2), in
    order: rule 12's `MonthInputs.activities`, which count for the month only."""
    records = section(state, ChoicesSection).records
    return tuple(
        (record.stress, record.social)
        for record in records
        if record.month == month and record.kind == ACTIVITY_CHOICE
    )


def evenings(free: int, config: ConfigVersion) -> int:
    """The month's free evenings from its free time (Rule Set «Activity slots», worked
    example 24): free time ÷ `evening_free_time_divisor`, rounded down, from 1 to
    `evenings_max`."""
    figures = config.figures
    count = free // figures.evening_free_time_divisor.value
    return _clamp(count, 1, figures.evenings_max.value)


def month_inputs(
    state: BaseModel, facts: Mapping[str, object], month: int | None = None
) -> MonthInputs:
    """Rule 12's inputs that are built so far: the open month's spending level and whether
    it booked debt interest (Story 3.3), its weekly work hours (Story 6.3), and the
    activities applied in `month` (Story 6.2; none without a month), and whether the open
    month's family-loan instalment was postponed (Story 7.4, the fact
    `family_instalment_postponed` from `credit`), and whether the month is a crisis month
    (Story 7.7: the selection step stored a crisis event for `month`, or for the open month
    without one; kernel data only)."""
    spending = facts.get("spending_this_month")
    hours = facts.get("weekly_work_hours")
    return MonthInputs(
        activities=activity_effects(state, month) if month is not None else (),
        weekly_hours=(
            Fraction(hours)
            if isinstance(hours, (int, Fraction)) and not isinstance(hours, bool)
            else Fraction(0)
        ),
        spending=spending if spending in ("low", "normal", "high") else None,  # type: ignore[arg-type]
        debt_interest=interest_charged_this_month(state),
        postponed_instalment=facts.get("family_instalment_postponed") is True,
        crisis=crisis_item(
            state, month if month is not None else section(state, GameCore).current_month
        )
        is not None,
    )


def month_figures(
    state: BaseModel, config: ConfigVersion, facts: Mapping[str, object], month: int
) -> Rule12Result | None:
    """Rule 12 for `month` on `state` with the inputs built so far; None with no life
    goal (no weights). The spending row reads `spending_this_month` and the open month's
    debt interest (Story 3.3); the activities are the ones applied in `month` (Story 6.2)."""
    goal = facts.get("life_goal")
    if goal is None:
        return None
    stress, social = usual(state, config)
    return rule12(
        stress=stress,
        social=social,
        school=school_hours(month),
        inputs=month_inputs(state, facts, month),
        effects=month_effects(state, month),
        weights=weights_for(config, goal),  # type: ignore[arg-type]
        changes=config.figures.wellbeing_changes.value,
        limits=config.figures.wellbeing_activity_limits.value,
    )


def add[S: BaseModel](state: S, part: Part, delta: int, cause: str) -> S:
    """The state with `delta` added to `cause`'s running `part` total (FR-42)."""
    own = section(state, WellbeingSection)
    totals = own.choice_totals.get(cause, PartTotals())
    updated = totals.model_copy(update={part: getattr(totals, part) + delta})
    return with_section(
        state, own.model_copy(update={"choice_totals": {**own.choice_totals, cause: updated}})
    )


def apply_month[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The kernel's wellbeing step for `month` (continue phase): the usual values that
    carry over, month M's figures appended once, and each of M's choices' totals. With
    no life goal it does nothing."""
    figures = month_figures(state, ctx.config, ctx.facts, month)
    if figures is None:
        return state
    own = section(state, WellbeingSection)
    closed = MonthWellbeing(
        month=month,
        stress=figures.stress,
        free_time=figures.free_time,
        social=figures.social,
        score=figures.score,
    )
    state = with_section(
        state,
        own.model_copy(
            update={
                "stress": figures.usual_stress,
                "social": figures.usual_social,
                "months": [*own.months, closed],
            }
        ),
    )
    state = _with_rule_rows(state, figures.rows)
    records = [r for r in section(state, ChoicesSection).records if r.month == month]
    activities = [r for r in records if r.kind == ACTIVITY_CHOICE]
    each = ctx.config.figures.wellbeing_activity_limits.value.each
    # An applied activity adds only its share of what rule 12's caps let through (#389).
    stress_shares = activity_shares(
        [r.stress for r in activities], figures.stress - figures.usual_stress, each
    )
    social_shares = activity_shares(
        [r.social for r in activities], figures.social - figures.usual_social, each
    )
    shares = {
        r.seq: (stress, social)
        for r, stress, social in zip(activities, stress_shares, social_shares, strict=True)
    }
    for record in records:
        stress, social = shares.get(record.seq, (record.stress, record.social))
        state = add(state, "stress", stress, choice_cause(record.seq))
        state = add(state, "social", social, choice_cause(record.seq))
    return state


def activity_shares(values: Sequence[int], used: int, each: int) -> list[int]:
    """Each applied activity's share of `used`, the change rule 12's activity caps let
    through to the month (its month value minus the usual one, after clamping), in
    proportion to its effect capped at `each` (review of #389). Whole points: each share
    is rounded down (by size) and the points left go to the largest remainders, earliest
    first, so
    the shares always sum to `used`. Under the caps every share is its own capped effect."""
    if used < 0:
        # Rounded by size, as a positive change is, so the earliest still get the extra.
        return [-share for share in activity_shares([-v for v in values], -used, each)]
    capped = [_clamp(value, -each, each) for value in values]
    total = sum(capped)
    if total == 0:
        return [0 for _ in capped]
    exact = [Fraction(used * value, total) for value in capped]
    floors = [math.floor(share) for share in exact]
    left = used - sum(floors)
    order = sorted(range(len(exact)), key=lambda i: (-(exact[i] - floors[i]), i))
    for i in order[:left]:
        floors[i] += 1
    return floors


def _with_rule_rows[S: BaseModel](state: S, rows: Mapping[str, PartTotals]) -> S:
    """The state with the month's rule 12 rows added to `rule_totals` (Story 4.5)."""
    if not rows:
        return state
    own = section(state, WellbeingSection)
    totals = dict(own.rule_totals)
    for name, change in rows.items():
        kept = totals.get(name, PartTotals())
        totals[name] = PartTotals(
            stress=kept.stress + change.stress, social=kept.social + change.social
        )
    return with_section(state, own.model_copy(update={"rule_totals": totals}))


def band(value: int, threshold: int, offset: int, *, inverted: bool = False) -> Band:
    """`bad` under the threshold, `good` from threshold + offset, `warn` between; for
    stress (`inverted`) on 100 − value (FR-33, #111)."""
    v = HIGH - value if inverted else value
    if v < threshold:
        return "bad"
    if v >= threshold + offset:
        return "good"
    return "warn"


def stored_month(state: BaseModel, month: int) -> MonthWellbeing | None:
    """Month `month`'s stored figures, or None if it has none."""
    return next((m for m in section(state, WellbeingSection).months if m.month == month), None)


def average_from_19(state: BaseModel) -> int | None:
    """The average score over the stored (closed) months from 19, rounded half up; None
    until month 19 is closed. A game from before Story 2.7 averages the months stored."""
    scores = [m.score for m in section(state, WellbeingSection).months if m.month >= AVERAGE_FROM]
    if not scores:
        return None
    return round_half_up(Fraction(sum(scores), len(scores)))


def year_average(state: BaseModel, month: int) -> int | None:
    """The average score over the stored (closed) months of `month`'s calendar year,
    rounded half up (rule 2); None when none of them is stored. While December is open it
    isn't stored yet, so the year end averages January-November (Story 4.1)."""
    first = month - (month - 1) % 12
    months = section(state, WellbeingSection).months
    scores = [m.score for m in months if first <= m.month <= month]
    if not scores:
        return None
    return round_half_up(Fraction(sum(scores), len(scores)))
