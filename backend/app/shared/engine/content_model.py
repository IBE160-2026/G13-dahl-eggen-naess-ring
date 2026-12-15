"""The content model (AD-7): game figures, fixed lists and events. Pure (AD-1).

`shared/content/` reads the YAML in `content/` into these models; the engine reads
them and nothing else. Every model forbids unknown keys and validates strictly, so
an amount is an `int` and never a float, a string or a bool. Rates and weights are
`Decimal`, read only from quoted strings (AD-6). A field typed `Text` is Norwegian
game text, and a `SourceText` names where a figure comes from; the fingerprint
counts each only by its placeholder names, so a wording-only correction keeps a
version's fingerprint (NFR-4, AD-13).

The schema covers regular events, the fixed pengegave event (`type: gift`, Story 2.3),
`lists.yaml` with the six avatar looks (Story 2.4), the effect kinds (Story 2.5), the
room layers (Story 8.1) and the activity kinds (Story 4.5), the room states (Story 8.1),
the info messages (Story 5.1) with their arrivals (Story 5.2), the unexpected expenses
with their kinds (Story 3.5), and the texts of kinds `start`, `avatar`, `gift`, `event`,
`result`, `hub`, `wellbeing`, `money`, `year_end`, `teaser`, `recap`, `phone`, `explain`
and `ending` (`wellbeing` since Story 2.7, `money` since Story 3.1, `year_end` and `teaser`
since Story 4.1, `recap` since Story 4.3, `phone` since Story 5.1, `ending` since Story
4.4, `explain` since Story 9.1, with a `system.<name>` text for every rule in
`ledger.SYSTEM_CAUSES`; PRD addendum «Event schema», «Room state schema», «Message
schema», «Unexpected expense schema», «Fixed lists», «Text schema»).
Config holds the FR-18 age unlock table (`unlock_table`, Story 4.1). The open options
(`options/`, Story 5.4, PRD addendum «Open option schema») are items keyed by their FR-18
option name. The basic activities (`activities/`, Story 6.1, PRD addendum «Activity
schema») are keyed by id, with their kinds in `lists.yaml`. The crisis events (`type: crisis`,
Story 7.7, PRD addendum «Crisis event schema») are events too, checked by their own model.
The card warning, invitation activities, the other message kinds and the other text kinds
come with the stories that use them.

An option's effects are typed data (Story 2.5): `{kind, ...params}` in YAML, read as an
`EffectRef`. The kind's handler is registered in the kernel by the slice `lists.yaml`
names as its owner, and its `ParamModel` (a subclass of `EffectParams`) types the
params. The content model can't see the kernel, so `parse` leaves the params as written
and `shared/content/check.py` types them; the rules that need typed params (a free
option, a source for amounts, one effect per exclusive key) are checked there.
"""

import re
import types
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal, Self, Union, cast, get_args, get_origin

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)
from pydantic.fields import FieldInfo

from app.shared.engine.format import render
from app.shared.engine.ledger import SYSTEM_CAUSES

# --- text markers -----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TextMarker:
    """Marks a text field. `game` texts fall under the year and month-name rule (AD-7)."""

    game: bool


Text = Annotated[str, TextMarker(game=True), StringConstraints(min_length=1)]
SourceText = Annotated[str, TextMarker(game=False), StringConstraints(min_length=1)]


def text_marker(field: FieldInfo) -> TextMarker | None:
    """The field's text marker, also through `Text | None`; None for a non-text field."""
    for item in field.metadata:
        if isinstance(item, TextMarker):
            return item
    annotation = field.annotation
    if get_origin(annotation) in (Union, types.UnionType):
        for arg in get_args(annotation):
            for item in getattr(arg, "__metadata__", ()):
                if isinstance(item, TextMarker):
                    return item
    return None


# --- exact numbers ------------------------------------------------------------------


def _decimal_from_string(value: Any) -> Any:
    """Rates and weights are written as quoted strings; a float never becomes one (AD-6)."""
    if isinstance(value, Decimal):
        return value
    if not isinstance(value, str):
        raise ValueError('write a rate or weight as a quoted string, such as "0.40"')
    try:
        result = Decimal(value)
    except ArithmeticError:
        raise ValueError(f"{value!r} is not a decimal number") from None
    if not result.is_finite():
        raise ValueError(f"{value!r} is not a finite decimal number")
    return result


Rate = Annotated[Decimal, BeforeValidator(_decimal_from_string)]


class ContentModel(BaseModel):
    """Strict, frozen and closed: unknown keys and coerced types fail."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


# --- names --------------------------------------------------------------------------

Name = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$")]
EventId = Annotated[str, StringConstraints(pattern=r"^E-[0-9]{3,}$")]
TextId = Annotated[str, StringConstraints(pattern=r"^T-[0-9]{3,}$")]
RoomStateId = Annotated[str, StringConstraints(pattern=r"^R-[0-9]{3,}$")]
MessageId = Annotated[str, StringConstraints(pattern=r"^M-[0-9]{3,}$")]
# An unexpected expense (Story 3.5): `U-` and three or more digits.
ExpenseId = Annotated[str, StringConstraints(pattern=r"^U-[0-9]{3,}$")]
# An activity (Story 6.1): `A-` and three or more digits.
ActivityId = Annotated[str, StringConstraints(pattern=r"^A-[0-9]{3,}$")]
# A text's key: a name, or a name and a sub-name (`goal_name.save_big`).
TextKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)?$")]
# An avatar look: `look-1`..`look-6`, in the order of DESIGN's `scene-look-N-*` tokens.
LookId = Annotated[str, StringConstraints(pattern=r"^look-[1-6]$")]
LOOK_COUNT = 6
Lk20Code = Annotated[str, StringConstraints(pattern=r"^([A-Z]{3}[0-9]{2}-[0-9]{2}|none)$")]
NO_LK20 = "none"
# A «Forenklet» disclosure (FR-40, Story 9.3): its D-number from the brief's addendum,
# `D1`-`D26`. The id keeps its meaning across library versions, since the account's seen
# record (`seen_disclosures`) stores it.
DisclosureId = Annotated[str, StringConstraints(pattern=r"^D([1-9]|1[0-9]|2[0-6])$")]
DISCLOSURE_IDS: tuple[str, ...] = tuple(f"D{n}" for n in range(1, 27))

MIN_AGE_MONTHS = 15 * 12
MAX_AGE_MONTHS = 19 * 12 + 11
_AGE = re.compile(r"^([0-9]{1,2})y([0-9]{1,2})m$")


def _unique(values: list[str], what: str) -> None:
    seen: set[str] = set()
    for value in values:
        if value in seen:
            raise ValueError(f"{what} {value!r} is listed twice")
        seen.add(value)


# --- config -------------------------------------------------------------------------

FigureStatus = Literal["sourced", "assumption", "tuning", "partly_sourced", "settled"]
LifeGoal = Literal["save_big", "debt_free", "experience"]
# Rule 16's spending levels (Story 3.3): low, normal (the default) and high.
SpendingLevel = Literal["low", "normal", "high"]
# Family's answers when the player asks for help (FR-27, Story 7.4): lend all of what is
# asked, lend part of it, give part of it, only advice, or no.
FamilyHelpKind = Literal["lend_all", "lend_part", "gift", "advice", "no"]


class Figure[T](ContentModel):
    """One game figure with its Rule Set v1 parameter row, source and date (AD-7)."""

    value: T
    rule_set_row: SourceText
    source: SourceText
    seen: date
    status: FigureStatus


class WellbeingWeights(ContentModel):
    """Rule 12's weights for one life goal: calm (100 − stress), free time, social life."""

    calm: Rate
    free_time: Rate
    social: Rate

    @model_validator(mode="after")
    def _adds_up_to_one(self) -> Self:
        if self.calm + self.free_time + self.social != 1:
            raise ValueError("the three weights must add up to 1")
        if min(self.calm, self.free_time, self.social) < 0:
            raise ValueError("a weight can't be negative")
        return self


class WellbeingChanges(ContentModel):
    """Rule 12's monthly changes (FR-33: configuration, OQ-8). A rise adds `rise` stress
    and stops at `rise_stop`; a crisis adds `crisis_rise` with no stop; with no rise, stress
    falls by `fall`, not below `fall_floor`. Low and high spending move social life by
    `spending_social`; free time under `free_time_low` costs `free_time_social` social
    life; social life under `social_low` is a rise."""

    rise: int
    rise_stop: int
    crisis_rise: int
    fall: int
    fall_floor: int
    spending_social: int
    free_time_low: int
    free_time_social: int
    social_low: int

    @model_validator(mode="after")
    def _in_range(self) -> Self:
        for name, value in self:
            if not 0 <= value <= 100:
                raise ValueError(f"wellbeing change {name} must be 0-100")
        if self.fall_floor > self.rise_stop:
            raise ValueError("fall_floor can't be above rise_stop")
        return self


class ActivityLimits(ContentModel):
    """Rule 12's activity caps (FR-53, OQ-8): each activity effect within ±`each`, and a
    month's activities together within ±`total` on each part."""

    each: int
    total: int

    @model_validator(mode="after")
    def _in_range(self) -> Self:
        if not 0 <= self.each <= 100 or not 0 <= self.total <= 100:
            raise ValueError("activity limits must be 0-100")
        return self


# The FR-18 rows, in the PRD table's order of months (Story 4.1). Each has a `teaser`
# name and sentence in the library; Story 5.3 makes the options open from the same table.
UnlockOption = Literal[
    "savings_bsu",
    "part_time_job",
    "moped_licence",
    "moped",
    "summer_job",
    "part_time_job_after_school",
    "car_licence",
    "credit_card",
    "consumer_loan",
    "experience",
    "full_time_job",
]
UNLOCK_OPTIONS: tuple[str, ...] = get_args(UnlockOption)
FIRST_MONTH, LAST_GAME_MONTH = 1, 60
# The FR-18 rows that give a job (Story 6.3): both part-time rows give the same part-time
# job, and the full-time job replaces it. `JobOption` is the type of a job held.
JobOption = Literal["part_time_job", "part_time_job_after_school", "full_time_job"]
JOB_OPTIONS: tuple[JobOption, ...] = get_args(JobOption)
FULL_TIME_JOB: JobOption = "full_time_job"
assert set(JOB_OPTIONS) <= set(UNLOCK_OPTIONS)
# Story 6.4: the options `take_job` takes and the job view offers, the jobs and the summer
# job (FR-18 row `summer_job`, taken in an offer month and paid in the July after it).
WorkOption = Literal["part_time_job", "part_time_job_after_school", "full_time_job", "summer_job"]
WORK_OPTIONS: tuple[WorkOption, ...] = get_args(WorkOption)
SUMMER_JOB: WorkOption = "summer_job"
assert set(WORK_OPTIONS) == {*JOB_OPTIONS, SUMMER_JOB} and set(WORK_OPTIONS) <= set(UNLOCK_OPTIONS)
# Story 8.3: the moped (FR-18 row `moped`) is bought with `belongings`' own `buy_moped`, since
# rule 14 gives it two prices (new and used) and an FR-18 row has one.
MOPED_OPTION: UnlockOption = "moped"
# Goal 3's big experience (FR-48, Story 5.4), whose ending line names the goal (D1 in the
# Epic 4 retro).
EXPERIENCE_OPTION: UnlockOption = "experience"
# The moped's choice records (kind `option` on `moped`): option 0 is a buy, option 1 a sale,
# which «Hvorfor?» and the ending name and explain as a sale (Story 8.3, PR #400 review), and
# option 2 a gift moped taken (Story 8.4), which the ending explains without a purchase.
MOPED_BUY_OPTION, MOPED_SELL_OPTION, MOPED_GIFT_OPTION = 0, 1, 2
# The ages the game covers (rule 11): 15 in month 1 to 19 in month 60.
FIRST_AGE, LAST_AGE = 15, 19
# Grunnskole ends with month 18 (rule 11): its weekly hour limit is the school one.
GRUNNSKOLE_LAST = 18
# The player's age in whole years in month 18, grunnskole's last (Story 6.7).
GRUNNSKOLE_LAST_AGE = 16


class UnlockRow(ContentModel):
    """One row of the FR-18 age unlock table: the option, the game month it opens (rule
    11), the age it opens at, the config figure that holds its price (none for a row with
    no price), and the life goal it is for (none: every goal).

    Story 5.3 adds the months its offer message arrives (`offers`, FR-18 «Offer message»,
    in order; empty for a row with none) and the last month it can be taken (`closes`;
    none: to the end of the life). An offer month may come before `month`: the full-time
    job is offered in 54 and starts in 55. Only `unlocks.py` reads the months.
    """

    option: UnlockOption
    month: int
    age: int
    price: Name | None = None
    goal: LifeGoal | None = None
    offers: list[int] = []
    closes: int | None = None

    @model_validator(mode="after")
    def _in_range(self) -> Self:
        if not FIRST_MONTH <= self.month <= LAST_GAME_MONTH:
            raise ValueError("an unlock row's month must be 1-60")
        if not 15 <= self.age <= 20:
            raise ValueError("an unlock row's age must be 15-20")
        # Month 1 opens with the start, never the selection step, so no offer arrives then.
        if not all(FIRST_MONTH < month <= LAST_GAME_MONTH for month in self.offers):
            raise ValueError(
                "an unlock row's offer months must be 2-60 (month 1 has no selection step)"
            )
        if self.offers != sorted(set(self.offers)):
            raise ValueError("an unlock row's offer months must be distinct and in order")
        if self.closes is not None:
            if not self.month <= self.closes <= LAST_GAME_MONTH:
                raise ValueError("an unlock row's closes must be from its month to 60")
            if any(month > self.closes for month in self.offers):
                raise ValueError("an unlock row's offer month can't be after its closes")
        return self


class HourlyWageRate(ContentModel):
    """One row of rule 10's hourly wage table (Story 6.3): the rate from `from_age` (the
    player's age in whole years) until the next row's age, in kroner as a quoted decimal
    with at most two decimals."""

    from_age: int
    rate: Rate

    @model_validator(mode="after")
    def _in_range(self) -> Self:
        if not FIRST_AGE <= self.from_age <= LAST_AGE:
            raise ValueError("an hourly rate's from_age must be an age the game covers, 15-19")
        if self.rate <= 0:
            raise ValueError("an hourly rate must be above 0")
        # Whole øre: the job view shows the rate with two decimals and never rounds it.
        if self.rate != self.rate.quantize(Decimal("0.01")):
            raise ValueError("an hourly rate must be in whole øre, at most two decimals")
        return self


# Story 6.7: the employer's one-off shifts (FR-47, PRD addendum «One-off shift schema»), by
# id, as the jobs are by option: their hours and ages are config (`one_off_shifts`), their
# names `work` texts `shift.<id>`. A shift isn't in `library/shifts/` because that folder
# needs the loader and the content check (`shared/content`), which Story 6.7 left alone.
ShiftId = Literal["stocktaking", "evening_shift", "restocking", "campaign_shift"]
SHIFT_IDS: tuple[ShiftId, ...] = get_args(ShiftId)


class OneOffShift(ContentModel):
    """One of the employer's one-off shifts (Story 6.7): its id, its hours as a quoted
    decimal (above 0, at most two decimals), and the ages in whole years it is offered at,
    `from_age` to `to_age`, within 15-19."""

    id: ShiftId
    hours: Rate
    from_age: int
    to_age: int

    @model_validator(mode="after")
    def _in_range(self) -> Self:
        if not FIRST_AGE <= self.from_age <= self.to_age <= LAST_AGE:
            raise ValueError("a one-off shift's ages must be 15-19, from_age <= to_age")
        if self.hours <= 0 or self.hours != self.hours.quantize(Decimal("0.01")):
            raise ValueError("a one-off shift's hours must be above 0, at most two decimals")
        return self

    def offered_at(self, age: int) -> bool:
        """Whether the shift is offered at `age` (whole years)."""
        return self.from_age <= age <= self.to_age


class AgeRate(ContentModel):
    """One row of an age table of shares (Story 6.5): the share from `from_age` (the
    player's age in whole years) until the next row's age, a quoted decimal from 0 up to 1.
    Rule 3's trygdeavgift is 5.1 % at 15-16 and 7.6 % from 17."""

    from_age: int
    rate: Rate

    @model_validator(mode="after")
    def _in_range(self) -> Self:
        if not FIRST_AGE <= self.from_age <= LAST_AGE:
            raise ValueError("an age rate's from_age must be an age the game covers, 15-19")
        if not 0 <= self.rate < 1:
            raise ValueError("an age rate must be a share from 0 up to 1")
        return self


