"""The `money` slice's view (AD-13, Stories 3.1-3.6): the `bank` part, the hub's
interest chip, the month summary's rows and the year end's expected BSU deduction. Pure.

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

Story 3.2 adds the BSU. Its account row shows once the first deposit opened it, with
«Avsluttet» as the sub line once it is closed. The deposit is the third direction, «Til
BSU» (`to_bsu`, kind `bsu_deposit`): `max` is the current account (a larger deposit is cut
to the cap, not refused), `cap_left` the year's cap left, the hint names both, and it is
locked, in the refusals' order, for a life that is over, the setup steps, a closed BSU, a
used-up cap or a current account at or below 0. Every direction carries a unique `id` and
the action `kind` it sends. `bsu_withdraw` is null with no open BSU, else the payout, the
clawback and the sentence for the confirm sheet; `bsu_note` says how much of the open
month's latest deposit fit under the cap when it was cut (worked example 14). The BSU's
texts are `money` library texts filled by `format_kroner` and `format_percent`.

Story 3.3 adds the spending level and the everyday costs. `spending` is «Hvor mye bruker
du i måneden?»: each level with its name, the kroner this month's wage after tax would
give it, its example purchases (before or from `own_bills_age`), whether it is in use
(`current`) and whether it was picked for next month (`chosen`); «Gjelder fra <måned>»
while a change waits, the no-wage note while `wage_after_tax` is 0, and the turn lock
«Flytt» has. `everyday_costs` lists the costs options started that aren't stopped, each
named by the event that started it, with the reason its «Stopp» is locked: the turn lock,
or «Bindingstiden varer ut <måned>.», the first month it may be stopped in. The mobile and
the ticket are transactions of their own kinds (`cost_mobile`, `cost_transport`); any
other cost is `out_costs`.

Story 3.6 adds the life-goal card after the accounts (`life_goal`, null with no goal): the
heading «Livsmål: <goal>» with the percentage beside it, the progress bar's figure from
`goals.progress` (the measure the check after month 60 uses), and rows per goal. Goal 1:
«Spart» and «Målet». Goal 2: «Tilgjengelig», or «Lavest fra januar» once a month from 49
is recorded, then «Målet» and «Gjeld» (0 kr too), with the buffer rule as its note. Goal
3: «Tilgjengelig» and «Målet» (the price) until the experience is bought, then
«Tilgjengelig» alone with the bought sentence. Progress is worked out on the state after
the planned payments (`after`: the view's copy with the open month's plan applied,
`ViewContext.after_plan`, Story 6.2); when that changes available money or net savings,
the card is marked «Etter planlagte aktiviteter» with «Før planen: <percent>.» beside it.

Story 3.4 adds the automatic transfer from savings that covers a payment (FR-45): its
entry is kind `savings_cover` («Flyttet fra sparekontoen»), a move apart from the
player's own «Til brukskonto».

Story 3.5 adds the year's unexpected expense (FR-24): its `out/unexpected` entry is named
by the expense charged in the open month («Mobilskjermen knuste»), or by
`entry.out_unexpected` when the library lacks it.

The `hub_summary` rows are «Hva gikk pengene til?» (UX-DR29): the month's spending with
the level's examples, the month's `out/costs` with their names, the month's unexpected
expense by its name (Story 3.5, with «summary.unexpected»), the month's automatic
transfers from savings summed in one row (Story 3.4, key `move`, unsigned, with «Brukskontoen
hadde ikke nok.»), and, in the month the player turns `own_bills_age`, the bills line. A
row with nothing to say is left out.

The `year_end.money` row is the expected BSU deduction, for an open BSU only, from the
same `expected_deduction` the December step pays, with the sentence for, in this order: no
tax, no deposits this year, a deduction rounded to 0 kr (1-4 kr deposited, #306), one cut
to the year's tax, which it names (#306, Story 6.5), or the amount that comes when the
player continues. It follows `work`'s tax line (Story 6.5), which `money` reads only as
the fact `tax_this_year`.

The `hub_month` rows are the spending chip (Story 6.3), «−6 339 kr brukt» in a month the
spending step spent above 0, and the interest chip under «Denne måneden»: only when the interest
step ran for the open month on savings above 0, even when it came to 0 kr («shown as it
is», FR-22); with savings at 0 there is no chip. Its sheet carries the engine's four
lines, whose last equals the savings interest credited this month (`interest/earned`
also holds an open BSU's interest, which has no chip, Story 3.2): «= 12 kr denne
måneden» when balance × rate / 12 is whole kroner, else «≈ 24 kr denne måneden». The
rate line shows the rate the step used (`InterestRecord.rate`), the config's for a
record written before it was kept.
"""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.features.money.engine.bsu import (
    MIN_DEPOSIT,
    bsu_record,
    cap_left,
    deposit_max,
    deposited_this_year,
    expected_deduction,
    full_deduction,
    is_open,
    tax_fact,
    withdrawal,
)
from app.features.money.engine.costs import (
    MOBILE_CAUSE,
    TRANSPORT_CAUSE,
    everyday_costs,
    first_bills_month,
    pays_own_bills,
)
from app.features.money.engine.interest import MONTHS_PER_YEAR, is_whole
from app.features.money.engine.section import MoneySection
from app.features.money.engine.spending import (
    spending_amount,
    spending_record,
    spent_this_month,
    wage_after_tax,
)
from app.features.money.engine.transfer import (
    MIN_AMOUNT,
    STEP,
    TARGETS,
    TransferSource,
    transfer_max,
)
from app.features.money.engine.unexpected import charged_this_month
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import (
    ConfigVersion,
    ContentIdMissing,
    LibraryVersion,
    LifeGoal,
    SpendingLevel,
)
from app.shared.engine.context import ViewContext
from app.shared.engine.costs import EverydayCost, first_stop_month, running_in, stoppable_in
from app.shared.engine.format import (
    format_kroner,
    format_month,
    format_percent,
    format_signed_kroner,
    render,
)
from app.shared.engine.goals import (
    BUFFER_FROM_MONTH,
    DEBT_FREE,
    SAVE_BIG,
    GoalProgress,
    available_money,
    lowest_from_49,
    net_savings,
    progress,
)
from app.shared.engine.ledger import (
    CHOICE,
    SAVINGS_COVER,
    Account,
    EntryAccount,
    LedgerEntry,
    LedgerSection,
    entry_id,
    system_cause,
)
from app.shared.engine.state import LAST_MONTH, GameCore, section
from app.shared.engine.view import HubChipView, InterestSheetView, MonthSummaryRow, YearMoneyRow

