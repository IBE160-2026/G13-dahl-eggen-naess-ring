"""The consumer loan's upcoming cost (FR-57, FR-25, rule 4, Stories 7.3 and 9.4, AD-21).
Pure.

`upcoming_loan` (order 50, after `work`'s tax at 10, `money`'s bills at 20, `belongings`'
moped at 30 and `money`'s everyday costs at 40, as the `debt` step comes after the cost
steps when a month opens) lists the instalment the `debt` step will charge in M + 1 for a
loan running in M: `loan.next_instalment`, the same function the bank's «Neste avdrag»
reads, under `system:consumer_loan` as `internal/transfer`, named by `credit`'s
`summary.loan_instalment`. A loan taken in M is charged from M + 1, so it is listed the
month it is taken. It never draws and never writes. `tests/test_upcoming.py` compares it
with the instalment M + 1 books.
"""

from pydantic import BaseModel

from app.features.credit.engine.card import credit_section
from app.features.credit.engine.loan import LOAN_CAUSE, loan_left, next_instalment
from app.shared.engine.context import KernelContext
from app.shared.engine.format import render
from app.shared.engine.upcoming import UpcomingCost

CREDIT_TEXTS = "credit"
UPCOMING_LOAN_KEY = "credit.consumer_loan"


def upcoming_loan(state: BaseModel, ctx: KernelContext) -> list[UpcomingCost]:
    """The consumer loan's next instalment, or nothing with no loan running."""
    loan = credit_section(state).loan
    if loan is None or loan_left(state) <= 0:
        return []
    amount = next_instalment(state, ctx.config, loan)
    text = ctx.content.text(CREDIT_TEXTS, "summary.loan_instalment").text
    return [
        UpcomingCost(
            key=UPCOMING_LOAN_KEY,
            text=render(text, {}),
            amount=amount,
            cause=LOAN_CAUSE,
            flow_class="internal",
            part="transfer",
        )
    ]
