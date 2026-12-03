"""The engine's entry point: `apply(state, action, content, seed, kernel)` (AD-4, AD-21). Pure.

`apply` takes no wall-clock time; the shell passes the content and the seed in. It
builds a `KernelContext` once per step and runs the handlers for the action. Every
handler may write only its owner's sections, never the kernel's `core`: `apply` compares
the other sections before and after each handler and raises `KernelError` if one changed.

Only the start action exists so far. It runs each slice's start hook in order;
results arrive with Story 2.3's ledger, and draws (`ctx.draws`) with it.
"""

from pydantic import BaseModel

from app.shared.engine.actions import StartAction
from app.shared.engine.content_model import ContentIdMissing, ContentSet
from app.shared.engine.context import KernelContext
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelError
from app.shared.engine.state import GameCore, section


def _context(state: BaseModel, content: ContentSet, kernel: Kernel) -> KernelContext:
    core = section(state, GameCore)
    library = content.libraries.get(core.library_version)
    config = content.configs.get(core.config_version)
    if library is None:
        raise ContentIdMissing("library", core.library_version, core.library_version)
    if config is None:
        raise ContentIdMissing("config", core.config_version, core.library_version)
    return KernelContext(content=library, config=config, facts=merged_facts(state, kernel))


def check_sections(kernel: Kernel, before: BaseModel, after: BaseModel, owner: str) -> None:
    """Raise if a handler of `owner` changed a section that isn't its own, the kernel's
    `core` included (AD-21)."""
    for registration in kernel.sections:
        if registration.owner == owner:
            continue
        if getattr(before, registration.name) != getattr(after, registration.name):
            raise KernelError(
                f"a handler of {owner!r} changed the section {registration.name!r} "
                f"owned by {registration.owner!r}"
            )


def _start(state: BaseModel, action: StartAction, content: ContentSet, kernel: Kernel) -> BaseModel:
    ctx = _context(state, content, kernel)  # once per step (AD-21)
    for hook in kernel.start_hooks:
        after = hook.on_start(state, action, ctx)
        check_sections(kernel, state, after, hook.owner)
        state = after
    return state


def apply(
    state: BaseModel, action: BaseModel, content: ContentSet, seed: int, kernel: Kernel
) -> BaseModel:
    """The state after `action`. The seed feeds the draws from Story 2.3 on (AD-6)."""
    del seed  # no draws yet
    if isinstance(action, StartAction):
        return _start(state, action, content, kernel)
    raise TypeError(f"no handler for the action {type(action).__name__}")
