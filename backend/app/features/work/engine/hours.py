"""Rule 10: hour limits and wages (FR-20, FR-47, Story 6.3). Pure; `Decimal` only.

- The weekly limit is config `weekly_hours_limit_school` (12) in grunnskole, months 1-18
  (`content_model.GRUNNSKOLE_LAST`, rule 11), and `weekly_hours_limit` (40) from month 19.
- The monthly cap is the weekly limit × 52 / 12, rounded down (52 h, then 173 h).
- Hours are compared exactly, in twelfths of an hour, never as rounded hours: a month's
  hours are weekly hours × 52 / 12, so in twelfths they are weekly × 52, and `other` hours
  (Story 6.7's one-off shifts) count 12 twelfths each. A job's weekly hours must be within
  the weekly limit of the month they apply from (`within_limit`); `within_cap` is the
  twelfths check `weekly × 52 + 12 × other ≤ 12 × cap`. A 40 h week is 2 080 twelfths, more
  than 12 × 173 = 2 076, so it is paid for the cap (rule 10: «paid for 173 h a month»).
- The paid twelfths are `min(weekly × 52, 12 × cap)`, and the month's pay is
  `round_half_up(paid × rate / 12)`: multiply first, divide by 12 last, once, and round
  only through rule 2's function. The rate is config `hourly_wage_rates`' row for the
  player's age in whole years that month (`age_in_months(M) // 12`). 10 h at 18 pays
  8 452 kr, 37.5 h 31 694 kr and 40 h 33 742 kr.
- Story 6.6: the weekly hours in a month (`weekly_in`) are the job's setting there (its
  last hours change, else the hours it was taken with) plus the extra shifts running in
  the month, never above the weekly limit (rule 10). The income step, the summer job's
  room, the sticker and the previews read them.
"""

from decimal import Decimal
from fractions import Fraction

from app.features.work.engine.section import Job, WorkSection
from app.shared.engine.content_model import GRUNNSKOLE_LAST, ConfigVersion
from app.shared.engine.rounding import round_half_up
from app.shared.engine.selection import age_in_months

WEEKS_PER_YEAR = 52
MONTHS_PER_YEAR = 12


def weekly_limit(month: int, config: ConfigVersion) -> int:
    """The most hours a week in `month`: the grunnskole limit to month 18, then the other."""
    figures = config.figures
    if month <= GRUNNSKOLE_LAST:
        return figures.weekly_hours_limit_school.value
    return figures.weekly_hours_limit.value


def monthly_cap(month: int, config: ConfigVersion) -> int:
    """The most hours a month: the weekly limit × 52 / 12, rounded down."""
    return weekly_limit(month, config) * WEEKS_PER_YEAR // MONTHS_PER_YEAR


def twelfths(weekly: Decimal) -> Decimal:
    """A month's hours at `weekly` hours a week, in twelfths of an hour: weekly × 52."""
    return weekly * WEEKS_PER_YEAR


def within_limit(weekly: Decimal, month: int, config: ConfigVersion) -> bool:
    """Whether `weekly` hours a week are allowed in `month` (the weekly limit)."""
    return weekly <= weekly_limit(month, config)


def within_cap(
    weekly: Decimal, month: int, config: ConfigVersion, other: Decimal = Decimal(0)
) -> bool:
    """Whether a month of `weekly` hours a week and `other` more hours fit the monthly cap,
    in twelfths: weekly × 52 + 12 × other ≤ 12 × cap."""
    return twelfths(weekly) + MONTHS_PER_YEAR * other <= MONTHS_PER_YEAR * monthly_cap(
        month, config
    )


def paid_twelfths(weekly: Decimal, month: int, config: ConfigVersion) -> Decimal:
    """The hours a month of `weekly` hours a week is paid for, in twelfths: at most the cap."""
    return min(twelfths(weekly), Decimal(MONTHS_PER_YEAR * monthly_cap(month, config)))


def hourly_rate(month: int, config: ConfigVersion) -> Decimal:
    """The hourly rate for the player's age in `month` (rule 10)."""
    age = age_in_months(month) // MONTHS_PER_YEAR
    rows = [row for row in config.figures.hourly_wage_rates.value if row.from_age <= age]
    # The config check makes the table start at 15, the first age of the game.
    return rows[-1].rate


def twelfths_pay(paid: Decimal, month: int, config: ConfigVersion) -> int:
    """The pay for `paid` twelfths of an hour in `month`, rounded half up once (rule 2):
    paid × rate / 12. Story 6.4's summer job is paid with it on its own."""
    return round_half_up(paid * hourly_rate(month, config) / MONTHS_PER_YEAR)


def monthly_pay(weekly: Decimal, month: int, config: ConfigVersion) -> int:
    """The month's pay for `weekly` hours a week, rounded half up once (rule 2)."""
    return twelfths_pay(paid_twelfths(weekly, month, config), month, config)


def weekly_paid_hours(paid: Decimal) -> Fraction:
    """Paid twelfths as weekly hours, exact: paid / 52 (rule 12's weekly work hours)."""
    return Fraction(paid) / WEEKS_PER_YEAR


def month_hours(paid: Decimal) -> Fraction:
    """Paid twelfths as the month's hours, exact: paid / 12."""
    return Fraction(paid) / MONTHS_PER_YEAR


def extra_in(work: WorkSection, month: int) -> Decimal:
    """The hours a week of the extra shifts running in `month` (Story 6.6)."""
    return sum((shifts.hours for shifts in work.extra_shifts if shifts.runs_in(month)), Decimal(0))


def weekly_in(work: WorkSection, job: Job | None, month: int, config: ConfigVersion) -> Decimal:
    """The weekly hours `job` works in `month` (Story 6.6): its setting there plus the
    extra shifts running then, at most the weekly limit; 0 when it doesn't run then."""
    if job is None or not job.runs_in(month):
        return Decimal(0)
    weekly = job.setting_in(month) + extra_in(work, month)
    return min(weekly, Decimal(weekly_limit(month, config)))


def format_hours(hours: Decimal | Fraction) -> str:
    """Hours with at most one decimal and a decimal comma: «10», «37,5», «43,3»."""
    tenths = round_half_up(Fraction(hours) * 10)
    whole, part = divmod(tenths, 10)
    return f"{whole}" if part == 0 else f"{whole},{part}"
