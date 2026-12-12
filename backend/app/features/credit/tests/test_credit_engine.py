"""The `credit` slice (Story 7.1, rule 5, FR-19, FR-26, FR-45): the bill, taking the card,
the payment choice, the extra payment, the facts and the `credit` view part, row by row of
the spec's I/O matrix, on a test kernel.

The slice reads the setup (`gift_done`), the life goal and the steady wage only as facts
(AD-16); the test kernel's stub slice provides them from its own section. Month 37 is the
first at 18, when the card's row opens.
"""

import uuid
from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from app.features.credit import contrib
from app.features.credit.engine.card import (
    PayCardAction,
    SetCardPaymentAction,
    SetCardUseAction,
    TakeCardAction,
)
from app.features.credit.engine.rules import (
    fixed_min,
    minimum,
    minimum_only,
    monthly_interest,
)
from app.features.credit.engine.section import Card, CardPayment, CreditSection
from app.features.credit.engine.view import LOCKED_LAST_MONTH, LOCKED_SETUP, payoff_text
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import ContentSet
from app.shared.engine.facts import merged_facts
from app.shared.engine.goals import debt
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection, system_cause
from app.shared.engine.pipeline import apply, upcoming_costs
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import config, content_set, library

SEED = 7
CONFIG = config()
NBSP = "\u00a0"
INTEREST = system_cause("card_interest")
BILL = system_cause("card_bill")
EXTRA = system_cause("card_payment")


class Stub(BaseModel):
    """The stub slice's section: the facts other slices provide."""

    model_config = ConfigDict(frozen=True)
    gift_done: bool = True
    wage: int | None = 8000
    # The 3-month average wage (Story 7.3's loan cap), whole kroner.
    average: int = 0


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("credit")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("gift_done", 90, lambda state: section(state, Stub).gift_done)
    builder.add_fact("life_goal", 91, lambda state: "save_big")
    builder.add_fact("steady_monthly_wage", 92, lambda state: section(state, Stub).wage)
    builder.add_fact("average_wage_3m", 93, lambda state: Fraction(section(state, Stub).average))
    return builder.build()


KERNEL = _kernel()


def _started(month: int = 37, *, current: int = 0, savings: int = 0, **stub: Any) -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = apply(
        state,
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        content_set(),
        SEED,
        KERNEL,
    )
    state = with_section(state, Stub(**stub))
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(
        state,
        book.model_copy(
            update={
                "month": month,
                "current": _balance(current),
                "savings": _balance(savings),
            }
        ),
    )


def _balance(amount: int) -> Balance:
    return Balance(amount=amount, parts={"system:wage": amount} if amount else {})


def _with_card(
    state: Any,
    owed: int,
    payment: CardPayment,
    *,
    taken: int = 36,
    overdue: int = 0,
    missed: int = 0,
) -> Any:
    book = section(state, LedgerSection)
    card = Balance(amount=owed, parts={"system:card_interest": owed} if owed else {})
    state = with_section(state, book.model_copy(update={"card": card}))
    held = Card(
        taken_month=taken,
        limit=10000,
        payment=payment,
        overdue=overdue,
        missed_months=missed,
        choice_seq=1,
    )
    return with_section(state, CreditSection(card=held))


def _apply(state: Any, action: BaseModel) -> Any:
    return apply(state, action, content_set(), SEED, KERNEL)


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return _apply(state, action)


def _refused(state: Any, action: BaseModel) -> str:
    with pytest.raises(ActionRefused) as refused:
        _apply(state, action)
    return refused.value.code


def _book(state: Any) -> LedgerSection:
    return section(state, LedgerSection)


def _credit(state: Any) -> CreditSection:
    return section(state, CreditSection)


def _take(mode: str = "full", amount: int | float | None = None) -> TakeCardAction:
    payment: dict[str, Any] = {"mode": mode} | ({"amount": amount} if amount is not None else {})
    return TakeCardAction.model_validate({"type": "take_card", "payment": payment})


def _set(mode: str, amount: int | float | None = None) -> SetCardPaymentAction:
    payment: dict[str, Any] = {"mode": mode} | ({"amount": amount} if amount is not None else {})
    return SetCardPaymentAction.model_validate({"type": "set_card_payment", "payment": payment})