class ConfigFigures(ContentModel):
    """`content/config/vN/figures.yaml`. Every field is required: no figure has a default."""

    # Calendar and months (rule 11, FR-46a).
    start_year: Figure[int]
    active_months: Figure[list[int]]
    # Pengegave (FR-11).
    pengegave_min: Figure[int]
    pengegave_max: Figure[int]
    pengegave_step: Figure[int]
    # Wellbeing (rule 12, FR-33).
    wellbeing_start_stress: Figure[int]
    wellbeing_start_social: Figure[int]
    wellbeing_weights: Figure[dict[LifeGoal, WellbeingWeights]]
    wellbeing_threshold: Figure[int]
    wellbeing_band_offset: Figure[int]
    wellbeing_changes: Figure[WellbeingChanges]
    wellbeing_activity_limits: Figure[ActivityLimits]
    # Prices the starter events cite.
    price_music_streaming: Figure[int]
    price_video_streaming: Figure[int]
    price_canteen_lunch: Figure[int]
    # Story 8.8: a graphing calculator for maths (E-284).
    price_graphing_calculator: Figure[int]
    price_phone_screen: Figure[int]
    price_gym_month: Figure[int]
    price_gym_month_no_binding: Figure[int]
    price_arena_concert: Figure[int]
    price_festival_day: Figure[int]
    price_festival_pass: Figure[int]
    price_cinema: Figure[int]
    price_bowling: Figure[int]
    price_shopping_trip: Figure[int]
    # Story 8.6: the year-1 events' prices (E-205, E-207, E-208).
    price_used_console_bid: Figure[int]
    price_dugnad_buyout: Figure[int]
    price_game_currency: Figure[int]
    # Story 8.7: the year-2 events' prices (E-245, E-246).
    price_used_clothes_sold: Figure[int]
    price_skin_care_set: Figure[int]
    # Fiks #488: the every-age pairs' prices (E-383, E-387).
    price_bike_tube_repair: Figure[int]
    price_gift_share: Figure[int]
    # The basic activities' prices (Story 6.1, activity catalogue v1, #57); the gym's is
    # `price_gym_month` above.
    price_swimming_pool: Figure[int]
    price_cafe: Figure[int]
    price_football_training: Figure[int]
    # The invitation activities' prices (Story 6.2, activity catalogue v1, #57) that no
    # event cites above.
    price_club_concert: Figure[int]
    price_pizza_evening: Figure[int]
    price_burger: Figure[int]
    price_football_match: Figure[int]
    price_escape_room: Figure[int]
    price_cabin_trip: Figure[int]
    # Fiks #488: the alpine day pass (invitation activity A-031).
    price_ski_day_pass: Figure[int]
    # Story 8.8: an amusement park day ticket online or at the gate (E-281).
    price_amusement_park_online: Figure[int]
    price_amusement_park_gate: Figure[int]
    # Prices the pengegave's purchases cite (FR-11, Story 2.3).
    price_phone_new: Figure[int]
    price_phone_newest: Figure[int]
    # Story 8.7: a used phone a few models old (E-243), bought from a private seller.
    price_phone_used: Figure[int]
    price_clothes_wardrobe: Figure[int]
    price_language_trip: Figure[int]
    price_gaming_pc: Figure[int]
    # The licence prices the FR-18 table cites (Story 4.1). The moped licence's price is
    # its three parts' sum (Story 8.2, FR-28): driving lessons, the mandatory course
    # (trafikalt grunnkurs and the basic moped course), and the licence with its fees;
    # `_in_range` checks that they add up to it.
    price_moped_licence: Figure[int]
    price_car_licence: Figure[int]
    # The FR-18 age unlock table (Story 4.1): the year end's teaser, `/aaret` (4.2) and
    # the options' opening (5.3) read it.
    unlock_table: Figure[list[UnlockRow]]
    # Life goals (rule 13, FR-9): each goal's target.
    goal_target_save_big: Figure[int]
    goal_buffer_debt_free: Figure[int]
    experience_price: Figure[int]
    # Interest (rule 2, FR-22, Story 3.1): yearly rates, credited monthly.
    savings_interest_rate: Figure[Rate]
    bsu_interest_rate: Figure[Rate]
    # Messages (FR-55, Story 5.2): the most new messages a month (offers and the event
    # copy don't count), the most info messages among them, and the interest earned so
    # far that the one savings-interest message waits for (sent once it is above it).
    messages_per_month: Figure[int]
    info_messages_per_month: Figure[int]
    interest_message_threshold: Figure[int]
    # The most invitations among the month's new messages (Story 6.2, FR-55): 0 up to
    # `messages_per_month`.
    invitations_per_month: Figure[int]
    # The BSU deduction (rule 9, Story 3.2): the deposits counted per calendar year, and
    # the share of them deducted from the year's tax. Rule 9's 300 000 kr lifetime cap
    # is left out: five years at the yearly cap can never reach it.
    bsu_yearly_cap: Figure[int]
    bsu_deduction_rate: Figure[Rate]
    # Costs and spending (rules 14 and 16, Story 3.3): the age the player pays their own
    # mobile and transport from, the two monthly prices, and each spending level's share
    # of the wage after tax.
    own_bills_age: Figure[int]
    cost_mobile: Figure[int]
    cost_transport_ticket: Figure[int]
    spending_shares: Figure[dict[SpendingLevel, Rate]]
    # Unexpected expenses (FR-24, Story 3.5): how many a game year draws (Rule Set
    # «Unexpected expenses»), and the moped expenses' prices (Rule Set «Moped service»,
    # «Moped repairs»); the phone screen's is `price_phone_screen` above.
    unexpected_expenses_per_year: Figure[int]
    # Jobs and wages (rule 10, FR-20, FR-47, Story 6.3): each job's weekly hours (Rule Set
    # «Job hours»), the hourly rate by age, and the weekly hour limits in grunnskole (months
    # 1-18) and after it. Evenings (Rule Set «Activity slots», FR-52): the free time per
    # evening and the most evenings a month; at least 1.
    job_weekly_hours: Figure[dict[JobOption, Rate]]
    hourly_wage_rates: Figure[list[HourlyWageRate]]
    # Story 8.6: one evening's babysitting for a neighbour (E-206), paid once, not a wage.
    pay_babysitting_evening: Figure[int]
    # Fiks #488: a week's cat-sitting for a neighbour (E-381), paid once, not a wage.
    pay_cat_sitting_week: Figure[int]
    # Story 8.7: one Saturday's work as extra help in a shop (E-247), paid once, not a wage.
    pay_extra_help_day: Figure[int]
    weekly_hours_limit_school: Figure[int]
    weekly_hours_limit: Figure[int]
    evening_free_time_divisor: Figure[int]
    evenings_max: Figure[int]
    # The summer job's hours in its July (rule 10, FR-20, Story 6.4; Rule Set worked
    # example 1): above 0, cut to the monthly cap that month's job hours leave.
    summer_job_hours: Figure[Rate]
    # Hours offers and extra shifts (rule 10, FR-47, FR-55, Story 6.6; Rule Set «Hours
    # offers», «Employer extra-shift offers»): an hours offer's step in hours a week (2) and
    # the floor no offer goes below (4); the extra shifts' hours a week (4) and months (3),
    # and the chance per in-game year that the employer offers them (a share from 0 to 1).
    hours_offer_step: Figure[Rate]
    hours_floor: Figure[Rate]
    extra_shift_hours: Figure[Rate]
    extra_shift_months: Figure[int]
    extra_shift_chance: Figure[Rate]
    # One-off shifts (FR-47, Story 6.7; Rule Set «One-off shifts», worked example 29): the
    # employer's shifts (id, hours, ages), and how many are offered a month (up to 2).
    one_off_shifts: Figure[list[OneOffShift]]
    one_off_shifts_per_month: Figure[int]
    # Tax (rule 3, FR-21, Story 6.5; Rule Set «Tax 2026», Skatteetaten satser 2026):
    # trygdeavgift's rate by age and its lower limit, above which it is never more than
    # `trygdeavgift_cap_rate` of the income over the limit; the minstefradrag's share and
    # most; the personfradrag; the income tax rate; trinnskatt step 1's threshold and rate.
    trygdeavgift_rates: Figure[list[AgeRate]]
    trygdeavgift_lower_limit: Figure[int]
    trygdeavgift_cap_rate: Figure[Rate]
    minstefradrag_rate: Figure[Rate]
    minstefradrag_max: Figure[int]
    personfradrag: Figure[int]
    # Rule 8's crisis (Story 7.5; Rule Set «Crisis cooldown», «Crisis debt floor»): the
    # months after a crisis month in which no new one starts (month 60 excepted) and the
    # debt trigger's floor in kroner.
    crisis_cooldown_months: Figure[int]
    crisis_debt_floor: Figure[int]
    # Rule Set «Debt and loan multiplier» (#433): one figure, how many times the 3-month
    # average wage both rule 8's debt line (Story 7.5) and the consumer loan's cap (rule 4,
    # Story 7.3, before other debt but family loans is taken off) are.
    debt_and_loan_multiplier: Figure[int]
    # The credit card (rule 5, FR-26, Story 7.1): the limit, fixed for the playthrough
    # (NOK 5,000-10,000), the yearly rate, the minimum's share of the balance and its
    # floor, and the fixed payment's step.
    card_limit: Figure[int]
    card_interest_rate: Figure[Rate]
    card_minimum_rate: Figure[Rate]
    card_minimum_floor: Figure[int]
    card_fixed_step: Figure[int]
    # The payment plan (rule 15, FR-32b, Story 7.8): the months a crisis month's plan splits
    # the whole card balance over, at the card's rate.
    payment_plan_term: Figure[int]
    # Family help (rule 4, FR-27, Story 7.4): how the 100 outcomes of the answer's draw
    # are shared out over family's answers, the share of what is asked that a part loan or
    # a gift is, and the instalments of a family loan asked for outside an event (the card
    # warning, and later a crisis), where no option sets them.
    family_help_odds: Figure[dict[FamilyHelpKind, int]]
    family_help_part_share: Figure[Rate]
    family_loan_months: Figure[int]
    # Story 8.8: what mum pays once for the chores deal (E-288), not a wage.
    pay_chores_deal: Figure[int]
    # The consumer loan (rule 4, FR-25, Story 7.3): the yearly rate of its annuity, the terms
    # in months, and the smallest loan and the step amounts are picked in. Its cap's
    # multiplier is `debt_and_loan_multiplier` above.
    consumer_loan_rate: Figure[Rate]
    consumer_loan_terms: Figure[list[int]]
    consumer_loan_min: Figure[int]
    consumer_loan_step: Figure[int]
    income_tax_rate: Figure[Rate]
    trinnskatt_threshold: Figure[int]
    trinnskatt_rate: Figure[Rate]
    price_moped_service: Figure[int]
    price_moped_tyre: Figure[int]
    price_moped_brake_pads: Figure[int]
    price_moped_drive_belt: Figure[int]
    # The moped licence's three parts (Story 8.2), after the moped's repairs as in
    # `figures.yaml`; they add up to `price_moped_licence`.
    price_moped_licence_lessons: Figure[int]
    price_moped_licence_course: Figure[int]
    price_moped_licence_fees: Figure[int]
    # The moped (rule 14, Story 8.3), after the licence's parts as in `figures.yaml`: the two
    # prices (new and used, the start value), the yearly insurance (charged monthly as
    # `round(year / 12)`), the fuel in each of `moped_fuel_months` (calendar months 1-12),
    # the yearly depreciation and the floor as shares of the start value, and the parents'
    # insurance share: drawn once at the first moped with `moped_parents_insurance_chance`,
    # they then pay `moped_parents_insurance_share` of it. `_moped_ok` checks the ranges.
    price_moped_new: Figure[int]
    price_moped_used: Figure[int]
    cost_moped_insurance_year: Figure[int]
    cost_moped_fuel: Figure[int]
    moped_fuel_months: Figure[list[int]]
    moped_depreciation_rate: Figure[Rate]
    moped_value_floor: Figure[Rate]
    # #423 (decided 2026-12-11): a bought moped sold in its buying month loses a share of its
    # price drawn between these two when it is bought.
    moped_same_month_loss_min: Figure[Rate]
    moped_same_month_loss_max: Figure[Rate]
    moped_parents_insurance_chance: Figure[Rate]
    moped_parents_insurance_share: Figure[Rate]
    # The gift moped (Story 8.4, FR-29, FR-55): the chance per in-game year that the drawn
    # offer M-081 comes, which its arrival names (`DrawnOfferArrival.chance`).
    gift_moped_chance: Figure[Rate]
    # The car (Story 8.5, FR-30): the fuel a borrowed month costs (on top of the ticket or
    # the moped), and the chance the family gives the car licence when its FR-18 row opens
    # (drawn once, stored). `_moped_ok` checks the ranges.
    cost_car_fuel: Figure[int]
    car_licence_gift_chance: Figure[Rate]
    # The content check's minimum of invitations whose age range covers each in-game year
    # (FR-17, Story 8.11); right after the moped's figures, as in `figures.yaml`.
    check_min_invitations_per_year: Figure[int]
    # The content check's minimums (FR-17, FR-58).
    check_min_regular_events: Figure[int]
    check_min_events_per_year: Figure[int]
    check_min_boomerang_pairs: Figure[int]

    @model_validator(mode="after")
    def _in_range(self) -> Self:
        months = self.active_months.value
        if not months or months != sorted(set(months)) or not all(1 <= m <= 12 for m in months):
            raise ValueError("active_months must be distinct calendar months 1-12, in order")
        # Never more than two quiet months in a row, also over the turn of the year (FR-46).
        gaps = [b - a - 1 for a, b in zip(months, [*months[1:], months[0] + 12], strict=True)]
        if max(gaps) > 2:
            raise ValueError("active_months leave more than two quiet months in a row")
        if self.start_year.value < 1:
            raise ValueError("start_year must be 1 or more")
        low, high, step = (
            self.pengegave_min.value,
            self.pengegave_max.value,
            self.pengegave_step.value,
        )
        if not (0 < low <= high) or step <= 0 or (high - low) % step:
            raise ValueError("the pengegave needs 0 < min <= max and a step that divides max − min")
        for name in ("wellbeing_start_stress", "wellbeing_start_social", "wellbeing_threshold"):
            if not 0 <= getattr(self, name).value <= 100:
                raise ValueError(f"{name} must be 0-100")
        offset = self.wellbeing_band_offset.value
        if offset < 1 or self.wellbeing_threshold.value + offset > 100:
            raise ValueError("wellbeing_band_offset must be >= 1, and threshold + offset <= 100")
        for name in ("goal_target_save_big", "goal_buffer_debt_free", "experience_price"):
            if getattr(self, name).value < 1:
                raise ValueError(f"{name} must be 1 or more")
        for name in ("savings_interest_rate", "bsu_interest_rate"):
            if not 0 <= getattr(self, name).value < 1:
                raise ValueError(f"{name} must be a yearly rate from 0 up to 1")
        if self.messages_per_month.value < 1:
            raise ValueError("messages_per_month must be 1 or more")
        if not 0 <= self.info_messages_per_month.value <= self.messages_per_month.value:
            raise ValueError("info_messages_per_month must be 0 up to messages_per_month")
        if not 0 <= self.invitations_per_month.value <= self.messages_per_month.value:
            raise ValueError("invitations_per_month must be 0 up to messages_per_month")
        if self.interest_message_threshold.value < 0:
            raise ValueError("interest_message_threshold can't be negative")
        if self.bsu_yearly_cap.value < 1:
            raise ValueError("bsu_yearly_cap must be 1 or more")
        if not 0 <= self.bsu_deduction_rate.value < 1:
            raise ValueError("bsu_deduction_rate must be a share from 0 up to 1")
        if not 15 <= self.own_bills_age.value <= 20:
            raise ValueError("own_bills_age must be an age the game covers, 15-20")
        for name in ("cost_mobile", "cost_transport_ticket"):
            if getattr(self, name).value < 0:
                raise ValueError(f"{name} can't be negative")
        shares = self.spending_shares.value
        if set(shares) != set(get_args(SpendingLevel)):
            raise ValueError("spending_shares needs one share per spending level")
        if not all(0 <= share <= 1 for share in shares.values()):
            raise ValueError("each spending share must be from 0 to 1")
        # At most one in each month of a year but January of the first (FR-24).
        if not 0 <= self.unexpected_expenses_per_year.value <= 11:
            raise ValueError("unexpected_expenses_per_year must be 0-11")
        self._work_ok()
        self._offers_ok()
        self._tax_ok()
        self._card_ok()
        self._family_ok()
        self._crisis_ok()
        self._loan_ok()
        if set(self.wellbeing_weights.value) != set(get_args(LifeGoal)):
            raise ValueError("wellbeing_weights needs one entry per life goal")
        self._unlock_table_ok()
        self._licence_parts_ok()
        self._moped_ok()
        for name, figure in self:
            if name.startswith("price_") and figure.value < 0:
                raise ValueError(f"{name} can't be negative")
            if name.startswith("check_min_") and figure.value < 1:
                raise ValueError(f"{name} must be 1 or more")
        return self

    def _work_ok(self) -> None:
        """Story 6.3: every job has hours above 0, within the weekly limit of the first
        month it can start in; the wage table starts at 15 with its ages in order; the
        limits are hours a week (the school limit not above the other); the evening
        figures are 1 or more. Story 6.4: the summer job's hours are above 0 and within the
        monthly cap of each July it can be taken for."""
        hours = self.job_weekly_hours.value
        if set(hours) != set(JOB_OPTIONS):
            raise ValueError("job_weekly_hours needs the hours of every job option")
        if not all(0 < value <= 168 for value in hours.values()):
            raise ValueError("a job's weekly hours must be above 0 and at most 168")
        ages = [row.from_age for row in self.hourly_wage_rates.value]
        if not ages or ages[0] != FIRST_AGE or ages != sorted(set(ages)):
            raise ValueError("hourly_wage_rates must start at age 15, with distinct ages in order")
        school, limit = self.weekly_hours_limit_school.value, self.weekly_hours_limit.value
        if not 1 <= school <= limit <= 168:
            raise ValueError(
                "the weekly hour limits must be 1-168, the school limit not above the other"
            )
        # A job taken in the first month its row is open (`unlocks.opens_at`: its month, or
        # its first offer month when that comes earlier) starts the month after, its
        # earliest start, and the limit only grows: its hours must fit the limit of that
        # month (rule 10), so `take_job` never refuses a job its unlock row has opened.
        for row in self.unlock_table.value:
            if row.option in hours:
                opens = min(row.month, *row.offers) if row.offers else row.month
                start_limit = school if opens + 1 <= GRUNNSKOLE_LAST else limit
                if hours[cast("JobOption", row.option)] > start_limit:
                    raise ValueError(
                        f"job_weekly_hours: {row.option} is over the weekly limit of the "
                        "month it can start in"
                    )
        for name in ("evening_free_time_divisor", "evenings_max"):
            if getattr(self, name).value < 1:
                raise ValueError(f"{name} must be 1 or more")
        # Story 6.4: the summer job's hours fit the monthly cap of each July it can be
        # taken for (the month after each offer month; rule 10's cap is the weekly limit
        # × 52 / 12, rounded down), so with no other job it is never cut.
        summer = self.summer_job_hours.value
        if summer <= 0:
            raise ValueError("summer_job_hours must be above 0")
        for row in self.unlock_table.value:
            if row.option == SUMMER_JOB:
                for offer in row.offers:
                    weekly = school if offer + 1 <= GRUNNSKOLE_LAST else limit
                    if summer > weekly * 52 // 12:
                        raise ValueError(
                            "summer_job_hours is over the monthly cap of a July it can be taken for"
                        )

    def _offers_ok(self) -> None:
        """Story 6.6: an hours offer's step and the extra shifts' hours are above 0, the
        floor is above 0 and not above any job's weekly hours (so asking for fewer can be
        answered from the first hours), the extra shifts run at least a month, and the
        yearly chance is a share from 0 to 1."""
        for name in ("hours_offer_step", "hours_floor", "extra_shift_hours"):
            if getattr(self, name).value <= 0:
                raise ValueError(f"{name} must be above 0")
        if any(self.hours_floor.value > hours for hours in self.job_weekly_hours.value.values()):
            raise ValueError("hours_floor can't be above a job's weekly hours")
        if self.extra_shift_months.value < 1:
            raise ValueError("extra_shift_months must be 1 or more")
        if not 0 <= self.extra_shift_chance.value <= 1:
            raise ValueError("extra_shift_chance must be a share from 0 to 1")
        self._shifts_ok()

    def _shifts_ok(self) -> None:
        """Story 6.7: the one-off shifts have distinct ids, and each fits alone under rule
        10's monthly cap at every age it is offered at (the grunnskole cap, the smaller, for
        a shift offered at 15 or 16: grunnskole ends at 16 in month 18); at least one is
        offered a month."""
        ids = [shift.id for shift in self.one_off_shifts.value]
        if len(ids) != len(set(ids)):
            raise ValueError("one_off_shifts needs distinct ids")
        school, limit = self.weekly_hours_limit_school.value, self.weekly_hours_limit.value
        for shift in self.one_off_shifts.value:
            weekly = school if shift.from_age <= GRUNNSKOLE_LAST_AGE else limit
            if shift.hours > weekly * 52 // 12:
                raise ValueError(f"one_off_shifts: {shift.id} is over the monthly cap")
        if self.one_off_shifts_per_month.value < 1:
            raise ValueError("one_off_shifts_per_month must be 1 or more")

    def _tax_ok(self) -> None:
        """Story 6.5: rule 3's rates are shares from 0 up to 1, its amounts 0 or more, and
        the trygdeavgift table starts at 15 with its ages in order."""
        ages = [row.from_age for row in self.trygdeavgift_rates.value]
        if not ages or ages[0] != FIRST_AGE or ages != sorted(set(ages)):
            raise ValueError("trygdeavgift_rates must start at age 15, with distinct ages in order")
        for name in (
            "trygdeavgift_cap_rate",
            "minstefradrag_rate",
            "income_tax_rate",
            "trinnskatt_rate",
        ):
            if not 0 <= getattr(self, name).value < 1:
                raise ValueError(f"{name} must be a share from 0 up to 1")
        for name in (
            "trygdeavgift_lower_limit",
            "minstefradrag_max",
            "personfradrag",
            "trinnskatt_threshold",
        ):
            if getattr(self, name).value < 0:
                raise ValueError(f"{name} can't be negative")

    def _card_ok(self) -> None:
        """Story 7.1: the card's limit is NOK 5,000-10,000 (FR-26), its rates are shares
        from 0 up to 1, and the minimum's floor is 1 or more and not above the limit (rule
        5). The minimum's share is above a month's interest, so paying only the minimum
        always pays the card off. The fixed payment's step is 100 kr, as the texts say («i
        hele hundrelapper»), and the limit is a whole number of steps. The payment plan's
        term (Story 7.8, rule 15) is 1-36 months."""
        if not 5000 <= self.card_limit.value <= 10000:
            raise ValueError("card_limit must be 5000-10000 (FR-26)")
        for name in ("card_interest_rate", "card_minimum_rate"):
            if not 0 <= getattr(self, name).value < 1:
                raise ValueError(f"{name} must be a share from 0 up to 1")
        if not 1 <= self.card_minimum_floor.value <= self.card_limit.value:
            raise ValueError("card_minimum_floor must be 1 or more and not above card_limit")
        if self.card_minimum_rate.value * 12 <= self.card_interest_rate.value:
            raise ValueError("card_minimum_rate must be above a month's card interest")
        if self.card_fixed_step.value != 100:
            raise ValueError("card_fixed_step must be 100 (the texts say whole hundreds)")
        if self.card_limit.value % self.card_fixed_step.value:
            raise ValueError("card_limit must be a whole number of card_fixed_step")
        # Story 7.8 (rule 15): the payment plan's term, 1-36 months.
        if not 1 <= self.payment_plan_term.value <= 36:
            raise ValueError("payment_plan_term must be 1-36 months")

    def _family_ok(self) -> None:
        """Story 7.4: the answer's odds name every answer once, are 0 or more and add up
        to the draw's 100 outcomes; the part share is above 0 and below 1 (a part is less
        than all); a family loan runs 2-12 months (PRD addendum «Option fields»)."""
        odds = self.family_help_odds.value
        if set(odds) != set(get_args(FamilyHelpKind)):
            raise ValueError("family_help_odds needs one entry per family answer")
        if min(odds.values()) < 0 or sum(odds.values()) != 100:
            raise ValueError("family_help_odds must be 0 or more and add up to 100")
        if not 0 < self.family_help_part_share.value < 1:
            raise ValueError("family_help_part_share must be a share above 0 and below 1")
        if not 2 <= self.family_loan_months.value <= 12:
            raise ValueError("family_loan_months must be 2-12")

    def _crisis_ok(self) -> None:
        """Story 7.5 (rule 8): the cooldown is 0-12 months, the debt floor 0 kr or more, and
        the debt and loan multiplier (rule 8's debt line and rule 4's loan cap) 1 or more."""
        if not 0 <= self.crisis_cooldown_months.value <= 12:
            raise ValueError("crisis_cooldown_months must be 0-12")
        if self.crisis_debt_floor.value < 0:
            raise ValueError("crisis_debt_floor can't be negative")
        if self.debt_and_loan_multiplier.value < 1:
            raise ValueError("debt_and_loan_multiplier must be 1 or more")

    def _loan_ok(self) -> None:
        """Story 7.3: the loan's rate is a share from 0 up to 1, its terms are months in
        rising order with none twice, the smallest loan and the step are above 0 with the
        smallest a whole number of steps (the cap is rounded down to steps, so a cap at the
        smallest is a loan). The cap's multiplier is checked with the crisis figures."""
        if not 0 <= self.consumer_loan_rate.value < 1:
            raise ValueError("consumer_loan_rate must be a share from 0 up to 1")
        terms = self.consumer_loan_terms.value
        if not terms or terms[0] < 1 or terms != sorted(set(terms)):
            raise ValueError("consumer_loan_terms must be months from 1, rising, none twice")
        if self.consumer_loan_min.value < 1 or self.consumer_loan_step.value < 1:
            raise ValueError("consumer_loan_min and consumer_loan_step must be above 0")
        if self.consumer_loan_min.value % self.consumer_loan_step.value:
            raise ValueError("consumer_loan_min must be a whole number of consumer_loan_step")

    def _licence_parts_ok(self) -> None:
        """Story 8.2 (FR-28): the moped licence's three parts add up to its price, the
        FR-18 row's, so the teaser, `/aaret` and `take_option` charge what the parts say."""
        parts = (
            self.price_moped_licence_lessons.value
            + self.price_moped_licence_course.value
            + self.price_moped_licence_fees.value
        )
        if parts != self.price_moped_licence.value:
            raise ValueError(
                "price_moped_licence must be the sum of price_moped_licence_lessons, "
                "price_moped_licence_course and price_moped_licence_fees "
                f"(parts {parts}, price_moped_licence {self.price_moped_licence.value})"
            )

    def _moped_ok(self) -> None:
        """Story 8.3 (rule 14): the moped's running costs are 0 or more, its fuel months
        distinct calendar months 1-12 in order, and its rates shares from 0 to 1. Story 8.4
        adds the gift moped's chance per year, also from 0 to 1, and Story 8.5 the car's fuel
        (0 or more) and the car licence gift's chance (from 0 to 1)."""
        for name in ("cost_moped_insurance_year", "cost_moped_fuel", "cost_car_fuel"):
            if getattr(self, name).value < 0:
                raise ValueError(f"{name} can't be negative")
        months = self.moped_fuel_months.value
        if months != sorted(set(months)) or not all(1 <= m <= 12 for m in months):
            raise ValueError("moped_fuel_months must be distinct calendar months 1-12, in order")
        for name in (
            "moped_depreciation_rate",
            "moped_value_floor",
            "moped_same_month_loss_min",
            "moped_same_month_loss_max",
            "moped_parents_insurance_chance",
            "moped_parents_insurance_share",
            "gift_moped_chance",
            "car_licence_gift_chance",
        ):
            if not 0 <= getattr(self, name).value <= 1:
                raise ValueError(f"{name} must be a share from 0 to 1")
        if self.moped_same_month_loss_min.value > self.moped_same_month_loss_max.value:
            raise ValueError("moped_same_month_loss_min can't be above moped_same_month_loss_max")

    def _unlock_table_ok(self) -> None:
        rows = self.unlock_table.value
        _unique([row.option for row in rows], "unlock option")
        if [row.month for row in rows] != sorted(row.month for row in rows):
            raise ValueError("unlock_table rows must be in order of month")
        for row in rows:
            if row.price is None:
                continue
            figure = (
                getattr(self, row.price, None) if row.price in type(self).model_fields else None
            )
            if not isinstance(figure, Figure) or not isinstance(figure.value, int):
                raise ValueError(f"unlock_table: {row.option}'s price {row.price!r} isn't a figure")

    def unlock_price(self, row: UnlockRow) -> int | None:
        """The row's price in kroner, from the figure it names; None with no price."""
        return getattr(self, row.price).value if row.price is not None else None


