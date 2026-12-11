"""Next month's tax as an upcoming cost (FR-57, FR-21, Story 9.4, AD-21). Pure.

The provider runs `work`'s own income step and tax step for M + 1 on the stored state of
M (a frozen model, so the steps work on a copy that is never stored), then reads the tax
that M + 1 would charge (`tax_in`). The listed amount is the amount charged, with no rule
repeated here. Tax is the only thing `work` charges; the wage itself is money in. The
row's text is the month summary's tax title (`work` `summary.tax`). It never draws: the
income and tax steps draw nothing.
"""

from pydantic import BaseModel

from app.features.work.engine.income import apply_income
from app.features.work.engine.tax import TAX_CAUSE, apply_tax, tax_in
from app.shared.engine.context import KernelContext
from app.shared.engine.format import render
from app.shared.engine.state import GameCore, section
from app.shared.engine.upcoming import UpcomingCost

WORK_TEXTS = "work"
TAX_KEY = "work.tax"


def upcoming_tax(state: BaseModel, ctx: KernelContext) -> list[UpcomingCost]:
    """The tax M + 1 will charge, or nothing when it charges none."""
    month = section(state, GameCore).current_month + 1
    after = apply_tax(apply_income(state, ctx, month), ctx, month)
    record = tax_in(after, month)
    if record is None or record.amount <= 0:
        return []
    return [
        UpcomingCost(
            key=TAX_KEY,
            text=render(ctx.content.text(WORK_TEXTS, "summary.tax").text, {}),
            amount=record.amount,
            cause=TAX_CAUSE,
            flow_class="tax",
            part="tax",
        )
    ]
