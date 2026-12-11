"""The `belongings` slice's section of the state (AD-21, Stories 8.2, 8.3 and 8.4). Pure.

The licences and mopeds the player has are typed fields here, not choice records: Story
8.5 brings a licence that doesn't come from a choice of kind `option`, and a moped's
running costs and value need its start value and month. Story 8.4's gift moped still has a
choice record (option 2 on `moped`), so the ending and «Hvorfor?» name it. Every field has
a default, so a document from before Story 8.2, 8.3 or 8.4 loads with no upgrade step
(AD-21).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

# Rule 14's two mopeds: a used one (about 7-8 years old) and a new one.
MopedModel = Literal["used", "new"]


class OwnedMoped(BaseModel):
    """The moped the player owns (Story 8.3, rule 14): which one, its start value (the price
    paid, or the used price for a gift), the game month it was got, the choice that got it,
    whose cause its insurance and fuel are charged under, and whether it was a gift (Story
    8.4)."""

    model_config = ConfigDict(frozen=True)

    model: MopedModel
    start_value: int
    got_month: int
    choice_seq: int
    # Got as a gift (Story 8.4, `take_gift_moped`), not bought.
    gift: bool = False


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
