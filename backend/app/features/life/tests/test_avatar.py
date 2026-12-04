"""The avatar step (FR-10, Story 2.4): the pending order, the look and the `avatar` part.

The start order is goal, avatar, pengegave. Picking a look stores it in the `life`
section and moves nothing else; every refusal leaves the state as it was.
"""

import uuid
from typing import Any

import pytest

from app.features.life import contrib
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.life.engine.section import LifeSection
from app.shared.engine.actions import StartAction
from app.shared.engine.content_model import ContentSet
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import config, content_set, library


@pytest.fixture
def kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("life")
    contrib.contribute(builder)
    return builder.build()


def _started(kernel: Kernel, content: ContentSet | None = None) -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    return apply(state, start, content or content_set(), 12345, kernel)


def _pick(kernel: Kernel, state: Any, look: str, content: ContentSet | None = None) -> Any:
    action = AvatarChoiceAction(type="avatar_choice", look=look)
    return apply(state, action, content or content_set(), 12345, kernel)


def _view(kernel: Kernel, state: Any, content: ContentSet | None = None) -> Any:
    return view(
        state, content or content_set(), kernel, nickname="Ola", start_versions=("v1", "v1")
    )


# --- the pending order ---------------------------------------------------------------------------


def test_the_start_leads_to_the_avatar_and_a_pick_to_the_gift(kernel: Kernel) -> None:
    started = _started(kernel)
    shown = _view(kernel, started)
    assert shown.pending == "setup_avatar"
    assert shown.avatar is not None
    assert shown.gift is None

    picked = _pick(kernel, started, "look-3")
    shown = _view(kernel, picked)
    assert shown.pending == "setup_gift"
    assert shown.avatar is None
    assert shown.gift is not None
    assert merged_facts(picked, kernel)["avatar_done"] is True


def test_a_life_past_the_gift_with_no_look_never_goes_back_to_the_avatar(kernel: Kernel) -> None:
    # A Story 2.3 row: the gift is done and no look was ever picked.
    started = _started(kernel)
    life = section(started, LifeSection).model_copy(update={"gift_done": True})
    state = with_section(started, life)
    shown = _view(kernel, state)
    assert shown.pending == "none"
    assert shown.avatar is None
    assert shown.life.look == "look-1"


# --- the look ------------------------------------------------------------------------------------


def test_the_look_is_the_default_until_one_is_picked(kernel: Kernel) -> None:
    assert _view(kernel, None).life.look == "look-1"
    started = _started(kernel)
    assert section(started, LifeSection).look is None
    assert _view(kernel, started).life.look == "look-1"
    picked = _pick(kernel, started, "look-5")
    assert section(picked, LifeSection).look == "look-5"
    assert _view(kernel, picked).life.look == "look-5"


def test_a_pick_changes_only_the_look(kernel: Kernel) -> None:
    started = _started(kernel)
    picked = _pick(kernel, started, "look-2")
    for registration in kernel.sections:
        if registration.name != "life":
            assert getattr(picked, registration.name) == getattr(started, registration.name)
    before = section(started, LifeSection).model_dump()
    assert section(picked, LifeSection).model_dump() == before | {"look": "look-2"}


# --- the avatar part -----------------------------------------------------------------------------


def test_the_avatar_part_has_its_texts_and_the_looks_in_list_order(kernel: Kernel) -> None:
    avatar = _view(kernel, _started(kernel)).avatar
    assert avatar.model_dump() == {
        "heading": "Hvordan ser du ut?",
        "looks": [{"id": f"look-{n}", "name": f"Genser {n}"} for n in range(1, 7)],
        "scene": {"alt": "Speil: Ola prøver", "marker": "Ola"},
    }


def test_the_looks_follow_the_librarys_list(kernel: Kernel) -> None:
    order = ["look-4", "look-1", "look-6"]
    content = ContentSet(configs={"v1": config()}, libraries={"v1": library(looks=order)})
    avatar = _view(kernel, _started(kernel, content), content).avatar
    assert [look.id for look in avatar.looks] == order


# --- the refusals --------------------------------------------------------------------------------


@pytest.mark.parametrize("look", ["look-7", "", "Look-1", "look-1 "])
def test_a_look_the_library_doesnt_list_is_invalid_and_changes_nothing(
    kernel: Kernel, look: str
) -> None:
    started = _started(kernel)
    with pytest.raises(ActionRefused) as refused:
        _pick(kernel, started, look)
    assert refused.value.code == "invalid_option"


def test_a_listed_look_left_out_of_this_library_is_invalid(kernel: Kernel) -> None:
    content = ContentSet(
        configs={"v1": config()}, libraries={"v1": library(looks=["look-1", "look-2"])}
    )
    with pytest.raises(ActionRefused) as refused:
        _pick(kernel, _started(kernel, content), "look-3", content)
    assert refused.value.code == "invalid_option"


def test_a_second_pick_is_already_chosen(kernel: Kernel) -> None:
    picked = _pick(kernel, _started(kernel), "look-3")
    with pytest.raises(ActionRefused) as refused:
        _pick(kernel, picked, "look-4")
    assert refused.value.code == "already_chosen"


def test_a_pick_before_the_start_is_already_chosen(kernel: Kernel) -> None:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    with pytest.raises(ActionRefused) as refused:
        _pick(kernel, state, "look-1")
    assert refused.value.code == "already_chosen"


def test_the_gift_choice_before_the_look_is_already_chosen(kernel: Kernel) -> None:
    started = _started(kernel)
    with pytest.raises(ActionRefused) as refused:
        apply(
            started,
            GiftChoiceAction(type="gift_choice", option=0),
            content_set(),
            12345,
            kernel,
        )
    assert refused.value.code == "already_chosen"