MONEY_TEXTS = "money"
# The range under the amount field and the out-of-range refusal (EXPERIENCE «Amount
# entry», «Amount refused»).
RANGE_HINT = "Fra {min} til {max}"
RANGE_ERROR = "Velg et beløp fra {min} til {max}."
# Why a direction is locked (EXPERIENCE «No amount possible»).
LOCKED_EMPTY = "Du har ingen penger å flytte herfra."
LOCKED_ENDED = "Spillet er avsluttet, så du kan ikke flytte penger."
LOCKED_SETUP = "Du kan flytte penger når oppstarten er ferdig."
# The interest sheet's calculation, after the balance line (UX-DR16).
SHEET_RATE_LINE = "× {rate}"
SHEET_MONTHS_LINE = f"÷ {MONTHS_PER_YEAR} måneder"
SHEET_TOTAL_LINE = "= {amount} denne måneden"
# The last line when balance × rate / 12 isn't whole kroner, so the amount is rounded.
SHEET_ROUNDED_LINE = "≈ {amount} denne måneden"

# The spending level (Story 3.3, EXPERIENCE «Spending»): when a change applies, and why
# nothing is spent with no wage.
APPLIES_FROM = "Gjelder fra {month}"
NO_WAGE_NOTE = "Du har ingen lønn ennå, så du bruker ingenting."
# Why an everyday cost's «Stopp» is locked while binding is left: the month it may be
# stopped in (Story 3.3).
BINDING_REASON = "Bindingstiden varer ut {month}."
# Month 60 (FR-49): a spending level or a cost stop lands next month, which never comes, so
# both are locked with this reason (the turn lock still wins).
LOCKED_LAST_MONTH = "Siste måned. Endringer her gjelder fra neste måned, så de får ingen virkning."
SPENDING_LEVELS: tuple[SpendingLevel, ...] = ("low", "normal", "high")
# The month summary's row ids (`hub_summary`, Story 3.3).
SPENDING_ROW_ID = "money.spending"
COSTS_ROW_ID = "money.costs"
BILLS_ROW_ID = "money.bills"
# The automatic transfers from savings (Story 3.4).
COVER_ROW_ID = "money.cover"
# The year's unexpected expense (Story 3.5).
UNEXPECTED_ROW_ID = "money.unexpected"
COVER_CAUSE = system_cause(SAVINGS_COVER)
# A cost entry's kind by its system cause; any other cost is `out_costs` (Story 3.3).
COST_KINDS: dict[str, str] = {MOBILE_CAUSE: "cost_mobile", TRANSPORT_CAUSE: "cost_transport"}

