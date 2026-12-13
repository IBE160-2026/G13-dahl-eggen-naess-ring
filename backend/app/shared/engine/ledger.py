"""The one ledger (AD-9): the only writer of balances, month totals and choice money. Pure.

The kernel section `ledger` holds the current account and savings, each a `Balance`
with its per-cause parts, the open month with its running totals by flow class and
part, and each choice's money total. Every call carries a cause and a (flow class,
part) from `FLOW_PARTS`:

- `receive` puts money into the current account under its cause.
- `pay` takes money out of the current account by a row of AD-9's FR-45 table (`PayRow`):
  `current` (spending) never takes it below 0, never draws on savings and raises above
  it; `choice` (event options, the gift's purchase; Story 3.4) is covered from savings
  first and raises when the current account and savings together can't cover it;
  `always` (costs, Story 3.3; unexpected expenses, Story 3.5) is covered from savings as
  far as they reach and then charged even below 0. The cover (Story 3.4) is one
  `transfer` from savings to the current account with its parts carried,
  `internal/transfer` under `system:savings_cover`, booked right before the payment's own
  entry; it fills a
  negative current account's deficit too, so after a covered payment the current account
  is below 0 only when savings are 0, which `pay` checks. The BSU never pays. The card
  comes in front of these rows for a card-payable item (Story 7.2, below).
- `transfer` moves money between the player's own accounts.
- `add_interest` adds interest earned to an account (Story 3.1).
- `withdraw_all` empties an account into the current account (Story 3.2's BSU): the
  clawback leaves first as `out/bsu_deduction`, then the rest moves with its parts.
- Story 7.1 adds the card, a debt balance (`Debt`): its amount is what is owed, with cause
  parts like any balance. `charge_interest` books `interest/charged` that raises it, split
  over its parts (FR-36, worked example 27c), and `pay(row="card")` is FR-45's row «Card
  bill» and «Extra card payment»: covered from savings first, never below 0, taken off the
  current account and the card as `internal/transfer` (`current → card`).
- Story 7.2 makes the card a payment source (FR-45's card rows): a caller passes `card`
  (`card_use(facts)`, from `credit`'s facts `card_use_on` and `card_limit`) to `pay` only
  for a card-payable item. Rows `choice` and `always` then put the whole amount on the card
  when it fits under the room left (`card_room`: the limit less what the card owes, worked
  out live, so a second payment in the same step sees the first), else pay the row as
  before with the entry marked `card_declined`; a purchase is never split. Row `current`
  (spending, rule 16) puts what fits on the card and the rest on the current account. A
  card purchase raises the card under the payment's cause, with its own flow class and
  part (`out` counts when the purchase is made), entry `card → outside`.
  `missing_for_choice` and `missing_in_order` answer with the card the same way.
  #541 (the group's decision 2026-12-13) adds one split: row `choice` with `card` and
  `accounts_first` (the kroner family gave for the event, passed by `life` for the open
  event's own options only) pays that much from the accounts first, as far as they hold
  it, and only the rest goes on the card as above, so family's money pays the repair and
  the player doesn't owe the card for it too. `missing_for_choice` takes the same argument.
- Story 7.4 adds the family loan, a second debt balance (rule 4, FR-27, FR-45): `lend`
  pays a loan out (the current account and the debt rise by the same amount,
  `internal/transfer`, entry `family_loan → current`: borrowed money is never `in` or
  `out`), and `pay(row="family_loan")` is FR-45's row «Family-loan instalment» and its
  early payoff, paid like the card's row: covered from savings first, never below 0,
  refused above what the accounts hold or what the loan owes, entry `current →
  family_loan`, under `system:family`.
- Story 7.3 adds the consumer loan, a third debt balance (rule 4, FR-25, FR-45): `lend`
  pays it out (entry `consumer_loan → current`), `charge_interest` raises it, and two rows
  pay it down: `consumer_loan_instalment` (FR-45 «Consumer-loan instalment», always
  charged: covered from savings as far as they reach, then charged even below 0, as
  `always`) and `consumer_loan` (its early payoff: covered from savings, never below 0,
  refused above what the accounts hold, as the family loan's row). Both are
  `internal/transfer`, entry `current → consumer_loan`.
- Story 7.8 adds the payment plan, a fourth debt balance (rule 15, FR-32b): `move_debt`
  moves the whole card balance into it with the card's cause parts (`internal/transfer`,
  entry `card → payment_plan`: no money leaves or enters the accounts), `charge_interest`
  raises it, and two rows pay it down as the consumer loan's do: `payment_plan_instalment`
  (always charged, as `consumer_loan_instalment`) and `payment_plan` (its early payoff, as
  `consumer_loan`), entry `current → payment_plan`.

`pay` and `transfer` reduce the source's parts in proportion, rounded by largest
remainder with ties to the earliest cause. `transfer` adds the amount to the target
under its own cause, or, with `carry_parts=True` (a money action, Story 3.1), adds the
parts it took from the source to the target cause by cause, so savings still trace back
to the choice that put the money there (FR-39); the default keeps the pengegave's
relabel to its choice. `add_interest` splits the interest over the account's parts in
proportion by largest remainder (AD-9), so each cause's part grows with it, and its
entry keeps those shares (Story 9.1), so «Hvorfor?» names them without re-deriving them.

Cause keys are `"system:<name>"` and `"choice:<seq>"`, ordered by `cause_order` (system
causes by name, then choices by sequence number), never by dict order, because JSONB
reorders keys. A balance's parts always sum to `max(amount, 0)` (Story 3.3): a negative
balance has no parts. Money added to a negative balance (`receive`, `transfer`, with or
without `carry_parts`) first fills the deficit, and only the rest is added as parts (the
incoming shares split by largest remainder), so FR-45's «paid first by the next income»
holds and no cause holds a part of a debt. A system cause
names one of the rules in `SYSTEM_CAUSES`; a story that adds a rule moving money adds
its name there, so the cause-link check (`causes.py`) knows it (F10, FR-36).

Each call also appends one entry `{flow_class, part, amount, source, target, cause}` to
the open month's `entries` (Story 3.1), which `open_month` empties: the bank lists them,
so a later story's costs show there with no change to the `money` slice. An entry split
over a balance's parts (interest) also keeps its `shares` by cause, the 0 kr shares left
out; any other entry, and one booked before Story 9.1, has none. `entry_id` names an
entry by the open month and its place in the list, for the bank's rows and «Hvorfor?».
A choice's money total is `in − out + earned − charged` of the calls it caused (AD-9),
keyed by (flow class, part); interest counts each choice's share of it. Story 4.5 also keeps
each choice's share of `interest/charged` on its own (`choice_interest`), for FR-39's debt
line on the ending.

The month loop calls `close_month(M)` as the last step of closing month M (AD-4, #116):
it appends M's totals to `closed`, a per-month list that is never rewritten, before
`open_month(M + 1)` starts the next month's empty totals.

`year_totals` (Story 4.1) is the one place that sums a year's months, and `year_months`
(Story 4.2) the one place that reads them one by one: the year end and `/aaret` read a
calendar year's totals from them, never adding or picking months their own way.
`interest_earned_so_far` (Story 5.2) sums the interest earned over every month for the
phone's savings-interest message. `interest_charged_this_month` (Story 3.3) says whether
the open month booked any `interest/charged` (rule 12's debt-interest row).
`money_for_choices` and `missing_for_choice` (Story 3.4, #123) are the one place that
says what a choice can use (the current account plus savings, never counted below 0) and
what it lacks: an option's lock and «Mangler … kr» and the refusal both read them.

An amount of 0 makes no call (the caller skips it), so `largest_remainder` never
divides by zero. Paying (row `current`) or moving more than the source holds is a bug,
not a refusal: it raises `LedgerError`. Only `pay(row="always")` may go below 0, and
only once savings are empty.
"""

