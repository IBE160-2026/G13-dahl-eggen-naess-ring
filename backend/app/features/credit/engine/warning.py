"""The card warning (FR-31, FR-46a, FR-46c, rule 5, worked examples 7 and 7b, Story 7.6).
Pure.

**When it comes.** In month M when M's bill left something owed (it wasn't paid in full:
`paid < balance + interest`), and month M-1 had no bill (no balance at its debt step) or a
bill that left nothing, or the card was paid to 0 outside the bill since then (M's bill is
`fresh`: «Betal ekstra», the crisis month's overdue payment or the payment plan, #414). So
it is the month interest starts, it comes back each time interest starts again (A-21), and
a bill not paid in full right after another, with no payoff to 0 between, brings none.
`propose_card_warning` proposes it under the selection kind `card_warning`, first in
`EVENT_ORDER`: the kernel's step takes it as it is, in any month, so it is the month's
event (a quiet month turns active, FR-46a) and is shown before the next interest charge,
the next month's debt step. It adds no fact and no trigger, so it never starts a crisis.

**Why.** `couldnt` when the accounts paid less than the payment choice asked (worked
example 7: the whole bill, 4 000 of 6 000 kr), else `chose` (7b: the minimum).

**Options**, only when possible: `pay_full` (the reason is `chose` and the month isn't 60,
since the bill then switches to the whole balance from the next bill), `use_off` (card use
is on: it turns off now), `nothing` (always) and `ask_family` (Story 7.4: as in a crisis,
FR-32, whenever there is something to ask for and the month isn't 60, since a loan's
instalments start the month after). Extra shifts (Story 6.6) and selling (Story 8.3) are
added by the stories that build them.

**The answer** `answer_card_warning{option}` refuses `wrong_step` while the start's setup
steps are open or the month's open event is a library event, `already_chosen` when no
event is open (answered, or the month has none), and `invalid_option` for an option not
offered now. It records the month's real choice as an `event` record (`event_id`
`card_warning`, `option` the index in `WARNING_OPTIONS`, no wellbeing), which closes the
warning (`selection.open_event`), and changes the card with no money: the payment choice
(never a choice of its own, AD-9) or card use. No library event has the id: `year` leaves
the record out of the ending's ranking, and `explain` reaches records only through money
causes, which it has none of. Null, an omitted or an unknown option is
`422 invalid_input` at the request.

**Asking family** (Story 7.4, FR-27) is never the warning's answer: `ask_family` asks for
what the bill left owed, over config's `family_loan_months`, and the warning stays open
with family's answer under the option. An answer with money moves it at once (a loan paid
out, or a gift) under `system:family`, since no choice record names it (the warning's
record would point at an id no library has, and «Hvorfor?» and the ending look choices up
by id). Asking again shows the stored answer and moves nothing; then the player answers
the warning with one of the other options.
"""

from typing import Literal

from pydantic import BaseModel

from app.features.credit.engine.card import credit_section
from app.features.credit.engine.family import FAMILY_CAUSE, ask, take_money
from app.features.credit.engine.section import CardBill, CardPayment
from app.shared.engine.actions import ActionModel
from app.shared.engine.choices import record_choice
from app.shared.engine.context import KernelContext
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import CARD_WARNING, Candidate, open_event
from app.shared.engine.state import LAST_MONTH, GameCore, section, with_section

# The stored item of the month's event (AD-8): the warning's words are `credit` library
# texts, so there is no event item; the id is the selection kind's, which `life` reads to
# tell the warning from a library event, and the version is the warning's own.
WARNING_ID = CARD_WARNING
WARNING_VERSION = 1

WarningReason = Literal["couldnt", "chose"]
WarningOption = Literal["pay_full", "use_off", "nothing", "ask_family"]
# The record's `option` is the index in this list, whichever options were shown. Asking
# family is never recorded (it doesn't answer the warning), so its index is never stored.
WARNING_OPTIONS: tuple[WarningOption, ...] = ("pay_full", "use_off", "nothing", "ask_family")


