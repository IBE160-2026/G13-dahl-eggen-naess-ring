"""The avatar look (FR-10; Story 2.4): the step, the choice, its refusals and the view.

Each row of the spec's I/O matrix that the engine decides is tested here; the HTTP rows
(bad body, wrong month or id, a reused or replayed request) are in `tests/game_api/test_setup.py`.
"""

import json
import uuid
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from app.features.life import contrib
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.facts import provide_avatar_done
from app.features.life.engine.gift import GiftChoiceAction
from app.features.life.engine.section import LifeSection
from app.features.life.engine.view import AvatarPart, LookView
from app.shared.engine.actions import StartAction
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.results import ResultsSection
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import SceneView, view
from app.shared.tests.engine_fixtures import content_set


@pytest.fixture
def kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("life")
    contrib.contribute(builder)
    return builder.build()


def _goal_set(kernel: Kernel) -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    return apply(state, start, content_set(), 12345, kernel)


def _pick(kernel: Kernel, state: Any, look: str) -> Any:
    action = AvatarChoiceAction(type="avatar_choice", look=look)
    return apply(state, action, content_set(), 12345, kernel)


def _view(kernel: Kernel, state: Any) -> Any:
    return view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))


def _refusal(kernel: Kernel, state: Any, look: str) -> str:
    with pytest.raises(ActionRefused) as refused:
        _pick(kernel, state, look)
    return refused.value.code


def _past_the_gift_without_a_look(state: Any) -> Any:
    """A playthrough from Story 2.3: the gift is done, and no look is stored."""
    life = section(state, LifeSection)
    return with_section(state, life.model_copy(update={"gift_done": True}))


# --- the step ----------------------------------------------------------------------------------


def test_the_goal_opens_the_look_step_with_the_default_look(kernel: Kernel) -> None:
    state = _goal_set(kernel)
    result = _view(kernel, state)
    assert result.pending == "setup_avatar"
    assert result.gift is None
    assert result.life.look == "look-1"
    assert section(state, LifeSection).look is None
    assert not provide_avatar_done(state)
    assert result.avatar == AvatarPart(
        heading="Hvem er du?",
        scene=SceneView(alt="Speil av Ola", marker="Ola"),
        looks=[
            LookView(id=f"look-{n}", name=name)
            for n, name in enumerate(("Blå", "Gul", "Grønn", "Lilla", "Svart", "Rød"), start=1)
        ],
        selected="look-1",
    )


def test_no_avatar_part_and_the_default_look_with_no_playthrough(kernel: Kernel) -> None:
    result = view(None, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))
    assert result.avatar is None  # type: ignore[attr-defined]
    assert result.life.look == "look-1"  # type: ignore[attr-defined]


def test_a_look_stores_it_and_opens_the_gift(kernel: Kernel) -> None:
    before = _goal_set(kernel)
    after = _pick(kernel, before, "look-3")
    assert section(after, LifeSection).look == "look-3"
    assert provide_avatar_done(after)
    assert merged_facts(after, kernel)["avatar_done"] is True
    result = _view(kernel, after)
    assert result.pending == "setup_gift"
    assert result.avatar is None
    assert result.gift is not None
    assert result.life.look == "look-3"
    # No money moves: no ledger entry, choice record or result.
    for model in (LedgerSection, ChoicesSection, ResultsSection, GameCore):
        assert section(after, model) == section(before, model)
    assert result.results == []


def test_the_stored_look_stays_after_the_gift(kernel: Kernel) -> None:
    state = _pick(kernel, _goal_set(kernel), "look-4")
    state = apply(
        state, GiftChoiceAction(type="gift_choice", option=0), content_set(), 12345, kernel
    )
    result = _view(kernel, state)
    assert (result.pending, result.avatar, result.life.look) == ("none", None, "look-4")


# --- refusals ----------------------------------------------------------------------------------


def test_a_second_look_is_already_chosen(kernel: Kernel) -> None:
    state = _pick(kernel, _goal_set(kernel), "look-2")
    assert _refusal(kernel, state, "look-5") == "already_chosen"


def test_a_look_after_the_gift_is_already_chosen_even_with_none_stored(kernel: Kernel) -> None:
    assert _refusal(kernel, _past_the_gift_without_a_look(_goal_set(kernel)), "look-2") == (
        "already_chosen"
    )


@pytest.mark.parametrize("status", ["completed", "ended"])
def test_a_look_in_a_life_that_isnt_active_is_game_ended(kernel: Kernel, status: str) -> None:
    # The pipeline refuses every action on a life that isn't active first (Story 2.6).
    state = _goal_set(kernel)
    state = with_section(state, section(state, GameCore).model_copy(update={"status": status}))
    assert _refusal(kernel, state, "look-2") == "game_ended"


@pytest.mark.parametrize("look", ["look-7", "", "look-0", "Look-1", "look-1 "])
def test_an_unknown_look_is_an_invalid_option(kernel: Kernel, look: str) -> None:
    state = _goal_set(kernel)
    assert _refusal(kernel, state, look) == "invalid_option"
    assert section(state, LifeSection).look is None


def test_a_gift_choice_on_the_look_step_is_the_wrong_step(kernel: Kernel) -> None:
    state = _goal_set(kernel)
    with pytest.raises(ActionRefused) as refused:
        apply(state, GiftChoiceAction(type="gift_choice", option=0), content_set(), 1, kernel)
    assert refused.value.code == "wrong_step"


@pytest.mark.parametrize(
    "action",
    [
        {"type": "avatar_choice", "look": None},
        {"type": "avatar_choice"},
        {"type": "avatar_choice", "look": 3},
    ],
)
def test_the_action_takes_only_a_string_look(kernel: Kernel, action: dict[str, Any]) -> None:
    adapter: TypeAdapter[Any] = TypeAdapter(kernel.game_request_type)
    request = {
        "request_id": str(uuid.uuid4()),
        "playthrough_id": str(uuid.uuid4()),
        "month": 1,
        "action": action,
    }
    with pytest.raises(ValidationError):
        adapter.validate_json(json.dumps(request))


# --- a playthrough from before Story 2.4 ---------------------------------------------------------


def test_a_row_past_the_gift_with_no_look_shows_the_default_and_never_the_look_step(
    kernel: Kernel,
) -> None:
    result = _view(kernel, _past_the_gift_without_a_look(_goal_set(kernel)))
    assert (result.pending, result.avatar, result.life.look) == ("none", None, "look-1")
