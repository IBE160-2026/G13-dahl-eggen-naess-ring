"""The `work` slice's facts (AD-16, rules 8, 12 and 16; Story 6.3). Pure.

Apart from `has_job`, the facts read the wage records, never the jobs, so they say what
the income steps paid:

- `has_job`: a job is held (taken and not quit), a derived flag content reads (the
  part-time offer message blocks on it, and it is the part-time job item's held flag).
- `has_full_time_job`: the job held is the full-time job, the derived flag that holds the
  full-time job's item (merge of Story 5.4): `has_job` would mark the full-time offer
  taken while a part-time job is held, which the full-time job replaces.
- `has_summer_job` (Story 6.4): a summer job is taken and its July not yet paid, the
  summer job item's held flag: it isn't offered or takeable twice, and next year's offer
  comes again.
- `wage_after_tax`: the open month's wage less the month's tax (Story 6.5), never below
  0, 0 with no wage; spending is a share of it (rule 16).
- `tax_this_year`: the tax charged in the open month's game year so far (rule 3, Story
  6.5); the tax step has run when December's BSU step and the year end read it, so it is
  the year's tax then. `money`'s BSU deduction is limited to it (rule 9).
- `weekly_work_hours`: the open month's paid hours as weekly hours, exact (paid twelfths /
  52), 0 with none; rule 12's free time reads it.
- `average_wage_3m`: the wages of the open month and the two before / 3, exact; months with
  none, and months before the game, count 0 (rule 8).
- `steady_monthly_wage`: the open month's wage when all three months paid one above 0, else
  None (rule 8's steady wage).

Rule 8's facts (`average_wage_3m`, `steady_monthly_wage`) stay gross.

- `activity_spend_this_year` (FR-57, worked example 25, Story 9.5): what the applied
  activities of the open month's game year cost, by activity kind: each plan of a month in
  that year, each `AppliedActivity` with a cost above 0, under its choice record's
  `activity_kind` (an applied activity is a choice of kind `activity`). It reads only what
  the `planned_activities` step stored, so a planned activity counts once its month has
  ended, never before. A plan counts in its own month's year: December's plan is booked as
  January opens but stays in December's year, so the new year starts empty. In month 60,
  continuing books its plan and completes the life on month 60, so the figure then
  includes December. `(kind, kroner)` pairs, sorted by kind. One-off shifts aren't
  activities.
- `activity_spend_last_year` (FR-57, Story 9.5): since December's plan never shows in its
  own year's figure in years 1-4 (it is booked as January opens), January shows last
  year's whole spend: the same sum over the previous game year's plans, December
  included. Only in January of years 2-5 (months 13, 25, 37, 49); None in any other
  month, and None in January when nothing was spent last year, so no line shows.
- `invitations_received` and `invitations_applied` (#299, FR-50's CM-4 count): the
  invitation messages of the playthrough's lived months, and how many of them had their
  activity applied, summed over what the `planned_activities` step stored. The open month's
  invitations count once it has ended. Only the playtest record reads them.
- `activity_card_declined` (#411, FR-26): an activity applied in the lived month (the one
  before the open month, or month 60 on a completed life) was card-payable, didn't fit under
  the card's room, and the accounts paid it. Its entry is gone once the next month opens,
  so `credit`'s «Kortet ble avvist» row in the month summary reads this instead.
"""

from fractions import Fraction

from pydantic import BaseModel

from app.features.work.engine.hours import weekly_paid_hours
from app.features.work.engine.income import wage_in
from app.features.work.engine.jobs import held_job, work_section
from app.features.work.engine.plan import plan_for
from app.features.work.engine.plan_view import lived_month
from app.features.work.engine.summer import pending_summer
from app.features.work.engine.tax import tax_in, year_taxes
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import FULL_TIME_JOB
from app.shared.engine.ledger import year_of
from app.shared.engine.state import GameCore, section

# A game year's months: January is month 1, 13, 25, …
MONTHS_A_YEAR = 12
# Rule 8 reads the open month and the two before.
WAGE_MONTHS = 3


def _open_month(state: BaseModel) -> int:
    return section(state, GameCore).current_month


def has_job(state: BaseModel) -> bool:
    """`has_job`: a job is held."""
    return held_job(work_section(state)) is not None


