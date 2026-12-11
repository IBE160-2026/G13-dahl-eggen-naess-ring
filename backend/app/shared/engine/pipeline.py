"""The engine's entry point: `apply(state, action, content, seed, kernel)` (AD-4, AD-21). Pure.

`apply` takes no wall-clock time; the shell passes the content and the seed in. It
builds a `KernelContext` once per step, with `ctx.draws` bound to the seed (AD-6) and
`ctx.effects` holding the effect handlers, and runs the handlers for the action. A
handler writes its owner's section, and the kernel's sections other than `core` only
through the kernel's functions (`ledger`, `draws`, `choices`, `results`, `selection`,
`messages`, `goals`, `triggers`, `follow_ups`);
`apply` compares every other section before and after each handler and raises
`KernelError` if one changed. An action handler may run an option's effects
(`shared/engine/effects.py`), whose handlers may belong to other slices; each effect is
checked against its own owner there and recorded in `ctx.effect_owners_run`, so here a
section of a slice whose effect ran in this step may change too, and no other.

The start opens month 1 in the ledger (AD-9), then runs each slice's start hook in
order. Continue (Story 2.6) closes month M and opens M + 1 in one step (AD-4): it refuses
first (`game_ended` on a life that isn't active, `plan_changed` on a stale
`plan_version`, then `cannot_continue` with the first continue guard's reason), then runs
the `continue` phase for M (the planned activities, then the wellbeing step, rule 12,
then in December the BSU step, then rule 8's triggers at M's end, `triggers.record_triggers`
with the step's facts and config, Story 4.4), closes M in the ledger and, from month 49,
records rule 13's lowest available money (`goals.record_month_end`, Story 3.6). After
month 60 it runs the `after_last` phase with month 60, rule 13's check first (`goals.check`,
stored as `goal_result`, with the step's facts and config) and then the `ending` slot
(`year` stores the ending, Story 4.4), and sets the life `completed`, keeping month 60;
otherwise it opens M + 1 with `plan_version` 0 and runs the `open` phase's slots, ending
with the selection step (AD-8). Every slot handler is checked against its owner's
section, and only the pipeline writes `core`. A slot handler must not refuse: it runs after
every refusal, so an `ActionRefused` from one is a `KernelError` (a logged 500), not a turn
refusal that would hold the player in the month. End early (Story 4.6, FR-43) is
`game_ended` on a life that isn't active and `wrong_step` during the setup steps (fact
`gift_done` false, so the pengegave can't be drawn again); otherwise it only sets the
life `ended`, keeping its month. Any other action goes to the handler its slice
registered with it, and is `game_ended` on a life that isn't active. A handler
refuses by raising `ActionRefused` before it changes anything (AD-13). A plan action
(Story 6.1, `ActionRegistration.plan_action`) is refused `plan_changed` before its
handler when its `plan_version` isn't the state's, and raises `plan_version` by 1 after
its handler succeeds (#123).

Story 7.7 adds the after-action hooks (`kernel.after_action_hooks`): after a slice action's
handler succeeded (and the plan version rose), each hook runs in order on the state, with a
fresh `KernelContext` of the state it runs on, and is checked against its owner's section
like a handler. They never run after the start, continue or end early, and never after a
refusal (a refused handler raised before them). `credit`'s crisis hook is the first: rule
8's money-in order and the recheck that ends a crisis. Every context carries the kernel's
crisis-option providers (`ctx.crisis_options`), and the selection step gets the proposers of
kind `crisis` first.

`apply_plan(state, content, kernel)` (Story 6.2, AD-4) is the `continue` phase for the open
month up to and including the kernel's wellbeing step: the planned activities applied, then
rule 12 with them, and nothing after it (no December step, no rule 8, no month close). It
draws nothing (no step in it draws, so its seed is 0). `_continue` runs the same steps, as
the first part of its `continue` phase. `view()` runs it on a copy while the life is
active, so the goal card and the wellbeing tile read one after-the-plan state; the copy is
never stored.

`upcoming_costs(state, content, kernel)` (Story 9.4, FR-57, AD-21) runs the kernel's
upcoming-cost providers once, in order, each with a context of the stored state and
`PLAN_SEED`'s draws, which none uses: what the open phase of M + 1 will charge, with no new
choices. It is empty unless the life is active and the open month is before month 60
(FR-49: nothing comes after the last month). `view()` runs it and passes the list on as
`ViewContext.upcoming_costs`.
"""

from pydantic import BaseModel

