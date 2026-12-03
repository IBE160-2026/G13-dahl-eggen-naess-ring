"""The engine's entry point: `apply(state, action, content, seed, kernel)` (AD-4, AD-21). Pure.

`apply` takes no wall-clock time; the shell passes the content and the seed in. It
builds a `KernelContext` once per step, with `ctx.draws` bound to the seed (AD-6), and
runs the handlers for the action. A handler writes its owner's section, and the kernel's
sections other than `core` only through the kernel's functions (`ledger`, `draws`,
`choices`, `results`); `apply` compares every other section before and after each
handler and raises `KernelError` if one changed.

The start opens month 1 in the ledger (AD-9), then runs each slice's start hook in
order. Any other action goes to the handler its slice registered with it. A handler
refuses by raising `ActionRefused` before it changes anything (AD-13).
"""

from pydantic import BaseModel

from app.shared.engine.actions import StartAction
from app.shared.engine.content_model import ContentIdMissing, ContentSet
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import KERNEL, Kernel, KernelError
from app.shared.engine.ledger import open_month
from app.shared.engine.state import CORE, GameCore, section


def _context(state: BaseModel, content: ContentSet, seed: int, kernel: Kernel) -> KernelContext:
    core = section(state, GameCore)
    library = content.libraries.get(core.library_version)
    config = content.configs.get(core.config_version)
    if library is None:
        raise ContentIdMissing("library", core.library_version, core.library_version)
    if config is None:
        raise ContentIdMissing("config", core.config_version, core.library_version)
    return KernelContext(
        content=library, config=config, facts=merged_facts(state, kernel), draws=Draws(seed)
    )


def check_sections(kernel: Kernel, before: BaseModel, after: BaseModel, owner: str) -> None:
    """Raise if a handler of `owner` changed a section that is neither its own nor one of
    the kernel's open sections; `core` and other slices' sections are closed (AD-21)."""
    for registration in kernel.sections:
        if registration.owner == owner:
            continue
        if registration.owner == KERNEL and registration.name != CORE:
            continue
        if getattr(before, registration.name) != getattr(after, registration.name):
            raise KernelError(
                f"a handler of {owner!r} changed the section {registration.name!r} "
                f"owned by {registration.owner!r}"
            )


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


def apply(
    state: BaseModel, action: BaseModel, content: ContentSet, seed: int, kernel: Kernel
) -> BaseModel:
    """The state after `action`; the seed feeds the draws (AD-6)."""
    if isinstance(action, StartAction):
        return _start(state, action, content, seed, kernel)
    registration = next((a for a in kernel.actions if type(action) is a.model), None)
    if registration is None or registration.handler is None:
        raise TypeError(f"no handler for the action {type(action).__name__}")
    ctx = _context(state, content, seed, kernel)
    after = registration.handler(state, action, ctx)
    check_sections(kernel, state, after, registration.owner)
    return after
