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
    player decides when purchases go on it; a card from before Story 7.2 loads with it off.
    `paid_down` (A-21, #414): a payment outside the bill («Betal ekstra», the crisis month's
    overdue payment, the payment plan) left the card at 0 since the last bill; the next bill
    clears it and stores it as `CardBill.fresh`. A stored card loads with it off."""

    model_config = ConfigDict(frozen=True)

    taken_month: int
    limit: int
    payment: CardPayment
    overdue: int = 0
    missed_months: int = 0
    choice_seq: int
    use_on: bool = False
    paid_down: bool = False


class CardBill(BaseModel):
    """What the debt step did when `month` opened (rule 5): the balance it found, the
    interest it charged first (0 when the whole balance was paid), the month's minimum,
    what the payment choice asked for (`due`, the overdue amount included), what the
    accounts paid, and whether this month's minimum was missed. `fresh` (A-21, #414): the
    card was paid to 0 outside the bill since the last bill (`Card.paid_down`), so the card
    warning treats this bill as the first after one that left nothing. A stored bill loads
    with it off."""

    model_config = ConfigDict(frozen=True)

    month: int
    balance: int
    interest: int
    minimum: int
    due: int
    paid: int
    missed: bool
    fresh: bool = False


# Family's answer as stored (Story 7.4): the drawn answer (`FamilyHelpKind`), or `owed`
# when the draw said lend while a family loan is still running (FR-27: family lends nothing
# more until it is paid back).
FamilyAnswerKind = Literal["lend_all", "lend_part", "gift", "advice", "no", "owed"]
# The answers that bring money.
MONEY_ANSWERS: frozenset[str] = frozenset({"lend_all", "lend_part", "gift"})


class FamilyAnswer(BaseModel):
    """Family's answer when the player asked for help in `month` from `source` (an event's
    content id, or `card_warning`), stored the first time (FR-27): what was asked for and
    over how many months, the answer, the kroner lent or given (0 for advice, no and
    owed), and whether that money has moved (asking again moves none)."""

    model_config = ConfigDict(frozen=True)

    month: int
    source: str
    need: int
    months: int
    kind: FamilyAnswerKind
    amount: int = 0
    taken: bool = False


class FamilyLoan(BaseModel):
    """The family loan running (rule 4, FR-27): the month it was taken in (its first
    instalment is the next month's), the kroner lent, and the instalments left in the order
    they come. A postponed instalment moves to the end; an early payoff takes from the end.
    What the ledger's `family_loan` owes is always their sum."""

    model_config = ConfigDict(frozen=True)

    taken_month: int
    amount: int
    instalments: tuple[int, ...]


class FamilyInstalment(BaseModel):
    """What the debt step did with the family loan's instalment when `month` opened: the
    instalment, and whether it was paid (else it moved to the end of the loan)."""

    model_config = ConfigDict(frozen=True)

    month: int
    amount: int
    paid: bool


class ConsumerLoan(BaseModel):
    """The consumer loan running (rule 4, FR-25, Story 7.3): the month it was taken in (its
    first interest and instalment are the next month's), the kroner lent, the term in
    months, the annuity's monthly payment, and the choice record taking it made
    (`choice:<seq>`, FR-48). What is left is the ledger's `consumer_loan`. An early payoff
    keeps the payment, so the loan ends sooner; the term's last instalment is whatever is
    left."""

    model_config = ConfigDict(frozen=True)

    taken_month: int
    amount: int
    term: int
    payment: int
    choice_seq: int


class LoanMonth(BaseModel):
    """What the debt step did with the consumer loan when `month` opened: the interest it
    charged first, then the instalment it charged (even below 0)."""

    model_config = ConfigDict(frozen=True)

    month: int
    interest: int
    instalment: int


class PaymentPlan(BaseModel):
    """The payment plan running (rule 15, FR-32b, Story 7.8): the crisis month it was taken
    in (its first interest and instalment are the next month's), the card balance it took
    over, the term in months, and the annuity's monthly payment at the card's rate. What is
    left is the ledger's `payment_plan`. An early payoff keeps the payment, so the plan
    ends sooner; the term's last instalment is whatever is left. The card is blocked while
    it runs."""

    model_config = ConfigDict(frozen=True)

    taken_month: int
    amount: int
    term: int
    payment: int


class PlanMonth(BaseModel):
    """What the debt step did with the payment plan when `month` opened: the interest it
    charged first, then the instalment it charged (even below 0)."""

    model_config = ConfigDict(frozen=True)

    month: int
    interest: int
    instalment: int


# How a crisis month ended (FR-32c, Story 7.7): no trigger true, ignored, or the third step
# taken with a trigger still true.
CrisisEnding = Literal["solved", "ignored", "used_up"]
# The crisis options a step can take (`crisis_options.CrisisOptionId`, repeated here so the
# section's schema names them).
CrisisStepOption = Literal[
    "sell",
    "extra_shifts",
    "take_job",
    "lower_spending",
    "withdraw_bsu",
    "payment_plan",
    "card_off",
    "ask_family",
    "ignore",
]


class CrisisSnapshot(BaseModel):
    """The money when a crisis month opened (after its opening recheck), which the end
    screen compares with: the current account, savings, the card's balance, its overdue
    amount, and rule 8's net debt."""

    model_config = ConfigDict(frozen=True)

    current: int
    savings: int
    card: int
    overdue: int
    net_debt: int


class CrisisStep(BaseModel):
    """A step taken in a crisis month: the option and the month it was taken in."""

    model_config = ConfigDict(frozen=True)

    option: CrisisStepOption
    month: int


class CrisisRun(BaseModel):
    """One crisis month (Story 7.7, FR-32b, FR-32c): the month, the crisis event and its
    version (None until the after-action hook first reads them from `selection.crisis`; the
    run is made at the opening recheck, before the selection step picks the event), the
    money when it opened, the steps taken, and how it ended (None while it is open)."""

    model_config = ConfigDict(frozen=True)

    month: int
    event_id: str | None = None
    version: int | None = None
    start: CrisisSnapshot
    steps: tuple[CrisisStep, ...] = ()
    ended: CrisisEnding | None = None


class CreditSection(BaseModel):
    """The card (None until it is taken) and its bills, oldest first; family's answers, the
    family loan running and its instalments (Story 7.4); the consumer loan running and its
    months (Story 7.3); the crisis months, oldest first (Story 7.7); the payment plan running
    and its months (Story 7.8). Every field has a default, so a document from before Story
    7.1, 7.4, 7.3, 7.7 or 7.8 loads with no upgrade step (AD-21)."""

    model_config = ConfigDict(frozen=True)

    card: Card | None = None
    bills: tuple[CardBill, ...] = ()
    family_answers: tuple[FamilyAnswer, ...] = ()
    family_loan: FamilyLoan | None = None
    family_instalments: tuple[FamilyInstalment, ...] = ()
    loan: ConsumerLoan | None = None
    loan_months: tuple[LoanMonth, ...] = ()
    crises: tuple[CrisisRun, ...] = ()
    plan: PaymentPlan | None = None
    plan_months: tuple[PlanMonth, ...] = ()
