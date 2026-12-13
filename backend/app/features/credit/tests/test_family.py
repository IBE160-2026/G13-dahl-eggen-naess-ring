"""Family help and the family loan (Story 7.4, FR-27, FR-45, rule 4, worked example 8,
NFR-7) on the `credit` slice's test kernel (`test_credit_engine`'s stub slice for the
facts): the instalments, asking in an event and in the card warning, the answer drawn once
and stored, the debt step's instalment (paid, or moved to the end and never split), the
early payoff and its refusals, the facts and the view.

The answer's draw is forced by pre-filling the draw store (`draws.py`): an outcome below 25
is `lend_all`, 25-39 `lend_part`, 40-49 `gift`, 50-74 `advice` and 75-99 `no` with the
fixtures' odds. `life` (event_choice, the event view's `action`, rule 12's stress row) is
tested on the real kernel in `backend/tests/test_family_help.py`.
"""

from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from app.features.credit.engine.family import (
    FAMILY_CAUSE,
    AskFamilyAction,
    PayFamilyLoanAction,
    family_instalment_postponed,
    has_family_loan,
    instalments,
)
from app.features.credit.engine.section import CreditSection, FamilyLoan
from app.features.credit.engine.warning import AnswerCardWarningAction, open_warning
from app.features.credit.tests.test_credit_engine import (
    FULL,
    KERNEL,
    SEED,
    Stub,
    _balance,
    _book,
    _continue,
    _credit,
    _started,
    _with_card,
)
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.draws import DrawStore, family_help_key, store_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.goals import debt
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply, upcoming_costs
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.results import ResultsSection
from app.shared.engine.selection import open_event
from app.shared.engine.state import GameCore, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import (
    FAMILY_EVENT_ID,
    family_content_set,
    with_event,
)

# A forced outcome per answer, with the fixtures' odds (25/15/10/25/25).
ROLLS = {"lend_all": 0, "lend_part": 30, "gift": 45, "advice": 60, "no": 90}
FAMILY_OPTION = 2


def _apply(state: Any, action: BaseModel) -> Any:
    return apply(state, action, family_content_set(), SEED, KERNEL)


def _refused(state: Any, action: BaseModel) -> str:
    with pytest.raises(ActionRefused) as refused:
        _apply(state, action)
    return refused.value.code


def _ask(option: int = FAMILY_OPTION) -> AskFamilyAction:
    return AskFamilyAction.model_validate({"type": "ask_family", "option": option})


def _payoff(amount: Any) -> PayFamilyLoanAction:
    return PayFamilyLoanAction.model_validate({"type": "pay_family_loan", "amount": amount})


def _forced(state: Any, answer: str, source: str = FAMILY_EVENT_ID) -> Any:
    """The answer's draw for the open month and `source` pre-filled as `answer`."""
    month = section(state, GameCore).current_month
    store = section(state, DrawStore)
    where = store_key(month, family_help_key(source))
    return with_section(state, DrawStore(values={**store.values, where: ROLLS[answer]}))


def _event_month(answer: str, month: int = 20, **kwargs: Any) -> Any:
    """`month` with the family event open and family's answer forced."""
    return _forced(with_event(_started(month, **kwargs), FAMILY_EVENT_ID), answer)


def _with_loan(state: Any, left: tuple[int, ...], *, taken: int = 1) -> Any:
    """A family loan taken in month `taken` with the instalments `left`."""
    owed = sum(left)
    book = section(state, LedgerSection)
    loan_balance = Balance(amount=owed, parts={"choice:1": owed})
    state = with_section(state, book.model_copy(update={"family_loan": loan_balance}))
    loan = FamilyLoan(taken_month=taken, amount=owed, instalments=left)
    return with_section(state, _credit(state).model_copy(update={"family_loan": loan}))


