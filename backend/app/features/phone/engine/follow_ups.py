"""The `phone` slice's follow-up proposer (FR-46c, AD-8, Story 5.5). Pure.

`propose_follow_ups` proposes one `FollowUpCandidate` per opener chosen with an option
that sets a flag its follow-up requires: an event choice record (`kind: event`) for the
opener of a boomerang pair whose chosen option's effects, typed through their handlers,
set one of the follow-up's `requires_flags` (`shared/engine/follow_ups.option_flags`, which
the drop rule reads too). E-006's «Si nei» opens nothing. An opener
whose follow-up was already chosen proposes nothing. The proposer never draws and never
decides: the kernel's selection step draws the delay, keeps the schedule in its
`follow_ups` section and picks the month's event (`shared/engine/follow_ups.py`).
"""

from pydantic import BaseModel

from app.shared.engine.choices import event_records
from app.shared.engine.content_model import Event
from app.shared.engine.context import KernelContext
from app.shared.engine.follow_ups import FollowUpCandidate, option_flags


def propose_follow_ups(state: BaseModel, ctx: KernelContext, month: int) -> list[FollowUpCandidate]:
    """A candidate per opener chosen with an option that sets its follow-up's flag."""
    records = event_records(state)
    chosen = {record.event_id for record in records}
    candidates: list[FollowUpCandidate] = []
    for record in records:
        opener = ctx.content.events.get(record.event_id)
        if not isinstance(opener, Event) or opener.boomerang is None:
            continue
        if opener.boomerang.role != "opener":
            continue
        pair = ctx.content.boomerang_pair(opener.boomerang.pair)
        if pair is None or pair[0].id != opener.id:
            continue
        follow_up = pair[1]
        if follow_up.id in chosen:
            continue
        if not option_flags(opener, record.option, ctx.effects) & set(follow_up.requires_flags):
            continue
        candidates.append(
            FollowUpCandidate(
                id=follow_up.id,
                version=follow_up.version,
                opener=opener.id,
                opened=record.month,
            )
        )
    return candidates
