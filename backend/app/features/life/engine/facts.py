"""The `life` slice's fact provider (AD-16). Pure."""

from pydantic import BaseModel

from app.features.life.engine.section import LifeSection
from app.shared.engine.content_model import LifeGoal
from app.shared.engine.state import section


def provide_life_goal(state: BaseModel) -> LifeGoal | None:
    """`life_goal`: the goal the player chose, or None before the start."""
    return section(state, LifeSection).life_goal
