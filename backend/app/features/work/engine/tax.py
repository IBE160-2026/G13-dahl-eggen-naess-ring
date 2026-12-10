"""Rule 3: tax on wages (FR-21, Story 6.5). Pure; `Decimal` only.

The year's income `I` is the wages paid in a game year (`ledger.year_of`: game month 1 is
January) up to and including the month: a wage belongs to the year it is paid. The year's
tax is the sum of three parts, rounded once through rule 2's function (the parts are never
rounded one by one):

- trygdeavgift: 0 when `I` is at or under config's `trygdeavgift_lower_limit`, else
  `min(rate × I, trygdeavgift_cap_rate × (I − lower limit))`, the rate from
  `trygdeavgift_rates` for the player's age in whole years that month (5.1 % at 15-16,
  7.6 % from 17: rule 11's «game years 1-2»);
- income tax: `income_tax_rate × max(I − minstefradrag − personfradrag, 0)`, where the
  minstefradrag is `min(minstefradrag_rate × I, minstefradrag_max)`;
- trinnskatt step 1: `trinnskatt_rate × max(I − trinnskatt_threshold, 0)` (higher steps
  are not modelled).

Worked example 5: 110 000 kr at 18 pays 2 588 kr, all of it trygdeavgift.

The tax step runs in the `tax` slot when a month opens, right after the income step (rule
1): it charges the increase in the year's tax, `max(year's tax − the tax already charged
this game year, 0)`, under the system cause `tax` (AD-9: flow class `tax`, charged like an
`always` row, so savings cover first and then the current account may go below 0), and
records it in `work.taxes`. A month whose tax didn't rise charges and records nothing; in
January the year's income starts again from 0. The 50 % frikort withholding is not
modelled (rule 3). A month step never refuses.
"""

from decimal import Decimal

from pydantic import BaseModel

from app.features.work.engine.jobs import work_section
from app.features.work.engine.section import TaxRecord
from app.shared.engine import ledger
from app.shared.engine.content_model import ConfigVersion
from app.shared.engine.context import KernelContext
from app.shared.engine.ledger import year_of
from app.shared.engine.rounding import round_half_up
from app.shared.engine.selection import age_in_months
from app.shared.engine.state import with_section

# The system cause of the month's tax (AD-9).
TAX_CAUSE = ledger.system_cause("tax")
MONTHS_PER_YEAR = 12


def trygdeavgift_rate(month: int, config: ConfigVersion) -> Decimal:
    """Trygdeavgift's rate for the player's age in `month` (rule 3, rule 11)."""
    age = age_in_months(month) // MONTHS_PER_YEAR
    rows = [row for row in config.figures.trygdeavgift_rates.value if row.from_age <= age]
    # The config check makes the table start at 15, the first age of the game.
    return rows[-1].rate


def trygdeavgift(income: int, month: int, config: ConfigVersion) -> Decimal:
    """Trygdeavgift on a year's `income`, exact: 0 at or under the lower limit, else the
    age's rate of the whole income, never more than the cap rate of the income over it."""
    figures = config.figures
    limit = figures.trygdeavgift_lower_limit.value
    if income <= limit:
        return Decimal(0)
    return min(
        trygdeavgift_rate(month, config) * income,
        figures.trygdeavgift_cap_rate.value * (income - limit),
    )


def income_tax(income: int, config: ConfigVersion) -> Decimal:
    """Income tax on ordinary income (the income less the minstefradrag) above the
    personfradrag, exact."""
    figures = config.figures
    minstefradrag = min(figures.minstefradrag_rate.value * income, figures.minstefradrag_max.value)
    ordinary = income - minstefradrag - figures.personfradrag.value
    return figures.income_tax_rate.value * max(ordinary, Decimal(0))


def trinnskatt(income: int, config: ConfigVersion) -> Decimal:
    """Trinnskatt step 1 on the gross income above its threshold, exact."""
    figures = config.figures
    over = income - figures.trinnskatt_threshold.value
    return figures.trinnskatt_rate.value * max(over, 0)


def year_tax(income: int, month: int, config: ConfigVersion) -> int:
    """The year's tax on `income` wages, the three parts summed and rounded once (rule 3)."""
    total = trygdeavgift(income, month, config) + income_tax(income, config)
    return round_half_up(total + trinnskatt(income, config))


def year_wages(state: BaseModel, month: int) -> int:
    """The wages paid in `month`'s game year up to and including `month`."""
    year = year_of(month)
    return sum(
        record.amount
        for record in work_section(state).wages
        if year_of(record.month) == year and record.month <= month
    )


def year_taxes(state: BaseModel, month: int) -> int:
    """The tax charged in `month`'s game year up to and including `month`."""
    year = year_of(month)
    return sum(
        record.amount
        for record in work_section(state).taxes
        if year_of(record.month) == year and record.month <= month
    )


def tax_in(state: BaseModel, month: int) -> TaxRecord | None:
    """The tax charged when `month` opened, or None."""
    return next((record for record in work_section(state).taxes if record.month == month), None)


def apply_tax[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """Charges the increase in the year's tax and records it; nothing when it didn't rise."""
    due = year_tax(year_wages(state, month), month, ctx.config)
    amount = max(due - year_taxes(state, month), 0)
    if amount <= 0:
        return state
    state = ledger.pay(state, amount, cause=TAX_CAUSE, flow_class="tax", part="tax", row="always")
    work = work_section(state)
    record = TaxRecord(month=month, amount=amount)
    return with_section(state, work.model_copy(update={"taxes": (*work.taxes, record)}))
