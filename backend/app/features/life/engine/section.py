"""The `life` slice's section of the state (AD-21). Pure."""

from pydantic import BaseModel, ConfigDict

from app.shared.engine.content_model import LifeGoal


class LifeSection(BaseModel):
    """The player's life goal, set by the start (FR-9), the avatar's look (FR-10) and the
    pengegave (FR-11).

    `look` is a look id from the pinned library's `lists.looks`, set by `avatar_choice`;
    None until the player picks one, and the view then shows the default look. It is a
    plain string in the state, so a library's list owns the set (AD-7). `gift_amount` is
    copied from the draw store when the start draws it, so the view never reads the draw
    store (AD-13).
    """

    model_config = ConfigDict(frozen=True)

    life_goal: LifeGoal | None = None
    look: str | None = None
    gift_amount: int | None = None
    gift_done: bool = False