class ConfigManifest(ContentModel):
    """`content/config/vN/manifest.yaml`."""

    frozen: bool
    fingerprint: str | None = None


# --- library ------------------------------------------------------------------------


class LibraryManifest(ContentModel):
    """`content/library/vN/manifest.yaml`: the config version it is built for (AD-7)."""

    config: Annotated[str, StringConstraints(pattern=r"^(test-)?v[1-9][0-9]*$")]
    frozen: bool
    fingerprint: str | None = None
    # The content check's size and variety gates that report instead of fail for this
    # frozen version (AD-7, Story 8.11). Only the freeze PR adds them, and they are in the
    # fingerprint; the check refuses an unknown id and a playtest-minimum gate.
    waived_gates: list[Name] = []

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _unique(self.waived_gates, "waived gate")
        return self


SenderKind = Literal["friend", "family", "employer", "bank"]
# The room has at most six layers, one per belonging (FR-34, UX-DR8).
ROOM_MAX_LAYERS = 6


class ListedFlag(ContentModel):
    name: Name
    # A derived flag mirrors a typed fact; content may require or block it, never set it (AD-16).
    derived: bool


class ListedSender(ContentModel):
    id: Name
    kind: SenderKind
    # The fictional name the phone shows.
    name: Text


class ListedLook(ContentModel):
    """One preset avatar look (FR-10): its id and the name a screen reader says."""

    id: LookId
    # The spoken name, «Blå genser»; the colour itself is DESIGN's `scene-look-N-*`.
    name: Text


class ListedActivityKind(ContentModel):
    """An activity kind (Story 4.5; Story 6.1 fills the list): its id, which an applied
    activity's choice record names, and the name the ending shows for a group of them
    (FR-42, «Konserter og arrangementer»)."""

    id: Name
    name: Text


# The ten money mechanisms (PRD glossary «Mechanism»), as `lists.yaml` lists them. The
# ending's tips are written per mechanism and sign (Story 4.5, FR-42), so the content check
# wants every listed mechanism to be one of these.
MECHANISMS: tuple[str, ...] = (
    "wages_and_hours",
    "tax",
    "saving_and_bsu",
    "fixed_costs",
    "consumer_loans",
    "credit_card",
    "unexpected_expenses",
    "family_help",
    "moped_and_licences",
    "everyday_spending",
)


class ListedDisclosure(ContentModel):
    """One row of «Om tallene» (Story 9.3): a disclosure's id and its short title
    («Skatt»); the text itself is `texts/` kind `disclosure`, key `d<n>`."""

    id: DisclosureId
    title: Text


class DisclosureGroup(ContentModel):
    """One theme of «Om tallene» (surface 27, UX-DR39): its name and its rows in order."""

    name: Text
    items: list[ListedDisclosure]


class ListedEffectKind(ContentModel):
    """An option effect kind and the slice that owns its handler (AD-21, Story 2.5)."""

    kind: Name
    owner: Name


class Lists(ContentModel):
    """`lists.yaml`: the names every schema refers to (PRD addendum «Fixed lists»)."""

    flags: list[ListedFlag]
    mechanisms: list[Name]
    senders: list[ListedSender]
    lk20_codes: list[Lk20Code]
    placeholders: list[Name]
    # Exactly six, `look-1`..`look-6` in order (FR-10, UX-DR37).
    looks: list[ListedLook]
    # Every effect kind an option may use, with the slice whose handler applies it.
    effect_kinds: list[ListedEffectKind]
    # The room's layers, one per belonging, in the order the room's text names them
    # (FR-34, Story 8.1); at most `ROOM_MAX_LAYERS`.
    room_layers: list[Name] = Field(default=[], max_length=ROOM_MAX_LAYERS)
    # The unexpected expenses' kinds (FR-24, Story 3.5); each expense names one.
    expense_kinds: list[Name] = []
    # The activities' kinds (FR-42, FR-53, Story 6.1); each activity names one by its id,
    # and the ending names a group of applied activities by its kind's name (Story 4.5).
    activity_kinds: list[ListedActivityKind] = []
    # «Om tallene»'s themes and each disclosure's short title (FR-40, Story 9.3), display
    # names like `senders`; the content check wants each of `DISCLOSURE_IDS` listed once.
    disclosure_groups: list[DisclosureGroup] = []

    @model_validator(mode="after")
    def _no_duplicates(self) -> Self:
        _unique([f.name for f in self.flags], "flag")
        _unique([k.kind for k in self.effect_kinds], "effect kind")
        _unique(self.mechanisms, "mechanism")
        _unique([s.id for s in self.senders], "sender")
        _unique(self.lk20_codes, "LK20 code")
        _unique(self.placeholders, "placeholder")
        _unique(self.room_layers, "room layer")
        _unique(self.expense_kinds, "expense kind")
        _unique([kind.id for kind in self.activity_kinds], "activity kind")
        _unique([group.name for group in self.disclosure_groups], "disclosure group")
        if NO_LK20 in self.lk20_codes:
            raise ValueError(f"{NO_LK20!r} isn't a code; events write it without listing it")
        ids = [look.id for look in self.looks]
        _unique(ids, "look")
        expected = [f"look-{n}" for n in range(1, LOOK_COUNT + 1)]
        if ids != expected:
            raise ValueError(f"looks must be exactly {expected}, in that order")
        return self

    @property
    def flag_names(self) -> set[str]:
        return {f.name for f in self.flags}

    @property
    def derived_flags(self) -> set[str]:
        return {f.name for f in self.flags if f.derived}


def age_months(age: str) -> int:
    """`"16y3m"` as months of age (195)."""
    match = _AGE.match(age)
    if match is None:
        raise ValueError(f"{age!r} is not an age like 15y0m")
    years, months = int(match.group(1)), int(match.group(2))
    if months > 11:
        raise ValueError(f"{age!r} has more than 11 months")
    return years * 12 + months


class AgeRange(ContentModel):
    """From and to as `"15y0m"` strings, within 15y0m-19y11m, from <= to."""

    from_: str = Field(alias="from")
    to: str

    @model_validator(mode="after")
    def _within_the_game(self) -> Self:
        low, high = age_months(self.from_), age_months(self.to)
        if not all(MIN_AGE_MONTHS <= age <= MAX_AGE_MONTHS for age in (low, high)):
            raise ValueError("an age range must lie within 15y0m-19y11m")
        if low > high:
            raise ValueError("an age range needs from <= to")
        return self

    @property
    def from_months(self) -> int:
        return age_months(self.from_)

    @property
    def to_months(self) -> int:
        return age_months(self.to)

    def covers_year(self, age: int) -> bool:
        """True when the range covers the whole year the player is `age` (from Ny0m to Ny11m)."""
        return self.from_months <= age * 12 and self.to_months >= age * 12 + 11


