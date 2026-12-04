"""The avatar choice (FR-10, Story 2.4): the `avatar_choice` action and its handler. Pure.

The player picks one of the preset looks the pinned library lists, and nothing is
typed. The handler refuses before it changes anything: `already_chosen` when `pending`
isn't `setup_avatar`, `invalid_option` for a look the library doesn't list. Then it
stores the look in the `life` section. It moves no money, records no choice and makes
no result, so the answer's `result_id` is null.
"""

from typing import Literal

from pydantic import BaseModel

from app.features.life.engine.section import LifeSection
from app.shared.engine.actions import ActionModel
from app.shared.engine.context import KernelContext
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, section, with_section
from app.shared.engine.view import pending_for


class AvatarChoiceAction(ActionModel):
    """Pick the look with the id `look` from the library's `lists.looks`."""

    type: Literal["avatar_choice"]
    look: str


def apply_avatar_choice[S: BaseModel](
    state: S, action: AvatarChoiceAction, ctx: KernelContext
) -> S:
    core = section(state, GameCore)
    if pending_for(core, ctx.facts) != "setup_avatar":
        raise ActionRefused("already_chosen")
    if action.look not in ctx.content.lists.looks:
        raise ActionRefused("invalid_option")
    life = section(state, LifeSection)
    return with_section(state, life.model_copy(update={"look": action.look}))