def _view(state: Any) -> Any:
    shown = view(state, family_content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    return shown.credit


# --- rule 4 at 0 % --------------------------------------------------------------------------


def test_worked_example_8_instalments() -> None:
    # NOK 5 000 over 6 months is 833 five times and a final 835.
    assert instalments(5000, 6) == (833, 833, 833, 833, 833, 835)
    assert instalments(2500, 6) == (417, 417, 417, 417, 417, 415)
    assert sum(instalments(1250, 6)) == 1250
    # Never more instalments than kroner, never a last one of 0 or less.
    assert instalments(3, 6) == (1, 1, 1)
    assert instalments(10, 4) == (3, 3, 3, 1)
    # Rounding up would leave no last instalment: rounded down instead.
    assert instalments(7, 6) == (1, 1, 1, 1, 1, 2)
    for amount in range(1, 400):
        for months in range(2, 13):
            parts = instalments(amount, months)
            assert sum(parts) == amount and min(parts) > 0


# --- asking in an event ---------------------------------------------------------------------


def test_a_loan_of_all_is_paid_out_at_once_and_the_event_stays_open() -> None:
    # #418 (the group's option (b), 2026-12-13): money from family never answers the event.
    state = _event_month("lend_all", current=300)
    after = _apply(state, _ask())
    book = _book(after)
    assert (book.current.amount, book.family_loan.amount) == (2800, 2500)
    loan = _credit(after).family_loan
    assert loan is not None
    assert (loan.taken_month, loan.amount, loan.instalments) == (20, 2500, instalments(2500, 6))
    # Not the month's real choice: no record, no result, and the event stays open for
    # another option, which can spend the money on what the event is about.
    assert section(after, ChoicesSection) == section(state, ChoicesSection)
    assert section(after, ResultsSection) == section(state, ResultsSection)
    assert open_event(after) is not None
    # The payout is borrowed money: internal, under `system:family` (AD-9), as in the card
    # warning, since no choice record names it.
    entry = book.entries[-1]
    assert (entry.flow_class, entry.source, entry.target) == ("internal", "family_loan", "current")
    assert entry.cause == FAMILY_CAUSE
    assert debt(after) == 2500
    assert cause_link_errors(after) == []
    # Asking again shows the same answer and moves nothing.
    assert _apply(after, _ask()) == after


def test_part_of_it_lent_or_given() -> None:
    part = _apply(_event_month("lend_part"), _ask())
    assert _book(part).family_loan.amount == 1250
    assert _credit(part).family_loan is not None
    gift = _apply(_event_month("gift"), _ask())
    book = _book(gift)
    # A gift is money in, never owed.
    assert (book.current.amount, book.family_loan.amount) == (1250, 0)
    assert _credit(gift).family_loan is None
    assert (book.entries[-1].flow_class, book.entries[-1].part) == ("in", "other")
    assert book.entries[-1].cause == FAMILY_CAUSE
    assert open_event(gift) is not None and open_event(part) is not None


@pytest.mark.parametrize("answer", ["advice", "no"])
def test_advice_or_no_leaves_the_event_open_and_asking_again_changes_nothing(answer: str) -> None:
    state = _event_month(answer, current=300)
    after = _apply(state, _ask())
    # Stored once, with no money, no choice and no result: the event stays open (FR-27).
    stored = _credit(after).family_answers
    assert [(a.source, a.kind, a.amount) for a in stored] == [(FAMILY_EVENT_ID, answer, 0)]
    assert _book(after) == _book(state)
    assert section(after, ChoicesSection) == section(state, ChoicesSection)
    assert open_event(after) is not None
    # Asking again shows the same answer and moves nothing.
    again = _apply(after, _ask())
    assert again == after


def test_the_answer_is_drawn_once_and_read_back() -> None:
    state = with_event(_started(20), FAMILY_EVENT_ID)
    after = _apply(state, _ask())
    answer = _credit(after).family_answers[0]
    where = store_key(20, family_help_key(FAMILY_EVENT_ID))
    roll = section(after, DrawStore).values[where]
    # The fixtures' odds in order: lend_all 25, lend_part 15, gift 10, advice 25, no 25.
    bounds = [(25, "lend_all"), (40, "lend_part"), (50, "gift"), (75, "advice"), (100, "no")]
    assert answer.kind == next(kind for bound, kind in bounds if roll < bound)
    assert answer.need == 2500 and answer.months == 6
    # With or without money, asking again reads the stored answer back (#418: money no
    # longer closes the event).
    assert _apply(after, _ask()) == after
    assert open_event(after) is not None


def test_while_a_loan_runs_family_lends_nothing_more() -> None:
    owed = _apply(_with_loan(_event_month("lend_all"), (500, 500)), _ask())
    answer = _credit(owed).family_answers[-1]
    assert (answer.kind, answer.amount) == ("owed", 0)
    assert _book(owed).family_loan.amount == 1000
    assert open_event(owed) is not None
    # A gift still comes.
    gift = _apply(_with_loan(_event_month("gift"), (500, 500)), _ask())
    assert _book(gift).current.amount == 1250
    assert _credit(gift).family_loan == FamilyLoan(
        taken_month=1, amount=1000, instalments=(500, 500)
    )


def test_asking_refusals_leave_the_game_unchanged() -> None:
    state = _event_month("lend_all")
    # The setup isn't done.
    assert _refused(with_section(state, Stub(gift_done=False)), _ask()) == "wrong_step"
    # No event open.
    assert _refused(_started(20), _ask()) == "already_chosen"
    # An option without family help, outside the list or negative.
    assert _refused(state, _ask(0)) == "invalid_option"
    assert _refused(state, _ask(3)) == "invalid_option"
    assert _refused(state, _ask(-1)) == "invalid_option"
    # The card warning asks through its own answer.
    warned = _continue(_with_card(_started(37, current=4000), 6000, FULL))
    assert open_warning(warned) is not None
    assert _refused(warned, _ask()) == "wrong_step"


def test_ask_family_needs_a_whole_option() -> None:
    for raw in ({"type": "ask_family"}, {"type": "ask_family", "option": None}):
        with pytest.raises(ValidationError):
            AskFamilyAction.model_validate(raw)


# --- the instalments ------------------------------------------------------------------------


def test_the_first_instalment_comes_the_month_after_the_loan() -> None:
    taken = _apply(_event_month("lend_all", current=1000), _ask())
    assert _credit(taken).family_instalments == ()
    after = _continue(taken)
    assert section(after, GameCore).current_month == 21
    record = _credit(after).family_instalments[-1]
    assert (record.month, record.amount, record.paid) == (21, 417, True)
    assert _book(after).family_loan.amount == 2500 - 417
    entry = _book(after).entries[-1]
    assert (entry.cause, entry.source, entry.target) == (FAMILY_CAUSE, "current", "family_loan")


def test_an_instalment_the_accounts_cover_only_in_part_is_not_paid_at_all() -> None:
    # Worked example 8 (#123): 800 kr against an 833 kr instalment pays nothing.
    state = _with_loan(_started(20, current=500, savings=300), instalments(5000, 6), taken=19)
    after = _continue(state)
    book = _book(after)
    assert (book.current.amount, book.savings.amount, book.family_loan.amount) == (500, 300, 5000)
    loan = _credit(after).family_loan
    assert loan is not None
    assert loan.instalments == (833, 833, 833, 833, 835, 833)
    assert family_instalment_postponed(after)
    assert merged_facts(after, KERNEL)["family_instalment_postponed"] is True
    record = _credit(after).family_instalments[-1]
    assert (record.amount, record.paid) == (833, False)


def test_savings_cover_an_instalment_and_the_current_account_never_goes_below_0() -> None:
    state = _with_loan(_started(20, current=500, savings=400), (833, 833), taken=19)
    after = _continue(state)
    book = _book(after)
    assert (book.current.amount, book.savings.amount, book.family_loan.amount) == (0, 67, 833)
    assert not family_instalment_postponed(after)


def test_worked_example_8_with_month_3_postponed_takes_7_months() -> None:
    state = _with_loan(_started(20, current=10000), instalments(5000, 6), taken=19)
    paid: list[int] = []
    for month in range(21, 28):
        if month == 23:
            book = _book(state)
            state = with_section(state, book.model_copy(update={"current": _balance(0)}))
        state = _continue(state)
        if month == 23:
            state = with_section(
                state, _book(state).model_copy(update={"current": _balance(10000)})
            )
        record = _credit(state).family_instalments[-1]
        assert record.month == month
        paid.extend([record.amount] if record.paid else [])
    assert len(_credit(state).family_instalments) == 7
    assert sum(paid) == 5000
    assert _credit(state).family_loan is None
    assert _book(state).family_loan.amount == 0
    assert not has_family_loan(state)


def test_paying_off_after_a_moved_instalment_shortens_the_moved_one_last() -> None:
    state = _with_loan(_started(20, current=500), (833, 835), taken=19)
    moved = _continue(state)
    loan = _credit(moved).family_loan
    assert loan is not None and loan.instalments == (835, 833)
    rich = with_section(moved, _book(moved).model_copy(update={"current": _balance(2000)}))
    after = _apply(rich, _payoff(900))
    loan = _credit(after).family_loan
    assert loan is not None and loan.instalments == (768,)
    assert _book(after).family_loan.amount == 768


# --- paying off early -----------------------------------------------------------------------


def test_paying_off_early_takes_the_last_instalments_with_no_fee() -> None:
    state = _with_loan(_started(20, current=500, savings=3000), (833, 833, 835))
    after = _apply(state, _payoff(1000))
    book = _book(after)
    assert book.family_loan.amount == 1501
    # The current account first, then savings (FR-45).
    assert (book.current.amount, book.savings.amount) == (0, 2500)
    loan = _credit(after).family_loan
    assert loan is not None and loan.instalments == (833, 668)
    done = _apply(after, _payoff(500))
    assert _credit(done).family_loan is not None
    rest = _apply(done, _payoff(1001))
    assert _credit(rest).family_loan is None
    assert _book(rest).family_loan.amount == 0
    assert cause_link_errors(rest) == []


def test_payoff_refusals_leave_the_game_unchanged() -> None:
    state = _with_loan(_started(20, current=500, savings=500), (833, 833))
    assert _refused(with_section(state, Stub(gift_done=False)), _payoff(100)) == "wrong_step"
    assert _refused(_started(20, current=500), _payoff(100)) == "no_family_loan"
    assert _refused(state, _payoff(100.0)) == "amount_not_whole"
    assert _refused(state, _payoff(0)) == "amount_not_positive"
    assert _refused(state, _payoff(-5)) == "amount_not_positive"
    # Above what the accounts hold (1 000), and above what is left.
    assert _refused(state, _payoff(1001)) == "amount_out_of_range"
    rich = _with_loan(_started(20, current=5000), (833, 833))
    assert _refused(rich, _payoff(1667)) == "amount_out_of_range"


def test_a_null_or_missing_payoff_amount_is_a_validation_error() -> None:
    for raw in ({"type": "pay_family_loan"}, {"type": "pay_family_loan", "amount": None}):
        with pytest.raises(ValidationError):
            PayFamilyLoanAction.model_validate(raw)


# --- facts ---------------------------------------------------------------------------------


def test_the_family_loan_is_debt_at_20_and_a_fact() -> None:
    state = _with_loan(_started(20), (500, 500))
    facts = merged_facts(state, KERNEL)
    assert facts["has_family_loan"] is True
    assert facts["family_instalment_postponed"] is False
    # Rule 13: debt counts the family loan (rule 8's trigger never names it).
    assert debt(state) == 1000
    assert merged_facts(_started(20), KERNEL)["has_family_loan"] is False


# --- the card warning ---------------------------------------------------------------------


def _warning_ask() -> AnswerCardWarningAction:
    return AnswerCardWarningAction.model_validate(
        {"type": "answer_card_warning", "option": "ask_family"}
    )


def test_asking_family_in_the_card_warning_keeps_it_open() -> None:
    # Worked example 7: 2 113 kr left owed; family lends it all over 6 months.
    warned = _continue(_with_card(_started(37, current=4000), 6000, FULL))
    state = _forced(warned, "lend_all", "card_warning")
    after = _apply(state, _warning_ask())
    book = _book(after)
    assert (book.current.amount, book.family_loan.amount) == (2113, 2113)
    assert book.entries[-1].cause == FAMILY_CAUSE
    assert open_warning(after) is not None
    assert section(after, ChoicesSection) == section(state, ChoicesSection)
    sub = next(o.sub for o in _view(after).card.warning.options if o.option == "ask_family")
    assert sub == "Kort family.lend_all 2 113 kr"
    # Asking again moves nothing; the warning is answered with another option.
    assert _apply(after, _warning_ask()) == after
    closed = _apply(
        after,
        AnswerCardWarningAction.model_validate(
            {"type": "answer_card_warning", "option": "nothing"}
        ),
    )
    assert open_warning(closed) is None
    assert cause_link_errors(closed) == []


def test_no_from_family_in_the_card_warning_moves_nothing() -> None:
    warned = _continue(_with_card(_started(37, current=4000), 6000, FULL))
    state = _forced(warned, "no", "card_warning")
    after = _apply(state, _warning_ask())
    assert _book(after) == _book(state)
    assert open_warning(after) is not None


# --- the view ------------------------------------------------------------------------------


def test_the_view_shows_the_answer_under_the_option_while_the_event_is_open() -> None:
    after = _apply(_event_month("no"), _ask())
    family = _view(after).family
    assert family is not None
    assert [(a.event_id, a.option, a.text) for a in family.answers] == [
        (FAMILY_EVENT_ID, FAMILY_OPTION, "Kort family.no")
    ]
    assert family.loan is None and family.results == []
    # Nothing to show: no family part.
    assert _view(_started(20)).family is None


def test_the_view_names_the_money_under_the_option_and_shows_the_loan() -> None:
    # #418: money keeps the event open, so the answer is under the option; the result of
    # the option chosen next names it (`backend/tests/test_family_help.py`).
    after = _apply(_event_month("lend_part", current=200), _ask())
    family = _view(after).family
    assert family is not None
    assert [(a.event_id, a.option, a.text) for a in family.answers] == [
        (FAMILY_EVENT_ID, FAMILY_OPTION, "Kort family.lend_part 1 250 kr")
    ]
    assert family.results == []
    loan = family.loan
    assert loan is not None
    assert (loan.name, loan.sub, loan.left, loan.left_text) == (
        "Kort loan.name",
        "Kort loan.sub",
        1250,
        "−1 250 kr",
    )
    assert [(r.label, r.value) for r in loan.rows] == [
        ("Kort loan.row_next", "208 kr"),
        ("Kort loan.row_left", "6"),
    ]
    assert loan.payoff_label == "Kort loan.payoff"
    assert (loan.payoff.range.min, loan.payoff.range.max, loan.payoff.range.step) == (1, 1250, 1)
    assert loan.payoff.locked_reason is None


def test_the_payoff_is_locked_with_no_money() -> None:
    state = _with_loan(_started(20), (500, 500))
    loan = _view(state).family.loan
    assert loan.payoff.locked_reason == "Kort locked.no_money"
    assert loan.payoff.range.max == 1


def test_the_month_summary_rows_for_the_instalment() -> None:
    paid = _continue(_with_loan(_started(20, current=1000), (500, 500), taken=19))
    rows = {row.id: row for row in _view_rows(paid)}
    assert rows["credit.family_instalment"].amount == 500
    assert rows["credit.family_instalment"].key == "move"
    assert rows["credit.family_instalment"].title == "Kort summary.instalment"
    assert "credit.family_postponed" not in rows
    moved = _continue(_with_loan(_started(20, current=100), (500, 500), taken=19))
    rows = {row.id: row for row in _view_rows(moved)}
    assert rows["credit.family_postponed"].title == "Kort summary.postponed"
    assert rows["credit.family_postponed"].meta == "Kort summary.postponed_meta"
    assert "credit.family_instalment" not in rows


def _view_rows(state: Any) -> list[Any]:
    shown = view(state, family_content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    assert shown.hub is not None
    return list(shown.hub.month_summary)


def test_the_credit_section_loads_without_the_family_fields() -> None:
    assert CreditSection.model_validate({}).family_loan is None
    assert CreditSection.model_validate({}).family_answers == ()


# --- review of #409 ------------------------------------------------------------------------


def test_the_postponed_fact_and_row_end_with_the_loan() -> None:
    moved = _continue(_with_loan(_started(20, current=500), (833, 835), taken=19))
    assert family_instalment_postponed(moved)
    rich = with_section(moved, _book(moved).model_copy(update={"current": _balance(5000)}))
    paid = _apply(rich, _payoff(1668))
    assert _credit(paid).family_loan is None
    assert not family_instalment_postponed(paid)
    assert "credit.family_postponed" not in {row.id for row in _view_rows(paid)}


def test_the_warning_asks_for_what_the_card_owes_now_and_never_in_month_60() -> None:
    warned = _continue(_with_card(_started(37, current=4000), 6000, FULL))
    # An extra payment the same month: the card owes 1 000 kr of the 2 113 kr left.
    book = _book(warned)
    paid_down = with_section(warned, book.model_copy(update={"card": _balance(1000)}))
    state = _forced(paid_down, "lend_all", "card_warning")
    after = _apply(state, _warning_ask())
    assert _book(after).family_loan.amount == 1000
    # Paid off: nothing to ask for, so the option isn't offered.
    cleared = with_section(warned, book.model_copy(update={"card": Balance()}))
    assert "ask_family" not in [o.option for o in _view(cleared).card.warning.options]
    assert _refused(cleared, _warning_ask()) == "invalid_option"
    # Month 60: a loan's instalments would never come.
    last = _continue(_with_card(_started(59, current=4000), 6000, FULL))
    assert open_warning(last) is not None
    assert "ask_family" not in [o.option for o in _view(last).card.warning.options]
    assert _refused(last, _warning_ask()) == "invalid_option"


# --- next month's upcoming costs (#422, FR-57) ------------------------------------------------


def _upcoming(state: Any) -> list[Any]:
    return [
        row
        for row in upcoming_costs(state, family_content_set(), KERNEL)
        if getattr(row, "key", None) == "credit.family_loan"
    ]


def _booked(state: Any) -> list[int]:
    """The family instalments the month just opened booked."""
    month = section(state, GameCore).current_month
    return [
        record.amount
        for record in _credit(state).family_instalments
        if record.month == month and record.paid
    ]


def test_the_next_family_instalment_is_listed_as_the_next_month_books_it() -> None:
    # Worked example 8's last two instalments: 833, then the 835 that makes the total exact.
    state = _with_loan(_started(20, current=10000), (833, 835), taken=19)
    (row,) = _upcoming(state)
    assert (row.amount, row.cause, row.flow_class, row.part, row.balance) == (
        833,
        FAMILY_CAUSE,
        "internal",
        "transfer",
        False,
    )
    # The engine fixtures name every credit text «Kort <key>».
    assert row.text == "Kort summary.instalment"
    state = _continue(state)
    assert _booked(state) == [833]
    entry = _book(state).entries[-1]
    assert (entry.cause, entry.amount, entry.flow_class, entry.part) == (
        FAMILY_CAUSE,
        833,
        "internal",
        "transfer",
    )
    (row,) = _upcoming(state)
    assert row.amount == 835
    state = _continue(state)
    assert _booked(state) == [835]
    assert _upcoming(state) == []


def test_a_loan_taken_this_month_lists_its_first_instalment() -> None:
    taken = _apply(_event_month("lend_all", current=1000), _ask())
    (row,) = _upcoming(taken)
    assert row.amount == 417
    assert _booked(_continue(taken)) == [417]


def test_a_postponed_instalment_is_listed_at_the_end_of_the_loan() -> None:
    """An instalment the accounts can't cover isn't charged: it moves to the end, and the
    next month lists the instalment the debt step will try then."""
    state = _with_loan(_started(20, current=500), (833, 835), taken=19)
    assert [row.amount for row in _upcoming(state)] == [833]
    moved = _continue(state)
    assert _booked(moved) == []
    assert [row.amount for row in _upcoming(moved)] == [835]


def test_no_upcoming_family_cost_without_a_family_loan() -> None:
    assert _upcoming(_started(20, current=1000)) == []
