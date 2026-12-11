"""The `money` slice's crisis options (FR-32b, rule 9, rule 16, Story 7.7). Pure.

`credit` runs the crisis month and collects each slice's options through the kernel's
crisis-option providers (`add_crisis_options`); `money` owns two:

- `lower_spending`: possible while the level next month spends at is above `low`; it lands
  next month (rule 16: a level picked now applies from the next month). Its effect,
  `crisis_lower_spending`, picks the level one below that, as `set_spending_level` does.
- `withdraw_bsu`: possible while the BSU is open and holds money; it lands now and brings
  what reaches the current account (`bsu.withdrawal`). Its effect, `crisis_withdraw_bsu`, is
  `bsu_withdraw`: the deductions received leave the BSU, the rest moves to the current account
  under `system:bsu_withdrawal`, and the BSU closes.

The effect kinds aren't in `lists.yaml`: no content can use them, only the crisis step.
`register_crisis_options(builder)` registers both handlers and the provider.
"""

from typing import Any

from pydantic import BaseModel

from app.features.money.engine.bsu import (
    BsuWithdrawAction,
    apply_bsu_withdraw,
    bsu_record,
    is_open,
    withdrawal,
)
from app.features.money.engine.spending import (
    SetSpendingLevelAction,
    apply_set_spending_level,
    provide_next_spending_level,
)
from app.shared.engine.content_model import EffectParams, EffectRef, SpendingLevel
from app.shared.engine.crisis_options import CrisisOption
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.state import GameCore, section

CRISIS_LOWER_SPENDING = "crisis_lower_spending"
CRISIS_WITHDRAW_BSU = "crisis_withdraw_bsu"
# The provider's place among the crisis-option providers (belongings 10, work 20).
CRISIS_OPTIONS_ORDER = 30
# The levels from lowest to highest (rule 16).
LEVELS: tuple[SpendingLevel, ...] = ("low", "normal", "high")


class CrisisLowerSpendingParams(EffectParams):
    """`{kind: crisis_lower_spending}`: one spending level down from next month."""


class CrisisWithdrawBsuParams(EffectParams):
    """`{kind: crisis_withdraw_bsu}`: the whole BSU out now, and it closes."""


def _month(state: BaseModel) -> int:
    return section(state, GameCore).current_month


def lower_level(state: BaseModel) -> SpendingLevel | None:
    """The level one below the one next month spends at, or None at `low`."""
    level = provide_next_spending_level(state)
    place = LEVELS.index(level)
    return LEVELS[place - 1] if place > 0 else None


def lower_spending_possible(state: BaseModel, params: CrisisLowerSpendingParams, ctx: Any) -> bool:
    return lower_level(state) is not None


def apply_lower_spending[S: BaseModel](
    state: S, params: CrisisLowerSpendingParams, cause: str, ctx: Any
) -> S:
    """As `set_spending_level` with the level one down; no money, so `cause` is unused."""
    level = lower_level(state)
    if level is None:
        return state
    action = SetSpendingLevelAction(type="set_spending_level", level=level)
    return apply_set_spending_level(state, action, ctx)


def withdraw_bsu_possible(state: BaseModel, params: CrisisWithdrawBsuParams, ctx: Any) -> bool:
    return is_open(bsu_record(state)) and section(state, LedgerSection).bsu.amount > 0


def apply_withdraw_bsu[S: BaseModel](
    state: S, params: CrisisWithdrawBsuParams, cause: str, ctx: Any
) -> S:
    """As `bsu_withdraw`, under its own cause (`system:bsu_withdrawal`)."""
    return apply_bsu_withdraw(state, BsuWithdrawAction(type="bsu_withdraw"), ctx)


def provide_crisis_options(state: BaseModel, ctx: Any) -> list[CrisisOption]:
    """`money`'s two crisis options, possible or not."""
    month = _month(state)
    lower = CrisisLowerSpendingParams()
    bsu = CrisisWithdrawBsuParams()
    can_withdraw = withdraw_bsu_possible(state, bsu, ctx)
    return [
        CrisisOption(
            id="lower_spending",
            possible=lower_spending_possible(state, lower, ctx),
            lands_month=month + 1,
            effect=EffectRef(kind=CRISIS_LOWER_SPENDING, params=lower),
        ),
        CrisisOption(
            id="withdraw_bsu",
            possible=can_withdraw,
            lands_month=month,
            effect=EffectRef(kind=CRISIS_WITHDRAW_BSU, params=bsu),
            amount=withdrawal(state)[0] if can_withdraw else None,
        ),
    ]


def register_crisis_options(builder: KernelBuilder) -> None:
    """The two effect handlers and the provider (Story 7.7)."""
    builder.add_effect_handler(
        CRISIS_LOWER_SPENDING,
        CrisisLowerSpendingParams,
        lower_spending_possible,
        apply_lower_spending,
    )
    builder.add_effect_handler(
        CRISIS_WITHDRAW_BSU, CrisisWithdrawBsuParams, withdraw_bsu_possible, apply_withdraw_bsu
    )
    builder.add_crisis_options(CRISIS_OPTIONS_ORDER, provide_crisis_options)
