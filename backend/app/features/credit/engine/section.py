"""The `credit` slice's section of the state (AD-21, Story 7.1): the card and its bills.
Pure.

The card's balance is the ledger's (`LedgerSection.card`, AD-9); the section holds what
rule 5 needs beside it: the limit copied from config when the card was taken (fixed for
the playthrough, FR-26), how the bill is paid, the overdue amount and how many bills in a
row missed the minimum, and one record per bill.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

# How the bill is paid (FR-26): the whole balance, the minimum, or a fixed amount.
CardMode = Literal["full", "minimum", "fixed"]


class CardPayment(BaseModel):
    """The payment choice: its mode, and the fixed amount in kroner for `fixed` (None for
    the other two)."""

    model_config = ConfigDict(frozen=True)

    mode: CardMode
    amount: int | None = None


class Card(BaseModel):
    """The card taken (FR-26, rule 5): the month it was taken in, its limit in kroner, how
    its bill is paid (a change applies from the next bill: the open month's has run), the
    overdue amount (the minimums not paid, still owed first), how many bills in a row
    missed their minimum, the choice record taking it made (`choice:<seq>`, FR-48), and
    whether card use («Bruk kortet», Story 7.2) is on: off when the card is taken, so the
    player decides when purchases go on it; a card from before Story 7.2 loads with it off."""

    model_config = ConfigDict(frozen=True)

    taken_month: int
    limit: int
    payment: CardPayment
    overdue: int = 0
    missed_months: int = 0
    choice_seq: int
    use_on: bool = False


class CardBill(BaseModel):
    """What the debt step did when `month` opened (rule 5): the balance it found, the
    interest it charged first (0 when the whole balance was paid), the month's minimum,
    what the payment choice asked for (`due`, the overdue amount included), what the
    accounts paid, and whether this month's minimum was missed."""

    model_config = ConfigDict(frozen=True)

    month: int
    balance: int
    interest: int
    minimum: int
    due: int
    paid: int
    missed: bool


class CreditSection(BaseModel):
    """The card (None until it is taken) and its bills, oldest first. Every field has a
    default, so a document from before Story 7.1 loads with no upgrade step (AD-21)."""

    model_config = ConfigDict(frozen=True)

    card: Card | None = None
    bills: tuple[CardBill, ...] = ()
