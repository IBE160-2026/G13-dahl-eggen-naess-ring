"""The consumer loan (FR-25, FR-45, FR-48, rule 4, rule 6, rule 13, worked examples 3, 13
and 18g, Story 7.3). Pure.

**One set of rules.** Everything the loan costs is worked out here, and the take action,
the view, the debt steps and the read-only `GET /api/game/quote` (`credit/api.py`) all call
it, so the sheet's figures, the refusal and the instalments never disagree (AD-13, #123).
Every figure is config (`consumer_loan_*`, and the cap's `debt_and_loan_multiplier`); rates
are `Decimal` and every rounding goes through rule 2's `round_half_up`, but the cap, which
rule 4 rounds down.

- `loan_cap(state, config, facts)` is the one eligibility function. It refuses, in this
  order: `wrong_step` while the start's setup steps are open; `invalid_option` while the
  FR-18 row `consumer_loan` isn't open (before 18, rule 6) or in months 59-60 (rule 6: a
  loan can't clear a trigger at the last check); `loan_held` while a loan runs (one at a
  time); `no_steady_wage` without a wage in each of the last three months (rule 8); and
  `loan_cap_too_low` when the cap is below `consumer_loan_min`. Else it gives the cap:
  `debt_and_loan_multiplier` × the 3-month average wage (rule 8's debt line reads the
  same figure, #433), less the card and the payment plan (Story 7.8, #432; family loans
  never count), rounded down to `consumer_loan_step` (worked example 13: 3 × 8 452 −
  4 000 = 21 356, so 21 000).
- `annuity_payment(amount, term, rate)`: rule 4's `P × r / (1 − (1 + r)^−n)` with `r` the
  yearly rate / 12, rounded. `schedule` runs the loan month by month: each month's
  interest is the balance × `r`, rounded, and the instalment is the payment, or the whole
  balance after interest in the term's last month or when that is at most the payment.
  `quote` sums it (worked example 3, F1: 20 000 kr over 12 months is 1 805 × 11 + 1 808 =
  21 663 kr, 1 663 kr in interest).

**Taking it** `take_loan{amount, term}`: `loan_cap`'s refusals, then `invalid_option` for a
term not in `consumer_loan_terms`, then `amount_not_whole`, `amount_not_positive`,
`amount_out_of_range` (below the smallest loan or above the cap) and `amount_not_in_steps`
(not a whole number of steps). It records a choice of kind `option` on `consumer_loan`
(version 0: the library has no item for it), as taking the card does, and pays the loan
out now under that choice's cause (`ledger.lend`, `internal/transfer`: borrowed money is
never `in`). The loan is stored as a `ConsumerLoan`.

**Each month** from M + 1 for a loan taken in M (rule 4, worked example 18g): the `debt`
slot first charges the month's interest (`interest/charged`, `system:consumer_loan_interest`,
order 5, before the card bill: every interest before any instalment or bill), and later
the instalment (order 30, after the card bill and the family loan's instalment) by FR-45's
row `consumer_loan_instalment` under `system:consumer_loan`: covered from savings, then
charged even below 0. Each month is stored as a `LoanMonth`. The loan ends when nothing is
left; what is left at 20 is debt (`goals.debt`, rule 13), so «Avdrag igjen»
(`instalments_by_last`, shared with the payment plan) counts none past month 60 (#467).

**Paying off early** `pay_loan{amount}` (a money action, FR-45): `wrong_step`, `no_loan`,
then `amount_not_whole`, `amount_not_positive` and `amount_out_of_range` above the lower of
what is left and what the current account and savings hold. It pays at once with no fee
by row `consumer_loan` (`system:consumer_loan`); the payment stays, so the loan ends
sooner, and nothing left ends it.

**Fact:** `has_consumer_loan` (order 106), the derived flag content reads.
"""

import math
from collections.abc import Mapping
from decimal import Decimal
from fractions import Fraction
from typing import Literal, NamedTuple, cast

from pydantic import BaseModel, StrictFloat, StrictInt

from app.features.credit.engine.card import _whole, credit_section
from app.features.credit.engine.section import ConsumerLoan, LoanMonth
from app.shared.engine import ledger
from app.shared.engine.actions import ActionModel
from app.shared.engine.choices import record_choice
from app.shared.engine.content_model import ConfigVersion, LifeGoal, UnlockOption
from app.shared.engine.context import KernelContext
from app.shared.engine.format import format_kroner, format_percent
from app.shared.engine.ledger import LedgerSection, choice_cause
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.rounding import round_half_up
from app.shared.engine.state import LAST_MONTH, GameCore, section, with_section
from app.shared.engine.unlocks import is_open

