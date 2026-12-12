"""The consumer loan (Story 7.3, FR-25, FR-45, FR-48, rule 4, rule 6, NFR-7; worked
examples 3 (F1), 13 and 18g) on the `credit` slice's test kernel (`test_credit_engine`'s
stub slice provides the wage facts): the annuity and the quote, the cap, taking the loan
and its refusals in order (null and omitted fields too), the debt steps (interest first,
the instalment after the card bill, charged even below 0), the early payoff, the fact and
the view.
"""

from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from app.features.credit.engine.loan import (
    INTEREST_CAUSE,
    LOAN_CAUSE,
    PayLoanAction,
    TakeLoanAction,
    annuity_payment,
    instalments_by_last,
    loan_cap,
    monthly_rate,
    quote,
    schedule,
    walk_to_last,
)
from app.features.credit.engine.section import (
    Card,
    CardPayment,
    ConsumerLoan,
    CreditSection,
    FamilyLoan,
)
from app.features.credit.engine.view import LOAN_LOCKED_ENDED
from app.features.credit.tests.test_credit_engine import (
    CONFIG,
    FULL,
    KERNEL,
    MINIMUM,
    NBSP,
    _apply,
    _book,
    _continue,
    _credit,
    _refused,
    _started,
    _view,
    _with_card,
)
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.facts import merged_facts
from app.shared.engine.goals import debt
from app.shared.engine.ledger import Balance, LedgerSection, choice_cause, system_cause
from app.shared.engine.pipeline import upcoming_costs
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, load_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set

# Example 13's wage: 3 × 8 452 = 25 356 kr.
AVERAGE_13 = 8452
# A wage whose cap (3 × 20 000 = 60 000 kr) fits example 18g's 50 000 kr.
AVERAGE_HIGH = 20000


def _take(amount: Any = 20000, term: Any = 12) -> TakeLoanAction:
    return TakeLoanAction.model_validate({"type": "take_loan", "amount": amount, "term": term})


def _payoff(amount: Any) -> PayLoanAction:
    return PayLoanAction.model_validate({"type": "pay_loan", "amount": amount})


def _cap(state: Any) -> int:
    return loan_cap(state, CONFIG, merged_facts(state, KERNEL))


def _cap_refusal(state: Any) -> str:
    with pytest.raises(ActionRefused) as refused:
        _cap(state)
    return refused.value.code


def _taken(month: int = 37, amount: int = 20000, term: int = 12, **kwargs: Any) -> Any:
    kwargs.setdefault("average", AVERAGE_HIGH)
    return _apply(_started(month, **kwargs), _take(amount, term))


def _with_family_loan(state: Any, owed: int) -> Any:
    book = section(state, LedgerSection)
    owed_balance = Balance(amount=owed, parts={"system:family": owed})
    return with_section(state, book.model_copy(update={"family_loan": owed_balance}))


def _summary(state: Any) -> list[Any]:
    shown = view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    return [row for row in shown.hub.month_summary if row.id == "credit.loan_instalment"]


# --- rule 4's annuity --------------------------------------------------------------------


def test_worked_example_3_f1() -> None:
    # NOK 20 000 at 15 % over 12 months: 1 805 a month, a final 1 808, 21 663 in total.
    assert annuity_payment(20000, 12, monthly_rate(CONFIG)) == 1805
    steps = schedule(CONFIG, 20000, 12)
    assert [step.instalment for step in steps] == [1805] * 11 + [1808]
    shown = quote(CONFIG, 20000, 12)
    assert (shown.monthly, shown.last, shown.total, shown.cost) == (1805, 1808, 21663, 1663)
    assert (shown.amount_text, shown.term_text, shown.rate_text) == (
        f"20{NBSP}000{NBSP}kr",
        "12 måneder",
        f"15{NBSP}%",
    )
    assert (shown.monthly_text, shown.total_text, shown.cost_text) == (
        f"1{NBSP}805{NBSP}kr",
        f"21{NBSP}663{NBSP}kr",
        f"1{NBSP}663{NBSP}kr",
    )


def test_every_schedule_ends_at_its_term_with_the_balance_paid() -> None:
    for amount in range(5000, 60001, 7000):
        for term in (12, 24, 36):
            steps = schedule(CONFIG, amount, term)
            assert len(steps) == term
            paid = sum(step.instalment for step in steps)
            assert paid == amount + sum(step.interest for step in steps)


