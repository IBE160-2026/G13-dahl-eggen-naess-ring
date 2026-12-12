"""Taking the card, choosing how its bill is paid, and paying extra (FR-26, FR-45, rule 5,
rule 6, NFR-7, Story 7.1). Pure.

Every handler refuses before anything changes, in this order (NFR-7, AD-13):

- `take_card{payment}`: `wrong_step` while the start's setup steps are open;
  `invalid_option` when the FR-18 row `credit_card` isn't open (before month 37, the
  month the player turns 18: rule 6); `card_held` when a card was taken this
  playthrough (one card, FR-48); `no_steady_wage` when the last three months didn't each
  pay a wage (the fact `steady_monthly_wage`, rule 8); then the payment's amount codes.
  It records a choice of kind `option` (`event_id` `credit_card`, the item's version, 0
  with no item; no wellbeing; never the month's real choice), as taking a job does, and
  stores the card with config's `card_limit`. Its effect is now: the first bill is the
  next month's debt step.
- `set_card_payment{payment}`: `wrong_step`, `no_card`, then the payment's amount codes.
  It stores the choice at once; the open month's bill has already run, so it applies
  from the next bill (FR-26). No choice record (AD-9: the payment mode is never a choice).
- `pay_card{amount}` (an extra payment): `wrong_step`, `no_card`, `amount_not_whole` for
  any float, `amount_not_positive` for 0 or below, `amount_out_of_range` above the lower
  of the balance and what the current account and savings hold. It pays at once by FR-45's
  row `card` under `system:card_payment`, covering the overdue amount first; once nothing
  is overdue the missed months start again from 0. This month's interest stays. A payment
  that leaves nothing owed marks the card `paid_down` (A-21, #414: the card warning then
  comes again when interest starts again).
- `set_card_use{on}` («Bruk kortet», Story 7.2): `wrong_step`, then `no_card`, then
  `card_blocked` (Story 7.8) for turning it on while a payment plan runs (turning it off is
  allowed). It turns card use on or off at once (FR-26: «at any time»), so the next
  purchase is paid the new way; no choice record and no money (AD-9: the card switch is
  never a choice). `on` is a strict boolean: null or omitted is `422 invalid_input` at the
  request.

A payment choice is `{mode: "full"}`, `{mode: "minimum"}` or `{mode: "fixed", amount}`; a
fixed choice without an amount is refused by request validation (`422 invalid_input`). A
fixed amount refuses `amount_not_whole`, `amount_not_positive`, `amount_out_of_range`
(below `rules.fixed_min` or above the card's limit, #163) and then `amount_not_in_steps`
(not a multiple of `card_fixed_step`). The pipeline refuses a life that isn't active
(`game_ended`) before any handler.
"""

from typing import Annotated, Literal, cast

from pydantic import BaseModel, Field, StrictBool, StrictFloat, StrictInt

from app.features.credit.engine.rules import fixed_min
from app.features.credit.engine.section import Card, CardPayment, CreditSection
from app.shared.engine import ledger
from app.shared.engine.actions import ActionModel
from app.shared.engine.choices import record_choice
from app.shared.engine.content_model import LifeGoal, UnlockOption
from app.shared.engine.context import KernelContext
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, section, with_section
from app.shared.engine.unlocks import require_open

CREDIT_CARD: UnlockOption = "credit_card"
# The system causes of the card's money (AD-9: payments are never choices).
CARD_PAYMENT_CAUSE = ledger.system_cause("card_payment")
# The extra payment's smallest amount and step, in kroner (UX-DR44).
EXTRA_MIN = 1
EXTRA_STEP = 1


class FullPayment(ActionModel):
    """Pay the whole balance each month."""

    mode: Literal["full"]


class MinimumPayment(ActionModel):
    """Pay the minimum each month."""

    mode: Literal["minimum"]


class FixedPayment(ActionModel):
    """Pay a fixed amount each month, at least the minimum."""

    mode: Literal["fixed"]
    amount: StrictInt | StrictFloat


PaymentChoice = Annotated[FullPayment | MinimumPayment | FixedPayment, Field(discriminator="mode")]


class TakeCardAction(ActionModel):
    """Take the credit card now, with how its bill is paid."""

    type: Literal["take_card"]
    payment: PaymentChoice


class SetCardPaymentAction(ActionModel):
    """Change how the card's bill is paid, from the next bill."""

    type: Literal["set_card_payment"]
    payment: PaymentChoice


class PayCardAction(ActionModel):
    """Pay `amount` kroner extra on the card now."""

    type: Literal["pay_card"]
    amount: StrictInt | StrictFloat


