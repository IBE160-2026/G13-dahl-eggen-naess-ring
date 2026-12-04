"""The kernel's extension points, state helpers, `pending` and money text (AD-13, AD-21).

Test kernels are built here from stub slices; the real slices are tested in their own
folders and the real kernel in `backend/tests/test_kernel.py`.
"""

import uuid
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict

from app.shared.engine.actions import StartAction
from app.shared.engine.context import KernelContext
from app.shared.engine.format import format_kroner, render
from app.shared.engine.kernel import Kernel, KernelBuilder, KernelError
from app.shared.engine.pipeline import apply
from app.shared.engine.state import (
    STATE_SCHEMA,
    GameCore,
    new_state,
    section,
    upgrade,
    with_section,
)
from app.shared.engine.view import pending_for, view
from app.shared.tests.engine_fixtures import content_set


class Notes(BaseModel):
    model_config = ConfigDict(frozen=True)
    note: str = ""


class Other(BaseModel):
    model_config = ConfigDict(frozen=True)
    count: int = 0


def _write_notes(state: Any, action: StartAction, ctx: KernelContext) -> Any:
    return with_section(state, Notes(note=action.life_goal))


def _write_other(state: Any, action: StartAction, ctx: KernelContext) -> Any:
    return with_section(state, Other(count=1))


def _write_core(state: Any, action: StartAction, ctx: KernelContext) -> Any:
    core = section(state, GameCore)
    return with_section(state, core.model_copy(update={"current_month": 2}))


def _kernel(hook: Any = _write_notes) -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("notes")
    builder.add_state_section("notes", Notes, 10)
    builder.add_start_hook(10, hook)
    builder.add_slice("other")
    builder.add_state_section("other", Other, 20)
    return builder.build()


def _state(kernel: Kernel) -> Any:
    return new_state(kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1")


START = StartAction(type="start", life_goal="debt_free", library_version="v1")

# --- registrations ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("register", "message"),
    [
        (
            lambda b: (b.add_start_hook(5, _write_notes), b.add_start_hook(5, _write_notes)),
            "two start hook registrations have order 5",
        ),
        (
            lambda b: (b.add_state_section("a", Notes, 7), b.add_state_section("b", Other, 7)),
            "two state section registrations have order 7",
        ),
        (lambda b: b.add_state_section("core", Notes, 9), "state section 'core' registered twice"),
        (
            lambda b: (
                b.add_fact("life_goal", 1, lambda s: None),
                b.add_fact("life_goal", 2, lambda s: None),
            ),
            "fact 'life_goal' has two providers",
        ),
        (lambda b: b.add_fact("owns_rocket", 1, lambda s: None), "isn't declared"),
        (
            lambda b: (
                b.add_view_part("notes", Notes, lambda v: None),
                b.add_view_part("notes", Other, lambda v: None),
            ),
            "view part 'notes' registered twice",
        ),
        (lambda b: b.add_view_part("status", Notes, lambda v: None), "registered twice"),
        (lambda b: b.add_action(StartAction), "action type 'start' registered twice"),
    ],
)
def test_build_refuses_duplicates(register: Any, message: str) -> None:
    builder = KernelBuilder()
    builder.add_slice("stub")
    with pytest.raises(KernelError, match=message):
        register(builder)
        builder.build()


def test_a_slice_section_needs_a_default_for_every_field() -> None:
    class Bare(BaseModel):
        value: int

    builder = KernelBuilder()
    builder.add_slice("stub")
    with pytest.raises(KernelError, match="field 'value' has no default"):
        builder.add_state_section("bare", Bare, 10)


def test_the_kernel_owns_core_and_start_and_records_each_owner() -> None:
    kernel = _kernel()
    assert [(s.name, s.owner) for s in kernel.sections] == [
        ("core", "kernel"),
        ("draws", "kernel"),
        ("ledger", "kernel"),
        ("choices", "kernel"),
        ("results", "kernel"),
        ("notes", "notes"),
        ("other", "other"),
    ]
    assert [(a.type, a.owner) for a in kernel.actions] == [("start", "kernel")]
    assert [(h.order, h.owner) for h in kernel.start_hooks] == [(10, "notes")]


# --- state and apply ---------------------------------------------------------------------


def test_new_state_is_month_one_active_and_version_zero() -> None:
    kernel = _kernel()
    core = section(_state(kernel), GameCore)
    assert (core.status, core.current_month, core.state_version) == ("active", 1, 0)
    assert (core.state_schema, core.plan_version) == (STATE_SCHEMA, 0)


