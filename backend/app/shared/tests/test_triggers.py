"""Rule 8's triggers in `triggers.py` (Story 4.4): the trigger true today, the kernel step
that keeps the last two month-ends, and the loss helpers the ending reads, on a test
kernel and on prepared trigger records (the card and the loans come with Epic 7).

Story 7.5: the missed-minimum and debt triggers from facts (F4, worked example 9), the
cadence of crisis months and the opening recheck (worked examples 10 and 11) and the check
before continuing. The test kernel has no slice, so the facts are given in place of their
providers' values (`credit`'s own tests cover the providers).
"""

import uuid
from fractions import Fraction
from typing import Any

import pytest

from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import MONTH_STEPS, Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.state import (
    LAST_MONTH,
    GameCore,
    load_state,
    new_state,
    section,
    with_section,
)
from app.shared.engine.triggers import (
    TRIGGERS,
    CrisisCheck,
    CrisisMonth,
    MonthEndTriggers,
    Trigger,
    TriggersSection,
    at_month_end,
    can_start,
    crisis_check,
    crisis_due,
    crisis_in,
    debt_line,
    first_crisis_month,
    loss_triggers,
    new_at_last,
    recheck_crisis,
    record_triggers,
    skipped_in,
    true_triggers,
)
from app.shared.tests.engine_fixtures import content_set

SEED = 7


def _kernel() -> Kernel:
    builder = KernelBuilder()
    return builder.build()


KERNEL = _kernel()
CONFIG = content_set().configs["v1"]


def _started() -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    return apply(
        state,
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        content_set(),
        SEED,
        KERNEL,
    )


def _current(state: Any, amount: int) -> Any:
    book = section(state, LedgerSection)
    balance = (
        Balance(amount=amount, parts={"system:pengegave": amount})
        if amount > 0
        else Balance(amount=amount)
    )
    return with_section(state, book.model_copy(update={"current": balance}))


def _at(state: Any, month: int) -> Any:
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(state, book.model_copy(update={"month": month}))


def _records(state: Any, *records: tuple[int, tuple[Trigger, ...]]) -> Any:
    """Prepared month-end records, oldest first (the last two are kept)."""
    kept = [MonthEndTriggers(month=month, true=true) for month, true in records][-2:]
    previous = kept[0] if len(kept) == 2 else None
    return with_section(state, TriggersSection(previous=previous, latest=kept[-1]))


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return apply(state, action, content_set(), SEED, KERNEL)


def _true(state: Any) -> tuple[Trigger, ...]:
    return true_triggers(state, merged_facts(state, KERNEL), CONFIG)


# --- rule 8 today --------------------------------------------------------------------------


def test_the_triggers_are_in_rule_8s_order() -> None:
    assert TRIGGERS == ("below_zero", "missed_minimum", "debt")


def test_below_zero_is_a_current_account_below_0() -> None:
    state = _started()
    assert _true(_current(state, -1)) == ("below_zero",)
    assert _true(_current(state, 0)) == ()
    assert _true(_current(state, 400)) == ()


def test_the_step_runs_before_the_close_in_the_continue_phase() -> None:
    names = [name for _, _, name in MONTH_STEPS]
    assert names.index("december_bsu") < names.index("triggers") < names.index("close_month")


def test_the_step_keeps_the_last_two_month_ends() -> None:
    state = _started()
    state = record_triggers(_current(state, -400), merged_facts(state, KERNEL), CONFIG, 58)
    state = record_triggers(_current(state, 100), merged_facts(state, KERNEL), CONFIG, 59)
    state = record_triggers(_current(state, -1), merged_facts(state, KERNEL), CONFIG, 60)
    own = section(state, TriggersSection)
    assert own.previous == MonthEndTriggers(month=59, true=())
    assert own.latest == MonthEndTriggers(month=60, true=("below_zero",))
    assert at_month_end(state, 58) is None


# --- the loss rule on prepared records -----------------------------------------------------


def test_a_trigger_at_59_and_60_is_a_loss() -> None:
    state = _records(_started(), (59, ("below_zero",)), (60, ("below_zero",)))
    assert loss_triggers(state) == ("below_zero",)
    assert new_at_last(state) == ()


