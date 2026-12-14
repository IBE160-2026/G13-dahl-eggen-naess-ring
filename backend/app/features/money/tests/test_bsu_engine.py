"""The BSU (Story 3.2, rule 9): the deposit, the withdrawal, BSU interest, the December
deduction, the bank and the year end's line, row by row of the spec's I/O matrix, on a
test kernel.

The slice reads the start's setup through `gift_done` and the year's tax through
`tax_this_year` (AD-16); the test kernel's stub slice provides both from its own section
(`work` provides the real one since Story 6.5; a slice's tests can't import another
slice, so `tests/test_bsu.py` runs the BSU with real tax). Its `ending` step records what
the BSU had received when the life ended, so the order of the December step and
`after_last` in month 60 can be seen.
"""

import uuid
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict

from app.features.money import contrib
from app.features.money.engine.bsu import (
    BsuDepositAction,
    BsuWithdrawAction,
    expected_deduction,
    full_deduction,
)
from app.features.money.engine.section import BsuRecord, LastDeposit, MoneySection
from app.features.money.engine.transfer import TransferAction
from app.shared.engine import ledger
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import ChoicesSection, record_choice
from app.shared.engine.context import ViewContext
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerSection, choice_cause, system_cause, year_of
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import YEAR_END_MONEY, view
from app.shared.tests.engine_fixtures import config, content_set, library

SEED = 99
GIFT = system_cause("pengegave")
NBSP = "\u00a0"


class Stub(BaseModel):
    """The stub slice's section: the setup, the year's tax, and what the BSU had received
    when the `ending` step ran."""

    model_config = ConfigDict(frozen=True)
    gift_done: bool = True
    tax: int = 0
    received_at_end: int | None = None


def _record_end(state: Any, ctx: Any, month: int) -> Any:
    received = section(state, MoneySection).bsu.deductions_received
    return with_section(
        state, section(state, Stub).model_copy(update={"received_at_end": received})
    )


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("money")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("gift_done", 90, lambda state: section(state, Stub).gift_done)
    builder.add_fact("tax_this_year", 91, lambda state: section(state, Stub).tax)
    builder.add_month_step("ending", 90, _record_end)
    return builder.build()


KERNEL = _kernel()


def _started(*, current: int = 0, gift_done: bool = True, tax: int = 0) -> Any:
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
    state = with_section(state, Stub(gift_done=gift_done, tax=tax))
    if current:
        state = ledger.receive(state, current, cause=GIFT, flow_class="in", part="other")
    return state


def _deposit(state: Any, amount: Any) -> Any:
    action = BsuDepositAction(type="bsu_deposit", amount=amount)
    return apply(state, action, content_set(), SEED, KERNEL)


def _withdraw(state: Any) -> Any:
    return apply(state, BsuWithdrawAction(type="bsu_withdraw"), content_set(), SEED, KERNEL)


def _refused(make: Any) -> str:
    with pytest.raises(ActionRefused) as refused:
        make()
    return refused.value.code


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return apply(state, action, content_set(), SEED, KERNEL)


def _continue_to(state: Any, month: int) -> Any:
    while section(state, GameCore).current_month < month:
        state = _continue(state)
    return state


def _book(state: Any) -> LedgerSection:
    return section(state, LedgerSection)


def _bsu(state: Any) -> BsuRecord:
    return section(state, MoneySection).bsu


def _view(state: Any) -> Any:
    return view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _bank(state: Any) -> Any:
    return _view(state).bank


def _to_bsu(state: Any) -> Any:
    (direction,) = [d for d in _bank(state).directions if d.id == "to_bsu"]
    return direction


def _facts(state: Any) -> Any:
    return merged_facts(state, KERNEL)


def _money_rows(state: Any) -> list[Any]:
    vctx = ViewContext(
        state=state,
        content=library(),
        config=config(),
        facts=_facts(state),
        nickname="Ola",
        start_content=None,
        start_config=None,
        pending="none",
    )
    return KERNEL.build_rows(vctx)[YEAR_END_MONEY]


def _deposited(*, deposited: int, current: int, month: int = 1, tax: int = 0) -> Any:
    """A BSU with `deposited` put in this calendar year (from the same current account),
    `current` left on the current account, in `month`."""
    state = _continue_to(_started(current=deposited + current, tax=tax), month)
    return _deposit(state, deposited) if deposited else state


