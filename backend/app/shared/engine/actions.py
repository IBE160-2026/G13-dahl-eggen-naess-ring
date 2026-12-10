"""The kernel's action members (AD-4). Pure.

Each member is strict and validated in JSON mode inside `kernel.game_request_type`:
unknown fields are ignored, and a missing field, a `null` or another type is refused
(NFR-7). Story 2.6 adds continue, Story 4.6 end early. Play again is no member of its
own: it is the start, sent on a `completed` or `ended` row that it names (Story 4.6).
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


class ContinueAction(ActionModel):
    """Close the month and open the next (FR-49, AD-4), with the `plan_version` the player
    saw; a stale one is `409 plan_changed`."""

    type: Literal["continue"]
    plan_version: int


class EndEarlyAction(ActionModel):
    """End an active life before 20 (FR-43, Story 4.6): it is set `ended`, keeps its month
    and can't be resumed. Refused during the setup steps (`wrong_step`) and on a life that
    isn't active (`game_ended`). It has no fields."""

    type: Literal["end_early"]