CONSUMER_LOAN: UnlockOption = "consumer_loan"
# Rule 6: no consumer loan in months 59-60, so borrowing can't clear a trigger at the last
# check. The last month a loan can be taken.
LAST_LOAN_MONTH = LAST_MONTH - 2
MONTHS_PER_YEAR = 12
# The system causes of the loan's money (AD-9): its interest, and its instalments and
# early payoff. The payout is the choice that took it.
INTEREST_CAUSE = ledger.system_cause("consumer_loan_interest")
LOAN_CAUSE = ledger.system_cause("consumer_loan")
# The early payoff's smallest amount and step, in kroner (UX-DR44).
PAYOFF_MIN = 1
PAYOFF_STEP = 1


class TakeLoanAction(ActionModel):
    """Take a consumer loan of `amount` kroner over `term` months now."""

    type: Literal["take_loan"]
    amount: StrictInt | StrictFloat
    term: StrictInt


class PayLoanAction(ActionModel):
    """Pay `amount` kroner of the consumer loan back now."""

    type: Literal["pay_loan"]
    amount: StrictInt | StrictFloat


class LoanStep(NamedTuple):
    """One month of a loan's schedule: the interest charged, then the instalment paid."""

    interest: int
    instalment: int


class LoanQuote(BaseModel):
    """What a consumer loan of `amount` kroner over `term` months costs (FR-25, UX-DR25):
    the engine's figures as raw kroner and as formatted strings (AD-13). `monthly` is every
    instalment but the last; `total` is all the instalments; `cost` is the interest, what
    is paid back above the amount."""

    amount: int
    amount_text: str
    term: int
    term_text: str
    rate_text: str
    monthly: int
    monthly_text: str
    last: int
    last_text: str
    total: int
    total_text: str
    cost: int
    cost_text: str


# --- the rules -------------------------------------------------------------------------------


def monthly_rate(config: ConfigVersion) -> Decimal:
    """`r`: the yearly rate / 12, exact."""
    return config.figures.consumer_loan_rate.value / MONTHS_PER_YEAR


def annuity_payment(amount: int, term: int, rate: Decimal) -> int:
    """Rule 4's annuity: `P × r / (1 − (1 + r)^−n)`, rounded (rule 2); `rate` is the
    monthly `r`. At 0 % it is the amount / months, rounded."""
    if rate == 0:
        return round_half_up(Decimal(amount) / term)
    return round_half_up(Decimal(amount) * rate / (1 - (1 + rate) ** -term))


def loan_interest(balance: int, rate: Decimal) -> int:
    """One month's interest on `balance` at the monthly `rate` (rule 2); 0 on nothing."""
    if balance <= 0:
        return 0
    return round_half_up(Decimal(balance) * rate)


def instalment_due(after_interest: int, payment: int, last: bool) -> int:
    """The instalment: the whole balance after interest in the term's `last` month or when
    it is at most the payment, else the payment."""
    return after_interest if last or after_interest <= payment else payment


def walk_to_last(
    month: int, balance: int, rate: Decimal, payment: int, last_of_term: int
) -> tuple[int, int]:
    """The instalments after the open `month` on `balance` at the monthly `rate` up to month
    60, as the debt step charges them (the payment each month, the rest in the term's last,
    `last_of_term`): how many there are, and what is still owed after the last of them, 0
    when they pay it off by month 60, else what becomes debt at 20 (rule 13, #467, #493)."""
    count = 0
    while balance > 0 and month < LAST_MONTH:
        month += 1
        count += 1
        after = balance + loan_interest(balance, rate)
        balance = after - instalment_due(after, payment, month >= last_of_term)
    return count, balance


def instalments_by_last(
    month: int, balance: int, rate: Decimal, payment: int, last_of_term: int
) -> int:
    """How many instalments are left after the open `month` on `balance` at the monthly
    `rate`: the months until nothing is left, paying `payment` each month and the rest in
    the term's last (`last_of_term`), but none after month 60 (rule 13: what is left then is
    debt). The consumer loan's and the payment plan's «Avdrag igjen» both count with it
    (#467)."""
    return walk_to_last(month, balance, rate, payment, last_of_term)[0]