# --- the deposit ------------------------------------------------------------------------------


def test_the_first_deposit_opens_the_bsu() -> None:
    state = _started(current=5000)
    after = _deposit(state, 2000)
    book = _book(after)
    assert (book.current.amount, book.bsu.amount) == (3000, 2000)
    assert book.bsu.parts == {GIFT: 2000}
    assert book.entries[-1] == ledger.LedgerEntry(
        flow_class="internal",
        part="transfer",
        amount=2000,
        source="current",
        target="bsu",
        cause=system_cause("bsu_deposit"),
    )
    assert len(book.entries) == len(_book(state).entries) + 1
    assert _bsu(after) == BsuRecord(
        opened=True,
        deposit_year=0,
        deposited=2000,
        last_deposit=LastDeposit(month=1, requested=2000, accepted=2000),
    )
    facts = _facts(after)
    assert (facts["has_bsu"], facts["bsu_closed"], facts["bsu_deposited_this_year"]) == (
        True,
        False,
        2000,
    )
    # A money action is never a choice (AD-9).
    assert section(after, ChoicesSection) == section(state, ChoicesSection)
    assert book.choice_money == {}
    assert cause_link_errors(after) == []
    assert _bank(after).bsu_note is None


def test_a_deposit_carries_the_choice_that_put_the_money_there() -> None:
    """The BSU traces back to the pengegave choice through a deposit (FR-39)."""
    state = _started(current=250)
    state, seq = record_choice(
        state, month=1, event_id="E-000", event_version=1, option=0, stress=0, social=0
    )
    state = ledger.receive(state, 750, cause=choice_cause(seq), flow_class="in", part="other")
    after = _deposit(state, 400)
    assert _book(after).bsu.parts == {GIFT: 100, choice_cause(seq): 300}
    assert cause_link_errors(after) == []


def test_worked_example_14_a_deposit_above_the_cap_left_is_cut() -> None:
    """20 000 deposited this year, a 10 000 deposit: 7 500 goes in, 2 500 stays."""
    state = _deposited(deposited=20_000, current=12_000)
    after = _deposit(state, 10_000)
    book = _book(after)
    assert (book.current.amount, book.bsu.amount) == (4500, 27_500)
    assert book.entries[-1].amount == 7500
    assert _bsu(after).deposited == 27_500
    assert _bsu(after).last_deposit == LastDeposit(month=1, requested=10_000, accepted=7500)
    assert _bank(after).bsu_note == (
        f"Bare 7{NBSP}500{NBSP}kr fikk plass under årets BSU-tak. "
        f"2{NBSP}500{NBSP}kr ble igjen på brukskontoen."
    )


def test_the_note_is_for_the_open_month_only_and_the_latest_deposit() -> None:
    state = _deposit(_deposited(deposited=20_000, current=12_000), 10_000)
    assert _bank(_continue(state)).bsu_note is None
    later = _deposit(_deposit(_deposited(deposited=20_000, current=12_000), 1000), 100)
    assert _bank(later).bsu_note is None


def test_a_used_up_cap_is_refused_and_locks_the_direction() -> None:
    state = _deposited(deposited=27_500, current=1000)
    assert _refused(lambda: _deposit(state, 1)) == "bsu_cap_used"
    direction = _to_bsu(state)
    assert direction.cap_left == 0
    assert direction.locked_reason == "Årets BSU-tak er brukt opp."


def test_a_new_calendar_year_gives_a_new_cap() -> None:
    """27 500 deposited in December of year 1; January (month 13) takes 27 500 again."""
    state = _deposited(deposited=27_500, current=30_000, month=12)
    assert _to_bsu(state).cap_left == 0
    state = _continue(state)
    assert section(state, GameCore).current_month == 13 and year_of(13) == 1
    assert _to_bsu(state).cap_left == 27_500
    assert _facts(state)["bsu_deposited_this_year"] == 0
    after = _deposit(state, 1000)
    assert _bsu(after).deposited == 1000 and _bsu(after).deposit_year == 1
    assert _to_bsu(after).cap_left == 26_500


def test_year_of_is_the_calendar_year_from_january() -> None:
    assert [year_of(month) for month in (1, 12, 13, 24, 25, 60)] == [0, 0, 1, 1, 2, 4]