class Sender(ContentModel):
    """Who an event comes from, and the text of its copy in the phone (FR-54)."""

    id: Name
    text: Text


class DelayRange(ContentModel):
    min: int
    max: int

    @model_validator(mode="after")
    def _within_limits(self) -> Self:
        if not 2 <= self.min <= self.max <= 12:
            raise ValueError("a boomerang delay needs 2 <= min <= max <= 12")
        return self


class Boomerang(ContentModel):
    """A pair id and a role. The opener has the delay range in months."""

    pair: Name
    role: Literal["opener", "follow_up"]
    delay: DelayRange | None = None

    @model_validator(mode="after")
    def _delay_on_the_opener(self) -> Self:
        if self.role == "opener" and self.delay is None:
            raise ValueError("a boomerang opener needs a delay")
        if self.role == "follow_up" and self.delay is not None:
            raise ValueError("only the opener has a delay")
        return self


class SourceRef(ContentModel):
    """A parameter key in the named config, or a citation with the date it was seen."""

    param: Name | None = None
    citation: SourceText | None = None
    seen: date | None = None

    @model_validator(mode="after")
    def _one_form(self) -> Self:
        if self.param is not None:
            if self.citation is not None or self.seen is not None:
                raise ValueError("a source is a param, or a citation with seen, not both")
        elif self.citation is None or self.seen is None:
            raise ValueError("a source needs a param, or a citation and seen")
        return self


# The longest nickname (FR-1), and so the longest marker the mirror must fit.
MARKER_MAX_LENGTH = 16

WELLBEING_LIMIT = 20
WellbeingEffect = Annotated[int, Field(ge=-WELLBEING_LIMIT, le=WELLBEING_LIMIT)]


class EffectParams(ContentModel):
    """The base of every effect kind's `ParamModel` (AD-21, Story 2.5).

    A slice subclasses it for each kind it registers. The methods say what the shared
    content check and the result view need to know about any kind, so they never name
    a kind: the money it costs, the amounts it states, the flags it touches, and the
    result line it leaves. Every default is "nothing".
    """

    def money(self) -> int:
        """Signed whole kroner at the pick: negative is paid, positive is received."""
        return 0

    def cost(self) -> int:
        """Kroner the pick itself pays (never negative); affordability reads it."""
        return max(-self.money(), 0)

    def monthly_cost(self) -> int:
        """Kroner a month the effect starts (never negative); not paid at the pick."""
        return 0

    def amounts(self) -> list[tuple[str, int]]:
        """(param, kroner) for every amount it states, for the cited-param check."""
        return []

    def changed_flag(self) -> str | None:
        """The content flag it sets or clears, checked against `lists.yaml`."""
        return None

    def derived_flags_changed(self) -> frozenset[str]:
        """The derived flags its handler changes by writing its owner's typed state
        (Story 8.2: `licence` makes `has_moped_licence` true). Content never names them:
        they follow from the handler (AD-16). The room reads them next to
        `changed_flag()`, and the content check wants each to be a derived flag in
        `lists.yaml`."""
        return frozenset()

    def flags_set(self) -> frozenset[str]:
        """The flags it sets, for the boomerang rule."""
        return frozenset()

    def exclusive_key(self) -> str | None:
        """An option has at most one effect per key («money», «the flag x»), so the
        effects' `possible` checks on the state before the option hold together."""
        return None

    def result_line(self) -> tuple[str, int] | None:
        """(line kind, signed kroner) of the line it adds to the result, if any."""
        return None

    def result_text(self) -> str | None:
        """The line's own text from content (a flag change's), if it has one."""
        return None

    def own_action(self) -> str | None:
        """The action that answers an option with this effect in place of `event_choice`
        (Story 7.4: `ask_family` for family help; since #418 its answer is never the
        month's real choice). `life` refuses such an option in `event_choice` and
        names the action in the event view, so the screen sends it instead."""
        return None


class EffectRef(ContentModel):
    """One typed effect of an option: its kind and its params (AD-21).

    YAML writes it flat, `{kind: money, amount: -2500, card_payable: true}`. `params`
    holds the rest as written until the content check types it with the kind's
    `ParamModel`; the engine's effect dispatcher types it too, so content built in code
    works the same.
    """

    kind: Name
    # The params as written, or the kind's `EffectParams` once checked.
    params: Any = None

    @model_validator(mode="before")
    @classmethod
    def _flat(cls, data: Any) -> Any:
        if isinstance(data, dict) and set(data) - {"kind", "params"}:
            params = {key: value for key, value in data.items() if key != "kind"}
            return (
                {"kind": data["kind"], "params": params} if "kind" in data else {"params": params}
            )
        if isinstance(data, dict) and "params" not in data:
            return {**data, "params": {}}
        return data

    @property
    def typed(self) -> EffectParams | None:
        """The params as an `EffectParams`, or None while they are as written."""
        return self.params if isinstance(self.params, EffectParams) else None


class Option(ContentModel):
    text: Text
    # Applied in content order under one choice sequence number (AD-9, AD-21).
    effects: list[EffectRef] = []
    # Every option states its wellbeing effect (FR-17): no default. Stored on the choice
    # record; applied from Story 2.7 and never shown before the pick (AD-13).
    stress: WellbeingEffect
    social: WellbeingEffect
    # The result's heading, and the Kalam word on the mirror (never an amount), as for
    # the pengegave's options (Story 2.5).
    result: Text
    marker: Text = Field(max_length=MARKER_MAX_LENGTH)
    tip: Text | None = None
    ending_text: Text | None = None

    @property
    def typed_effects(self) -> list[EffectParams] | None:
        """Every effect's params as `EffectParams`, or None if one is still as written."""
        typed = [effect.typed for effect in self.effects]
        return None if any(t is None for t in typed) else [t for t in typed if t is not None]

    @property
    def is_free(self) -> bool:
        """No effect costs money, at the pick or a month (FR-17), and the option is chosen
        with `event_choice`: an option answered by its own action (Story 7.4: asking family,
        which may say no and leave the event open) is never the event's free way out. Needs
        typed effects."""
        typed = self.typed_effects or []
        if any(effect.own_action() is not None for effect in typed):
            return False
        return all(effect.cost() == 0 and effect.monthly_cost() == 0 for effect in typed)

    @property
    def has_amount(self) -> bool:
        """Some effect states an amount. Needs typed effects."""
        return any(effect.amounts() for effect in self.typed_effects or [])


class Event(ContentModel):
    """A regular event (PRD addendum «Event schema»)."""

    id: EventId
    version: int = Field(ge=1)
    type: Literal["regular"]
    title: Text
    text: Text
    mechanisms: list[Name] = Field(min_length=1)
    age: AgeRange
    requires_flags: list[Name] = []
    blocks_flags: list[Name] = []
    sender: Sender | None = None
    boomerang: Boomerang | None = None
    teaching_point: Text
    lk20: list[Lk20Code] = Field(min_length=1)
    source: list[SourceRef] = []
    options: list[Option] = Field(min_length=2, max_length=4)

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _unique(self.mechanisms, "mechanism")
        _unique(self.requires_flags, "required flag")
        _unique(self.blocks_flags, "blocking flag")
        _unique(self.lk20, "LK20 code")
        if set(self.requires_flags) & set(self.blocks_flags):
            raise ValueError("a flag can't be both required and blocking")
        if NO_LK20 in self.lk20 and len(self.lk20) > 1:
            raise ValueError(f"lk20 is {NO_LK20!r} alone or a list of codes")
        # The free-option and source rules read typed effects: shared/content/check.py.
        return self

    @property
    def is_follow_up(self) -> bool:
        return self.boomerang is not None and self.boomerang.role == "follow_up"

    @property
    def flags_set(self) -> set[str]:
        """The flags some option sets. Needs typed effects (an untyped one sets none)."""
        return {
            flag
            for option in self.options
            for effect in option.effects
            if effect.typed is not None
            for flag in effect.typed.flags_set()
        }


class GiftOption(ContentModel):
    """One candidate answer to the pengegave (FR-11, AG-25).

    Either a save option, with whole-number shares of the drawn gift (`save_pct` to
    savings, `spend_pct` spent, the rest stays in the current account), or a purchase,
    with a fixed `price` from a config figure and the gift range it is shown for. One
    eligibility check in `life` decides which candidates a player sees.
    """

    text: Text
    save_pct: int = Field(default=0, ge=0, le=100)
    spend_pct: int = Field(default=0, ge=0, le=100)
    price: int | None = Field(default=None, ge=1)
    shown_from: int | None = None
    shown_to: int | None = None
    # Stored on the choice record; applied from Story 2.7 and never shown before (AD-13).
    stress: WellbeingEffect
    social: WellbeingEffect
    # The result's heading, and the Kalam word on the mirror (never an amount). The marker
    # is at most as long as a nickname, so it fits the mirror's 27 % box in two lines.
    result: Text
    marker: Text = Field(max_length=MARKER_MAX_LENGTH)
    tip: Text | None = None

    @model_validator(mode="after")
    def _one_kind(self) -> Self:
        purchase = (self.price, self.shown_from, self.shown_to)
        if all(value is None for value in purchase):
            if not 1 <= self.save_pct + self.spend_pct <= 100:
                raise ValueError("a save option's save_pct + spend_pct must be 1-100")
            return self
        if any(value is None for value in purchase):
            raise ValueError("a purchase needs price, shown_from and shown_to")
        if self.save_pct or self.spend_pct:
            raise ValueError("an option is a save option (shares) or a purchase (price), not both")
        assert self.shown_from is not None and self.shown_to is not None
        if self.shown_from > self.shown_to:
            raise ValueError("a purchase needs shown_from <= shown_to")
        return self

    @property
    def is_purchase(self) -> bool:
        return self.price is not None

    def shown_for(self, amount: int) -> bool:
        """Save options are always shown; a purchase only for a gift in its range."""
        if self.shown_from is None or self.shown_to is None:
            return True
        return self.shown_from <= amount <= self.shown_to

    def eligible_for(self, amount: int) -> bool:
        """The one eligibility rule: shown for the gift, and the gift covers it."""
        saved, spent = self.split(amount)
        return self.shown_for(amount) and saved + spent <= amount

    def split(self, amount: int) -> tuple[int, int]:
        """(saved, spent) for a gift of `amount`; shares are rounded down."""
        if self.price is not None:
            return 0, self.price
        return amount * self.save_pct // 100, amount * self.spend_pct // 100


GIFT_MIN_SHOWN = 2
GIFT_MAX_SHOWN = 4


class GiftEvent(ContentModel):
    """The fixed pengegave event, the only event every playthrough shares (FR-11).

    `title` is the question and `text` the heading (`{amount}` is the drawn gift). It has
    no age, sender, boomerang or flags. How many options each amount shows (2-4) is the
    content check's, because it needs the config's pengegave range.
    """

    id: EventId
    version: int = Field(ge=1)
    type: Literal["gift"]
    title: Text
    text: Text
    mechanisms: list[Name] = Field(min_length=1)
    teaching_point: Text
    lk20: list[Lk20Code] = Field(min_length=1)
    source: list[SourceRef] = []
    options: list[GiftOption] = Field(min_length=2, max_length=8)

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _unique(self.mechanisms, "mechanism")
        _unique(self.lk20, "LK20 code")
        if NO_LK20 in self.lk20 and len(self.lk20) > 1:
            raise ValueError(f"lk20 is {NO_LK20!r} alone or a list of codes")
        if any(option.is_purchase for option in self.options) and not self.source:
            raise ValueError("a gift event with purchases needs a source for their prices")
        return self


# A crisis event's trigger (FR-32b, Story 7.7): one of rule 8's three in its order of
# urgency, or `general`, the fallback when no event fits a true trigger (FR-32b).
CrisisTrigger = Literal["below_zero", "missed_minimum", "debt", "general"]
CRISIS_TRIGGERS: tuple[CrisisTrigger, ...] = get_args(CrisisTrigger)
# Before 18 only rule 8's below-zero trigger can happen (no card and no bank loan), so a
# missed-minimum or debt crisis event starts at 18.
ADULT_TRIGGERS: frozenset[str] = frozenset({"missed_minimum", "debt"})
ADULT_FROM_MONTHS = 18 * 12
# The crisis steps' one placeholder: what is owed now, filled by the engine (AD-13).
CRISIS_STEP_PLACEHOLDERS: frozenset[str] = frozenset({"owed"})
CRISIS_STEPS_MAX = 3
_STEP_PLACEHOLDER = re.compile(r"\{([^{}]*)\}")
_DIGIT = re.compile(r"[0-9]")


class CrisisEngineOptions(ContentModel):
    """The Norwegian text of each engine option the crisis event offers (FR-32b), one per id
    of `crisis_options.CRISIS_OPTION_IDS` in that order; the engine shows one only when the
    event has its text and it is possible. Asking family and ignoring are always included.
    No text carries an amount: the engine calculates and shows it."""

    sell: Text | None = None
    extra_shifts: Text | None = None
    take_job: Text | None = None
    lower_spending: Text | None = None
    withdraw_bsu: Text | None = None
    payment_plan: Text | None = None
    card_off: Text | None = None
    ask_family: Text
    ignore: Text

    @model_validator(mode="after")
    def _no_amounts(self) -> Self:
        for name in type(self).model_fields:
            text = getattr(self, name)
            if isinstance(text, str) and _DIGIT.search(text):
                raise ValueError(f"engine_options.{name}: an option's text has no figures")
        return self

    def text(self, option: str) -> str | None:
        """The option's text, or None when the event doesn't offer it."""
        value = getattr(self, option, None)
        return value if isinstance(value, str) else None


class CrisisEndings(ContentModel):
    """A text for each way the crisis month ends (FR-32c): no trigger left, the player
    ignored it, or the third step was used with a trigger still true."""

    solved: Text
    ignored: Text
    used_up: Text


class CrisisEvent(ContentModel):
    """A crisis event (PRD addendum «Crisis event schema», FR-32b, Story 7.7): the event
    fields but options, plus its trigger, 1-3 step texts, the engine options' texts and the
    three endings. It is chosen by `credit`'s crisis proposer, never drawn as a month's
    event, and can repeat (FR-46b). The content check doesn't type it (it has no option
    effects), so its rules are this model's: before 18 only `below_zero` or `general`, the
    steps use only `{owed}`, and the option texts have no figures."""

    id: EventId
    version: int = Field(ge=1)
    type: Literal["crisis"]
    trigger: CrisisTrigger
    title: Text
    text: Text
    mechanisms: list[Name] = Field(min_length=1)
    age: AgeRange
    teaching_point: Text
    lk20: list[Lk20Code] = Field(min_length=1)
    source: list[SourceRef] = []
    steps: list[Text] = Field(min_length=1, max_length=CRISIS_STEPS_MAX)
    engine_options: CrisisEngineOptions
    endings: CrisisEndings

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _unique(self.mechanisms, "mechanism")
        _unique(self.lk20, "LK20 code")
        if NO_LK20 in self.lk20 and len(self.lk20) > 1:
            raise ValueError(f"lk20 is {NO_LK20!r} alone or a list of codes")
        if self.trigger in ADULT_TRIGGERS and self.age.from_months < ADULT_FROM_MONTHS:
            raise ValueError(
                f"a {self.trigger} crisis can only happen from 18: age.from must be 18y0m or later"
            )
        for index, step in enumerate(self.steps):
            used = set(_STEP_PLACEHOLDER.findall(step))
            if not used <= CRISIS_STEP_PLACEHOLDERS:
                extra = ", ".join(sorted(used - CRISIS_STEP_PLACEHOLDERS))
                raise ValueError(f"steps[{index}]: a step may use only {{owed}}, not {extra}")
        return self


AnyEvent = Annotated[Event | GiftEvent | CrisisEvent, Field(discriminator="type")]


# The picture keys the scene draws (FR-34, Story 8.1, #288): the one list. The view types
# `RoomLayerView.picture` with it, so the OpenAPI enum reaches the frontend's `RoomPicture`
# and tsc wants the scene's `PICTURES` map (`shared/ui/Scene`) to have exactly these keys.
# `none` and `phone` draw nothing (no belonging, the whole coral phone). Adding a key is an
# API change: the frontend must learn to draw it.
RoomPicture = Literal["none", "moped", "card", "phone", "phone_cracked", "phone_used"]
ROOM_PICTURES: tuple[RoomPicture, ...] = get_args(RoomPicture)


class RoomState(ContentModel):
    """One state of a room layer (PRD addendum «Room state schema», FR-34, Story 8.1).

    A state is selected by the playthrough's flags: every flag in `requires` is set and
    none in `blocks` is. The content check wants exactly one state of each layer for every
    combination of the flags its states name. `picture` is the key the frontend maps to
    its drawing, one of `ROOM_PICTURES` (#288); `text` says what is in the room in this
    state and `changed` what just changed when the room enters it (NFR-2). Both are shown
    as written.
    """

    id: RoomStateId
    version: int = Field(ge=1)
    layer: Name
    state: Name
    requires: list[Name] = []
    blocks: list[Name] = []
    picture: RoomPicture
    text: Text
    changed: Text

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _unique(self.requires, "required flag")
        _unique(self.blocks, "blocking flag")
        if set(self.requires) & set(self.blocks):
            raise ValueError("a flag can't be both required and blocking")
        return self

    def matches(self, flags: set[str] | frozenset[str]) -> bool:
        """Every required flag is set and no blocking flag is."""
        return set(self.requires) <= flags and not set(self.blocks) & flags


