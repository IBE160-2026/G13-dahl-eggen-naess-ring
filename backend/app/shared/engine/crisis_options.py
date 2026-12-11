"""The crisis options (FR-32b, AD-21, Story 7.7): the model every provider returns. Pure.

A crisis month's step offers engine options from a fixed list (PRD addendum «Crisis event
schema»). `credit` runs the crisis, but most options change another slice's state, so each
slice that owns one registers `add_crisis_options(order, provide)` with the kernel, where
`provide(state, ctx) -> [CrisisOption]` says, for its own options, whether each is possible
now, the month its effect lands, the effect (an `EffectRef` to the slice's own effect
handler) and what it brings now in kroner, shown beside it. A provider never draws and never
writes. `credit` collects them through `ctx.crisis_options` (`KernelContext` and
`ViewContext`), adds its own (`card_off`, `ask_family`, `ignore`), and shows an option only
when the event has its text, it is possible, and it lands by month 60.

The model sits in `shared` because four slices and the kernel use it (the rule of two). It
imports only `content_model`.
"""

from collections.abc import Callable, Sequence
from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict

from app.shared.engine.content_model import EffectRef

# The fixed list (FR-32b), in the order a crisis step shows them.
CrisisOptionId = Literal[
    "sell",
    "extra_shifts",
    "take_job",
    "lower_spending",
    "withdraw_bsu",
    "payment_plan",
    "card_off",
    "ask_family",
    "ignore",
]
CRISIS_OPTION_IDS: tuple[CrisisOptionId, ...] = get_args(CrisisOptionId)


class CrisisOption(BaseModel):
    """One option a provider offers in a crisis step.

    - `possible`: it can be taken on the state now (FR-32b «only when it's possible»).
    - `lands_month`: the month its effect lands (the open month for «now», M + 1 for a
      change from next month); an option landing after month 60 is never shown.
    - `effect`: the effect `credit` applies through `effects.apply_effects`, or None for
      `credit`'s own options, which it applies itself.
    - `amount`: what it brings now in kroner (the moped's resale value, what a BSU
      withdrawal pays to the current account), shown; None when it brings nothing now.
    """

    model_config = ConfigDict(frozen=True)

    id: CrisisOptionId
    possible: bool
    lands_month: int
    effect: EffectRef | None = None
    amount: int | None = None


# `provide(state, ctx) -> [CrisisOption]`: `ctx` is a `KernelContext`, or the `ViewContext`
# when the view lists the step's options. It never draws and never writes.
CrisisOptions = Callable[[BaseModel, Any], Sequence[CrisisOption]]
