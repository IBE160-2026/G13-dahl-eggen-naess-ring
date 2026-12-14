"""Costs and spending (Story 3.3, rules 14 and 16, FR-23, FR-45): the fixed-cost and
everyday-cost steps, the spending level and step, the facts, the bank and the month
summary, row by row of the spec's I/O matrix, on a test kernel.

The slice reads the setup (`gift_done`), the moped (`owns_moped`, Story 8.3), the wage
after tax (`wage_after_tax`, Epic 6) and the running costs (`everyday_costs`, `life`)
only as facts (AD-16); the test kernel's stub slice provides them from its own section,
and the life goal, so the wellbeing step runs. Month 37 is the first month at 18.
"""

import uuid
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from app.features.money import contrib
from app.features.money.engine.section import MoneySection, SpendingRecord, SpentRecord
from app.features.money.engine.spending import SetSpendingLevelAction
from app.features.money.engine.transfer import TransferAction
from app.shared.engine import ledger
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import record_choice
from app.shared.engine.costs import EverydayCost
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerEntry, LedgerSection, choice_cause, system_cause
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.engine.wellbeing import WellbeingSection
from app.shared.tests.engine_fixtures import content_set

SEED = 99
GIFT = system_cause("pengegave")
MOBILE = system_cause("mobile")
TRANSPORT = system_cause("transport")
SPENDING = system_cause("spending")
COVER = system_cause("savings_cover")
NBSP = " "
MINUS = "−"
AT_18 = 37


class Stub(BaseModel):
    """The stub slice's section: the facts other slices will provide."""

    model_config = ConfigDict(frozen=True)
    gift_done: bool = True
    owns_moped: bool = False
    wage: int = 0
    costs: tuple[EverydayCost, ...] = ()


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("money")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("gift_done", 90, lambda state: section(state, Stub).gift_done)
    builder.add_fact("owns_moped", 91, lambda state: section(state, Stub).owns_moped)
    builder.add_fact("wage_after_tax", 92, lambda state: section(state, Stub).wage)
    builder.add_fact("everyday_costs", 93, lambda state: section(state, Stub).costs)
    builder.add_fact("life_goal", 94, lambda state: "save_big")
    return builder.build()


KERNEL = _kernel()


def _started(*, current: int = 0, savings: int = 0, **stub: Any) -> Any:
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
    state = with_section(state, Stub(**stub))
    return _with_money(state, current=current, savings=savings)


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


def _stub(state: Any, **values: Any) -> Any:
    return with_section(state, section(state, Stub).model_copy(update=values))


def _at(state: Any, month: int) -> Any:
    """The state moved to `month` by hand, with no month run between (the I/O matrix's
    «state at month M»)."""
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(state, book.model_copy(update={"month": month}))


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return apply(state, action, content_set(), SEED, KERNEL)


def _act(state: Any, action: Any) -> Any:
    return apply(state, action, content_set(), SEED, KERNEL)


def _level(state: Any, level: str) -> Any:
    return _act(state, SetSpendingLevelAction(type="set_spending_level", level=level))  # type: ignore[arg-type]


def _book(state: Any) -> LedgerSection:
    return section(state, LedgerSection)


def _money(state: Any) -> MoneySection:
    return section(state, MoneySection)


def _view(state: Any) -> Any:
    return view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _outs(state: Any) -> list[tuple[str, str, int]]:
    return [
        (entry.part, entry.cause, entry.amount)
        for entry in _book(state).entries
        if entry.flow_class == "out"
    ]


def _cost(
    seq: int = 1, *, from_month: int = 6, binding: int = 0, stopped: int | None = None
) -> EverydayCost:
    return EverydayCost(
        id=choice_cause(seq),
        amount=139,
        card_payable=True,
        binding_months=binding,
        from_month=from_month,
        stopped_month=stopped,
    )


def _with_choice(state: Any, month: int = 5, event_id: str = "E-001") -> Any:
    state, _ = record_choice(
        state, month=month, event_id=event_id, event_version=1, option=0, stress=0, social=0
    )
    return state


