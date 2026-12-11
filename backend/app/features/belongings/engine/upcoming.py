"""The moped's upcoming costs (FR-57, FR-23, rule 14, Story 9.4, AD-21). Pure.

`upcoming_moped_costs` (order 30, after `money`'s bills at 20) lists what the fixed-cost
step will charge for the moped in M + 1, with the step's own rules: a moped got before
M + 1 (`got_month`, so one bought or given in M is charged from M + 1), its monthly
insurance (`monthly_insurance`, less the parents' share while they pay part), then fuel in
a fuel month (`monthly_fuel`), each under the moped's choice cause as `out/costs`. Named by
`belongings` `upcoming.moped_insurance` and `upcoming.moped_fuel`. It never draws: the
parents' share is the stored result.

Story 8.5: `upcoming_car_fuel` (order 31, right after the moped's) lists the car's fuel in
M + 1 while the car is borrowed then (the pick applied, as the fuel step applies it) and the
licence is held, under `system:car_fuel` as `out/costs`, named `upcoming.car_fuel`.
"""

from pydantic import BaseModel

from app.features.belongings.engine.car import CAR_FUEL, borrows_next_month, car_fuel
from app.features.belongings.engine.licences import holds
from app.features.belongings.engine.moped import (
    belongings,
    monthly_fuel,
    monthly_insurance,
    owned_moped,
)
from app.shared.engine import ledger
from app.shared.engine.context import KernelContext
from app.shared.engine.format import render
from app.shared.engine.state import GameCore, section
from app.shared.engine.upcoming import UpcomingCost

BELONGINGS_TEXTS = "belongings"


def upcoming_moped_costs(state: BaseModel, ctx: KernelContext) -> list[UpcomingCost]:
    """The moped's insurance and fuel M + 1 will charge, in the step's order."""
    month = section(state, GameCore).current_month + 1
    moped = owned_moped(state)
    if moped is None or month <= moped.got_month:
        return []
    cause = ledger.choice_cause(moped.choice_seq)
    costs = (
        ("insurance", monthly_insurance(ctx.config, belongings(state).parents_pay_insurance)),
        ("fuel", monthly_fuel(ctx.config, month)),
    )
    return [
        UpcomingCost(
            key=f"belongings.moped_{name}",
            text=render(ctx.content.text(BELONGINGS_TEXTS, f"upcoming.moped_{name}").text, {}),
            amount=amount,
            cause=cause,
            flow_class="out",
            part="costs",
        )
        for name, amount in costs
        if amount > 0
    ]


def upcoming_car_fuel(state: BaseModel, ctx: KernelContext) -> list[UpcomingCost]:
    """The car's fuel M + 1 will charge while it is borrowed then (Story 8.5)."""
    amount = car_fuel(ctx.config)
    if not holds(state, "car") or not borrows_next_month(state) or amount <= 0:
        return []
    return [
        UpcomingCost(
            key="belongings.car_fuel",
            text=render(ctx.content.text(BELONGINGS_TEXTS, "upcoming.car_fuel").text, {}),
            amount=amount,
            cause=ledger.system_cause(CAR_FUEL),
            flow_class="out",
            part="costs",
        )
    ]
