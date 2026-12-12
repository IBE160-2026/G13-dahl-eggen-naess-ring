"""The card bill (rule 5, FR-26, FR-45, Story 7.1): the `debt` month step. Pure.

It runs at the `debt` slot when month M opens (rule 1: after the unexpected expense,
before savings interest), for a card taken before M. `B` is the card balance then; with
`B` at 0 there is no bill, and the missed months start again from 0. `money` is what the
current account and savings hold (`ledger.money_for_choices`): the bill never takes the
current account below 0 (FR-45's row `card`).

- **Paid in full:** when the payment choice asks for the whole balance (`full`, or a fixed
  amount at or above `B`) and `money` covers it, `B` is paid with no interest.
- **Otherwise** the month's interest is charged first on the whole balance
  (`system:card_interest`), `B' = B + interest`, and the minimum is rule 5's
  (`rules.minimum`). The choice asks for `B'` (`full`, or fixed at or above `B`), the
  minimum plus the overdue amount (`minimum`), or the larger of the fixed amount and the
  minimum plus the overdue amount (`fixed`, so the setting alone never misses a minimum),
  never more than `B'`; the accounts pay what they can of it (`system:card_bill`).
- **Overdue:** the payment covers the old overdue amount first; what it leaves of this
  month's minimum unpaid is added to the overdue amount (never more than is left on the
  card) and makes the month missed. Missed months count up while bills miss in a row and
  go back to 0 on a bill that doesn't.

**Paid down** (A-21, #414): the card's `paid_down` mark (a payment outside the bill left it
at 0 since the last bill) is copied to the bill as `fresh` and cleared, so the card warning
reads it once; with no bill (nothing owed) it is cleared too.

Each bill is stored as a `CardBill`. A month step never refuses.
"""

from pydantic import BaseModel

from app.features.credit.engine.card import card_balance, credit_section
from app.features.credit.engine.rules import minimum, monthly_interest
from app.features.credit.engine.section import Card, CardBill
from app.shared.engine import ledger
from app.shared.engine.context import KernelContext
from app.shared.engine.state import with_section

CARD_INTEREST_CAUSE = ledger.system_cause("card_interest")
CARD_BILL_CAUSE = ledger.system_cause("card_bill")


def _wants_all(card: Card, balance: int) -> bool:
    """Whether the choice asks for the whole balance before interest."""
    payment = card.payment
    if payment.mode == "full":
        return True
    return payment.mode == "fixed" and (payment.amount or 0) >= balance


def _pay[S: BaseModel](state: S, amount: int) -> S:
    if not amount:
        return state
    return ledger.pay(
        state, amount, cause=CARD_BILL_CAUSE, flow_class="internal", part="transfer", row="card"
    )


def apply_card_bill[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """Pays the card's bill for `month` by its payment choice, and records it."""
    credit = credit_section(state)
    card = credit.card
    if card is None or card.taken_month >= month:
        return state
    balance = card_balance(state)
    if balance <= 0:
        if card.missed_months or card.overdue or card.paid_down:
            card = card.model_copy(update={"missed_months": 0, "overdue": 0, "paid_down": False})
            return with_section(state, credit.model_copy(update={"card": card}))
        return state
    fresh = card.paid_down
    money = ledger.money_for_choices(state)
    if _wants_all(card, balance) and money >= balance:
        state = _pay(state, balance)
        bill = CardBill(
            month=month,
            balance=balance,
            interest=0,
            minimum=0,
            due=balance,
            paid=balance,
            missed=False,
            fresh=fresh,
        )
        card = card.model_copy(update={"overdue": 0, "missed_months": 0, "paid_down": False})
    else:
        interest = monthly_interest(ctx.config, balance)
        if interest:
            state = ledger.charge_interest(state, interest, debt="card", cause=CARD_INTEREST_CAUSE)
        after = balance + interest
        least = minimum(ctx.config, balance, after)
        owed = least + card.overdue
        if _wants_all(card, balance):
            due = after
        elif card.payment.mode == "fixed":
            due = max(card.payment.amount or 0, owed)
        else:
            due = owed
        due = min(due, after)
        paid = min(due, money)
        state = _pay(state, paid)
        old_paid = min(paid, card.overdue)
        # A bill that pays the whole balance never misses, even when the overdue amount and
        # the minimum together asked for more than was left on the card.
        shortfall = 0 if paid >= after else max(least - (paid - old_paid), 0)
        overdue = min(card.overdue - old_paid + shortfall, after - paid)
        missed = shortfall > 0
        bill = CardBill(
            month=month,
            balance=balance,
            interest=interest,
            minimum=least,
            due=due,
            paid=paid,
            missed=missed,
            fresh=fresh,
        )
        card = card.model_copy(
            update={
                "overdue": overdue,
                "missed_months": card.missed_months + 1 if missed else 0,
                "paid_down": False,
            }
        )
    credit = credit_section(state)
    return with_section(
        state, credit.model_copy(update={"card": card, "bills": (*credit.bills, bill)})
    )
