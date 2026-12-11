"""Rule 13 in `goals.py` (Story 3.6): the measures, the percent, goal 2's window, the
check after month 60 and the progress bar's figure, row by row of the spec's I/O matrix,
on a test kernel. The life goal and `experience_bought` (Story 5.4) come from a stub
slice's facts (Story 2.6's pattern); balances are set on the ledger directly, since the
measures read balances only.
"""

import uuid
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict

from app.shared.engine import goals
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.context import KernelContext
from app.shared.engine.facts import merged_facts
from app.shared.engine.goals import (
    BUFFER_FROM_MONTH,
    GoalProgress,
    GoalResult,
    GoalsSection,
    available_money,
    buffer_measure,
    check,
    debt,
    net_savings,
    percent,
    progress,
    record_month_end,
)
from app.shared.engine.kernel import Kernel, KernelBuilder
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
from app.shared.tests.engine_fixtures import content_set

SEED = 99
TARGET = 100_000
BUFFER = 30_000
PRICE = 60_000


class Stub(BaseModel):
    """The stub slice: the facts `life` and `phone` will provide, and what the ending
    slot saw when it ran."""

    model_config = ConfigDict(frozen=True)
    goal: str | None = "save_big"
    bought: bool = False
    ending_saw: GoalResult | None = None
    ending_ran: bool = False


def _ending(state: Any, ctx: KernelContext, month: int) -> Any:
    stub = section(state, Stub)
    seen = goals.goal_result(state)
    return with_section(state, stub.model_copy(update={"ending_saw": seen, "ending_ran": True}))


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("life_goal", 90, lambda state: section(state, Stub).goal)
    builder.add_fact("experience_bought", 91, lambda state: section(state, Stub).bought)
    builder.add_month_step("ending", 10, _ending)
    return builder.build()


KERNEL = _kernel()
CONFIG = content_set().configs["v1"]


def _started(goal: str | None = "save_big", *, bought: bool = False) -> Any:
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
    return with_section(state, Stub(goal=goal, bought=bought))


def _money(state: Any, *, current: int = 0, savings: int = 0, bsu: int = 0) -> Any:
    book = section(state, LedgerSection)
    return with_section(
        state,
        book.model_copy(
            update={
                "current": Balance(amount=current, parts={"system:pengegave": current})
                if current > 0
                else Balance(amount=current),
                "savings": Balance(amount=savings),
                "bsu": Balance(amount=bsu),
            }
        ),
    )


def _at(state: Any, month: int) -> Any:
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(state, book.model_copy(update={"month": month}))


def _lowest(state: Any, lowest: int | None) -> Any:
    return with_section(state, GoalsSection(lowest_available_from_49=lowest))


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return apply(state, action, content_set(), SEED, KERNEL)


def _facts(state: Any) -> Any:
    return merged_facts(state, KERNEL)


def _progress(state: Any) -> GoalProgress:
    result = progress(state, _facts(state), CONFIG)
    assert result is not None
    return result


def _check(state: Any) -> GoalResult:
    result = check(state, _facts(state), CONFIG)
    assert result is not None
    return result


# --- the measures ----------------------------------------------------------------------------


def test_the_measures_read_balances_and_debt_is_0_with_no_card() -> None:
    state = _money(_started(), current=1_000, savings=2_000, bsu=7_000)
    assert debt(state) == 0
    assert available_money(state) == 3_000
    # BSU counts in net savings (matrix «BSU counts»), not in available money.
    assert net_savings(state) == 10_000
    assert _progress(state).measure == 10_000


def _owing(state: Any, amount: int) -> Any:
    book = section(state, LedgerSection)
    card = Balance(amount=amount, parts={"system:card_interest": amount})
    return with_section(state, book.model_copy(update={"card": card}))


def test_the_card_is_debt_and_keeps_debt_free_from_being_reached() -> None:
    """Story 7.1: what the card owes is debt (rule 13), so it lowers available money and
    net savings, and debt free isn't reached while the card owes anything."""
    state = _owing(_money(_started("debt_free"), current=40_000, savings=2_000), 3_000)
    assert debt(state) == 3_000
    assert available_money(state) == 39_000
    assert net_savings(state) == 39_000
    result = _check(state)
    assert (result.debt, result.reached) == (3_000, False)
    assert _check(_owing(state, 0)).reached is True


def test_a_negative_current_account_counts_as_it_is() -> None:
    state = _money(_started(), current=-437)
    assert available_money(state) == -437
    assert _progress(state).percent == 0


@pytest.mark.parametrize(
    ("measure", "target", "expected"),
    [
        (100_000, 100_000, 100),
        (99_999, 100_000, 99),
        (150_000, 100_000, 100),
        (0, 100_000, 0),
        (-437, 100_000, 0),
        (20_000, 30_000, 66),
        (1, 100_000, 0),
    ],
)
def test_percent_is_floored_and_clamped(measure: int, target: int, expected: int) -> None:
    assert percent(measure, target) == expected


def test_percent_agrees_with_the_threshold_rule_of_story_5_2() -> None:
    # 5.2 passes threshold t when net × 100 ≥ t × target; 100 % shows only then.
    for net in range(99_990, 100_011):
        assert (percent(net, TARGET) >= 100) == (net * 100 >= 100 * TARGET)


# --- goal 1 ------------------------------------------------------------------------------------


def test_goal_1_exactly_at_the_target_is_100_percent_and_reached() -> None:
    state = _money(_started(), savings=TARGET)
    assert _progress(state) == GoalProgress(
        goal="save_big", percent=100, measure=TARGET, target=TARGET, debt=0, bought=None
    )
    assert _check(state).reached is True