# Goal 1's bank thresholds in per cent (FR-55, Story 5.2): one message each.
GoalThreshold = Literal[25, 50, 75, 100]
GOAL_THRESHOLDS: tuple[int, ...] = get_args(GoalThreshold)


class DrawnArrival(ContentModel):
    """A message drawn from the seed (FR-55, Story 5.2): eligible while the age is in its
    range, every required flag is set and no blocking flag is; a `once` message never
    comes back after it has arrived."""

    type: Literal["drawn"]
    age: AgeRange
    requires_flags: list[Name] = []
    blocks_flags: list[Name] = []
    once: bool

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _unique(self.requires_flags, "required flag")
        _unique(self.blocks_flags, "blocking flag")
        if set(self.requires_flags) & set(self.blocks_flags):
            raise ValueError("a flag can't be both required and blocking")
        return self


class GoalThresholdArrival(ContentModel):
    """A bank message triggered when goal 1's savings pass `threshold` % (Story 5.2)."""

    type: Literal["goal_threshold"]
    threshold: GoalThreshold


class SavingsInterestArrival(ContentModel):
    """The one bank message triggered when the interest earned so far passes config's
    `interest_message_threshold` (Story 5.2)."""

    type: Literal["savings_interest"]


class SavingsTargetArrival(ContentModel):
    """A bank message triggered when the pinned savings target's progress passes `threshold`
    % (FR-55, FR-57, Story 9.5): `explain` proposes it with the target's name (`{target}`)
    and price (`{amount}`), and its key in the stored params, so each threshold arrives
    once per target."""

    type: Literal["savings_target"]
    threshold: GoalThreshold


class OfferArrival(ContentModel):
    """An offer message (FR-18, FR-48, Story 5.3), triggered in each offer month of its
    `option`'s FR-18 row. A blocking flag (from facts) stands for «taken» or the option's
    one-at-a-time rule, which the option's story sets. It has no required flags: a player
    who doesn't qualify still gets the offer (FR-55)."""

    type: Literal["offer"]
    option: UnlockOption
    blocks_flags: list[Name] = []

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _unique(self.blocks_flags, "blocking flag")
        return self


# The drawn offers (Story 8.4): what a drawn offer gives, which the slice that answers it
# finds it by. 6.6's extra shifts can add their own kind.
DrawnOfferKind = Literal["gift_moped"]
GIFT_MOPED: DrawnOfferKind = "gift_moped"
# The open option each drawn offer gives (Story 8.4, review of #405): the gift moped is the
# item `moped`, whose condition and texts the gift card reads, so the check wants it.
DRAWN_OFFER_ITEMS: dict[str, str] = {GIFT_MOPED: "moped"}


class DrawnOfferArrival(ContentModel):
    """A drawn offer (FR-55, FR-29, Story 8.4): an offer that comes now and then, not in an
    FR-18 offer month. The selection step draws once per game year, with the `chance` the
    config figure it names (a `Rate` from 0 to 1) gives, whether it comes that year and in
    which month; it comes only while every required flag is set and no blocking flag is,
    and at most once per playthrough. `offer` says what it gives (`gift_moped`), so the
    slice that answers it finds it among the arrived messages. Kind `offer`."""

    type: Literal["drawn_offer"]
    offer: DrawnOfferKind
    chance: Name
    requires_flags: list[Name] = []
    blocks_flags: list[Name] = []

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _unique(self.requires_flags, "required flag")
        _unique(self.blocks_flags, "blocking flag")
        if set(self.requires_flags) & set(self.blocks_flags):
            raise ValueError("a flag can't be both required and blocking")
        return self


# The employer's offers (Story 6.6, FR-47, FR-55): the answer to an hours request (more,
# fewer, or no at the limit or the floor) and the drawn extra shifts.
EmployerAnswer = Literal[
    "hours_more", "hours_fewer", "hours_at_limit", "hours_at_floor", "extra_shifts"
]
EMPLOYER_ANSWERS: tuple[EmployerAnswer, ...] = get_args(EmployerAnswer)


class EmployerArrival(ContentModel):
    """An offer from the employer (Story 6.6): triggered by the `work` slice when the
    month's offer is the answer to last month's hours request (`hours_more`,
    `hours_fewer`, or a no: `hours_at_limit`, `hours_at_floor`), or the drawn extra
    shifts (`extra_shifts`). Like an FR-18 offer it is outside the cap and never carried.

    The drawn extra shifts have FR-55's required and blocking flags (#416): `work` offers
    them only while every required flag is set and no blocking flag is (`flags_hold`, read
    with `facts.event_flags_set`). An answer about hours always arrives (FR-55), so only
    `extra_shifts` may name flags."""

    type: Literal["employer"]
    answer: EmployerAnswer
    requires_flags: list[Name] = []
    blocks_flags: list[Name] = []

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _unique(self.requires_flags, "required flag")
        _unique(self.blocks_flags, "blocking flag")
        if set(self.requires_flags) & set(self.blocks_flags):
            raise ValueError("a flag can't be both required and blocking")
        if self.answer != "extra_shifts" and (self.requires_flags or self.blocks_flags):
            raise ValueError("only extra shifts read flags: an answer about hours always arrives")
        return self

    def flags_hold(self, flags: frozenset[str]) -> bool:
        """Every required flag is in `flags` and no blocking flag is (FR-55)."""
        return set(self.requires_flags) <= flags and not set(self.blocks_flags) & flags


# The family's gifts (Story 8.5): what the family gives, which the slice that drew it finds
# its message by.
FamilyGiftKind = Literal["car_licence"]
CAR_LICENCE_GIFT: FamilyGiftKind = "car_licence"


class FamilyGiftArrival(ContentModel):
    """A family's gift (FR-30, FR-55, Story 8.5): triggered by the slice that drew the gift,
    in the month the gift is given (the car licence when its FR-18 row opens, at 18). An
    offer in the PRD glossary's sense («a message that points to … a one-time gift»), so it
    is outside the cap and nothing pushes it out, but it needs no answer: the gift is
    already given. It reads no flags. Kind `offer`."""

    type: Literal["family_gift"]
    gift: FamilyGiftKind


Arrival = Annotated[
    DrawnArrival
    | GoalThresholdArrival
    | SavingsInterestArrival
    | SavingsTargetArrival
    | OfferArrival
    | EmployerArrival
    | DrawnOfferArrival
    | FamilyGiftArrival,
    Field(discriminator="type"),
]
# The arrivals of kind `offer` (Story 5.3's FR-18 offers, Story 6.6's employer offers,
# Story 8.4's drawn offers and Story 8.5's family gifts).
OFFER_ARRIVALS: tuple[type[ContentModel], ...] = (
    OfferArrival,
    EmployerArrival,
    DrawnOfferArrival,
    FamilyGiftArrival,
)
# The placeholders a message's text may use: the two the view fills in, and the ones its
# arrival stores with it (AD-13). Every bank arrival stores `{amount}` (the savings target's
# also `{target}`, Story 9.5); an offer stores none;
# an employer offer (Story 6.6) stores the hours it changes or adds (`hours`), the weekly
# hours it gives (`weekly`), the month it starts (`start`) and the extra shifts' months.
MESSAGE_VIEW_PLACEHOLDERS = frozenset({"nickname", "month"})
ARRIVAL_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "drawn": frozenset(),
    "goal_threshold": frozenset({"amount"}),
    "savings_interest": frozenset({"amount"}),
    # Story 9.5: the savings target's name and price.
    "savings_target": frozenset({"target", "amount"}),
    "offer": frozenset(),
    "employer": frozenset({"hours", "weekly", "start", "months"}),
    "drawn_offer": frozenset(),
    "family_gift": frozenset(),
}


class Message(ContentModel):
    """A message in the phone (PRD addendum «Message schema», FR-54, FR-55).

    Story 5.1 has the info kind only: it needs no action. The sender is an id from
    `lists.yaml`'s senders, whose name the phone shows. `arrival` (Story 5.2) says how the
    message comes: drawn by age, flags and the one-off rule, or triggered by goal 1's
    threshold or the savings interest. The text may use `{nickname}`, `{month}` (the month
    the message arrived) and the parameters its arrival stores (AD-13); the view fills them
    in. Story 5.3 adds the offer kind: kind `offer` and arrival `offer` go together.
    Story 6.6 widens it: kind `offer` also goes with arrival `employer` (the answer to an
    hours request and the drawn extra shifts), and an employer arrival only with it. Story
    8.4 adds the drawn offer: kind `offer` with arrival `drawn_offer`, and Story 8.5 the
    family's gift: kind `offer` with arrival `family_gift`.

    Story 6.2 adds the invitation kind: it names an invitation activity (`activity`, only
    on an invitation), which the player can place in the month it arrived. Its arrival is
    drawn and not one-off (`once: false`); the selection step keeps it to once per game
    year. The content check ties it to its activity (`invitation_errors`).
    """

    id: MessageId
    version: int = Field(ge=1)
    kind: Literal["info", "offer", "invitation"]
    sender: Name
    text: Text
    arrival: Arrival
    # The invitation's activity (Story 6.2); None on any other kind.
    activity: ActivityId | None = None

    @model_validator(mode="after")
    def _kind_matches_arrival(self) -> Self:
        if (self.kind == "offer") != isinstance(self.arrival, OFFER_ARRIVALS):
            raise ValueError(
                "kind offer and arrival offer go together, as kind offer and arrival "
                "drawn_offer do (or kind offer and arrival employer or family_gift)"
            )
        if (self.kind == "invitation") != (self.activity is not None):
            raise ValueError("an invitation names its activity, and only an invitation does")
        if self.kind == "invitation" and not (
            isinstance(self.arrival, DrawnArrival) and not self.arrival.once
        ):
            raise ValueError("an invitation is drawn and not one-off (once: false)")
        return self

    @property
    def allowed_placeholders(self) -> frozenset[str]:
        return MESSAGE_VIEW_PLACEHOLDERS | ARRIVAL_PLACEHOLDERS[self.arrival.type]


# The system causes an expense may book under (Story 3.5): another rule's cause would book
# the expense as that rule.
EXPENSE_CAUSES: frozenset[str] = frozenset({"unexpected_expense"})
assert EXPENSE_CAUSES <= SYSTEM_CAUSES


class Expense(ContentModel):
    """An unexpected expense (PRD addendum «Unexpected expense schema», FR-24, Story 3.5).

    A deduction, never an event: the `money` slice draws one a year among the expenses
    whose age range holds the player's age in the drawn month, whose required flags are
    all set and whose blocking flags aren't, and charges it at its rule 1 step. `kind` is
    one of `lists.yaml`'s `expense_kinds`. `amount` names an `int` figure in the library's
    config, so every amount is config (AD-7). `cause` names the system cause it is charged
    under, one of `EXPENSE_CAUSES` (in `ledger.SYSTEM_CAUSES`), whose `system.<cause>`
    text «Hvorfor?» shows. `text` is its Norwegian name, shown as written in the bank and
    the month summary.
    """

    id: ExpenseId
    version: int = Field(ge=1)
    kind: Name
    amount: Name
    age: AgeRange
    requires_flags: list[Name] = []
    blocks_flags: list[Name] = []
    cause: Name
    text: Text

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _unique(self.requires_flags, "required flag")
        _unique(self.blocks_flags, "blocking flag")
        if set(self.requires_flags) & set(self.blocks_flags):
            raise ValueError("a flag can't be both required and blocking")
        return self

    @property
    def is_general(self) -> bool:
        """No flags and every age: the draw and the fallback can always use it."""
        return (
            not self.requires_flags
            and not self.blocks_flags
            and self.age.from_months == MIN_AGE_MONTHS
            and self.age.to_months == MAX_AGE_MONTHS
        )

    def fits(self, age: int, flags: set[str] | frozenset[str]) -> bool:
        """The age (in months) is in range, every required flag is set, no blocking one."""
        return (
            self.age.from_months <= age <= self.age.to_months
            and set(self.requires_flags) <= flags
            and not set(self.blocks_flags) & flags
        )


# An activity's stress and social effects are each within ±10 (PRD addendum «Activity
# schema»); rule 12 caps a month's activities together (`ActivityLimits`).
ACTIVITY_EFFECT_LIMIT = 10
ActivityEffect = Annotated[int, Field(ge=-ACTIVITY_EFFECT_LIMIT, le=ACTIVITY_EFFECT_LIMIT)]
# Story 6.1 builds the basic activities, Story 6.2 the invitation activities: one of those
# can be placed only in a month an invitation message for it arrived.
ActivityAvailability = Literal["basic", "invitation"]


class Activity(ContentModel):
    """An activity for the month plan (PRD addendum «Activity schema», FR-53, Story 6.1).

    A basic activity is always available to place on a free evening while the player's age
    in the open month is in `age`, every required flag is set and no blocking one; an
    invitation activity (Story 6.2) only in a month an invitation for it arrived. `kind`
    is one of `lists.yaml`'s `activity_kinds` (FR-42 groups by it) and `mechanism` one of
    its mechanisms. `price` names an `int` figure of the library's config above 0 kr, so
    every price is config and cited there (AD-7, OQ-17); None is a free activity, which
    has nothing to put on the card. `stress` and `social` are its effects, each within
    ±10, applied by Story 6.2. `name` and `description` are shown as written.
    """

    id: ActivityId
    version: int = Field(ge=1)
    availability: ActivityAvailability
    kind: Name
    mechanism: Name
    age: AgeRange
    requires_flags: list[Name] = []
    blocks_flags: list[Name] = []
    price: Name | None = None
    card_payable: bool
    stress: ActivityEffect
    social: ActivityEffect
    name: Text
    description: Text

    @model_validator(mode="after")
    def _rules(self) -> Self:
        _unique(self.requires_flags, "required flag")
        _unique(self.blocks_flags, "blocking flag")
        if set(self.requires_flags) & set(self.blocks_flags):
            raise ValueError("a flag can't be both required and blocking")
        if self.price is None and self.card_payable:
            raise ValueError("a free activity has nothing to pay, so it isn't card_payable")
        return self

    @property
    def is_free(self) -> bool:
        return self.price is None

    @property
    def is_general(self) -> bool:
        """No flags and every age of the game (FR-53: a free one a player can always plan)."""
        return (
            not self.requires_flags
            and not self.blocks_flags
            and self.age.from_months == MIN_AGE_MONTHS
            and self.age.to_months == MAX_AGE_MONTHS
        )

    def fits(self, age: int, flags: set[str] | frozenset[str]) -> bool:
        """The age (in months) is in range, every required flag is set, no blocking one."""
        return (
            self.age.from_months <= age <= self.age.to_months
            and set(self.requires_flags) <= flags
            and not set(self.blocks_flags) & flags
        )


# FR-48's one-at-a-time rules (Story 5.4): `once` per playthrough, `one_at_a_time` (held
# while its `held_flag` is set) and `one_card` per playthrough.
OptionRule = Literal["once", "one_at_a_time", "one_card"]
# The rule of every open option FR-48 lists. Savings/BSU and the part-time job after
# school aren't open options, so they can't have an item.
OPTION_RULES: dict[UnlockOption, OptionRule] = {
    "part_time_job": "one_at_a_time",
    "moped_licence": "once",
    "moped": "one_at_a_time",
    "summer_job": "one_at_a_time",
    "car_licence": "once",
    "credit_card": "one_card",
    "consumer_loan": "one_at_a_time",
    "experience": "once",
    "full_time_job": "one_at_a_time",
}
assert set(OPTION_RULES) <= set(UNLOCK_OPTIONS)


class OptionCondition(ContentModel):
    """A derived flag an open option needs (`has_job`, a licence), and the line the bank
    and the thread show while it isn't set (FR-48: blocked, with what's missing)."""

    flag: Name
    missing: Text


class OpenOption(ContentModel):
    """An open option (PRD addendum «Open option schema», FR-48, Story 5.4).

    One item per option in `options/`, keyed by its FR-18 option name (`experience`), so
    its offer message names it already. The months and the price stay in the config's
    FR-18 row (`unlocks.py`, `unlock_price`): the item has neither. `rule` is FR-48's
    (`OPTION_RULES`); `held_flag` is the derived flag that marks one as held, needed for
    `one_at_a_time`. `requires` are derived flags it needs, each with the line shown when
    it isn't set. The texts are shown as written: the name, a short description, the
    button's label and a one-sentence tip. `effects` are typed by their handlers, as an
    event option's, and apply under the choice's cause when it is taken.

    Story 6.3: `held` is the status line of a one-at-a-time option while it is held, in
    place of the shared «Kjøpt.» (a job reads «Du har jobben.»); None keeps «Kjøpt.».
    """

    id: UnlockOption
    version: int = Field(ge=1)
    rule: OptionRule
    held_flag: Name | None = None
    requires: list[OptionCondition] = []
    name: Text
    description: Text
    action: Text
    tip: Text | None = None
    held: Text | None = None
    effects: list[EffectRef] = []

    @model_validator(mode="after")
    def _rules(self) -> Self:
        expected = OPTION_RULES.get(self.id)
        if expected is None:
            raise ValueError(f"{self.id!r} isn't an open option in FR-48, so it has no item")
        if self.rule != expected:
            raise ValueError(f"{self.id}'s rule is {expected!r} (FR-48), not {self.rule!r}")
        if self.rule == "one_at_a_time" and self.held_flag is None:
            raise ValueError("a one_at_a_time option needs the held_flag that marks it held")
        _unique([condition.flag for condition in self.requires], "required flag")
        return self


