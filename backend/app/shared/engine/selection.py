"""What arrives in a month (AD-8): the kernel section `selection`. Pure.

The one selection step (Story 2.6) decides what arrives when a month opens and stores
it here; until it exists, tests and the e2e helper prepare the section. Each stored
item carries where it came from, `source: library` with its id and version (AD-8's
stored-item shape), so V2's generated items are a new variant and nothing stored here
changes shape. Story 2.5 stores the month's event only.

The month's event is open while `selection.month` is the current month, an event is
stored, and no choice record exists for it this month; `pending` is `event` then
(AD-13), once the life is past the pengegave.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.shared.engine.choices import ChoicesSection
from app.shared.engine.state import GameCore, section


class StoredItem(BaseModel):
    """A content item a month holds: where it came from, its id and its version (AD-8)."""

    model_config = ConfigDict(frozen=True)

    source: Literal["library"] = "library"
    id: str
    version: int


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
