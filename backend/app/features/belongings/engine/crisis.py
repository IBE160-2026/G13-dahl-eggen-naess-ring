"""The `belongings` slice's crisis option «Selg mopeden» (FR-32b, FR-29, rule 14, Story 7.7).
Pure.

`credit` runs the crisis month and collects each slice's options through the kernel's
crisis-option providers (`add_crisis_options`). `sell` is possible while a moped is owned
and can be sold now (`can_sell`: not a gift moped in the month it was taken); it lands now
and brings rule 14's resale value. Its effect, `crisis_sell`, is Story 8.3's `sell_moped`:
the choice record of kind `option` (option 1 on `moped`) and the resale value received under
that choice's cause.

`crisis_sell` isn't in `lists.yaml`: no content can use it, only the crisis step.
`register_crisis_options(builder)` registers its handler and the provider; `contrib.py`
calls it with one line.
"""

from typing import Any

from pydantic import BaseModel

from app.features.belongings.engine.moped import (
    SellMopedAction,
    apply_sell_moped,
    can_sell,
    owned_moped,
    resale_value,
)
from app.shared.engine.content_model import ConfigVersion, EffectParams, EffectRef
from app.shared.engine.crisis_options import CrisisOption
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.state import GameCore, section

CRISIS_SELL = "crisis_sell"
# The provider's place among the crisis-option providers (work 20, money 30).
CRISIS_OPTIONS_ORDER = 10


class CrisisSellParams(EffectParams):
    """`{kind: crisis_sell}`: sell the moped owned now, for its resale value."""


def _month(state: BaseModel) -> int:
    return section(state, GameCore).current_month


def sell_possible(state: BaseModel, params: CrisisSellParams, ctx: Any) -> bool:
    moped = owned_moped(state)
    return moped is not None and can_sell(moped, _month(state))


def apply_crisis_sell[S: BaseModel](state: S, params: CrisisSellParams, cause: str, ctx: Any) -> S:
    """As `sell_moped`, under the choice record it makes (`cause` is unused)."""
    return apply_sell_moped(state, SellMopedAction(type="sell_moped"), ctx)


def provide_crisis_options(state: BaseModel, ctx: Any) -> list[CrisisOption]:
    """«Selg mopeden», possible or not, with the resale value now."""
    month = _month(state)
    params = CrisisSellParams()
    possible = sell_possible(state, params, ctx)
    moped = owned_moped(state)
    config = getattr(ctx, "config", None)
    amount = (
        resale_value(config, moped, month)
        if possible and moped is not None and isinstance(config, ConfigVersion)
        else None
    )
    return [
        CrisisOption(
            id="sell",
            possible=possible,
            lands_month=month,
            effect=EffectRef(kind=CRISIS_SELL, params=params),
            amount=amount,
        )
    ]


def register_crisis_options(builder: KernelBuilder) -> None:
    """The `crisis_sell` handler and the provider (Story 7.7)."""
    builder.add_effect_handler(CRISIS_SELL, CrisisSellParams, sell_possible, apply_crisis_sell)
    builder.add_crisis_options(CRISIS_OPTIONS_ORDER, provide_crisis_options)
