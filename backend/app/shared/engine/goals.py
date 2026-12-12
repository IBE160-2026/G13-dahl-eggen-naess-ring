"""Rule 13's measures and the life goals (AD-9, spine «Shared kernel: engine»). Pure.

The measures read the ledger's balances only, never the month totals, and belongings
never count. Any engine code may call them; `ledger.py` never calls this module.

- `debt(state)`: the one definition of debt, the card, consumer loans, payment plans and
  family loans. 0 until Epic 7 puts them in the ledger.
- `available_money(state)`: the current account plus savings, less debt.
- `net_savings(state)`: available money plus the BSU (Story 3.2). Story 5.2 started this
  module with it for goal 1's threshold messages.

Story 3.6 adds the rest. The kernel section `goals` (`GoalsSection`) keeps goal 2's
window and the check's result:

- `record_month_end(state, month)`, the kernel step `record_month_end` after each month
  close: nothing before month 49 (`BUFFER_FROM_MONTH`, rule 13's fixed window); from 49 it
  keeps the lowest available money at a month's end. A close after 49 that finds no value
  yet means month 49's close was never recorded, so the document was stored before this
  code (the section took its default): it records from this close and marks the window
  partial.
- `check(state, facts, config)`, the kernel step `goal_check` after month 60, before the
  ending: the `GoalResult` the ending (Story 4.4) reads, stored as `goal_result`.
- `progress(state, facts, config)`: the progress bar's figure. It uses the same measure
  per goal as `check`, so the bar and the verdict after month 60 can't drift (FR-9c).

Goal 1 is net savings against `goal_target_save_big`. Goal 2 is the buffer measure
(available money, or the lower of `lowest_available_from_49` and available money once a
month from 49 is recorded) against `goal_buffer_debt_free`, and needs no debt at 20. Goal
3 is available money: against `experience_price` until it is bought (`experience_bought`,
Story 5.4), then whether it is at least 0. A measure equal to its target counts as reached.
"""

from collections.abc import Mapping
from typing import cast

from pydantic import BaseModel, ConfigDict

from app.shared.engine.content_model import ConfigVersion, LifeGoal
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.state import section, with_section

# Rule 13's fixed window for goal 2: the month-ends from month 49 (January the year the
# player turns 19) to month 60.
BUFFER_FROM_MONTH = 49
FULL = 100

SAVE_BIG: LifeGoal = "save_big"
DEBT_FREE: LifeGoal = "debt_free"
EXPERIENCE: LifeGoal = "experience"


class GoalResult(BaseModel):
    """Rule 13's check after month 60 (Story 3.6), read by the ending (Story 4.4)."""

    model_config = ConfigDict(frozen=True)

    goal: LifeGoal
    reached: bool
    # Goal 1: net savings. Goal 2: the buffer measure. Goal 3: available money.
    measure: int
    # Goal 1: the savings target. Goal 2: the buffer. Goal 3: 0.
    target: int
    debt: int
    lowest_available_from_49: int | None
    # The window was recorded from a later month than 49 (a document from before 3.6).
    partial_window: bool
    # Goal 3 only: whether the experience was bought; None for the other goals.
    bought: bool | None


class GoalProgress(BaseModel):
    """The progress bar's figure (Story 3.6): the same measure `check` uses."""

    model_config = ConfigDict(frozen=True)

    goal: LifeGoal
    # 0-100, floored, so 100 only when the target is reached.
    percent: int
    measure: int
    # Goal 3: the experience price until it is bought, then 0.
    target: int
    debt: int
    bought: bool | None


class GoalsSection(BaseModel):
    """The kernel section `goals` (Story 3.6). Every field has a default, so a document
    stored before it loads with an empty section."""

    model_config = ConfigDict(frozen=True)

    # The lowest available money at a month's end from month 49; None before it closes.
    lowest_available_from_49: int | None = None
    # Recorded from a later close than month 49's (a document stored before Story 3.6).
    partial_window: bool = False
    # Rule 13's check after month 60 (`state.goal_result` in the spine).
    goal_result: GoalResult | None = None


# --- the measures (balances only) ----------------------------------------------------------


def debt(state: BaseModel) -> int:
    """The player's debt in kroner: card, consumer loans, payment plans and family loans;
    this is the one definition. Story 7.1 adds the card, Story 7.4 the family loan, Story
    7.3 the consumer loan and Story 7.8 the payment plan."""
    book = section(state, LedgerSection)
    return (
        book.card.amount
        + book.family_loan.amount
        + book.consumer_loan.amount
        + book.payment_plan.amount
    )


def available_money(state: BaseModel) -> int:
    """The current account plus savings, less debt (rule 13). The BSU doesn't count."""
    ledger = section(state, LedgerSection)
    return ledger.current.amount + ledger.savings.amount - debt(state)


