"""Next month's known costs (FR-57, AD-21, Story 9.4): the model every provider returns. Pure.

A slice that charges when a month opens registers `add_upcoming_costs(order, provide)`
with the kernel; `provide(state, ctx) -> [UpcomingCost]` lists what the open phase of
M + 1 will charge, read from the stored state of M with no new choices. A provider never
draws (it gets `PLAN_SEED`'s draws, which it never uses) and never writes. `pipeline
.upcoming_costs` runs the providers once per view, in order, and `explain` builds the
bank's «Hva kommer neste måned» from the list.

The model sits in `shared` because four slices and the kernel use it (the rule of two).
`text` is the row's engine text, `amount` the kroner (above 0 for a charge, 0 or more for
a balance; the view gives it its sign), and `cause`, `flow_class` and `part` the ledger
entry the charge will book, so a test can compare the listed charges with what M + 1
books (`out/costs` and `tax/tax`).
`balance=True` marks a row shown as a debt's current balance, not a charge (FR-57: the
card shows its current balance, not a forecast): it is left out of the total and out of
that test.

`UpcomingWage` (review of #421) is no cost: a provider adds it when M + 1 pays a wage, with
the wage after tax, so `explain` can say that spending comes on top (spending is a share of
that wage, FR-23) without reading another slice. `work` adds it; it is never a row, never in
the total and never in the test. `Upcoming` is either one.
"""

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.shared.engine.ledger import FlowClass


class UpcomingCost(BaseModel):
    """One row of next month's known costs."""

    model_config = ConfigDict(frozen=True)

    # Unique within the list: «work.tax», «money.cost_mobile», «money.cost.choice:4».
    key: str
    # The row's engine text («Mobilabonnement»). A provider has no nickname, so a
    # `{nickname}` in an event title is left as written and `explain` fills it.
    text: str
    # Kroner: above 0 for a charge, 0 or more for a balance (0 kr owed); the view shows it
    # as money out.
    amount: int
    # The ledger entry the charge books: its cause key, flow class and part.
    cause: str
    flow_class: FlowClass
    part: str
    # A debt's current balance (FR-57's card), not a charge: out of the total and the test.
    balance: bool = False

    @model_validator(mode="after")
    def _amount_fits_the_kind(self) -> "UpcomingCost":
        if self.amount < 0 or (self.amount == 0 and not self.balance):
            raise ValueError("a charge is above 0 kr, a balance 0 kr or more")
        return self


class UpcomingWage(BaseModel):
    """M + 1 pays a wage: the wage after tax, above 0 (not a cost; see the module doc)."""

    model_config = ConfigDict(frozen=True)

    amount: int = Field(gt=0)


# What a provider returns: next month's costs, and whether it pays a wage.
Upcoming = UpcomingCost | UpcomingWage
