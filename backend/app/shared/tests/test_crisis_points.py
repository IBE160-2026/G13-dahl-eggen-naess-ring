"""Story 7.7's two kernel points (AD-21): the crisis options (`add_crisis_options`) and the
after-action hooks (`add_after_action`), on test kernels built from stub slices. Their
orders are unique, they are sorted and listed in the golden listing with their owner, the
hooks run after every slice action handler that succeeded and never after `start`,
`continue`, `end_early` or a refusal, and a hook writes only its owner's section.
"""

import uuid
from typing import Any, Literal

import pytest
from pydantic import BaseModel, ConfigDict

from app.shared.engine.actions import ActionModel, ContinueAction, EndEarlyAction, StartAction
from app.shared.engine.context import KernelContext
from app.shared.engine.crisis_options import CrisisOption
from app.shared.engine.kernel import Kernel, KernelBuilder, KernelError
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.tests.engine_fixtures import content_set


class Counter(BaseModel):
    model_config = ConfigDict(frozen=True)
    actions: int = 0
    hooks: int = 0


class Other(BaseModel):
    model_config = ConfigDict(frozen=True)
    count: int = 0


class BumpAction(ActionModel):
    type: Literal["bump"]
    refuse: bool = False


def _bump(state: Any, action: BumpAction, ctx: KernelContext) -> Any:
    if action.refuse:
        raise ActionRefused("wrong_step")
    own = section(state, Counter)
    return with_section(state, own.model_copy(update={"actions": own.actions + 1}))


def _count_hook(state: Any, action: BaseModel, ctx: KernelContext) -> Any:
    own = section(state, Counter)
    return with_section(state, own.model_copy(update={"hooks": own.hooks + 1}))


def _other_hook(state: Any, action: BaseModel, ctx: KernelContext) -> Any:
    return with_section(state, Other(count=1))


def _provide_a(state: Any, ctx: Any) -> list[CrisisOption]:
    return [CrisisOption(id="sell", possible=True, lands_month=1)]


def _provide_b(state: Any, ctx: Any) -> list[CrisisOption]:
    return [CrisisOption(id="extra_shifts", possible=False, lands_month=2)]


def _kernel(hook: Any = _count_hook) -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("counter")
    builder.add_state_section("counter", Counter, 15)
    builder.add_action(BumpAction, _bump, starts_next_month=False)
    builder.add_after_action(10, hook)
    builder.add_crisis_options(20, _provide_b)
    builder.add_slice("other")
    builder.add_state_section("other", Other, 20)
    builder.add_crisis_options(10, _provide_a)
    # End early needs the setup done (fact `gift_done`).
    builder.add_fact("gift_done", 30, lambda state: True)
    return builder.build()


def _started(kernel: Kernel) -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    return apply(state, start, content_set(), 7, kernel)


# --- registration ----------------------------------------------------------------------------


def test_crisis_options_and_after_action_hooks_are_sorted_and_record_their_owner() -> None:
    kernel = _kernel()
    assert [(p.order, p.owner, p.provide) for p in kernel.crisis_option_providers] == [
        (10, "other", _provide_a),
        (20, "counter", _provide_b),
    ]
    assert [(h.order, h.owner, h.after_action) for h in kernel.after_action_hooks] == [
        (10, "counter", _count_hook)
    ]
    lines = kernel.order_lines()
    named = [line for line in lines if line.startswith(("crisis_options", "after_action"))]
    assert named == [
        "crisis_options order=10 owner=other app.shared.tests.test_crisis_points._provide_a",
        "crisis_options order=20 owner=counter app.shared.tests.test_crisis_points._provide_b",
        "after_action order=10 owner=counter app.shared.tests.test_crisis_points._count_hook",
    ]
    # After the continue guards' lines, before the selection proposers'.
    assert lines.index(named[0]) > max(
        (i for i, line in enumerate(lines) if line.startswith("continue_guard")), default=-1
    )


@pytest.mark.parametrize(
    ("register", "message"),
    [
        (
            lambda b: (b.add_crisis_options(5, _provide_a), b.add_crisis_options(5, _provide_b)),
            "crisis options",
        ),
        (
            lambda b: (b.add_after_action(5, _count_hook), b.add_after_action(5, _other_hook)),
            "after action",
        ),
    ],
)
def test_build_refuses_a_repeated_order(register: Any, message: str) -> None:
    builder = KernelBuilder()
    builder.add_slice("stub")
    register(builder)
    with pytest.raises(KernelError, match=message):
        builder.build()


def test_the_two_points_need_a_slice_and_an_open_builder() -> None:
    builder = KernelBuilder()
    with pytest.raises(KernelError):
        builder.add_crisis_options(10, _provide_a)
    with pytest.raises(KernelError):
        builder.add_after_action(10, _count_hook)
    builder.add_slice("stub")
    builder.build()
    with pytest.raises(KernelError):
        builder.add_crisis_options(10, _provide_a)
    with pytest.raises(KernelError):
        builder.add_after_action(10, _count_hook)


# --- the after-action hooks -----------------------------------------------------------------


def test_a_hook_runs_after_every_slice_action_that_succeeded() -> None:
    kernel = _kernel()
    state = _started(kernel)
    state = apply(state, BumpAction(type="bump"), content_set(), 7, kernel)
    state = apply(state, BumpAction(type="bump"), content_set(), 7, kernel)
    assert section(state, Counter) == Counter(actions=2, hooks=2)


def test_a_hook_never_runs_after_start_continue_or_end_early() -> None:
    kernel = _kernel()
    state = _started(kernel)
    assert section(state, Counter).hooks == 0
    plan = section(state, GameCore).plan_version
    state = apply(
        state, ContinueAction(type="continue", plan_version=plan), content_set(), 7, kernel
    )
    assert section(state, Counter).hooks == 0
    state = apply(state, EndEarlyAction(type="end_early"), content_set(), 7, kernel)
    assert section(state, Counter).hooks == 0


def test_a_hook_never_runs_after_a_refusal() -> None:
    kernel = _kernel()
    state = _started(kernel)
    with pytest.raises(ActionRefused):
        apply(state, BumpAction(type="bump", refuse=True), content_set(), 7, kernel)
    assert section(state, Counter).hooks == 0


def test_a_hook_that_writes_another_slices_section_is_refused() -> None:
    kernel = _kernel(hook=_other_hook)
    state = _started(kernel)
    with pytest.raises(KernelError, match="changed the section 'other' owned by 'other'"):
        apply(state, BumpAction(type="bump"), content_set(), 7, kernel)