def _parts_hold(state: Any) -> None:
    """AD-9's invariant with negative balances: each balance's parts sum to max(amount, 0)."""
    book = _book(state)
    for balance in (book.current, book.savings, book.bsu):
        assert sum(balance.parts.values()) == max(balance.amount, 0)
    assert cause_link_errors(state) == []


# --- the fixed costs from 18 (rule 14) ----------------------------------------------------------


def test_worked_example_15_before_18_nothing_is_charged_and_nothing_goes_below_0() -> None:
    """No job, 10 000 in savings, the current account at 0: months 2-36 charge no fixed
    cost and spend nothing."""
    state = _started(savings=10_000)
    while section(state, GameCore).current_month < 36:
        state = _continue(state)
        assert _outs(state) == []
        assert _book(state).current.amount >= 0
        _parts_hold(state)
    assert _money(state).bills is None
    assert merged_facts(state, KERNEL)["own_bills"] == 0


def test_turning_18_charges_the_mobile_and_the_ticket() -> None:
    state = _at(_started(current=1000), 36)
    after = _continue(state)
    assert section(after, GameCore).current_month == AT_18
    assert _outs(after) == [("costs", MOBILE, 299), ("costs", TRANSPORT, 238)]
    assert _book(after).current.amount == 1000 - 537
    assert merged_facts(after, KERNEL)["own_bills"] == 537
    _parts_hold(after)


def test_the_bills_go_below_0_and_the_balance_holds_no_parts() -> None:
    state = _at(_started(current=100), 36)
    after = _continue(state)
    assert _book(after).current == ledger.Balance(amount=-437, parts={})
    # No savings to cover them (Story 3.4).
    assert [entry for entry in _book(after).entries if entry.cause == COVER] == []
    _parts_hold(after)


def test_savings_cover_what_the_current_account_lacks_right_before_each_bill() -> None:
    state = _at(_started(current=100, savings=5000), 36)
    after = _continue(state)
    book = _book(after)
    assert book.current.amount == 0
    moves = [
        (entry.cause, entry.source, entry.target, entry.amount)
        for entry in book.entries
        if entry.flow_class in ("internal", "out")
    ]
    # 100 pays part of the mobile; savings cover its last 199 and the whole ticket.
    assert moves == [
        (COVER, "savings", "current", 199),
        (MOBILE, "current", None, 299),
        (COVER, "savings", "current", 238),
        (TRANSPORT, "current", None, 238),
    ]
    _parts_hold(after)


def test_the_bills_take_what_savings_hold_and_are_charged_anyway() -> None:
    state = _at(_started(current=0, savings=200), 36)
    after = _continue(state)
    book = _book(after)
    assert (book.current.amount, book.savings.amount) == (-337, 0)
    assert [entry.amount for entry in book.entries if entry.cause == COVER] == [200]
    _parts_hold(after)


def test_with_a_moped_only_the_mobile_is_charged() -> None:
    state = _at(_started(current=1000, owns_moped=True), 36)
    after = _continue(state)
    assert _outs(after) == [("costs", MOBILE, 299)]
    assert merged_facts(after, KERNEL)["own_bills"] == 299


def test_the_bills_count_only_in_the_month_that_charged_them() -> None:
    state = _continue(_at(_started(current=2000), 36))
    record = _money(state).bills
    assert record is not None and record.month == AT_18
    assert merged_facts(_at(state, 38), KERNEL)["own_bills"] == 0


# --- the everyday costs options started -------------------------------------------------------


def test_a_started_cost_is_charged_from_its_first_month_under_its_choice() -> None:
    state = _with_choice(_at(_started(current=1000, costs=(_cost(),)), 5))
    after = _continue(state)
    assert _outs(after) == [("costs", "choice:1", 139)]
    assert _book(after).choice_money == {"choice:1": -139}
    _parts_hold(after)