def test_a_trigger_first_true_at_60_is_no_loss_but_is_new() -> None:
    state = _records(_started(), (59, ()), (60, ("below_zero",)))
    assert loss_triggers(state) == ()
    assert new_at_last(state) == ("below_zero",)


def test_example_11_minimum_missed_at_58_and_59_and_paid_at_60_is_no_loss() -> None:
    state = _records(_started(), (58, ("missed_minimum",)), (59, ("missed_minimum",)), (60, ()))
    assert loss_triggers(state) == ()
    assert new_at_last(state) == ()


def test_another_trigger_at_59_than_at_60_is_no_loss() -> None:
    state = _records(_started(), (59, ("missed_minimum",)), (60, ("below_zero",)))
    assert loss_triggers(state) == ()
    assert new_at_last(state) == ("below_zero",)


def test_a_skipped_crisis_between_59_and_60_still_counts_only_the_month_ends() -> None:
    # Month 60's opening re-check skipped its crisis (Epic 7); only the two ends count.
    state = _records(_started(), (59, ("below_zero",)), (60, ("below_zero", "debt")))
    assert loss_triggers(state) == ("below_zero",)
    assert new_at_last(state) == ("debt",)


def test_an_earlier_record_never_counts_as_month_59s() -> None:
    state = _records(_started(), (58, ("below_zero",)), (60, ("below_zero",)))
    assert loss_triggers(state) == ()
    assert new_at_last(state) == ("below_zero",)


def test_no_records_is_no_loss() -> None:
    state = _started()
    assert loss_triggers(state) == ()
    assert new_at_last(state) == ()


# --- the month loop and an old document ----------------------------------------------------


def test_the_month_loop_records_each_month_end_and_a_loss_after_60() -> None:
    state = _current(_at(_started(), 58), 500)
    state = _continue(state)
    assert section(state, TriggersSection).latest == MonthEndTriggers(month=58, true=())
    state = _continue(_current(state, -400))
    assert section(state, TriggersSection).latest == MonthEndTriggers(
        month=59, true=("below_zero",)
    )
    state = _continue(_current(state, -400))
    assert section(state, GameCore).status == "completed"
    assert loss_triggers(state) == ("below_zero",)


def test_the_month_loop_with_the_account_restored_in_60_is_no_loss() -> None:
    state = _continue(_current(_at(_started(), 59), -400))
    state = _continue(_current(state, 0))
    assert section(state, GameCore).status == "completed"
    assert loss_triggers(state) == ()


def test_a_document_from_before_4_4_loads_and_cant_be_a_loss() -> None:
    state = _current(_at(_started(), LAST_MONTH), -400)
    document = state.model_dump(mode="json")
    del document["triggers"]
    loaded = load_state(KERNEL, document)
    assert section(loaded, TriggersSection) == TriggersSection()
    done = _continue(loaded)
    # Only month 60's end is recorded: no month-59 record, so no loss, but it is new.
    assert loss_triggers(done) == ()
    assert new_at_last(done) == ("below_zero",)


# --- Story 7.5: the card and debt triggers (F4, worked example 9) --------------------------


def _with(state: Any, **facts: object) -> tuple[Trigger, ...]:
    """The triggers true on `state` with `facts` in place of the providers' values."""
    return true_triggers(state, {**merged_facts(state, KERNEL), **facts}, CONFIG)


def test_f4_missed_minimum_is_two_missed_bills_in_a_row() -> None:
    state = _current(_started(), 0)
    assert _with(state, card_minimum_missed_months=2) == ("missed_minimum",)
    assert _with(state, card_minimum_missed_months=3) == ("missed_minimum",)
    assert _with(state, card_minimum_missed_months=1) == ()
    # The fact is 0 once nothing is overdue (`credit`), so a paid minimum is no trigger.
    assert _with(state, card_minimum_missed_months=0) == ()