# A direction's id, unique in `directions`, and the action type it sends (Story 3.2).
DirectionId = Literal["to_savings", "to_current", "to_bsu"]
DirectionKind = Literal["transfer", "bsu_deposit"]
# Each transfer source's direction id.
TRANSFER_IDS: dict[TransferSource, DirectionId] = {
    "current": "to_savings",
    "savings": "to_current",
}
# The year end's BSU row id (`year_end.money`).
DEDUCTION_ROW_ID = "money.bsu_deduction"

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
    # The `entry.<kind>` it is named by («to_bsu», «from_bsu», ...), so the UI can find
    # the row of the action it sent (Story 3.2).
    kind: str
    text: str
    # Raw signed kroner: + in, − out, a move unsigned. The UI shows `amount_text`.
    amount: int
    amount_text: str


class TransferDirectionView(BaseModel):
    """One direction of the transfer (UX-DR44): from `source` to `target`, sent as an
    action of type `kind` (a transfer, or a BSU deposit)."""

    id: DirectionId
    kind: DirectionKind
    source: TransferSource
    target: Account
    min: int
    max: int
    step: int
    min_text: str
    max_text: str
    step_text: str
    # «Fra 1 kr til 12 300 kr», linked to the field; the BSU's also names the cap left.
    range_hint: str
    # «Velg et beløp fra 1 kr til 12 300 kr.», shown on `amount_out_of_range`.
    range_error: str
    # Why no amount can be sent now; null when the field opens. A direction is locked
    # whenever it is set.
    locked_reason: str | None
    # The BSU deposit's cap left this calendar year; null for a transfer.
    cap_left: int | None


class BsuWithdrawView(BaseModel):
    """The BSU withdrawal's confirm sheet (Story 3.2): what comes to the current account,
    the deductions taken back, and what it means."""

    payout: int
    clawback: int
    payout_text: str
    clawback_text: str
    # «BSU-en avsluttes for resten av spillet.»
    sentence: str
    # Why it can't be sent now (a life that is over, the setup steps); null otherwise.
    locked_reason: str | None


class SpendingLevelView(BaseModel):
    """One radio card of «Hvor mye bruker du i måneden?» (Story 3.3)."""

    level: SpendingLevel
    # «Lite», «Vanlig», «Mye».
    name: str
    # What this month's wage after tax would give at this level; raw kroner for
    # comparisons only, the UI shows `amount_text`.
    amount: int
    amount_text: str
    # Example purchases, never an amount or an activity kind.
    examples: str
    # The level in use («Dette bruker du nå»).
    current: bool
    # Picked this month for the next.
    chosen: bool


class SpendingView(BaseModel):
    """The spending level (rule 16, Story 3.3)."""

    levels: list[SpendingLevelView]
    # «Gjelder fra mars» while a picked level waits for next month; else null.
    applies_from: str | None
    # «Du har ingen lønn ennå, så du bruker ingenting.» with no wage; else null.
    note: str | None
    # Why no level can be picked now (a life that is over, the setup); else null.
    locked_reason: str | None


class EverydayCostView(BaseModel):
    """A running everyday cost an option started, with «Stopp» (Story 3.3)."""

    # The starting choice's cause, `choice:<seq>`: what `stop_cost` sends.
    id: str
    # The event that started it.
    title: str
    amount: int
    # «139 kr i måneden» is the UI's; this is «139 kr».
    amount_text: str
    # Why «Stopp» is locked: the turn lock, or «Bindingstiden varer ut mars.»; else null.
    stop_locked_reason: str | None


class GoalRowView(BaseModel):
    """A row of the life-goal card (Story 3.6): «Spart», «Målet», «Gjeld», ..."""

    label: str
    # Raw kroner, for comparisons only; the UI shows `amount_text`.
    amount: int
    amount_text: str


class LifeGoalCardView(BaseModel):
    """The life-goal card with its progress bar (Story 3.6, rule 13, UX-DR23): the
    figure from `goals.progress`, the same measure the check after month 60 uses."""

    goal: LifeGoal
    # «Livsmål: Spare til noe stort»: the bar's label.
    heading: str
    # 0-100, floored: the bar's `aria-valuenow`.
    percent: int
    # «42 %», beside the heading.
    percent_text: str
    rows: list[GoalRowView]
    # Goal 2's buffer rule, or goal 3's sentence once the experience is bought; else null.
    note: str | None
    # «Etter planlagte aktiviteter» when planned payments change the figure (Story 6.1);
    # else null.
    after_plan: str | None
    # «Før planen: 40 %.» beside `after_plan`; else null.
    before_plan: str | None


