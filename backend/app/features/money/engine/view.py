"""The `money` slice's view (AD-13, Story 3.1): the `bank` part and the hub's interest
chip. Pure.

`bank` is surface 17: the current account and savings with engine-formatted amounts, the
open month's transactions newest first (the kernel ledger's `entries`, so a later story's
costs show here with no change to this slice), each with its ledger `entry_id` (Story
9.1: the `explain` part's «Hvorfor?» uses the same key), and the transfer's two
directions. Each direction carries `min`, `max` and `step` as integers with formatted
strings, the range hint and the out-of-range text (engine constants filled by
`format_kroner`, never library templates), and the reason it is locked: a life that is
no longer active, the start's setup steps still open (the transfer is refused
`wrong_step` then), or nothing to move (`max < min`). The part is null with no
playthrough. A transaction whose `entry.<kind>` text a pinned library lacks shows the
engine's generic text for its key, so the view never fails on it.

The `hub_month` row builds the interest chip under «Denne måneden»: only when the interest
step ran for the open month on savings above 0, even when it came to 0 kr («shown as it
is», FR-22); with savings at 0 there is no chip. Its sheet carries the engine's four
lines, whose last equals the ledger's `interest/earned` for the month: «= 12 kr denne
måneden» when balance × rate / 12 is whole kroner, else «≈ 24 kr denne måneden». The
rate line shows the rate the step used (`InterestRecord.rate`), the config's for a
record written before it was kept.
"""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.features.money.engine.interest import MONTHS_PER_YEAR, is_whole
from app.features.money.engine.section import MoneySection
from app.features.money.engine.transfer import (
    MIN_AMOUNT,
    STEP,
    TARGETS,
    TransferSource,
    transfer_max,
)
from app.shared.engine.content_model import ContentIdMissing, LibraryVersion
from app.shared.engine.context import ViewContext
from app.shared.engine.format import (
    format_kroner,
    format_percent,
    format_signed_kroner,
    render,
)
from app.shared.engine.ledger import Account, LedgerEntry, LedgerSection, entry_id
from app.shared.engine.state import GameCore, section
from app.shared.engine.view import HubChipView, InterestSheetView

MONEY_TEXTS = "money"
# The range under the amount field and the out-of-range refusal (EXPERIENCE «Amount
# entry», «Amount refused»).
RANGE_HINT = "Fra {min} til {max}"
RANGE_ERROR = "Velg et beløp fra {min} til {max}."
# Why a direction is locked (EXPERIENCE «No amount possible»).
LOCKED_EMPTY = "Du har ingen penger å flytte herfra."
LOCKED_ENDED = "Livet er ferdig, så du kan ikke flytte penger."
LOCKED_SETUP = "Du kan flytte penger når oppstarten er ferdig."
# The interest sheet's calculation, after the balance line (UX-DR16).
SHEET_RATE_LINE = "× {rate}"
SHEET_MONTHS_LINE = f"÷ {MONTHS_PER_YEAR} måneder"
SHEET_TOTAL_LINE = "= {amount} denne måneden"
# The last line when balance × rate / 12 isn't whole kroner, so the amount is rounded.
SHEET_ROUNDED_LINE = "≈ {amount} denne måneden"

# A transaction's colour key (DESIGN «Transaction row»): money in, money out, interest,
# or a move between the player's own accounts.
EntryKey = Literal["in", "out", "rate", "move"]
# Each key's generic text, for a transaction whose `entry.<kind>` text a pinned library
# lacks (an older library, or a part added after it was frozen).
ENTRY_FALLBACK: dict[EntryKey, str] = {
    "in": "Penger inn",
    "out": "Penger ut",
    "rate": "Rente",
    "move": "Flyttet",
}


class AccountView(BaseModel):
    """An account row (DESIGN «Account row»)."""

    key: Account
    title: str
    sub: str
    # Raw kroner, for comparisons only; the UI shows `amount_text`.
    amount: int
    amount_text: str


class EntryView(BaseModel):
    """A transaction row (DESIGN «Transaction row»): its key, text and amount."""

    # The ledger's `entry_id`, stable while the month is open: the row's key, and the key
    # of its «Hvorfor?» in the `explain` part (Story 9.1).
    id: str
    key: EntryKey
    text: str
    # Raw signed kroner: + in, − out, a move unsigned. The UI shows `amount_text`.
    amount: int
    amount_text: str


class TransferDirectionView(BaseModel):
    """One direction of the transfer (UX-DR44): from `source` to `target`."""

    source: TransferSource
    target: Account
    min: int
    max: int
    step: int
    min_text: str
    max_text: str
    step_text: str
    # «Fra 1 kr til 12 300 kr», linked to the field.
    range_hint: str
    # «Velg et beløp fra 1 kr til 12 300 kr.», shown on `amount_out_of_range`.
    range_error: str
    # Why no amount can be sent now; null when the field opens.
    locked_reason: str | None


class BankPart(BaseModel):
    """Surface 17 (Story 3.1): the accounts, the month's transactions and the transfer."""

    # Brukskonto, then Sparekonto.
    accounts: list[AccountView]
    # The open month's transactions, newest first.
    entries: list[EntryView]
    # Shown when `entries` is empty.
    entries_empty: str
    # To savings (from the current account), then to the current account.
    directions: list[TransferDirectionView]