def test_f4_debt_is_net_debt_above_the_line() -> None:
    state = _current(_started(), 0)
    wage = Fraction(8452)
    assert _with(state, net_debt_excl_family=26000, average_wage_3m=wage) == ("debt",)
    assert _with(state, net_debt_excl_family=25356, average_wage_3m=wage) == ()


@pytest.mark.parametrize(
    ("net_debt", "average", "expected"),
    [
        # (a) card 9 000 + consumer loan 17 000, no savings: 26 000 > 25 356.
        (26000, Fraction(8452), ("debt",)),
        # (b) the 17 000 is a family loan, which doesn't count: 9 000.
        (9000, Fraction(8452), ()),
        # (c) as (a) with 2 000 in savings: 24 000.
        (24000, Fraction(8452), ()),
        # (d) no wage for three months: the floor, 5 000.
        (4000, Fraction(0), ()),
        (6000, Fraction(0), ("debt",)),
        # (f) as (a) with 2 000 on the current account: 24 000.
        (24000, Fraction(8452), ()),
    ],
)
def test_worked_example_9(net_debt: int, average: Fraction, expected: tuple[Trigger, ...]) -> None:
    state = _current(_started(), 0)
    assert _with(state, net_debt_excl_family=net_debt, average_wage_3m=average) == expected


def test_the_debt_line_is_exact_and_at_least_the_floor() -> None:
    facts = merged_facts(_started(), KERNEL)
    assert debt_line({**facts, "average_wage_3m": Fraction(8452)}, CONFIG) == 25356
    # An average of 8 452 1/3 makes the line 25 357 exactly: 25 357 is not above it.
    line = debt_line({**facts, "average_wage_3m": Fraction(25357, 3)}, CONFIG)
    assert line == 25357
    state = _current(_started(), 0)
    assert _with(state, net_debt_excl_family=25357, average_wage_3m=Fraction(25357, 3)) == ()
    assert debt_line({**facts, "average_wage_3m": Fraction(1000)}, CONFIG) == 5000


def test_all_three_triggers_in_rule_8s_order() -> None:
    state = _current(_started(), -1)
    true = _with(state, card_minimum_missed_months=2, net_debt_excl_family=6000)
    assert true == ("below_zero", "missed_minimum", "debt")


# --- Story 7.5: the cadence (worked examples 10 and 11) ------------------------------------


def _end(state: Any, month: int, current: int) -> Any:
    """Month `month` ends with `current` on the current account (the kernel step)."""
    state = _current(state, current)
    return record_triggers(state, merged_facts(state, KERNEL), CONFIG, month)


def _open(state: Any, month: int, current: int) -> Any:
    """Month `month` opens with `current` on the current account: the opening recheck."""
    state = _current(_at(state, month), current)
    return recheck_crisis(state, merged_facts(state, KERNEL), CONFIG, month)


def _crisis(state: Any) -> int | None:
    crisis = section(state, TriggersSection).crisis
    return crisis.month if crisis is not None else None


def test_worked_example_10_cadence() -> None:
    state = _started()
    # Below zero at the end of month 40: crisis in month 41.
    state = _open(_end(state, 40, -400), 41, -500)
    assert section(state, TriggersSection).crisis == CrisisMonth(month=41, true=("below_zero",))
    assert crisis_in(state, 41) is not None
    # Months 42-43: the cooldown; the trigger is shown with month 44.
    state = _open(_end(state, 41, -500), 42, -600)
    assert _crisis(state) == 41 and not crisis_due(state, CONFIG, 42)
    assert first_crisis_month(state, CONFIG, 42) == 44
    state = _open(_end(state, 42, -600), 43, -700)
    assert _crisis(state) == 41
    assert first_crisis_month(state, CONFIG, 43) == 44
    # Still below zero at the end of month 43: crisis in month 44.
    state = _open(_end(state, 43, -700), 44, -800)
    assert _crisis(state) == 44
    # The account is back above 0 for 45; debt passes the line at its end, but 46 is still
    # in the cooldown; still true at the end of 46: crisis in 47.
    debt = {"net_debt_excl_family": 6000}
    state = _current(_at(state, 45), 100)
    state = record_triggers(state, {**merged_facts(state, KERNEL), **debt}, CONFIG, 45)
    assert at_month_end(state, 45) == MonthEndTriggers(month=45, true=("debt",))
    state = recheck_crisis(_at(state, 46), {**merged_facts(state, KERNEL), **debt}, CONFIG, 46)
    assert _crisis(state) == 44
    state = record_triggers(state, {**merged_facts(state, KERNEL), **debt}, CONFIG, 46)
    state = recheck_crisis(_at(state, 47), {**merged_facts(state, KERNEL), **debt}, CONFIG, 47)
    assert _crisis(state) == 47