# --- the cap (worked example 13) ---------------------------------------------------------


def test_worked_example_13_the_cap() -> None:
    state = _with_card(_started(37, average=AVERAGE_13), 4000, MINIMUM)
    # 3 × 8 452 − 4 000 = 21 356, rounded down to 21 000.
    assert _cap(state) == 21000
    # Family loans never count.
    assert _cap(_with_family_loan(state, 9000)) == 21000


def test_no_loan_below_the_smallest_or_without_a_steady_wage() -> None:
    # 3 × 2 000 − 1 500 = 4 500: below the smallest loan.
    low = _with_card(_started(37, average=2000), 1500, MINIMUM)
    assert _cap_refusal(low) == "loan_cap_too_low"
    # Example 13: no wage in one of the last three months, no loan offered.
    assert _cap_refusal(_started(37, wage=None, average=AVERAGE_13)) == "no_steady_wage"


# --- taking it ---------------------------------------------------------------------------


def test_take_loan_pays_out_at_once_under_its_choice() -> None:
    taken = _taken(37, 20000, 12, current=300)
    book = _book(taken)
    assert (book.current.amount, book.consumer_loan.amount) == (20300, 20000)
    loan = _credit(taken).loan
    assert loan == ConsumerLoan(taken_month=37, amount=20000, term=12, payment=1805, choice_seq=1)
    record = section(taken, ChoicesSection).records[-1]
    assert (record.seq, record.kind, record.event_id, record.event_version) == (
        1,
        "option",
        "consumer_loan",
        0,
    )
    entry = book.entries[-1]
    assert (entry.flow_class, entry.part, entry.source, entry.target, entry.cause) == (
        "internal",
        "transfer",
        "consumer_loan",
        "current",
        choice_cause(1),
    )
    # Borrowed money is never `in`: the choice's money total doesn't move.
    assert book.choice_money == {}
    assert merged_facts(taken, KERNEL)["has_consumer_loan"] is True
    assert debt(taken) == 20000
    assert section(taken, GameCore).current_month == 37
    assert cause_link_errors(taken) == []


def test_take_loan_refusals_in_order() -> None:
    eligible = _started(37, average=AVERAGE_13)
    assert _refused(_started(37, gift_done=False, wage=None), _take()) == "wrong_step"
    # Before 18 (the FR-18 row opens in month 37), and in months 59-60 (rule 6).
    assert _refused(_started(36, wage=None, average=AVERAGE_13), _take()) == "invalid_option"
    assert _refused(_started(59, wage=None, average=AVERAGE_13), _take()) == "invalid_option"
    assert _refused(_started(60, wage=None, average=AVERAGE_13), _take()) == "invalid_option"
    held = _apply(eligible, _take(5000))
    assert _refused(held, _take(5000, 99)) == "loan_held"
    assert _refused(_started(37, wage=None, average=AVERAGE_13), _take(5000, 99)) == (
        "no_steady_wage"
    )
    assert _refused(_started(37, average=1000), _take(5000, 99)) == "loan_cap_too_low"
    # A term not in the config's list, then the amount codes.
    assert _refused(eligible, _take(5000.5, 18)) == "invalid_option"
    assert _refused(eligible, _take(5000.5)) == "amount_not_whole"
    assert _refused(eligible, _take(0)) == "amount_not_positive"
    assert _refused(eligible, _take(4000)) == "amount_out_of_range"
    assert _refused(eligible, _take(26000)) == "amount_out_of_range"
    assert _refused(eligible, _take(5500)) == "amount_not_in_steps"
    # Up to the cap, in month 58.
    assert _credit(_apply(eligible, _take(25000, 36))).loan is not None
    late = _apply(_started(58, average=AVERAGE_13), _take(5000))
    assert _credit(late).loan is not None


def test_a_refused_take_leaves_the_game_unchanged() -> None:
    state = _started(37, average=AVERAGE_13)
    with pytest.raises(ActionRefused):
        _apply(state, _take(5500))
    assert _credit(state).loan is None
    assert _book(state).consumer_loan.amount == 0


