"""The `life` slice's part of the month loop (Story 2.6, AD-8, AD-21). Pure.

- `propose_drawn_events`: the drawn-event proposer. It proposes every regular event of
  the pinned library at its version, never the gift event, and never draws; the kernel's
  selection step checks which are eligible and draws one.
- `choice_guard`: continue waits while `pending` is anything but `none`: a setup step
  (the look or the gift) or the month's event without its choice. So `pending` and
  `cannot_continue` come from the same rule (AD-13); the reason is the pending step.
"""

from pydantic import BaseModel

from app.shared.engine.context import KernelContext
from app.shared.engine.selection import Candidate
from app.shared.engine.state import GameCore, section
from app.shared.engine.view import pending_for


def propose_drawn_events(state: BaseModel, ctx: KernelContext, month: int) -> list[Candidate]:
    """Every regular event, in id order, as a candidate for `month`'s event."""
    return [Candidate(id=event.id, version=event.version) for event in ctx.content.regular_events]


def choice_guard(state: BaseModel, ctx: KernelContext) -> str | None:
    """The pending step while one is open, else None."""
    pending = pending_for(section(state, GameCore), ctx.facts, state)
    return None if pending == "none" else pending