# Surface 25's texts (Story 4.4), in the order the ending reads them.
ENDING_KINDS: tuple[str, ...] = ("loss", "real_win", "hollow_win", "not_reached")
ENDING_TEXT_KEYS: tuple[str, ...] = (
    *(f"heading.{kind}" for kind in ENDING_KINDS),
    "lead.real_win",
    "lead.hollow_win",
    "lead.not_reached",
    "lead.loss_good",
    "lead.loss_bad",
    "scene_alt.glad",
    "scene_alt.serious",
    "fact.target",
    "fact.bought",
    "fact.not_bought",
    "fact.wellbeing",
    "fact.threshold",
    "status.good",
    "status.warn",
    "status.bad",
    "note.below_zero",
    # On a loss, one note per rule 8 trigger behind it (FR-41, #378 point 2).
    "loss.below_zero",
    "loss.missed_minimum",
    "loss.debt",
)
# The three choices that mattered most (Story 4.5, FR-42, FR-39): the section's heading;
# the «if you had chosen differently» lines (money kept, more or less; an open option not
# taken; an activity group; debt cost; no money difference, with the wellbeing difference
# after it); a choice's amount when it has no kroner effect; the
# tips with no own text (a wellbeing-only choice, an activity group, an open option's cost
# or gain); and the three rule 12 rows a hollow win can name, each with a name and a line.
# The tips by mechanism and sign follow (`ENDING_TIP_KEYS`).
ENDING_RULE_ROWS: tuple[str, ...] = ("free_time", "spending", "social_low")
ENDING_CHOICE_KEYS: tuple[str, ...] = (
    "choices.heading",
    "line.more",
    "line.less",
    "line.skipped",
    "line.group",
    "line.debt",
    "line.none",
    "line.wellbeing",
    "amount.wellbeing",
    "tip.wellbeing",
    "tip.activities",
    "tip.cost",
    "tip.gain",
    *(f"rule_name.{row}" for row in ENDING_RULE_ROWS),
    *(f"rule.{row}" for row in ENDING_RULE_ROWS),
)
# FR-42's tips, one per mechanism and sign: `cost` for a choice that cost money, `gain`
# for one that paid off.
ENDING_TIP_KEYS: tuple[str, ...] = tuple(
    f"tip.{mechanism}_{sign}" for mechanism in MECHANISMS for sign in ("cost", "gain")
)
# Added after the review of #388: the wellbeing the hollow win's added entry lowered, and
# «… mindre» for an open option that paid and for an activity group that paid.
ENDING_REVIEW_KEYS: tuple[str, ...] = ("line.hollow", "line.skipped_less", "line.group_less")
# Added by the Epic 4 retro (D1, D3, 2026-12-11): the group's wellbeing as a direction, up
# or down, in place of a sum over five years that isn't on the 0-100 scale the player knows
# (it replaced `line.group_wellbeing` with its `{points}`), and the sentence after the
# experience's line when it is the life goal, since not taking it misses the goal.
ENDING_RETRO_KEYS: tuple[str, ...] = (
    "line.group_wellbeing_up",
    "line.group_wellbeing_down",
    "line.experience_goal",
)
# The moped's ending texts (Story 8.3, PR #400 review): a buy's line (no figure: what not
# buying would have kept needs each running cost grown from its month and the tickets not
# paid, which the ending can't yet reckon), a sale's line (what it brought in) and its tip.
# Story 8.4 adds a gift moped's line, with no figure and no purchase.
ENDING_MOPED_KEYS: tuple[str, ...] = (
    "line.moped",
    "line.sold",
    "tip.moped_sold",
    "line.moped_gift",
)
# The ending's keys with a placeholder; the others use none.
ENDING_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "fact.target": frozenset({"amount"}),
    "fact.threshold": frozenset({"threshold"}),
    "line.more": frozenset({"option", "amount"}),
    "line.less": frozenset({"option", "amount"}),
    "line.skipped": frozenset({"option", "amount"}),
    "line.group": frozenset({"option", "amount"}),
    "line.group_less": frozenset({"option", "amount"}),
    "line.sold": frozenset({"amount"}),
    "line.skipped_less": frozenset({"option", "amount"}),
    "line.hollow": frozenset({"points"}),
    "line.debt": frozenset({"amount"}),
    "line.wellbeing": frozenset({"option", "points"}),
    "amount.wellbeing": frozenset({"points"}),
}

TextKind = Literal[
    "start",
    "avatar",
    "gift",
    "event",
    "result",
    "hub",
    "wellbeing",
    "money",
    "year_end",
    "teaser",
    "recap",
    "phone",
    "explain",
    "work",
    "ending",
    "belongings",
    "disclosure",
    "credit",
    "crisis",
]
# The bank's transaction kinds (Story 3.1): one `money` text `entry.<kind>` each. Every
# (flow class, part) of the ledger has one, and a transfer between the current account
# and savings is named by its direction, so a later story's ledger calls show in the bank.
# Story 3.2: a BSU deposit and withdrawal by their direction, the clawback, and BSU
# interest by the account it lands on. Story 3.3: the mobile and the transport ticket,
# each a cost by its own system cause. Story 3.4: the automatic transfer from savings that
# covers a payment, apart from the player's own «Til brukskonto».
MONEY_ENTRY_KINDS: tuple[str, ...] = (
    "to_savings",
    "to_current",
    "to_bsu",
    "from_bsu",
    "internal_transfer",
    "savings_cover",
    "in_wage",
    "in_bsu_deduction",
    "in_other",
    "out_spending",
    "out_costs",
    "cost_mobile",
    "cost_transport",
    "out_unexpected",
    "out_activities",
    "out_purchases",
    "out_bsu_deduction",
    "tax_tax",
    "interest_earned",
    "interest_earned_bsu",
    "interest_charged",
    # Story 7.1: the card bill and an extra card payment, a move onto the card.
    "to_card",
    # Story 7.2: a purchase, cost, activity or spending paid with the card: no account
    # moved, so it is not money out of them.
    "on_card",
    # Story 7.4: a family loan paid out, and an instalment or an early payoff on it.
    "from_family",
    "to_family",
    # Story 7.3: a consumer loan paid out, and an instalment or an early payoff on it.
    "from_loan",
    "to_loan",
    # Story 7.8: the card balance moved into a payment plan, and an instalment or an early
    # payoff on the plan.
    "card_to_plan",
    "to_plan",
)
# The card's texts (surface 17's card panel and the offer's thread, Story 7.1, UX-DR24):
# the teaching point (FR-19), the label of the minimum-only cost of a full limit, the
# card row's limit word, the panel's rows, the three payment choices with their meanings,
# the overdue mark, the note that a change applies from the next bill, and the locked
# reasons. Every figure is a view field beside the text (AD-13), so none has a placeholder.
# Story 7.2 adds card use: the switch's label and its sub lines (on, off), the note when the
# card has no room left, the result screen's lines (paid with the card, declined) and the
# month summary's row of declined payments.
CREDIT_TEXT_KEYS: tuple[str, ...] = (
    "teaching",
    "cost.full_limit",
    "account.limit",
    "row.used",
    "row.rate",
    "row.interest",
    "row.minimum_cost",
    "mode.full",
    "mode.full_meaning",
    "mode.minimum",
    "mode.minimum_meaning",
    "mode.fixed",
    "mode.fixed_meaning",
    "overdue",
    "applies",
    "locked.no_steady_wage",
    "locked.no_balance",
    "locked.no_money",
    "use.label",
    "use.on",
    "use.off",
    "use.full",
    "result.on_card",
    "result.on_card_rest",
    "result.declined",
    "summary.declined",
    "summary.declined_meta",
    # The card warning (Story 7.6, FR-31): the two reasons as the heading, the line under
    # it, the facts card's two own rows, the (i) on «minstebeløpet» and its sheet, and the
    # three options.
    "warning.couldnt",
    "warning.chose",
    "warning.teaching",
    "warning.row_bill",
    "warning.row_left",
    "warning.info_label",
    "warning.info",
    "warning.pay_full",
    "warning.use_off",
    "warning.nothing",
    # Family help (Story 7.4, FR-27): the warning's option «Spør mamma om hjelp», the bank's
    # family-loan row (its name, sub line, two rows and the payoff's label), and the month
    # summary's instalment row and the line when an instalment moved to the end of the loan.
    "family.ask",
    "loan.name",
    "loan.sub",
    "loan.row_next",
    "loan.row_left",
    "loan.payoff",
    "summary.instalment",
    "summary.postponed",
    "summary.postponed_meta",
    # Family's answers (Story 7.4), the amount filled in by the view
    # (`CREDIT_FAMILY_PLACEHOLDERS`).
    *(f"family.{kind}" for kind in ("lend_all", "lend_part", "gift", "advice", "no", "owed")),
    # The consumer loan (Story 7.3, FR-19, FR-25, UX-DR25): its teaching point and tip, the
    # label before what can be borrowed, the running loan's sub line, why it can't be taken
    # (months 59-60, no steady wage, a cap below the smallest loan), and the month
    # summary's instalment row. The rows reuse `row.rate`, `row.interest` and the family
    # loan's `loan.row_next`, `loan.row_left` and `loan.payoff`.
    "consumer.teaching",
    "consumer.tip",
    "consumer.max",
    "consumer.sub",
    "consumer.locked_last_months",
    "consumer.locked_no_steady_wage",
    "consumer.locked_cap_too_low",
    "consumer.payoff",
    "summary.loan_instalment",
    # The payment plan (Story 7.8, rule 15, UX-DR24): the bank's plan row (its name, sub line
    # and the payoff's heading), the card switch's locked reason while the plan runs, and
    # the month summary's instalment row. The rows reuse `row.rate`, `row.interest`,
    # `loan.row_next` and `loan.row_left`.
    "plan.name",
    "plan.sub",
    "plan.payoff",
    "use.blocked",
    "summary.plan_instalment",
)
# The family answers that name the kroner lent or given (Story 7.4); the other credit texts
# have no placeholder.
CREDIT_FAMILY_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "family.lend_all": frozenset({"amount"}),
    "family.lend_part": frozenset({"amount"}),
    "family.gift": frozenset({"amount"}),
}
# Rule 8's crisis check (Story 7.5, FR-32a, FR-49, UX-DR26), its own kind so Story 7.3's
# `credit` keys never meet these: the band's heading by status (`check.*`), a sentence per
# true trigger (`trigger.*`), the line after them in a cooldown, in month 59 and in month 60
# (`line.*`), the sentences with no trigger to name (`sentence.*`), the confirm sheet's
# title by `continue_warning` (`warning.*`) and the note when the opening recheck skipped
# the month's crisis. The month is a placeholder, never typed (AD-13).
CRISIS_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "check.none": frozenset(),
    "check.paid": frozenset(),
    "check.now": frozenset({"month"}),
    "check.later": frozenset({"month"}),
    "check.last": frozenset(),
    "check.final": frozenset(),
    "trigger.below_zero": frozenset(),
    "trigger.missed_minimum": frozenset(),
    "trigger.debt": frozenset(),
    "line.cooldown": frozenset(),
    "line.month_59": frozenset({"month"}),
    "line.month_60": frozenset(),
    "line.final": frozenset(),
    "sentence.none": frozenset(),
    "sentence.paid": frozenset(),
    "warning.trigger": frozenset({"month"}),
    "warning.month_59": frozenset({"month"}),
    "warning.month_60": frozenset(),
    "skipped": frozenset(),
    # Story 7.7, the crisis month (FR-32b, FR-32c, UX-DR27): the step's counter («Valg 1 av
    # maks 3»), the labels over what is owed, the true triggers, the card warning's figures
    # inside a crisis (FR-31) and the options, when an option lands (now, or from a month),
    # and the end screen: a line per figure that changed (before and after), a line per step
    # taken (the option's text), and its button.
    "step.counter": frozenset({"step", "max"}),
    "step.owed": frozenset(),
    "step.triggers": frozenset(),
    "step.warning": frozenset(),
    "step.options": frozenset(),
    "lands.now": frozenset(),
    "lands.later": frozenset({"month"}),
    "end.current": frozenset({"before", "after"}),
    "end.overdue": frozenset({"before", "after"}),
    "end.card": frozenset({"before", "after"}),
    "end.net_debt": frozenset({"before", "after"}),
    "end.step": frozenset({"option"}),
    "end.button": frozenset(),
    # Story 7.8, the payment plan (rule 15, FR-32b): the option's note (the monthly
    # instalment and the months it is charged by month 60, then what the player has left
    # each month, then the line when that is below the instalment), the end screen's line
    # after the plan, and the line under both when the term runs past month 60 (rule 13:
    # the rest becomes debt at 20).
    "plan.note": frozenset({"amount", "months"}),
    "plan.left": frozenset({"amount"}),
    "plan.short": frozenset(),
    "end.plan": frozenset({"amount", "months"}),
    "plan.rest": frozenset(),
}
CRISIS_TEXT_KEYS: tuple[str, ...] = tuple(CRISIS_PLACEHOLDERS)
# The BSU's texts in the bank and the year end (Story 3.2), each with the placeholders its
# view fills: the BSU row's name and sub lines, the deposit's range hint (with the cap
# left) and locked reasons, the note after a cut deposit, the withdrawal's sentence, and
# the year end's expected deduction (no tax; tax but no deposits this year; otherwise).
# Story 6.5 adds two more for the year end (#306): a deduction rounded to 0 kr (1-4 kr
# deposited), and one cut to the year's tax, which the line names.
MONEY_BSU_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "account.bsu": frozenset(),
    "account.bsu_sub": frozenset({"rate"}),
    "account.bsu_closed_sub": frozenset(),
    "bsu.range_hint": frozenset({"min", "max", "cap_left"}),
    "bsu.locked_closed": frozenset(),
    "bsu.locked_cap": frozenset(),
    "bsu.locked_empty": frozenset(),
    "bsu.note": frozenset({"accepted", "left"}),
    "bsu.withdraw_sentence": frozenset(),
    "deduction.no_tax": frozenset({"amount", "bsu_rate", "savings_rate"}),
    "deduction.no_deposits": frozenset({"amount"}),
    "deduction.amount": frozenset({"amount"}),
    "deduction.rounded": frozenset({"amount"}),
    "deduction.limited": frozenset({"amount", "tax"}),
}

# The spending level's texts in the bank and the month summary (Story 3.3), none with a
# placeholder: each level's name, its example purchases below and from `own_bills_age`
# (never an activity kind), and the summary's line in the month the player starts paying
# their own bills, with its variant for a moped owner, who pays no ticket (C1, #529).
# A key has at most two parts, so a level's name is `spending.<level>` and its examples
# `examples.<level>_<age>`.
MONEY_SPENDING_KEYS: tuple[str, ...] = (
    *(f"spending.{level}" for level in get_args(SpendingLevel)),
    *(f"examples.{level}_{age}" for level in get_args(SpendingLevel) for age in ("young", "adult")),
    "summary.bills",
    "summary.bills_moped",
)

# The life-goal card in the bank (Story 3.6, rule 13), each with the placeholders its view
# fills: the heading with the goal's name, the rows' labels («Lavest fra januar» names
# month 49), goal 2's buffer rule (naming month 49), the sentence once the experience is
# bought, and the marking after the plan with the percent before it (Story 6.1).
MONEY_GOAL_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "goal.heading": frozenset({"goal"}),
    "goal.saved": frozenset(),
    "goal.available": frozenset(),
    "goal.lowest": frozenset({"month"}),
    "goal.target": frozenset(),
    "goal.debt": frozenset(),
    "goal.buffer_rule": frozenset({"month"}),
    "goal.bought": frozenset(),
    "goal.after_plan": frozenset(),
    "goal.before_plan": frozenset({"percent"}),
}

# A paid purchase's confirm sheet (#382): the heading, the price line with the name, which
# account pays (the current account, both with their amounts, or savings alone) and the
# line saying it can't be undone. The engine fills the kroner with `format_kroner`.
MONEY_PURCHASE_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "purchase.heading": frozenset(),
    "purchase.price": frozenset({"option", "amount"}),
    "purchase.from_current": frozenset(),
    "purchase.from_both": frozenset({"current", "savings"}),
    "purchase.from_savings": frozenset(),
    "purchase.final": frozenset(),
}

# The hub's spending chip (Story 6.3): its word after the amount, «−6 339 kr brukt».
MONEY_CHIP_KEYS: tuple[str, ...] = ("chip.spending",)
# The job view (Story 6.3): each job option's workplace and role (a key has at most two
# parts, so `workplace.<option>` and `role.<option>`), and the hub's wage chip's word.
# Story 6.4 adds the summer job's workplace and role.
WORK_TEXT_KEYS: tuple[str, ...] = (
    *(f"workplace.{option}" for option in WORK_OPTIONS),
    *(f"role.{option}" for option in WORK_OPTIONS),
    "chip.wage",
    # Story 6.7: each one-off shift's name.
    *(f"shift.{id}" for id in SHIFT_IDS),
)
# Tax (Story 6.5, rule 3), each with the placeholders its view fills: the year end's line
# (the year's tax and wages; wages at or under the trygdeavgift's lower limit, which it
# names; no wages), and the month summary's row title and meta line. The year end's figures
# are live, filled by `format_kroner` as the BSU's year-end line is (AD-13's dated
# exception).
WORK_TAX_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "tax.year": frozenset({"amount", "wage"}),
    "tax.none": frozenset({"wage", "limit"}),
    "tax.no_wage": frozenset(),
    "summary.tax": frozenset(),
    "summary.tax_meta": frozenset(),
}
# The summer job (Story 6.4, rule 10), each with the placeholders its view fills: the
# offer locked because the job's hours fill the monthly cap (`limit`, «173 t»), the summer
# job cut to the hours the cap leaves (`hours`, «43 t»), and cancelled at 0 h. `cut` and
# `cancelled` are both the offer's and summer card's status and July's note.
WORK_SUMMER_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "summer.cap_full": frozenset({"limit"}),
    "summer.cut": frozenset({"hours", "limit"}),
    "summer.cancelled": frozenset({"limit"}),
}

