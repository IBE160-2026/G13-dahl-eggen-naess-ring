"""The `credit` slice's view part `credit` (AD-13, FR-19, FR-26, UX-DR24, UX-DR44, Story
7.1): the card offer and the card panel on surface 17. Pure.

The part is null with no playthrough. It holds one of two things, or neither before the
FR-18 row `credit_card` has opened (month 37), so `/penger` shows nothing of the card
before 18:

- `offer` while no card is held: the item's name, description and tip (the teaser's name
  when the pinned library has no item), the teaching point (FR-19), the limit and the
  yearly rate, the minimum-only cost of a full limit from the engine (10 000 kr: 51
  months and 5 508 kr in interest, worked example 12; NFR-4), the three payment choices,
  the fixed amount's range, and why it can't be taken: no steady wage (rule 8), or the
  turn lock. The same view answers M-070's thread on `/mobil/[id]`.
- `card` once taken: the card row (the balance owed as a signed amount, the limit in the
  sub line), the rows «Brukt av grensen», «Rente per år», «Rente denne måneden» (the
  open month's bill, 0 kr with none) and, with a balance, the minimum-only months and
  interest for it (FR-26), the overdue amount with «Ikke betalt» (its pay button locked
  when the accounts hold less), the payment choices with the one in use, the fixed
  range, and the extra payment's range: 1 kr to the lower of the balance and what the
  current account and savings hold (FR-45, #123), locked with «Du skylder ingenting på
  kortet.» or «Du har ingen penger å betale med.».

Story 7.2 adds card use to `card`: `use` is the switch «Bruk kortet» with its sub line
(where purchases go now), `full_note` when the card has no room left (interest can take
the balance above the limit, so it takes nothing until the balance is below it again), and
the turn lock (Story 7.8: or «use.blocked» while a payment plan runs); `results` names,
for each of the open month's results whose choice paid on the card or whose card-payable
purchase the card declined, the line the result screen adds to its outcome list (as the
room adds its line). Both live in `card`, so nothing changes
before a card is held. `build_declined_row` is the month summary's row «Kortet ble avvist»
when a card-payable everyday cost the card couldn't take was paid from the accounts this
month (FR-26, FR-45); an event purchase says it on its result screen instead.

Story 7.6 adds `card.warning` while the month's card warning waits for its answer (FR-31,
UX-DR27): the reason as the heading (`couldnt` or `chose`, never scolding), a teaching
line, the facts card (the bill, this month's interest, what is owed after it, the yearly
rate, and the minimum-only months, total and interest of the bill's balance, as worked
example 7 counts them) with the (i) on «minstebeløpet» and its sheet, and the options
possible now with what each does. The amounts are the stored bill's, so purchases later
in the month don't move them; the yearly rate and the minimum-only payoff read the pinned
config's card rate (AD-6), which stays the same for the whole life. The scene's alt text
is the event screen's (`event` kind, T-020), as every month's event scene has it. It is
null with no warning open.

Story 7.4 adds `family` (FR-27, FR-45, UX-DR44): `loan`, the bank's family-loan row while a
loan runs (what is left as a signed amount, the next instalment, how many are left, and the
early payoff's range: 1 kr to the lower of what is left and what the accounts hold, locked
with «Du har ingen penger å betale med.» or the turn lock); `answers`, family's answer under
the option it was asked about while the month's event stays open (any answer: since #418
money from family no longer answers the event); and `results`, the answer's line on the
result screen of the event's choice once family's money has moved. In the card warning,
`ask_family`'s sub line is the stored answer once asked.
`family` is null when it has none of these. `build_instalment_row` and
`build_postponed_row` are the month summary's rows «Avdrag til mamma» (the instalment the
open month paid) and the line when it moved to the end of the loan.

Story 7.3 adds `loan` (FR-25, FR-45, FR-48, UX-DR25, UX-DR44), null before the FR-18 row
`consumer_loan` opens (month 37), so `/penger` shows nothing of it before 18. It names the
loan and holds one of two things:

- `offer` while no loan runs: the teaching point and tip (FR-19), the label and the most
  the player can borrow, the yearly rate, the terms, the engine's quote for each term at
  that most (amount, rate, monthly, last, total and cost; `loan.quote`), and the amount's
  range (the smallest loan to the cap, in steps). Why no loan can be taken comes from the
  one eligibility function `loan.loan_cap`, as the take action and the quote route refuse:
  months 59-60, no steady wage, a cap below the smallest loan, or the turn lock; then the
  most, the range and the quotes are empty.
- `current` while a loan runs: what is left as a signed amount, the rows «Rente per år»,
  «Neste avdrag» (the next instalment: the payment, or what is left with this month's
  interest when that is less or it is the term's last), «Avdrag igjen» and «Rente denne
  måneden» (the open month's interest, 0 kr with none), and the early payoff's range: 1 kr
  to the lower of what is left and what the accounts hold, locked with «Du har ingen
  penger å betale med.» or the turn lock. `rest_note` is the crisis text `plan.rest`
  (T-795, «Det som er igjen når du fyller 20, blir gjeld.», as the payment plan's step
  has it) while the life is active and the instalments left by month 60 don't pay the
  loan off (`loan.walk_to_last`, the same walk as «Avdrag igjen»; rule 13, #493).

`build_loan_instalment_row` is the month summary's row «Avdrag på forbrukslånet» with the
instalment the open month charged.

Every figure is formatted by `format_kroner` or `format_percent`; the texts are `credit`
library texts with no placeholders but family's answers (their kroner), and the ranges'
hint and error are engine constants as the bank's transfer has them. `locked` is the turn
lock: a life that is over, the setup steps, or (for the payment choice, which applies from
the next bill) month 60.
"""

