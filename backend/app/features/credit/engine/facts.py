"""The `credit` slice's facts (AD-16, rule 8, Story 7.1). Pure.

- `has_card`: a card was taken (it is never closed, FR-26: it stays when the wage stops).
  A derived flag content reads: M-070 blocks on it, and it is the card item's held flag.
- `card_minimum_missed_months`: how many bills in a row missed their minimum while an
  overdue amount is still owed, else 0 (rule 8's missed-minimum trigger reads it from
  Story 7.5).
- `card_use_on` and `card_limit` (Story 7.2): card use is on for a card held, and the
  card's limit (0 without a card). `ledger.card_use` builds the card as a payment source
  from them, and `ledger.pay` works out the room left from the limit and its own card
  balance, so no fact holds a room that a payment earlier in the same step has changed.
"""

from pydantic import BaseModel

from app.features.credit.engine.card import credit_section


def has_card(state: BaseModel) -> bool:
    """`has_card`: a card was taken."""
    return credit_section(state).card is not None


def card_minimum_missed_months(state: BaseModel) -> int:
    """`card_minimum_missed_months`: the missed bills in a row while something is overdue."""
    card = credit_section(state).card
    if card is None or card.overdue <= 0:
        return 0
    return card.missed_months


def card_use_on(state: BaseModel) -> bool:
    """`card_use_on`: a card is held and «Bruk kortet» is on."""
    card = credit_section(state).card
    return card is not None and card.use_on


def card_limit(state: BaseModel) -> int:
    """`card_limit`: the card's limit in kroner, 0 without a card."""
    card = credit_section(state).card
    return card.limit if card is not None else 0
