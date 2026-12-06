"""The avatar look (FR-10): the `avatar_choice` action and its handler. Pure.

The player picks one of the six preset looks; nothing is typed, and the look has no
name of its own. The engine checks the id against the pinned library's fixed list,
so the frontend never decides which looks exist (AD-2, AD-4).

The handler refuses before it changes anything: `already_chosen` once the step is
past (a look is stored, the gift is done or the life isn't active) and `invalid_option`
for an id not in the list. Then it stores the look. The `wrong_step` check is a
defensive guard that no reachable state hits today: past `already_chosen` the life is
active with no look and no gift, and the start always stores a goal, so `setup_avatar`
is pending. No money moves, so there is no ledger entry, choice record or result.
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
    """Pick the preset look `look` (`look-1`..`look-6`)."""

    type: Literal["avatar_choice"]
    look: str


def apply_avatar_choice[S: BaseModel](
    state: S, action: AvatarChoiceAction, ctx: KernelContext
) -> S:
    core = section(state, GameCore)
    life = section(state, LifeSection)
    if life.look is not None or life.gift_done or core.status != "active":
        raise ActionRefused("already_chosen")
    if pending_for(core, ctx.facts, state) != "setup_avatar":
        # Defensive: unreachable today (see the module docstring).
        raise ActionRefused("wrong_step")
    if action.look not in ctx.content.look_ids():
        raise ActionRefused("invalid_option")
    return with_section(state, life.model_copy(update={"look": action.look}))