@pytest.mark.parametrize(
    "body",
    [
        {"type": "take_loan", "amount": None, "term": 12},
        {"type": "take_loan", "term": 12},
        {"type": "take_loan", "amount": 5000, "term": None},
        {"type": "take_loan", "amount": 5000},
        {"type": "take_loan", "amount": 5000, "term": 12.0},
        {"type": "pay_loan", "amount": None},
        {"type": "pay_loan"},
    ],
)
def test_a_null_or_missing_field_is_a_validation_error(body: dict[str, Any]) -> None:
    model: type[BaseModel] = TakeLoanAction if body["type"] == "take_loan" else PayLoanAction
    with pytest.raises(ValidationError):
        model.model_validate(body)


# --- the debt steps ----------------------------------------------------------------------


def test_worked_example_18g_a_loan_in_month_58() -> None:
    taken = _taken(58, 50000, 12, current=1000)
    # No interest or instalment in the month it is taken.
    assert _credit(taken).loan_months == ()
    month_59 = _continue(taken)
    record = _credit(month_59).loan_months[-1]
    assert (record.month, record.interest, record.instalment) == (59, 625, 4513)
    month_60 = _continue(month_59)
    record = _credit(month_60).loan_months[-1]
    assert (record.month, record.interest, record.instalment) == (60, 576, 4513)
    assert _book(month_60).consumer_loan.amount == 42175
    # What is left at 20 is debt (rule 13).
    assert debt(month_60) == 42175
    assert cause_link_errors(month_60) == []


def test_the_first_interest_and_instalment_come_the_month_after() -> None:
    taken = _taken(40, 20000, 12, current=5000)
    after = _continue(taken)
    entries = [e for e in _book(after).entries if "consumer_loan" in (e.source, e.target)]
    interest, instalment = entries
    assert (interest.flow_class, interest.part, interest.cause, interest.amount) == (
        "interest",
        "charged",
        INTEREST_CAUSE,
        250,
    )
    # The interest is split over the loan's parts: all the choice's (FR-39's debt line).
    assert interest.shares == {choice_cause(1): 250}
    assert _book(after).choice_interest == {choice_cause(1): 250}
    assert (instalment.source, instalment.target, instalment.cause, instalment.amount) == (
        "current",
        "consumer_loan",
        LOAN_CAUSE,
        1805,
    )
    assert _book(after).consumer_loan.amount == 20000 + 250 - 1805
    assert [row.amount for row in _summary(after)] == [1805]
    assert _summary(taken) == []


def test_loan_interest_comes_before_the_card_bill_and_the_instalment_after_it() -> None:
    state = _with_card(_started(40, current=30000, average=AVERAGE_HIGH), 2000, FULL, taken=36)
    taken = _apply(state, _take(20000))
    after = _continue(taken)
    order = [
        (e.cause, e.target)
        for e in _book(after).entries
        if e.cause in (INTEREST_CAUSE, LOAN_CAUSE, system_cause("card_bill"))
    ]
    assert order == [
        (INTEREST_CAUSE, "consumer_loan"),
        (system_cause("card_bill"), "card"),
        (LOAN_CAUSE, "consumer_loan"),
    ]


def test_an_instalment_is_charged_even_below_0() -> None:
    taken = _taken(40, 20000, 12, current=0)
    # The payout spent: 300 kr on the current account and 500 kr in savings.
    book = _book(taken)
    state = with_section(
        taken,
        book.model_copy(
            update={
                "current": Balance(amount=300, parts={choice_cause(1): 300}),
                "savings": Balance(amount=500, parts={"system:wage": 500}),
            }
        ),
    )
    after = _continue(state)
    book = _book(after)
    assert (book.current.amount, book.savings.amount) == (300 + 500 - 1805, 0)
    assert book.consumer_loan.amount == 20000 + 250 - 1805


def test_the_last_instalment_is_what_is_left_and_ends_the_loan() -> None:
    state = _taken(40, 5000, 12, current=10000)
    for _ in range(12):
        state = _continue(state)
    assert _book(state).consumer_loan.amount == 0
    assert _credit(state).loan is None
    assert merged_facts(state, KERNEL)["has_consumer_loan"] is False
    paid = [record.instalment for record in _credit(state).loan_months]
    assert paid == [step.instalment for step in schedule(CONFIG, 5000, 12)]


