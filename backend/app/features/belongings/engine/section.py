"""The `belongings` slice's section of the state (AD-21, Stories 8.2 and 8.3). Pure.

The licences and mopeds the player has are typed fields here, not choice records:
Stories 8.4 and 8.5 bring a moped and a licence that don't come from a choice of kind
`option`. Every field has a default, so a document from before Story 8.2 or 8.3 loads with
no upgrade step (AD-21).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

# Rule 14's two mopeds: a used one (about 7-8 years old) and a new one.
MopedModel = Literal["used", "new"]


class OwnedMoped(BaseModel):
    """The moped the player owns (Story 8.3, rule 14): which one, its start value (the price
    paid), the game month it was got, and the choice that got it, whose cause its insurance
    and fuel are charged under."""

    model_config = ConfigDict(frozen=True)

    model: MopedModel
    start_value: int
    got_month: int
    choice_seq: int


class BelongingsSection(BaseModel):
    """What the player owns: the moped licence by the game month it was got, the moped, and
    the parents' insurance share once drawn."""

    model_config = ConfigDict(frozen=True)

    # The game month the moped licence was got (Story 8.2, FR-28); None while it isn't held.
    moped_licence_month: int | None = None
    # The moped owned (Story 8.3, FR-29); None with none. At most one at a time.
    moped: OwnedMoped | None = None
    # Whether the parents pay part of the moped insurance (rule 14): drawn once, at the
    # first moped, and kept for every later one; None until then.
    parents_pay_insurance: bool | None = None