@pytest.mark.parametrize(("current", "amount"), [(800, 900), (0, 1)])
def test_more_than_the_current_account_is_out_of_range(current: int, amount: int) -> None:
    state = _started(current=current)
    assert _refused(lambda: _deposit(state, amount)) == "amount_out_of_range"


def test_a_negative_current_account_is_out_of_range_and_locked() -> None:
    """Story 3.3's costs take the current account below 0; a deposit from it is refused,
    and the direction's `max` is 0, never the negative balance."""
    state = _started(current=0)
    book = _book(state)
    negative = book.model_copy(update={"current": ledger.Balance(amount=-50, parts={})})
    state = with_section(state, negative)
    assert _refused(lambda: _deposit(state, 1)) == "amount_out_of_range"
    direction = _to_bsu(state)
    assert direction.max == 0
    assert direction.locked_reason == "Du har ingen penger å sette inn."


@pytest.mark.parametrize("amount", [12.5, 12.0])
def test_a_fractional_deposit_is_not_whole(amount: float) -> None:
    assert _refused(lambda: _deposit(_started(current=100), amount)) == "amount_not_whole"


@pytest.mark.parametrize("amount", [0, -5])
def test_a_deposit_of_zero_or_below_is_not_positive(amount: int) -> None:
    assert _refused(lambda: _deposit(_started(current=100), amount)) == "amount_not_positive"


def test_a_deposit_during_setup_is_the_wrong_step() -> None:
    state = _started(current=100, gift_done=False)
    assert _refused(lambda: _deposit(state, 10)) == "wrong_step"
    assert _to_bsu(state).locked_reason == "Du kan flytte penger når oppstarten er ferdig."


def test_the_deposit_checks_come_in_the_spec_order() -> None:
    """wrong_step, bsu_closed, not whole, not positive, cap used, then out of range."""
    assert _refused(lambda: _deposit(_started(gift_done=False), 0.5)) == "wrong_step"
    closed = _withdraw(_deposit(_started(current=100), 10))
    assert _refused(lambda: _deposit(closed, 0.5)) == "bsu_closed"
    assert _refused(lambda: _deposit(_started(), -0.5)) == "amount_not_whole"
    used = _deposited(deposited=27_500, current=0)
    assert _refused(lambda: _deposit(used, 0)) == "amount_not_positive"
    assert _refused(lambda: _deposit(used, 1)) == "bsu_cap_used"
    assert _refused(lambda: _deposit(_started(), 1)) == "amount_out_of_range"


def test_a_deposit_on_a_finished_life_is_game_ended_and_locked() -> None:
    state = _started(current=100)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"status": "completed"}))
    assert _refused(lambda: _deposit(state, 10)) == "game_ended"
    assert _to_bsu(state).locked_reason == "Spillet er avsluttet, så du kan ikke flytte penger."


# --- the withdrawal ---------------------------------------------------------------------------


def test_the_note_is_gone_once_the_bsu_is_withdrawn_the_same_month() -> None:
    state = _deposit(_deposited(deposited=20_000, current=12_000), 10_000)
    assert _bank(state).bsu_note is not None
    assert _bank(_withdraw(state)).bsu_note is None


def test_worked_example_6_ten_thousand_grows_to_10576_in_a_year() -> None:
    """10 000 in the BSU over the opens of months 2-13: 10 576 (576 kr interest)."""
    state = _deposit(_started(current=10_000), 10_000)
    state = _continue_to(state, 13)
    book = _book(state)
    assert book.bsu.amount == 10_576
    assert book.bsu.parts == {GIFT: 10_576}
    assert cause_link_errors(state) == []


def test_bsu_interest_is_its_own_entry_and_writes_no_interest_record() -> None:
    state = _continue(_deposit(_started(current=10_000), 10_000))
    book = _book(state)
    assert book.entries == [
        ledger.LedgerEntry(
            flow_class="interest",
            part="earned",
            amount=47,
            source=None,
            target="bsu",
            cause=system_cause("bsu_interest"),
            # The 10 000 kr deposited came from the pengegave and keeps its cause, so the
            # whole interest is its share (Story 9.1's shares).
            shares={system_cause("pengegave"): 47},
        )
    ]
    # Savings are 0: the savings record says so, and the hub shows no chip for the BSU.
    record = section(state, MoneySection).interest
    assert record is not None and (record.basis, record.amount) == (0, 0)
    assert _view(state).hub.chips == []
    (newest,) = _bank(state).entries
    assert (newest.key, newest.kind, newest.text) == (
        "rate",
        "interest_earned_bsu",
        "Post interest_earned_bsu",
    )