class BankPart(BaseModel):
    """Surface 17 (Stories 3.1, 3.2, 3.3, 3.6): the accounts, the life goal's progress,
    the month's transactions, the transfer with the BSU deposit, the BSU withdrawal, the
    spending level and the running everyday costs."""

    # Brukskonto, Sparekonto, then BSU once it is opened.
    accounts: list[AccountView]
    # The life-goal card, shown after the accounts; null with no goal (Story 3.6).
    life_goal: LifeGoalCardView | None
    # The open month's transactions, newest first.
    entries: list[EntryView]
    # Shown when `entries` is empty.
    entries_empty: str
    # To savings (from the current account), to the current account, then to the BSU.
    directions: list[TransferDirectionView]
    # Null with no open BSU.
    bsu_withdraw: BsuWithdrawView | None
    # After a deposit this month that was cut to the year's cap: how much went in and how
    # much stayed; null otherwise.
    bsu_note: str | None
    # «Hvor mye bruker du i måneden?» (Story 3.3).
    spending: SpendingView
    # The running everyday costs, in the order they started (Story 3.3).
    everyday_costs: list[EverydayCostView]


def _text(library: LibraryVersion, key: str, params: dict[str, str] | None = None) -> str:
    return render(library.text(MONEY_TEXTS, key).text, params or {})


# A move between the player's accounts, by (source, target): its `entry.<kind>`.
MOVE_KINDS: dict[tuple[EntryAccount | None, EntryAccount | None], str] = {
    ("current", "savings"): "to_savings",
    ("savings", "current"): "to_current",
    ("current", "bsu"): "to_bsu",
    ("bsu", "current"): "from_bsu",
    # Story 7.1: the card bill and an extra card payment.
    ("current", "card"): "to_card",
    # Story 7.4: a family loan paid out, and an instalment or an early payoff on it.
    ("family_loan", "current"): "from_family",
    ("current", "family_loan"): "to_family",
    # Story 7.3: a consumer loan paid out, and an instalment or an early payoff on it.
    ("consumer_loan", "current"): "from_loan",
    ("current", "consumer_loan"): "to_loan",
    # Story 7.8: the card balance moved into a payment plan, and an instalment or an early
    # payoff on the plan.
    ("card", "payment_plan"): "card_to_plan",
    ("current", "payment_plan"): "to_plan",
}


def _is_cover(entry: LedgerEntry) -> bool:
    """Whether the entry is an automatic transfer from savings (FR-45, Story 3.4)."""
    return (entry.flow_class, entry.part, entry.cause) == ("internal", "transfer", COVER_CAUSE)


def entry_kind(entry: LedgerEntry) -> str:
    """The `entry.<kind>` text of a ledger entry: the automatic transfer from savings by
    its cause, any other move by its direction, BSU interest by the account it lands on,
    the mobile and the ticket by their cause, and anything the card paid as «on_card»
    (Story 7.2; a move off the card, Story 7.8's card balance into a payment plan, is a move
    by its direction)."""
    if entry.source == "card" and entry.flow_class != "internal":
        return "on_card"
    if (entry.flow_class, entry.part) == ("out", "costs") and entry.cause in COST_KINDS:
        return COST_KINDS[entry.cause]
    if _is_cover(entry):
        return "savings_cover"
    if entry.flow_class == "internal" and entry.part == "transfer":
        return MOVE_KINDS.get((entry.source, entry.target), "internal_transfer")
    if (entry.flow_class, entry.part, entry.target) == ("interest", "earned", "bsu"):
        return "interest_earned_bsu"
    return f"{entry.flow_class}_{entry.part}"


def _entry_text(library: LibraryVersion, entry: LedgerEntry, key: EntryKey) -> str:
    """The entry's `entry.<kind>` text, or its key's generic text when the library lacks it."""
    try:
        return _text(library, f"entry.{entry_kind(entry)}")
    except ContentIdMissing:
        return ENTRY_FALLBACK[key]


def _unexpected_name(state: BaseModel, library: LibraryVersion) -> str | None:
    """The name of the expense charged in the open month; None with none, or when the
    library lacks it."""
    record = charged_this_month(state)
    if record is None or record.charged is None:
        return None
    try:
        return library.expense(record.charged).text
    except ContentIdMissing:
        return None