# --- paying off early ---------------------------------------------------------------------


def test_pay_loan_refusals_in_order() -> None:
    assert _refused(_started(40, gift_done=False), _payoff(100)) == "wrong_step"
    assert _refused(_started(40, current=500), _payoff(100)) == "no_loan"
    # 20 000 kr left; the accounts hold 20 300 kr after the payout.
    taken = _taken(40, 20000, 12, current=300)
    assert _refused(taken, _payoff(100.5)) == "amount_not_whole"
    assert _refused(taken, _payoff(0)) == "amount_not_positive"
    assert _refused(taken, _payoff(-5)) == "amount_not_positive"
    assert _refused(taken, _payoff(20001)) == "amount_out_of_range"
    # Less money than the loan: the money is the most.
    book = _book(taken)
    poor = with_section(
        taken,
        book.model_copy(update={"current": Balance(amount=900, parts={choice_cause(1): 900})}),
    )
    assert _refused(poor, _payoff(901)) == "amount_out_of_range"
    assert _book(_apply(poor, _payoff(900))).consumer_loan.amount == 19100


def test_an_early_payoff_is_free_keeps_the_payment_and_ends_the_loan_sooner() -> None:
    taken = _taken(40, 20000, 12, current=0)
    paid = _apply(taken, _payoff(10000))
    book = _book(paid)
    assert (book.current.amount, book.consumer_loan.amount) == (10000, 10000)
    entry = book.entries[-1]
    assert (entry.source, entry.target, entry.cause) == ("current", "consumer_loan", LOAN_CAUSE)
    assert _credit(paid).loan is not None and _credit(paid).loan.payment == 1805  # type: ignore[union-attr]
    # The same payment each month, so the loan ends in 6 months, not 12.
    state = paid
    months = 0
    while _credit(state).loan is not None:
        state = _continue(state)
        months += 1
    assert months == 6
    # Nothing left ends it at once.
    cleared = _apply(taken, _payoff(20000))
    assert (_credit(cleared).loan, _book(cleared).consumer_loan.amount) == (None, 0)
    assert merged_facts(cleared, KERNEL)["has_consumer_loan"] is False


# --- the view -----------------------------------------------------------------------------


def test_no_loan_part_before_18() -> None:
    assert _view(_started(36, average=AVERAGE_13)).loan is None


def test_the_offer_shows_the_max_and_a_quote_per_term() -> None:
    state = _with_card(_started(37, average=AVERAGE_13), 4000, MINIMUM)
    loan = _view(state).loan
    assert loan.current is None
    offer = loan.offer
    assert (offer.max, offer.max_text, offer.locked_reason) == (21000, f"21{NBSP}000{NBSP}kr", None)
    assert [term.term for term in offer.terms] == [12, 24, 36]
    assert [term.text for term in offer.terms] == ["12 måneder", "24 måneder", "36 måneder"]
    assert offer.quotes == [quote(CONFIG, 21000, term) for term in (12, 24, 36)]
    assert (offer.range.min, offer.range.max, offer.range.step) == (5000, 21000, 1000)
    assert offer.range.range_hint == (
        f"Fra 5{NBSP}000{NBSP}kr til 21{NBSP}000{NBSP}kr, i steg på 1{NBSP}000{NBSP}kr"
    )
    assert offer.rate_text == f"15{NBSP}%"


@pytest.mark.parametrize(
    ("month", "stub", "card", "reason"),
    [
        (37, {"wage": None, "average": AVERAGE_13}, 0, "Kort consumer.locked_no_steady_wage"),
        (37, {"average": 2000}, 1500, "Kort consumer.locked_cap_too_low"),
        (59, {"average": AVERAGE_13}, 0, "Kort consumer.locked_last_months"),
        (60, {"average": AVERAGE_13}, 0, "Kort consumer.locked_last_months"),
    ],
)
def test_a_locked_offer_has_no_quotes_and_the_reason(
    month: int, stub: dict[str, Any], card: int, reason: str
) -> None:
    state = _with_card(_started(month, **stub), card, MINIMUM) if card else _started(month, **stub)
    offer = _view(state).loan.offer
    assert (offer.locked_reason, offer.quotes, offer.max, offer.range) == (reason, [], None, None)


