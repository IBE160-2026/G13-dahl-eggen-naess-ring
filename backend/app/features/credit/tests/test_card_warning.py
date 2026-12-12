"""The card warning (Story 7.6, FR-31, rule 5, worked examples 7 and 7b, NFR-7): when it is
due, its reason and figures, the options possible now, the answer and its refusals, on the
`credit` slice's test kernel (`test_credit_engine`'s stub slice for the facts).

The test kernel has only `credit` and the stub, so the selection step there has the card
warning's proposer alone; the real kernel's collisions with follow-ups and drawn events
are in `backend/tests/test_card_warning.py`.
"""

from typing import Any

import pytest
from pydantic import ValidationError

from app.features.credit.engine.section import CardBill, CardPayment
from app.features.credit.engine.warning import (
    WARNING_ID,
    AnswerCardWarningAction,
    left_after,
    open_warning,
    options,
    reason,
    warning_bill,
)
from app.features.credit.tests.test_credit_engine import (
    FULL,
    MINIMUM,
    NBSP,
    Stub,
    _apply,
    _balance,
    _book,
    _continue,
    _credit,
    _pay,
    _refused,
    _started,
    _view,
    _with_card,
)
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.selection import SelectionSection, open_event
from app.shared.engine.state import LAST_MONTH, GameCore, section, with_section

FIXED = CardPayment(mode="fixed", amount=500)


def _answer(option: str) -> AnswerCardWarningAction:
    return AnswerCardWarningAction.model_validate({"type": "answer_card_warning", "option": option})


def _kr(amount: str) -> str:
    return amount.replace(" ", NBSP)


def _bill(
    month: int,
    balance: int,
    interest: int,
    paid: int,
    due: int | None = None,
    *,
    fresh: bool = False,
) -> CardBill:
    return CardBill(
        month=month,
        balance=balance,
        interest=interest,
        minimum=300,
        due=balance + interest if due is None else due,
        paid=paid,
        missed=False,
        fresh=fresh,
    )


def _example_7() -> Any:
    """Worked example 7: the whole bill, 6 000 kr owed, 4 000 kr there; month 38 opens."""
    return _continue(_with_card(_started(37, current=4000), 6000, FULL))


def _example_7b() -> Any:
    """Worked example 7b: the minimum, 3 000 kr owed, 20 000 kr there; month 38 opens."""
    return _continue(_with_card(_started(37, current=20000), 3000, MINIMUM))


# --- when it is due -------------------------------------------------------------------------


def test_worked_example_7_brings_the_warning_with_the_reason_couldnt() -> None:
    state = _example_7()
    bill = open_warning(state)
    assert bill is not None
    assert (bill.balance, bill.interest, bill.paid, left_after(bill)) == (6000, 113, 4000, 2113)
    assert reason(bill) == "couldnt"
    stored = open_event(state)
    assert stored is not None and (stored.id, stored.version) == (WARNING_ID, 1)


def test_worked_example_7_next_month_is_paid_in_full_and_brings_none() -> None:
    state = _example_7()
    state = _apply(state, _answer("nothing"))
    state = with_section(state, _book(state).model_copy(update={"current": _balance(3000)}))
    after = _continue(state)
    bill = _credit(after).bills[-1]
    assert (bill.month, bill.interest, bill.paid, left_after(bill)) == (39, 0, 2113, 0)
    assert open_warning(after) is None
    assert section(after, SelectionSection).event is None


def test_worked_example_7b_brings_the_warning_with_the_reason_chose() -> None:
    state = _example_7b()
    bill = open_warning(state)
    assert bill is not None
    assert (bill.interest, bill.paid, left_after(bill)) == (57, 300, 2757)
    assert reason(bill) == "chose"


def test_a_bill_not_in_full_after_another_not_in_full_brings_none() -> None:
    state = _example_7b()
    state = _apply(state, _answer("nothing"))
    after = _continue(state)
    bill = _credit(after).bills[-1]
    assert bill.month == 39 and left_after(bill) > 0
    assert open_warning(after) is None


def test_the_due_rule_reads_this_months_and_last_months_bills() -> None:
    state = _started(41)
    cases = [
        # (bills, due in month 41)
        ((), False),
        ((_bill(41, 1000, 0, 1000),), False),  # paid in full
        ((_bill(41, 1000, 19, 300),), True),  # no bill last month
        ((_bill(40, 1000, 0, 1000), _bill(41, 1000, 19, 300)), True),  # last paid in full
        ((_bill(40, 1000, 19, 300), _bill(41, 719, 14, 300)), False),  # interest goes on
        ((_bill(39, 1000, 19, 300), _bill(41, 1000, 19, 300)), True),  # none in month 40
        # #414: paid to 0 outside the bill since month 40's.
        ((_bill(40, 1000, 19, 300), _bill(41, 900, 17, 300, fresh=True)), True),
    ]
    for bills, due in cases:
        prepared = with_section(state, _credit(state).model_copy(update={"bills": bills}))
        assert (warning_bill(prepared, 41) is not None) is due, bills


