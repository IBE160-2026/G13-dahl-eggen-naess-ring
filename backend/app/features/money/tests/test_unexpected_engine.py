"""Unexpected expenses (Story 3.5, FR-24, FR-45, rule 1, AD-6): the year's plan, the charge
in its month, the facts it reads, the bank and the month summary, row by row of the spec's
I/O matrix, on a test kernel.

The library is the engine fixtures' with v1's five expenses (the phone screen for every
age, the moped's four from 16 while the player owns one). The slice reads the setup
(`gift_done`) and the moped (`owns_moped`, Story 8.3) only as facts (AD-16); the test
kernel's stub slice provides them. A draw is forced by pre-filling the draw store, never
by patching the draw function. A matrix row about one step calls the step on a state
moved to its month by hand; the rows about the month loop, the view and a reload run the
kernel.
"""

import uuid
from collections.abc import Mapping
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict

from app.features.money import contrib
from app.features.money.engine.section import MoneySection, UnexpectedRecord
from app.features.money.engine.unexpected import (
    apply_unexpected_expense,
    charged_this_month,
    plan_year,
)
from app.shared.engine import ledger
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.content_model import ContentSet
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws, DrawStore, store_key
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerSection, system_cause
from app.shared.engine.pipeline import apply
from app.shared.engine.selection import SelectionSection
from app.shared.engine.state import GameCore, load_state, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.engine.wellbeing import WellbeingSection
from app.shared.tests.engine_fixtures import EXPENSES, config, expense, library

SEED = 99
GIFT = system_cause("pengegave")
UNEXPECTED = system_cause("unexpected_expense")
COVER = system_cause("savings_cover")
NBSP = " "
MINUS = "−"
# Game year 1 (months 13-24) starts at 16y0m, when the moped kinds may be drawn.
YEAR_2_FIRST = 13

CONTENT = ContentSet(configs={"v1": config()}, libraries={"v1": library(expenses=EXPENSES)})
BARE = ContentSet(configs={"v1": config()}, libraries={"v1": library()})


class Stub(BaseModel):
    """The stub slice's section: the facts other slices will provide."""

    model_config = ConfigDict(frozen=True)
    gift_done: bool = True
    owns_moped: bool = False


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("money")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("gift_done", 90, lambda state: section(state, Stub).gift_done)
    builder.add_fact("owns_moped", 91, lambda state: section(state, Stub).owns_moped)
    builder.add_fact("life_goal", 94, lambda state: "save_big")
    return builder.build()


KERNEL = _kernel()


def _started(*, seed: int = SEED, content: ContentSet = CONTENT, **stub: Any) -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = apply(
        state,
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        content,
        seed,
        KERNEL,
    )
    return with_section(state, Stub(**stub))


def _with_money(state: Any, *, current: int = 0, savings: int = 0) -> Any:
    if current + savings:
        state = ledger.receive(state, current + savings, cause=GIFT, flow_class="in", part="other")
    if savings:
        state = ledger.transfer(
            state,
            savings,
            source="current",
            target="savings",
            cause=GIFT,
            flow_class="internal",
            part="transfer",
        )
    return state


def _prefilled(state: Any, values: Mapping[str, int]) -> Any:
    """The draw store with `values` (`"<month>:<key>"` → result) added: a forced draw."""
    store = section(state, DrawStore)
    return with_section(state, DrawStore(values={**store.values, **values}))


def _at(state: Any, month: int) -> Any:
    """The state moved to `month` by hand, with no month run between."""
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(state, book.model_copy(update={"month": month, "entries": []}))


def _ctx(*, seed: int = SEED, content: ContentSet = CONTENT, **facts: object) -> KernelContext:
    return KernelContext(
        content=content.libraries["v1"],
        config=content.configs["v1"],
        facts=facts,
        draws=Draws(seed),
    )


def _step(state: Any, month: int, *, seed: int = SEED, **facts: object) -> Any:
    """The unexpected-expense step alone in `month` (moved there by hand)."""
    return apply_unexpected_expense(_at(state, month), _ctx(seed=seed, **facts), month)


def _continue(state: Any, *, seed: int = SEED, content: ContentSet = CONTENT) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return apply(state, action, content, seed, KERNEL)


def _money(state: Any) -> MoneySection:
    return section(state, MoneySection)


def _book(state: Any) -> LedgerSection:
    return section(state, LedgerSection)


def _unexpected_entries(state: Any) -> list[tuple[str, int]]:
    return [
        (entry.cause, entry.amount)
        for entry in _book(state).entries
        if (entry.flow_class, entry.part) == ("out", "unexpected")
    ]