from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import Literal, NamedTuple, get_args

from pydantic import BaseModel, ConfigDict

from app.shared.engine.results import reset_results
from app.shared.engine.state import section, with_section

FlowClass = Literal["in", "out", "tax", "interest", "internal"]
# Story 3.2 adds the BSU: it holds deposits and its interest, never pays for anything.
Account = Literal["current", "savings", "bsu"]
# Story 7.1: the balances the player owes. The card is the first; the loans and the
# payment plan join with their stories. Its own type, so `Account` (the bank's rows and
# the transfer's directions) doesn't change.
# Story 7.4 adds the family loan, Story 7.3 the consumer loan, Story 7.8 the payment plan.
Debt = Literal["card", "family_loan", "consumer_loan", "payment_plan"]
# What a ledger entry's money left or reached.
EntryAccount = Account | Debt

# Every flow class and its parts (AD-9, #116). The calling step picks one pair.
FLOW_PARTS: Mapping[FlowClass, frozenset[str]] = MappingProxyType(
    {
        "in": frozenset({"wage", "bsu_deduction", "other"}),
        "out": frozenset(
            {"spending", "costs", "unexpected", "activities", "purchases", "bsu_deduction"}
        ),
        "tax": frozenset({"tax"}),
        "interest": frozenset({"earned", "charged"}),
        "internal": frozenset({"transfer"}),
    }
)
# The (flow class, part) pairs that count toward a choice's money total, with their sign:
# `in − out + earned − charged` (AD-9: never internal or tax).
_CHOICE_SIGN: Mapping[tuple[str, str], int] = MappingProxyType(
    {
        **{("in", part): 1 for part in FLOW_PARTS["in"]},
        **{("out", part): -1 for part in FLOW_PARTS["out"]},
        ("interest", "earned"): 1,
        ("interest", "charged"): -1,
    }
)

SYSTEM = "system"
CHOICE = "choice"
# Every rule that moves money without a choice, by name (AD-9, F10). Story 2.3: the
# pengegave. Story 3.1: the player's transfers between their accounts (a money action is
# never a choice) and savings interest. Story 3.2: the BSU's deposit, withdrawal, interest
# and December deduction (rule 9). Story 3.3: the mobile and the transport ticket from 18
# (rule 14) and the month's spending (rule 16). Story 3.4: the automatic transfer from
# savings that covers a payment (FR-45). Story 3.5: the year's unexpected expense (FR-24),
# charged by row `always`. Story 6.3: the month's wage at the income step (rule 10; the
# PRD addendum keeps wages a system cause, never a choice). Story 6.5: the month's tax
# (rule 3), the increase in the year's tax, charged by row `always` as flow class `tax`.
# Later stories add theirs.
SYSTEM_CAUSES: frozenset[str] = frozenset(
    {
        "pengegave",
        "transfer",
        "savings_interest",
        "bsu_deposit",
        "bsu_withdrawal",
        "bsu_interest",
        "bsu_deduction",
        "mobile",
        "transport",
        "spending",
        "savings_cover",
        "unexpected_expense",
        "wage",
        "tax",
        # Story 6.7: a one-off shift's pay, paid with the wage the month after it.
        "one_off_shift",
        # Story 7.1: the card's interest, the bill the debt step pays, and an extra
        # payment (rule 5).
        "card_interest",
        "card_bill",
        "card_payment",
        # Story 7.4: family's money that no choice record names: a family-loan instalment,
        # paying the family loan off early, and help asked for from the card warning (rule
        # 4, FR-27, FR-45).
        "family",
        # Story 7.3: the consumer loan's monthly interest, and its instalments and early
        # payoff (rule 4, FR-25, FR-45). Its payout is the choice that took it.
        "consumer_loan_interest",
        "consumer_loan",
        # Story 7.8: the payment plan's monthly interest, and the move of the card balance
        # into it, its instalments and its early payoff (rule 15, FR-32b, FR-45).
        "payment_plan_interest",
        "payment_plan",
        # Story 8.5: the fuel for each month the player borrows the parents' car (FR-30),
        # charged by row `always`, on the card first while card use is on. Borrowing is no
        # choice record (it needs no item), so the fuel books under its own rule.
        "car_fuel",
    }
)

