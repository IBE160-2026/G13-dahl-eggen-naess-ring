"""The `credit` slice's facts (AD-16, rule 8, Story 7.1). Pure.

- `has_card`: a card was taken (it is never closed, FR-26: it stays when the wage stops).
  A derived flag content reads: M-070 blocks on it, and it is the card item's held flag.
- `card_minimum_missed_months`: how many bills in a row missed their minimum while an
  overdue amount is still owed, else 0 (rule 8's missed-minimum trigger reads it from
  Story 7.5).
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
