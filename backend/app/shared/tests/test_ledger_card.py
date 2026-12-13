"""The card as a payment source in `ledger.pay()` (Story 7.2, AD-9, FR-26, FR-45, rule 5,
rule 16, worked example 27): whole purchases on the card when they fit, never split,
declined ones paid by their row, spending split, and the one check the plan reads. #541:
a choice with family's money for its event pays that much from the accounts first.

Test states are built from a stub kernel with no slices; balances are set by hand.
"""

import uuid
from typing import Any

import pytest

from app.shared.engine import ledger
from app.shared.engine.actions import StartAction
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.ledger import (
    Balance,
    CardUse,
    LedgerError,
    LedgerSection,
    card_room,
    card_use,
    choice_cause,
    missing_for_choice,
    missing_in_order,
    system_cause,
)
from app.shared.engine.pipeline import apply
from app.shared.engine.state import new_state, section, with_section
from app.shared.tests.engine_fixtures import content_set

CARD = CardUse(limit=10000)
CONCERT = choice_cause(1)
COST = system_cause("spending")


def _state(current: int = 0, savings: int = 0, owed: int = 0) -> Any:
    kernel = KernelBuilder().build()
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    state = apply(state, start, content_set(), 7, kernel)
    book = section(state, LedgerSection)

    def held(amount: int, cause: str) -> Balance:
        return Balance(amount=amount, parts={cause: amount} if amount > 0 else {})

    return with_section(
        state,
        book.model_copy(
            update={
                "current": held(current, "system:wage"),
                "savings": held(savings, "system:wage"),
                "card": held(owed, "system:card_interest"),
            }
        ),
    )


def _book(state: Any) -> LedgerSection:
    return section(state, LedgerSection)


def _buy(state: Any, amount: int, *, row: Any = "choice", card: CardUse | None = CARD) -> Any:
    return ledger.pay(
        state, amount, cause=CONCERT, flow_class="out", part="activities", row=row, card=card
    )


def test_card_use_reads_the_two_facts() -> None:
    assert card_use({"card_use_on": True, "card_limit": 10000}) == CARD
    assert card_use({"card_use_on": False, "card_limit": 10000}) is None
    assert card_use({"card_use_on": True, "card_limit": 0}) is None
    assert card_use({}) is None


def test_worked_example_27a_a_concert_that_fits_goes_on_the_card() -> None:
    state = _buy(_state(current=1000), 400)
    book = _book(state)
    assert (book.current.amount, book.card.amount) == (1000, 400)
    assert book.card.parts == {CONCERT: 400}
    entry = book.entries[-1]
    assert (entry.source, entry.target, entry.card_declined) == ("card", None, False)
    # A card purchase counts as `out` when it is made (AD-9).
    assert book.totals["out"]["activities"] == 400
    assert book.choice_money[CONCERT] == -400


def test_worked_example_27b_a_concert_that_doesnt_fit_is_paid_whole_from_the_accounts() -> None:
    state = _buy(_state(current=100, savings=1000, owed=9800), 400)
    book = _book(state)
    assert book.card.amount == 9800
    assert (book.current.amount, book.savings.amount) == (0, 700)
    assert book.entries[-1].card_declined is True
    assert (book.entries[-1].source, book.entries[-1].target) == ("current", None)


def test_worked_example_27c_interest_links_its_share_to_the_concert() -> None:
    state = _buy(_state(owed=9600), 400)
    state = ledger.charge_interest(state, 188, debt="card", cause=system_cause("card_interest"))
    assert _book(state).choice_interest[CONCERT] == 8


def test_over_the_limit_the_card_takes_nothing_until_it_is_below() -> None:
    state = _state(current=500, owed=10100)
    assert card_room(state, CARD) == 0
    book = _book(_buy(state, 50))
    assert (book.card.amount, book.current.amount, book.entries[-1].card_declined) == (
        10100,
        450,
        True,
    )
    # Exactly at the limit there is no room either; 1 kr below it takes 1 kr.
    assert card_room(_state(owed=10000), CARD) == 0
    assert _book(_buy(_state(owed=9999), 1)).card.amount == 10000