def _pay(amount: int | float) -> PayCardAction:
    return PayCardAction.model_validate({"type": "pay_card", "amount": amount})


def _view(state: Any) -> Any:
    return view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1")).credit


MINIMUM = CardPayment(mode="minimum")
FULL = CardPayment(mode="full")


# --- rule 5's figures ---------------------------------------------------------------------


def test_rule_5_figures_match_the_worked_examples() -> None:
    # Worked example 7: 3 200 kr, interest 60, minimum 300 (3.5 % is 112).
    assert monthly_interest(CONFIG, 3200) == 60
    assert minimum(CONFIG, 3200, 3260) == 300
    # 9 314 kr: the minimum is 3.5 % rounded, 326 kr.
    assert minimum(CONFIG, 9314, 9314) == 326
    # The minimum never asks for more than the whole balance after interest.
    assert minimum(CONFIG, 200, 204) == 204
    # Minimum-only payoffs: worked examples 4 and 12, and the spec's other rows.
    assert minimum_only(CONFIG, 3200)[:2] == (13, 3606)
    assert minimum_only(CONFIG, 10000) == (51, 15508, 5508)
    assert minimum_only(CONFIG, 6000)[1:] == (7599, 1599)
    assert minimum_only(CONFIG, 3000)[1:] == (3357, 357)
    assert minimum_only(CONFIG, 0) == (0, 0, 0)


def test_the_fixed_amounts_lowest_value_rounds_the_minimum_up_to_a_step() -> None:
    # #163: 10 943 kr gives 383 kr, so 400 kr; nothing owed gives one step.
    assert fixed_min(CONFIG, 10943) == 400
    assert fixed_min(CONFIG, 3200) == 300
    assert fixed_min(CONFIG, 0) == 100


# --- the bill -----------------------------------------------------------------------------


def test_the_minimum_on_3200() -> None:
    state = _with_card(_started(37, current=5000), 3200, MINIMUM)
    after = _continue(state)
    book = _book(after)
    # Interest 60 first, then the 300 minimum: 3 200 + 60 − 300 = 2 960.
    assert book.card.amount == 2960
    assert book.current.amount == 4700
    bill = _credit(after).bills[-1]
    assert (bill.month, bill.balance, bill.interest, bill.minimum, bill.due, bill.paid) == (
        38,
        3200,
        60,
        300,
        300,
        300,
    )
    assert not bill.missed
    # The open month's entries: the interest first, then the bill.
    causes = [e.cause for e in book.entries if e.cause in (INTEREST, BILL)]
    assert causes == [INTEREST, BILL]
    assert cause_link_errors(after) == []


def test_full_payment_pays_the_balance_with_no_interest() -> None:
    state = _with_card(_started(37, current=5000), 3200, FULL)
    after = _continue(state)
    assert (_book(after).card.amount, _book(after).current.amount) == (0, 1800)
    bill = _credit(after).bills[-1]
    assert (bill.interest, bill.paid, bill.missed) == (0, 3200, False)
    assert [e.cause for e in _book(after).entries if e.cause in (INTEREST, BILL)] == [BILL]


def test_worked_example_7_full_payment_without_the_money_pays_what_it_can() -> None:
    # Worked example 7: 4 000 kr there, 6 000 owed: interest 113, pays 4 000.
    state = _with_card(_started(37, current=4000), 6000, FULL)
    after = _continue(state)
    bill = _credit(after).bills[-1]
    assert (bill.interest, bill.paid, bill.missed) == (113, 4000, False)
    assert _book(after).card.amount == 2113
    assert _book(after).current.amount == 0


def test_savings_cover_the_bill() -> None:
    state = _with_card(_started(37, current=100, savings=1000), 3200, MINIMUM)
    after = _continue(state)
    assert (_book(after).current.amount, _book(after).savings.amount) == (0, 800)
    assert _credit(after).bills[-1].paid == 300