def _view(state: Any, content: ContentSet = CONTENT) -> Any:
    return view(state, content, KERNEL, nickname="Ola", start_versions=("v1", "v1"))


# --- the plan (AD-6) ------------------------------------------------------------------------------


@pytest.mark.parametrize("seed", range(300))
def test_the_first_years_month_is_2_to_12_and_never_month_1(seed: int) -> None:
    """Year 1 is planned in month 2, the first month the open phase runs."""
    state = _continue(_started(seed=seed), seed=seed)
    (record,) = _money(state).unexpected
    assert record.year == 0 and record.slot == 0
    assert 2 <= record.month <= 12
    assert record.expense == "U-001"
    assert _money(state).unexpected_years == (0,)
    assert section(state, DrawStore).values[store_key(1, "unexpected:month:0")] == record.month


def test_a_later_years_month_is_in_that_year() -> None:
    state = _continue(_at(_started(), 12))
    records = [record for record in _money(state).unexpected if record.year == 1]
    assert len(records) == 1
    assert 13 <= records[0].month <= 24
    assert _money(state).unexpected_years == (1,)


def test_the_plan_is_stored_and_flags_changing_before_the_month_dont_move_it() -> None:
    state = _prefilled(_started(), {"13:unexpected:month:0": 15, "13:unexpected:kind:0": 1})
    state = _step(state, 13, owns_moped=True)
    planned = _money(state).unexpected
    assert planned == (UnexpectedRecord(year=1, slot=0, month=15, expense="U-002"),)
    # The moped is sold in month 14: the plan stays as it was.
    state = _step(state, 14, owns_moped=False)
    assert _money(state).unexpected == planned
    assert _unexpected_entries(state) == []


def test_a_pre_filled_month_is_charged_in_that_month_on_the_month_loop() -> None:
    state = _prefilled(
        _with_money(_at(_started(), 12), current=10_000), {"13:unexpected:month:0": 15}
    )
    seen = []
    for _ in range(4):
        state = _continue(state)
        seen.append((section(state, GameCore).current_month, _unexpected_entries(state)))
    assert seen == [(13, []), (14, []), (15, [(UNEXPECTED, 2500)]), (16, [])]
    (record,) = [r for r in _money(state).unexpected if r.year == 1]
    assert (record.month, record.charged, record.amount) == (15, "U-001", 2500)


def test_a_reload_gives_the_same_month_and_expense() -> None:
    """The plan and its draws are stored: a state loaded from JSON goes on the same way,
    and planning again from the stored draws gives the same months."""
    state = _continue(_started())
    loaded = load_state(KERNEL, state.model_dump(mode="json"))
    assert _money(loaded).unexpected == _money(state).unexpected
    replanned = plan_year(with_section(loaded, MoneySection()), _ctx(), 0)
    assert _money(replanned).unexpected == _money(state).unexpected
    for _ in range(11):
        state, loaded = _continue(state), _continue(loaded)
    assert _money(loaded).unexpected == _money(state).unexpected
    assert _book(loaded).closed == _book(state).closed


def test_more_slots_a_year_take_different_months() -> None:
    content = ContentSet(
        configs={"v1": config(unexpected_expenses_per_year=11)},
        libraries={"v1": library(expenses=EXPENSES)},
    )
    state = plan_year(_at(_started(), 2), _ctx(content=content), 0)
    months = [record.month for record in _money(state).unexpected]
    assert sorted(months) == list(range(2, 13))
    state = plan_year(state, _ctx(content=content), 1)
    later = [r.month for r in _money(state).unexpected if r.year == 1]
    assert len(set(later)) == 11 and set(later) <= set(range(13, 25))


def test_0_a_year_plans_the_year_with_no_expense() -> None:
    content = ContentSet(
        configs={"v1": config(unexpected_expenses_per_year=0)},
        libraries={"v1": library(expenses=EXPENSES)},
    )
    state = apply_unexpected_expense(_at(_started(), 2), _ctx(content=content), 2)
    assert (_money(state).unexpected, _money(state).unexpected_years) == ((), (0,))


# --- the charge (FR-45 row `always`) -----------------------------------------------------------


def test_the_charge_is_covered_from_savings_then_paid() -> None:
    state = _prefilled(_started(), {"1:unexpected:month:0": 3})
    state = _step(state, 2)
    state = _with_money(_at(state, 3), current=1000, savings=5000)
    state = _step(state, 3)
    book = _book(state)
    assert (book.current.amount, book.savings.amount) == (0, 3500)
    rows = [(e.flow_class, e.part, e.cause, e.amount, e.source, e.target) for e in book.entries]
    assert rows[-2:] == [
        ("internal", "transfer", COVER, 1500, "savings", "current"),
        ("out", "unexpected", UNEXPECTED, 2500, "current", None),
    ]
    assert cause_link_errors(state) == []
    record = charged_this_month(state)
    assert record is not None and (record.charged, record.amount) == ("U-001", 2500)