def _entry_view(
    library: LibraryVersion, entry: LedgerEntry, id: str, unexpected: str | None = None
) -> EntryView:
    """The entry's row; an `out/unexpected` entry is named `unexpected`, the open month's
    expense, when given (Story 3.5). A payment the card made moved no account: it is a
    move with no sign, «Betalt med kortet» (Story 7.2), so the rows add up to what the
    accounts did."""
    if entry.flow_class == "internal" or entry.source == "card":
        return EntryView(
            id=id,
            key="move",
            kind=entry_kind(entry),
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
    text = _entry_text(library, entry, key)
    if (entry.flow_class, entry.part) == ("out", "unexpected") and unexpected is not None:
        text = unexpected
    return EntryView(
        id=id,
        key=key,
        kind=entry_kind(entry),
        text=text,
        amount=signed,
        amount_text=format_signed_kroner(signed),
    )


def _turn_lock(active: bool, set_up: bool) -> str | None:
    """Why no money action can be sent at all now: a life that is over, or the setup."""
    if not active:
        return LOCKED_ENDED
    if not set_up:
        return LOCKED_SETUP
    return None


def _next_month_lock(state: BaseModel, active: bool, set_up: bool) -> str | None:
    """Why an action that lands next month can't be sent: the turn lock, else month 60's
    (FR-49: it would have no effect)."""
    turn = _turn_lock(active, set_up)
    if turn is not None:
        return turn
    if section(state, GameCore).current_month >= LAST_MONTH:
        return LOCKED_LAST_MONTH
    return None


def _locked_reason(active: bool, set_up: bool, most: int) -> str | None:
    """Why no amount can be sent from a source holding `most`, or None."""
    turn = _turn_lock(active, set_up)
    if turn is not None:
        return turn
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
        id=TRANSFER_IDS[source],
        kind="transfer",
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
        cap_left=None,
    )


def _bsu_direction(
    state: BaseModel, library: LibraryVersion, config: ConfigVersion, active: bool, set_up: bool
) -> TransferDirectionView:
    """«Til BSU»: `max` is the current account, and the hint names the cap left."""
    most = deposit_max(state)
    left = cap_left(state, config)
    texts = {
        "min": format_kroner(MIN_DEPOSIT),
        "max": format_kroner(most),
        "cap_left": format_kroner(left),
    }
    locked = _turn_lock(active, set_up)
    if locked is None:
        if bsu_record(state).closed_month is not None:
            locked = _text(library, "bsu.locked_closed")
        elif left < MIN_DEPOSIT:
            locked = _text(library, "bsu.locked_cap")
        elif most < MIN_DEPOSIT:
            locked = _text(library, "bsu.locked_empty")
    return TransferDirectionView(
        id="to_bsu",
        kind="bsu_deposit",
        source="current",
        target="bsu",
        min=MIN_DEPOSIT,
        max=most,
        step=STEP,
        min_text=texts["min"],
        max_text=texts["max"],
        step_text=format_kroner(STEP),
        range_hint=_text(library, "bsu.range_hint", texts),
        range_error=RANGE_ERROR.format(min=texts["min"], max=texts["max"]),
        locked_reason=locked,
        cap_left=left,
    )


def _bsu_account(
    state: BaseModel, library: LibraryVersion, config: ConfigVersion
) -> AccountView | None:
    """The BSU's row once a deposit opened it; «Avsluttet» once it is closed."""
    record = bsu_record(state)
    if not record.opened:
        return None
    if is_open(record):
        rate = format_percent(config.figures.bsu_interest_rate.value)
        sub = _text(library, "account.bsu_sub", {"rate": rate})
    else:
        sub = _text(library, "account.bsu_closed_sub")
    amount = section(state, LedgerSection).bsu.amount
    return AccountView(
        key="bsu",
        title=_text(library, "account.bsu"),
        sub=sub,
        amount=amount,
        amount_text=format_kroner(amount),
    )


def _bsu_withdraw(
    state: BaseModel, library: LibraryVersion, active: bool, set_up: bool
) -> BsuWithdrawView | None:
    if not is_open(bsu_record(state)):
        return None
    payout, clawback = withdrawal(state)
    return BsuWithdrawView(
        payout=payout,
        clawback=clawback,
        payout_text=format_kroner(payout),
        clawback_text=format_kroner(clawback),
        sentence=_text(library, "bsu.withdraw_sentence"),
        locked_reason=_turn_lock(active, set_up),
    )