def test_a_fixed_amount_pays_it_and_never_less_than_the_minimum() -> None:
    state = _with_card(_started(37, current=5000), 3200, CardPayment(mode="fixed", amount=500))
    after = _continue(state)
    bill = _credit(after).bills[-1]
    assert (bill.interest, bill.due, bill.paid) == (60, 500, 500)
    assert _book(after).card.amount == 2760
    # A fixed amount at or above the balance pays it all, with no interest.
    state = _with_card(_started(37, current=5000), 300, CardPayment(mode="fixed", amount=500))
    after = _continue(state)
    assert (_credit(after).bills[-1].interest, _book(after).card.amount) == (0, 0)


def test_a_missed_minimum_becomes_overdue_and_counts_months() -> None:
    state = _with_card(_started(37, current=100), 3200, MINIMUM)
    after = _continue(state)
    card = _credit(after).card
    assert card is not None
    bill = _credit(after).bills[-1]
    # 100 kr paid of the 300 minimum: 200 overdue, one missed month.
    assert (bill.paid, bill.missed, card.overdue, card.missed_months) == (100, True, 200, 1)
    facts = merged_facts(after, KERNEL)
    assert facts["card_minimum_missed_months"] == 1
    assert facts["has_card"] is True
    # The next bill asks for the overdue amount and the minimum; nothing there, missed again.
    after = _continue(after)
    card = _credit(after).card
    assert card is not None
    assert card.missed_months == 2
    assert card.overdue == 200 + 300
    assert merged_facts(after, KERNEL)["card_minimum_missed_months"] == 2


def test_no_bill_with_nothing_owed_or_a_card_taken_this_month() -> None:
    state = _with_card(_started(37, current=5000), 0, MINIMUM)
    assert _credit(_continue(state)).bills == ()
    state = _with_card(_started(37, current=5000), 3200, MINIMUM, taken=38)
    assert _credit(_continue(state)).bills == ()


# --- taking the card ----------------------------------------------------------------------


def test_take_card_in_month_37_with_a_steady_wage() -> None:
    state = _started(37, current=5000)
    taken = _apply(state, _take("minimum"))
    card = _credit(taken).card
    assert card is not None
    assert (card.taken_month, card.limit, card.payment.mode) == (37, 10000, "minimum")
    record = section(taken, ChoicesSection).records[-1]
    assert (record.seq, record.kind, record.event_id) == (card.choice_seq, "option", "credit_card")
    assert merged_facts(taken, KERNEL)["has_card"] is True
    assert debt(taken) == 0
    # The open month didn't move: taking the card is now.
    assert section(taken, GameCore).current_month == 37


def test_take_card_refusals_in_order() -> None:
    assert _refused(_started(37, gift_done=False, wage=None), _take()) == "wrong_step"
    assert _refused(_started(36, wage=None), _take()) == "invalid_option"
    held = _with_card(_started(37), 0, MINIMUM)
    assert _refused(held, _take()) == "card_held"
    assert _refused(_started(37, wage=None), _take("fixed", 50)) == "no_steady_wage"
    state = _started(37)
    assert _refused(state, _take("fixed", 300.5)) == "amount_not_whole"
    assert _refused(state, _take("fixed", 0)) == "amount_not_positive"
    assert _refused(state, _take("fixed", 50)) == "amount_out_of_range"
    assert _refused(state, _take("fixed", 10100)) == "amount_out_of_range"
    assert _refused(state, _take("fixed", 150)) == "amount_not_in_steps"
    assert _credit(_apply(state, _take("fixed", 10000))).card is not None


def test_a_fixed_payment_needs_an_amount() -> None:
    with pytest.raises(ValidationError):
        TakeCardAction.model_validate({"type": "take_card", "payment": {"mode": "fixed"}})


# --- the payment choice and the extra payment ---------------------------------------------


def test_set_card_payment_applies_from_the_next_bill() -> None:
    state = _with_card(_started(37, current=5000), 3200, FULL)
    changed = _apply(state, _set("fixed", 400))
    card = _credit(changed).card
    assert card is not None
    assert card.payment == CardPayment(mode="fixed", amount=400)
    # It is a turn-ending action (starts next month), and no choice record.
    assert section(changed, ChoicesSection) == section(state, ChoicesSection)
    assert _refused(state, _set("fixed", 200)) == "amount_out_of_range"
    assert _refused(state, _set("fixed", 450)) == "amount_not_in_steps"
    assert _refused(_started(37), _set("full")) == "no_card"
    assert _refused(_started(37, gift_done=False), _set("full")) == "wrong_step"


