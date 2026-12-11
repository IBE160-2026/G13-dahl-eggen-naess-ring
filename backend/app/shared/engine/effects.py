"""Option effects (AD-21, Story 2.5): the kernel sends each effect to its kind's handler. Pure.

An option's effects are typed data (`EffectRef`); the slice that owns a kind registers
its handler (`KernelBuilder.add_effect_handler`). An option is possible only if every
effect's `possible` is true on the state before the option. Its effects then apply in
content order under one cause, the choice's sequence number (AD-9), so an option never
half-applies: `possible` is checked for all of them first, and the content check allows
at most one effect per exclusive key («money», «the flag x»), so the checks hold
together. Each `apply` may write only its owner's section and the kernel's open
sections; that is checked after every effect.

Each applied effect leaves at most one result line, built here from its params, with
the cause key and the effect's index (`ResultLine`).
"""

from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel

from app.shared.engine.content_model import EffectParams, EffectRef
from app.shared.engine.context import EffectTable, KernelContext
from app.shared.engine.kernel import EffectHandler, check_owned_sections
from app.shared.engine.results import ResultLine


def handler_for(effects: EffectTable, ref: EffectRef) -> EffectHandler:
    """The kind's handler; a kind with none is a bug the content check prevents."""
    handler = effects.handlers.get(ref.kind)
    if handler is None:
        raise LookupError(f"no effect handler for the kind {ref.kind!r}")
    return handler


def typed_params(handler: EffectHandler, ref: EffectRef) -> EffectParams:
    """The effect's params as its kind's `ParamModel`: as checked, or typed now (content
    built in code keeps them as written)."""
    if isinstance(ref.params, handler.param_model):
        return ref.params
    return handler.param_model.model_validate(ref.params)


def option_possible(
    state: BaseModel, refs: Sequence[EffectRef], effects: EffectTable, ctx: Any
) -> bool:
    """Every effect is possible on `state`, the state before the option."""
    for ref in refs:
        handler = handler_for(effects, ref)
        if not handler.possible(state, typed_params(handler, ref), ctx):
            return False
    return True


def own_action(refs: Sequence[EffectRef], effects: EffectTable) -> str | None:
    """The action that answers an option with these effects in place of `event_choice`
    (Story 7.4: `ask_family`), or None (`EffectParams.own_action`)."""
    for ref in refs:
        action = typed_params(handler_for(effects, ref), ref).own_action()
        if action is not None:
            return action
    return None


def option_cost(refs: Sequence[EffectRef], effects: EffectTable) -> int:
    """What the pick itself pays, over every effect (never negative)."""
    return sum(typed_params(handler_for(effects, ref), ref).cost() for ref in refs)


def apply_effects[S: BaseModel](
    state: S, refs: Sequence[EffectRef], cause: str, ctx: Any
) -> tuple[S, list[ResultLine]]:
    """The state after every effect, in content order under `cause`, and their lines."""
    effects: EffectTable = ctx.effects
    lines: list[ResultLine] = []
    for index, ref in enumerate(refs):
        handler = handler_for(effects, ref)
        params = typed_params(handler, ref)
        after = handler.apply(state, params, cause, ctx)
        check_owned_sections(effects.section_owners, state, after, handler.owner)
        if isinstance(ctx, KernelContext):
            ctx.effect_owners_run.add(handler.owner)
        state = after
        line = params.result_line()
        if line is not None:
            kind, amount = line
            lines.append(ResultLine(kind=kind, amount=amount, cause=cause, effect=index))
    return state, lines