def test_the_interest_sheets_last_line_is_the_savings_interest_only() -> None:
    """Savings of 5 048 kr and a BSU of 10 000 kr: `interest/earned` is 12 + 47 kr, and the
    chip and its sheet's last line say 12 kr, the savings interest credited this month."""
    state = _started(current=15_048)
    move = TransferAction(type="transfer", source="current", amount=5048)
    state = _deposit(apply(state, move, content_set(), SEED, KERNEL), 10_000)
    state = _continue(state)
    assert _book(state).totals["interest"] == {"earned": 59}
    (chip,) = _view(state).hub.chips
    assert chip.amount == section(state, MoneySection).interest.amount == 12
    assert chip.sheet.lines[-1] == f"≈ 12{NBSP}kr denne måneden"


def test_a_withdrawal_pays_out_the_whole_bsu_and_closes_it() -> None:
    state = _continue_to(_deposit(_started(current=10_000), 10_000), 13)
    assert _book(state).bsu.amount == 10_576
    after = _withdraw(state)
    book = _book(after)
    assert (book.current.amount, book.bsu.amount) == (10_576, 0)
    assert book.current.parts == {GIFT: 10_576}
    assert book.entries[-1] == ledger.LedgerEntry(
        flow_class="internal",
        part="transfer",
        amount=10_576,
        source="bsu",
        target="current",
        cause=system_cause("bsu_withdrawal"),
    )
    assert not any(e.part == "bsu_deduction" for e in book.entries)
    assert _bsu(after).closed_month == 13
    facts = _facts(after)
    assert (facts["has_bsu"], facts["bsu_closed"]) == (False, True)
    assert section(after, ChoicesSection) == section(state, ChoicesSection)
    assert cause_link_errors(after) == []


def test_a_withdrawal_takes_back_the_deductions_received() -> None:
    """BSU 5 000 with 124 kr received: 124 kr out as `out/bsu_deduction`, 4 876 kr paid."""
    state = _deposit(_started(current=5000), 5000)
    money = section(state, MoneySection)
    state = with_section(
        state,
        money.model_copy(update={"bsu": money.bsu.model_copy(update={"deductions_received": 124})}),
    )
    after = _withdraw(state)
    book = _book(after)
    assert (book.current.amount, book.bsu.amount) == (4876, 0)
    clawback, payout = book.entries[-2:]
    assert (clawback.flow_class, clawback.part, clawback.amount) == ("out", "bsu_deduction", 124)
    assert (clawback.source, clawback.target) == ("bsu", None)
    assert clawback.cause == system_cause("bsu_withdrawal")
    assert (payout.amount, payout.source, payout.target) == (4876, "bsu", "current")
    assert book.totals["out"] == {"bsu_deduction": 124}
    # The deduction came in under a system cause, so no choice's money changes.
    assert book.choice_money == {}


def test_the_clawback_is_taken_from_the_bsus_parts_in_proportion() -> None:
    state = _started(current=250)
    state, seq = record_choice(
        state, month=1, event_id="E-000", event_version=1, option=0, stress=0, social=0
    )
    cause = choice_cause(seq)
    state = ledger.receive(state, 750, cause=cause, flow_class="in", part="other")
    state = _deposit(state, 1000)
    money = section(state, MoneySection)
    state = with_section(
        state,
        money.model_copy(update={"bsu": money.bsu.model_copy(update={"deductions_received": 100})}),
    )
    after = _withdraw(state)
    # 100 kr out of 250 (gift) and 750 (choice): 25 and 75; the rest moves with its parts.
    assert _book(after).current.parts == {GIFT: 225, cause: 675}
    assert _book(after).choice_money == {cause: 750}
    assert cause_link_errors(after) == []


def test_after_the_withdrawal_the_bsu_is_closed_for_both_actions() -> None:
    closed = _withdraw(_deposit(_started(current=500), 100))
    assert _refused(lambda: _deposit(closed, 10)) == "bsu_closed"
    assert _refused(lambda: _withdraw(closed)) == "bsu_closed"
    assert _to_bsu(closed).locked_reason == "BSU-en er avsluttet."