def _text(library: LibraryVersion, key: str, params: dict[str, str] | None = None) -> str:
    return render(library.text(MONEY_TEXTS, key).text, params or {})


def entry_kind(entry: LedgerEntry) -> str:
    """The `entry.<kind>` text of a ledger entry: a transfer by its direction."""
    if entry.flow_class == "internal" and entry.part == "transfer":
        if (entry.source, entry.target) == ("current", "savings"):
            return "to_savings"
        if (entry.source, entry.target) == ("savings", "current"):
            return "to_current"
        return "internal_transfer"
    return f"{entry.flow_class}_{entry.part}"


def _entry_text(library: LibraryVersion, entry: LedgerEntry, key: EntryKey) -> str:
    """The entry's `entry.<kind>` text, or its key's generic text when the library lacks it."""
    try:
        return _text(library, f"entry.{entry_kind(entry)}")
    except ContentIdMissing:
        return ENTRY_FALLBACK[key]


def _entry_view(library: LibraryVersion, entry: LedgerEntry, id: str) -> EntryView:
    if entry.flow_class == "internal":
        return EntryView(
            id=id,
            key="move",
            text=_entry_text(library, entry, "move"),
            amount=entry.amount,
            amount_text=format_kroner(entry.amount),
        )
    if entry.flow_class == "interest":
        signed = entry.amount if entry.part == "earned" else -entry.amount
        key: EntryKey = "rate"
    elif entry.flow_class == "in":
        signed, key = entry.amount, "in"
    else:
        signed, key = -entry.amount, "out"
    return EntryView(
        id=id,
        key=key,
        text=_entry_text(library, entry, key),
        amount=signed,
        amount_text=format_signed_kroner(signed),
    )


def _locked_reason(active: bool, set_up: bool, most: int) -> str | None:
    """Why no amount can be sent from a source holding `most`, or None."""
    if not active:
        return LOCKED_ENDED
    if not set_up:
        return LOCKED_SETUP
    if most < MIN_AMOUNT:
        return LOCKED_EMPTY
    return None


def _direction(
    state: BaseModel, source: TransferSource, active: bool, set_up: bool
) -> TransferDirectionView:
    most = transfer_max(state, source)
    texts = {"min": format_kroner(MIN_AMOUNT), "max": format_kroner(most)}
    locked = _locked_reason(active, set_up, most)
    return TransferDirectionView(
        source=source,
        target=TARGETS[source],
        min=MIN_AMOUNT,
        max=most,
        step=STEP,
        min_text=texts["min"],
        max_text=texts["max"],
        step_text=format_kroner(STEP),
        range_hint=RANGE_HINT.format(**texts),
        range_error=RANGE_ERROR.format(**texts),
        locked_reason=locked,
    )


def build_bank(vctx: ViewContext) -> BankPart | None:
    """Null with no playthrough; both directions locked during the setup steps and once
    the life isn't active."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    book = section(state, LedgerSection)
    active = section(state, GameCore).status == "active"
    set_up = bool(vctx.facts["gift_done"])
    rate = format_percent(config.figures.savings_interest_rate.value)
    accounts = [
        AccountView(
            key="current",
            title=_text(library, "account.current"),
            sub=_text(library, "account.current_sub"),
            amount=book.current.amount,
            amount_text=format_kroner(book.current.amount),
        ),
        AccountView(
            key="savings",
            title=_text(library, "account.savings"),
            sub=_text(library, "account.savings_sub", {"rate": rate}),
            amount=book.savings.amount,
            amount_text=format_kroner(book.savings.amount),
        ),
    ]
    return BankPart(
        accounts=accounts,
        entries=[
            _entry_view(library, entry, entry_id(book.month, index))
            for index, entry in reversed(list(enumerate(book.entries)))
        ],
        entries_empty=_text(library, "entries_empty"),
        directions=[_direction(state, source, active, set_up) for source in TARGETS],
    )


def build_interest_chip(vctx: ViewContext) -> HubChipView | None:
    """The interest chip for the open month, with its sheet; None with no savings."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    record = section(state, MoneySection).interest
    month = section(state, GameCore).current_month
    if record is None or record.month != month or record.basis <= 0:
        return None
    figures = config.figures
    rate: Decimal = record.rate if record.rate is not None else figures.savings_interest_rate.value
    total = SHEET_TOTAL_LINE if is_whole(record.basis, rate) else SHEET_ROUNDED_LINE
    sheet = InterestSheetView(
        title=_text(library, "sheet.title"),
        intro=_text(library, "sheet.intro"),
        lines=[
            format_kroner(record.basis),
            SHEET_RATE_LINE.format(rate=format_percent(rate)),
            SHEET_MONTHS_LINE,
            total.format(amount=format_kroner(record.amount)),
        ],
        pointer=_text(library, "sheet.pointer"),
        bsu=_text(library, "sheet.bsu", {"rate": format_percent(figures.bsu_interest_rate.value)}),
    )
    word = _text(library, "chip.interest")
    return HubChipView(
        kind="interest",
        amount=record.amount,
        text=f"{format_signed_kroner(record.amount)} {word}",
        sheet=sheet,
    )