def has_full_time_job(state: BaseModel) -> bool:
    """`has_full_time_job`: the job held is the full-time job."""
    held = held_job(work_section(state))
    return held is not None and held.option == FULL_TIME_JOB


def has_summer_job(state: BaseModel) -> bool:
    """`has_summer_job`: a summer job is taken and not yet paid."""
    return pending_summer(work_section(state)) is not None


def wage_after_tax(state: BaseModel) -> int:
    """`wage_after_tax`: the open month's wage less its tax, never below 0; 0 with none."""
    month = _open_month(state)
    record = wage_in(state, month)
    if record is None:
        return 0
    tax = tax_in(state, month)
    return max(record.amount - (tax.amount if tax is not None else 0), 0)


def tax_this_year(state: BaseModel) -> int:
    """`tax_this_year`: the tax charged in the open month's game year so far."""
    return year_taxes(state, _open_month(state))


def weekly_work_hours(state: BaseModel) -> Fraction:
    """`weekly_work_hours`: the open month's paid hours as weekly hours, 0 with none."""
    record = wage_in(state, _open_month(state))
    return weekly_paid_hours(record.paid_twelfths) if record is not None else Fraction(0)


def last_wages(state: BaseModel) -> list[int]:
    """The wages of the open month and the two before, oldest first, 0 for a month with
    none."""
    month = _open_month(state)
    wages = []
    for m in range(month - WAGE_MONTHS + 1, month + 1):
        record = wage_in(state, m)
        wages.append(record.amount if record is not None else 0)
    return wages


def average_wage_3m(state: BaseModel) -> Fraction:
    """`average_wage_3m`: the wages of the open month and the two before / 3, exact."""
    return Fraction(sum(last_wages(state)), WAGE_MONTHS)


def steady_monthly_wage(state: BaseModel) -> int | None:
    """`steady_monthly_wage`: the open month's wage when all three months paid above 0."""
    wages = last_wages(state)
    return wages[-1] if all(amount > 0 for amount in wages) else None


def _activity_spend_in(state: BaseModel, year: int) -> dict[str, int]:
    """The applied activities' cost in game year `year`, by activity kind (each above 0)."""
    kinds = {
        record.seq: record.activity_kind
        for record in section(state, ChoicesSection).records
        if record.activity_kind is not None
    }
    spent: dict[str, int] = {}
    for plan in work_section(state).plans:
        if year_of(plan.month) != year:
            continue
        for applied in plan.applied:
            kind = kinds.get(applied.choice_seq)
            if applied.cost > 0 and kind is not None:
                spent[kind] = spent.get(kind, 0) + applied.cost
    return spent


def activity_spend_this_year(state: BaseModel) -> tuple[tuple[str, int], ...]:
    """`activity_spend_this_year`: the applied activities' cost in the open month's game
    year, by activity kind, for each kind above 0, sorted by kind. Each plan counts in its
    own month's year (`year_of(plan.month)`), not the year it was booked in: December's is
    out of January's figure, and month 60's is in once the life completes on month 60."""
    return tuple(sorted(_activity_spend_in(state, year_of(_open_month(state))).items()))


def activity_spend_last_year(state: BaseModel) -> int | None:
    """`activity_spend_last_year`: in January of years 2-5, last game year's whole applied
    activity spend, December included; None in any other month, or with none spent."""
    month = _open_month(state)
    if month <= MONTHS_A_YEAR or (month - 1) % MONTHS_A_YEAR != 0:
        return None
    total = sum(_activity_spend_in(state, year_of(month) - 1).values())
    return total or None


def activity_card_declined(state: BaseModel) -> bool:
    """`activity_card_declined`: the card declined an activity of the lived month (#411)."""
    month = lived_month(state)
    plan = plan_for(work_section(state), month) if month is not None else None
    return plan is not None and any(item.card_declined for item in plan.applied)


def invitations_received(state: BaseModel) -> int:
    """`invitations_received`: the invitations that arrived in the lived months."""
    return sum(item.received for item in work_section(state).invitations)


def invitations_applied(state: BaseModel) -> int:
    """`invitations_applied`: those of them whose activity was applied in their month."""
    return sum(item.applied for item in work_section(state).invitations)