from typing import cast

from pydantic import BaseModel

from app.features.credit.engine.card import (
    CREDIT_CARD,
    EXTRA_MIN,
    EXTRA_STEP,
    card_balance,
    credit_section,
    extra_max,
)
from app.features.credit.engine.crisis import CRISIS_TEXTS
from app.features.credit.engine.family import (
    FAMILY_HELP,
    PAYOFF_MIN,
    PAYOFF_STEP,
    family_left,
    payoff_max,
    stored_answer,
)
from app.features.credit.engine.loan import (
    CONSUMER_LOAN,
    LoanQuote,
    loan_cap,
    loan_left,
    monthly_rate,
    next_instalment,
    quote,
    walk_to_last,
)
from app.features.credit.engine.loan import PAYOFF_MIN as LOAN_PAYOFF_MIN
from app.features.credit.engine.loan import PAYOFF_STEP as LOAN_PAYOFF_STEP
from app.features.credit.engine.loan import months_text as loan_months_text
from app.features.credit.engine.loan import payoff_max as loan_payoff_max
from app.features.credit.engine.rules import Payoff, fixed_min, minimum_only
from app.features.credit.engine.section import (
    MONEY_ANSWERS,
    Card,
    CardBill,
    CardMode,
    ConsumerLoan,
    FamilyAnswer,
    FamilyLoan,
)
from app.features.credit.engine.warning import (
    WARNING_ID,
    WarningOption,
    WarningReason,
    left_after,
    open_warning,
    options,
    reason,
)
from app.shared.engine import ledger
from app.shared.engine.content_model import ConfigVersion, Event, LibraryVersion, LifeGoal
from app.shared.engine.context import ViewContext
from app.shared.engine.format import format_kroner, format_percent, format_signed_kroner, render
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.results import ResultsSection
from app.shared.engine.selection import open_event
from app.shared.engine.state import LAST_MONTH, GameCore, section
from app.shared.engine.unlocks import has_opened, is_open, row_for
from app.shared.engine.view import MonthSummaryRow, OutcomeView

CREDIT_TEXTS = "credit"
# The month summary's row of declined card payments (`hub_summary`, Story 7.2).
DECLINED_ROW_ID = "credit.declined"
# The month summary's family-loan rows (Story 7.4).
INSTALMENT_ROW_ID = "credit.family_instalment"
POSTPONED_ROW_ID = "credit.family_postponed"
# The month summary's consumer-loan row (Story 7.3).
LOAN_INSTALMENT_ROW_ID = "credit.loan_instalment"
TEASER_TEXTS = "teaser"
MODES: tuple[CardMode, ...] = ("full", "minimum", "fixed")

RANGE_HINT = "Fra {min} til {max}"
FIXED_HINT = "Fra {min} til {max}, i hele hundrelapper"
RANGE_ERROR = "Velg et beløp fra {min} til {max}."
# The loan amount's range, in steps of config's `consumer_loan_step` («1 000 kr»).
LOAN_HINT = "Fra {min} til {max}, i steg på {step}"
LOAN_ERROR = "Velg et beløp fra {min} til {max}, i steg på {step}."
FIXED_ERROR = "Velg et beløp fra {min} til {max}, i hele hundrelapper."
PAYOFF_TEXT = "{months}, {total} i alt, {interest} i renter"
LOCKED_ENDED = "Spillet er avsluttet, så du kan ikke gjøre endringer på kortet."
LOCKED_SETUP = "Du kan få kredittkort når oppstarten er ferdig."
LOAN_LOCKED_ENDED = "Spillet er avsluttet, så du kan ikke låne eller betale ned lånet."
LOAN_LOCKED_SETUP = "Du kan låne når oppstarten er ferdig."
# Why no loan can be taken, by `loan_cap`'s refusal (Story 7.3): a `credit` text, or the
# setup's engine line. `loan_held` never shows: the running loan replaces the offer.
LOAN_LOCKED_TEXTS: dict[str, str] = {
    "invalid_option": "consumer.locked_last_months",
    "no_steady_wage": "consumer.locked_no_steady_wage",
    "loan_cap_too_low": "consumer.locked_cap_too_low",
}
LOCKED_LAST_MONTH = (
    "Siste måned. Endringer her gjelder fra neste regning, så de får ingen virkning."
)


class PaymentChoiceView(BaseModel):
    """One of «Slik betaler du kortregningen»'s three option radio cards (UX-DR24)."""

    mode: CardMode
    title: str
    meaning: str
    # The minimum-only months and interest for the balance (the minimum's card only, and
    # only with a balance): «13 måneder, 3 606 kr i alt, 406 kr i renter». None otherwise.
    figures: str | None
    # The choice in use (the card's); always false in the offer.
    current: bool