def test_pay_card_pays_now_and_covers_the_overdue_amount() -> None:
    state = _with_card(_started(37, current=1000), 3200, MINIMUM, overdue=200, missed=2)
    paid = _apply(state, _pay(250))
    book = _book(paid)
    assert (book.card.amount, book.current.amount) == (2950, 750)
    assert book.entries[-1].cause == EXTRA
    card = _credit(paid).card
    assert card is not None
    assert (card.overdue, card.missed_months) == (0, 0)
    assert cause_link_errors(paid) == []


def test_pay_card_refusals_in_order() -> None:
    state = _with_card(_started(37, current=1000), 3200, MINIMUM)
    assert _refused(_started(37), _pay(100)) == "no_card"
    assert _refused(state, _pay(10.5)) == "amount_not_whole"
    assert _refused(state, _pay(0)) == "amount_not_positive"
    # Above what the accounts hold (1 000), and above the balance.
    assert _refused(state, _pay(1001)) == "amount_out_of_range"
    rich = _with_card(_started(37, current=9000), 3200, MINIMUM)
    assert _refused(rich, _pay(3201)) == "amount_out_of_range"
    assert _book(_apply(rich, _pay(3200))).card.amount == 0


# --- the view -----------------------------------------------------------------------------


def test_no_card_part_before_18() -> None:
    part = _view(_started(36))
    assert (part.offer, part.card) == (None, None)


def test_the_offer_from_18_shows_the_cost_of_a_full_limit() -> None:
    part = _view(_started(37))
    assert part.card is None
    offer = part.offer
    assert offer.limit == 10000
    assert offer.limit_text == f"10{NBSP}000{NBSP}kr"
    assert offer.rate_text == f"22,6{NBSP}%"
    assert offer.cost_text == f"51 måneder, 15{NBSP}508{NBSP}kr i alt, 5{NBSP}508{NBSP}kr i renter"
    assert [c.mode for c in offer.choices] == ["full", "minimum", "fixed"]
    assert (offer.fixed.min, offer.fixed.max, offer.fixed.step) == (100, 10000, 100)
    assert offer.locked_reason is None
    locked = _view(_started(37, wage=None)).offer
    assert locked.locked_reason == "Kort locked.no_steady_wage"


def test_the_card_panel_rows_and_extra_range() -> None:
    state = _with_card(_started(37, current=5000), 3200, MINIMUM)
    after = _continue(state)
    card = _view(after).card
    assert card.balance == 2960
    assert card.balance_text == f"\u22122{NBSP}960{NBSP}kr"
    assert card.sub == f"Kort account.limit 10{NBSP}000{NBSP}kr"
    values = [row.value for row in card.rows]
    assert values[0] == f"2{NBSP}960{NBSP}kr av 10{NBSP}000{NBSP}kr"
    assert values[2] == f"60{NBSP}kr"
    assert [c.current for c in card.choices] == [False, True, False]
    assert card.choices[1].figures is not None
    assert (card.extra.range.min, card.extra.range.max) == (1, 2960)
    assert card.extra.locked_reason is None
    assert card.overdue_label is None
    empty = _view(_with_card(_started(37, current=5000), 0, MINIMUM)).card
    assert empty.extra.locked_reason == "Kort locked.no_balance"
    assert empty.balance_text == f"0{NBSP}kr"


def test_a_500_fixed_amount_pays_the_700_minimum_on_20000_and_a_400_balance_in_full() -> None:
    # The story's AC (rule 5, #123): the larger of the fixed amount and the minimum.
    fixed = CardPayment(mode="fixed", amount=500)
    after = _continue(_with_card(_started(37, current=30000), 20000, fixed))
    bill = _credit(after).bills[-1]
    assert (bill.minimum, bill.due, bill.paid, bill.missed) == (700, 700, 700, False)
    after = _continue(_with_card(_started(37, current=30000), 400, fixed))
    bill = _credit(after).bills[-1]
    assert (bill.interest, bill.paid) == (0, 400)
    assert _book(after).card.amount == 0


