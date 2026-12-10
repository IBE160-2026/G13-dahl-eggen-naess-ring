"""Rule 8's triggers in `triggers.py` (Story 4.4): the trigger true today, the kernel step
that keeps the last two month-ends, and the loss helpers the ending reads, on a test
kernel and on prepared trigger records (the card and the loans come with Epic 7).
"""

import uuid
from typing import Any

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
    MonthEndTriggers,
    Trigger,
    TriggersSection,
    at_month_end,
    loss_triggers,
    new_at_last,
    record_month_end,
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
    state = record_month_end(_current(state, -400), merged_facts(state, KERNEL), CONFIG, 58)
    state = record_month_end(_current(state, 100), merged_facts(state, KERNEL), CONFIG, 59)
    state = record_month_end(_current(state, -1), merged_facts(state, KERNEL), CONFIG, 60)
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
    state = _records(
        _started(), (58, ("missed_minimum",)), (59, ("missed_minimum",)), (60, ())
    )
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