class AmountRangeView(BaseModel):
    """An amount control's range (UX-DR44): integers for the stepper or the field and
    their formatted strings, with the hint and the out-of-range text."""

    min: int
    max: int
    step: int
    min_text: str
    max_text: str
    range_hint: str
    range_error: str


class CardRowView(BaseModel):
    """A key-value row of the card panel."""

    label: str
    value: str


class CardOfferView(BaseModel):
    """The card before it is taken: in the bank from 18, and under M-070 in its thread."""

    name: str
    description: str | None
    tip: str | None
    teaching: str
    limit: int
    # «Grense» and «Rente per år» (library texts) with the limit and the yearly rate.
    limit_label: str
    limit_text: str
    rate_label: str
    rate_text: str
    # The label and the engine's figures of the minimum-only cost of a full limit.
    cost_label: str
    cost_text: str
    choices: list[PaymentChoiceView]
    fixed: AmountRangeView
    # The button's label, «Ta kortet».
    action_label: str
    # Why the card can't be taken now (no steady wage, the turn lock); None while it can.
    locked_reason: str | None


class ExtraPaymentView(BaseModel):
    """«Betal ekstra» (FR-26): its range, and why no amount is possible."""

    range: AmountRangeView
    locked_reason: str | None


class CardUseView(BaseModel):
    """The switch «Bruk kortet» (UX-DR24, Story 7.2): where purchases go."""

    label: str
    on: bool
    # What the switch does now: purchases on the card when they fit, or from the accounts.
    sub: str
    # The card has no room left under its limit, so it takes nothing now; else None.
    full_note: str | None
    # Why the switch can't be sent: the turn lock, or the card blocked while a payment plan
    # runs (Story 7.8); None while it can.
    locked_reason: str | None


class CardResultView(BaseModel):
    """The card's lines for one result of the open month (surface 13, Story 7.2): paid
    with the card, or the card declined and the accounts paid."""

    result_id: str
    outcomes: list[OutcomeView]


class CardWarningInfoView(BaseModel):
    """The (i) on «minstebeløpet» and its sheet: the button's label, the title and the text."""

    label: str
    title: str
    text: str


class CardWarningRowView(BaseModel):
    """A row of the warning's facts card; `info` marks the minimum-only row's (i)."""

    key: str
    label: str
    value: str
    info: bool


class CardWarningOptionView(BaseModel):
    """An option the warning offers now: what it is, and what it does or when it lands."""

    option: WarningOption
    text: str
    sub: str | None


class CardWarningView(BaseModel):
    """The month's card warning (surface 20, FR-31, UX-DR27), while it waits for its answer."""

    reason: WarningReason
    # «Du kunne ikke betale hele kortregningen» or the «chose» text: the h1 and the title.
    heading: str
    teaching: str
    rows: list[CardWarningRowView]
    info: CardWarningInfoView
    options: list[CardWarningOptionView]
    # The dimmed mirror's text alternative and marker, as on the event screen.
    scene_alt: str
    marker: str


class CardView(BaseModel):
    """The card panel (UX-DR24) once the card is taken."""

    name: str
    # «Grense 10 000 kr».
    sub: str
    # What the card owes, raw for comparisons, and as a signed amount («−3 200 kr»).
    balance: int
    balance_text: str
    limit: int
    rows: list[CardRowView]
    # The overdue amount (rule 5): raw, formatted, the «Ikke betalt» mark (None with none),
    # and why its «Betal … nå» can't be sent (the accounts hold less, or the turn lock).
    overdue: int
    overdue_text: str
    overdue_label: str | None
    overdue_locked_reason: str | None
    choices: list[PaymentChoiceView]
    fixed: AmountRangeView
    # The fixed amount in use, for the stepper's start; None with another mode.
    fixed_amount: int | None
    # «Gjelder fra neste regning.»
    applies_text: str
    # Why the payment choice can't be changed now (the turn lock, month 60); None if it can.
    payment_locked_reason: str | None
    extra: ExtraPaymentView
    # «Bruk kortet» (Story 7.2).
    use: CardUseView
    # The open month's results the card paid or declined (Story 7.2), in result order.
    results: list[CardResultView]
    # The month's card warning while it waits for its answer (Story 7.6); None otherwise.
    warning: CardWarningView | None = None


class FamilyAnswerView(BaseModel):
    """Family's answer under the option it was asked about, while the event stays open."""

    # The month's event and the index of its family-help option.
    event_id: str
    option: int
    text: str


class FamilyLoanView(BaseModel):
    """The family loan in the bank (Story 7.4, FR-27, FR-45)."""

    # «Lån fra mamma».
    name: str
    # «Ingen rente».
    sub: str
    # What is left, raw kroner, and as a signed amount («−4 167 kr»).
    left: int
    left_text: str
    # «Neste avdrag» and «Avdrag igjen».
    rows: list[CardRowView]
    # «Betal ned lånet».
    payoff_label: str
    payoff: ExtraPaymentView


class FamilyView(BaseModel):
    """Family help (Story 7.4): the loan running, the open event's answers, and the lines
    of results whose choice took family's money."""

    loan: FamilyLoanView | None
    answers: list[FamilyAnswerView]
    results: list[CardResultView]