def test_a_cost_from_before_3_3_is_charged_once_from_the_next_month() -> None:
    """#338: a cost stored with `from_month` 3, the state at month 10. Month 11 charges it
    once; months 3-10 are never charged back."""
    state = _with_choice(_at(_started(current=1000, costs=(_cost(from_month=3),)), 10), month=2)
    after = _continue(state)
    assert _outs(after) == [("costs", "choice:1", 139)]


def test_a_stopped_cost_is_charged_in_its_stop_month_and_never_after() -> None:
    state = _with_choice(_at(_started(current=1000, costs=(_cost(stopped=8),)), 7))
    in_8 = _continue(state)
    assert _outs(in_8) == [("costs", "choice:1", 139)]
    assert _outs(_continue(in_8)) == []


def test_costs_are_charged_in_list_order_below_0_too() -> None:
    costs = (_cost(1), _cost(2, from_month=4))
    state = _with_choice(_with_choice(_at(_started(current=100, costs=costs), 5)), month=3)
    after = _continue(state)
    assert _outs(after) == [("costs", "choice:1", 139), ("costs", "choice:2", 139)]
    assert _book(after).current == ledger.Balance(amount=100 - 278, parts={})
    _parts_hold(after)


# --- the spending level and the spending step (rule 16) ---------------------------------------


def test_the_default_level_spends_three_quarters_of_the_wage() -> None:
    state = _started(current=20_000, wage=10_000)
    after = _continue(state)
    assert _outs(after) == [("spending", SPENDING, 7500)]
    assert _money(after).spent == SpentRecord(month=2, level="normal", amount=7500)
    facts = merged_facts(after, KERNEL)
    assert (facts["spending_level"], facts["spending_this_month"]) == ("normal", "normal")


def test_a_level_change_applies_from_next_month() -> None:
    state = _continue(_started(current=30_000, wage=10_000))
    month = section(state, GameCore).current_month
    changed = _level(state, "high")
    # Month M is unchanged: the level in use and its spending stay.
    assert _money(changed).spending == SpendingRecord(level="normal", chosen="high")
    assert _book(changed).entries == _book(state).entries
    assert merged_facts(changed, KERNEL)["spending_level"] == "normal"
    after = _continue(changed)
    assert section(after, GameCore).current_month == month + 1
    assert _outs(after) == [("spending", SPENDING, 9500)]
    assert _money(after).spending == SpendingRecord(level="high")


def test_the_next_spending_level_is_the_pick_else_the_level_in_use() -> None:
    """Story 6.3: the job view's previews read the level next month spends at."""
    state = _started(current=100)
    assert merged_facts(state, KERNEL)["next_spending_level"] == "normal"
    assert merged_facts(_level(state, "high"), KERNEL)["next_spending_level"] == "high"


def test_the_spending_chip_shows_the_months_spending() -> None:
    """Story 6.3: «−7 500 kr brukt» under «Denne måneden», before the interest chip; no
    chip in a month that spent nothing."""
    assert _view(_started(current=20_000)).hub.chips == []
    after = _continue(_started(current=20_000, wage=10_000))
    chips = _view(after).hub.chips
    assert [(c.kind, c.amount, c.text, c.sheet) for c in chips] == [
        ("spending", -7500, f"{MINUS}7{NBSP}500{NBSP}kr brukt", None)
    ]
    assert _view(after).hub.summary is None
    assert _view(_continue(_started(current=20_000))).hub.summary == "Ingen lønn."


def test_choosing_the_level_in_use_again_clears_the_change() -> None:
    state = _level(_level(_started(current=100), "high"), "normal")
    assert _money(state).spending == SpendingRecord(level="normal", chosen=None)