def test_with_no_bsu_a_withdrawal_is_refused() -> None:
    assert _refused(lambda: _withdraw(_started(current=500))) == "no_bsu"


def test_the_withdrawal_checks_come_in_the_spec_order() -> None:
    assert _refused(lambda: _withdraw(_started(gift_done=False))) == "wrong_step"
    closed = _withdraw(_deposit(_started(current=500), 100))
    assert _refused(lambda: _withdraw(closed)) == "bsu_closed"
    assert _refused(lambda: _withdraw(_started())) == "no_bsu"


def test_withdraw_all_keeps_the_clawback_off_a_negative_current_account() -> None:
    """The clawback comes from the BSU, so a current account below 0 (Story 3.4) can't
    break it."""
    state = _deposit(_started(current=1000), 1000)
    book = _book(state)
    state = with_section(
        state, book.model_copy(update={"current": ledger.Balance(amount=-300, parts={})})
    )
    after = ledger.withdraw_all(
        state, source="bsu", cause=system_cause("bsu_withdrawal"), clawback=100
    )
    assert (_book(after).current.amount, _book(after).bsu.amount) == (600, 0)


# --- the December deduction -------------------------------------------------------------------


def test_rule_9_1235_kr_deposited_gives_124_kr_in_december() -> None:
    state = _deposited(deposited=1235, current=0, month=12, tax=5000)
    assert expected_deduction(state, _facts(state), config()) == 124
    after = _continue(state)
    assert section(after, GameCore).current_month == 13
    closed = _book(after).closed[-1]
    assert closed.month == 12 and closed.totals["in"]["bsu_deduction"] == 124
    assert _book(after).current.amount == 124
    assert _book(after).current.parts == {system_cause("bsu_deduction"): 124}
    assert _bsu(after).deductions_received == 124
    assert cause_link_errors(after) == []


def test_the_deduction_is_capped_by_the_years_deposits_and_its_tax() -> None:
    state = _deposited(deposited=27_500, current=0, month=12, tax=1000)
    assert expected_deduction(state, _facts(state), config()) == 1000
    rich = with_section(state, section(state, Stub).model_copy(update={"tax": 99_999}))
    assert expected_deduction(rich, _facts(rich), config()) == 2750


def test_the_deduction_counts_only_this_years_deposits() -> None:
    state = _deposited(deposited=5000, current=0, month=11, tax=9000)
    assert _bsu(_continue(state)).deductions_received == 0  # November: no step
    state = _continue_to(state, 12)
    assert expected_deduction(state, _facts(state), config()) == 500
    after = _continue_to(state, 24)
    # Year 2 had no deposits: nothing more in December of year 2.
    assert _bsu(after).deductions_received == 500


def test_with_no_tax_the_deduction_is_0_with_no_ledger_call() -> None:
    state = _deposited(deposited=10_000, current=0, month=12, tax=0)
    after = _continue(state)
    assert _book(after).closed[-1].totals.get("in", {}).get("bsu_deduction") is None
    assert _bsu(after).deductions_received == 0
    (row,) = _money_rows(state)
    assert row.id == "money.bsu_deduction"
    assert row.text == f"Fradrag 0{NBSP}kr. Ingen skatt. 5,61{NBSP}% mot 2,87{NBSP}%."


def test_a_bsu_closed_this_year_gets_no_deduction_and_no_row() -> None:
    """Deposit in March, withdraw in June: no December deduction, no year-end row."""
    state = _continue_to(_started(current=5000, tax=5000), 3)
    state = _deposit(state, 2000)
    state = _withdraw(_continue_to(state, 6))
    state = _continue_to(state, 12)
    assert _money_rows(state) == []
    assert expected_deduction(state, _facts(state), config()) == 0
    after = _continue(state)
    assert _bsu(after).deductions_received == 0
    assert "in" not in _book(after).closed[-1].totals


def test_no_bsu_no_row() -> None:
    assert _money_rows(_continue_to(_started(current=100, tax=100), 12)) == []


def test_the_year_end_line_equals_what_december_pays() -> None:
    """AC: the line's amount is what the step pays when the player continues with no
    money action between."""
    state = _deposited(deposited=3333, current=0, month=12, tax=5000)
    (row,) = _money_rows(state)
    assert row.text == f"Fradrag 333{NBSP}kr. Kommer når du fortsetter."
    after = _continue(state)
    assert _book(after).closed[-1].totals["in"]["bsu_deduction"] == 333