def _bsu_note(state: BaseModel, library: LibraryVersion) -> str | None:
    """Worked example 14's note, for the open month's latest deposit when it was cut; none
    once the BSU is closed (a withdrawal later the same month)."""
    record = bsu_record(state)
    last = record.last_deposit
    month = section(state, GameCore).current_month
    if not is_open(record) or last is None or last.month != month:
        return None
    if last.accepted >= last.requested:
        return None
    params = {
        "accepted": format_kroner(last.accepted),
        "left": format_kroner(last.requested - last.accepted),
    }
    return _text(library, "bsu.note", params)


class _Kept(dict[str, str]):
    """Fills the placeholders it has and leaves any other as written."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def cost_title(
    state: BaseModel, library: LibraryVersion, cause: str, nickname: str | None
) -> str | None:
    """The title of the event whose choice `cause` (`choice:<seq>`) started a cost, or for
    an open option's choice (kind `option`: the moped's insurance and fuel, #378) the
    option's name; None when there is no such choice or the library lacks the event or
    option. With no `nickname` (an upcoming-cost provider has none, Story 9.4) a
    `{nickname}` is left as written."""
    kind, _, rest = cause.partition(":")
    if kind != CHOICE or not rest.isdigit():
        return None
    seq = int(rest)
    record = next((r for r in section(state, ChoicesSection).records if r.seq == seq), None)
    if record is None:
        return None
    if record.kind == "option":
        item = library.options.get(record.event_id)
        if item is None:
            return None
        title = item.name
    else:
        try:
            title = library.event(record.event_id).title
        except ContentIdMissing:
            return None
    return render(title, _Kept(nickname=nickname) if nickname is not None else _Kept())


def _cost_name(state: BaseModel, library: LibraryVersion, entry: LedgerEntry, nickname: str) -> str:
    """A cost entry's name in the month summary: the mobile, the ticket, or the event."""
    if entry.cause in COST_KINDS:
        return _entry_text(library, entry, "out")
    title = cost_title(state, library, entry.cause, nickname)
    return title if title is not None else _entry_text(library, entry, "out")


def _examples(
    library: LibraryVersion, level: SpendingLevel, month: int, config: ConfigVersion
) -> str:
    age = "adult" if pays_own_bills(month, config) else "young"
    return _text(library, f"examples.{level}_{age}")


def _spending(
    vctx: ViewContext,
    state: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
    turn: str | None,
) -> SpendingView:
    record = spending_record(state)
    month = section(state, GameCore).current_month
    wage = wage_after_tax(vctx.facts)
    levels = []
    for level in SPENDING_LEVELS:
        amount = spending_amount(level, wage, config)
        levels.append(
            SpendingLevelView(
                level=level,
                name=_text(library, f"spending.{level}"),
                amount=amount,
                amount_text=format_kroner(amount),
                examples=_examples(library, level, month, config),
                current=level == record.level,
                chosen=level == record.chosen,
            )
        )
    applies_from = None
    if record.chosen is not None and turn is None:
        start_year = config.figures.start_year.value
        name = format_month(month + 1, open_month=month, start_year=start_year)
        applies_from = APPLIES_FROM.format(month=name)
    return SpendingView(
        levels=levels,
        applies_from=applies_from,
        note=NO_WAGE_NOTE if wage == 0 else None,
        locked_reason=turn,
    )


def _stop_locked_reason(
    cost: EverydayCost, month: int, start_year: int, turn: str | None
) -> str | None:
    if turn is not None:
        return turn
    if stoppable_in(cost, month):
        return None
    name = format_month(first_stop_month(cost), open_month=month, start_year=start_year)
    return BINDING_REASON.format(month=name)


def _everyday_costs(
    vctx: ViewContext,
    state: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
    turn: str | None,
) -> list[EverydayCostView]:
    month = section(state, GameCore).current_month
    start_year = config.figures.start_year.value
    fallback = _text(library, "entry.out_costs")
    return [
        EverydayCostView(
            id=cost.id,
            title=cost_title(state, library, cost.id, vctx.nickname) or fallback,
            amount=cost.amount,
            amount_text=format_kroner(cost.amount),
            stop_locked_reason=_stop_locked_reason(cost, month, start_year, turn),
        )
        for cost in everyday_costs(vctx.facts)
        if running_in(cost, month)
    ]


# --- the life goal (Story 3.6) -------------------------------------------------------------


def _percent_text(share: int) -> str:
    """«42 %», with the engine's percent format."""
    return format_percent(Decimal(share) / 100)


