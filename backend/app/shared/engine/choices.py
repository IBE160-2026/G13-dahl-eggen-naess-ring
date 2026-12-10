"""Choice records (AD-9). Pure.

Each applied choice gets a sequence number from the state, in confirmation order; cause
links use it, never `request_id` or log order. The record keeps the option's wellbeing
effects as content gave them; applying them is Story 2.7, and the view never shows
them before they are picked (AD-13).

A record's `kind` (Story 5.4) is `event` for an event's option (the gift or a regular
event, `option` its index) and `option` for an open option taken (FR-48): then
`event_id` and `event_version` hold the open option's id and version, `option` is 0 and
the wellbeing effects are 0. An `option` record is never the month's real choice. The
default keeps every document stored before it an `event` record, so no schema bump.

Records are only appended, with one exception: `withdraw_choice` removes the record of a
choice undone in the month it was made with nothing hanging on it (a job quit or replaced
before it started, Story 6.3, after the review of 2026-12-10).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.shared.engine.state import section, with_section

ChoiceKind = Literal["event", "option"]


class ChoiceRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    seq: int
    month: int
    event_id: str
    event_version: int
    option: int
    stress: int
    social: int
    # `event` for an event's option, `option` for an open option taken (Story 5.4).
    kind: ChoiceKind = "event"


class ChoicesSection(BaseModel):
    """The kernel section `choices`: the next sequence number and every record."""

    model_config = ConfigDict(frozen=True)

    next_seq: int = 1
    records: list[ChoiceRecord] = []


def record_choice[S: BaseModel](
    state: S,
    *,
    month: int,
    event_id: str,
    event_version: int,
    option: int,
    stress: int,
    social: int,
    kind: ChoiceKind = "event",
) -> tuple[S, int]:
    """The state with the choice recorded, and its sequence number."""
    choices = section(state, ChoicesSection)
    record = ChoiceRecord(
        seq=choices.next_seq,
        month=month,
        event_id=event_id,
        event_version=event_version,
        option=option,
        stress=stress,
        social=social,
        kind=kind,
    )
    updated = ChoicesSection(next_seq=choices.next_seq + 1, records=[*choices.records, record])
    return with_section(state, updated), record.seq


def withdraw_choice[S: BaseModel](state: S, seq: int) -> S:
    """The state without choice record `seq`, for a choice undone in the month it was made
    with nothing hanging on it (a job removed before it started, Story 6.3). The sequence
    number is never given out again."""
    choices = section(state, ChoicesSection)
    records = [record for record in choices.records if record.seq != seq]
    return with_section(state, choices.model_copy(update={"records": records}))


def event_records(state: BaseModel) -> list[ChoiceRecord]:
    """The records of events' options, in order: the ones the month's choice, the phone's
    event copies and the seen events read."""
    return [record for record in section(state, ChoicesSection).records if record.kind == "event"]