def test_a_start_hook_writes_its_own_section() -> None:
    kernel = _kernel()
    before = _state(kernel)
    after = apply(before, START, content_set(), 7, kernel)
    assert section(after, Notes).note == "debt_free"
    assert section(after, Other) == section(before, Other)
    assert section(after, GameCore) == section(before, GameCore)


def test_a_start_hook_that_writes_another_slices_section_is_refused() -> None:
    kernel = _kernel(hook=_write_other)
    with pytest.raises(KernelError, match="changed the section 'other' owned by 'other'"):
        apply(_state(kernel), START, content_set(), 7, kernel)


def test_a_start_hook_that_writes_the_kernels_core_is_refused() -> None:
    kernel = _kernel(hook=_write_core)
    with pytest.raises(KernelError, match="changed the section 'core' owned by 'kernel'"):
        apply(_state(kernel), START, content_set(), 7, kernel)


def test_upgrade_refuses_a_newer_document_and_keeps_the_current_one() -> None:
    document = _state(_kernel()).model_dump(mode="json")
    assert upgrade(document) == document
    document["core"]["state_schema"] = STATE_SCHEMA + 1
    with pytest.raises(ValueError, match="newer"):
        upgrade(document)


# --- pending -------------------------------------------------------------------------------


def _core(status: str = "active") -> GameCore:
    return GameCore(
        playthrough_id=uuid.uuid4(),
        status=status,  # type: ignore[arg-type]
        current_month=1,
        state_version=1,
        config_version="v1",
        library_version="v1",
        state_schema=STATE_SCHEMA,
    )


@pytest.mark.parametrize(
    ("core", "goal", "avatar_done", "gift_done", "expected"),
    [
        (None, None, False, False, "none"),
        # Goal, then look, then gift (FR-9a).
        (_core(), "save_big", False, False, "setup_avatar"),
        (_core(), "save_big", True, False, "setup_gift"),
        (_core(), "save_big", True, True, "none"),
        # A playthrough from before Story 2.4, past the gift: never back to the look.
        (_core(), "save_big", False, True, "none"),
        (_core(), None, False, False, "none"),
        (_core("ended"), "save_big", False, False, "none"),
        (_core("ended"), "save_big", True, False, "none"),
        (_core("completed"), "experience", False, False, "none"),
    ],
)
def test_pending_precedence(
    core: GameCore | None, goal: str | None, avatar_done: bool, gift_done: bool, expected: str
) -> None:
    facts = {"life_goal": goal, "avatar_done": avatar_done, "gift_done": gift_done}
    assert pending_for(core, facts) == expected


# --- view --------------------------------------------------------------------------------


def test_view_without_a_state_has_no_playthrough() -> None:
    result = view(None, content_set(), _kernel(), nickname="Mak", start_versions=("v1", "v1"))
    assert result.model_dump(mode="json") == {
        "status": "none",
        "playthrough_id": None,
        "state_version": 0,
        "plan_version": 0,
        "pending": "none",
        "nickname": "Mak",
        "calendar": None,
        "results": [],
    }


def test_view_never_holds_the_seed() -> None:
    kernel = _kernel()
    seed = 4_611_686_018_427_387_903  # 2**62 - 1: digits no other figure has
    state = apply(_state(kernel), START, content_set(), seed, kernel)
    dumped = view(
        state, content_set(), kernel, nickname="Mak", start_versions=("v1", "v1")
    ).model_dump_json()
    assert str(seed) not in dumped
    assert "seed" not in dumped


# --- money text --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("amount", "text"),
    [
        (0, "0 kr"),
        (100000, "100 000 kr"),
        (-1500, "−1 500 kr"),
        (999, "999 kr"),
        (1234567, "1 234 567 kr"),
    ],
)
def test_format_kroner(amount: int, text: str) -> None:
    assert format_kroner(amount) == text


@pytest.mark.parametrize("amount", [1.5, True, "100"])
def test_format_kroner_takes_only_whole_kroner(amount: Any) -> None:
    with pytest.raises(TypeError):
        format_kroner(amount)


def test_render_fills_named_placeholders() -> None:
    assert render("Hei, {nickname}!", {"nickname": "Mak"}) == "Hei, Mak!"
    with pytest.raises(KeyError):
        render("{month}", {})