def schedule(config: ConfigVersion, amount: int, term: int) -> list[LoanStep]:
    """The loan run month by month with nothing paid early: each month's interest and
    instalment, as the debt steps charge them."""
    rate = monthly_rate(config)
    payment = annuity_payment(amount, term, rate)
    balance = amount
    steps: list[LoanStep] = []
    month = 1
    while balance > 0:
        interest = loan_interest(balance, rate)
        after = balance + interest
        paid = instalment_due(after, payment, month >= term)
        steps.append(LoanStep(interest=interest, instalment=paid))
        balance = after - paid
        month += 1
    return steps


def months_text(months: int) -> str:
    return "1 måned" if months == 1 else f"{months} måneder"


def quote(config: ConfigVersion, amount: int, term: int) -> LoanQuote:
    """What a loan of `amount` over `term` months costs, from its schedule."""
    steps = schedule(config, amount, term)
    total = sum(step.instalment for step in steps)
    monthly = steps[0].instalment if len(steps) > 1 else total
    last = steps[-1].instalment
    return LoanQuote(
        amount=amount,
        amount_text=format_kroner(amount),
        term=term,
        term_text=months_text(term),
        rate_text=format_percent(config.figures.consumer_loan_rate.value),
        monthly=monthly,
        monthly_text=format_kroner(monthly),
        last=last,
        last_text=format_kroner(last),
        total=total,
        total_text=format_kroner(total),
        cost=total - amount,
        cost_text=format_kroner(total - amount),
    )


def other_debt(state: BaseModel) -> int:
    """The debt the cap takes off (rule 4, FR-25): the card and the payment plan (Story 7.8,
    #432). Family loans never count (worked example 13)."""
    book = section(state, LedgerSection)
    return book.card.amount + book.payment_plan.amount


def loan_cap(state: BaseModel, config: ConfigVersion, facts: Mapping[str, object]) -> int:
    """The most the player can borrow now, or the refusal of why no loan can be taken."""
    if not facts["gift_done"]:
        raise ActionRefused("wrong_step")
    month = section(state, GameCore).current_month
    goal = cast("LifeGoal | None", facts.get("life_goal"))
    if not is_open(config, CONSUMER_LOAN, month, goal) or month > LAST_LOAN_MONTH:
        raise ActionRefused("invalid_option")
    if credit_section(state).loan is not None:
        raise ActionRefused("loan_held")
    if facts.get("steady_monthly_wage") is None:
        raise ActionRefused("no_steady_wage")
    figures = config.figures
    wage = Fraction(cast("Fraction | int", facts["average_wage_3m"]))
    room = figures.debt_and_loan_multiplier.value * wage - other_debt(state)
    step = figures.consumer_loan_step.value
    cap = math.floor(room / step) * step
    if cap < figures.consumer_loan_min.value:
        raise ActionRefused("loan_cap_too_low")
    return cap


def amount_ok(config: ConfigVersion, amount: int, cap: int) -> bool:
    """Whether `amount` is a loan the player can take under `cap`: from the smallest loan
    up to the cap, in whole steps (the quote route's `422 invalid_input`)."""
    figures = config.figures
    return (
        figures.consumer_loan_min.value <= amount <= cap
        and amount % figures.consumer_loan_step.value == 0
    )


def term_ok(config: ConfigVersion, term: int) -> bool:
    return term in config.figures.consumer_loan_terms.value


# --- taking the loan ---------------------------------------------------------------------------


def apply_take_loan[S: BaseModel](state: S, action: TakeLoanAction, ctx: KernelContext) -> S:
    config = ctx.config
    cap = loan_cap(state, config, ctx.facts)
    if not term_ok(config, action.term):
        raise ActionRefused("invalid_option")
    amount = _whole(action.amount)
    figures = config.figures
    if not figures.consumer_loan_min.value <= amount <= cap:
        raise ActionRefused("amount_out_of_range")
    if amount % figures.consumer_loan_step.value:
        raise ActionRefused("amount_not_in_steps")

    # Every refusal is above; the writes follow.
    month = section(state, GameCore).current_month
    state, seq = record_choice(
        state,
        month=month,
        event_id=CONSUMER_LOAN,
        event_version=0,
        option=0,
        stress=0,
        social=0,
        kind="option",
    )
    state = ledger.lend(state, amount, debt="consumer_loan", cause=choice_cause(seq))
    loan = ConsumerLoan(
        taken_month=month,
        amount=amount,
        term=action.term,
        payment=annuity_payment(amount, action.term, monthly_rate(config)),
        choice_seq=seq,
    )
    return with_section(state, credit_section(state).model_copy(update={"loan": loan}))


