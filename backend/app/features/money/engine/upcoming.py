"""`money`'s upcoming costs (FR-57, FR-23, Story 9.4, AD-21). Pure.

Two providers, each reading the stored state of M and the same rules as the steps that
charge in M + 1, so the list and the charge agree:

- `upcoming_bills` (order 20): the mobile, then the ticket while no moped is owned, from the
  month the player turns `own_bills_age` (`pays_own_bills`, `own_bills_due`, as the
  fixed-cost step), named by the bank's `entry.cost_mobile` and `entry.cost_transport`.
- `upcoming_everyday_costs` (order 40): each everyday cost `charged_in` M + 1 (a cost
  stopped in M is not; a cost an option in M started from M + 1 is), named by its event's
  title as the bank's list names it (`cost_title`), else `entry.out_costs`.

Spending is not listed (FR-23 keeps it apart from fixed and everyday costs, and it is a
share of next month's wage capped at the account); `explain` notes that it comes on top.
The unexpected expense is not listed either (FR-24: it is meant to surprise). Neither
provider draws or writes.
"""

from pydantic import BaseModel

from app.features.money.engine.costs import everyday_costs, own_bills_due, pays_own_bills
from app.features.money.engine.view import COST_KINDS, MONEY_TEXTS, cost_title
from app.shared.engine.content_model import LibraryVersion
from app.shared.engine.context import KernelContext
from app.shared.engine.costs import charged_in
from app.shared.engine.format import render
from app.shared.engine.state import GameCore, section
from app.shared.engine.upcoming import UpcomingCost


def _text(library: LibraryVersion, key: str) -> str:
    return render(library.text(MONEY_TEXTS, key).text, {})


def _next_month(state: BaseModel) -> int:
    return section(state, GameCore).current_month + 1


def upcoming_bills(state: BaseModel, ctx: KernelContext) -> list[UpcomingCost]:
    """The mobile and the ticket M + 1 will charge (rule 14), in the fixed-cost step's order."""
    if not pays_own_bills(_next_month(state), ctx.config):
        return []
    owns_moped = bool(ctx.facts.get("owns_moped"))
    return [
        UpcomingCost(
            key=f"money.{COST_KINDS[cause]}",
            text=_text(ctx.content, f"entry.{COST_KINDS[cause]}"),
            amount=amount,
            cause=cause,
            flow_class="out",
            part="costs",
        )
        for cause, amount in own_bills_due(ctx.config, owns_moped)
        if amount > 0
    ]


def upcoming_everyday_costs(state: BaseModel, ctx: KernelContext) -> list[UpcomingCost]:
    """Each everyday cost M + 1 will charge, in the order they started."""
    month = _next_month(state)
    fallback = _text(ctx.content, "entry.out_costs")
    return [
        UpcomingCost(
            key=f"money.cost.{cost.id}",
            text=cost_title(state, ctx.content, cost.id, None) or fallback,
            amount=cost.amount,
            cause=cost.id,
            flow_class="out",
            part="costs",
        )
        for cost in everyday_costs(ctx.facts)
        if charged_in(cost, month) and cost.amount > 0
    ]
