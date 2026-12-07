"""The `life` slice's engine: section, start hook, fact and view parts (FR-9, AD-13, AD-21)."""

import uuid
from typing import Any

import pytest

from app.features.life import contrib
from app.features.life.engine.facts import provide_content_flags, provide_life_goal
from app.features.life.engine.section import LifeSection
from app.features.life.engine.view import LifePart, StartPart
from app.shared.engine.actions import StartAction
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.pipeline import apply
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set


@pytest.fixture
def kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("life")
    contrib.contribute(builder)
    return builder.build()


def _started(kernel: Kernel, goal: str = "experience") -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    action = StartAction(type="start", life_goal=goal, library_version="v1")  # type: ignore[arg-type]
    return apply(state, action, content_set(), 12345, kernel)


def test_the_start_hook_stores_the_goal_and_changes_only_life_and_the_kernel_functions(
    kernel: Kernel,
) -> None:
    before = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    assert section(before, LifeSection).life_goal is None
    after = apply(
        before,
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        content_set(),
        1,
        kernel,
    )
    assert section(after, LifeSection).life_goal == "save_big"
    # The start opens month 1 (ledger, results), draws (draws) and stores the goal (life).
    changed = {"life", "draws", "ledger", "results"}
    for registration in kernel.sections:
        if registration.name not in changed:
            assert getattr(after, registration.name) == getattr(before, registration.name)
    assert section(after, GameCore) == section(before, GameCore)


def test_the_fact_reads_the_goal(kernel: Kernel) -> None:
    state = _started(kernel, "debt_free")
    assert provide_life_goal(state) == "debt_free"
    assert merged_facts(state, kernel)["life_goal"] == "debt_free"


def test_the_content_flags_fact_is_the_set_flags(kernel: Kernel) -> None:
    """`content_flags` (Story 8.1): what the room and the selection step read."""
    state = _started(kernel, "debt_free")
    assert merged_facts(state, kernel)["content_flags"] == frozenset()
    life = section(state, LifeSection)
    state = with_section(state, life.model_copy(update={"flags": ["lent_money", "phone_used"]}))
    assert provide_content_flags(state) == frozenset({"lent_money", "phone_used"})
    assert merged_facts(state, kernel)["content_flags"] == frozenset({"lent_money", "phone_used"})


def test_the_start_part_has_three_goals_in_life_goal_order_with_engine_formatted_targets(
    kernel: Kernel,
) -> None:
    result = view(None, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))
    start = result.start  # type: ignore[attr-defined]
    assert isinstance(start, StartPart)
    assert start.heading == "Hei, Ola"
    assert start.question == "Hva er målet?"
    assert start.library_version == "v1"
    assert [(g.id, g.name, g.target, g.target_text, g.meaning) for g in start.goals] == [
        ("save_big", "Spare stort", 100000, "100 000 kr", "Spart ved 20"),
        ("debt_free", "Uten gjeld", 30000, "30 000 kr", "Buffer og ingen gjeld"),
        ("experience", "Opplevelse", 60000, "60 000 kr", "En lang tur"),
    ]
    assert result.life == LifePart(goal=None, look="look-1")  # type: ignore[attr-defined]
    assert result.pending == "none"  # type: ignore[attr-defined]


def test_an_active_life_shows_its_goal_and_no_start_part(kernel: Kernel) -> None:
    state = _started(kernel)
    result = view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))
    assert result.start is None  # type: ignore[attr-defined]
    assert result.life.model_dump() == {  # type: ignore[attr-defined]
        "goal": {"id": "experience", "name": "Opplevelse"},
        "look": "look-1",
    }
    # The look comes before the gift (Story 2.4).
    assert result.pending == "setup_avatar"  # type: ignore[attr-defined]
    assert result.status == "active"  # type: ignore[attr-defined]


def test_the_view_never_holds_the_seed(kernel: Kernel) -> None:
    seed = 4_611_686_018_427_387_903
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = apply(
        state,
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        content_set(),
        seed,
        kernel,
    )
    dumped = view(
        state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1")
    ).model_dump_json()
    assert str(seed) not in dumped and "seed" not in dumped