def test_a_fixed_amount_on_10943_refuses_300_and_450_and_takes_400() -> None:
    # The story's AC (#163): the minimum is 383, so the lowest fixed amount is 400.
    state = _with_card(_started(37, current=5000), 10943, MINIMUM)
    assert _refused(state, _set("fixed", 300)) == "amount_out_of_range"
    assert _refused(state, _set("fixed", 450)) == "amount_not_in_steps"
    card = _credit(_apply(state, _set("fixed", 400))).card
    assert card is not None and card.payment == CardPayment(mode="fixed", amount=400)


def test_an_extra_payment_keeps_this_months_interest() -> None:
    after = _continue(_with_card(_started(37, current=5000), 3200, MINIMUM))
    paid = _apply(after, _pay(1000))
    assert _book(paid).card.amount == 1960
    assert _credit(paid).bills[-1].interest == 60
    assert _view(paid).card.rows[2].value == f"60{NBSP}kr"


def test_the_card_stays_when_the_wage_stops() -> None:
    state = _apply(_started(37, current=5000), _take("full"))
    state = with_section(state, Stub(wage=None))
    assert _credit(state).card is not None
    assert merged_facts(state, KERNEL)["has_card"] is True


def test_worked_example_4_3200_at_the_minimum_is_paid_off_after_13_bills() -> None:
    # Worked example 4 and F3, bill by bill through the debt step.
    state = _with_card(_started(37, current=10000), 3200, MINIMUM)
    for _ in range(14):
        state = _continue(state)
    bills = _credit(state).bills
    assert len(bills) == 13
    assert sum(bill.paid for bill in bills) == 3606
    assert _book(state).card.amount == 0
    assert not any(bill.missed for bill in bills)


def test_worked_example_7b_and_a_full_bill_on_2113() -> None:
    # Minimum on 3 000 kr: interest 57 first, then the 300 minimum.
    after = _continue(_with_card(_started(37, current=20000), 3000, MINIMUM))
    bill = _credit(after).bills[-1]
    assert (bill.interest, bill.paid) == (57, 300)
    assert _book(after).card.amount == 2757
    # The whole bill on 2 113 kr with money enough: paid, no interest.
    after = _continue(_with_card(_started(37, current=20000), 2113, FULL))
    bill = _credit(after).bills[-1]
    assert (bill.interest, bill.paid, _book(after).card.amount) == (0, 2113, 0)


def test_the_next_bill_pays_the_overdue_amount_first() -> None:
    state = _continue(_with_card(_started(37, current=100), 3200, MINIMUM))
    card = _credit(state).card
    assert card is not None and card.overdue == 200
    # Money for the next bill: the overdue 200 and the new minimum (300) are both paid.
    book = _book(state)
    state = with_section(state, book.model_copy(update={"current": _balance(5000)}))
    state = _continue(state)
    bill = _credit(state).bills[-1]
    assert (bill.due, bill.paid, bill.missed) == (500, 500, False)
    card = _credit(state).card
    assert card is not None and (card.overdue, card.missed_months) == (0, 0)
    assert merged_facts(state, KERNEL)["card_minimum_missed_months"] == 0


def test_an_extra_payment_above_the_balance_or_the_money_is_refused() -> None:
    # The matrix's row: 3 000 kr owed, 3 001 kr refused; above the money refused too.
    state = _with_card(_started(37, current=9000), 3000, MINIMUM)
    assert _refused(state, _pay(3001)) == "amount_out_of_range"
    poor = _with_card(_started(37, current=500), 3000, MINIMUM)
    assert _refused(poor, _pay(501)) == "amount_out_of_range"
    assert _book(_apply(poor, _pay(500))).card.amount == 2500