# --- the debt steps ---------------------------------------------------------------------------


def is_last(loan: ConsumerLoan, month: int) -> bool:
    """Whether `month`'s instalment is the term's last (rule 4): the loan taken in month M
    over n months has its instalments in M+1 to M+n."""
    return month >= loan.taken_month + loan.term


def loan_left(state: BaseModel) -> int:
    """What is left of the consumer loan, in kroner (the ledger's balance)."""
    return section(state, LedgerSection).consumer_loan.amount


def next_instalment(state: BaseModel, config: ConfigVersion, loan: ConsumerLoan) -> int:
    """The instalment the next month's debt step will charge if nothing is paid early
    before then: the payment, or what is left with that month's interest. The bank's
    «Neste avdrag» and next month's upcoming costs (Story 9.4) both read it."""
    month = section(state, GameCore).current_month + 1
    left = loan_left(state)
    after = left + loan_interest(left, monthly_rate(config))
    return instalment_due(after, loan.payment, is_last(loan, month))


def _due(state: BaseModel, month: int) -> ConsumerLoan | None:
    """The loan when `month`'s debt step charges it: taken before `month`, with something
    left."""
    loan = credit_section(state).loan
    if loan is None or loan.taken_month >= month or loan_left(state) <= 0:
        return None
    return loan


def _recorded[S: BaseModel](state: S, month: int, *, interest: int = 0, instalment: int = 0) -> S:
    """`month`'s `LoanMonth` with `interest` or `instalment` added (one record a month)."""
    credit = credit_section(state)
    old = next((record for record in credit.loan_months if record.month == month), None)
    record = LoanMonth(
        month=month,
        interest=(old.interest if old else 0) + interest,
        instalment=(old.instalment if old else 0) + instalment,
    )
    months = tuple(r for r in credit.loan_months if r.month != month) + (record,)
    return with_section(state, credit.model_copy(update={"loan_months": months}))


def apply_loan_interest[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The loan's interest for `month` (rule 4): the balance × the monthly rate, raising
    what is owed, before any instalment or bill."""
    if _due(state, month) is None:
        return state
    interest = loan_interest(loan_left(state), monthly_rate(ctx.config))
    if interest:
        state = ledger.charge_interest(state, interest, debt="consumer_loan", cause=INTEREST_CAUSE)
    return _recorded(state, month, interest=interest)


def apply_loan_instalment[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The loan's instalment for `month` (rule 4): always charged, even below 0. Nothing
    left ends the loan."""
    loan = _due(state, month)
    if loan is None:
        return state
    due = instalment_due(loan_left(state), loan.payment, is_last(loan, month))
    state = ledger.pay(
        state,
        due,
        cause=LOAN_CAUSE,
        flow_class="internal",
        part="transfer",
        row="consumer_loan_instalment",
    )
    state = _recorded(state, month, instalment=due)
    return _ended(state)


def _ended[S: BaseModel](state: S) -> S:
    """The loan gone once nothing is left of it."""
    if loan_left(state) > 0:
        return state
    return with_section(state, credit_section(state).model_copy(update={"loan": None}))


# --- paying off early ----------------------------------------------------------------------------


def payoff_max(state: BaseModel) -> int:
    """The most an early payoff can be: the lower of what is left and what the current
    account and savings hold (FR-45, #123)."""
    return min(loan_left(state), ledger.money_for_choices(state))


def apply_pay_loan[S: BaseModel](state: S, action: PayLoanAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    if credit_section(state).loan is None:
        raise ActionRefused("no_loan")
    amount = _whole(action.amount)
    if amount > payoff_max(state):
        raise ActionRefused("amount_out_of_range")

    state = ledger.pay(
        state,
        amount,
        cause=LOAN_CAUSE,
        flow_class="internal",
        part="transfer",
        row="consumer_loan",
    )
    return _ended(state)


# --- facts -------------------------------------------------------------------------------------


def has_consumer_loan(state: BaseModel) -> bool:
    """`has_consumer_loan`: a consumer loan is running."""
    return credit_section(state).loan is not None