def test_spending_never_takes_more_than_the_current_account_after_the_costs() -> None:
    """Wage 10 000, normal (7 500), 3 000 left after the costs: 3 000 spent, savings kept."""
    state = _at(_started(current=3537, savings=5000, wage=10_000), 36)
    after = _continue(state)
    assert _outs(after) == [
        ("costs", MOBILE, 299),
        ("costs", TRANSPORT, 238),
        ("spending", SPENDING, 3000),
    ]
    # Savings only earned their interest: spending never draws on them.
    interest = _money(after).interest
    assert interest is not None
    assert (_book(after).current.amount, _book(after).savings.amount) == (
        0,
        5000 + interest.amount,
    )


def test_a_negative_current_account_spends_nothing() -> None:
    state = _at(_started(current=100, wage=10_000), 36)
    after = _continue(state)
    assert [part for part, _, _ in _outs(after)] == ["costs", "costs"]
    assert _money(after).spent == SpentRecord(month=AT_18, level="normal", amount=0)
    assert merged_facts(after, KERNEL)["spending_this_month"] is None


def test_with_no_wage_nothing_is_spent_and_social_life_is_unchanged() -> None:
    state = _started(current=5000)
    after = _continue(state)
    assert _outs(after) == []
    assert _money(after).spent == SpentRecord(month=2, level="normal", amount=0)
    assert merged_facts(after, KERNEL)["spending_this_month"] is None
    closed = _continue(after)
    assert section(closed, WellbeingSection).months[-1].social == 60


def _social_after(level: str, *, debt: bool = False) -> int:
    state = _level(_started(current=50_000, wage=10_000), level)
    state = _continue(state)
    if debt:
        book = _book(state)
        charged = LedgerEntry(
            flow_class="interest",
            part="charged",
            amount=10,
            source="current",
            target=None,
            cause=GIFT,
        )
        state = with_section(state, book.model_copy(update={"entries": [*book.entries, charged]}))
    closed = _continue(state)
    return section(closed, WellbeingSection).months[-1].social


@pytest.mark.parametrize(
    ("level", "debt", "social"),
    [("low", False, 58), ("normal", False, 60), ("high", False, 62), ("high", True, 60)],
)
def test_the_spending_level_moves_social_life_through_rule_12(
    level: str, debt: bool, social: int
) -> None:
    """Lite −2, Mye +2, Mye nothing in a month with debt interest; never a choice."""
    assert _social_after(level, debt=debt) == social