def test_refusal_order_wrong_step_before_the_row_and_card_held_before_the_wage() -> None:
    # The setup open in month 36: `wrong_step` before `invalid_option`.
    assert _refused(_started(36, gift_done=False), _take()) == "wrong_step"
    # A card held and no steady wage: `card_held` first.
    held = _with_card(_started(37, wage=None), 0, MINIMUM)
    assert _refused(held, _take()) == "card_held"
    # `pay_card` and `set_card_payment` during the setup: `wrong_step` before `no_card`.
    setup = _started(37, gift_done=False)
    assert _refused(setup, _pay(100)) == "wrong_step"
    assert _refused(setup, _set("full")) == "wrong_step"


def test_a_null_or_missing_amount_is_a_validation_error() -> None:
    for payment in ({"mode": "fixed"}, {"mode": "fixed", "amount": None}):
        with pytest.raises(ValidationError):
            TakeCardAction.model_validate({"type": "take_card", "payment": payment})
    for body in ({"type": "pay_card"}, {"type": "pay_card", "amount": None}):
        with pytest.raises(ValidationError):
            PayCardAction.model_validate(body)


def test_a_bill_that_pays_everything_never_misses() -> None:
    # 250 overdue on a 300 kr balance: the minimum (300, cut to what is left) and the
    # overdue amount ask for more than the card owes; paying all of it is no miss.
    state = _with_card(_started(37, current=5000), 300, MINIMUM, overdue=250, missed=1)
    after = _continue(state)
    bill = _credit(after).bills[-1]
    assert bill.paid == bill.balance + bill.interest
    assert bill.missed is False
    card = _credit(after).card
    assert card is not None and (card.overdue, card.missed_months) == (0, 0)


def test_the_view_shows_the_overdue_amount_and_locks_its_payment_without_money() -> None:
    poor = _view(_with_card(_started(37, current=100), 3000, MINIMUM, overdue=200)).card
    assert poor.overdue_label == "Kort overdue"
    assert poor.overdue_text == f"200{NBSP}kr"
    assert poor.overdue_locked_reason == "Kort locked.no_money"
    rich = _view(_with_card(_started(37, current=5000), 3000, MINIMUM, overdue=200)).card
    assert rich.overdue_locked_reason is None
    broke = _view(_with_card(_started(37, current=0), 3000, MINIMUM)).card
    assert broke.extra.locked_reason == "Kort locked.no_money"


def test_the_view_locks_the_payment_choice_in_month_60_and_in_the_setup() -> None:
    last = _view(_with_card(_started(60, current=5000), 3000, MINIMUM)).card
    assert last.payment_locked_reason == LOCKED_LAST_MONTH
    assert last.extra.locked_reason is None
    setup = _view(_with_card(_started(37, current=5000, gift_done=False), 3000, MINIMUM)).card
    assert setup.payment_locked_reason == LOCKED_SETUP
    assert setup.extra.locked_reason == LOCKED_SETUP
    # «Bruk kortet» has the turn lock only (Story 7.2): open in month 60, locked in setup.
    assert last.use.locked_reason is None
    assert setup.use.locked_reason == LOCKED_SETUP
    assert _view(_started(37, gift_done=False)).offer.locked_reason == LOCKED_SETUP


def test_the_minimum_is_at_least_the_interest_plus_1_kr_for_the_bill_panel_and_payoff() -> None:
    # #412 (the review of #398): 0.42 a year is 35 kr a month on 1 000 kr, and 3.51 % of it
    # rounds to 35 kr too, though `_card_ok` passes (0.0351 × 12 > 0.42). Rule 5's minimum
    # is then the interest plus 1 kr, in `rules.minimum` itself, so the bill, the panel and
    # the minimum-only payoff charge the same minimum and the balance falls every month.
    near = config(
        card_interest_rate=Decimal("0.42"),
        card_minimum_rate=Decimal("0.0351"),
        card_minimum_floor=1,
    )
    assert monthly_interest(near, 1000) == 35
    assert minimum(near, 1000, 1035) == 36
    # Never more than the whole balance after interest.
    assert minimum(near, 1, 1) == 1
    payoff = minimum_only(near, 1000)
    assert 0 < payoff.months <= 1000
    assert payoff.total == 1000 + payoff.interest
    # The bill charges the same minimum: 1 000 + 35 − 36 = 999 kr.
    contents = ContentSet(configs={"v1": near}, libraries={"v1": library()})
    state = _with_card(_started(37, current=5000), 1000, MINIMUM)
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    after = apply(state, action, contents, SEED, KERNEL)
    bill = _credit(after).bills[-1]
    assert (bill.interest, bill.minimum, bill.due, bill.paid) == (35, 36, 36, 36)
    assert _book(after).card.amount == 999
    # The panel's minimum-only figures are the same payoff on what is owed now.
    shown = view(after, contents, KERNEL, nickname="Ola", start_versions=("v1", "v1")).credit
    assert shown.card.choices[1].figures == payoff_text(minimum_only(near, 999))
    # v1's figures are unchanged by it (worked examples 4 and 12).
    assert minimum_only(CONFIG, 3200)[:2] == (13, 3606)
    assert minimum_only(CONFIG, 10000) == (51, 15508, 5508)


