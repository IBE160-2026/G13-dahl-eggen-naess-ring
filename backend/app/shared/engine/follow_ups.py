"""Boomerang follow-ups (FR-46c, AD-8, Story 5.5): the kernel section `follow_ups`. Pure.

A follow-up is never drawn (FR-46b). `phone` proposes one `FollowUpCandidate` per opener
chosen with an option that sets a flag its follow-up requires (selection kind
`follow_up`); the selection step alone decides and stores, here:

- `schedule`: at the first month opening after the pick, the step draws the delay from
  the opener's range (2 ≤ min ≤ max ≤ 12) under `follow_up_delay_key(<follow-up id>)`,
  stored in the draw store at the opener's month as the delay in months (min + index), so
  the draw is the same whatever month makes it (AD-6). The item waits, due at the
  opener's month plus the delay. A delay is at least 2, so the due month is never past
  when the step runs the month after the pick. An opener chosen before Story 5.5 is
  scheduled at the first opening after it; a due month already past is then taken in
  the next month a follow-up may take. A dropped item is never scheduled again.
- `take_follow_up`: in a month a follow-up may take (`may_take`: an active month, or a
  month after the last active one, 59 and 60 by default: «makes month 59 or 60
  active»), the waiting items due by now are checked in (due, opened, id) order. A
  required flag not set drops one (`flag_cleared`); an age out of range or a blocking
  flag set drops it (`no_fit`), so it is never shown out of range; the first that fits
  is the month's event and `arrived`; the rest wait unchecked (pushed out) until a
  month they may take. In month 60 every one still waiting is dropped (`no_month`);
  `drop_waiting` does the same in a month another kind took (Story 7.6).

Dropped items stay in the section: that is the engine's report of dropped follow-ups,
which the seeded-run report reads (FR-58, Story 8.11). Only the selection step writes the
section (as `messages`, Story 5.2): `phone` can't write a kernel section. Every field has a
default, so an older document loads with an empty schedule and no `STATE_SCHEMA` step.

An opener is drawable only when its longest delay lands by the last active month
(`opener_drawable`), so a follow-up always has an active month at or after its due month.
"""

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.shared.engine.content_model import ConfigFigures, Event, LibraryVersion
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import follow_up_delay_key
from app.shared.engine.facts import event_flags_set
from app.shared.engine.state import LAST_MONTH, age_in_months, section, with_section

FollowUpStatus = Literal["waiting", "arrived", "dropped"]
# Why a follow-up was dropped: its required flag was cleared, its age range or blocking
# flags no longer fit, or no month was left for it.
DropReason = Literal["flag_cleared", "no_fit", "no_month"]


class FollowUpCandidate(BaseModel):
    """A follow-up a proposer proposes: the stored-item shape (AD-8) of the follow-up,
    with its opener's id and the month the opener was chosen in."""

    model_config = ConfigDict(frozen=True)

    source: Literal["library"] = "library"
    id: str
    version: int
    opener: str
    opened: int = Field(ge=1, le=LAST_MONTH)


class ScheduledFollowUp(BaseModel):
    """A follow-up on the schedule: the stored item, its opener, the month the opener was
    chosen in, the due month, and its status. `month` is the month it arrived or was
    dropped in, and `reason` why it was dropped."""

    model_config = ConfigDict(frozen=True)

    source: Literal["library"] = "library"
    id: str
    version: int
    opener: str
    opened: int
    due: int
    status: FollowUpStatus = "waiting"
    month: int | None = None
    reason: DropReason | None = None


class FollowUpsSection(BaseModel):
    """The kernel section `follow_ups` (Story 5.5): every follow-up scheduled, in the
    order it was scheduled, with its status."""

    model_config = ConfigDict(frozen=True)

    items: list[ScheduledFollowUp] = []


# --- the months -----------------------------------------------------------------------


def is_active(figures: ConfigFigures, month: int) -> bool:
    """Whether game month `month` is one of config's active months; month 1 never is."""
    calendar_month = (month - 1) % 12 + 1
    return month > 1 and calendar_month in figures.active_months.value


def last_active_month(figures: ConfigFigures) -> int:
    """The last active game month (58 with January, April, July and October)."""
    return max(month for month in range(1, LAST_MONTH + 1) if is_active(figures, month))


def first_active_from(figures: ConfigFigures, month: int) -> int | None:
    """The first active month at or after `month`, or None when none is left."""
    return next(
        (m for m in range(max(month, 1), LAST_MONTH + 1) if is_active(figures, m)),
        None,
    )


def may_take(figures: ConfigFigures, month: int) -> bool:
    """Whether a follow-up may take `month`: an active month, or one after the last."""
    return is_active(figures, month) or month > last_active_month(figures)


def opener_drawable(event: Event, month: int, figures: ConfigFigures) -> bool:
    """False for an opener whose longest delay from `month` lands past the last active
    month; True for every other event."""
    boomerang = event.boomerang
    if boomerang is None or boomerang.role != "opener" or boomerang.delay is None:
        return True
    return month + boomerang.delay.max <= last_active_month(figures)


# --- the schedule ---------------------------------------------------------------------


def waiting(state: BaseModel) -> list[ScheduledFollowUp]:
    """The follow-ups scheduled and not yet arrived or dropped."""
    return [item for item in section(state, FollowUpsSection).items if item.status == "waiting"]