@pytest.mark.parametrize("body", [{"level": "lots"}, {"level": None}, {}])
def test_a_level_outside_the_three_is_invalid_input(body: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        SetSpendingLevelAction.model_validate({"type": "set_spending_level", **body})


def test_a_level_change_during_setup_is_the_wrong_step() -> None:
    state = _started(current=100, gift_done=False)
    with pytest.raises(ActionRefused) as refused:
        _level(state, "high")
    assert refused.value.code == "wrong_step"


def test_the_level_change_starts_next_month() -> None:
    assert "set_spending_level" in KERNEL.next_month_actions


def test_a_money_section_from_before_3_3_loads_with_the_defaults() -> None:
    stored = {"interest": None, "bsu": {"opened": False}}
    loaded = MoneySection.model_validate(stored)
    assert (loaded.spending, loaded.spent, loaded.bills) == (SpendingRecord(), None, None)


# --- the bank ---------------------------------------------------------------------------------


def _bank(state: Any) -> Any:
    bank = _view(state).bank
    assert bank is not None
    return bank


def test_the_bank_shows_the_levels_with_this_months_amounts_and_examples() -> None:
    bank = _bank(_started(current=100, wage=10_000))
    assert [
        (lv.level, lv.name, lv.amount, lv.amount_text, lv.current, lv.chosen)
        for lv in bank.spending.levels
    ] == [
        ("low", "Lite", 6000, f"6{NBSP}000{NBSP}kr", False, False),
        ("normal", "Vanlig", 7500, f"7{NBSP}500{NBSP}kr", True, False),
        ("high", "Mye", 9500, f"9{NBSP}500{NBSP}kr", False, False),
    ]
    assert bank.spending.levels[0].examples == "Eksempler low young"
    assert (bank.spending.applies_from, bank.spending.note, bank.spending.locked_reason) == (
        None,
        None,
        None,
    )


def test_a_chosen_level_shows_when_it_applies_from() -> None:
    state = _level(_at(_started(current=100, wage=10_000), 2), "high")
    spending = _bank(state).spending
    assert [(lv.level, lv.current, lv.chosen) for lv in spending.levels] == [
        ("low", False, False),
        ("normal", True, False),
        ("high", False, True),
    ]
    assert spending.applies_from == "Gjelder fra mars"


def test_a_change_in_december_applies_from_next_years_january() -> None:
    state = _level(_at(_started(current=100), 12), "low")
    assert _bank(state).spending.applies_from == "Gjelder fra januar 2027"


def test_the_examples_are_the_adults_from_18() -> None:
    state = _at(_started(current=100), AT_18)
    assert _bank(state).spending.levels[2].examples == "Eksempler high adult"


def test_with_no_wage_the_bank_says_nothing_is_spent() -> None:
    spending = _bank(_started(current=100)).spending
    assert spending.note == "Du har ingen lønn ennå, så du bruker ingenting."
    assert [lv.amount for lv in spending.levels] == [0, 0, 0]


def test_the_spending_level_is_locked_during_setup() -> None:
    spending = _bank(_started(current=100, gift_done=False)).spending
    assert spending.locked_reason == "Du kan flytte penger når oppstarten er ferdig."


def test_the_bank_lists_the_running_costs_with_their_stop_lock() -> None:
    costs = (
        _cost(1, from_month=6, binding=12),
        _cost(2, from_month=4),
        _cost(3, from_month=4, stopped=7),
    )
    state = _with_choice(_with_choice(_with_choice(_started(current=100, costs=costs))), month=3)
    state = _with_choice(state, month=3, event_id="E-004")
    state = _at(state, 8)
    listed = _bank(state).everyday_costs
    assert [(c.id, c.title, c.amount, c.amount_text, c.stop_locked_reason) for c in listed] == [
        ("choice:1", "Hendelse E-001", 139, f"139{NBSP}kr", "Bindingstiden varer ut mai 2027."),
        ("choice:2", "Hendelse E-001", 139, f"139{NBSP}kr", None),
    ]


@pytest.mark.parametrize(
    ("event_id", "title"),
    [
        # #378: an open option's choice names the option, not «Faste utgifter».
        ("experience", "Den store opplevelsen"),
        # An option the library lacks falls back to the shared text (v1: «Faste utgifter»).
        ("not_an_option", "Post out_costs"),
    ],
)
def test_a_cost_started_by_an_open_option_is_named_by_the_option(event_id: str, title: str) -> None:
    state = _started(current=100, costs=(_cost(),))
    state, _ = record_choice(
        state,
        month=5,
        event_id=event_id,
        event_version=1,
        option=0,
        stress=0,
        social=0,
        kind="option",
    )
    (cost,) = _bank(_at(state, 7)).everyday_costs
    assert cost.title == title


def test_a_cost_whose_binding_ends_this_year_names_the_month_only() -> None:
    state = _at(_with_choice(_started(current=100, costs=(_cost(binding=3),))), 7)
    (cost,) = _bank(state).everyday_costs
    assert cost.stop_locked_reason == "Bindingstiden varer ut august."


def test_the_cost_list_is_locked_on_a_finished_life() -> None:
    state = _at(_with_choice(_started(current=100, costs=(_cost(),))), 6)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"status": "completed"}))
    (cost,) = _bank(state).everyday_costs
    assert cost.stop_locked_reason == "Spillet er avsluttet, så du kan ikke flytte penger."


def test_a_cost_picked_this_month_is_not_listed_until_it_is_charged() -> None:
    # Picked in month 5 with no binding: charged from 6, so it isn't running in 5 and
    # has no «Stopp» before it is charged once.
    state = _with_choice(_started(current=100, costs=(_cost(from_month=6),)))
    assert _bank(_at(state, 5)).everyday_costs == []
    assert [c.id for c in _bank(_at(state, 6)).everyday_costs] == ["choice:1"]