def test_the_offer_is_locked_once_the_life_is_over() -> None:
    state = _started(40, average=AVERAGE_13)
    core = section(state, GameCore)
    ended = with_section(state, core.model_copy(update={"status": "ended"}))
    assert _view(ended).loan.offer.locked_reason == LOAN_LOCKED_ENDED


def test_the_running_loan_shows_what_is_left_and_its_rows() -> None:
    taken = _taken(40, 20000, 12, current=300)
    current = _view(taken).loan.current
    assert (current.left, current.left_text) == (20000, f"−20{NBSP}000{NBSP}kr")
    assert [(row.label, row.value) for row in current.rows] == [
        ("Kort row.rate", f"15{NBSP}%"),
        ("Kort loan.row_next", f"1{NBSP}805{NBSP}kr"),
        ("Kort loan.row_left", "12"),
        ("Kort row.interest", f"0{NBSP}kr"),
    ]
    assert (current.payoff.range.min, current.payoff.range.max) == (1, 20000)
    assert current.payoff.locked_reason is None
    # Its own heading, apart from the family loan's «Betal ned lånet».
    assert current.payoff_label == "Kort consumer.payoff"
    after = _continue(taken)
    current = _view(after).loan.current
    assert [row.value for row in current.rows][1:] == [f"1{NBSP}805{NBSP}kr", "11", f"250{NBSP}kr"]


def _rows(state: Any) -> list[tuple[str, str]]:
    return [(row.label, row.value) for row in _view(state).loan.current.rows]


def _months(state: Any, count: int) -> Any:
    for _ in range(count):
        state = _continue(state)
    return state


def test_the_next_instalment_is_the_last_one_in_the_terms_last_month() -> None:
    # F1 taken in 40: instalments in 41-52, so in 51 one is left, the last 1 808 kr.
    state = _months(_taken(40, 20000, 12, current=30000), 11)
    assert section(state, GameCore).current_month == 51
    rows = dict(_rows(state))
    assert (rows["Kort loan.row_next"], rows["Kort loan.row_left"]) == (f"1{NBSP}808{NBSP}kr", "1")


def test_a_late_loan_counts_no_instalment_past_month_60() -> None:
    # #467 (rule 13): 20 000 kr over 12 taken in month 55 has its instalments in 56-67, but
    # only 57-60 are left in month 56; what is left at 20 is debt.
    state = _continue(_taken(55, 20000, 12, current=30000))
    assert section(state, GameCore).current_month == 56
    assert dict(_rows(state))["Kort loan.row_left"] == "4"
    # The shared counter: the same loan in month 56, and none past month 60.
    rate = monthly_rate(CONFIG)
    assert instalments_by_last(56, 18445, rate, 1805, 67) == 4
    assert instalments_by_last(59, 18445, rate, 1805, 67) == 1
    assert instalments_by_last(60, 18445, rate, 1805, 67) == 0


# --- the rest becomes debt at 20 (#493, rule 13) ------------------------------------------

REST = "Krise plan.rest"


def _rest(state: Any) -> str | None:
    return _view(state).loan.current.rest_note


def test_a_late_loan_says_the_rest_becomes_debt_at_20() -> None:
    # The #467 loan: four instalments by month 60 don't pay 18 445 kr off.
    state = _continue(_taken(55, 20000, 12, current=30000))
    assert dict(_rows(state))["Kort loan.row_left"] == "4"
    assert _rest(state) == REST
    rate = monthly_rate(CONFIG)
    count, rest = walk_to_last(56, 18445, rate, 1805, 67)
    assert (count, rest > 0) == (4, True)
    # The same walk as the counter: nothing left once the term ends by month 60.
    assert walk_to_last(40, 20000, rate, 1805, 52) == (12, 0)


@pytest.mark.parametrize("month", [37, 40, 48])
def test_a_loan_paid_off_by_month_60_has_no_rest_line(month: int) -> None:
    # Taken in month 48 over 12: its last instalment, the rest, comes in month 60.
    assert _rest(_taken(month, 20000, 12, current=300)) is None


def test_a_12_month_loan_taken_in_month_49_says_the_rest_becomes_debt() -> None:
    assert _rest(_taken(49, 20000, 12, current=300)) == REST