def _goal_rows(
    shown: GoalProgress, state: BaseModel, library: LibraryVersion, month_49: str
) -> list[GoalRowView]:
    def row(key: str, amount: int, params: dict[str, str] | None = None) -> GoalRowView:
        return GoalRowView(
            label=_text(library, key, params), amount=amount, amount_text=format_kroner(amount)
        )

    if shown.goal == SAVE_BIG:
        return [row("goal.saved", shown.measure), row("goal.target", shown.target)]
    if shown.goal == DEBT_FREE:
        measure = (
            row("goal.available", shown.measure)
            if lowest_from_49(state) is None
            else row("goal.lowest", shown.measure, {"month": month_49})
        )
        return [measure, row("goal.target", shown.target), row("goal.debt", shown.debt)]
    if shown.bought:
        return [row("goal.available", shown.measure)]
    return [row("goal.available", shown.measure), row("goal.target", shown.target)]


def _life_goal(
    vctx: ViewContext,
    before: BaseModel,
    after: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
) -> LifeGoalCardView | None:
    """The card from `goals.progress` on the state after the planned payments, marked
    with the figure before them when the plan changes available money or net savings
    (`after` is the view's after-the-plan copy, Story 6.2); null with no goal."""
    shown = progress(after, vctx.facts, config)
    if shown is None:
        return None
    month = section(before, GameCore).current_month
    month_49 = format_month(
        BUFFER_FROM_MONTH, open_month=month, start_year=config.figures.start_year.value
    )
    name = render(
        library.text("start", f"goal_name.{shown.goal}").text, {"nickname": vctx.nickname}
    )
    note = None
    if shown.goal == DEBT_FREE:
        note = _text(library, "goal.buffer_rule", {"month": month_49})
    elif shown.bought:
        note = _text(library, "goal.bought")
    after_plan = before_plan = None
    changed = available_money(after) != available_money(before) or net_savings(
        after
    ) != net_savings(before)
    earlier = progress(before, vctx.facts, config)
    if changed and earlier is not None:
        after_plan = _text(library, "goal.after_plan")
        before_plan = _text(
            library, "goal.before_plan", {"percent": _percent_text(earlier.percent)}
        )
    return LifeGoalCardView(
        goal=shown.goal,
        heading=_text(library, "goal.heading", {"goal": name}),
        percent=shown.percent,
        percent_text=_percent_text(shown.percent),
        rows=_goal_rows(shown, after, library, month_49),
        note=note,
        after_plan=after_plan,
        before_plan=before_plan,
    )


def build_bank(vctx: ViewContext) -> BankPart | None:
    """Null with no playthrough; every direction locked during the setup steps and once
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
    bsu = _bsu_account(state, library, config)
    if bsu is not None:
        accounts.append(bsu)
    directions = [_direction(state, source, active, set_up) for source in TARGETS]
    directions.append(_bsu_direction(state, library, config, active, set_up))
    # Every after-the-plan figure is worked out on one state (spine AD-4): the view's copy
    # with the open month's plan applied (Story 6.2, `pipeline.apply_plan`). A life that is
    # over, or in its setup steps, has no copy, so it shows none paid.
    after = vctx.after_plan if active and vctx.after_plan is not None else state
    unexpected = _unexpected_name(state, library)
    return BankPart(
        accounts=accounts,
        life_goal=_life_goal(vctx, state, after, library, config),
        entries=[
            _entry_view(library, entry, entry_id(book.month, index), unexpected)
            for index, entry in reversed(list(enumerate(book.entries)))
        ],
        entries_empty=_text(library, "entries_empty"),
        directions=directions,
        bsu_withdraw=_bsu_withdraw(state, library, active, set_up),
        bsu_note=_bsu_note(state, library),
        spending=_spending(vctx, state, library, config, _next_month_lock(state, active, set_up)),
        everyday_costs=_everyday_costs(
            vctx, state, library, config, _next_month_lock(state, active, set_up)
        ),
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


def build_spending_chip(vctx: ViewContext) -> HubChipView | None:
    """«−6 339 kr brukt» in a month the spending step spent above 0 (Story 6.3); else
    None."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    spent = spent_this_month(state)
    if spent is None:
        return None
    word = _text(library, "chip.spending")
    return HubChipView(
        kind="spending",
        amount=-spent.amount,
        text=f"{format_signed_kroner(-spent.amount)} {word}",
        sheet=None,
    )