def test_with_tax_but_no_deposits_this_year_the_row_says_so() -> None:
    state = _deposited(deposited=1000, current=0, month=12, tax=5000)
    state = _continue_to(state, 24)
    (row,) = _money_rows(state)
    assert row.text == f"Fradrag 0{NBSP}kr. Ingen innskudd i år."


def test_a_deduction_cut_to_the_years_tax_says_so_and_names_the_tax() -> None:
    """#306: 27 500 deposited gives 2 750 kr, the tax is 1 000 kr: the line says 1 000 kr
    and that the deduction can't be larger than the year's tax, and December pays it."""
    state = _deposited(deposited=27_500, current=0, month=12, tax=1000)
    assert (
        full_deduction(state, config()),
        expected_deduction(state, _facts(state), config()),
    ) == (
        2750,
        1000,
    )
    (row,) = _money_rows(state)
    assert row.text == f"Fradrag 1{NBSP}000{NBSP}kr. Ikke over skatten, 1{NBSP}000{NBSP}kr."
    assert _book(_continue(state)).closed[-1].totals["in"]["bsu_deduction"] == 1000


def test_a_deduction_rounded_to_0_kr_says_so() -> None:
    """#306: 4 kr deposited gives 10 % × 4 = 0.4, rounded to 0 kr, with tax above 0."""
    state = _deposited(deposited=4, current=0, month=12, tax=5000)
    assert full_deduction(state, config()) == 0
    (row,) = _money_rows(state)
    assert row.text == f"Fradrag 0{NBSP}kr. For lite satt inn."
    after = _continue(state)
    assert "in" not in _book(after).closed[-1].totals
    # 5 kr is the first deposit that gives a deduction: 0.5 rounds half up to 1 kr.
    five = _deposited(deposited=5, current=0, month=12, tax=5000)
    (row,) = _money_rows(five)
    assert row.text == f"Fradrag 1{NBSP}kr. Kommer når du fortsetter."


def test_a_deduction_equal_to_the_tax_is_not_cut() -> None:
    """#306's boundary: 10 000 kr deposited gives 1 000 kr, and with exactly 1 000 kr of
    tax nothing is cut, so the line is the plain amount, not `deduction.limited`."""
    state = _deposited(deposited=10_000, current=0, month=12, tax=1000)
    (row,) = _money_rows(state)
    assert row.text == f"Fradrag 1{NBSP}000{NBSP}kr. Kommer når du fortsetter."
    cut = _deposited(deposited=10_000, current=0, month=12, tax=999)
    (row,) = _money_rows(cut)
    assert row.text == f"Fradrag 999{NBSP}kr. Ikke over skatten, 999{NBSP}kr."


def test_the_deduction_line_picks_no_tax_first_then_no_deposits() -> None:
    """The order of the lines: no tax wins over a rounded or cut deduction, and no deposits
    over a rounded one."""
    rounded_no_tax = _deposited(deposited=4, current=0, month=12, tax=0)
    (row,) = _money_rows(rounded_no_tax)
    assert row.text.endswith(f"Ingen skatt. 5,61{NBSP}% mot 2,87{NBSP}%.")
    no_deposits = _continue_to(_deposited(deposited=4, current=0, month=12, tax=5000), 24)
    (row,) = _money_rows(no_deposits)
    assert row.text == f"Fradrag 0{NBSP}kr. Ingen innskudd i år."


def test_month_60_pays_the_deduction_before_the_ending() -> None:
    """27 500 deposited in year 5, tax 9 000: the December step pays 2 750 before
    `after_last` (rule 9: before the rule 13 check). From month 37 the mobile and the
    ticket are charged (Story 3.3), so the current account holds them for months 37-49."""
    bills = 13 * (299 + 238)
    state = _deposited(deposited=27_500, current=bills, month=49, tax=9000)
    state = _continue_to(state, 60)
    before = _bsu(state).deductions_received
    (row,) = _money_rows(state)
    assert row.text.startswith(f"Fradrag 2{NBSP}750{NBSP}kr.")
    after = _continue(state)
    assert section(after, GameCore).status == "completed"
    assert _bsu(after).deductions_received == before + 2750
    # The stub's `ending` step saw the deduction already paid.
    assert section(after, Stub).received_at_end == before + 2750
    assert _book(after).closed[-1].totals["in"]["bsu_deduction"] == 2750


