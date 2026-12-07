"""What arrives in a month (AD-8): the selection step and the kernel section `selection`. Pure.

The one selection step decides what arrives when a month opens and stores it here. Each
stored item carries where it came from, `source: library` with its id and version (AD-8's
stored-item shape), so V2's generated items are a new variant and nothing stored here
changes shape. Story 2.6 selects the month's event only.

Proposing and checking are separate (AD-8). Proposers, registered by the slices
(`add_selection_proposer`), return candidates and never draw. The step alone decides:
month 1 is never drawn (its only choice is the pengegave, FR-46a), and a quiet month (not
one of config's `active_months`) gets no event. In an active month it keeps the eligible
candidates (`event_eligible`), sorts them by content id and draws one index under its own
draw key, stored in the draw store first (AD-6). With none eligible the month is quiet:
`selection` stores `{month, event: null}` (FR-46b).

The month's event is open while `selection.month` is the current month, an event is
stored, and no choice record exists for it this month; `pending` is `event` then
(AD-13), once the life is past the pengegave.
"""

from collections.abc import Callable, Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import Event
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import selection_key
from app.shared.engine.facts import event_flags_set
from app.shared.engine.state import GameCore, section, with_section

# The age in months of game month 1 (January the year the player turns 15).
FIRST_MONTH_AGE = 15 * 12
# The kinds a proposer may propose; Story 2.6 builds the drawn event.
EVENT = "event"
PROPOSER_KINDS: frozenset[str] = frozenset({EVENT})


class SelectionError(Exception):
    """A stored selection draw that doesn't index the month's eligible list."""


class StoredItem(BaseModel):
    """A content item a month holds: where it came from, its id and its version (AD-8)."""

    model_config = ConfigDict(frozen=True)

    source: Literal["library"] = "library"
    id: str
    version: int


# A proposer's candidate has the stored item's shape, so the chosen one is stored as is.
Candidate = StoredItem
# `propose(state, ctx, month) -> [Candidate]`; it never draws.
Propose = Callable[[BaseModel, KernelContext, int], Sequence[Candidate]]


class SelectionSection(BaseModel):
    """The kernel section `selection`: the month it was made for and its event."""

    model_config = ConfigDict(frozen=True)

    # 0 until a selection is stored.
    month: int = 0
    event: StoredItem | None = None


def open_event(state: BaseModel) -> StoredItem | None:
    """The month's event while it waits for a choice, else None."""
    core = section(state, GameCore)
    selection = section(state, SelectionSection)
    stored = selection.event
    if stored is None or selection.month != core.current_month:
        return None
    chosen = any(
        record.month == core.current_month and record.event_id == stored.id
        for record in section(state, ChoicesSection).records
    )
    return None if chosen else stored


def age_in_months(month: int) -> int:
    """The player's age in months during game month `month`."""
    return FIRST_MONTH_AGE + month - 1


def seen_events(state: BaseModel) -> frozenset[str]:
    """The events chosen earlier in this playthrough, from the choice records."""
    return frozenset(record.event_id for record in section(state, ChoicesSection).records)


def event_eligible(event: Event, month: int, flags: frozenset[str], seen: frozenset[str]) -> bool:
    """FR-46b: the age in range, every required flag set, no blocking flag set, not seen."""
    age = age_in_months(month)
    return (
        event.age.from_months <= age <= event.age.to_months
        and all(flag in flags for flag in event.requires_flags)
        and not any(flag in flags for flag in event.blocks_flags)
        and event.id not in seen
    )


def eligible_events(
    state: BaseModel, ctx: KernelContext, month: int, candidates: Sequence[Candidate]
) -> list[Candidate]:
    """The candidates that may arrive in `month`, one per id, sorted by content id. Only
    a regular event of the pinned library at the proposed version is a candidate."""
    # Content flags through the `content_flags` fact `life` provides, derived flags
    # through their boolean facts (AD-16); the kernel never reads `life` itself.
    flags = event_flags_set(ctx.facts)
    seen = seen_events(state)
    kept: dict[str, Candidate] = {}
    for candidate in candidates:
        event = ctx.content.events.get(candidate.id)
        if not isinstance(event, Event) or event.version != candidate.version:
            continue
        if event_eligible(event, month, flags, seen):
            kept[candidate.id] = candidate
    return [kept[key] for key in sorted(kept)]


def is_active_month(month: int, ctx: KernelContext) -> bool:
    """Whether game month `month` is one of config's active months; month 1 never is drawn."""
    calendar_month = (month - 1) % 12 + 1
    return month > 1 and calendar_month in ctx.config.figures.active_months.value


def select_month[S: BaseModel](
    state: S, ctx: KernelContext, month: int, proposers: Sequence[Propose]
) -> S:
    """The selection step for the month just opened: its event, or none (AD-8)."""
    event: StoredItem | None = None
    if is_active_month(month, ctx):
        candidates = [c for propose in proposers for c in propose(state, ctx, month)]
        eligible = eligible_events(state, ctx, month, candidates)
        if eligible:
            state, index = ctx.draws.draw(state, month, selection_key(EVENT), len(eligible))
            if not 0 <= index < len(eligible):
                raise SelectionError(
                    f"month {month}'s stored event draw {index} is outside 0..{len(eligible) - 1}"
                )
            event = eligible[index]
    return with_section(state, SelectionSection(month=month, event=event))
