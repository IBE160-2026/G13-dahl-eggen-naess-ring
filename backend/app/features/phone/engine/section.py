"""The `phone` slice's section of the state (AD-8, AD-21, Story 5.1). Pure.

The messages that have arrived, in the order they arrived. Each is a stored item (AD-8:
`source: library`, its id and version) with the month it arrived and the parameters its
text needs, captured when it arrived (AD-13), so a later view never computes a figure.
Story 5.1 adds no arrival: Story 5.2's selection step writes here, and until then only
tests do. Reading a message is never stored (FR-54).
"""

from pydantic import BaseModel, ConfigDict, Field

from app.shared.engine.selection import StoredItem


class ArrivedMessage(StoredItem):
    """A message that arrived in `month`, with the formatted figures its text uses."""

    model_config = ConfigDict(frozen=True)

    month: int = Field(ge=1, le=60)
    params: dict[str, str] = {}


class PhoneSection(BaseModel):
    """Every field has a default, so a document from before Story 5.1 loads with an empty
    `phone` section and no upgrade step (AD-21)."""

    model_config = ConfigDict(frozen=True)

    messages: list[ArrivedMessage] = []