from app.shared.engine import triggers
from app.shared.engine.actions import ContinueAction, EndEarlyAction, StartAction
from app.shared.engine.content_model import ContentIdMissing, ContentSet
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws
from app.shared.engine.facts import merged_facts
from app.shared.engine.goals import record_month_end, store_check
from app.shared.engine.kernel import (
    AFTER_LAST,
    CONTINUE,
    DECEMBER_SLOT,
    KERNEL_STEP,
    MONTH_STEPS,
    OPEN,
    Kernel,
    KernelError,
    check_owned_sections,
)
from app.shared.engine.ledger import close_month, open_month
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import (
    CARD_WARNING,
    CRISIS,
    EVENT,
    FOLLOW_UP,
    MESSAGE,
    select_month,
)
from app.shared.engine.state import LAST_MONTH, GameCore, section, with_section
from app.shared.engine.upcoming import Upcoming
from app.shared.engine.wellbeing import apply_month


def _context(state: BaseModel, content: ContentSet, seed: int, kernel: Kernel) -> KernelContext:
    core = section(state, GameCore)
    library = content.libraries.get(core.library_version)
    config = content.configs.get(core.config_version)
    if library is None:
        raise ContentIdMissing("library", core.library_version, core.library_version)
    if config is None:
        raise ContentIdMissing("config", core.config_version, core.library_version)
    return KernelContext(
        content=library,
        config=config,
        facts=merged_facts(state, kernel),
        draws=Draws(seed),
        effects=kernel.effects,
        crisis_options=tuple(provider.provide for provider in kernel.crisis_option_providers),
    )


def check_sections(
    kernel: Kernel,
    before: BaseModel,
    after: BaseModel,
    owner: str,
    *,
    also: frozenset[str] = frozenset(),
) -> None:
    """Raise if a handler of `owner` changed a section that is neither its own (nor one
    of a slice in `also`) nor one of the kernel's open sections; `core` and other slices'
    sections are closed (AD-21)."""
    check_owned_sections(kernel.section_owners, before, after, owner, also=also)


def _start(
    state: BaseModel, action: StartAction, content: ContentSet, seed: int, kernel: Kernel
) -> BaseModel:
    state = open_month(state, 1)  # before any setup step (AD-9)
    ctx = _context(state, content, seed, kernel)  # once per step (AD-21)
    for hook in kernel.start_hooks:
        after = hook.on_start(state, action, ctx)
        check_sections(kernel, state, after, hook.owner)
        state = after
    return state


def _kernel_step(
    state: BaseModel, name: str, ctx: KernelContext, month: int, kernel: Kernel
) -> BaseModel:
    if name == "close_month":
        return close_month(state, month)
    if name == "triggers":
        return triggers.record_triggers(state, ctx.facts, ctx.config, month)
    if name == "record_month_end":
        return record_month_end(state, month)
    if name == "goal_check":
        return store_check(state, ctx.facts, ctx.config)
    if name == "selection":
        return select_month(
            state,
            ctx,
            month,
            kernel.proposers(EVENT),
            kernel.proposers(MESSAGE),
            kernel.proposers(FOLLOW_UP),
            kernel.proposers(CARD_WARNING),
            kernel.proposers(CRISIS),
        )
    if name == "wellbeing":
        return apply_month(state, ctx, month)
    raise KeyError(f"the kernel has no month step {name!r}")


def _phase(
    state: BaseModel,
    phase: str,
    month: int,
    content: ContentSet,
    seed: int,
    kernel: Kernel,
    *,
    stop_after: str | None = None,
) -> BaseModel:
    """The phase's slots and kernel steps for `month`, in `MONTH_STEPS` order, up to and
    including the step named `stop_after` when one is given. Each step gets a context of
    the state it runs on (AD-21)."""
    for step_phase, kind, name in MONTH_STEPS:
        if step_phase != phase:
            continue
        if kind == KERNEL_STEP:
            state = _kernel_step(state, name, _context(state, content, seed, kernel), month, kernel)
        elif not (name == DECEMBER_SLOT and (month - 1) % 12 != 11):
            for step in kernel.slot_steps(name):
                try:
                    after = step.run(state, _context(state, content, seed, kernel), month)
                except ActionRefused as refused:
                    raise KernelError(
                        f"the {name} step of {step.owner!r} refused ({refused.code}); a month "
                        "step runs after every refusal and must not refuse"
                    ) from refused
                check_sections(kernel, state, after, step.owner)
                state = after
        if name == stop_after:
            break
    return state


# `apply_plan` stops after the kernel's wellbeing step (Story 6.2, AD-4).
PLAN_LAST_STEP = "wellbeing"
# No step up to the wellbeing step draws, so the copy needs no seed.
PLAN_SEED = 0


def apply_plan(state: BaseModel, content: ContentSet, kernel: Kernel) -> BaseModel:
    """The open month's `continue` phase up to its wellbeing step (Story 6.2, AD-4): the
    planned activities applied, then rule 12 with them. Nothing after it runs, and the
    caller (`view()`) keeps the result as a copy that is never stored."""
    month = section(state, GameCore).current_month
    return _phase(state, CONTINUE, month, content, PLAN_SEED, kernel, stop_after=PLAN_LAST_STEP)


