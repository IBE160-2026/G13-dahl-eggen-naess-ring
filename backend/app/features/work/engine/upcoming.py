"""Next month's tax as an upcoming cost (FR-57, FR-21, Story 9.4, AD-21). Pure.

The provider runs `work`'s own income step and tax step for M + 1 on the stored state of
M (a frozen model, so the steps work on a copy that is never stored), then reads the tax
that M + 1 would charge (`tax_in`). The listed amount is the amount charged, with no rule
repeated here. Tax is the only thing `work` charges; the wage itself is money in. The
row's text is the month summary's tax title (`work` `summary.tax`). It never draws: the
income and tax steps draw nothing. It also adds `UpcomingWage`, M + 1's wage after tax
(the `wage_after_tax` fact M + 1 will give, which spending is a share of), when above 0, so
`explain` can note that spending comes on top (review of #421).
"""

from pydantic import BaseModel

from app.features.work.engine.income import apply_income, wage_in
from app.features.work.engine.tax import TAX_CAUSE, apply_tax, tax_in
from app.shared.engine.context import KernelContext
from app.shared.engine.format import render
from app.shared.engine.state import GameCore, section
from app.shared.engine.upcoming import Upcoming, UpcomingCost, UpcomingWage

WORK_TEXTS = "work"
TAX_KEY = "work.tax"


def upcoming_tax(state: BaseModel, ctx: KernelContext) -> list[Upcoming]:
    """The tax M + 1 will charge, if any, then `UpcomingWage` with M + 1's wage after tax
    when it pays one (the job, a summer job, or one-off shifts paid after a quit)."""
    month = section(state, GameCore).current_month + 1
    after = apply_tax(apply_income(state, ctx, month), ctx, month)
    record = tax_in(after, month)
    tax = record.amount if record is not None else 0
    wage = wage_in(after, month)
    out: list[Upcoming] = []
    if tax > 0:
        out.append(
            UpcomingCost(
                key=TAX_KEY,
                text=render(ctx.content.text(WORK_TEXTS, "summary.tax").text, {}),
                amount=tax,
                cause=TAX_CAUSE,
                flow_class="tax",
                part="tax",
            )
        )
    left = (wage.amount if wage is not None else 0) - tax
    if left > 0:
        out.append(UpcomingWage(amount=left))
    return out
