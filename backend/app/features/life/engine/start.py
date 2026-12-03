"""The `life` slice's start hook (AD-21). Pure."""

from pydantic import BaseModel

from app.features.life.engine.section import LifeSection
from app.shared.engine.actions import StartAction
from app.shared.engine.context import KernelContext
from app.shared.engine.state import section, with_section


def on_start[S: BaseModel](state: S, action: StartAction, ctx: KernelContext) -> S:
    """Stores the chosen life goal in the slice's own section."""
    del ctx
    life = section(state, LifeSection).model_copy(update={"life_goal": action.life_goal})
    return with_section(state, life)