# A row of AD-9's FR-45 payment order. `current` (spending, Story 3.3) takes money only
# from the current account and never below 0. `choice` (event options and the gift's
# purchase, Story 3.4) is covered from savings, then paid, and raises when the current
# account and savings together can't cover it. `always` (fixed and everyday costs, Story
# 3.3; unexpected expenses, Story 3.5) is covered from savings as far as they reach, then
# charged even below 0.
# `card` (Story 7.1, the card bill and an extra card payment) is covered from savings like
# `choice` and raises when they can't cover it, or when it is more than the card owes; it
# moves the money onto the card, `internal/transfer`, so the current account never goes
# below 0.
# `family_loan` (Story 7.4, a family-loan instalment and its early payoff) is paid the same
# way onto the family loan.
# `consumer_loan` (Story 7.3, the consumer loan's early payoff) is paid the same way onto the
# consumer loan; `consumer_loan_instalment` (its monthly instalment) is always charged, as
# `always`: covered from savings as far as they reach, then charged even below 0.
# `payment_plan` and `payment_plan_instalment` (Story 7.8) pay the payment plan the same two
# ways.
PayRow = Literal[
    "current",
    "choice",
    "always",
    "card",
    "family_loan",
    "consumer_loan",
    "consumer_loan_instalment",
    "payment_plan",
    "payment_plan_instalment",
]
_PAY_ROWS: frozenset[str] = frozenset(get_args(PayRow))
# The rows savings cover (Story 3.4).
_COVERED_ROWS: frozenset[str] = frozenset(
    {
        "choice",
        "always",
        "card",
        "family_loan",
        "consumer_loan",
        "consumer_loan_instalment",
        "payment_plan",
        "payment_plan_instalment",
    }
)
# The rows charged even below 0 once savings are used up (Stories 3.3, 7.3 and 7.8).
_CHARGED_ROWS: frozenset[str] = frozenset(
    {"always", "consumer_loan_instalment", "payment_plan_instalment"}
)
# The rows that pay a debt down, by the debt they pay (Stories 7.1, 7.4, 7.3 and 7.8).
_DEBT_ROWS: Mapping[str, Debt] = MappingProxyType(
    {
        "card": "card",
        "family_loan": "family_loan",
        "consumer_loan": "consumer_loan",
        "consumer_loan_instalment": "consumer_loan",
        "payment_plan": "payment_plan",
        "payment_plan_instalment": "payment_plan",
    }
)
SAVINGS_COVER = "savings_cover"


class LedgerError(Exception):
    """A ledger call that can't happen in a correct engine (an overdraw, a bad flow)."""


class CardUse(NamedTuple):
    """The card as a payment source (Story 7.2): card use is on, with this limit in kroner.
    Built from `credit`'s facts by `card_use`; a caller passes it to `pay` for a
    card-payable item only."""

    limit: int


def card_use(facts: Mapping[str, object]) -> CardUse | None:
    """The card as a payment source from the facts `card_use_on` and `card_limit`; None
    while card use is off, with no card, or before `credit` provides the facts."""
    limit = facts.get("card_limit")
    if facts.get("card_use_on") is not True or not isinstance(limit, int) or limit <= 0:
        return None
    return CardUse(limit=limit)


class Balance(BaseModel):
    """One account: its amount and the part of it each cause holds."""

    model_config = ConfigDict(frozen=True)

    amount: int = 0
    parts: dict[str, int] = {}


class LedgerEntry(BaseModel):
    """One ledger call of the open month (Story 3.1): what moved, from where to where,
    and why. `source` is None for money from outside, `target` None for money leaving."""

    model_config = ConfigDict(frozen=True)

    flow_class: FlowClass
    part: str
    amount: int
    source: EntryAccount | None
    target: EntryAccount | None
    cause: str
    # The cause shares of an amount split over a balance's parts (interest, Story 9.1),
    # in cause order, 0 kr shares left out; they sum to `amount`. Empty for any other
    # entry, and for one booked before the shares were kept.
    shares: dict[str, int] = {}
    # Story 7.2: a card-payable payment made while card use was on that didn't fit under
    # the card's room, so the accounts paid it whole (FR-26: «the card was declined»).
    card_declined: bool = False


def entry_id(month: int, index: int) -> str:
    """The id of the open month's entry at `index` (oldest first): `"<month>-<n>"`, with
    `n` counting from 1, stable for as long as the month is open (Story 9.1)."""
    return f"{month}-{index + 1}"


class ClosedMonth(BaseModel):
    """A closed month's totals by flow class and part (AD-9's per-month list)."""

    model_config = ConfigDict(frozen=True)

    month: int
    totals: dict[str, dict[str, int]] = {}