def apply_plan_to_bsu(state: BaseModel, content: ContentSet, kernel: Kernel) -> BaseModel:
    """The open month's `continue` phase up to and including the December BSU deduction
    (Story 7.5): `apply_plan`'s copy, then the deduction in a December month. `view()` runs
    rule 8's crisis check on it in December, since the month-end trigger record follows the
    deduction. Never stored."""
    month = section(state, GameCore).current_month
    return _phase(state, CONTINUE, month, content, PLAN_SEED, kernel, stop_after=DECEMBER_SLOT)


def upcoming_costs(state: BaseModel, content: ContentSet, kernel: Kernel) -> tuple[Upcoming, ...]:
    """Next month's known costs (FR-57): every provider's rows, in order; () unless the
    life is active and the open month is before the last."""
    core = section(state, GameCore)
    if core.status != "active" or core.current_month >= LAST_MONTH:
        return ()
    ctx = _context(state, content, PLAN_SEED, kernel)
    rows: list[Upcoming] = []
    for provider in kernel.upcoming_providers:
        rows += provider.provide(state, ctx)
    return tuple(rows)


def _continue(
    state: BaseModel, action: ContinueAction, content: ContentSet, seed: int, kernel: Kernel
) -> BaseModel:
    core = section(state, GameCore)
    if action.plan_version != core.plan_version:
        raise ActionRefused("plan_changed")
    ctx = _context(state, content, seed, kernel)
    for guard in kernel.continue_guards:
        reason = guard.guard(state, ctx)
        if reason is not None:
            raise ActionRefused("cannot_continue", reason=reason)

    # Every refusal is above; the month closes and the next opens.
    month = core.current_month
    state = _phase(state, CONTINUE, month, content, seed, kernel)
    if month >= LAST_MONTH:
        state = _phase(state, AFTER_LAST, LAST_MONTH, content, seed, kernel)
        core = section(state, GameCore)
        return with_section(state, core.model_copy(update={"status": "completed"}))
    state = open_month(state, month + 1)
    core = section(state, GameCore)
    state = with_section(
        state, core.model_copy(update={"current_month": month + 1, "plan_version": 0})
    )
    return _phase(state, OPEN, month + 1, content, seed, kernel)


def _end_early(state: BaseModel, kernel: Kernel) -> BaseModel:
    if not merged_facts(state, kernel)["gift_done"]:
        raise ActionRefused("wrong_step")
    core = section(state, GameCore)
    return with_section(state, core.model_copy(update={"status": "ended"}))


def apply(
    state: BaseModel, action: BaseModel, content: ContentSet, seed: int, kernel: Kernel
) -> BaseModel:
    """The state after `action`; the seed feeds the draws (AD-6)."""
    if isinstance(action, StartAction):
        return _start(state, action, content, seed, kernel)
    if section(state, GameCore).status != "active":
        raise ActionRefused("game_ended")
    if isinstance(action, ContinueAction):
        return _continue(state, action, content, seed, kernel)
    if isinstance(action, EndEarlyAction):
        return _end_early(state, kernel)
    registration = next((a for a in kernel.actions if type(action) is a.model), None)
    if registration is None or registration.handler is None:
        raise TypeError(f"no handler for the action {type(action).__name__}")
    core = section(state, GameCore)
    if registration.plan_action and action.plan_version != core.plan_version:  # type: ignore[attr-defined]
        raise ActionRefused("plan_changed")
    ctx = _context(state, content, seed, kernel)
    after = registration.handler(state, action, ctx)
    check_sections(kernel, state, after, registration.owner, also=frozenset(ctx.effect_owners_run))
    if registration.plan_action:
        # Only the pipeline writes `core` (AD-21): the plan changed, so its version rises.
        core = section(after, GameCore)
        after = with_section(after, core.model_copy(update={"plan_version": core.plan_version + 1}))
    return _after_action(after, action, content, seed, kernel)


def _after_action(
    state: BaseModel, action: BaseModel, content: ContentSet, seed: int, kernel: Kernel
) -> BaseModel:
    """The after-action hooks in order (Story 7.7), each with a context of the state it
    runs on and checked against its owner's section (and the owners of the effects it ran)."""
    for hook in kernel.after_action_hooks:
        if section(state, GameCore).status != "active":
            break
        hook_ctx = _context(state, content, seed, kernel)
        after = hook.after_action(state, action, hook_ctx)
        check_sections(kernel, state, after, hook.owner, also=frozenset(hook_ctx.effect_owners_run))
        state = after
    return state
