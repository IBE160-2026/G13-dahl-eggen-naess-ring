"""Choice records (AD-9). Pure.

Each applied choice gets a sequence number from the state, in confirmation order; cause
links use it, never `request_id` or log order. The record keeps the option's wellbeing
effects as content gave them; applying them is Story 2.7, and the view never shows
them before they are picked (AD-13).

Story 6.3 adds choices that aren't an event's option: taking an open option such as a job
(FR-48 «counts as a choice»). Such a record names the FR-18 option in `open_option`, with
`event_id` empty, version and option 0 and no wellbeing effect. It is never the month's
real choice, and nothing reads it as an event (`selection.seen_events`, the phone's event
copies and «Hvorfor?» skip or name it by its option).
"""

from pydantic import BaseModel, ConfigDict

from app.shared.engine.content_model import UnlockOption
from app.shared.engine.state import section, with_section


class ChoiceRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    seq: int
    month: int
    event_id: str
    event_version: int
    option: int
    stress: int
    social: int
    # The FR-18 option taken (Story 6.3), for a choice that isn't an event's option; None
    # for an event's (and for a record from before the story).
    open_option: UnlockOption | None = None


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
    open_option: UnlockOption | None = None,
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
        open_option=open_option,
    )
    updated = ChoicesSection(next_seq=choices.next_seq + 1, records=[*choices.records, record])
    return with_section(state, updated), record.seq