def test_worked_example_10_a_due_month_cleared_at_its_opening_is_skipped() -> None:
    state = _started()
    state = _open(_end(state, 50, -400), 51, 300)
    own = section(state, TriggersSection)
    # No crisis, no cooldown: only the note.
    assert own.crisis is None and own.skipped == 51
    assert skipped_in(state, 51) and not skipped_in(state, 52)
    assert crisis_in(state, 51) is None
    # No cooldown started: a trigger at the end of 51 makes 52 a crisis month.
    state = _open(_end(state, 51, -100), 52, -200)
    assert _crisis(state) == 52


def test_a_month_after_no_trigger_is_not_due() -> None:
    state = _open(_end(_started(), 20, 100), 21, -400)
    assert section(state, TriggersSection) == TriggersSection(
        latest=MonthEndTriggers(month=20, true=())
    )


def test_worked_example_11_month_60_is_a_crisis_month_despite_the_cooldown() -> None:
    state = _started()
    state = _open(_end(state, 58, -400), 59, -500)
    assert _crisis(state) == 59
    # Still true at the end of 59: month 60 is a crisis month in the cooldown.
    assert can_start(state, CONFIG, 60)
    state = _open(_end(state, 59, -500), 60, -600)
    assert _crisis(state) == 60


def test_the_check_names_the_first_month_a_crisis_can_start() -> None:
    state = _open(_end(_started(), 40, -400), 41, -500)
    facts = merged_facts(state, KERNEL)
    # In the crisis month itself the first is after the cooldown.
    assert crisis_check(state, facts, CONFIG, 41) == CrisisCheck(true=("below_zero",), month=44)
    assert crisis_check(_at(state, 43), facts, CONFIG, 43).month == 44
    assert crisis_check(_at(state, 44), facts, CONFIG, 44).month == 45
    # Never past 60, and none in month 60.
    late = with_section(state, TriggersSection(crisis=CrisisMonth(month=58)))
    assert crisis_check(_at(late, 58), facts, CONFIG, 58).month == 60
    assert crisis_check(_at(late, 59), facts, CONFIG, 59).month == 60
    assert crisis_check(_at(late, 60), facts, CONFIG, 60).month is None
    # No trigger: nothing true, the month all the same.
    calm = _current(_started(), 100)
    assert crisis_check(calm, merged_facts(calm, KERNEL), CONFIG, 10) == CrisisCheck(month=11)


def test_the_check_in_month_60_names_the_loss_overlap() -> None:
    state = _current(_at(_records(_started(), (58, ()), (59, ("below_zero",))), 60), -1)
    facts = merged_facts(state, KERNEL)
    assert crisis_check(state, facts, CONFIG, 60).loss == ("below_zero",)
    # A trigger new in month 60 is no loss.
    fresh = _current(_at(_records(_started(), (58, ()), (59, ())), 60), -1)
    check = crisis_check(fresh, merged_facts(fresh, KERNEL), CONFIG, 60)
    assert check.true == ("below_zero",) and check.loss == ()


def test_a_document_from_before_7_5_loads_with_no_crisis() -> None:
    state = _records(_started(), (40, ("below_zero",)))
    document = state.model_dump(mode="json")
    del document["triggers"]["crisis"]
    del document["triggers"]["skipped"]
    loaded = load_state(KERNEL, document)
    own = section(loaded, TriggersSection)
    assert own.crisis is None and own.skipped is None
    assert own.latest == MonthEndTriggers(month=40, true=("below_zero",))