def net_savings(state: BaseModel) -> int:
    """The player's savings toward goal 1, in kroner (rule 13): the current account plus
    savings plus the BSU (Story 3.2), less debt."""
    return available_money(state) + section(state, LedgerSection).bsu.amount


def lowest_from_49(state: BaseModel) -> int | None:
    """The lowest available money at a month's end from month 49, or None before one is
    recorded."""
    return section(state, GoalsSection).lowest_available_from_49


def buffer_measure(state: BaseModel) -> int:
    """Goal 2's measure: available money, or the lower of the lowest recorded month-end
    from 49 and available money once one is recorded."""
    available = available_money(state)
    lowest = lowest_from_49(state)
    return available if lowest is None else min(lowest, available)


def percent(measure: int, target: int) -> int:
    """`measure` against `target` in whole percent, clamped to 0-100 and floored, so 100
    shows only when the target is reached (Story 5.2's threshold rule agrees)."""
    if measure <= 0:
        return 0
    return min(FULL, measure * FULL // target)


def _goal(facts: Mapping[str, object]) -> LifeGoal | None:
    goal = facts.get("life_goal")
    if goal in (SAVE_BIG, DEBT_FREE, EXPERIENCE):
        return cast(LifeGoal, goal)
    return None


def _bought(facts: Mapping[str, object]) -> bool:
    return bool(facts.get("experience_bought", False))


# --- the kernel steps ----------------------------------------------------------------------


def record_month_end[S: BaseModel](state: S, month: int) -> S:
    """The kernel step after `close_month(month)`: from month 49, the lowest available
    money at a month's end. A first value at a close after 49 marks the window partial."""
    if month < BUFFER_FROM_MONTH:
        return state
    goals = section(state, GoalsSection)
    available = available_money(state)
    if goals.lowest_available_from_49 is None:
        partial = goals.partial_window or month > BUFFER_FROM_MONTH
        return with_section(
            state,
            goals.model_copy(
                update={"lowest_available_from_49": available, "partial_window": partial}
            ),
        )
    lowest = min(goals.lowest_available_from_49, available)
    return with_section(state, goals.model_copy(update={"lowest_available_from_49": lowest}))


def check(
    state: BaseModel, facts: Mapping[str, object], config: ConfigVersion
) -> GoalResult | None:
    """Rule 13's check: whether the life goal is reached. None with no goal."""
    goal = _goal(facts)
    if goal is None:
        return None
    figures = config.figures
    goals = section(state, GoalsSection)
    owed = debt(state)
    bought: bool | None = None
    if goal == SAVE_BIG:
        measure, target = net_savings(state), figures.goal_target_save_big.value
        reached = measure >= target
    elif goal == DEBT_FREE:
        measure, target = buffer_measure(state), figures.goal_buffer_debt_free.value
        reached = owed == 0 and measure >= target
    else:
        measure, target, bought = available_money(state), 0, _bought(facts)
        reached = bought and measure >= target
    return GoalResult(
        goal=goal,
        reached=reached,
        measure=measure,
        target=target,
        debt=owed,
        lowest_available_from_49=goals.lowest_available_from_49,
        partial_window=goals.partial_window,
        bought=bought,
    )


def store_check[S: BaseModel](state: S, facts: Mapping[str, object], config: ConfigVersion) -> S:
    """The kernel step `goal_check` after month 60: `check`'s result in `goal_result`."""
    goals = section(state, GoalsSection)
    result = check(state, facts, config)
    return with_section(state, goals.model_copy(update={"goal_result": result}))


def goal_result(state: BaseModel) -> GoalResult | None:
    """The stored check after month 60, or None before it ran (`state.goal_result`)."""
    return section(state, GoalsSection).goal_result


# --- the progress bar ----------------------------------------------------------------------


def progress(
    state: BaseModel, facts: Mapping[str, object], config: ConfigVersion
) -> GoalProgress | None:
    """The life goal's progress for the bank's bar; None with no goal."""
    goal = _goal(facts)
    if goal is None:
        return None
    figures = config.figures
    owed = debt(state)
    bought: bool | None = None
    if goal == SAVE_BIG:
        measure, target = net_savings(state), figures.goal_target_save_big.value
        share = percent(measure, target)
    elif goal == DEBT_FREE:
        measure, target = buffer_measure(state), figures.goal_buffer_debt_free.value
        share = percent(measure, target)
    else:
        measure, bought = available_money(state), _bought(facts)
        if bought:
            target = 0
            share = FULL if measure >= 0 else 0
        else:
            target = figures.experience_price.value
            share = percent(measure, target)
    return GoalProgress(
        goal=goal, percent=share, measure=measure, target=target, debt=owed, bought=bought
    )