def test_goal_1_just_under_is_99_percent_and_not_reached() -> None:
    state = _money(_started(), savings=TARGET - 1)
    assert _progress(state).percent == 99
    assert _check(state).reached is False


# --- goal 2 ------------------------------------------------------------------------------------


def test_goal_2_before_49_is_available_money_against_the_buffer() -> None:
    state = _money(_at(_started("debt_free"), 30), current=5_000, savings=10_000, bsu=9_000)
    got = _progress(state)
    assert (got.measure, got.target, got.percent, got.debt) == (15_000, BUFFER, 50, 0)


def test_goal_2_in_open_month_49_is_this_months_figure() -> None:
    state = _money(_at(_started("debt_free"), BUFFER_FROM_MONTH), savings=40_000)
    assert _progress(state).measure == 40_000


def test_goal_2_in_the_window_takes_the_lower_of_the_lowest_and_today() -> None:
    state = _lowest(_money(_at(_started("debt_free"), 55), savings=40_000), 20_000)
    got = _progress(state)
    assert (got.measure, got.percent) == (20_000, 66)
    # Today lower than the lowest recorded: today counts.
    lower = _money(state, savings=12_000)
    assert buffer_measure(lower) == 12_000


@pytest.mark.parametrize(("lowest", "reached"), [(BUFFER, True), (BUFFER - 1, False)])
def test_goal_2_check_on_the_lowest_month_end(lowest: int, reached: bool) -> None:
    state = _lowest(_money(_at(_started("debt_free"), LAST_MONTH), savings=50_000), lowest)
    result = _check(state)
    assert (result.reached, result.measure, result.target, result.debt) == (
        reached,
        lowest,
        BUFFER,
        0,
    )
    assert result.lowest_available_from_49 == lowest


# --- goal 3 ------------------------------------------------------------------------------------


def test_goal_3_not_bought_is_available_money_against_the_price() -> None:
    state = _money(_started("experience"), current=10_000, savings=20_000)
    got = _progress(state)
    assert (got.percent, got.measure, got.target, got.bought) == (50, 30_000, PRICE, False)
    result = _check(state)
    assert (result.reached, result.target, result.bought) == (False, 0, False)


@pytest.mark.parametrize(("current", "share", "reached"), [(0, 100, True), (-1, 0, False)])
def test_goal_3_bought_is_whether_available_money_is_at_least_0(
    current: int, share: int, reached: bool
) -> None:
    state = _money(_started("experience", bought=True), current=current)
    got = _progress(state)
    assert (got.percent, got.measure, got.target, got.bought) == (share, current, 0, True)
    assert _check(state).reached is reached


def test_no_goal_gives_no_progress_and_no_check() -> None:
    state = _started(None)
    assert progress(state, _facts(state), CONFIG) is None
    assert check(state, _facts(state), CONFIG) is None


# --- record_month_end --------------------------------------------------------------------------


def test_record_keeps_the_lowest_month_end_from_49() -> None:
    state = _started("debt_free")
    seen = []
    for month, available in ((48, 50_000), (49, 31_000), (50, 45_000)):
        state = record_month_end(_money(state, savings=available), month)
        seen.append(section(state, GoalsSection).lowest_available_from_49)
    assert seen == [None, 31_000, 31_000]
    assert section(state, GoalsSection).partial_window is False


def test_a_document_without_the_section_is_marked_a_partial_window() -> None:
    state = _money(_at(_started("debt_free"), 52), savings=40_000)
    document = state.model_dump(mode="json")
    del document["goals"]
    loaded = load_state(KERNEL, document)
    assert section(loaded, GoalsSection) == GoalsSection()
    recorded = record_month_end(loaded, 52)
    stored = section(recorded, GoalsSection)
    assert (stored.lowest_available_from_49, stored.partial_window) == (40_000, True)
    # The check judges on the months recorded and says so.
    assert _check(recorded).partial_window is True


def test_a_document_from_before_3_6_loads_with_an_empty_section() -> None:
    document = _started().model_dump(mode="json")
    del document["goals"]
    assert section(load_state(KERNEL, document), GoalsSection) == GoalsSection()


# --- the month loop from 48 to after 60 -------------------------------------------------------


def test_the_month_loop_records_from_49_and_checks_before_the_ending() -> None:
    state = _money(_at(_started("debt_free"), 48), savings=50_000)
    closes = {48: 50_000, 49: 31_000, 50: 45_000}
    lowest: list[int | None] = []
    while section(state, GameCore).status == "active":
        month = section(state, GameCore).current_month
        state = _money(state, savings=closes.get(month, 40_000))
        state = _continue(state)
        lowest.append(section(state, GoalsSection).lowest_available_from_49)
    assert lowest[:3] == [None, 31_000, 31_000]
    assert lowest[-1] == 31_000
    stored = section(state, GoalsSection)
    assert stored.partial_window is False
    assert stored.goal_result is not None
    assert (stored.goal_result.goal, stored.goal_result.measure) == ("debt_free", 31_000)
    assert stored.goal_result.reached is True
    # The ending slot ran after the check and saw its result.
    stub = section(state, Stub)
    assert stub.ending_ran and stub.ending_saw == stored.goal_result
    assert section(state, GameCore).status == "completed"


def test_the_check_holds_the_measure_progress_showed_in_an_unchanged_month_60() -> None:
    for goal in ("save_big", "debt_free", "experience"):
        state = _lowest(
            _money(_at(_started(goal), LAST_MONTH), current=3_000, savings=42_000), 44_000
        )
        shown = _progress(state)
        done = section(_continue(state), GoalsSection).goal_result
        assert done is not None
        assert done.measure == shown.measure, goal
        assert done.goal == goal