class LoanTermView(BaseModel):
    """One of the sheet's term toggles (UX-DR25): the months, and «12 måneder»."""

    term: int
    text: str


class LoanOfferView(BaseModel):
    """The consumer loan before it is taken (FR-25, UX-DR25): what can be borrowed and what
    it costs for each term, or why no loan can be taken now."""

    teaching: str
    tip: str
    # «Du kan låne opptil», and the most the player can borrow; None while locked.
    max_label: str
    max: int | None
    max_text: str | None
    # The yearly rate, «15 %».
    rate_text: str
    terms: list[LoanTermView]
    # The engine's quote for each term at the most, in `terms` order; empty while locked.
    quotes: list[LoanQuote]
    # The amount field's range: the smallest loan to the most, in steps; None while locked.
    range: AmountRangeView | None
    # Why no loan can be taken now; None while one can.
    locked_reason: str | None


class LoanCurrentView(BaseModel):
    """The consumer loan running (FR-25, FR-45, rule 4)."""

    sub: str
    # What is left, raw kroner, and as a signed amount («−18 457 kr»).
    left: int
    left_text: str
    # «Rente per år», «Neste avdrag», «Avdrag igjen» and «Rente denne måneden».
    rows: list[CardRowView]
    # «Betal ned lånet».
    payoff_label: str
    payoff: ExtraPaymentView
    # «Det som er igjen når du fyller 20, blir gjeld.» (T-795) when the instalments left by
    # month 60 don't pay the loan off (rule 13, #493); null otherwise and after the life.
    rest_note: str | None


class LoanPartView(BaseModel):
    """The consumer loan in the bank from 18 (Story 7.3): its offer, or the loan running."""

    name: str
    offer: LoanOfferView | None
    current: LoanCurrentView | None


class CreditPart(BaseModel):
    """The card: its offer before it is taken, the panel after; both None before 18."""

    offer: CardOfferView | None = None
    card: CardView | None = None
    # Family help and the family loan (Story 7.4); null with nothing to show.
    family: FamilyView | None = None
    # The consumer loan (Story 7.3); null before the FR-18 row `consumer_loan` opens.
    loan: LoanPartView | None = None


def _text(library: LibraryVersion, key: str) -> str:
    return render(library.text(CREDIT_TEXTS, key).text, {})


def months_text(months: int) -> str:
    return "1 måned" if months == 1 else f"{months} måneder"


def payoff_text(payoff: Payoff) -> str:
    """«13 måneder, 3 606 kr i alt, 406 kr i renter» (FR-26: the total and the interest)."""
    return PAYOFF_TEXT.format(
        months=months_text(payoff.months),
        total=format_kroner(payoff.total),
        interest=format_kroner(payoff.interest),
    )


def answer_text(library: LibraryVersion, answer: FamilyAnswer) -> str:
    """Family's answer in words, with the kroner lent or given (FR-27)."""
    text = library.text(CREDIT_TEXTS, f"family.{answer.kind}").text
    return render(text, {"amount": format_kroner(answer.amount)})


def _range(low: int, high: int, step: int, hint: str, error: str) -> AmountRangeView:
    texts = {"min": format_kroner(low), "max": format_kroner(high)}
    return AmountRangeView(
        min=low,
        max=high,
        step=step,
        min_text=texts["min"],
        max_text=texts["max"],
        range_hint=hint.format(**texts),
        range_error=error.format(**texts),
    )


def _fixed_range(config: ConfigVersion, balance: int, limit: int) -> AmountRangeView:
    step = config.figures.card_fixed_step.value
    return _range(fixed_min(config, balance), limit, step, FIXED_HINT, FIXED_ERROR)


def _choices(
    library: LibraryVersion, config: ConfigVersion, balance: int, current: CardMode | None
) -> list[PaymentChoiceView]:
    figures = payoff_text(minimum_only(config, balance)) if balance > 0 else None
    return [
        PaymentChoiceView(
            mode=mode,
            title=_text(library, f"mode.{mode}"),
            meaning=_text(library, f"mode.{mode}_meaning"),
            figures=figures if mode == "minimum" else None,
            current=mode == current,
        )
        for mode in MODES
    ]


def _turn_lock(state: BaseModel, vctx: ViewContext) -> str | None:
    core = section(state, GameCore)
    if core.status != "active":
        return LOCKED_ENDED
    if not vctx.facts["gift_done"]:
        return LOCKED_SETUP
    return None


def _offer(
    state: BaseModel, vctx: ViewContext, library: LibraryVersion, config: ConfigVersion
) -> CardOfferView:
    figures = config.figures
    limit = figures.card_limit.value
    item = library.options.get(CREDIT_CARD)
    name = item.name if item is not None else library.text(TEASER_TEXTS, "name.credit_card").text
    locked = _turn_lock(state, vctx)
    if locked is None and vctx.facts.get("steady_monthly_wage") is None:
        locked = _text(library, "locked.no_steady_wage")
    return CardOfferView(
        name=name,
        description=item.description if item is not None else None,
        tip=item.tip if item is not None else None,
        teaching=_text(library, "teaching"),
        limit=limit,
        limit_label=_text(library, "account.limit"),
        limit_text=format_kroner(limit),
        rate_label=_text(library, "row.rate"),
        rate_text=format_percent(figures.card_interest_rate.value),
        cost_label=_text(library, "cost.full_limit"),
        cost_text=payoff_text(minimum_only(config, limit)),
        choices=_choices(library, config, 0, None),
        fixed=_fixed_range(config, 0, limit),
        action_label=item.action if item is not None else name,
        locked_reason=locked,
    )


