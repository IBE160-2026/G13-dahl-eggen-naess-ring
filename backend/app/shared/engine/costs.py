"""Everyday costs as other slices read them (AD-16, Story 3.3). Pure.

A monthly cost an event option started is stored by `life` (its `RecurringCost`) and
read by every other slice only through the fact `everyday_costs`: a tuple of
`EverydayCost`, in the order they started. `money` charges them at the `everyday_costs`
slot and lists them in the bank; the rules for when a cost is charged and when it may be
stopped live here, so the charge, the view and the stop action agree.

A cost's `id` is the starting choice's cause key (`choice:<seq>`): an option has at most
one `monthly_cost`, so it is unique, and the bank, the stop action and «Hvorfor?» name the
cost the same way.
"""

from pydantic import BaseModel, ConfigDict


class EverydayCost(BaseModel):
    """A monthly cost an option started: charged from `from_month`, up to and including
    `stopped_month` once it is stopped. `card_payable` is kept for Epic 7's card."""

    model_config = ConfigDict(frozen=True)

    id: str
    amount: int
    card_payable: bool
    binding_months: int
    from_month: int
    stopped_month: int | None = None


def charged_in(cost: EverydayCost, month: int) -> bool:
    """Whether the cost is charged when game month `month` opens: from `from_month` on,
    and not after the month it was stopped in."""
    return cost.from_month <= month and (cost.stopped_month is None or month <= cost.stopped_month)


def first_stop_month(cost: EverydayCost) -> int:
    """The first month the cost may be stopped in: the binding's last month,
    `from_month + binding_months − 1` (a cost with no binding may be stopped at once)."""
    return cost.from_month + cost.binding_months - 1


def running_in(cost: EverydayCost, month: int) -> bool:
    """Whether the cost is running in `month`: charged from its `from_month` on (the month
    after the choice) and not stopped. Before `from_month` it isn't running yet."""
    return cost.stopped_month is None and cost.from_month <= month


def stoppable_in(cost: EverydayCost, month: int) -> bool:
    """Whether the cost is running in `month` and no binding is left. A cost is never
    stoppable before its first charge, so the choice's cost is charged at least once."""
    return running_in(cost, month) and month >= first_stop_month(cost)