class LedgerSection(BaseModel):
    """The kernel section `ledger`."""

    model_config = ConfigDict(frozen=True)

    current: Balance = Balance()
    savings: Balance = Balance()
    # The BSU (Story 3.2); a document from before it has none, so it starts at 0.
    bsu: Balance = Balance()
    # The card balance owed (Story 7.1), 0 or more; a document from before it has none.
    card: Balance = Balance()
    # What is left of the family loan (Story 7.4), 0 or more; a document from before it
    # has none.
    family_loan: Balance = Balance()
    # What is left of the consumer loan (Story 7.3), 0 or more; a document from before it
    # has none.
    consumer_loan: Balance = Balance()
    # What is left of the payment plan (Story 7.8), 0 or more; a document from before it
    # has none.
    payment_plan: Balance = Balance()
    # The open month; 0 before the start opens month 1.
    month: int = 0
    # The open month's running totals: flow class → part → kroner.
    totals: dict[str, dict[str, int]] = {}
    # Each choice's money total, `in − out + earned − charged` of the calls it caused,
    # by cause key.
    choice_money: dict[str, int] = {}
    # Each choice's share of `interest/charged` (Story 4.5), in kroner, by cause key: the
    # interest a card or loan choice cost (FR-39's debt line). Empty until Epic 7 charges
    # interest; a document from before it starts empty.
    choice_interest: dict[str, int] = {}
    # The open month's ledger calls, oldest first (Story 3.1); a document from before it
    # starts the list empty.
    entries: list[LedgerEntry] = []
    # Every closed month's totals, oldest first (Story 2.6); a document from before it
    # starts the list empty.
    closed: list[ClosedMonth] = []


# --- causes -----------------------------------------------------------------------------


def system_cause(name: str) -> str:
    """The cause key of rule `name`; the cause-link check wants it in `SYSTEM_CAUSES`."""
    return f"{SYSTEM}:{name}"


def choice_cause(seq: int) -> str:
    return f"{CHOICE}:{seq}"


def cause_order(cause: str) -> tuple[int, str, int]:
    """The sort key for causes: system causes by name first, then choices by sequence."""
    kind, _, rest = cause.partition(":")
    if kind == SYSTEM and rest:
        return (0, rest, 0)
    if kind == CHOICE and rest.isdigit():
        return (1, "", int(rest))
    raise LedgerError(f"{cause!r} isn't a cause key (system:<name> or choice:<seq>)")


