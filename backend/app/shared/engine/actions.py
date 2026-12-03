"""The kernel's action members (AD-4). Pure.

Each member is strict and validated in JSON mode inside `kernel.game_request_type`:
unknown fields are ignored, and a missing field, a `null` or another type is refused
(NFR-7). Continue, end early and play again come with the stories that need them.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.shared.engine.content_model import LifeGoal


class ActionModel(BaseModel):
    """The base of every action member: strict, frozen, unknown fields ignored."""

    model_config = ConfigDict(strict=True, frozen=True, extra="ignore")


class StartAction(ActionModel):
    """Start a life (FR-9, FR-11): the goal, and the library version the view showed."""

    type: Literal["start"]
    life_goal: LifeGoal
    library_version: str
