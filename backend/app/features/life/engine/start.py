"""The `life` slice's start hook (AD-21). Pure."""

from pydantic import BaseModel

from app.features.life.engine.section import LifeSection
from app.shared.engine import ledger
from app.shared.engine.actions import StartAction
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import pengegave_key
from app.shared.engine.state import GameCore, section, with_section

PENGEGAVE_CAUSE = ledger.system_cause("pengegave")


def on_start[S: BaseModel](state: S, action: StartAction, ctx: KernelContext) -> S:
    """Stores the chosen life goal, draws the pengegave and receives it (FR-9, FR-11).

    The amount is `min + step × index` over the config's 21 equally likely amounts,
    drawn once for month 1 and stored in the draw store; a pre-filled store fixes it.
    It reaches the current account through the ledger with the system cause
    `pengegave`, so every krone has a cause from the first state on (AD-9).
    """
    figures = ctx.config.figures
    low, high, step = (
        figures.pengegave_min.value,
        figures.pengegave_max.value,
        figures.pengegave_step.value,
    )
    month = section(state, GameCore).current_month
    state, amount = ctx.draws.draw(
        state, month, pengegave_key(), (high - low) // step + 1, value=lambda i: low + step * i
    )
    life = section(state, LifeSection).model_copy(
        update={"life_goal": action.life_goal, "gift_amount": amount}
    )
    state = with_section(state, life)
    return ledger.receive(state, amount, cause=PENGEGAVE_CAUSE, flow_class="in", part="other")
