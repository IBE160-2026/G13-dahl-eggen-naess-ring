"""The `life` slice's fact providers (AD-16). Pure."""

from pydantic import BaseModel

from app.features.life.engine.section import LifeSection
from app.shared.engine.content_model import LifeGoal
from app.shared.engine.state import section


def provide_life_goal(state: BaseModel) -> LifeGoal | None:
    """`life_goal`: the goal the player chose, or None before the start."""
    return section(state, LifeSection).life_goal


def provide_gift_done(state: BaseModel) -> bool:
    """`gift_done`: the pengegave choice is made (FR-11)."""
    return section(state, LifeSection).gift_done


def provide_avatar_done(state: BaseModel) -> bool:
    """`avatar_done`: a preset look is stored (FR-10)."""
    return section(state, LifeSection).look is not None


def provide_content_flags(state: BaseModel) -> frozenset[str]:
    """`content_flags`: the content flags that are set, for the selection step (Story 2.6)."""
    return frozenset(section(state, LifeSection).flags)


def provide_fixed_costs(state: BaseModel) -> int:
    """`fixed_costs`: the monthly costs choices started and the player hasn't stopped, in
    whole kroner (Stories 2.5 and 3.3)."""
    return sum(
        cost.amount for cost in section(state, LifeSection).costs if cost.stopped_month is None
    )