def largest_remainder(total: int, weights: Mapping[str, int]) -> dict[str, int]:
    """`total` split over the causes in proportion to their weights, in cause order.

    Each share is rounded down, and the kroner left over go one each to the largest
    remainders, ties to the earliest cause. The shares always sum to `total`.
    """
    whole = sum(weights.values())
    if whole <= 0 or any(weight < 0 for weight in weights.values()):
        raise LedgerError("largest remainder needs non-negative weights with a positive sum")
    causes = sorted(weights, key=cause_order)
    shares = {cause: total * weights[cause] // whole for cause in causes}
    remainders = {cause: total * weights[cause] % whole for cause in causes}
    left = total - sum(shares.values())
    # Stable sort: equal remainders keep cause order, so the earliest cause wins a tie.
    for cause in sorted(causes, key=lambda c: -remainders[c])[:left]:
        shares[cause] += 1
    return shares


# --- balances -----------------------------------------------------------------------------


def _sorted_parts(parts: Mapping[str, int]) -> dict[str, int]:
    return {cause: parts[cause] for cause in sorted(parts, key=cause_order) if parts[cause]}


def _deficit_filled(balance: Balance, amount: int) -> int:
    """What is left of `amount` added to `balance` once its deficit (a negative amount)
    is filled: the kroner that become parts (Story 3.3)."""
    return amount - min(amount, max(-balance.amount, 0))


def _added(balance: Balance, amount: int, cause: str) -> Balance:
    """`amount` added under `cause`; on a negative balance only what is left once the
    deficit is filled becomes `cause`'s part."""
    cause_order(cause)
    parts = dict(balance.parts)
    rest = _deficit_filled(balance, amount)
    if rest:
        parts[cause] = parts.get(cause, 0) + rest
    return Balance(amount=balance.amount + amount, parts=_sorted_parts(parts))


def _shares(balance: Balance, amount: int) -> dict[str, int]:
    """`amount` split over the balance's parts in proportion (largest remainder)."""
    if sum(balance.parts.values()) != max(balance.amount, 0):
        raise LedgerError("a balance's parts don't sum to its amount")
    return largest_remainder(amount, balance.parts)


def _taken(balance: Balance, amount: int) -> tuple[Balance, dict[str, int]]:
    """The balance after `amount` is taken from every part in proportion, and the parts
    taken."""
    if amount > balance.amount:
        raise LedgerError(f"can't take {amount} from a balance of {balance.amount}")
    taken = _shares(balance, amount)
    parts = {cause: value - taken[cause] for cause, value in balance.parts.items()}
    return Balance(amount=balance.amount - amount, parts=_sorted_parts(parts)), taken


def _reduced(balance: Balance, amount: int) -> Balance:
    return _taken(balance, amount)[0]


def _added_parts(balance: Balance, shares: Mapping[str, int]) -> Balance:
    """The shares added cause by cause; on a negative balance the deficit is filled first,
    and only the rest is added, split over the shares by largest remainder (Story 3.3)."""
    for cause in shares:
        cause_order(cause)
    total = sum(shares.values())
    rest = _deficit_filled(balance, total)
    added = shares if rest == total else largest_remainder(rest, shares) if rest else {}
    parts = dict(balance.parts)
    for cause, share in added.items():
        parts[cause] = parts.get(cause, 0) + share
    return Balance(amount=balance.amount + total, parts=_sorted_parts(parts))


def _charged(balance: Balance, amount: int) -> Balance:
    """The balance after `amount` is charged even below 0 (row `always`, Story 3.3): the
    positive parts it has are taken in proportion, and the rest takes the balance below
    0, which then has no parts."""
    covered = min(amount, max(balance.amount, 0))
    parts = dict(balance.parts)
    if covered:
        taken = _shares(balance, covered)
        parts = {cause: value - taken[cause] for cause, value in parts.items()}
    return Balance(amount=balance.amount - amount, parts=_sorted_parts(parts))


def _checked(amount: int, flow_class: FlowClass, part: str) -> None:
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        raise LedgerError(f"a ledger amount is a positive whole number of kroner, not {amount!r}")
    if part not in FLOW_PARTS.get(flow_class, frozenset()):
        raise LedgerError(f"{flow_class}/{part} isn't a flow class and part")


def _booked(
    ledger: LedgerSection,
    amount: int,
    cause: str,
    flow_class: FlowClass,
    part: str,
    *,
    source: EntryAccount | None,
    target: EntryAccount | None,
    shares: Mapping[str, int] | None = None,
) -> LedgerSection:
    """The month totals, the choice money and the entries after one call. `shares` are
    the cause shares of an amount split over a balance's parts (interest); else the
    whole amount is `cause`'s."""
    totals = {name: dict(parts) for name, parts in ledger.totals.items()}
    row = totals.setdefault(flow_class, {})
    row[part] = row.get(part, 0) + amount
    choice_money = dict(ledger.choice_money)
    choice_interest = dict(ledger.choice_interest)
    sign = _CHOICE_SIGN.get((flow_class, part))
    charged = (flow_class, part) == ("interest", "charged")
    for share_cause, share in (shares if shares is not None else {cause: amount}).items():
        if sign is not None and share and share_cause.startswith(f"{CHOICE}:"):
            choice_money[share_cause] = choice_money.get(share_cause, 0) + sign * share
            if charged:
                choice_interest[share_cause] = choice_interest.get(share_cause, 0) + share
    ordered = {key: choice_money[key] for key in sorted(choice_money, key=cause_order)}
    interest = {key: choice_interest[key] for key in sorted(choice_interest, key=cause_order)}
    entry = LedgerEntry(
        flow_class=flow_class,
        part=part,
        amount=amount,
        source=source,
        target=target,
        cause=cause,
        shares=_sorted_parts(shares) if shares is not None else {},
    )
    return ledger.model_copy(
        update={
            "totals": totals,
            "choice_money": ordered,
            "choice_interest": interest,
            "entries": [*ledger.entries, entry],
        }
    )


def _ledger(state: BaseModel) -> LedgerSection:
    ledger = section(state, LedgerSection)
    if ledger.month < 1:
        raise LedgerError("no month is open; the start opens month 1 first")
    return ledger


# --- the ledger functions --------------------------------------------------------------------


def open_month[S: BaseModel](state: S, month: int) -> S:
    """Opens `month`: empty running totals and entries, and an empty result list."""
    ledger = section(state, LedgerSection).model_copy(
        update={"month": month, "totals": {}, "entries": []}
    )
    return reset_results(with_section(state, ledger), month)


def close_month[S: BaseModel](state: S, month: int) -> S:
    """Closes `month`, the open month: its totals join `closed`. The next `open_month`
    empties the running totals."""
    ledger = _ledger(state)
    if ledger.month != month:
        raise LedgerError(f"month {month} isn't the open month ({ledger.month})")
    if any(closed.month == month for closed in ledger.closed):
        raise LedgerError(f"month {month} is already closed")
    closed = ClosedMonth(month=month, totals=ledger.totals)
    return with_section(state, ledger.model_copy(update={"closed": [*ledger.closed, closed]}))


def receive[S: BaseModel](
    state: S, amount: int, *, cause: str, flow_class: FlowClass, part: str
) -> S:
    """Money into the current account under `cause`."""
    _checked(amount, flow_class, part)
    ledger = _ledger(state)
    ledger = ledger.model_copy(update={"current": _added(ledger.current, amount, cause)})
    booked = _booked(ledger, amount, cause, flow_class, part, source=None, target="current")
    return with_section(state, booked)


def card_room(state: BaseModel, card: CardUse | None) -> int:
    """What the card can still take now (Story 7.2): its limit less what it owes, never
    below 0 (interest can take the balance above the limit, rule 5); 0 without `card`."""
    if card is None:
        return 0
    return max(card.limit - section(state, LedgerSection).card.amount, 0)


def _on_card[S: BaseModel](
    state: S, amount: int, cause: str, flow_class: FlowClass, part: str
) -> S:
    """`amount` bought on the card under `cause`: the card owes it, and the purchase leaves
    to the outside now (its flow class and part, AD-9: a card purchase counts when made)."""
    ledger = _ledger(state)
    ledger = ledger.model_copy(update={"card": _added(ledger.card, amount, cause)})
    booked = _booked(ledger, amount, cause, flow_class, part, source="card", target=None)
    return with_section(state, booked)


def pay[S: BaseModel](
    state: S,
    amount: int,
    *,
    cause: str,
    flow_class: FlowClass,
    part: str,
    row: PayRow = "current",
    card: CardUse | None = None,
    accounts_first: int = 0,
) -> S:
    """Money out of the current account, paid by `cause`, by FR-45's `row`.

    `current` raises above the current account and never touches savings. `choice` and
    `always` are first covered from savings (Story 3.4): when `amount` is more than the
    current account, `min(savings, amount − current)` moves to the current account as an
    automatic transfer (`_covered`), which also fills a negative current account's
    deficit. Then `choice` pays, raising (before anything moves) when the current account
    and savings together can't cover it, and `always` is charged even below 0 (Story
    3.3). A covered row that leaves the current account below 0 while savings hold money
    is a bug, so every payment checks it.

    `card` (Story 7.1) pays the card: only as `internal/transfer`, never more than it owes,
    covered and refused like `choice`, and the card is reduced by the same amount, its
    parts in proportion.

    `card` (Story 7.2), given for a card-payable item while card use is on: `choice` and
    `always` go whole on the card when `amount` fits under `card_room`, else they pay their
    row with the entry marked `card_declined`; `current` puts what fits on the card and
    the rest on the current account, never marked.

    `accounts_first` (#541), only for `choice` with `card`: the lower of it, `amount` and
    what the accounts hold is paid by `choice` from the accounts first (its own entry), and
    only the rest is paid with `card` as above. 0 (the default) changes nothing.

    `family_loan`, `consumer_loan` and `payment_plan` (Stories 7.4, 7.3 and 7.8) pay their
    loan as `card` pays the card; `consumer_loan_instalment` and `payment_plan_instalment`
    (Stories 7.3 and 7.8) pay theirs as `always` pays: never more than it owes, but charged
    even below 0, never refused."""
    _checked(amount, flow_class, part)
    cause_order(cause)
    if row not in _PAY_ROWS:
        raise LedgerError(f"{row!r} isn't a payment row")
    debt = _DEBT_ROWS.get(row)
    declined = False
    if card is not None:
        if debt is not None:
            raise LedgerError("the card can't pay a debt")
        first = _accounts_first(state, amount, accounts_first)
        if first:
            if row != "choice":
                raise LedgerError("only a choice pays from the accounts before the card")
            state = pay(state, first, cause=cause, flow_class=flow_class, part=part, row=row)
            amount -= first
            if not amount:
                return state
        room = card_room(state, card)
        if row == "current":
            on_card = min(amount, room)
            if on_card:
                state = _on_card(state, on_card, cause, flow_class, part)
            amount -= on_card
            if not amount:
                return state
        elif amount <= room:
            return _on_card(state, amount, cause, flow_class, part)
        else:
            declined = True
    if debt is not None:
        if (flow_class, part) != ("internal", "transfer"):
            raise LedgerError(f"a payment on the {debt} is internal/transfer")
        owed = getattr(_ledger(state), debt).amount
        if amount > owed:
            raise LedgerError(f"can't pay {amount} on a {debt} that owes {owed}")
    refused = row == "choice" or (debt is not None and row not in _CHARGED_ROWS)
    if refused and missing_for_choice(state, amount):
        raise LedgerError(
            f"can't pay {amount} from {money_for_choices(state)} on the current account and savings"
        )
    if row in _COVERED_ROWS:
        state = _covered(state, amount)
    ledger = _ledger(state)
    current = (
        _charged(ledger.current, amount)
        if row in _CHARGED_ROWS
        else _reduced(ledger.current, amount)
    )
    update: dict[str, Balance] = {"current": current}
    if debt is not None:
        update[debt] = _reduced(getattr(ledger, debt), amount)
    target = debt
    ledger = ledger.model_copy(update=update)
    booked = _booked(ledger, amount, cause, flow_class, part, source="current", target=target)
    if declined:
        last = booked.entries[-1].model_copy(update={"card_declined": True})
        booked = booked.model_copy(update={"entries": [*booked.entries[:-1], last]})
    if row in _COVERED_ROWS and booked.current.amount < 0 < booked.savings.amount:
        raise LedgerError("a covered payment left the current account below 0 with savings left")
    return with_section(state, booked)


def _covered[S: BaseModel](state: S, amount: int) -> S:
    """The automatic transfer from savings in front of a covered payment of `amount`
    (FR-45, Story 3.4): what the current account lacks, as far as savings reach, moved
    with its parts (FR-39). No call when the current account covers it or savings are 0."""
    ledger = _ledger(state)
    need = amount - ledger.current.amount
    cover = min(need, ledger.savings.amount)
    if cover <= 0:
        return state
    return transfer(
        state,
        cover,
        source="savings",
        target="current",
        cause=system_cause(SAVINGS_COVER),
        flow_class="internal",
        part="transfer",
        carry_parts=True,
    )


def money_for_choices(state: BaseModel) -> int:
    """What the accounts give a choice (FR-45, #123): the current account plus savings,
    never counted below 0. The BSU never counts. The card is never in it: the card bill
    and an extra payment read this, and the card's own check for a card-payable item is in
    `missing_for_choice` and `missing_in_order` (Story 7.2)."""
    ledger = section(state, LedgerSection)
    return max(ledger.current.amount + ledger.savings.amount, 0)


def _accounts_first(state: BaseModel, amount: int, accounts_first: int) -> int:
    """What a choice pays from the accounts before the card (#541): the lower of
    `accounts_first`, `amount` and what the accounts hold, never below 0."""
    return max(min(accounts_first, amount, money_for_choices(state)), 0)


def missing_for_choice(
    state: BaseModel, cost: int, *, card: CardUse | None = None, accounts_first: int = 0
) -> int:
    """What a choice costing `cost` lacks (FR-45, #123): 0 when it can be paid, else the
    kroner for «Mangler … kr». The lock, the text and the refusal all read this. With
    `card` (a card-payable item while card use is on, Story 7.2) it is also 0 when the
    card takes the whole cost, or (#541) what is left after `accounts_first` is paid from
    the accounts, as `pay` does; else the accounts must cover it all."""
    if card is not None:
        first = _accounts_first(state, cost, accounts_first)
        if cost - first <= card_room(state, card):
            return 0
    return max(cost - money_for_choices(state), 0)


def missing_in_order(
    state: BaseModel, items: Sequence[tuple[int, bool]], card: CardUse | None
) -> list[int]:
    """Each item's missing kroner when `(cost, card_payable)` items are paid one after the
    other the way `pay` would (FR-45, FR-53, Story 7.2): a card-payable one on the card
    when it fits whole under what is left of the room, else from what is left of the
    accounts, else it is skipped and lacks the rest. 0 for one that can be paid (a free
    one always can). The plan's «Mangler» and its place action read this one function."""
    room = card_room(state, card)
    money = money_for_choices(state)
    missing: list[int] = []
    for cost, card_payable in items:
        if card is not None and card_payable and cost <= room:
            room -= cost
            missing.append(0)
        elif cost <= money:
            money -= cost
            missing.append(0)
        else:
            missing.append(cost - money)
    return missing


def transfer[S: BaseModel](
    state: S,
    amount: int,
    *,
    source: Account,
    target: Account,
    cause: str,
    flow_class: FlowClass,
    part: str,
    carry_parts: bool = False,
) -> S:
    """Money from one of the player's accounts to another. The target gets it under
    `cause`, or, with `carry_parts`, under the causes it had in the source, in proportion."""
    _checked(amount, flow_class, part)
    cause_order(cause)
    if source == target:
        raise LedgerError("a transfer needs two different accounts")
    ledger = _ledger(state)
    reduced, taken = _taken(getattr(ledger, source), amount)
    into = getattr(ledger, target)
    added = _added_parts(into, taken) if carry_parts else _added(into, amount, cause)
    ledger = ledger.model_copy(update={source: reduced, target: added})
    booked = _booked(ledger, amount, cause, flow_class, part, source=source, target=target)
    return with_section(state, booked)


def add_interest[S: BaseModel](state: S, amount: int, *, account: Account, cause: str) -> S:
    """Interest earned on `account` (rule 2, Story 3.1), split over its parts in
    proportion by largest remainder (AD-9). The caller names the rule as `cause`
    (`system:savings_interest`; Story 3.2's BSU passes `system:bsu_interest`); each
    choice's share adds to its money total as earned."""
    _checked(amount, "interest", "earned")
    ledger = _ledger(state)
    balance = getattr(ledger, account)
    if balance.amount <= 0:
        raise LedgerError(f"no interest on an account of {balance.amount}")
    shares = _shares(balance, amount)
    ledger = ledger.model_copy(update={account: _added_parts(balance, shares)})
    booked = _booked(
        ledger, amount, cause, "interest", "earned", source=None, target=account, shares=shares
    )
    return with_section(state, booked)


def lend[S: BaseModel](state: S, amount: int, *, debt: Debt, cause: str) -> S:
    """A loan paid out now (Story 7.4: the family loan; Story 7.3: the consumer loan; rule
    4): the current account and
    `debt` both rise by `amount` under `cause`, booked `internal/transfer` with the entry
    `debt → current`, since borrowed money is never `in` or `out` (AD-9). The caller pays
    it back by the debt's row of `pay`."""
    _checked(amount, "internal", "transfer")
    ledger = _ledger(state)
    ledger = ledger.model_copy(
        update={
            "current": _added(ledger.current, amount, cause),
            debt: _added(getattr(ledger, debt), amount, cause),
        }
    )
    booked = _booked(ledger, amount, cause, "internal", "transfer", source=debt, target="current")
    return with_section(state, booked)


def move_debt[S: BaseModel](state: S, amount: int, *, source: Debt, target: Debt, cause: str) -> S:
    """`amount` of what `source` owes moved to `target` (Story 7.8: the card balance into
    the payment plan, rule 15), with its cause parts, so FR-39's interest per choice still
    traces: `internal/transfer` under `cause`, entry `source → target`. No account moves,
    and nothing counts in a choice's money total. Moving more than `source` owes raises."""
    _checked(amount, "internal", "transfer")
    cause_order(cause)
    if source == target:
        raise LedgerError("a debt move needs two different debts")
    ledger = _ledger(state)
    owed: Balance = getattr(ledger, source)
    if amount > owed.amount:
        raise LedgerError(f"can't move {amount} from a {source} that owes {owed.amount}")
    reduced, taken = _taken(owed, amount)
    added = _added_parts(getattr(ledger, target), taken)
    ledger = ledger.model_copy(update={source: reduced, target: added})
    booked = _booked(ledger, amount, cause, "internal", "transfer", source=source, target=target)
    return with_section(state, booked)


def charge_interest[S: BaseModel](state: S, amount: int, *, debt: Debt, cause: str) -> S:
    """Interest charged on `debt` (rule 2, rule 5, Story 7.1): `interest/charged`, raising
    what is owed, split over its parts in proportion by largest remainder (AD-9, worked
    example 27c), so each choice's share counts in its money total and `choice_interest`.
    The caller names the rule as `cause` (`system:card_interest`)."""
    _checked(amount, "interest", "charged")
    ledger = _ledger(state)
    balance: Balance = getattr(ledger, debt)
    if balance.amount <= 0:
        raise LedgerError(f"no interest on a debt of {balance.amount}")
    shares = _shares(balance, amount)
    ledger = ledger.model_copy(update={debt: _added_parts(balance, shares)})
    booked = _booked(
        ledger, amount, cause, "interest", "charged", source=None, target=debt, shares=shares
    )
    return with_section(state, booked)


def withdraw_all[S: BaseModel](state: S, *, source: Literal["bsu"], cause: str, clawback: int) -> S:
    """Everything on `source` out (Story 3.2, rule 9: a BSU is only ever withdrawn whole).

    `clawback` (the deductions received) leaves `source` first as `out/bsu_deduction`,
    taken from its parts in proportion by largest remainder like `pay()`; it is booked
    under `cause`, a system cause, so no choice's money total changes. Then the rest moves
    to the current account with its parts carried, as `internal/transfer`. Either call is
    skipped at 0. The clawback comes from `source`, never the current account, so a
    negative current account can't break it."""
    cause_order(cause)
    ledger = _ledger(state)
    balance: Balance = getattr(ledger, source)
    if isinstance(clawback, bool) or not isinstance(clawback, int) or clawback < 0:
        raise LedgerError(f"a clawback is 0 or more whole kroner, not {clawback!r}")
    if clawback > balance.amount:
        raise LedgerError(f"can't claw back {clawback} from a balance of {balance.amount}")
    if clawback:
        ledger = ledger.model_copy(update={source: _reduced(balance, clawback)})
        ledger = _booked(
            ledger, clawback, cause, "out", "bsu_deduction", source=source, target=None
        )
    rest = getattr(ledger, source).amount
    if rest:
        reduced, taken = _taken(getattr(ledger, source), rest)
        added = _added_parts(ledger.current, taken)
        ledger = ledger.model_copy(update={source: reduced, "current": added})
        ledger = _booked(
            ledger, rest, cause, "internal", "transfer", source=source, target="current"
        )
    return with_section(state, ledger)


# --- reading the totals ----------------------------------------------------------------------


def _first_of_year(month: int) -> int:
    """The game month of January in `month`'s calendar year."""
    return month - (month - 1) % 12


def year_of(month: int) -> int:
    """The game year of `month`, from 0: game month 1 is January, so months 1-12 are year
    0 and month 13 starts year 1 (Story 3.2's BSU cap is per calendar year)."""
    return (month - 1) // 12


def year_totals(state: BaseModel, month: int) -> dict[str, dict[str, int]]:
    """The totals of `month`'s calendar year so far, by flow class and part: the closed
    months of that year up to `month`, plus the open month's running totals when the open
    month is `month` and isn't closed yet. A month closed before the totals were kept
    isn't in `closed`, so the sum holds only what is known."""
    ledger = section(state, LedgerSection)
    first = _first_of_year(month)
    rows = [closed.totals for closed in ledger.closed if first <= closed.month <= month]
    if ledger.month == month and not any(closed.month == month for closed in ledger.closed):
        rows.append(ledger.totals)
    summed: dict[str, dict[str, int]] = {}
    for totals in rows:
        for flow_class, parts in totals.items():
            row = summed.setdefault(flow_class, {})
            for part, amount in parts.items():
                row[part] = row.get(part, 0) + amount
    return summed


MonthKind = Literal["closed", "open", "unknown", "later"]


class YearMonthTotals(NamedTuple):
    """One month of a calendar year as the ledger knows it (Story 4.2)."""

    # The game month, 1-60.
    month: int
    kind: MonthKind
    # The month's totals by flow class and part; None for an `unknown` or `later` month.
    totals: dict[str, dict[str, int]] | None


def year_months(state: BaseModel, month: int) -> list[YearMonthTotals]:
    """The twelve months of `month`'s calendar year, January first (Story 4.2): `closed`
    with its totals from `closed`, `open` with the running totals when it is the open
    month and isn't closed yet, `unknown` for a month up to `month` with no `closed` row
    (closed before the totals were kept), and `later` after `month`. The same months
    `year_totals` sums: a month with totals here is a month it counts."""
    ledger = section(state, LedgerSection)
    first = _first_of_year(month)
    closed = {row.month: row.totals for row in ledger.closed if first <= row.month <= month}
    months: list[YearMonthTotals] = []
    for game_month in range(first, first + 12):
        if game_month in closed:
            months.append(YearMonthTotals(game_month, "closed", closed[game_month]))
        elif game_month == month and ledger.month == month:
            months.append(YearMonthTotals(game_month, "open", ledger.totals))
        elif game_month <= month:
            months.append(YearMonthTotals(game_month, "unknown", None))
        else:
            months.append(YearMonthTotals(game_month, "later", None))
    return months


def interest_earned_so_far(state: BaseModel) -> int:
    """The interest earned in the playthrough so far, in kroner (Story 5.2): `interest`
    `earned` summed over every closed month, plus the open month's running totals while it
    isn't closed. A month closed before the totals were kept isn't counted."""
    ledger = section(state, LedgerSection)
    rows = [closed.totals for closed in ledger.closed]
    if ledger.month >= 1 and not any(closed.month == ledger.month for closed in ledger.closed):
        rows.append(ledger.totals)
    return sum(totals.get("interest", {}).get("earned", 0) for totals in rows)


def interest_charged_this_month(state: BaseModel) -> bool:
    """Whether the open month booked any `interest/charged` (rule 12's debt-interest row,
    Story 3.3); False until Epic 7 charges interest on debt."""
    entries = section(state, LedgerSection).entries
    return any(entry.flow_class == "interest" and entry.part == "charged" for entry in entries)


def flow_total(totals: Mapping[str, Mapping[str, int]], flow_class: FlowClass) -> int:
    """A flow class's sum over its parts in `totals`; 0 when it has none."""
    return sum(totals.get(flow_class, {}).values())
