"""Savings interest (rule 2, FR-22, Story 3.1): the `savings_interest` month step. Pure.

It runs at the `savings_interest` slot when a month opens (rule 1's place), on the
savings balance at that point: `balance × savings_interest_rate / 12`, rounded half up
by the one rule 2 function. An amount of 0 kr makes no ledger call. The step writes
`money.interest = {month, basis, amount, rate}` every month, basis 0 when savings are 0,
so the hub's chip knows what the month did and its sheet shows the rate that was used.
A month step never refuses.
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


# The system cause of savings interest (AD-9).
SAVINGS_INTEREST_CAUSE = ledger.system_cause("savings_interest")


def exact_monthly_interest(balance: int, rate: Decimal) -> Decimal:
    """One month's interest on `balance` at the yearly `rate` before rounding:
    balance × rate / 12; 0 on a balance of 0 or below."""
    if balance <= 0:
        return Decimal(0)
    return Decimal(balance) * rate / MONTHS_PER_YEAR


def monthly_interest(balance: int, rate: Decimal) -> int:
    """One month's interest on `balance` at the yearly `rate`, rounded half up (rule 2)."""
    return round_half_up(exact_monthly_interest(balance, rate))


def is_whole(balance: int, rate: Decimal) -> bool:
    """Whether the month's interest on `balance` is whole kroner before rounding."""
    exact = exact_monthly_interest(balance, rate)
    return exact == exact.to_integral_value()


def apply_savings_interest[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """Credits the month's savings interest and records it."""
    basis = max(section(state, LedgerSection).savings.amount, 0)
    rate = ctx.config.figures.savings_interest_rate.value
    amount = monthly_interest(basis, rate)
    if amount:
        state = ledger.add_interest(state, amount, account="savings", cause=SAVINGS_INTEREST_CAUSE)
    record = InterestRecord(month=month, basis=basis, amount=amount, rate=rate)
    money = section(state, MoneySection)
    return with_section(state, money.model_copy(update={"interest": record}))