# --- card use (Story 7.2) ------------------------------------------------------------------


def _use(on: object = True) -> SetCardUseAction:
    return SetCardUseAction.model_validate({"type": "set_card_use", "on": on})


def test_set_card_use_turns_card_use_on_and_off_and_moves_nothing() -> None:
    state = _with_card(_started(37, current=5000), 0, FULL)
    assert _credit(state).card is not None and _credit(state).card.use_on is False
    on = _apply(state, _use(True))
    assert _credit(on).card is not None and _credit(on).card.use_on is True
    facts = merged_facts(on, KERNEL)
    assert (facts["card_use_on"], facts["card_limit"]) == (True, 10000)
    assert _book(on).entries == _book(state).entries
    assert section(on, ChoicesSection).records == section(state, ChoicesSection).records
    off = _apply(on, _use(False))
    assert merged_facts(off, KERNEL)["card_use_on"] is False


def test_set_card_use_refusals_in_order() -> None:
    assert _refused(_started(37, gift_done=False), _use()) == "wrong_step"
    assert _refused(_started(37), _use()) == "no_card"
    facts = merged_facts(_started(37), KERNEL)
    assert (facts["card_use_on"], facts["card_limit"]) == (False, 0)


def test_a_null_or_missing_switch_is_a_validation_error() -> None:
    for body in ({"type": "set_card_use"}, {"type": "set_card_use", "on": None}):
        with pytest.raises(ValidationError):
            SetCardUseAction.model_validate(body)
    with pytest.raises(ValidationError):
        _use("true")


def test_the_panel_shows_the_switch_and_a_full_card() -> None:
    state = _with_card(_started(41, current=5000), 10188, FULL)
    use = _view(state).card.use
    assert (use.on, use.full_note, use.locked_reason) == (False, "Kort use.full", None)
    assert _view(_with_card(_started(41), 9999, FULL)).card.use.full_note is None


# --- next month's upcoming costs (#422, FR-57) ------------------------------------------------


def _upcoming_card(state: Any) -> list[Any]:
    return [
        row
        for row in upcoming_costs(state, content_set(), KERNEL)
        if getattr(row, "key", None) == "credit.card"
    ]


def test_the_card_is_listed_as_its_current_balance_not_its_bill() -> None:
    """FR-57: the card shows what it owes now, a balance row (out of the total and the
    test), named as the card panel names it; no row forecasts its bill."""
    state = _with_card(_started(40, current=5000), 1200, MINIMUM)
    (row,) = _upcoming_card(state)
    assert (row.amount, row.balance, row.cause) == (1200, True, BILL)
    assert row.text == _view(state).card.name
    keys = [getattr(r, "key", None) for r in upcoming_costs(state, content_set(), KERNEL)]
    assert keys == ["credit.card"]
    # It follows the balance: an extra payment lowers it now.
    paid = _apply(state, _pay(200))
    assert [r.amount for r in _upcoming_card(paid)] == [1000]


def test_a_card_that_owes_nothing_is_listed_at_0_and_no_card_lists_nothing() -> None:
    (row,) = _upcoming_card(_with_card(_started(40), 0, FULL))
    assert (row.amount, row.balance) == (0, True)
    assert _upcoming_card(_started(40)) == []
