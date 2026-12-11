"""The `belongings` slice's section of the state (AD-21, Story 8.2). Pure.

The licences and mopeds the player has are typed fields here, not choice records:
Stories 8.4 and 8.5 bring a moped and a licence that don't come from a choice of kind
`option`. Every field has a default, so a document from before Story 8.2 loads with no
upgrade step (AD-21).
"""

from pydantic import BaseModel, ConfigDict


class BelongingsSection(BaseModel):
    """What the player owns: for now the moped licence, by the game month it was got."""

    model_config = ConfigDict(frozen=True)

    # The game month the moped licence was got (Story 8.2, FR-28); None while it isn't held.
    moped_licence_month: int | None = None