# The month summary's automatic-transfer row (Story 3.4): its meta line, no placeholder.
MONEY_COVER_KEYS: tuple[str, ...] = ("summary.cover",)
# The month summary's unexpected-expense row (Story 3.5): its meta line, no placeholder.
MONEY_UNEXPECTED_KEYS: tuple[str, ...] = ("summary.unexpected",)
# The month summary's costs row (Story 7.2): the word after a cost the card paid, no
# placeholder.
MONEY_CARD_KEYS: tuple[str, ...] = ("summary.on_card",)

# An open option's statuses (Story 5.4), each with the placeholders its view fills: the
# kroner it lacks, and the last month it could be taken.
PHONE_OPTION_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "option.missing": frozenset({"amount"}),
    "option.taken": frozenset(),
    "option.expired": frozenset({"month"}),
}

# The moped in the bank (Story 8.3, rule 14), each with the placeholders its view fills:
# the two buy rows' names and descriptions, a row's missing kroner, the owned moped's row
# (its name, the value's label, the bought line with the price, the insurance line with the
# player's monthly insurance, or with the parents paying part of it), «Selg», and the sell
# sheet (its heading, the value the player gets, what changes, the confirm button). Story
# 8.4 adds the gift moped: the owned row's line for a gift, and the gift card in M-081's
# thread (its name, description, value, «Ta imot», and the lines once taken, after its
# month, or with a moped already owned).
BELONGINGS_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "moped.used": frozenset(),
    "moped.used_sub": frozenset(),
    "moped.new": frozenset(),
    "moped.new_sub": frozenset(),
    "moped.missing": frozenset({"amount"}),
    "moped.owned": frozenset(),
    "moped.value": frozenset(),
    "moped.bought": frozenset({"amount"}),
    "moped.costs": frozenset({"amount"}),
    "moped.costs_shared": frozenset({"amount"}),
    "moped.sell": frozenset(),
    # The buy rows' buttons, naming what is bought (#382).
    "moped.used_buy": frozenset(),
    "moped.new_buy": frozenset(),
    "sheet.heading": frozenset(),
    "sheet.value": frozenset({"amount"}),
    "sheet.changes": frozenset(),
    "sheet.confirm": frozenset(),
    # A sale's name in «Hvorfor?» and the ending (PR #400 review).
    "moped.sale": frozenset(),
    "moped.gift": frozenset(),
    "gift.name": frozenset(),
    "gift.description": frozenset(),
    "gift.value": frozenset({"amount"}),
    "gift.take": frozenset(),
    "gift.taken": frozenset(),
    "gift.expired": frozenset({"month"}),
    "gift.owned": frozenset(),
    # Why «Selg» is locked for a gift moped in the month it was taken (review of #405).
    "moped.sell_later": frozenset(),
    # Next month's moped costs in the bank's «Hva kommer neste måned» (Story 9.4, FR-57);
    # the kroner are a view field beside the text.
    "upcoming.moped_insurance": frozenset(),
    "upcoming.moped_fuel": frozenset(),
    # The car in the bank (Story 8.5, FR-30): its name, description and fuel line, whether
    # it is borrowed now, the month a start or stop applies from, the two buttons, month
    # 60's locked line, and next month's fuel in «Hva kommer neste måned».
    "car.name": frozenset(),
    "car.description": frozenset(),
    "car.fuel": frozenset(),
    "car.on": frozenset(),
    "car.off": frozenset(),
    "car.starting": frozenset({"month"}),
    "car.stopping": frozenset({"month"}),
    "car.start": frozenset(),
    "car.stop": frozenset(),
    "car.last_month": frozenset(),
    "upcoming.car_fuel": frozenset(),
}

# «Hvorfor?»'s keys (Story 9.1): for every rule in `SYSTEM_CAUSES`, `system.<name>` (its
# sentence, on the entry it books) and `share.<name>` (its short label, on a share it holds
# in an interest entry).
EXPLAIN_SYSTEM_KEYS: tuple[str, ...] = tuple(f"system.{name}" for name in sorted(SYSTEM_CAUSES))
EXPLAIN_SHARE_KEYS: tuple[str, ...] = tuple(f"share.{name}" for name in sorted(SYSTEM_CAUSES))
# The rule texts that name a rate from config (`{rate}`).
EXPLAIN_RATE_KEYS: frozenset[str] = frozenset(
    {"system.savings_interest", "system.bsu_interest", "system.bsu_deduction"}
)
# «Tidligere valg» (Story 9.2): the note's label and its sentence naming the earlier
# choice's month and option.
EXPLAIN_EARLIER_KEYS: tuple[str, ...] = ("earlier.label", "earlier")
# «Hva kommer neste måned» (Story 9.4, FR-57): the total's label, the note that spending
# comes on top while there is a wage, the empty list, and month 60's line (FR-49). Every
# amount is a view field beside the text (AD-13).
EXPLAIN_UPCOMING_KEYS: tuple[str, ...] = (
    "upcoming.total",
    "upcoming.note",
    "upcoming.empty",
    "upcoming.last_month",
    # A life ended early (review of #421).
    "upcoming.ended",
)
# The savings target in the bank (Story 9.5, FR-57, FR-18, FR-49): its heading with none
# pinned and with one, the line with none, the rows' labels (the price, the money counted,
# what is missing, the planned activities), when it can be bought, the after-the-plan mark
# and the figure before the plan, the two notes when it is cleared (taken or given, and
# closed) and the sheet's intro. «Aktiviteter i år» (Story 9.5, FR-57, worked example 25):
# the year's total's label, the line with no paid activity, and the note under the rows.
# Every amount is a view field beside the text (AD-13); each key's placeholders are in
# `EXPLAIN_TARGET_PLACEHOLDERS`.
EXPLAIN_TARGET_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "target.title": frozenset(),
    "target.heading": frozenset({"target"}),
    "target.none": frozenset(),
    "target.none_left": frozenset(),
    "target.price": frozenset(),
    "target.have": frozenset(),
    "target.have_after_debt": frozenset(),
    "target.missing": frozenset(),
    "target.opens": frozenset({"month"}),
    "target.open": frozenset(),
    "target.after_plan": frozenset(),
    "target.before_plan": frozenset({"percent"}),
    "target.planned": frozenset(),
    "target.cleared": frozenset({"target"}),
    "target.closed": frozenset({"target"}),
    "target.sheet_intro": frozenset(),
    "activities.total": frozenset(),
    "activities.empty": frozenset(),
    "activities.note": frozenset(),
    "activities.last_year": frozenset({"amount"}),
}
EXPLAIN_TARGET_KEYS: tuple[str, ...] = tuple(EXPLAIN_TARGET_PLACEHOLDERS)
EXPLAIN_TEXT_KEYS: tuple[str, ...] = (
    "choice",
    "rest",
    "account.current",
    "account.savings",
    "wellbeing",
    *EXPLAIN_EARLIER_KEYS,
    *EXPLAIN_UPCOMING_KEYS,
    *EXPLAIN_TARGET_KEYS,
    *EXPLAIN_SYSTEM_KEYS,
    *EXPLAIN_SHARE_KEYS,
)
# «Forenklet» (FR-40, Story 9.3): the note's label and one text per disclosure, `d1`-`d26`
# (the D-number in lower case, as a key must be).
DISCLOSURE_LABEL_KEY = "label"
DISCLOSURE_TEXT_KEYS: tuple[str, ...] = (
    DISCLOSURE_LABEL_KEY,
    *(id.lower() for id in DISCLOSURE_IDS),
)


def disclosure_key(disclosure_id: str) -> str:
    """The text key of disclosure `D26`: `d26`."""
    return disclosure_id.lower()


def disclosure_text(library: "LibraryVersion", disclosure_id: str) -> str:
    """Disclosure `disclosure_id`'s text from `library`, rendered (it takes no placeholder)."""
    return render(library.text("disclosure", disclosure_key(disclosure_id)).text, {})


def disclosure_label(library: "LibraryVersion") -> str:
    """The disclosures' label from `library` («Forenklet»), rendered."""
    return render(library.text("disclosure", DISCLOSURE_LABEL_KEY).text, {})