def _this_month_interest(state: BaseModel, month: int) -> int:
    bill = next((b for b in credit_section(state).bills if b.month == month), None)
    return bill.interest if bill is not None else 0


def _use(state: BaseModel, library: LibraryVersion, card: Card, turn: str | None) -> CardUseView:
    room = max(card.limit - card_balance(state), 0)
    locked = turn
    if locked is None and credit_section(state).plan is not None:
        # Story 7.8 (rule 15): the card is blocked until the payment plan is paid.
        locked = _text(library, "use.blocked")
    return CardUseView(
        label=_text(library, "use.label"),
        on=card.use_on,
        sub=_text(library, "use.on" if card.use_on else "use.off"),
        full_note=_text(library, "use.full") if room == 0 else None,
        locked_reason=locked,
    )


def _results(state: BaseModel, library: LibraryVersion, month: int) -> list[CardResultView]:
    """Each open-month result whose choice paid on the card or was declined by it. When
    family's money for the event paid the first part from the current account, the line says
    that the rest went on the card (#541)."""
    entries = section(state, LedgerSection).entries
    views: list[CardResultView] = []
    for result in section(state, ResultsSection).entries:
        cause = ledger.choice_cause(result.choice)
        mine = [entry for entry in entries if entry.cause == cause]
        outcomes: list[OutcomeView] = []
        if any(entry.source == "card" for entry in mine):
            from_account = any(entry.source == "current" for entry in mine)
            answer = stored_answer(state, month, result.event_id)
            helped = answer is not None and answer.kind in MONEY_ANSWERS and answer.taken
            key = "result.on_card_rest" if from_account and helped else "result.on_card"
            outcomes.append(OutcomeView(direction="same", text=_text(library, key)))
        if any(entry.card_declined for entry in mine):
            outcomes.append(OutcomeView(direction="same", text=_text(library, "result.declined")))
        if outcomes:
            views.append(CardResultView(result_id=result.id, outcomes=outcomes))
    return views


# The words under each option: what it does, or when it lands (`credit` texts). Asking
# family shows family's answer once asked (Story 7.4).
_OPTION_SUBS: dict[WarningOption, str | None] = {
    "pay_full": "applies",
    "use_off": "use.off",
    "nothing": None,
    "ask_family": None,
}
# An option's text when it isn't `warning.<option>` (Story 7.4: «Spør mamma om hjelp»).
_OPTION_TEXTS: dict[WarningOption, str] = {"ask_family": "family.ask"}


def _option_sub(
    state: BaseModel, library: LibraryVersion, option: WarningOption, month: int
) -> str | None:
    if option == "ask_family":
        answer = stored_answer(state, month, WARNING_ID)
        return answer_text(library, answer) if answer is not None else None
    sub = _OPTION_SUBS[option]
    return _text(library, sub) if sub else None


_EVENT_TEXTS = "event"


def warning_rows(
    library: LibraryVersion, config: ConfigVersion, bill: CardBill
) -> list[CardWarningRowView]:
    """The warning's facts card for `bill` (FR-31); the crisis step shows the same rows
    first when the warning is due in a crisis month (Story 7.7)."""
    rows = [
        ("bill", _text(library, "warning.row_bill"), format_kroner(bill.balance), False),
        ("interest", _text(library, "row.interest"), format_kroner(bill.interest), False),
        ("left", _text(library, "warning.row_left"), format_kroner(left_after(bill)), False),
        (
            "rate",
            _text(library, "row.rate"),
            format_percent(config.figures.card_interest_rate.value),
            False,
        ),
        (
            "minimum",
            _text(library, "row.minimum_cost"),
            payoff_text(minimum_only(config, bill.balance)),
            True,
        ),
    ]
    return [
        CardWarningRowView(key=key, label=label, value=value, info=info)
        for key, label, value, info in rows
    ]


def warning_info(library: LibraryVersion) -> CardWarningInfoView:
    """The (i) on «minstebeløpet» and its sheet."""
    return CardWarningInfoView(
        label=_text(library, "warning.info_label"),
        title=_text(library, "mode.minimum"),
        text=_text(library, "warning.info"),
    )


def _warning(
    state: BaseModel,
    vctx: ViewContext,
    library: LibraryVersion,
    config: ConfigVersion,
    bill: CardBill,
    month: int,
) -> CardWarningView:
    why = reason(bill)
    shown = options(state, bill, month)
    return CardWarningView(
        reason=why,
        heading=_text(library, f"warning.{why}"),
        teaching=_text(library, "warning.teaching"),
        rows=warning_rows(library, config, bill),
        info=warning_info(library),
        options=[
            CardWarningOptionView(
                option=option,
                text=_text(library, _OPTION_TEXTS.get(option, f"warning.{option}")),
                sub=_option_sub(state, library, option, month),
            )
            for option in shown
        ],
        scene_alt=render(library.text(_EVENT_TEXTS, "scene_alt").text, {"nickname": vctx.nickname}),
        marker=vctx.nickname,
    )