class SetCardUseAction(ActionModel):
    """Turn card use («Bruk kortet») on or off now."""

    type: Literal["set_card_use"]
    on: StrictBool


def credit_section(state: BaseModel) -> CreditSection:
    return section(state, CreditSection)


def card_balance(state: BaseModel) -> int:
    """What the card owes now, in kroner (the ledger's balance)."""
    return section(state, LedgerSection).card.amount


def marked_paid_down(state: BaseModel, card: Card) -> Card:
    """`card` marked `paid_down` when a payment outside the bill has left the ledger's card
    balance at 0 (A-21, #414): the next bill is then the first after one that left nothing,
    so the card warning comes again when interest starts again."""
    if card_balance(state) > 0:
        return card
    return card.model_copy(update={"paid_down": True})


def extra_max(state: BaseModel) -> int:
    """The most an extra payment can be: the lower of the balance and what the current
    account and savings hold (FR-45, FR-26, #123)."""
    return min(card_balance(state), ledger.money_for_choices(state))


def _whole(amount: int | float) -> int:
    """The amount as whole kroner, refusing a float or 0 and below (AD-13's order)."""
    if isinstance(amount, float):
        raise ActionRefused("amount_not_whole")
    if amount < 1:
        raise ActionRefused("amount_not_positive")
    return amount


def checked_payment(
    state: BaseModel, payment: BaseModel, ctx: KernelContext, limit: int
) -> CardPayment:
    """The payment choice as stored, or the amount refusal of a fixed one."""
    if isinstance(payment, FixedPayment):
        amount = _whole(payment.amount)
        if not fixed_min(ctx.config, card_balance(state)) <= amount <= limit:
            raise ActionRefused("amount_out_of_range")
        if amount % ctx.config.figures.card_fixed_step.value:
            raise ActionRefused("amount_not_in_steps")
        return CardPayment(mode="fixed", amount=amount)
    mode = cast("FullPayment | MinimumPayment", payment).mode
    return CardPayment(mode=mode)


def apply_take_card[S: BaseModel](state: S, action: TakeCardAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    month = section(state, GameCore).current_month
    goal = cast("LifeGoal | None", ctx.facts.get("life_goal"))
    require_open(ctx.config, CREDIT_CARD, month, goal)
    if credit_section(state).card is not None:
        raise ActionRefused("card_held")
    if ctx.facts.get("steady_monthly_wage") is None:
        raise ActionRefused("no_steady_wage")
    limit = ctx.config.figures.card_limit.value
    payment = checked_payment(state, action.payment, ctx, limit)

    # Every refusal is above; the writes follow.
    item = ctx.content.options.get(CREDIT_CARD)
    state, seq = record_choice(
        state,
        month=month,
        event_id=CREDIT_CARD,
        event_version=item.version if item is not None else 0,
        option=0,
        stress=0,
        social=0,
        kind="option",
    )
    card = Card(taken_month=month, limit=limit, payment=payment, choice_seq=seq)
    return with_section(state, credit_section(state).model_copy(update={"card": card}))


def apply_set_card_payment[S: BaseModel](
    state: S, action: SetCardPaymentAction, ctx: KernelContext
) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    credit = credit_section(state)
    if credit.card is None:
        raise ActionRefused("no_card")
    payment = checked_payment(state, action.payment, ctx, credit.card.limit)
    card = credit.card.model_copy(update={"payment": payment})
    return with_section(state, credit.model_copy(update={"card": card}))


def apply_pay_card[S: BaseModel](state: S, action: PayCardAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    credit = credit_section(state)
    if credit.card is None:
        raise ActionRefused("no_card")
    amount = _whole(action.amount)
    if amount > extra_max(state):
        raise ActionRefused("amount_out_of_range")

    state = ledger.pay(
        state,
        amount,
        cause=CARD_PAYMENT_CAUSE,
        flow_class="internal",
        part="transfer",
        row="card",
    )
    overdue = max(credit.card.overdue - amount, 0)
    missed = credit.card.missed_months if overdue else 0
    card = credit.card.model_copy(update={"overdue": overdue, "missed_months": missed})
    card = marked_paid_down(state, card)
    return with_section(state, credit_section(state).model_copy(update={"card": card}))


def apply_set_card_use[S: BaseModel](state: S, action: SetCardUseAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    credit = credit_section(state)
    if credit.card is None:
        raise ActionRefused("no_card")
    if action.on and credit.plan is not None:
        # Rule 15: the card is blocked until the payment plan is paid (Story 7.8).
        raise ActionRefused("card_blocked")
    card = credit.card.model_copy(update={"use_on": action.on})
    return with_section(state, credit.model_copy(update={"card": card}))