@pytest.mark.parametrize("term", [24, 36])
def test_every_longer_loan_says_the_rest_becomes_debt(term: int) -> None:
    # The loan opens in month 37, so a 24- or 36-month term always runs past month 60.
    assert _rest(_taken(37, 20000, term, current=300)) == REST


def test_a_36_month_loan_taken_at_18_says_the_rest_becomes_debt() -> None:
    # Taken in month 40 over 36 months: instalments in 41-76, only 41-60 by 20.
    assert _rest(_taken(40, 20000, 36, current=300)) == REST


def test_paying_a_late_loan_down_far_enough_takes_the_rest_line_away() -> None:
    state = _continue(_taken(55, 20000, 12, current=30000))
    assert _rest(state) == REST
    # 5 000 kr left: the four instalments by month 60 (1 805 kr each) pay it off.
    paid = _apply(state, _payoff(13445))
    assert _view(paid).loan.current.left == 5000
    assert _rest(paid) is None


def test_month_60_says_the_rest_becomes_debt() -> None:
    state = _months(_taken(58, 50000, 12, average=AVERAGE_HIGH, current=20000), 2)
    assert section(state, GameCore).current_month == 60
    assert _rest(state) == REST


@pytest.mark.parametrize("status", ["ended", "completed"])
def test_a_life_that_is_over_has_no_rest_line(status: str) -> None:
    state = _continue(_taken(55, 20000, 12, current=30000))
    core = section(state, GameCore)
    ended = with_section(state, core.model_copy(update={"status": status}))
    assert _rest(ended) is None


def test_a_loan_whose_term_ends_by_month_60_counts_its_whole_term() -> None:
    # Taken in month 37 over 12 months: instalments in 38-49, unchanged.
    assert dict(_rows(_taken(37, 20000, 12, current=300)))["Kort loan.row_left"] == "12"


def test_the_next_instalment_after_a_payoff_is_what_the_debt_step_charges() -> None:
    # 500 kr left, less than one payment: the next instalment is 500 + 6 kr interest.
    paid = _apply(_taken(40, 20000, 12, current=0), _payoff(19500))
    rows = dict(_rows(paid))
    assert (rows["Kort loan.row_next"], rows["Kort loan.row_left"]) == (f"506{NBSP}kr", "1")
    after = _continue(paid)
    assert _credit(after).loan_months[-1].instalment == 506
    assert _credit(after).loan is None


def test_the_payoff_is_locked_with_no_money_and_once_the_life_is_over() -> None:
    taken = _taken(40, 5000, 12, current=0)
    book = _book(taken)
    broke = with_section(taken, book.model_copy(update={"current": Balance()}))
    assert _view(broke).loan.current.payoff.locked_reason == "Kort locked.no_money"
    core = section(taken, GameCore)
    ended = with_section(taken, core.model_copy(update={"status": "ended"}))
    assert _view(ended).loan.current.payoff.locked_reason == LOAN_LOCKED_ENDED


def test_month_60_shows_no_next_instalment() -> None:
    state = _months(_taken(58, 50000, 12, average=AVERAGE_HIGH, current=20000), 2)
    assert section(state, GameCore).current_month == 60
    labels = [label for label, _ in _rows(state)]
    assert labels == ["Kort row.rate", "Kort row.interest"]


def test_a_life_ended_early_shows_no_next_instalment() -> None:
    """`end_early` in month 45 ends the life: no debt step runs again, so the running loan
    shows no «Neste avdrag» or «Avdrag igjen» (what is left is debt at the ending)."""
    taken = _taken(40, 20000, 12)
    assert [label for label, _ in _rows(taken)] == [
        "Kort row.rate",
        "Kort loan.row_next",
        "Kort loan.row_left",
        "Kort row.interest",
    ]
    state = _months(taken, 5)
    core = section(state, GameCore)
    assert core.current_month == 45
    ended = with_section(state, core.model_copy(update={"status": "ended"}))
    assert [label for label, _ in _rows(ended)] == ["Kort row.rate", "Kort row.interest"]