def test_interest_that_starts_again_brings_it_again() -> None:
    # A-21: paid in full in month 39, then a bill not in full in month 40.
    state = _example_7b()
    state = _apply(state, _answer("pay_full"))
    after = _continue(state)  # month 39: the whole bill, money enough
    assert left_after(_credit(after).bills[-1]) == 0
    owed = _balance(3000)
    after = with_section(after, _book(after).model_copy(update={"card": owed}))
    credit = _credit(after)
    assert credit.card is not None
    card = credit.card.model_copy(update={"payment": MINIMUM})
    after = with_section(after, credit.model_copy(update={"card": card}))
    after = _continue(after)  # month 40: the minimum again
    assert open_warning(after) is not None


def _paid_extra(extra: int) -> Any:
    """Worked example 7b answered, then «Betal ekstra» of `extra` kroner in month 38; the
    bill stays the minimum."""
    return _apply(_apply(_example_7b(), _answer("nothing")), _pay(extra))


def test_a_payoff_to_0_between_two_bills_brings_the_warning_again() -> None:
    # A-21, #414: month 38's bill left 2 757 kr owed; «Betal ekstra» pays it to 0, so
    # interest stops; new purchases and month 39's minimum start it again.
    paid = _paid_extra(2757)
    card = _credit(paid).card
    assert card is not None and card.paid_down is True
    assert _book(paid).card.amount == 0
    bought = with_section(paid, _book(paid).model_copy(update={"card": _balance(3000)}))
    after = _continue(bought)
    bill = _credit(after).bills[-1]
    assert (bill.month, bill.fresh) == (39, True)
    assert left_after(bill) > 0
    assert open_warning(after) is not None
    # The bill read the mark once: the card's is cleared.
    card = _credit(after).card
    assert card is not None and card.paid_down is False


def test_a_payment_that_leaves_something_owed_brings_no_warning() -> None:
    # No payoff to 0 between the two bills: interest went on, so none (as before).
    paid = _paid_extra(2000)
    card = _credit(paid).card
    assert card is not None and card.paid_down is False
    after = _continue(paid)
    bill = _credit(after).bills[-1]
    assert (bill.month, bill.fresh) == (39, False)
    assert left_after(bill) > 0
    assert open_warning(after) is None


def test_a_fixed_amount_below_the_balance_is_chose() -> None:
    state = _continue(_with_card(_started(37, current=20000), 3000, FIXED))
    bill = open_warning(state)
    assert bill is not None and reason(bill) == "chose"


def test_the_minimum_without_money_for_it_is_couldnt() -> None:
    state = _continue(_with_card(_started(37, current=100), 3000, MINIMUM))
    bill = open_warning(state)
    assert bill is not None and bill.paid < bill.due
    assert reason(bill) == "couldnt"


# --- options ----------------------------------------------------------------------------


def test_options_only_when_possible() -> None:
    chose = _example_7b()
    bill = open_warning(chose)
    assert bill is not None
    # Asking family is offered while the card owes something (Story 7.4), before «do
    # nothing».
    assert options(chose, bill, 38) == ["pay_full", "ask_family", "nothing"]
    # Card use on adds turning it off.
    credit = _credit(chose)
    assert credit.card is not None
    used = with_section(
        chose, credit.model_copy(update={"card": credit.card.model_copy(update={"use_on": True})})
    )
    assert options(used, bill, 38) == ["pay_full", "use_off", "ask_family", "nothing"]
    # Month 60: a new payment choice would apply from a bill that never comes, and a
    # family loan's instalments would never start (review of #409).
    assert options(used, bill, LAST_MONTH) == ["use_off", "nothing"]
    # «Couldn't pay» never offers paying the whole bill.
    couldnt = _example_7()
    couldnt_bill = open_warning(couldnt)
    assert couldnt_bill is not None
    assert options(couldnt, couldnt_bill, 38) == ["ask_family", "nothing"]


# --- the answer ---------------------------------------------------------------------------


def test_pay_full_switches_the_bill_and_closes_the_warning() -> None:
    state = _apply(_example_7b(), _answer("pay_full"))
    card = _credit(state).card
    assert card is not None and card.payment == FULL
    assert open_warning(state) is None
    record = section(state, ChoicesSection).records[-1]
    assert (record.event_id, record.option, record.kind) == (WARNING_ID, 0, "event")
    assert (record.stress, record.social, record.month) == (0, 0, 38)