def test_the_charge_takes_the_current_account_below_0_with_no_savings() -> None:
    state = _prefilled(_started(), {"1:unexpected:month:0": 3})
    state = _step(_step(state, 2), 3)
    book = _book(state)
    assert (book.current.amount, book.savings.amount) == (-2500, 0)
    assert _unexpected_entries(state) == [(UNEXPECTED, 2500)]


def test_the_moped_kinds_are_never_drawn_without_a_moped() -> None:
    for seed in range(100):
        state = plan_year(_at(_started(), YEAR_2_FIRST), _ctx(seed=seed, owns_moped=False), 1)
        assert [r.expense for r in _money(state).unexpected] == ["U-001"], seed


def test_the_moped_kinds_may_be_drawn_with_a_moped() -> None:
    drawn = {
        _money(plan_year(_at(_started(), YEAR_2_FIRST), _ctx(seed=seed, owns_moped=True), 1))
        .unexpected[0]
        .expense
        for seed in range(100)
    }
    assert drawn == {"U-001", "U-002", "U-003", "U-004", "U-005"}


def test_an_expense_a_flag_blocks_is_never_drawn_while_it_is_set() -> None:
    blocked = expense(
        "U-006", "phone_screen", "price_phone_screen", "Uten moped", blocks_flags=["owns_moped"]
    )
    content = ContentSet(
        configs={"v1": config()},
        libraries={"v1": library(expenses={"U-001": EXPENSES["U-001"], "U-006": blocked})},
    )

    def drawn(owns_moped: bool) -> set[str]:
        return {
            _money(
                plan_year(
                    _at(_started(), 2), _ctx(seed=s, content=content, owns_moped=owns_moped), 0
                )
            )
            .unexpected[0]
            .expense
            for s in range(100)
        }

    assert drawn(True) == {"U-001"}
    assert drawn(False) == {"U-001", "U-006"}


def test_a_year_with_no_eligible_expense_is_planned_with_no_record_and_charges_nothing() -> None:
    """Only the moped's service, from 16: nothing fits the first year (age 15)."""
    content = ContentSet(
        configs={"v1": config()}, libraries={"v1": library(expenses={"U-002": EXPENSES["U-002"]})}
    )
    state = _started(content=content)
    for month in range(2, 13):
        state = apply_unexpected_expense(_at(state, month), _ctx(content=content), month)
        assert _unexpected_entries(state) == [], month
    assert (_money(state).unexpected, _money(state).unexpected_years) == ((), (0,))


def test_a_moped_expense_forced_by_the_store_is_charged_with_its_price() -> None:
    state = _prefilled(_started(), {"13:unexpected:month:0": 15, "13:unexpected:kind:0": 1})
    state = _step(_step(state, 13, owns_moped=True), 15, owns_moped=True)
    record = charged_this_month(state)
    assert record is not None and (record.expense, record.charged, record.amount) == (
        "U-002",
        "U-002",
        2900,
    )
    assert _unexpected_entries(state) == [(UNEXPECTED, 2900)]


def test_a_moped_sold_since_the_draw_gets_a_general_expense() -> None:
    state = _prefilled(_started(), {"13:unexpected:month:0": 15, "13:unexpected:kind:0": 1})
    state = _step(_step(state, 13, owns_moped=True), 15, owns_moped=False)
    record = charged_this_month(state)
    assert record is not None and (record.expense, record.charged, record.amount) == (
        "U-002",
        "U-001",
        2500,
    )
    assert _unexpected_entries(state) == [(UNEXPECTED, 2500)]
    assert store_key(15, "unexpected:general:0") in section(state, DrawStore).values


def test_a_plan_made_after_its_month_is_never_charged() -> None:
    """A document from before Story 3.5 planned in month 20: month 15 has passed."""
    state = _prefilled(_started(), {"13:unexpected:month:0": 15})
    for month in range(20, 25):
        state = _step(state, month)
        assert _unexpected_entries(state) == [], month
    (record,) = _money(state).unexpected
    assert (record.month, record.charged) == (15, None)
    assert _money(state).unexpected_years == (1,)


def test_a_library_with_no_expenses_plans_and_charges_nothing() -> None:
    state = _at(_started(content=BARE), 2)
    after = apply_unexpected_expense(state, _ctx(content=BARE), 2)
    assert after == state