def _pair(library: LibraryVersion, candidate: FollowUpCandidate) -> tuple[Event, Event] | None:
    """The candidate's opener and follow-up, when the pinned library has them as a pair at
    the proposed version."""
    follow_up = library.events.get(candidate.id)
    if not isinstance(follow_up, Event) or follow_up.boomerang is None:
        return None
    if follow_up.version != candidate.version:
        return None
    pair = library.boomerang_pair(follow_up.boomerang.pair)
    if pair is None or pair[0].id != candidate.opener or pair[1].id != candidate.id:
        return None
    return pair


def schedule[S: BaseModel](
    state: S, ctx: KernelContext, candidates: Sequence[FollowUpCandidate]
) -> S:
    """The state with each new candidate scheduled: its delay drawn at its opener's month
    and stored, and the item waiting. A candidate already scheduled is skipped."""
    stored = section(state, FollowUpsSection)
    known = {(item.id, item.opener) for item in stored.items}
    added: list[ScheduledFollowUp] = []
    for candidate in candidates:
        if (candidate.id, candidate.opener) in known:
            continue
        pair = _pair(ctx.content, candidate)
        if pair is None:
            continue
        delay = pair[0].boomerang.delay if pair[0].boomerang is not None else None
        if delay is None:
            continue
        state, months = ctx.draws.draw(
            state,
            candidate.opened,
            follow_up_delay_key(candidate.id),
            delay.max - delay.min + 1,
            value=lambda index, low=delay.min: low + index,
        )
        added.append(
            ScheduledFollowUp(
                id=candidate.id,
                version=candidate.version,
                opener=candidate.opener,
                opened=candidate.opened,
                due=candidate.opened + months,
            )
        )
        known.add((candidate.id, candidate.opener))
    if not added:
        return state
    return with_section(state, FollowUpsSection(items=[*stored.items, *added]))


def _drop_reason(
    library: LibraryVersion, item: ScheduledFollowUp, month: int, flags: frozenset[str]
) -> DropReason | None:
    """Why `item` can't arrive in `month`, or None when it fits."""
    event = library.events.get(item.id)
    if not isinstance(event, Event) or event.version != item.version:
        return "no_fit"
    if not all(flag in flags for flag in event.requires_flags):
        return "flag_cleared"
    age = age_in_months(month)
    if not event.age.from_months <= age <= event.age.to_months:
        return "no_fit"
    if any(flag in flags for flag in event.blocks_flags):
        return "no_fit"
    return None


def _due(items: list[ScheduledFollowUp], month: int) -> list[int]:
    """The indexes of the follow-ups waiting and due by `month`, in the order they are
    checked: by due month, then the opener's month, then id."""
    return sorted(
        (
            index
            for index, item in enumerate(items)
            if item.status == "waiting" and item.due <= month
        ),
        key=lambda index: (items[index].due, items[index].opened, items[index].id),
    )


def take_follow_up[S: BaseModel](
    state: S, ctx: KernelContext, month: int
) -> tuple[S, ScheduledFollowUp | None]:
    """The state with the month's follow-ups checked, and the one that arrived in `month`,
    if any (FR-46c)."""
    if not may_take(ctx.config.figures, month):
        return state, None
    stored = section(state, FollowUpsSection)
    items = list(stored.items)
    flags = event_flags_set(ctx.facts)
    due = _due(items, month)
    taken: ScheduledFollowUp | None = None
    for index in due:
        item = items[index]
        reason = _drop_reason(ctx.content, item, month, flags)
        if reason is not None:
            items[index] = item.model_copy(
                update={"status": "dropped", "month": month, "reason": reason}
            )
            continue
        taken = item.model_copy(update={"status": "arrived", "month": month})
        items[index] = taken
        # The rest wait unchecked: they are checked in the month they may take.
        break
    if month >= LAST_MONTH:
        items = _dropped_waiting(items, month)
    if items == stored.items:
        return state, taken
    return with_section(state, FollowUpsSection(items=items)), taken


def _dropped_waiting(items: list[ScheduledFollowUp], month: int) -> list[ScheduledFollowUp]:
    return [
        item.model_copy(update={"status": "dropped", "month": month, "reason": "no_month"})
        if item.status == "waiting"
        else item
        for item in items
    ]


def drop_waiting[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """In month 60, the state with every follow-up still waiting dropped: for a month
    another kind took (Story 7.6, the card warning), so `take_follow_up` didn't run. The
    due ones are checked as `take_follow_up` checks them, in the same order: each that
    can't arrive gets its reason (`flag_cleared`, `no_fit`) until the first that fits,
    which the other kind took the month from; it and the rest get `no_month`. Before
    month 60 the state is unchanged: the waiting ones are pushed out."""
    if month < LAST_MONTH:
        return state
    stored = section(state, FollowUpsSection)
    items = list(stored.items)
    flags = event_flags_set(ctx.facts)
    for index in _due(items, month):
        item = items[index]
        reason = _drop_reason(ctx.content, item, month, flags)
        if reason is None:
            break
        items[index] = item.model_copy(
            update={"status": "dropped", "month": month, "reason": reason}
        )
    items = _dropped_waiting(items, month)
    if items == stored.items:
        return state
    return with_section(state, FollowUpsSection(items=items))
