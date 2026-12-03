"""Choice records (AD-9). Pure.

Each applied choice gets a sequence number from the state, in confirmation order; cause
links use it, never `request_id` or log order. The record keeps the option's wellbeing
effects as content gave them; applying them is Story 2.7, and the view never shows
them before they are picked (AD-13).
"""

from pydantic import BaseModel, ConfigDict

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
    )
    updated = ChoicesSection(next_seq=choices.next_seq + 1, records=[*choices.records, record])
    return with_section(state, updated), record.seq