def test_in_the_last_month_spending_and_stop_are_locked_since_they_would_have_no_effect() -> None:
    # FR-49: both land next month, which never comes after month 60.
    reason = "Siste måned. Endringer her gjelder fra neste måned, så de får ingen virkning."
    state = _with_choice(_started(current=100, wage=10_000, costs=(_cost(),)))
    state = _level(_at(state, 60), "high")
    bank = _bank(state)
    assert bank.spending.locked_reason == reason
    assert bank.spending.applies_from is None
    assert [c.stop_locked_reason for c in bank.everyday_costs] == [reason]
    # Month 59 is still open for both.
    earlier = _bank(_level(_at(_with_choice(_started(current=100, costs=(_cost(),))), 59), "high"))
    assert earlier.spending.locked_reason is None
    assert earlier.spending.applies_from == "Gjelder fra desember"
    assert [c.stop_locked_reason for c in earlier.everyday_costs] == [None]


def test_a_finished_life_wins_over_the_last_month_lock() -> None:
    state = _at(_with_choice(_started(current=100, costs=(_cost(),))), 60)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"status": "completed"}))
    bank = _bank(state)
    assert bank.spending.locked_reason == "Spillet er avsluttet, så du kan ikke flytte penger."
    assert [c.stop_locked_reason for c in bank.everyday_costs] == [bank.spending.locked_reason]


def test_the_bills_have_their_own_transaction_kinds() -> None:
    state = _continue(_at(_started(current=10_000), 36))
    state = _act(state, TransferAction(type="transfer", source="current", amount=10))
    kinds = [(entry.kind, entry.text, entry.amount) for entry in _bank(state).entries]
    assert kinds[-2:] == [
        ("cost_transport", "Post cost_transport", -238),
        ("cost_mobile", "Post cost_mobile", -299),
    ]


def test_an_automatic_transfer_from_savings_has_its_own_transaction_kind() -> None:
    state = _continue(_at(_started(current=100, savings=5000), 36))
    state = _act(state, TransferAction(type="transfer", source="savings", amount=10))
    rows = [(entry.key, entry.kind, entry.text, entry.amount) for entry in _bank(state).entries]
    # Newest first: the player's own move, then each bill under the cover in front of it.
    assert rows[0] == ("move", "to_current", "Post to_current", 10)
    assert [row for row in rows if row[1] == "savings_cover"] == [
        ("move", "savings_cover", "Post savings_cover", 238),
        ("move", "savings_cover", "Post savings_cover", 199),
    ]
    kinds = [row[1] for row in rows]
    assert kinds[kinds.index("cost_transport") + 1] == "savings_cover"
    assert kinds[kinds.index("cost_mobile") + 1] == "savings_cover"


# --- «Hva gikk pengene til?» (UX-DR29) ----------------------------------------------------------


def _summary(state: Any) -> list[tuple[str, str, int | None, str | None, str | None]]:
    hub = _view(state).hub
    assert hub is not None
    return [(r.id, r.title, r.amount, r.amount_text, r.meta) for r in hub.month_summary]


def test_month_37_shows_the_fixed_costs_and_the_bills_line() -> None:
    state = _continue(_at(_started(current=10_000), 36))
    assert _summary(state) == [
        (
            "money.costs",
            "Post out_costs",
            -537,
            f"{MINUS}537{NBSP}kr",
            "Post cost_mobile, Post cost_transport",
        ),
        ("money.bills", "Nå betaler du regningene selv.", None, None, None),
    ]


def test_a_moped_owner_gets_the_bills_line_without_the_ticket() -> None:
    """C1 (#529): month 37 charges a moped owner the mobile only, so the line names the
    mobile only (`summary.bills_moped`)."""
    state = _continue(_stub(_at(_started(current=10_000), 36), owns_moped=True))
    assert _summary(state) == [
        ("money.costs", "Post out_costs", -299, f"{MINUS}299{NBSP}kr", "Post cost_mobile"),
        ("money.bills", "Nå betaler du mobilen selv.", None, None, None),
    ]