def test_an_expense_uses_no_active_month_and_no_wellbeing() -> None:
    """The same life with and without expenses: the selection and wellbeing match month by
    month, and only the expense's money differs."""
    with_expenses = _started()
    without = _started(content=BARE)
    for _ in range(24):
        with_expenses = _continue(with_expenses)
        without = _continue(without, content=BARE)
        assert section(with_expenses, SelectionSection) == section(without, SelectionSection)
        assert section(with_expenses, WellbeingSection) == section(without, WellbeingSection)
        ignore = {"playthrough_id"}
        assert section(with_expenses, GameCore).model_dump(exclude=ignore) == section(
            without, GameCore
        ).model_dump(exclude=ignore)
    charged = [r for r in _money(with_expenses).unexpected if r.charged is not None]
    assert [r.year for r in charged][:2] == [0, 1]
    total = sum(r.amount for r in charged)
    assert _book(without).current.amount - _book(with_expenses).current.amount == total


# --- the view: Hjem's month summary and the bank -----------------------------------------------


def _charged_in_month_2(**money: int) -> Any:
    state = _prefilled(_with_money(_started(), **money), {"1:unexpected:month:0": 2})
    return _continue(state)


def test_the_month_summary_shows_the_expense_by_name() -> None:
    hub = _view(_charged_in_month_2(current=5000)).hub
    assert hub is not None
    rows = [(r.id, r.title, r.amount, r.amount_text, r.meta, r.key) for r in hub.month_summary]
    assert rows == [
        (
            "money.unexpected",
            "Mobilskjermen knuste",
            -2500,
            f"{MINUS}2{NBSP}500{NBSP}kr",
            "Slikt skjer.",
            "out",
        )
    ]


def test_the_unexpected_row_sits_between_the_costs_and_the_cover() -> None:
    hub = _view(_charged_in_month_2(current=1000, savings=5000)).hub
    assert hub is not None
    assert [r.id for r in hub.month_summary] == ["money.unexpected", "money.cover"]


def test_the_bank_names_the_transaction_by_the_expense() -> None:
    bank = _view(_charged_in_month_2(current=5000)).bank
    assert bank is not None
    rows = [(e.key, e.kind, e.text, e.amount) for e in bank.entries if e.kind == "out_unexpected"]
    assert rows == [("out", "out_unexpected", "Mobilskjermen knuste", -2500)]


def test_only_the_expenses_transaction_carries_its_name() -> None:
    """With savings, the month books a cover and savings interest too: each keeps its own
    text, newest first."""
    bank = _view(_charged_in_month_2(current=1000, savings=5000)).bank
    assert bank is not None
    assert [(e.kind, e.text) for e in bank.entries] == [
        ("interest_earned", "Post interest_earned"),
        ("out_unexpected", "Mobilskjermen knuste"),
        ("savings_cover", "Post savings_cover"),
    ]


def test_a_month_with_no_expense_has_no_unexpected_row() -> None:
    state = _continue(_charged_in_month_2(current=5000))
    hub = _view(state).hub
    assert hub is not None
    assert "money.unexpected" not in [r.id for r in hub.month_summary]
    assert charged_this_month(state) is None


def test_an_expense_the_library_lacks_falls_back_to_the_entry_text() -> None:
    state = _charged_in_month_2(current=5000)
    money = _money(state)
    renamed = tuple(r.model_copy(update={"charged": "U-999"}) for r in money.unexpected)
    state = with_section(state, money.model_copy(update={"unexpected": renamed}))
    hub, bank = _view(state).hub, _view(state).bank
    assert hub is not None and bank is not None
    assert [r.title for r in hub.month_summary] == ["Post out_unexpected"]
    assert [e.text for e in bank.entries if e.kind == "out_unexpected"] == ["Post out_unexpected"]


def test_a_document_from_before_the_story_loads_with_no_plan() -> None:
    state = _started()
    document = state.model_dump(mode="json")
    for name in ("unexpected", "unexpected_years"):
        del document["money"][name]
    loaded = load_state(KERNEL, document)
    assert (_money(loaded).unexpected, _money(loaded).unexpected_years) == ((), ())


def test_the_draw_store_holds_only_integers() -> None:
    """The month and the kind's index are stored; the expense id lives in `money`."""
    state = _continue(_started())
    values = section(state, DrawStore).values
    assert all(isinstance(value, int) for value in values.values())
    assert {key for key in values if "unexpected" in key} == {
        "1:unexpected:month:0",
        "1:unexpected:kind:0",
    }