def _family_loan(
    state: BaseModel, vctx: ViewContext, library: LibraryVersion, loan: FamilyLoan
) -> FamilyLoanView:
    left = family_left(state)
    locked = _turn_lock(state, vctx)
    if locked is None and ledger.money_for_choices(state) <= 0:
        locked = _text(library, "locked.no_money")
    high = payoff_max(state)
    return FamilyLoanView(
        name=_text(library, "loan.name"),
        sub=_text(library, "loan.sub"),
        left=left,
        left_text=format_signed_kroner(-left) if left else format_kroner(0),
        rows=[
            CardRowView(
                label=_text(library, "loan.row_next"), value=format_kroner(loan.instalments[0])
            ),
            CardRowView(label=_text(library, "loan.row_left"), value=str(len(loan.instalments))),
        ],
        payoff_label=_text(library, "loan.payoff"),
        payoff=ExtraPaymentView(
            range=_range(PAYOFF_MIN, max(high, PAYOFF_MIN), PAYOFF_STEP, RANGE_HINT, RANGE_ERROR),
            locked_reason=locked,
        ),
    )


def _family_answers(
    state: BaseModel, vctx: ViewContext, library: LibraryVersion, month: int
) -> list[FamilyAnswerView]:
    """The open event's answer under its family-help option while the event stays open."""
    stored = open_event(state)
    if vctx.pending != "event" or stored is None or stored.id == WARNING_ID:
        return []
    answer = stored_answer(state, month, stored.id)
    event = library.event(stored.id)
    if answer is None or not isinstance(event, Event):
        return []
    views = []
    for index, option in enumerate(event.options):
        if any(ref.kind == FAMILY_HELP for ref in option.effects):
            views.append(
                FamilyAnswerView(
                    event_id=stored.id, option=index, text=answer_text(library, answer)
                )
            )
    return views


def _family_results(state: BaseModel, library: LibraryVersion, month: int) -> list[CardResultView]:
    """Each open-month result of an event whose family money has moved: the answer's line
    (#418: on whichever option is picked after asking: the repair it paid for, or a free
    option, since the loan or gift was taken either way)."""
    views = []
    for result in section(state, ResultsSection).entries:
        answer = stored_answer(state, month, result.event_id)
        if answer is None or answer.kind not in MONEY_ANSWERS or not answer.taken:
            continue
        line = OutcomeView(direction="same", text=answer_text(library, answer))
        views.append(CardResultView(result_id=result.id, outcomes=[line]))
    return views


def _family(state: BaseModel, vctx: ViewContext, library: LibraryVersion) -> FamilyView | None:
    month = section(state, GameCore).current_month
    loan = credit_section(state).family_loan
    shown = FamilyView(
        loan=_family_loan(state, vctx, library, loan) if loan is not None else None,
        answers=_family_answers(state, vctx, library, month),
        results=_family_results(state, library, month),
    )
    if shown.loan is None and not shown.answers and not shown.results:
        return None
    return shown


def _instalment(vctx: ViewContext) -> tuple[LibraryVersion, int, bool] | None:
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    month = section(state, GameCore).current_month
    record = next((r for r in credit_section(state).family_instalments if r.month == month), None)
    return None if record is None else (library, record.amount, record.paid)


def build_instalment_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """«Avdrag til mamma» with the instalment the open month paid (Story 7.4): a move from
    the accounts to the loan, so unsigned and muted like the other move rows (Story 3.4)."""
    found = _instalment(vctx)
    if found is None or not found[2]:
        return None
    library, amount, _ = found
    return MonthSummaryRow(
        id=INSTALMENT_ROW_ID,
        title=_text(library, "summary.instalment"),
        amount=amount,
        amount_text=format_kroner(amount),
        meta=None,
        key="move",
    )


def build_postponed_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """The line when the open month's instalment moved to the end of the loan (rule 4),
    while the loan still runs (none once it is paid off)."""
    found = _instalment(vctx)
    if found is None or found[2] or vctx.state is None:
        return None
    if credit_section(vctx.state).family_loan is None:
        return None
    library = found[0]
    return MonthSummaryRow(
        id=POSTPONED_ROW_ID,
        title=_text(library, "summary.postponed"),
        amount=None,
        amount_text=None,
        meta=_text(library, "summary.postponed_meta"),
    )