def test_the_bills_line_follows_the_ledger_not_the_fact() -> None:
    """The line names what the month step charged: a moped sold after the step still
    leaves the mobile-only line, and one bought after it leaves the ticket's line."""
    owner = _continue(_stub(_at(_started(current=10_000), 36), owns_moped=True))
    assert _summary(_stub(owner, owns_moped=False))[-1][1] == "Nå betaler du mobilen selv."
    rider = _continue(_at(_started(current=10_000), 36))
    assert _summary(_stub(rider, owns_moped=True))[-1][1] == "Nå betaler du regningene selv."


def test_the_bills_line_shows_in_month_37_only() -> None:
    state = _continue(_continue(_at(_started(current=10_000), 36)))
    assert [row[0] for row in _summary(state)] == ["money.costs"]


def test_the_summary_shows_the_spending_with_the_levels_examples() -> None:
    state = _with_choice(_at(_started(current=50_000, wage=10_000, costs=(_cost(),)), 5))
    state = _continue(_level(state, "high"))
    assert _summary(state) == [
        (
            "money.spending",
            "Post out_spending",
            -9500,
            f"{MINUS}9{NBSP}500{NBSP}kr",
            "Eksempler high young",
        ),
        ("money.costs", "Post out_costs", -139, f"{MINUS}139{NBSP}kr", "Hendelse E-001"),
    ]


def test_the_summary_names_a_cost_an_open_option_started_by_the_option() -> None:
    """#378: the moped's insurance and fuel run under its `option` choice; the costs row
    names the option («Den store opplevelsen» here), not «Faste utgifter»."""
    state = _at(_started(current=50_000, costs=(_cost(),)), 5)
    state, _ = record_choice(
        state,
        month=5,
        event_id="experience",
        event_version=1,
        option=0,
        stress=0,
        social=0,
        kind="option",
    )
    costs = [row for row in _summary(_continue(state)) if row[0] == "money.costs"]
    assert [row[4] for row in costs] == ["Den store opplevelsen"]


def test_a_month_with_no_spending_and_no_costs_has_an_empty_summary() -> None:
    assert _summary(_continue(_started(current=5000))) == []


def test_a_current_account_below_0_offers_nothing_to_move() -> None:
    """The directions' `max` never goes below 0, so the hint never names a negative sum."""
    bank = _bank(_continue(_at(_started(current=100), 36)))
    for direction in bank.directions[::2]:
        assert (direction.max, direction.max_text) == (0, f"0{NBSP}kr")
        assert direction.locked_reason is not None


def test_the_months_automatic_transfers_are_one_move_row_between_the_costs_and_the_bills() -> None:
    state = _at(_started(current=0, savings=5000), 40)
    for amount in (437, 238):
        state = ledger.pay(
            state, amount, cause=MOBILE, flow_class="out", part="costs", row="always"
        )
    hub = _view(state).hub
    assert hub is not None
    rows = {row.id: row for row in hub.month_summary}
    assert list(rows) == ["money.costs", "money.cover"]
    cover = rows["money.cover"]
    assert (cover.title, cover.amount, cover.amount_text, cover.meta, cover.key) == (
        "Post savings_cover",
        675,
        f"675{NBSP}kr",
        "Brukskontoen hadde ikke nok.",
        "move",
    )
    assert rows["money.costs"].key == "out"


def test_the_cover_row_sits_between_the_costs_and_the_bills_line() -> None:
    state = _continue(_at(_started(current=100, savings=5000), 36))
    assert [row[0] for row in _summary(state)] == ["money.costs", "money.cover", "money.bills"]


def test_a_month_savings_covered_nothing_has_no_cover_row() -> None:
    state = _continue(_at(_started(current=10_000, savings=5000), 36))
    assert "money.cover" not in [row[0] for row in _summary(state)]
