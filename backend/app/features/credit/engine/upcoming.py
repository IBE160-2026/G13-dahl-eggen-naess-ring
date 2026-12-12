"""`credit`'s upcoming costs (FR-57, FR-25, FR-26, FR-27, FR-32b, rule 4, rule 5, rule 15,
Stories 7.3, 7.4, 7.8, 9.4 and #422, AD-21). Pure.

Four providers, at orders 50-59 (after `work`'s tax at 10, `money`'s bills at 20,
`belongings`' moped at 30 and `money`'s everyday costs at 40, as the `debt` step comes after
the cost steps when a month opens), in the order the `debt` step charges:

- `upcoming_family` (order 50) lists the family loan's next instalment, the first of its
  stored instalments, as the `debt` step's `family_instalment` (order 20) will pay it in
  M + 1: the same amount (the last instalment makes the total exact, and a postponed one
  has moved to the end), under `system:family` as `internal/transfer`, named by `credit`'s
  `summary.instalment` («Avdrag til mamma»). A loan taken in M is charged from M + 1, so it
  is listed the month it is taken. It is listed as what M + 1 charges when the accounts
  cover it; when they don't, M + 1 postpones it (rule 12's stress) and charges nothing.
- `upcoming_loan` (order 51) lists the consumer loan's next instalment, as the `debt`
  step's `loan_instalment` (order 30) charges it in M + 1: `loan.next_instalment`, the same
  function the bank's «Neste avdrag» reads, the term's last instalment included, under
  `system:consumer_loan` as `internal/transfer`, named by `summary.loan_instalment`.
- `upcoming_plan` (order 52, Story 7.8) lists the payment plan's next instalment, as the
  `debt` step's `plan_instalment` (order 40) charges it in M + 1: `plan.next_instalment`,
  the bank's «Neste avdrag», under `system:payment_plan` as `internal/transfer`, named by
  `summary.plan_instalment`. A plan taken in M is listed the month it is taken.
- `upcoming_card` (order 59) lists the card as its current balance (FR-57: «the card is
  shown as its current balance, not a forecast»): `UpcomingCost(balance=True)`, the
  ledger's card balance, 0 kr included, named as the card panel names the card. It is left
  out of the total and out of `tests/test_upcoming.py`'s comparison. The card bill is not
  listed as a charge (#422, decided with the main session on 2026-12-11): what M + 1's bill
  takes depends on what M + 1 puts on the card before the `debt` step (everyday costs and
  spending go on the card while card use is on), on the interest a bill not paid in full
  charges first, and on what the accounts hold then, so no figure read from M's state is
  what M + 1 charges.

They never draw and never write. All four book `internal/transfer`, which savings cover
too, so the pair isn't in `tests/test_upcoming.py`'s `COMPARED`: `credit`'s own tests
(`test_family.py`, `test_loan.py`, `test_plan.py`, `test_credit_engine.py`) compare what
they list with what M + 1 books.
"""

from pydantic import BaseModel

from app.features.credit.engine.bill import CARD_BILL_CAUSE
from app.features.credit.engine.card import CREDIT_CARD, card_balance, credit_section
from app.features.credit.engine.family import FAMILY_CAUSE
from app.features.credit.engine.loan import LOAN_CAUSE, loan_left, next_instalment
from app.features.credit.engine.plan import PLAN_CAUSE, plan_left
from app.features.credit.engine.plan import next_instalment as next_plan_instalment
from app.shared.engine.context import KernelContext
from app.shared.engine.format import render
from app.shared.engine.upcoming import UpcomingCost

CREDIT_TEXTS = "credit"
TEASER_TEXTS = "teaser"
UPCOMING_FAMILY_KEY = "credit.family_loan"
UPCOMING_LOAN_KEY = "credit.consumer_loan"
UPCOMING_PLAN_KEY = "credit.payment_plan"
UPCOMING_CARD_KEY = "credit.card"


def _text(ctx: KernelContext, key: str) -> str:
    return render(ctx.content.text(CREDIT_TEXTS, key).text, {})


def upcoming_family(state: BaseModel, ctx: KernelContext) -> list[UpcomingCost]:
    """The family loan's next instalment, or nothing with no family loan running."""
    loan = credit_section(state).family_loan
    if loan is None or not loan.instalments:
        return []
    return [
        UpcomingCost(
            key=UPCOMING_FAMILY_KEY,
            text=_text(ctx, "summary.instalment"),
            amount=loan.instalments[0],
            cause=FAMILY_CAUSE,
            flow_class="internal",
            part="transfer",
        )
    ]


def upcoming_loan(state: BaseModel, ctx: KernelContext) -> list[UpcomingCost]:
    """The consumer loan's next instalment, or nothing with no loan running."""
    loan = credit_section(state).loan
    if loan is None or loan_left(state) <= 0:
        return []
    return [
        UpcomingCost(
            key=UPCOMING_LOAN_KEY,
            text=_text(ctx, "summary.loan_instalment"),
            amount=next_instalment(state, ctx.config, loan),
            cause=LOAN_CAUSE,
            flow_class="internal",
            part="transfer",
        )
    ]


def upcoming_plan(state: BaseModel, ctx: KernelContext) -> list[UpcomingCost]:
    """The payment plan's next instalment, or nothing with no plan running."""
    plan = credit_section(state).plan
    if plan is None or plan_left(state) <= 0:
        return []
    return [
        UpcomingCost(
            key=UPCOMING_PLAN_KEY,
            text=_text(ctx, "summary.plan_instalment"),
            amount=next_plan_instalment(state, ctx.config, plan),
            cause=PLAN_CAUSE,
            flow_class="internal",
            part="transfer",
        )
    ]


def upcoming_card(state: BaseModel, ctx: KernelContext) -> list[UpcomingCost]:
    """The card held, as what it owes now (a balance row), or nothing with no card."""
    if credit_section(state).card is None:
        return []
    item = ctx.content.options.get(CREDIT_CARD)
    if item is not None:
        name = item.name
    else:
        name = ctx.content.text(TEASER_TEXTS, "name.credit_card").text
    return [
        UpcomingCost(
            key=UPCOMING_CARD_KEY,
            text=name,
            amount=card_balance(state),
            # A balance books nothing; the cause is the entry its bill books.
            cause=CARD_BILL_CAUSE,
            flow_class="internal",
            part="transfer",
            balance=True,
        )
    ]