class AnswerCardWarningAction(ActionModel):
    """Answer the month's card warning with `option`."""

    type: Literal["answer_card_warning"]
    option: WarningOption


def left_after(bill: CardBill) -> int:
    """What the bill left owed: its balance plus the interest it charged, less what it paid."""
    return bill.balance + bill.interest - bill.paid


def _bill(state: BaseModel, month: int) -> CardBill | None:
    return next((bill for bill in credit_section(state).bills if bill.month == month), None)


def warning_bill(state: BaseModel, month: int) -> CardBill | None:
    """Month `month`'s bill when the card warning is due in it, else None."""
    bill = _bill(state, month)
    if bill is None or left_after(bill) <= 0:
        return None
    before = _bill(state, month - 1)
    if before is not None and left_after(before) > 0 and not bill.fresh:
        return None
    return bill


def reason(bill: CardBill) -> WarningReason:
    """`couldnt` when the accounts paid less than the payment choice asked, else `chose`."""
    return "couldnt" if bill.paid < bill.due else "chose"


def family_need(state: BaseModel, bill: CardBill) -> int:
    """What asking family asks for: what the bill left owed, or less when the card has been
    paid down since (an extra payment in the same month), never below 0."""
    owed = section(state, LedgerSection).card.amount
    return max(min(left_after(bill), owed), 0)


def options(state: BaseModel, bill: CardBill, month: int) -> list[WarningOption]:
    """The options possible now, in the order shown: `nothing` last."""
    card = credit_section(state).card
    shown: list[WarningOption] = []
    if reason(bill) == "chose" and month < LAST_MONTH:
        if card is not None and card.payment.mode != "full":
            shown.append("pay_full")
    if card is not None and card.use_on:
        shown.append("use_off")
    if month < LAST_MONTH and family_need(state, bill) > 0:
        shown.append("ask_family")
    shown.append("nothing")
    return shown


def propose_card_warning(state: BaseModel, ctx: KernelContext, month: int) -> list[Candidate]:
    """The card warning as `month`'s event when it is due (FR-31), else nothing."""
    if warning_bill(state, month) is None:
        return []
    return [Candidate(id=WARNING_ID, version=WARNING_VERSION)]


def open_warning(state: BaseModel) -> CardBill | None:
    """The bill of the open month while its card warning waits for an answer, else None.
    The warning was proposed from that bill and bills are never removed, so an open warning
    without one is a broken state: it fails loudly instead of locking the month."""
    stored = open_event(state)
    if stored is None or stored.id != WARNING_ID:
        return None
    month = section(state, GameCore).current_month
    bill = _bill(state, month)
    if bill is None:
        raise ValueError(f"the card warning is open in month {month}, which has no card bill")
    return bill


def apply_answer_card_warning[S: BaseModel](
    state: S, action: AnswerCardWarningAction, ctx: KernelContext
) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    stored = open_event(state)
    if stored is not None and stored.id != WARNING_ID:
        # The month's event is a library event, answered with `event_choice`.
        raise ActionRefused("wrong_step")
    bill = open_warning(state)
    if bill is None:
        raise ActionRefused("already_chosen")
    month = section(state, GameCore).current_month
    if action.option not in options(state, bill, month):
        raise ActionRefused("invalid_option")

    # Every refusal is above; the writes follow.
    if action.option == "ask_family":
        state, answer = ask(
            state,
            ctx,
            source=WARNING_ID,
            need=family_need(state, bill),
            months=ctx.config.figures.family_loan_months.value,
        )
        return take_money(state, answer, FAMILY_CAUSE)
    state, _ = record_choice(
        state,
        month=month,
        event_id=WARNING_ID,
        event_version=WARNING_VERSION,
        option=WARNING_OPTIONS.index(action.option),
        stress=0,
        social=0,
    )
    credit = credit_section(state)
    card = credit.card
    if card is None or action.option == "nothing":
        return state
    if action.option == "pay_full":
        card = card.model_copy(update={"payment": CardPayment(mode="full")})
    else:
        card = card.model_copy(update={"use_on": False})
    return with_section(state, credit.model_copy(update={"card": card}))