def test_without_the_card_nothing_is_marked() -> None:
    book = _book(_buy(_state(current=500), 400, card=None))
    assert (book.current.amount, book.card.amount, book.entries[-1].card_declined) == (
        100,
        0,
        False,
    )


def test_an_always_cost_that_doesnt_fit_is_charged_by_its_row() -> None:
    state = ledger.pay(
        _state(current=100, owed=9900),
        300,
        cause=COST,
        flow_class="out",
        part="costs",
        row="always",
        card=CARD,
    )
    book = _book(state)
    assert (book.current.amount, book.card.amount) == (-200, 9900)
    assert book.entries[-1].card_declined is True
    fits = _book(
        ledger.pay(
            _state(current=100),
            300,
            cause=COST,
            flow_class="out",
            part="costs",
            row="always",
            card=CARD,
        )
    )
    assert (fits.current.amount, fits.card.amount) == (100, 300)


def test_spending_goes_on_the_card_as_far_as_it_fits_and_the_rest_on_the_current_account() -> None:
    state = ledger.pay(
        _state(current=1500, owed=9000),
        2500,
        cause=COST,
        flow_class="out",
        part="spending",
        row="current",
        card=CARD,
    )
    book = _book(state)
    assert (book.card.amount, book.current.amount) == (10000, 0)
    assert [(e.source, e.amount, e.card_declined) for e in book.entries] == [
        ("card", 1000, False),
        ("current", 1500, False),
    ]
    assert book.totals["out"]["spending"] == 2500


def test_the_card_never_pays_its_own_bill() -> None:
    with pytest.raises(LedgerError):
        ledger.pay(
            _state(current=500, owed=300),
            100,
            cause=system_cause("card_bill"),
            flow_class="internal",
            part="transfer",
            row="card",
            card=CARD,
        )


def test_a_choice_the_card_takes_whole_is_never_missing() -> None:
    state = _state(current=0, owed=9600)
    assert missing_for_choice(state, 400, card=CARD) == 0
    assert missing_for_choice(state, 401, card=CARD) == 401
    assert missing_for_choice(state, 400) == 400


def test_missing_in_order_pays_like_pay_does() -> None:
    state = _state(current=129, owed=9600)
    # Room 400, money 129: the concert on the card, the cinema from the accounts, then a
    # second concert fits nowhere and lacks what the accounts don't have.
    items = [(400, True), (129, False), (400, True)]
    assert missing_in_order(state, items, CARD) == [0, 0, 400]
    # Without the card the first concert lacks 271, is skipped, and the cinema still fits.
    assert missing_in_order(state, items, None) == [271, 0, 400]
    # A free item always fits.
    assert missing_in_order(_state(), [(0, False)], None) == [0]


# --- #541: family's money for the event pays from the accounts before the card -----------


def _repair(state: Any, amount: int, first: int, *, card: CardUse | None = CARD) -> Any:
    return ledger.pay(
        state,
        amount,
        cause=CONCERT,
        flow_class="out",
        part="purchases",
        row="choice",
        card=card,
        accounts_first=first,
    )


def test_accounts_first_pays_the_whole_cost_from_the_accounts_and_nothing_on_the_card() -> None:
    book = _book(_repair(_state(current=3500), 2500, 2500))
    assert (book.current.amount, book.card.amount) == (1000, 0)
    assert [(e.source, e.amount, e.card_declined) for e in book.entries] == [
        ("current", 2500, False)
    ]
    assert book.choice_money[CONCERT] == -2500


def test_accounts_first_below_the_cost_puts_only_the_rest_on_the_card() -> None:
    book = _book(_repair(_state(current=2250), 2500, 1250))
    assert (book.current.amount, book.card.amount) == (1000, 1250)
    assert book.card.parts == {CONCERT: 1250}
    assert [(e.source, e.amount) for e in book.entries] == [("current", 1250), ("card", 1250)]
    # Both entries are the choice's purchase: the choice still cost 2 500 kr in all.
    assert book.totals["out"]["purchases"] == 2500
    assert book.choice_money[CONCERT] == -2500