# --- the bank ---------------------------------------------------------------------------------


def test_the_bank_offers_the_bsu_deposit_as_a_third_direction() -> None:
    bank = _bank(_started(current=1000))
    assert [(d.id, d.kind, d.source, d.target) for d in bank.directions] == [
        ("to_savings", "transfer", "current", "savings"),
        ("to_current", "transfer", "savings", "current"),
        ("to_bsu", "bsu_deposit", "current", "bsu"),
    ]
    assert [d.cap_left for d in bank.directions] == [None, None, 27_500]
    to_bsu = bank.directions[2]
    assert (to_bsu.min, to_bsu.max, to_bsu.locked_reason) == (1, 1000, None)
    assert to_bsu.range_hint == (
        f"Fra 1{NBSP}kr til 1{NBSP}000{NBSP}kr. Igjen av årets BSU-tak: 27{NBSP}500{NBSP}kr."
    )
    assert to_bsu.range_error == f"Velg et beløp fra 1{NBSP}kr til 1{NBSP}000{NBSP}kr."
    # No BSU yet: no row and no withdrawal.
    assert [a.key for a in bank.accounts] == ["current", "savings"]
    assert bank.bsu_withdraw is None and bank.bsu_note is None


def test_an_open_bsu_shows_its_row_and_the_withdrawal() -> None:
    state = _deposit(_started(current=1000), 400)
    money = section(state, MoneySection)
    state = with_section(
        state,
        money.model_copy(update={"bsu": money.bsu.model_copy(update={"deductions_received": 40})}),
    )
    bank = _bank(state)
    bsu = bank.accounts[2]
    assert (bsu.key, bsu.title, bsu.sub, bsu.amount, bsu.amount_text) == (
        "bsu",
        "BSU",
        f"5,61{NBSP}% rente i året",
        400,
        f"400{NBSP}kr",
    )
    withdraw = bank.bsu_withdraw
    assert withdraw is not None
    assert (withdraw.payout, withdraw.clawback) == (360, 40)
    assert (withdraw.payout_text, withdraw.clawback_text) == (f"360{NBSP}kr", f"40{NBSP}kr")
    assert withdraw.sentence == "BSU-en avsluttes for resten av spillet."
    assert withdraw.locked_reason is None
    (newest, *_) = bank.entries
    assert (newest.key, newest.kind, newest.text) == ("move", "to_bsu", "Post to_bsu")


def test_a_closed_bsu_reads_avsluttet_and_offers_no_withdrawal() -> None:
    state = _withdraw(_deposit(_started(current=1000), 400))
    bank = _bank(state)
    assert (bank.accounts[2].sub, bank.accounts[2].amount) == ("Avsluttet", 0)
    assert bank.bsu_withdraw is None
    assert bank.directions[2].locked_reason == "BSU-en er avsluttet."
    (newest, *_) = bank.entries
    assert (newest.kind, newest.amount) == ("from_bsu", 400)


def test_a_finished_life_locks_the_withdrawal() -> None:
    state = _deposit(_started(current=1000), 400)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"status": "completed"}))
    withdraw = _bank(state).bsu_withdraw
    assert withdraw is not None
    assert withdraw.locked_reason == "Spillet er avsluttet, så du kan ikke flytte penger."


def test_a_deposit_leaves_savings_alone_and_moves_only_the_amount_from_current() -> None:
    """The BSU is its own balance: the current account and savings stay as they were."""
    state = _deposit(_started(current=20_100), 20_000)
    book = _book(state)
    assert (book.current.amount, book.savings.amount, book.bsu.amount) == (100, 0, 20_000)


def test_a_document_from_before_story_3_2_reads_with_defaults() -> None:
    state = _started(current=100)
    raw = state.model_dump(mode="json")
    del raw["money"]["bsu"]
    del raw["ledger"]["bsu"]
    loaded = type(state).model_validate(raw)
    assert _bsu(loaded) == BsuRecord()
    assert _book(loaded).bsu == ledger.Balance()
    assert [a.key for a in _bank(loaded).accounts] == ["current", "savings"]