def build_declined_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """«Kortet ble avvist» in the month summary when the card declined a card-payable
    everyday cost this month and the accounts paid it, or (#411) a planned activity of the
    month before, which the summary lists under «Kveldene i <måned>»; none otherwise. An
    event purchase says it on its result screen instead (`_results`). A planned activity is
    paid in the continue that closes its month, so its entry is gone when the next month
    opens: `work`'s fact `activity_card_declined` says it instead (AD-16)."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    entries = section(state, LedgerSection).entries
    costs = any(entry.card_declined and entry.part == "costs" for entry in entries)
    if not costs and not vctx.facts["activity_card_declined"]:
        return None
    return MonthSummaryRow(
        id=DECLINED_ROW_ID,
        title=_text(library, "summary.declined"),
        amount=None,
        amount_text=None,
        meta=_text(library, "summary.declined_meta"),
    )


def _card(
    state: BaseModel,
    vctx: ViewContext,
    library: LibraryVersion,
    config: ConfigVersion,
    card: Card,
) -> CardView:
    month = section(state, GameCore).current_month
    balance = card_balance(state)
    figures = config.figures
    rows = [
        CardRowView(
            label=_text(library, "row.used"),
            value=f"{format_kroner(balance)} av {format_kroner(card.limit)}",
        ),
        CardRowView(
            label=_text(library, "row.rate"),
            value=format_percent(figures.card_interest_rate.value),
        ),
        CardRowView(
            label=_text(library, "row.interest"),
            value=format_kroner(_this_month_interest(state, month)),
        ),
    ]
    if balance > 0:
        rows.append(
            CardRowView(
                label=_text(library, "row.minimum_cost"),
                value=payoff_text(minimum_only(config, balance)),
            )
        )
    turn = _turn_lock(state, vctx)
    money = ledger.money_for_choices(state)
    overdue_locked = turn
    if overdue_locked is None and money < card.overdue:
        overdue_locked = _text(library, "locked.no_money")
    extra_locked = turn
    if extra_locked is None and balance <= 0:
        extra_locked = _text(library, "locked.no_balance")
    elif extra_locked is None and money <= 0:
        extra_locked = _text(library, "locked.no_money")
    payment_locked = turn
    if payment_locked is None and month >= LAST_MONTH:
        payment_locked = LOCKED_LAST_MONTH
    high = extra_max(state)
    item = library.options.get(CREDIT_CARD)
    name = item.name if item is not None else library.text(TEASER_TEXTS, "name.credit_card").text
    return CardView(
        name=name,
        sub=f"{_text(library, 'account.limit')} {format_kroner(card.limit)}",
        balance=balance,
        balance_text=format_signed_kroner(-balance) if balance else format_kroner(0),
        limit=card.limit,
        rows=rows,
        overdue=card.overdue,
        overdue_text=format_kroner(card.overdue),
        overdue_label=_text(library, "overdue") if card.overdue > 0 else None,
        overdue_locked_reason=overdue_locked,
        choices=_choices(library, config, balance, card.payment.mode),
        fixed=_fixed_range(config, balance, card.limit),
        fixed_amount=card.payment.amount if card.payment.mode == "fixed" else None,
        applies_text=_text(library, "applies"),
        payment_locked_reason=payment_locked,
        extra=ExtraPaymentView(
            range=_range(EXTRA_MIN, max(high, EXTRA_MIN), EXTRA_STEP, RANGE_HINT, RANGE_ERROR),
            locked_reason=extra_locked,
        ),
        use=_use(state, library, card, turn),
        results=_results(state, library, month),
        warning=_open_warning(state, vctx, library, config, month),
    )


def _open_warning(
    state: BaseModel,
    vctx: ViewContext,
    library: LibraryVersion,
    config: ConfigVersion,
    month: int,
) -> CardWarningView | None:
    """The warning while `pending` is `event` and the month's event is the card warning."""
    if vctx.pending != "event":
        return None
    bill = open_warning(state)
    if bill is None:
        return None
    return _warning(state, vctx, library, config, bill, month)


# --- the consumer loan (Story 7.3) ------------------------------------------------------------


def _loan_turn_lock(state: BaseModel, vctx: ViewContext) -> str | None:
    core = section(state, GameCore)
    if core.status != "active":
        return LOAN_LOCKED_ENDED
    if not vctx.facts["gift_done"]:
        return LOAN_LOCKED_SETUP
    return None


def _loan_offer(
    state: BaseModel, vctx: ViewContext, library: LibraryVersion, config: ConfigVersion
) -> LoanOfferView:
    figures = config.figures
    terms = figures.consumer_loan_terms.value
    step = figures.consumer_loan_step.value
    step_text = format_kroner(step)
    locked = _loan_turn_lock(state, vctx)
    cap: int | None = None
    if locked is None:
        try:
            cap = loan_cap(state, config, vctx.facts)
        except ActionRefused as refused:
            key = LOAN_LOCKED_TEXTS.get(refused.code)
            locked = _text(library, key) if key is not None else LOAN_LOCKED_SETUP
    return LoanOfferView(
        teaching=_text(library, "consumer.teaching"),
        tip=_text(library, "consumer.tip"),
        max_label=_text(library, "consumer.max"),
        max=cap,
        max_text=format_kroner(cap) if cap is not None else None,
        rate_text=format_percent(figures.consumer_loan_rate.value),
        terms=[LoanTermView(term=term, text=loan_months_text(term)) for term in terms],
        quotes=[quote(config, cap, term) for term in terms] if cap is not None else [],
        range=(
            _range(
                figures.consumer_loan_min.value,
                cap,
                step,
                LOAN_HINT.replace("{step}", step_text),
                LOAN_ERROR.replace("{step}", step_text),
            )
            if cap is not None
            else None
        ),
        locked_reason=locked,
    )


