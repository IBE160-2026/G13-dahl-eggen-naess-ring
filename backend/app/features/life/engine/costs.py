"""Everyday costs that options started (rule 14, FR-23, Story 3.3): the `stop_cost` action
and the `everyday_costs` fact. Pure.

`life` stores each `monthly_cost` an option started as a `RecurringCost` (Story 2.5), and
`money` charges it through the fact `everyday_costs` (a tuple of the kernel's
`EverydayCost`, `shared/engine/costs.py`), never by reading this section. A cost's id is
the starting choice's cause key (`choice:<seq>`).

`stop_cost{cost}` stops a running cost from the bank. It refuses, in this order (NFR-7):
`wrong_step` while the start's setup is open, `cost_not_running` when no cost has that id,
it is already stopped, or it isn't charged yet (before its `from_month`, so a cost is
always charged once after the choice), and `cost_bound` while binding is left (the cost
may be stopped from `from_month + binding_months − 1`). It sets `stopped_month` to the
open month, so the month's charge stays and none follows; the action's effect starts next
month. A stop is no choice: it records nothing in `choices` and changes no wellbeing.
"""

from typing import Literal

from pydantic import BaseModel

from app.features.life.engine.section import LifeSection, RecurringCost
from app.shared.engine.actions import ActionModel
from app.shared.engine.context import KernelContext
from app.shared.engine.costs import EverydayCost, running_in, stoppable_in
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, section, with_section


class StopCostAction(ActionModel):
    """Stop the running everyday cost `cost` (its id, `choice:<seq>`) from next month."""

    type: Literal["stop_cost"]
    cost: str


def everyday_cost(cost: RecurringCost) -> EverydayCost:
    """A stored cost as other slices read it."""
    return EverydayCost(
        id=cost.cause,
        amount=cost.amount,
        card_payable=cost.card_payable,
        binding_months=cost.binding_months,
        from_month=cost.from_month,
        stopped_month=cost.stopped_month,
    )


def provide_everyday_costs(state: BaseModel) -> tuple[EverydayCost, ...]:
    """`everyday_costs`: every cost an option started, in order, stopped ones included."""
    return tuple(everyday_cost(cost) for cost in section(state, LifeSection).costs)


def apply_stop_cost[S: BaseModel](state: S, action: StopCostAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    life = section(state, LifeSection)
    month = section(state, GameCore).current_month
    index = next(
        (
            i
            for i, cost in enumerate(life.costs)
            if cost.cause == action.cost and running_in(everyday_cost(cost), month)
        ),
        None,
    )
    if index is None:
        raise ActionRefused("cost_not_running")
    if not stoppable_in(everyday_cost(life.costs[index]), month):
        raise ActionRefused("cost_bound")
    costs = list(life.costs)
    costs[index] = costs[index].model_copy(update={"stopped_month": month})
    return with_section(state, life.model_copy(update={"costs": costs}))