def test_the_rest_that_doesnt_fit_on_the_card_is_paid_by_the_row_and_declined() -> None:
    # Room 1 000 kr, 1 250 kr left after family's 1 250: the rest is paid from the accounts.
    state = _repair(_state(current=1500, savings=1000, owed=9000), 2500, 1250)
    book = _book(state)
    assert book.card.amount == 9000
    assert (book.current.amount, book.savings.amount) == (0, 0)
    assert [e.card_declined for e in book.entries if e.part == "purchases"] == [False, True]


def test_accounts_first_is_limited_to_what_the_accounts_hold() -> None:
    # Family's 2 500 was spent elsewhere: the 500 left pays first, the rest goes on the card.
    book = _book(_repair(_state(current=500), 2500, 2500))
    assert (book.current.amount, book.card.amount) == (0, 2000)


def test_accounts_first_changes_nothing_without_the_card_or_at_0() -> None:
    off = _book(_repair(_state(current=3000), 2500, 2500, card=None))
    plain = _book(_buy(_state(current=3000), 2500, card=None))
    assert (off.current.amount, off.card.amount) == (plain.current.amount, plain.card.amount)
    on = _book(_repair(_state(current=3000), 2500, 0))
    assert (on.current.amount, on.card.amount) == (3000, 2500)


def test_only_a_choice_pays_from_the_accounts_before_the_card() -> None:
    with pytest.raises(ledger.LedgerError):
        ledger.pay(
            _state(current=3000),
            2500,
            cause=COST,
            flow_class="out",
            part="costs",
            row="always",
            card=CARD,
            accounts_first=2500,
        )


def test_missing_for_choice_reads_accounts_first_as_pay_does() -> None:
    # Accounts 1 250 (family's gift), room 1 250: the rest fits, so nothing is missing.
    state = _state(current=1250, owed=8750)
    assert missing_for_choice(state, 2500, card=CARD) == 1250
    assert missing_for_choice(state, 2500, card=CARD, accounts_first=1250) == 0
    paid = _book(_repair(state, 2500, 1250))
    assert (paid.current.amount, paid.card.amount) == (0, 10000)
    # Without the card the accounts must cover it all, as before.
    assert missing_for_choice(state, 2500, accounts_first=1250) == 1250


# --- Story 7.3: the consumer loan's two rows ---------------------------------------------


LOAN = system_cause("consumer_loan")


def _loan(state: Any, owed: int) -> Any:
    return ledger.lend(state, owed, debt="consumer_loan", cause=choice_cause(1))


def _pay_loan(state: Any, amount: int, row: Any) -> Any:
    return ledger.pay(state, amount, cause=LOAN, flow_class="internal", part="transfer", row=row)


def test_a_consumer_loan_instalment_is_covered_from_savings_then_charged_below_0() -> None:
    state = _loan(_state(current=0, savings=500), 5000)
    # The payout spent elsewhere: 300 kr left on the current account.
    book = section(state, LedgerSection)
    spent = Balance(amount=300, parts={choice_cause(1): 300})
    state = with_section(state, book.model_copy(update={"current": spent}))
    after = section(_pay_loan(state, 1805, "consumer_loan_instalment"), LedgerSection)
    assert (after.current.amount, after.savings.amount, after.consumer_loan.amount) == (
        300 + 500 - 1805,
        0,
        5000 - 1805,
    )
    assert after.current.parts == {}
    entry = after.entries[-1]
    assert (entry.source, entry.target, entry.cause) == ("current", "consumer_loan", LOAN)


def test_a_consumer_loan_payoff_is_never_more_than_the_money_or_the_loan() -> None:
    state = _loan(_state(current=0, savings=500), 5000)
    with pytest.raises(LedgerError):
        _pay_loan(state, 5501, "consumer_loan")
    book = section(state, LedgerSection)
    state = with_section(
        state, book.model_copy(update={"savings": Balance(amount=9000, parts={COST: 9000})})
    )
    with pytest.raises(LedgerError):
        _pay_loan(state, 5001, "consumer_loan")
    with pytest.raises(LedgerError):
        _pay_loan(state, 5001, "consumer_loan_instalment")
    after = section(_pay_loan(state, 5000, "consumer_loan"), LedgerSection)
    assert (after.current.amount, after.consumer_loan.amount) == (0, 0)


