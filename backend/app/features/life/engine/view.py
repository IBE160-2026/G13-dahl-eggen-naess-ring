"""The `life` slice's view parts (AD-13): `start` and `life`. Pure.

Every text comes from the library's `texts/` of kind `start`, and every amount is
formatted by the engine's `format_kroner`; the frontend never computes or formats a
target. The nickname is the only placeholder, filled in here.
"""

from collections.abc import Callable
from typing import get_args

from pydantic import BaseModel

from app.features.life.engine.section import LifeSection
from app.shared.engine.content_model import ConfigFigures, LibraryVersion, LifeGoal
from app.shared.engine.context import ViewContext
from app.shared.engine.format import format_kroner, render
from app.shared.engine.state import section

TEXT_KIND = "start"

# Each goal's target figure (rule 13): the amount shown on its card.
GOAL_TARGETS: dict[LifeGoal, Callable[[ConfigFigures], int]] = {
    "save_big": lambda figures: figures.goal_target_save_big.value,
    "debt_free": lambda figures: figures.goal_buffer_debt_free.value,
    "experience": lambda figures: figures.experience_price.value,
}


class StartGoal(BaseModel):
    id: LifeGoal
    name: str
    # Raw kroner, for comparisons only; the UI shows `target_text`.
    target: int
    target_text: str
    meaning: str


class StartPart(BaseModel):
    """The start screens' texts and figures, from the versions a start would pin now."""

    heading: str
    question: str
    # In the order `LifeGoal` declares them (save_big, debt_free, experience), as the mockup shows.
    goals: list[StartGoal]
    # Sent back with the start action; a mismatch is `409 game_changed`.
    library_version: str


class LifeGoalView(BaseModel):
    id: LifeGoal
    name: str


class LifePart(BaseModel):
    goal: LifeGoalView | None


def _text(library: LibraryVersion, key: str, nickname: str) -> str:
    return render(library.text(TEXT_KIND, key).text, {"nickname": nickname})


def build_start(vctx: ViewContext) -> StartPart | None:
    """Null while a life is active (no start versions are passed then)."""
    library, config = vctx.start_content, vctx.start_config
    if library is None or config is None:
        return None
    goals = []
    for goal in get_args(LifeGoal):
        target = GOAL_TARGETS[goal](config.figures)
        goals.append(
            StartGoal(
                id=goal,
                name=_text(library, f"goal_name.{goal}", vctx.nickname),
                target=target,
                target_text=format_kroner(target),
                meaning=_text(library, f"goal_meaning.{goal}", vctx.nickname),
            )
        )
    return StartPart(
        heading=_text(library, "heading", vctx.nickname),
        question=_text(library, "question", vctx.nickname),
        goals=goals,
        library_version=library.name,
    )


def build_life(vctx: ViewContext) -> LifePart:
    """The chosen goal with its name from the pinned library; null goal with no life."""
    if vctx.state is None or vctx.content is None:
        return LifePart(goal=None)
    goal = section(vctx.state, LifeSection).life_goal
    if goal is None:
        return LifePart(goal=None)
    name = _text(vctx.content, f"goal_name.{goal}", vctx.nickname)
    return LifePart(goal=LifeGoalView(id=goal, name=name))