def _loan_month(state: BaseModel, month: int) -> tuple[int, int]:
    """The open month's loan interest and instalment (0 and 0 with none)."""
    record = next((r for r in credit_section(state).loan_months if r.month == month), None)
    return (record.interest, record.instalment) if record is not None else (0, 0)


def _by_last(state: BaseModel, config: ConfigVersion, loan: ConsumerLoan) -> tuple[int, int]:
    """How many instalments are left, the months until nothing is left, paying the payment
    each month and the rest in the term's last, but none after month 60 (rule 13, #467); and
    what is still owed after them, debt at 20 (#493). One walk, so the two never disagree."""
    return walk_to_last(
        section(state, GameCore).current_month,
        loan_left(state),
        monthly_rate(config),
        loan.payment,
        loan.taken_month + loan.term,
    )


def _loan_current(
    state: BaseModel,
    vctx: ViewContext,
    library: LibraryVersion,
    config: ConfigVersion,
    loan: ConsumerLoan,
) -> LoanCurrentView:
    left = loan_left(state)
    month = section(state, GameCore).current_month
    # The open month's record belongs to this loan only after the month it was taken: a loan
    # paid off and taken again this month has had no interest yet.
    interest = _loan_month(state, month)[0] if month > loan.taken_month else 0
    locked = _loan_turn_lock(state, vctx)
    if locked is None and ledger.money_for_choices(state) <= 0:
        locked = _text(library, "locked.no_money")
    high = loan_payoff_max(state)
    active = section(state, GameCore).status == "active"
    instalments, rest = _by_last(state, config, loan)
    rows = [
        CardRowView(
            label=_text(library, "row.rate"),
            value=format_percent(config.figures.consumer_loan_rate.value),
        ),
    ]
    # In the last month, or once the life is over (ended early or finished), no instalment
    # comes: what is left is debt at 20 (worked example 18g).
    if month < LAST_MONTH and active:
        rows += [
            CardRowView(
                label=_text(library, "loan.row_next"),
                value=format_kroner(next_instalment(state, config, loan)),
            ),
            CardRowView(
                label=_text(library, "loan.row_left"),
                value=str(instalments),
            ),
        ]
    rows.append(CardRowView(label=_text(library, "row.interest"), value=format_kroner(interest)))
    return LoanCurrentView(
        sub=_text(library, "consumer.sub"),
        left=left,
        left_text=format_signed_kroner(-left) if left else format_kroner(0),
        rows=rows,
        payoff_label=_text(library, "consumer.payoff"),
        payoff=ExtraPaymentView(
            range=_range(
                LOAN_PAYOFF_MIN,
                max(high, LOAN_PAYOFF_MIN),
                LOAN_PAYOFF_STEP,
                RANGE_HINT,
                RANGE_ERROR,
            ),
            locked_reason=locked,
        ),
        # T-795 while the life is active and something is still owed after the instalments
        # «Avdrag igjen» counts (rule 13, #493); in month 60 that is all that is left.
        rest_note=(
            render(library.text(CRISIS_TEXTS, "plan.rest").text, {})
            if active and rest > 0
            else None
        ),
    )


def _loan(
    state: BaseModel, vctx: ViewContext, library: LibraryVersion, config: ConfigVersion
) -> LoanPartView | None:
    """The loan's part: None before its FR-18 row opens (and with no row for the goal)."""
    loan = credit_section(state).loan
    month = section(state, GameCore).current_month
    goal = cast("LifeGoal | None", vctx.facts.get("life_goal"))
    row = row_for(config, CONSUMER_LOAN, goal)
    if loan is None and (row is None or not has_opened(row, month)):
        return None
    name = library.text(TEASER_TEXTS, f"name.{CONSUMER_LOAN}").text
    if loan is not None:
        current = _loan_current(state, vctx, library, config, loan)
        return LoanPartView(name=name, offer=None, current=current)
    return LoanPartView(name=name, offer=_loan_offer(state, vctx, library, config), current=None)


def build_loan_instalment_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """«Avdrag på forbrukslånet» with the instalment the open month charged (Story 7.3): a
    move from the accounts to the loan, so unsigned and muted like the other move rows."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    _, amount = _loan_month(state, section(state, GameCore).current_month)
    if not amount:
        return None
    return MonthSummaryRow(
        id=LOAN_INSTALMENT_ROW_ID,
        title=_text(library, "summary.loan_instalment"),
        amount=amount,
        amount_text=format_kroner(amount),
        meta=None,
        key="move",
    )


def build_credit(vctx: ViewContext) -> CreditPart | None:
    """The card's offer or panel; null with no playthrough."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    family = _family(state, vctx, library)
    loan = _loan(state, vctx, library, config)
    card = credit_section(state).card
    if card is not None:
        return CreditPart(card=_card(state, vctx, library, config, card), family=family, loan=loan)
    month = section(state, GameCore).current_month
    goal = cast("LifeGoal | None", vctx.facts.get("life_goal"))
    if not is_open(config, CREDIT_CARD, month, goal):
        return CreditPart(family=family, loan=loan)
    return CreditPart(offer=_offer(state, vctx, library, config), family=family, loan=loan)