def test_use_off_turns_card_use_off_and_nothing_changes_nothing() -> None:
    state = _example_7b()
    credit = _credit(state)
    assert credit.card is not None
    state = with_section(
        state, credit.model_copy(update={"card": credit.card.model_copy(update={"use_on": True})})
    )
    before = _book(state)
    off = _apply(state, _answer("use_off"))
    card = _credit(off).card
    assert card is not None and (card.use_on, card.payment) == (False, MINIMUM)
    assert _book(off) == before
    nothing = _apply(state, _answer("nothing"))
    assert _credit(nothing).card == _credit(state).card
    assert _book(nothing) == before
    assert section(nothing, ChoicesSection).records[-1].option == 2


def test_answer_refusals_in_order() -> None:
    # The setup isn't done: wrong_step, even with a warning open.
    setup = with_section(_example_7b(), Stub(gift_done=False))
    assert _refused(setup, _answer("nothing")) == "wrong_step"
    # No warning this month.
    assert _refused(_started(38, current=100), _answer("nothing")) == "already_chosen"
    # Answered already.
    answered = _apply(_example_7b(), _answer("nothing"))
    assert _refused(answered, _answer("nothing")) == "already_chosen"
    # Not offered now: «couldn't» has no pay_full, and card use is off.
    assert _refused(_example_7(), _answer("pay_full")) == "invalid_option"
    assert _refused(_example_7b(), _answer("use_off")) == "invalid_option"


def test_a_null_missing_or_unknown_option_is_a_validation_error() -> None:
    for body in (
        {"type": "answer_card_warning"},
        {"type": "answer_card_warning", "option": None},
        {"type": "answer_card_warning", "option": "sell"},
        {"type": "answer_card_warning", "option": 0},
    ):
        with pytest.raises(ValidationError):
            AnswerCardWarningAction.model_validate(body)


# --- the view -----------------------------------------------------------------------------


def test_the_view_shows_example_7s_figures_and_reason() -> None:
    warning = _view(_example_7()).card.warning
    assert warning is not None
    assert warning.reason == "couldnt"
    assert warning.heading == "Kort warning.couldnt"
    assert warning.teaching == "Kort warning.teaching"
    assert [(row.key, row.label, row.value, row.info) for row in warning.rows] == [
        ("bill", "Kort warning.row_bill", _kr("6 000 kr"), False),
        ("interest", "Kort row.interest", _kr("113 kr"), False),
        ("left", "Kort warning.row_left", _kr("2 113 kr"), False),
        ("rate", "Kort row.rate", _kr("22,6 %"), False),
        # Worked example 7: the 6 000 kr bill at the minimum, 26 months, 1 599 kr interest.
        (
            "minimum",
            "Kort row.minimum_cost",
            f"26 måneder, {_kr('7 599 kr')} i alt, {_kr('1 599 kr')} i renter",
            True,
        ),
    ]
    assert (warning.info.label, warning.info.title, warning.info.text) == (
        "Kort warning.info_label",
        "Kort mode.minimum",
        "Kort warning.info",
    )
    assert [(o.option, o.text, o.sub) for o in warning.options] == [
        ("ask_family", "Kort family.ask", None),
        ("nothing", "Kort warning.nothing", None),
    ]
    assert warning.marker == "Ola"


def test_the_view_shows_example_7b_with_paying_the_whole_bill() -> None:
    warning = _view(_example_7b()).card.warning
    assert warning is not None and warning.reason == "chose"
    assert warning.heading == "Kort warning.chose"
    assert (
        warning.rows[-1].value == f"12 måneder, {_kr('3 357 kr')} i alt, {_kr('357 kr')} i renter"
    )
    assert [(o.option, o.sub) for o in warning.options] == [
        ("pay_full", "Kort applies"),
        ("ask_family", None),
        ("nothing", None),
    ]


def test_the_view_has_no_warning_once_answered_or_without_one() -> None:
    assert _view(_apply(_example_7b(), _answer("nothing"))).card.warning is None
    assert _view(_with_card(_started(38, current=100), 0, FULL)).card.warning is None


def test_purchases_later_in_the_month_dont_move_the_figures() -> None:
    state = _example_7b()
    # 2 243 kr bought on the card after the bill: the card owes 5 000 kr now.
    state = with_section(state, _book(state).model_copy(update={"card": _balance(5000)}))
    warning = _view(state).card.warning
    assert warning is not None
    assert [row.value for row in warning.rows][:3] == [
        _kr("3 000 kr"),
        _kr("57 kr"),
        _kr("2 757 kr"),
    ]


def test_a_card_taken_last_month_brings_it_with_its_first_bill() -> None:
    # Taken in month 37 and used the same month: month 38's bill is its first, so no bill
    # came before it, and a first bill not paid in full brings the warning.
    state = _continue(_with_card(_started(37, current=20000), 3000, MINIMUM, taken=37))
    assert section(state, GameCore).current_month == 38
    assert open_warning(state) is not None
    # Taken this month: no bill yet, so no warning.
    assert open_warning(_continue(_with_card(_started(37), 3000, MINIMUM, taken=38))) is None