def build_deduction_row(vctx: ViewContext) -> YearMoneyRow | None:
    """The year end's expected BSU deduction (rule 9, worked example 6): for an open BSU
    only, the amount `expected_deduction` gives, which is what the December step pays
    when the player continues with no money action between."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    record = bsu_record(state)
    if not is_open(record):
        return None
    figures = config.figures
    amount = format_kroner(expected_deduction(state, vctx.facts, config))
    tax = tax_fact(vctx.facts)
    full = full_deduction(state, config)
    month = section(state, GameCore).current_month
    if tax <= 0:
        text = _text(
            library,
            "deduction.no_tax",
            {
                "amount": amount,
                "bsu_rate": format_percent(figures.bsu_interest_rate.value),
                "savings_rate": format_percent(figures.savings_interest_rate.value),
            },
        )
    elif deposited_this_year(record, month) == 0:
        text = _text(library, "deduction.no_deposits", {"amount": amount})
    elif full == 0:
        text = _text(library, "deduction.rounded", {"amount": amount})
    elif full > tax:
        text = _text(library, "deduction.limited", {"amount": amount, "tax": format_kroner(tax)})
    else:
        text = _text(library, "deduction.amount", {"amount": amount})
    return YearMoneyRow(id=DEDUCTION_ROW_ID, text=text)


# --- «Hva gikk pengene til?» (Story 3.3) ---------------------------------------------------


def build_spending_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """The month's spending, with the level's example purchases; none when it spent 0."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    spent = spent_this_month(state)
    if spent is None:
        return None
    return MonthSummaryRow(
        id=SPENDING_ROW_ID,
        title=_text(library, "entry.out_spending"),
        amount=-spent.amount,
        amount_text=format_kroner(-spent.amount),
        meta=_examples(library, spent.level, spent.month, config),
    )


def build_costs_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """The open month's costs, with their names; none when nothing was charged. A cost the
    card paid is named with «på kortet» and left out of the amount, which is what the
    accounts paid (Story 7.2)."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    entries = [
        entry
        for entry in section(state, LedgerSection).entries
        if (entry.flow_class, entry.part) == ("out", "costs") and entry.amount > 0
    ]
    if not entries:
        return None
    total = sum(entry.amount for entry in entries if entry.source != "card")
    on_card = _text(library, "summary.on_card")
    names = [
        _cost_name(state, library, entry, vctx.nickname)
        + (f" {on_card}" if entry.source == "card" else "")
        for entry in entries
    ]
    return MonthSummaryRow(
        id=COSTS_ROW_ID,
        title=_text(library, "entry.out_costs"),
        amount=-total,
        amount_text=format_kroner(-total),
        meta=", ".join(names),
    )


def build_unexpected_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """The open month's unexpected expense (FR-24, Story 3.5): its name and amount, with
    the summary's line; none in a month with no expense charged."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    record = charged_this_month(state)
    if record is None:
        return None
    name = _unexpected_name(state, library) or _text(library, "entry.out_unexpected")
    return MonthSummaryRow(
        id=UNEXPECTED_ROW_ID,
        title=name,
        amount=-record.amount,
        amount_text=format_kroner(-record.amount),
        meta=_text(library, "summary.unexpected"),
    )


def build_cover_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """The open month's automatic transfers from savings (FR-45, Story 3.4), summed in
    one row like the costs: a move, so its amount is unsigned and its key `move`; none
    when savings covered nothing."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    total = sum(entry.amount for entry in section(state, LedgerSection).entries if _is_cover(entry))
    if total <= 0:
        return None
    return MonthSummaryRow(
        id=COVER_ROW_ID,
        title=_text(library, "entry.savings_cover"),
        amount=total,
        amount_text=format_kroner(total),
        meta=_text(library, "summary.cover"),
        key="move",
    )


def build_bills_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """The bills line, in the month the player turns `own_bills_age` only. It names the
    ticket only when the month's ledger charged it: a moped owner pays the mobile alone
    (`own_bills_due`). The month's ledger picks the line, not `owns_moped`, so it matches
    what the step charged even when the moped is bought or sold after it; T-980 therefore
    never says the player owns a moped now (C1, #529)."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    if not first_bills_month(section(state, GameCore).current_month, config):
        return None
    entries = section(state, LedgerSection).entries
    ticket = any(entry.cause == TRANSPORT_CAUSE for entry in entries)
    return MonthSummaryRow(
        id=BILLS_ROW_ID,
        title=_text(library, "summary.bills" if ticket else "summary.bills_moped"),
        amount=None,
        amount_text=None,
        meta=None,
    )