def test_the_card_never_pays_a_consumer_loan() -> None:
    state = _loan(_state(current=1000), 5000)
    with pytest.raises(LedgerError):
        ledger.pay(
            state,
            100,
            cause=LOAN,
            flow_class="internal",
            part="transfer",
            row="consumer_loan_instalment",
            card=CARD,
        )


# --- Story 7.8: the payment plan's move and rows -----------------------------------------


PLAN = system_cause("payment_plan")


def _with_card_parts(state: Any) -> Any:
    """The card owes 4 000 kr: 3 000 kr of a concert bought on it and 1 000 kr of interest."""
    book = section(state, LedgerSection)
    owed = Balance(amount=4000, parts={"system:card_interest": 1000, CONCERT: 3000})
    return with_section(state, book.model_copy(update={"card": owed}))


def test_move_debt_moves_the_card_balance_with_its_parts() -> None:
    state = _with_card_parts(_state(current=500))
    before = section(state, LedgerSection)
    moved = ledger.move_debt(state, 4000, source="card", target="payment_plan", cause=PLAN)
    after = section(moved, LedgerSection)
    assert (after.card.amount, after.payment_plan.amount, after.current.amount) == (0, 4000, 500)
    # The parts move with it, so FR-39's interest per choice still traces.
    assert after.payment_plan.parts == {"system:card_interest": 1000, CONCERT: 3000}
    assert after.card.parts == {}
    entry = after.entries[-1]
    assert (entry.flow_class, entry.part, entry.source, entry.target, entry.cause) == (
        "internal",
        "transfer",
        "card",
        "payment_plan",
        PLAN,
    )
    # No account moved, and no choice's money total changes.
    assert after.choice_money == before.choice_money
    assert after.totals == {"internal": {"transfer": 4000}}


def test_move_debt_refuses_more_than_the_source_owes_and_one_debt_to_itself() -> None:
    state = _with_card_parts(_state())
    with pytest.raises(LedgerError):
        ledger.move_debt(state, 4001, source="card", target="payment_plan", cause=PLAN)
    with pytest.raises(LedgerError):
        ledger.move_debt(state, 100, source="card", target="card", cause=PLAN)
    with pytest.raises(LedgerError):
        ledger.move_debt(state, 0, source="card", target="payment_plan", cause=PLAN)


def _plan(state: Any, owed: int) -> Any:
    book = section(state, LedgerSection)
    held = Balance(amount=owed, parts={"system:card_interest": owed})
    return with_section(state, book.model_copy(update={"payment_plan": held}))


def _pay_plan(state: Any, amount: int, row: Any) -> Any:
    return ledger.pay(state, amount, cause=PLAN, flow_class="internal", part="transfer", row=row)


def test_a_plan_instalment_is_covered_from_savings_then_charged_below_0() -> None:
    state = _plan(_state(current=300, savings=500), 4000)
    after = section(_pay_plan(state, 939, "payment_plan_instalment"), LedgerSection)
    assert (after.current.amount, after.savings.amount, after.payment_plan.amount) == (
        300 + 500 - 939,
        0,
        4000 - 939,
    )
    entry = after.entries[-1]
    assert (entry.source, entry.target, entry.cause) == ("current", "payment_plan", PLAN)


def test_a_plan_payoff_is_never_more_than_the_money_or_the_plan() -> None:
    state = _plan(_state(current=300, savings=500), 4000)
    with pytest.raises(LedgerError):
        _pay_plan(state, 801, "payment_plan")
    rich = _plan(_state(current=9000), 4000)
    with pytest.raises(LedgerError):
        _pay_plan(rich, 4001, "payment_plan")
    with pytest.raises(LedgerError):
        _pay_plan(rich, 4001, "payment_plan_instalment")
    after = section(_pay_plan(rich, 4000, "payment_plan"), LedgerSection)
    assert (after.current.amount, after.payment_plan.amount) == (5000, 0)