# Every key the engine asks for, by kind; the loader fails a library that lacks one.
REQUIRED_TEXT_KEYS: dict[str, tuple[str, ...]] = {
    "start": (
        "heading",
        "question",
        *(f"goal_name.{goal}" for goal in get_args(LifeGoal)),
        *(f"goal_meaning.{goal}" for goal in get_args(LifeGoal)),
    ),
    # Surface 06: the heading and the mirror's text alternative.
    "avatar": ("heading", "scene_alt"),
    # Surface 07: an all-saved option's amount, and the mirror's text alternative.
    "gift": ("option_saved", "scene_alt"),
    # Surface 12 (Story 2.5): the heading, the mirror's text alternative, the four facts'
    # labels, a locked option's missing amount and a monthly amount.
    "event": (
        "heading",
        "scene_alt",
        "fact.current",
        "fact.savings",
        "fact.debt",
        "fact.fixed",
        "missing",
        "per_month",
    ),
    # Surface 13: the chips (money, and a wellbeing chip per non-zero part, Story 2.7),
    # the outcome lines and the mirror's text alternative.
    "result": (
        "chip.saved",
        "chip.spent",
        "chip.received",
        "chip.stress",
        "chip.social",
        "outcome.current",
        "outcome.savings",
        "outcome.fixed_costs",
        # Read by the `belongings` slice's `room` part (Story 8.1), not by the kernel's
        # result renderer: the room line for a result that changed nothing.
        "outcome.room_same",
        "scene_alt",
    ),
    # Surface 08 (Story 2.6): the mirror's text alternative, «Denne måneden»'s sentence
    # (`summary_first` in month 1 after the pengegave, `summary_last` in month 60, FR-49,
    # and, Story 6.3, `summary_none` in any other month with no wage or spending chip;
    # with one there is none, #276), and the text that stands in for the CTA once the life
    # is completed (until Story 4.4).
    "hub": (
        "scene_alt",
        "summary_none",
        "summary_first",
        "summary_last",
        "completed",
    ),
    # The hub's wellbeing tile (Story 2.7, UX-DR13): its label, the (i) and its sheet, the
    # three parts' labels, the words of each band (the score; free time and social life;
    # stress), and the footer's sentences.
    "wellbeing": (
        "label",
        "info_label",
        "info_title",
        "info_body",
        "part.stress",
        "part.free_time",
        "part.social",
        "score.good",
        "score.warn",
        "score.bad",
        "level.good",
        "level.warn",
        "level.bad",
        "stress.good",
        "stress.warn",
        "stress.bad",
        "footer.threshold",
        "footer.average",
    ),
    # The bank (surface 17, Story 3.1): the account names and sub lines, the line for a
    # month with no transactions, each transaction kind, the interest chip's word and the
    # interest sheet's sentences (its four lines are the engine's). Story 3.2 adds the
    # BSU's texts (`MONEY_BSU_PLACEHOLDERS`), Story 3.3 the spending level's and the
    # bills line (`MONEY_SPENDING_KEYS`), Story 3.4 the automatic transfer's summary line
    # (`MONEY_COVER_KEYS`), Story 3.5 the unexpected expense's (`MONEY_UNEXPECTED_KEYS`)
    # and Story 3.6 the life-goal card's (`MONEY_GOAL_PLACEHOLDERS`); #382 a paid
    # purchase's confirm sheet (`MONEY_PURCHASE_PLACEHOLDERS`).
    "money": (
        "account.current",
        "account.current_sub",
        "account.savings",
        "account.savings_sub",
        "entries_empty",
        *(f"entry.{kind}" for kind in MONEY_ENTRY_KINDS),
        "chip.interest",
        "sheet.title",
        "sheet.intro",
        "sheet.pointer",
        "sheet.bsu",
        *MONEY_BSU_PLACEHOLDERS,
        *MONEY_SPENDING_KEYS,
        *MONEY_COVER_KEYS,
        *MONEY_UNEXPECTED_KEYS,
        *MONEY_CARD_KEYS,
        *MONEY_GOAL_PLACEHOLDERS,
        *MONEY_CHIP_KEYS,
        *MONEY_PURCHASE_PLACEHOLDERS,
    ),
    # Surface 23, the year end (Story 4.1): the heading («2026 er over»), the glad mirror's
    # text alternative and marker, the money chips (in, out, interest earned) and the row
    # with the year's average wellbeing against the trivselsmål.
    "year_end": (
        "heading",
        "scene_alt",
        "scene_marker",
        "chip.in",
        "chip.out",
        "chip.interest",
        "wellbeing",
    ),
    # The teaser (FR-15, Story 4.1): a name and a sentence per FR-18 row, and the pointer
    # to the ending at 20. Its age and price are view fields beside the text. Story 5.5:
    # the generic hint that an earlier choice comes back (no name, age or price).
    "teaser": (
        *(f"name.{option}" for option in UNLOCK_OPTIONS),
        *(f"sentence.{option}" for option in UNLOCK_OPTIONS),
        "boomerang",
        "ending",
    ),
    # Surface 24, the recap (Story 4.3): the heading («Hei igjen, <nickname>»), the lead,
    # the mirror's text alternative, the labels of `year`'s two facts (where the player is,
    # the current account), the label of `phone`'s fact (the messages that arrived this
    # month, Story 5.2), the label of `work`'s fact (what is planned, Story 6.1) and the
    # button («Fortsett i <month>»).
    "recap": (
        "heading",
        "lead",
        "scene_alt",
        "fact.where",
        "fact.current",
        "fact.messages",
        "fact.planned",
        "continue",
    ),
    # The inbox (surface 10, Story 5.1): its two headings, «Nye i <måned>» and
    # «Tidligere». Story 5.4: an open option's statuses beside its price, in the bank and
    # the offer's thread: the money it lacks, taken, and expired after its last month.
    "phone": ("inbox.new", "inbox.earlier", *PHONE_OPTION_PLACEHOLDERS),
    # «Hvorfor?» (surface 14, Story 9.1): the line naming a choice, the sum of the shares
    # after the three largest, the two accounts a result changed, the line saying a choice
    # set the wellbeing change, and one rule text and one share label per system cause
    # (F10: a story that adds a name to `SYSTEM_CAUSES` adds both). Every amount is a view
    # field beside the text, never a placeholder (AD-13).
    "explain": EXPLAIN_TEXT_KEYS,
    # The job view (surface 16, Story 6.3): each job's workplace and role, and the hub's
    # wage chip's word. Every figure (rate, hours, pay) is a view field (AD-13). Story 6.5
    # adds the year end's tax line and the month summary's tax row (`WORK_TAX_PLACEHOLDERS`),
    # Story 6.4 the summer job's cap lines (`WORK_SUMMER_PLACEHOLDERS`).
    "work": (*WORK_TEXT_KEYS, *WORK_TAX_PLACEHOLDERS, *WORK_SUMMER_PLACEHOLDERS),
    # The card panel and the card offer (Story 7.1).
    "credit": CREDIT_TEXT_KEYS,
    # Rule 8's crisis check (Story 7.5): the band, the confirm sheet and the skipped note.
    "crisis": CRISIS_TEXT_KEYS,
    # Surface 25, the ending (Story 4.4): one heading per ending, the leads (a loss's by
    # whether ending wellbeing reached the threshold), the two mirrors' text alternatives,
    # the facts card's sub lines and wellbeing label, the past-tense statuses by band, and
    # the note naming a trigger first true at the end of month 60 (Epic 7 adds the card's
    # and the loans' notes) and, on a loss, the triggers behind it (#378 point 2). Story 4.5
    # adds the three choices that mattered most
    # (`ENDING_CHOICE_KEYS`), their tips by mechanism and sign (`ENDING_TIP_KEYS`) and the
    # lines added after review (`ENDING_REVIEW_KEYS`); the Epic 4 retro its own
    # (`ENDING_RETRO_KEYS`).
    "ending": (
        *ENDING_TEXT_KEYS,
        *ENDING_CHOICE_KEYS,
        *ENDING_TIP_KEYS,
        *ENDING_REVIEW_KEYS,
        *ENDING_MOPED_KEYS,
        *ENDING_RETRO_KEYS,
    ),
    # The moped in the bank (Story 8.3): the buy rows, the owned moped and its sell sheet.
    "belongings": tuple(BELONGINGS_PLACEHOLDERS),
    # The «Forenklet» notes (UX-DR28) and «Om tallene» (surface 27, Story 9.3): the note's
    # label and the 26 disclosures, copied from the brief without its leading «Forenklet: ».
    # The only game texts exempt from the year and month-name rules: they name the real
    # dates the figures come from (AD-13).
    "disclosure": DISCLOSURE_TEXT_KEYS,
}
# The placeholders a kind may use: the ones its view fills in (AD-13).
TEXT_KIND_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "start": frozenset({"nickname"}),
    "avatar": frozenset({"nickname"}),
    "gift": frozenset({"amount", "nickname"}),
    "event": frozenset({"amount", "nickname"}),
    "result": frozenset({"amount", "before", "after", "marker", "points"}),
    "hub": frozenset({"nickname"}),
    "wellbeing": frozenset({"threshold", "average"}),
    # Config's yearly rates; the bank's live figures (balances, interest) are statuses
    # beside the text (AD-13), except in the BSU's sentences (Story 3.2), whose figures
    # the engine fills with `format_kroner` (each key's own set below), and the life-goal
    # card's goal name, month and percent (Story 3.6), and a purchase's confirm sheet (#382).
    "money": frozenset({"rate"}).union(
        *MONEY_BSU_PLACEHOLDERS.values(),
        *MONEY_GOAL_PLACEHOLDERS.values(),
        *MONEY_PURCHASE_PLACEHOLDERS.values(),
    ),
    "year_end": frozenset({"year", "nickname", "amount", "average", "threshold"}),
    # Teaser figures (age, price) are view fields, never placeholders (AD-13).
    "teaser": frozenset(),
    "recap": frozenset({"nickname", "month"}),
    # Only the open month's name, in the inbox's «Nye i <måned>» (Story 5.1), and an open
    # option's missing kroner and last month (Story 5.4).
    "phone": frozenset({"month"}).union(*PHONE_OPTION_PLACEHOLDERS.values()),
    # A choice's month and option, and config's yearly rates; Story 9.5's savings target
    # names the target, the month it opens and the percentage before the plan. Every amount
    # and share is a view field beside the text, never a placeholder (AD-13).
    "explain": frozenset({"month", "option", "rate"}).union(*EXPLAIN_TARGET_PLACEHOLDERS.values()),
    # The job view's figures are view fields beside the texts, never placeholders (AD-13);
    # the year end's tax line fills its live figures (Story 6.5), and the summer job's cap
    # lines their hours (Story 6.4), each key's own set below.
    "work": frozenset().union(*WORK_TAX_PLACEHOLDERS.values(), *WORK_SUMMER_PLACEHOLDERS.values()),
    # The card's figures are view fields beside the texts (AD-13, Story 7.1); family's
    # answers name the kroner lent or given (Story 7.4, each key's own set below).
    "credit": frozenset().union(*CREDIT_FAMILY_PLACEHOLDERS.values()),
    # Only the month a crisis can start, by name (Story 7.5, each key's own set below).
    "crisis": frozenset().union(*CRISIS_PLACEHOLDERS.values()),
    # The goal's target (`fact.target`) and the trivselsmål (`fact.threshold`); every
    # measured figure is a view field beside the text (AD-13). Story 4.5's lines name the
    # compared option and fill the engine's amount and wellbeing points (each key's own
    # set in `ENDING_PLACEHOLDERS`).
    "ending": frozenset({"amount", "threshold", "option", "points"}),
    # The moped's price, value and monthly insurance, filled by `format_kroner` (each key's
    # own set in `BELONGINGS_PLACEHOLDERS`).
    "belongings": frozenset().union(*BELONGINGS_PLACEHOLDERS.values()),
    # Shown as written: in the view and on «Om tallene» alike (Story 9.3).
    "disclosure": frozenset(),
}
# Keys whose view fills fewer placeholders than their kind: each uses only its own.
TEXT_KEY_PLACEHOLDERS: dict[tuple[str, str], frozenset[str]] = {
    **{
        ("credit", key): CREDIT_FAMILY_PLACEHOLDERS.get(key, frozenset())
        for key in CREDIT_TEXT_KEYS
    },
    **{("crisis", key): keys for key, keys in CRISIS_PLACEHOLDERS.items()},
    ("avatar", "heading"): frozenset(),
    ("avatar", "scene_alt"): frozenset({"nickname"}),
    ("gift", "option_saved"): frozenset({"amount"}),
    ("gift", "scene_alt"): frozenset({"nickname"}),
    ("event", "heading"): frozenset(),
    ("event", "scene_alt"): frozenset({"nickname"}),
    ("event", "fact.current"): frozenset(),
    ("event", "fact.savings"): frozenset(),
    ("event", "fact.debt"): frozenset(),
    ("event", "fact.fixed"): frozenset(),
    ("event", "missing"): frozenset({"amount"}),
    ("event", "per_month"): frozenset({"amount"}),
    ("result", "chip.saved"): frozenset({"amount"}),
    ("result", "chip.spent"): frozenset({"amount"}),
    ("result", "chip.received"): frozenset({"amount"}),
    ("result", "chip.stress"): frozenset({"points"}),
    ("result", "chip.social"): frozenset({"points"}),
    ("result", "outcome.current"): frozenset({"before", "after"}),
    ("result", "outcome.savings"): frozenset({"before", "after"}),
    ("result", "outcome.fixed_costs"): frozenset({"amount"}),
    ("result", "outcome.room_same"): frozenset(),
    ("result", "scene_alt"): frozenset({"marker"}),
    ("hub", "scene_alt"): frozenset({"nickname"}),
    ("hub", "summary_none"): frozenset(),
    ("hub", "summary_first"): frozenset(),
    ("hub", "summary_last"): frozenset(),
    ("hub", "completed"): frozenset(),
    ("wellbeing", "label"): frozenset(),
    ("wellbeing", "info_label"): frozenset(),
    ("wellbeing", "info_title"): frozenset(),
    ("wellbeing", "part.stress"): frozenset(),
    ("wellbeing", "part.free_time"): frozenset(),
    ("wellbeing", "part.social"): frozenset(),
    ("wellbeing", "score.good"): frozenset(),
    ("wellbeing", "score.warn"): frozenset(),
    ("wellbeing", "score.bad"): frozenset(),
    ("wellbeing", "level.good"): frozenset(),
    ("wellbeing", "level.warn"): frozenset(),
    ("wellbeing", "level.bad"): frozenset(),
    ("wellbeing", "stress.good"): frozenset(),
    ("wellbeing", "stress.warn"): frozenset(),
    ("wellbeing", "stress.bad"): frozenset(),
    ("wellbeing", "info_body"): frozenset({"threshold"}),
    ("wellbeing", "footer.threshold"): frozenset({"threshold"}),
    ("wellbeing", "footer.average"): frozenset({"average"}),
    ("money", "account.savings_sub"): frozenset({"rate"}),
    ("money", "sheet.bsu"): frozenset({"rate"}),
    **{("money", key): allowed for key, allowed in MONEY_BSU_PLACEHOLDERS.items()},
    **{("money", key): allowed for key, allowed in MONEY_GOAL_PLACEHOLDERS.items()},
    **{("money", key): allowed for key, allowed in MONEY_PURCHASE_PLACEHOLDERS.items()},
    ("phone", "inbox.new"): frozenset({"month"}),
    ("phone", "inbox.earlier"): frozenset(),
    **{("phone", key): allowed for key, allowed in PHONE_OPTION_PLACEHOLDERS.items()},
    **{("work", key): frozenset() for key in WORK_TEXT_KEYS},
    **{("work", key): allowed for key, allowed in WORK_TAX_PLACEHOLDERS.items()},
    **{("work", key): allowed for key, allowed in WORK_SUMMER_PLACEHOLDERS.items()},
    **{
        ("money", key): frozenset()
        for key in (
            "account.current",
            "account.current_sub",
            "account.savings",
            "entries_empty",
            *(f"entry.{kind}" for kind in MONEY_ENTRY_KINDS),
            "chip.interest",
            "sheet.title",
            "sheet.intro",
            "sheet.pointer",
            *MONEY_SPENDING_KEYS,
            *MONEY_COVER_KEYS,
            *MONEY_UNEXPECTED_KEYS,
            *MONEY_CARD_KEYS,
            *MONEY_CHIP_KEYS,
        )
    },
    ("year_end", "heading"): frozenset({"year"}),
    ("year_end", "scene_alt"): frozenset({"nickname"}),
    ("year_end", "scene_marker"): frozenset(),
    ("year_end", "chip.in"): frozenset({"amount"}),
    ("year_end", "chip.out"): frozenset({"amount"}),
    ("year_end", "chip.interest"): frozenset({"amount"}),
    ("year_end", "wellbeing"): frozenset({"average", "threshold"}),
    ("recap", "heading"): frozenset({"nickname"}),
    ("recap", "lead"): frozenset(),
    ("recap", "scene_alt"): frozenset(),
    ("recap", "fact.where"): frozenset(),
    ("recap", "fact.current"): frozenset(),
    ("recap", "fact.messages"): frozenset(),
    ("recap", "fact.planned"): frozenset(),
    ("recap", "continue"): frozenset({"month"}),
    ("explain", "choice"): frozenset({"month", "option"}),
    ("explain", "earlier"): frozenset({"month", "option"}),
    **{
        ("explain", key): frozenset()
        for key in (
            "rest",
            "account.current",
            "account.savings",
            "wellbeing",
            "earlier.label",
            *EXPLAIN_UPCOMING_KEYS,
        )
    },
    # Only the rules with a rate in config name one: savings and BSU interest (the yearly
    # rate) and the BSU deduction (its share of the year's deposits, Story 3.2).
    **{
        ("explain", key): frozenset({"rate"} if key in EXPLAIN_RATE_KEYS else ())
        for key in EXPLAIN_SYSTEM_KEYS
    },
    **{("explain", key): frozenset() for key in EXPLAIN_SHARE_KEYS},
    **{("explain", key): allowed for key, allowed in EXPLAIN_TARGET_PLACEHOLDERS.items()},
    **{
        ("ending", key): ENDING_PLACEHOLDERS.get(key, frozenset())
        for key in (
            *ENDING_TEXT_KEYS,
            *ENDING_CHOICE_KEYS,
            *ENDING_TIP_KEYS,
            *ENDING_REVIEW_KEYS,
            *ENDING_MOPED_KEYS,
            *ENDING_RETRO_KEYS,
        )
    },
    **{("belongings", key): allowed for key, allowed in BELONGINGS_PLACEHOLDERS.items()},
}


def allowed_placeholders(kind: str, key: str) -> frozenset[str]:
    """The placeholders a text of (kind, key) may use."""
    return TEXT_KEY_PLACEHOLDERS.get((kind, key), TEXT_KIND_PLACEHOLDERS.get(kind, frozenset()))


class TextItem(ContentModel):
    """One text in `texts/` (PRD addendum «Text schema»). `Text` is the string type, so
    the item is a `TextItem`."""

    id: TextId
    version: int = Field(ge=1)
    kind: TextKind
    key: TextKey
    placeholders: list[Name] = []
    text: Text

    @model_validator(mode="after")
    def _no_duplicates(self) -> Self:
        _unique(self.placeholders, "placeholder")
        return self


# --- loaded versions ----------------------------------------------------------------

_VERSION = re.compile(r"^(test-)?v([1-9][0-9]*)$")


def version_key(name: str) -> tuple[bool, int] | None:
    """`v3` → (False, 3), `test-v1` → (True, 1); None for any other folder name.

    Versions are ordered by the integer after `v`, and a `test-vN` is never a candidate.
    """
    match = _VERSION.match(name)
    if match is None:
        return None
    return match.group(1) is not None, int(match.group(2))


class ContentIdMissing(Exception):
    """A state references an id its pinned version doesn't have (#123).

    The API answers `500 internal_error`, and the access middleware logs the id and
    the command that clears the game data. Never a bare `KeyError`.
    """

    COMMAND = "python -m app.cli clear-game-data"

    def __init__(self, kind: str, id: str, version: str) -> None:
        super().__init__(
            f"{kind} {id} is not in library {version}; clear the game data with {self.COMMAND}"
        )
        self.kind = kind
        self.id = id
        self.version = version


class _Loaded(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ConfigVersion(_Loaded):
    name: str
    manifest: ConfigManifest
    figures: ConfigFigures
    fingerprint: str


class LibraryVersion(_Loaded):
    name: str
    manifest: LibraryManifest
    lists: Lists
    # Keyed and ordered by content id (AD-6); exactly one is the gift event.
    events: dict[str, AnyEvent]
    texts: dict[str, TextItem]
    fingerprint: str
    # The room states (Story 8.1), keyed and ordered by id.
    room: dict[str, RoomState] = {}
    # The phone's messages (Story 5.1), keyed and ordered by id.
    messages: dict[str, Message] = {}
    # The unexpected expenses (Story 3.5), keyed and ordered by id; a library with none
    # charges none.
    expenses: dict[str, Expense] = {}
    # The open options (Story 5.4), keyed and ordered by their FR-18 option name; an
    # option with no item can't be taken.
    options: dict[str, OpenOption] = {}
    # The activities (Story 6.1), keyed and ordered by id; a library with none has
    # nothing to plan.
    activities: dict[str, Activity] = {}

    @model_validator(mode="after")
    def _sorted_by_id(self) -> Self:
        items_by_kind: tuple[tuple[str, dict[str, Any]], ...] = (
            ("events", self.events),
            ("texts", self.texts),
            ("room", self.room),
            ("messages", self.messages),
            ("expenses", self.expenses),
            ("options", self.options),
            ("activities", self.activities),
        )
        for kind, items in items_by_kind:
            if list(items) != sorted(items):
                raise ValueError(f"{kind} must be ordered by id")
            if any(key != item.id for key, item in items.items()):
                raise ValueError(f"{kind} must be keyed by their id")
        return self

    def text(self, kind: str, key: str) -> TextItem:
        """The one lookup for a text; a missing (kind, key) is `ContentIdMissing`."""
        for item in self.texts.values():
            if item.kind == kind and item.key == key:
                return item
        raise ContentIdMissing("text", f"{kind}:{key}", self.name)

    def event(self, id: str) -> Event | GiftEvent | CrisisEvent:
        """The one lookup for an event id; a missing id is `ContentIdMissing`."""
        event = self.events.get(id)
        if event is None:
            raise ContentIdMissing("event", id, self.name)
        return event

    def message(self, id: str, version: int | None = None) -> Message:
        """The one lookup for a message id; a missing id, or a stored `version` that isn't
        the library's, is `ContentIdMissing` (Story 5.2)."""
        message = self.messages.get(id)
        if message is None:
            raise ContentIdMissing("message", id, self.name)
        if version is not None and message.version != version:
            raise ContentIdMissing("message", f"{id} version {version}", self.name)
        return message

    def expense(self, id: str) -> Expense:
        """The one lookup for an expense id; a missing id is `ContentIdMissing` (Story 3.5)."""
        expense = self.expenses.get(id)
        if expense is None:
            raise ContentIdMissing("expense", id, self.name)
        return expense

    def option(self, id: str, version: int | None = None) -> OpenOption:
        """The one lookup for an open option a state names (a choice record); a missing
        id, or a stored `version` that isn't the library's, is `ContentIdMissing`. Whether
        an option has an item at all is `options.get`'s question."""
        item = self.options.get(id)
        if item is None:
            raise ContentIdMissing("option", id, self.name)
        if version is not None and item.version != version:
            raise ContentIdMissing("option", f"{id} version {version}", self.name)
        return item

    def activity(self, id: str, version: int | None = None) -> Activity:
        """The one lookup for an activity a state names (Story 6.1); a missing id, or a
        stored `version` that isn't the library's, is `ContentIdMissing`."""
        activity = self.activities.get(id)
        if activity is None:
            raise ContentIdMissing("activity", id, self.name)
        if version is not None and activity.version != version:
            raise ContentIdMissing("activity", f"{id} version {version}", self.name)
        return activity

    def boomerang_pair(self, pair: str) -> tuple[Event, Event] | None:
        """The pair's opener and follow-up (Story 5.5), or None unless the library has
        exactly one of each; the content check fails any other count."""
        members = [
            event
            for event in self.regular_events
            if event.boomerang is not None and event.boomerang.pair == pair
        ]
        openers = [e for e in members if e.boomerang is not None and e.boomerang.role == "opener"]
        follow_ups = [e for e in members if e.is_follow_up]
        if len(openers) != 1 or len(follow_ups) != 1:
            return None
        return openers[0], follow_ups[0]

    def look_ids(self) -> list[str]:
        """The preset looks' ids, `look-1`..`look-6` (FR-10)."""
        return [look.id for look in self.lists.looks]

    def gift_event(self) -> GiftEvent:
        """The pengegave event; any count other than one is `ContentIdMissing`."""
        gifts = [event for event in self.events.values() if isinstance(event, GiftEvent)]
        if len(gifts) != 1:
            raise ContentIdMissing("event", "type: gift", self.name)
        return gifts[0]

    def room_states(self, layer: str) -> list[RoomState]:
        """The layer's states, in id order."""
        return [state for state in self.room.values() if state.layer == layer]

    @property
    def regular_events(self) -> list[Event]:
        """The regular events in id order; the gift event is never one of them."""
        return [event for event in self.events.values() if isinstance(event, Event)]

    @property
    def crisis_events(self) -> list[CrisisEvent]:
        """The crisis events in id order (Story 7.7)."""
        return [event for event in self.events.values() if isinstance(event, CrisisEvent)]


class ContentSet(_Loaded):
    """Every config and library version, each ordered by version (AD-7)."""

    configs: dict[str, ConfigVersion]
    libraries: dict[str, LibraryVersion]

    @property
    def candidate_libraries(self) -> list[LibraryVersion]:
        """The play libraries a playthrough could pin, oldest first; never a `test-vN`."""
        play = [
            (key[1], library)
            for name, library in self.libraries.items()
            if (key := version_key(name)) is not None and not key[0]
        ]
        return [library for _, library in sorted(play, key=lambda pair: pair[0])]
