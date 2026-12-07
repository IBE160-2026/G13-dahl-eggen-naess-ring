"""Savings interest (rule 2, FR-22, Story 3.1): the `savings_interest` month step. Pure.

It runs at the `savings_interest` slot when a month opens (rule 1's place), on the
savings balance at that point: `balance × savings_interest_rate / 12`, rounded half up
by the one rule 2 function. An amount of 0 kr makes no ledger call. The step writes
`money.interest = {month, basis, amount}` every month, basis 0 when savings are 0, so
the hub's chip knows what the month did. A month step never refuses.
"""

from decimal import Decimal

from pydantic import BaseModel

from app.features.money.engine.section import InterestRecord, MoneySection
from app.shared.engine import ledger
from app.shared.engine.context import KernelContext
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.rounding import round_half_up
from app.shared.engine.state import section, with_section

MONTHS_PER_YEAR = 12


def monthly_interest(balance: int, rate: Decimal) -> int:
    """One month's interest on `balance` at the yearly `rate`: balance × rate / 12,
    rounded half up (rule 2); 0 on a balance of 0 or below."""
    if balance <= 0:
        return 0
    return round_half_up(Decimal(balance) * rate / MONTHS_PER_YEAR)


def apply_savings_interest[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """Credits the month's savings interest and records it."""
    basis = max(section(state, LedgerSection).savings.amount, 0)
    amount = monthly_interest(basis, ctx.config.figures.savings_interest_rate.value)
    if amount:
        state = ledger.add_interest(state, amount, account="savings")
    record = InterestRecord(month=month, basis=basis, amount=amount)
    money = section(state, MoneySection)
    return with_section(state, money.model_copy(update={"interest": record}))
