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
the turn lock; `results` names, for each of the open month's results whose choice paid on
the card or whose card-payable purchase the card declined, the line the result screen adds
to its outcome list (as the room adds its line). Both live in `card`, so nothing changes
before a card is held. `build_declined_row` is the month summary's row «Kortet ble avvist»
when a card-payable everyday cost the card couldn't take was paid from the accounts this
month (FR-26, FR-45); an event purchase says it on its result screen instead.

Story 7.6 adds `card.warning` while the month's card warning waits for its answer (FR-31,
UX-DR27): the reason as the heading (`couldnt` or `chose`, never scolding), a teaching
line, the facts card (the bill, this month's interest, what is owed after it, the yearly
rate, and the minimum-only months, total and interest of the bill's balance, as worked
example 7 counts them) with the (i) on «det minste» and its sheet, and the options
possible now with what each does. The amounts are the stored bill's, so purchases later
in the month don't move them; the yearly rate and the minimum-only payoff read the pinned
config's card rate (AD-6), which stays the same for the whole life. The scene's alt text
is the event screen's (`event` kind, T-020), as every month's event scene has it. It is
null with no warning open.

Every figure is formatted by `format_kroner` or `format_percent`; the texts are `credit`
library texts with no placeholders, and the ranges' hint and error are engine constants
as the bank's transfer has them. `locked` is the turn lock: a life that is over, the
setup steps, or (for the payment choice, which applies from the next bill) month 60.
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
from app.features.credit.engine.rules import Payoff, fixed_min, minimum_only
from app.features.credit.engine.section import Card, CardBill, CardMode
from app.features.credit.engine.warning import (
    WarningOption,
    WarningReason,
    left_after,
    open_warning,
    options,
    reason,
)
from app.shared.engine import ledger
from app.shared.engine.content_model import ConfigVersion, LibraryVersion, LifeGoal
from app.shared.engine.context import ViewContext
from app.shared.engine.format import format_kroner, format_percent, format_signed_kroner, render
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.results import ResultsSection
from app.shared.engine.state import LAST_MONTH, GameCore, section
from app.shared.engine.unlocks import is_open
from app.shared.engine.view import MonthSummaryRow, OutcomeView

CREDIT_TEXTS = "credit"
# The month summary's row of declined card payments (`hub_summary`, Story 7.2).
DECLINED_ROW_ID = "credit.declined"
TEASER_TEXTS = "teaser"
MODES: tuple[CardMode, ...] = ("full", "minimum", "fixed")

RANGE_HINT = "Fra {min} til {max}"
FIXED_HINT = "Fra {min} til {max}, i hele hundrelapper"
RANGE_ERROR = "Velg et beløp fra {min} til {max}."
FIXED_ERROR = "Velg et beløp fra {min} til {max}, i hele hundrelapper."
PAYOFF_TEXT = "{months}, {total} i alt, {interest} i renter"
LOCKED_ENDED = "Livet er ferdig, så du kan ikke gjøre endringer på kortet."
LOCKED_SETUP = "Du kan få kredittkort når oppstarten er ferdig."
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
    # Why the switch can't be sent: the turn lock; None while it can.
    locked_reason: str | None


class CardResultView(BaseModel):
    """The card's lines for one result of the open month (surface 13, Story 7.2): paid
    with the card, or the card declined and the accounts paid."""

    result_id: str
    outcomes: list[OutcomeView]


class CardWarningInfoView(BaseModel):
    """The (i) on «det minste» and its sheet: the button's label, the title and the text."""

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


class CreditPart(BaseModel):
    """The card: its offer before it is taken, the panel after; both None before 18."""

    offer: CardOfferView | None = None
    card: CardView | None = None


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
    return CardUseView(
        label=_text(library, "use.label"),
        on=card.use_on,
        sub=_text(library, "use.on" if card.use_on else "use.off"),
        full_note=_text(library, "use.full") if room == 0 else None,
        locked_reason=turn,
    )


def _results(state: BaseModel, library: LibraryVersion) -> list[CardResultView]:
    """Each open-month result whose choice paid on the card or was declined by it."""
    entries = section(state, LedgerSection).entries
    views: list[CardResultView] = []
    for result in section(state, ResultsSection).entries:
        cause = ledger.choice_cause(result.choice)
        mine = [entry for entry in entries if entry.cause == cause]
        outcomes: list[OutcomeView] = []
        if any(entry.source == "card" for entry in mine):
            outcomes.append(OutcomeView(direction="same", text=_text(library, "result.on_card")))
        if any(entry.card_declined for entry in mine):
            outcomes.append(OutcomeView(direction="same", text=_text(library, "result.declined")))
        if outcomes:
            views.append(CardResultView(result_id=result.id, outcomes=outcomes))
    return views


# The words under each option: what it does, or when it lands (`credit` texts).
_OPTION_SUBS: dict[WarningOption, str | None] = {
    "pay_full": "applies",
    "use_off": "use.off",
    "nothing": None,
}
_EVENT_TEXTS = "event"


def _warning(
    state: BaseModel,
    vctx: ViewContext,
    library: LibraryVersion,
    config: ConfigVersion,
    bill: CardBill,
    month: int,
) -> CardWarningView:
    why = reason(bill)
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
    shown = options(state, bill, month)
    return CardWarningView(
        reason=why,
        heading=_text(library, f"warning.{why}"),
        teaching=_text(library, "warning.teaching"),
        rows=[
            CardWarningRowView(key=key, label=label, value=value, info=info)
            for key, label, value, info in rows
        ],
        info=CardWarningInfoView(
            label=_text(library, "warning.info_label"),
            title=_text(library, "mode.minimum"),
            text=_text(library, "warning.info"),
        ),
        options=[
            CardWarningOptionView(
                option=option,
                text=_text(library, f"warning.{option}"),
                sub=_text(library, sub) if (sub := _OPTION_SUBS[option]) else None,
            )
            for option in shown
        ],
        scene_alt=render(library.text(_EVENT_TEXTS, "scene_alt").text, {"nickname": vctx.nickname}),
        marker=vctx.nickname,
    )


def build_declined_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """«Kortet ble avvist» in the month summary when the card declined a card-payable
    everyday cost this month and the accounts paid it; none otherwise. An event purchase
    says it on its result screen instead (`_results`). A planned activity is paid in the
    continue that closes its month, so its entry is gone when the next month opens: the
    row can't show it (an open point of Story 7.2)."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    entries = section(state, LedgerSection).entries
    if not any(entry.card_declined and entry.part == "costs" for entry in entries):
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
        results=_results(state, library),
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


def build_credit(vctx: ViewContext) -> CreditPart | None:
    """The card's offer or panel; null with no playthrough."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    card = credit_section(state).card
    if card is not None:
        return CreditPart(card=_card(state, vctx, library, config, card))
    month = section(state, GameCore).current_month
    goal = cast("LifeGoal | None", vctx.facts.get("life_goal"))
    if not is_open(config, CREDIT_CARD, month, goal):
        return CreditPart()
    return CreditPart(offer=_offer(state, vctx, library, config))
