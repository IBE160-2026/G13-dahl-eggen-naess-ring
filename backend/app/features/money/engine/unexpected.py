"""Unexpected expenses (FR-24, FR-45, rule 1, AD-6, Story 3.5): the `unexpected_expense`
month step. Pure.

The step runs in every month's open phase, after the everyday costs and before the debt
step (rule 1). It never uses an active month, never shows an event and changes no
wellbeing: an expense is a deduction under a system cause.

- **The plan.** The first time the step runs in a game year `y` (`ledger.year_of`), it
  plans the year: for each slot `i` in `0 … unexpected_expenses_per_year − 1`, it draws
  the month (`unexpected_month_key(i)`, stored at the year's first month `12y + 1`) among
  the year's months no earlier slot took, never game month 1, so the start's setup and
  the pengegave always come first; the draw stores the month itself. Then it draws the
  expense (`unexpected_kind_key(i)`, stored at the same month) among the expenses that fit
  the drawn month's age and the flags set now, sorted by content id; the draw stores the
  index. Each slot becomes an `UnexpectedRecord` in `money.unexpected` (none when nothing
  fits), and `y` joins `money.unexpected_years`. The open phase never runs in month 1,
  so the first year is planned in month 2. A library with no expenses, or a config with
  0 a year, plans nothing.
- **The charge.** In the month of a record not charged yet, the planned expense is checked
  again: if it no longer fits (a moped sold since the draw), a general one replaces it,
  drawn (`unexpected_general_key(slot)`, stored at that month) among the fitting expenses
  that require no flag, by id. It is paid by FR-45's row `always` as `out/unexpected` under
  the expense's system cause: savings cover what the current account lacks as far as they
  reach (Story 3.4), and the rest is charged even below 0. The record keeps the expense
  charged and its amount. A plan made late (a document from before this story, mid-year)
  whose month has passed is never charged: missed months are never charged back.

Every draw is stored the first time and read back after, so a reload gives the same month
and expense. `money` reads flags only through the facts (AD-16); rule 8's crisis on a
negative account is Epic 7's.
"""

from pydantic import BaseModel

from app.features.money.engine.section import MoneySection, UnexpectedRecord
from app.shared.engine import ledger
from app.shared.engine.content_model import Expense, LibraryVersion
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import (
    unexpected_general_key,
    unexpected_kind_key,
    unexpected_month_key,
)
from app.shared.engine.facts import event_flags_set
from app.shared.engine.selection import age_in_months
from app.shared.engine.state import GameCore, section, with_section

MONTHS_PER_YEAR = 12
# Game month 1 is never drawn: the pengegave comes first (#123).
FIRST_GAME_MONTH = 1


def _by_id(content: LibraryVersion) -> list[Expense]:
    """The library's expenses sorted by content id, as every draw indexes them (AD-6)."""
    return sorted(content.expenses.values(), key=lambda expense: expense.id)


def expense_eligible(expense: Expense, month: int, flags: frozenset[str]) -> bool:
    """The player's age in `month` is in the expense's range, every flag it requires is
    set and none it blocks is."""
    return expense.fits(age_in_months(month), flags)


def plan_year[S: BaseModel](state: S, ctx: KernelContext, year: int) -> S:
    """Draws and stores game year `year`'s months and expenses (one record per slot that
    found an eligible expense) and marks the year planned."""
    first = MONTHS_PER_YEAR * year + 1
    flags = event_flags_set(ctx.facts)
    expenses = _by_id(ctx.content)
    taken: set[int] = set()
    records: list[UnexpectedRecord] = []
    for slot in range(ctx.config.figures.unexpected_expenses_per_year.value):
        months = [
            m
            for m in range(first, first + MONTHS_PER_YEAR)
            if m != FIRST_GAME_MONTH and m not in taken
        ]
        if not months:
            break
        state, month = ctx.draws.draw(
            state,
            first,
            unexpected_month_key(slot),
            len(months),
            value=lambda index, months=months: months[index],
        )
        taken.add(month)
        eligible = [expense for expense in expenses if expense_eligible(expense, month, flags)]
        if not eligible:
            continue
        state, index = ctx.draws.draw(state, first, unexpected_kind_key(slot), len(eligible))
        records.append(
            UnexpectedRecord(year=year, slot=slot, month=month, expense=eligible[index].id)
        )
    money = section(state, MoneySection)
    planned = money.model_copy(
        update={
            "unexpected": (*money.unexpected, *records),
            "unexpected_years": (*money.unexpected_years, year),
        }
    )
    return with_section(state, planned)


def _charged_expense[S: BaseModel](
    state: S, ctx: KernelContext, record: UnexpectedRecord, month: int, flags: frozenset[str]
) -> tuple[S, Expense | None]:
    """The planned expense if it still fits; else a general one drawn among those that
    fit; None when none does."""
    planned = ctx.content.expense(record.expense)
    if expense_eligible(planned, month, flags):
        return state, planned
    general = [
        expense
        for expense in _by_id(ctx.content)
        if not expense.requires_flags and expense_eligible(expense, month, flags)
    ]
    if not general:
        return state, None
    state, index = ctx.draws.draw(state, month, unexpected_general_key(record.slot), len(general))
    return state, general[index]


def apply_unexpected_expense[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """Plans `month`'s year the first time, then charges each record planned for `month`."""
    if not ctx.content.expenses:
        return state
    year = ledger.year_of(month)
    if year not in section(state, MoneySection).unexpected_years:
        state = plan_year(state, ctx, year)
    flags = event_flags_set(ctx.facts)
    records = list(section(state, MoneySection).unexpected)
    for place, record in enumerate(records):
        if record.month != month or record.charged is not None:
            continue
        state, expense = _charged_expense(state, ctx, record, month, flags)
        if expense is None:
            continue
        amount = getattr(ctx.config.figures, expense.amount).value
        if amount > 0:
            # Row `always`: covered from savings first (Story 3.4), then charged even below 0.
            state = ledger.pay(
                state,
                amount,
                cause=ledger.system_cause(expense.cause),
                flow_class="out",
                part="unexpected",
                row="always",
            )
        records[place] = record.model_copy(update={"charged": expense.id, "amount": amount})
    money = section(state, MoneySection)
    return with_section(state, money.model_copy(update={"unexpected": tuple(records)}))


def charged_this_month(state: BaseModel) -> UnexpectedRecord | None:
    """The unexpected expense charged in the open month, if any (at most one: a year's
    slots take different months)."""
    month = section(state, GameCore).current_month
    return next(
        (
            record
            for record in section(state, MoneySection).unexpected
            if record.month == month and record.charged is not None and record.amount > 0
        ),
        None,
    )