def test_a_document_without_the_loan_loads_with_no_loan_and_nothing_owed() -> None:
    state = _started(40, average=AVERAGE_13)
    document = state.model_dump(mode="json")
    credit_key = next(
        key for key, value in document.items() if isinstance(value, dict) and "loan" in value
    )
    del document[credit_key]["loan"]
    del document[credit_key]["loan_months"]
    ledger_key = next(
        key
        for key, value in document.items()
        if isinstance(value, dict) and "consumer_loan" in value
    )
    del document[ledger_key]["consumer_loan"]
    loaded = load_state(KERNEL, document)
    assert (_credit(loaded).loan, _credit(loaded).loan_months) == (None, ())
    assert _book(loaded).consumer_loan.amount == 0
    assert debt(loaded) == 0


def test_a_loan_paid_off_can_be_taken_again_the_same_month() -> None:
    # Taken in 40, its first interest in 41, paid off in 41 and taken again.
    state = _continue(_taken(40, 5000, 12, current=10000))
    assert _credit(state).loan_months[-1].interest > 0
    cleared = _apply(state, _payoff(_book(state).consumer_loan.amount))
    again = _apply(cleared, _take(5000))
    loan = _credit(again).loan
    assert loan is not None and loan.taken_month == 41
    assert dict(_rows(again))["Kort row.interest"] == f"0{NBSP}kr"


def test_loan_cap_refusals_with_two_failing_conditions() -> None:
    # Month 59 with a loan running: the last months come before the loan held.
    late = _months(_taken(58, 5000, 12, average=AVERAGE_13, current=1000), 1)
    assert _refused(late, _take(5000)) == "invalid_option"
    # A loan running and no steady wage: the loan held comes first.
    unpaid = _started(40, wage=None, average=AVERAGE_13)
    credit = _credit(unpaid)
    held = with_section(
        unpaid,
        credit.model_copy(
            update={
                "loan": ConsumerLoan(
                    taken_month=39, amount=5000, term=12, payment=451, choice_seq=1
                )
            }
        ),
    )
    assert _refused(held, _take(5000)) == "loan_held"


# --- next month's upcoming costs (Story 9.4) ---------------------------------------------


def _upcoming(state: Any) -> list[Any]:
    return [
        row
        for row in upcoming_costs(state, content_set(), KERNEL)
        if getattr(row, "key", None) == "credit.consumer_loan"
    ]


def _booked_instalment(state: Any) -> int:
    entries = section(state, LedgerSection).entries
    return sum(
        entry.amount
        for entry in entries
        if entry.cause == LOAN_CAUSE and entry.target == "consumer_loan"
    )


def test_the_next_instalment_is_an_upcoming_cost_equal_to_what_the_next_month_books() -> None:
    state = _taken(40, 20000, 12)
    (row,) = _upcoming(state)
    assert (row.amount, row.cause, row.flow_class, row.part) == (
        1805,
        LOAN_CAUSE,
        "internal",
        "transfer",
    )
    # The engine fixtures name every credit text «Kort <key>».
    assert row.text == "Kort summary.loan_instalment"
    state = _continue(state)
    assert _booked_instalment(state) == 1805
    for _ in range(10):
        state = _continue(state)
    # Month 51: the term's last instalment is what is left with its interest.
    (row,) = _upcoming(state)
    assert row.amount == 1808
    state = _continue(state)
    assert _booked_instalment(state) == 1808
    assert _upcoming(state) == []


def test_no_upcoming_loan_cost_without_a_loan() -> None:
    assert _upcoming(_started(40, average=AVERAGE_HIGH)) == []


def test_credits_upcoming_costs_come_in_the_debt_steps_order() -> None:
    """#422: the family instalment (debt order 20), then the loan's (30), then the card's
    balance row, which the bank shows after the charges."""
    state = _taken(40, 20000, 12, current=20000)
    credit = section(state, CreditSection)
    card = Card(taken_month=38, limit=10000, payment=CardPayment(mode="full"), choice_seq=9)
    family = FamilyLoan(taken_month=39, amount=1000, instalments=(500, 500))
    state = with_section(state, credit.model_copy(update={"card": card, "family_loan": family}))
    rows = [
        row
        for row in upcoming_costs(state, content_set(), KERNEL)
        if getattr(row, "key", "").startswith("credit.")
    ]
    assert [(row.key, row.balance) for row in rows] == [
        ("credit.family_loan", False),
        ("credit.consumer_loan", False),
        ("credit.card", True),
    ]
