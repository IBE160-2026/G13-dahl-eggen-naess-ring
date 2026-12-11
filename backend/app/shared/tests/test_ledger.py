"""The kernel's draws, ledger, choices and results (AD-6, AD-9, AD-13; Story 2.3).

Test states are built from a stub kernel; the pengegave itself is tested in the `life`
slice and the real kernel in `backend/tests/test_kernel.py`.
"""

import uuid
from typing import Any, Literal

import pytest
from pydantic import BaseModel, ConfigDict

from app.shared.engine import ledger
from app.shared.engine.actions import ActionModel, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import ChoicesSection, record_choice
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws, DrawStore, draw_index, pengegave_key, store_key
from app.shared.engine.kernel import Kernel, KernelBuilder, KernelError
from app.shared.engine.ledger import (
    ClosedMonth,
    LedgerError,
    LedgerSection,
    choice_cause,
    flow_total,
    largest_remainder,
    system_cause,
    year_months,
    year_totals,
)
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.results import ResultLine, ResultsSection, append_result, result_ids
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.tests.engine_fixtures import content_set

GIFT = system_cause("pengegave")


class Notes(BaseModel):
    model_config = ConfigDict(frozen=True)
    note: str = ""


class Poke(ActionModel):
    type: Literal["poke"]
    target: Literal["notes", "core", "ledger", "draws"]


def _poke(state: Any, action: Poke, ctx: KernelContext) -> Any:
    if action.target == "notes":
        return with_section(state, Notes(note="poked"))
    if action.target == "core":
        core = section(state, GameCore)
        return with_section(state, core.model_copy(update={"current_month": 9}))
    if action.target == "draws":
        state, _ = ctx.draws.draw(state, 1, "poke:test", 6)
        return state
    return ledger.receive(state, 5, cause=system_cause("poke"), flow_class="in", part="other")


def _kernel(*, owner: str = "notes") -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("notes")
    builder.add_state_section("notes", Notes, 15)
    if owner != "notes":
        builder.add_slice(owner)
    builder.add_action(Poke, _poke, starts_next_month=False)
    return builder.build()


def _fresh(kernel: Kernel) -> Any:
    return new_state(kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1")


def _started(kernel: Kernel, seed: int = 7) -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    return apply(state, start, content_set(), seed, kernel)


def _with_money(current: int = 0) -> Any:
    state = _started(_kernel())
    if current:
        state = ledger.receive(state, current, cause=GIFT, flow_class="in", part="other")
    return state


def _total(balance: ledger.Balance) -> int:
    return sum(balance.parts.values())


# --- draws ---------------------------------------------------------------------------------


def test_a_draw_depends_on_seed_month_and_key_alone() -> None:
    assert draw_index(42, 1, "pengegave:start", 21) == draw_index(42, 1, "pengegave:start", 21)
    many = {draw_index(seed, 1, pengegave_key(), 1_000_000) for seed in range(20)}
    assert len(many) > 15


def test_every_pengegave_amount_is_reachable() -> None:
    hits = {draw_index(seed, 1, pengegave_key(), 21) for seed in range(2000)}
    assert hits == set(range(21))


def test_a_draw_is_stored_and_read_back() -> None:
    state = _with_money()
    draws = Draws(seed=11)
    state, first = draws.draw(state, 1, "test:x", 5, value=lambda i: 100 + i)
    assert section(state, DrawStore).values == {store_key(1, "test:x"): first}
    # Another seed reads the stored result: the store wins over a new draw.
    again, second = Draws(seed=999).draw(state, 1, "test:x", 5, value=lambda i: 100 + i)
    assert second == first
    assert again is state


def test_a_pre_filled_store_fixes_the_result() -> None:
    state = with_section(_with_money(), DrawStore(values={"1:test:x": 4242}))
    _, result = Draws(seed=1).draw(state, 1, "test:x", 5)
    assert result == 4242


def test_a_draw_needs_an_outcome() -> None:
    with pytest.raises(ValueError):
        draw_index(1, 1, "k", 0)


# --- largest remainder -------------------------------------------------------------------------


def test_the_prd_example_splits_113_into_75_and_38() -> None:
    weights = {system_cause("wage"): 4000, choice_cause(1): 2000}
    assert largest_remainder(113, weights) == {"system:wage": 75, "choice:1": 38}


def test_a_tie_goes_to_the_earliest_cause() -> None:
    weights = {choice_cause(2): 1, choice_cause(1): 1, system_cause("b"): 1}
    # 2 kroner over three equal causes: system first, then choice 1.
    assert largest_remainder(2, weights) == {"system:b": 1, "choice:1": 1, "choice:2": 0}


@pytest.mark.parametrize("total", [0, 1, 7, 113, 9999])
def test_shares_always_sum_to_the_total(total: int) -> None:
    weights = {system_cause("a"): 3, choice_cause(1): 7, choice_cause(3): 11}
    assert sum(largest_remainder(total, weights).values()) == total


def test_largest_remainder_refuses_an_empty_weight() -> None:
    with pytest.raises(LedgerError):
        largest_remainder(5, {system_cause("a"): 0})


def test_an_unknown_cause_is_a_ledger_error() -> None:
    with pytest.raises(LedgerError):
        ledger.cause_order("request:abc")


# --- ledger calls --------------------------------------------------------------------------------


def test_the_start_opens_month_one_with_empty_totals_and_results() -> None:
    state = _started(_kernel())
    assert section(state, LedgerSection).month == 1
    assert section(state, LedgerSection).totals == {}
    assert section(state, ResultsSection) == ResultsSection(month=1, entries=[])


def test_receive_pay_and_transfer_keep_parts_summing_to_the_balance() -> None:
    state = _with_money(10000)
    state = ledger.transfer(
        state,
        4000,
        source="current",
        target="savings",
        cause=choice_cause(1),
        flow_class="internal",
        part="transfer",
    )
    state = ledger.pay(state, 3000, cause=choice_cause(1), flow_class="out", part="purchases")
    book = section(state, LedgerSection)
    assert book.current == ledger.Balance(amount=3000, parts={"system:pengegave": 3000})
    assert book.savings == ledger.Balance(amount=4000, parts={"choice:1": 4000})
    assert _total(book.current) == book.current.amount
    assert book.totals == {
        "in": {"other": 10000},
        "internal": {"transfer": 4000},
        "out": {"purchases": 3000},
    }
    # Only in and out count toward a choice's money (AD-9).
    assert book.choice_money == {"choice:1": -3000}


def test_a_payment_reduces_parts_by_largest_remainder() -> None:
    state = _with_money()
    state = ledger.receive(state, 4000, cause=system_cause("wage"), flow_class="in", part="wage")
    state = ledger.receive(state, 2000, cause=choice_cause(1), flow_class="in", part="other")
    state = ledger.pay(state, 113, cause=choice_cause(2), flow_class="out", part="spending")
    parts = section(state, LedgerSection).current.parts
    assert parts == {"system:wage": 4000 - 75, "choice:1": 2000 - 38}


def test_in_minus_out_equals_the_change_in_both_accounts() -> None:
    state = _with_money()
    before = section(state, LedgerSection)
    state = ledger.receive(state, 18000, cause=GIFT, flow_class="in", part="other")
    state = ledger.transfer(
        state,
        9000,
        source="current",
        target="savings",
        cause=choice_cause(1),
        flow_class="internal",
        part="transfer",
    )
    state = ledger.pay(state, 4120, cause=choice_cause(1), flow_class="out", part="purchases")
    after = section(state, LedgerSection)
    flows = sum(after.totals["in"].values()) - sum(after.totals["out"].values())
    change = (after.current.amount + after.savings.amount) - (
        before.current.amount + before.savings.amount
    )
    assert flows == change


def test_an_overdraw_is_a_ledger_error() -> None:
    state = _with_money(100)
    with pytest.raises(LedgerError, match="can't take 101"):
        ledger.pay(state, 101, cause=choice_cause(1), flow_class="out", part="purchases")


@pytest.mark.parametrize("amount", [0, -5])
def test_a_zero_or_negative_amount_is_a_ledger_error(amount: int) -> None:
    with pytest.raises(LedgerError):
        ledger.receive(_with_money(), amount, cause=GIFT, flow_class="in", part="other")


def test_a_flow_class_and_part_must_match() -> None:
    with pytest.raises(LedgerError, match="out/other"):
        ledger.pay(_with_money(100), 5, cause=GIFT, flow_class="out", part="other")


def test_a_ledger_call_before_the_start_is_a_ledger_error() -> None:
    kernel = _kernel()
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    with pytest.raises(LedgerError, match="no month is open"):
        ledger.receive(state, 5, cause=GIFT, flow_class="in", part="other")


def test_opening_a_month_resets_totals_and_results_but_keeps_balances() -> None:
    state = _with_money(500)
    state, _ = append_result(
        state,
        choice=1,
        event_id="E-000",
        option=0,
        lines=[],
        current_before=500,
        current_after=500,
        savings_before=0,
        savings_after=0,
    )
    state = ledger.open_month(state, 2)
    book = section(state, LedgerSection)
    assert (book.month, book.totals, book.current.amount) == (2, {}, 500)
    assert result_ids(state) == []


# --- choices and results ------------------------------------------------------------------------


def test_choices_get_sequence_numbers_and_results_month_ids() -> None:
    state = _with_money()
    state, first = record_choice(
        state, month=1, event_id="E-000", event_version=1, option=0, stress=-2, social=-2
    )
    state, second = record_choice(
        state, month=1, event_id="E-001", event_version=1, option=1, stress=0, social=1
    )
    assert (first, second) == (1, 2)
    assert section(state, ChoicesSection).next_seq == 3
    entry = dict(
        choice=1,
        event_id="E-000",
        option=0,
        lines=[ResultLine(kind="saved", amount=1, cause=choice_cause(1))],
        current_before=1,
        current_after=0,
        savings_before=0,
        savings_after=1,
    )
    state, a = append_result(state, **entry)
    state, b = append_result(state, **entry)
    assert (a, b) == ("1-1", "1-2")


def test_an_engine_refusal_has_a_known_code_and_tag() -> None:
    assert (ActionRefused("already_chosen").tag, ActionRefused("invalid_option").tag) == (
        "turn",
        "input",
    )
    with pytest.raises(ValueError):
        ActionRefused("no_such_code")


# --- handlers (AD-21) ----------------------------------------------------------------------------


def test_a_slice_action_needs_a_handler() -> None:
    builder = KernelBuilder()
    builder.add_slice("notes")
    with pytest.raises(KernelError, match="needs a handler"):
        builder.add_action(Poke, starts_next_month=False)


@pytest.mark.parametrize("target", ["notes", "ledger", "draws"])
def test_a_handler_writes_its_own_section_and_the_kernel_functions(target: str) -> None:
    kernel = _kernel()
    state = _started(kernel)
    after = apply(state, Poke(type="poke", target=target), content_set(), 7, kernel)  # type: ignore[arg-type]
    assert after != state


def test_a_handler_that_writes_core_is_refused() -> None:
    kernel = _kernel()
    with pytest.raises(KernelError, match="changed the section 'core' owned by 'kernel'"):
        apply(_started(kernel), Poke(type="poke", target="core"), content_set(), 7, kernel)


def test_a_handler_that_writes_another_slices_section_is_refused() -> None:
    kernel = _kernel(owner="intruder")
    with pytest.raises(KernelError, match="changed the section 'notes' owned by 'notes'"):
        apply(_started(kernel), Poke(type="poke", target="notes"), content_set(), 7, kernel)


# --- Story 3.1: entries, carried causes, interest and the choice sign ---------------------------


def test_every_call_appends_an_entry_and_opening_a_month_empties_them() -> None:
    state = _with_money(1000)
    state = ledger.transfer(
        state,
        400,
        source="current",
        target="savings",
        cause=system_cause("transfer"),
        flow_class="internal",
        part="transfer",
    )
    state = ledger.pay(state, 100, cause=choice_cause(1), flow_class="out", part="purchases")
    entries = section(state, LedgerSection).entries
    assert [(e.flow_class, e.part, e.amount, e.source, e.target, e.cause) for e in entries] == [
        ("in", "other", 1000, None, "current", GIFT),
        ("internal", "transfer", 400, "current", "savings", "system:transfer"),
        ("out", "purchases", 100, "current", None, "choice:1"),
    ]
    assert section(ledger.open_month(state, 2), LedgerSection).entries == []


def test_a_transfer_relabels_by_default_and_carries_parts_when_asked() -> None:
    state = _with_money()
    state = ledger.receive(state, 750, cause=choice_cause(1), flow_class="in", part="other")
    state = ledger.receive(state, 250, cause=GIFT, flow_class="in", part="other")
    common = {
        "source": "current",
        "target": "savings",
        "cause": system_cause("transfer"),
        "flow_class": "internal",
        "part": "transfer",
    }
    relabelled = ledger.transfer(state, 400, **common)  # type: ignore[arg-type]
    assert section(relabelled, LedgerSection).savings.parts == {"system:transfer": 400}
    carried = ledger.transfer(state, 400, carry_parts=True, **common)  # type: ignore[arg-type]
    book = section(carried, LedgerSection)
    assert book.savings == ledger.Balance(amount=400, parts={GIFT: 100, "choice:1": 300})
    assert book.current == ledger.Balance(amount=600, parts={GIFT: 150, "choice:1": 450})
    # Internal moves never count toward a choice's money (AD-9).
    assert book.choice_money == {"choice:1": 750}


def test_interest_is_split_by_largest_remainder_and_counts_for_each_choice() -> None:
    state = _with_money()
    state = ledger.receive(state, 2, cause=choice_cause(1), flow_class="in", part="other")
    state = ledger.receive(state, 1, cause=choice_cause(2), flow_class="in", part="other")
    state = ledger.transfer(
        state,
        3,
        source="current",
        target="savings",
        cause=system_cause("transfer"),
        flow_class="internal",
        part="transfer",
        carry_parts=True,
    )
    # 5 kr over 2 and 1: 3.33 and 1.67, so 3 and 2 (the larger remainder gets the krone).
    state = ledger.add_interest(state, 5, account="savings", cause=system_cause("savings_interest"))
    book = section(state, LedgerSection)
    assert book.savings == ledger.Balance(amount=8, parts={"choice:1": 5, "choice:2": 3})
    assert book.totals["interest"] == {"earned": 5}
    assert book.choice_money == {"choice:1": 2 + 3, "choice:2": 1 + 2}
    assert book.entries[-1].cause == "system:savings_interest"
    assert book.entries[-1].target == "savings"


def test_interest_on_an_empty_account_is_a_ledger_error() -> None:
    with pytest.raises(LedgerError, match="no interest"):
        ledger.add_interest(
            _with_money(100), 1, account="savings", cause=system_cause("savings_interest")
        )


def test_interest_books_the_cause_its_caller_names() -> None:
    """The caller names the rule (Story 3.2's BSU passes its own), never a fixed one."""
    state = ledger.receive(_with_money(), 100, cause=choice_cause(1), flow_class="in", part="other")
    state = ledger.transfer(
        state,
        100,
        source="current",
        target="savings",
        cause=system_cause("transfer"),
        flow_class="internal",
        part="transfer",
        carry_parts=True,
    )
    state = ledger.add_interest(state, 1, account="savings", cause=system_cause("pengegave"))
    assert section(state, LedgerSection).entries[-1].cause == system_cause("pengegave")


def test_charged_interest_counts_against_a_choice() -> None:
    """The choice sign is keyed by (flow class, part): earned +1, charged −1 (AD-9)."""
    assert ledger._CHOICE_SIGN[("interest", "earned")] == 1
    assert ledger._CHOICE_SIGN[("interest", "charged")] == -1
    assert ("internal", "transfer") not in ledger._CHOICE_SIGN
    assert ("tax", "tax") not in ledger._CHOICE_SIGN


def test_an_entry_with_an_unknown_cause_is_a_cause_link_error() -> None:
    state = _with_money(100)
    book = section(state, LedgerSection)
    stray = book.entries[0].model_copy(update={"cause": "system:nobody"})
    state = with_section(state, book.model_copy(update={"entries": [stray]}))
    assert cause_link_errors(state) == [
        "ledger.entries[0]: 'system:nobody' points to no choice and no rule"
    ]


# --- interest shares and entry ids (Story 9.1) ---------------------------------------------


def _saved(*parts: tuple[int, int]) -> Any:
    """Savings built from (choice seq, kroner) parts, moved with their causes."""
    state = _with_money()
    for seq, amount in parts:
        state = ledger.receive(
            state, amount, cause=choice_cause(seq), flow_class="in", part="other"
        )
    return ledger.transfer(
        state,
        sum(amount for _, amount in parts),
        source="current",
        target="savings",
        cause=system_cause("transfer"),
        flow_class="internal",
        part="transfer",
        carry_parts=True,
    )


def test_an_interest_entry_keeps_its_shares() -> None:
    # The spec's example: 113 kr of interest on 4 000 + 2 000 is 75 + 38 (FR-36).
    state = _saved((1, 4000), (2, 2000))
    state = ledger.add_interest(
        state, 113, account="savings", cause=system_cause("savings_interest")
    )
    entry = section(state, LedgerSection).entries[-1]
    assert entry.shares == {"choice:1": 75, "choice:2": 38}
    assert sum(entry.shares.values()) == entry.amount


def test_a_zero_share_is_left_out_and_the_rest_still_sums() -> None:
    state = _saved((1, 1000), (2, 1))
    state = ledger.add_interest(state, 2, account="savings", cause=system_cause("savings_interest"))
    entry = section(state, LedgerSection).entries[-1]
    assert entry.shares == {"choice:1": 2}


def test_an_entry_that_is_no_split_has_no_shares() -> None:
    state = _saved((1, 100))
    assert [entry.shares for entry in section(state, LedgerSection).entries] == [{}, {}]


def test_an_entry_from_before_the_shares_reads_with_none() -> None:
    old = {"flow_class": "interest", "part": "earned", "amount": 5}
    entry = ledger.LedgerEntry.model_validate(
        old | {"source": None, "target": "savings", "cause": "system:savings_interest"}
    )
    assert entry.shares == {}


def test_an_entry_id_is_the_month_and_its_place_from_one() -> None:
    assert ledger.entry_id(1, 0) == "1-1"
    assert ledger.entry_id(14, 2) == "14-3"


def test_a_share_with_no_choice_is_a_cause_link_error() -> None:
    state = _saved((1, 100))
    state = ledger.add_interest(state, 3, account="savings", cause=system_cause("savings_interest"))
    book = section(state, LedgerSection)
    index = len(book.entries) - 1
    error = f"ledger.entries[{index}].shares: 'choice:9' points to no choice and no rule"
    assert error not in cause_link_errors(state)
    stray = book.entries[-1].model_copy(update={"shares": {"choice:9": 3}})
    state = with_section(state, book.model_copy(update={"entries": [*book.entries[:-1], stray]}))
    assert error in cause_link_errors(state)


# --- year totals (Story 4.1) ---------------------------------------------------------------


def test_year_totals_sum_the_calendar_years_closed_months_and_the_open_one() -> None:
    ledger = LedgerSection(
        month=15,
        totals={"in": {"wage": 7}},
        closed=[
            ClosedMonth(month=12, totals={"in": {"wage": 1000}}),
            ClosedMonth(month=13, totals={"in": {"wage": 100}, "out": {"costs": 30}}),
            ClosedMonth(month=14, totals={"in": {"other": 10}, "interest": {"earned": 2}}),
        ],
    )
    state = with_section(_fresh(_kernel()), ledger)
    totals = year_totals(state, 15)
    assert totals == {
        "in": {"wage": 107, "other": 10},
        "out": {"costs": 30},
        "interest": {"earned": 2},
    }
    assert (flow_total(totals, "in"), flow_total(totals, "tax")) == (117, 0)
    # A month already closed isn't added again from the running totals.
    closed = ledger.model_copy(
        update={"closed": [*ledger.closed, ClosedMonth(month=15, totals={"in": {"wage": 7}})]}
    )
    assert year_totals(with_section(_fresh(_kernel()), closed), 15)["in"] == {
        "wage": 107,
        "other": 10,
    }
    # A year with nothing known sums to nothing.
    assert year_totals(with_section(_fresh(_kernel()), LedgerSection(month=30)), 30) == {}


# --- the BSU (Story 3.2) --------------------------------------------------------------------


def _in_bsu(state: Any, amount: int) -> Any:
    return ledger.transfer(
        state,
        amount,
        source="current",
        target="bsu",
        cause=system_cause("bsu_deposit"),
        flow_class="internal",
        part="transfer",
        carry_parts=True,
    )


WITHDRAWAL = system_cause("bsu_withdrawal")


def test_withdraw_all_claws_back_then_moves_the_rest_with_its_parts() -> None:
    state = ledger.receive(_with_money(), 750, cause=choice_cause(1), flow_class="in", part="other")
    state = ledger.receive(state, 250, cause=GIFT, flow_class="in", part="other")
    state = _in_bsu(state, 1000)
    after = ledger.withdraw_all(state, source="bsu", cause=WITHDRAWAL, clawback=101)
    book = section(after, LedgerSection)
    assert book.bsu == ledger.Balance()
    # 101 out of 250 (gift) and 750 (choice): 25.25 and 75.75, so 25 and 76.
    assert book.current == ledger.Balance(amount=899, parts={GIFT: 225, "choice:1": 674})
    clawback, payout = book.entries[-2:]
    assert (clawback.flow_class, clawback.part, clawback.amount) == ("out", "bsu_deduction", 101)
    assert (clawback.source, clawback.target, clawback.cause) == ("bsu", None, WITHDRAWAL)
    assert (payout.flow_class, payout.part, payout.amount) == ("internal", "transfer", 899)
    assert (payout.source, payout.target) == ("bsu", "current")
    assert book.totals["out"] == {"bsu_deduction": 101}
    # The clawback is booked under a system cause: no choice's money total changes.
    assert book.choice_money == {"choice:1": 750}


def test_withdraw_all_skips_a_zero_clawback() -> None:
    state = _in_bsu(_with_money(500), 500)
    after = ledger.withdraw_all(state, source="bsu", cause=WITHDRAWAL, clawback=0)
    book = section(after, LedgerSection)
    assert [e.part for e in book.entries[-2:]] == ["transfer", "transfer"]
    assert (book.current.amount, book.bsu.amount) == (500, 0)


def test_withdraw_all_skips_the_payout_when_the_clawback_takes_everything() -> None:
    state = _in_bsu(_with_money(100), 100)
    after = ledger.withdraw_all(state, source="bsu", cause=WITHDRAWAL, clawback=100)
    book = section(after, LedgerSection)
    assert book.entries[-1].part == "bsu_deduction"
    assert (book.current.amount, book.bsu.amount) == (0, 0)


@pytest.mark.parametrize(
    ("source", "clawback", "message"),
    [
        ("bsu", 501, "can't claw back"),
        ("bsu", -1, "0 or more"),
    ],
)
def test_a_withdraw_all_that_cant_happen_is_a_ledger_error(
    source: str, clawback: int, message: str
) -> None:
    state = _in_bsu(_with_money(500), 500)
    with pytest.raises(LedgerError, match=message):
        ledger.withdraw_all(state, source=source, cause=WITHDRAWAL, clawback=clawback)  # type: ignore[arg-type]


def test_the_bsu_deduction_part_counts_as_out_and_the_bsu_causes_are_system_causes() -> None:
    assert ledger._CHOICE_SIGN[("out", "bsu_deduction")] == -1
    assert {"bsu_deposit", "bsu_withdrawal", "bsu_interest", "bsu_deduction"} <= (
        ledger.SYSTEM_CAUSES
    )


def test_a_bsu_part_with_an_unknown_cause_is_a_cause_link_error() -> None:
    state = _with_money()
    book = section(state, LedgerSection)
    stray = book.model_copy(update={"bsu": ledger.Balance(amount=5, parts={"choice:9": 5})})
    assert cause_link_errors(with_section(state, stray)) == [
        "ledger.bsu.parts: 'choice:9' points to no choice and no rule"
    ]


def test_year_of_counts_calendar_years_from_month_1() -> None:
    assert [ledger.year_of(m) for m in (1, 2, 12, 13, 24, 25, 48, 49, 60)] == [
        0,
        0,
        0,
        1,
        1,
        2,
        3,
        4,
        4,
    ]
    # The same years as `_first_of_year`'s Januaries.
    for month in range(1, 61):
        assert ledger._first_of_year(month) == 12 * ledger.year_of(month) + 1


# --- year months (Story 4.2) ---------------------------------------------------------------


def test_year_months_reads_each_month_of_the_year_as_year_totals_counts_it() -> None:
    ledger = LedgerSection(
        month=19,
        totals={"in": {"wage": 7}},
        closed=[
            ClosedMonth(month=12, totals={"in": {"wage": 1000}}),
            ClosedMonth(month=15, totals={"out": {"costs": 30}}),
            ClosedMonth(month=17, totals={"in": {"other": 10}}),
        ],
    )
    state = with_section(_fresh(_kernel()), ledger)
    months = year_months(state, 19)
    assert [(row.month, row.kind, row.totals) for row in months] == [
        (13, "unknown", None),
        (14, "unknown", None),
        (15, "closed", {"out": {"costs": 30}}),
        (16, "unknown", None),
        (17, "closed", {"in": {"other": 10}}),
        (18, "unknown", None),
        (19, "open", {"in": {"wage": 7}}),
        *((month, "later", None) for month in range(20, 25)),
    ]
    # The months with totals are the ones `year_totals` sums.
    assert year_totals(state, 19) == {"in": {"other": 10, "wage": 7}, "out": {"costs": 30}}
    # A closed open month reads as closed: the life is completed after month 60.
    done = LedgerSection(
        month=60, closed=[ClosedMonth(month=m, totals={"in": {"wage": m}}) for m in range(49, 61)]
    )
    rows = year_months(with_section(_fresh(_kernel()), done), 60)
    assert [(row.month, row.kind) for row in rows] == [(m, "closed") for m in range(49, 61)]


# --- the row `always` and negative balances (Story 3.3) ------------------------------------

MOBILE = system_cause("mobile")


def _overdrawn(state: Any, amount: int) -> Any:
    """The current account set to `amount` below 0 with no parts, as a document from the
    interim before savings cover (Stories 3.3-3.4) may hold it."""
    book = section(state, LedgerSection)
    return with_section(
        state, book.model_copy(update={"current": ledger.Balance(amount=amount, parts={})})
    )


def test_an_always_charge_takes_the_current_account_below_0_with_no_parts() -> None:
    state = _with_money(100)
    state = ledger.pay(state, 437, cause=MOBILE, flow_class="out", part="costs", row="always")
    book = section(state, LedgerSection)
    assert book.current == ledger.Balance(amount=-337, parts={})
    assert book.entries[-1].amount == 437
    assert book.totals["out"] == {"costs": 437}
    # A negative balance holds no cause, so the cause-link check has nothing to flag.
    assert cause_link_errors(state) == []


def test_an_always_charge_takes_the_positive_parts_in_proportion() -> None:
    state = _with_money()
    state = ledger.receive(
        state, 4000, cause=system_cause("pengegave"), flow_class="in", part="other"
    )
    state = ledger.receive(state, 2000, cause=choice_cause(1), flow_class="in", part="other")
    state = ledger.pay(state, 113, cause=MOBILE, flow_class="out", part="costs", row="always")
    assert section(state, LedgerSection).current.parts == {GIFT: 4000 - 75, "choice:1": 2000 - 38}


def test_an_always_charge_on_a_negative_balance_goes_further_down() -> None:
    state = ledger.pay(
        _with_money(), 299, cause=MOBILE, flow_class="out", part="costs", row="always"
    )
    state = ledger.pay(
        state, 238, cause=system_cause("transport"), flow_class="out", part="costs", row="always"
    )
    assert section(state, LedgerSection).current == ledger.Balance(amount=-537, parts={})


def test_the_row_current_still_raises_above_the_current_account() -> None:
    state = _with_money(100)
    with pytest.raises(LedgerError, match="can't take 101"):
        ledger.pay(state, 101, cause=MOBILE, flow_class="out", part="costs", row="current")
    state = ledger.pay(
        _with_money(100), 437, cause=MOBILE, flow_class="out", part="costs", row="always"
    )
    with pytest.raises(LedgerError, match="can't take 1"):
        ledger.pay(state, 1, cause=system_cause("spending"), flow_class="out", part="spending")


def test_an_unknown_payment_row_is_a_ledger_error() -> None:
    with pytest.raises(LedgerError, match="isn't a payment row"):
        ledger.pay(_with_money(100), 5, cause=MOBILE, flow_class="out", part="costs", row="debt")  # type: ignore[arg-type]


def test_income_into_a_negative_balance_fills_the_deficit_first() -> None:
    state = ledger.pay(
        _with_money(100), 537, cause=MOBILE, flow_class="out", part="costs", row="always"
    )
    state = ledger.receive(state, 1000, cause=choice_cause(1), flow_class="in", part="other")
    assert section(state, LedgerSection).current == ledger.Balance(
        amount=563, parts={"choice:1": 563}
    )


def test_income_that_doesnt_fill_the_deficit_adds_no_part() -> None:
    state = ledger.pay(
        _with_money(), 537, cause=MOBILE, flow_class="out", part="costs", row="always"
    )
    state = ledger.receive(state, 500, cause=GIFT, flow_class="in", part="other")
    assert section(state, LedgerSection).current == ledger.Balance(amount=-37, parts={})
    state = ledger.receive(state, 37, cause=GIFT, flow_class="in", part="other")
    assert section(state, LedgerSection).current == ledger.Balance(amount=0, parts={})


def test_carried_parts_into_a_negative_balance_fill_the_deficit_then_split() -> None:
    # Savings of 750 (choice 1) and 250 (gift); the current account at −437.
    state = ledger.receive(_with_money(), 750, cause=choice_cause(1), flow_class="in", part="other")
    state = ledger.receive(state, 250, cause=GIFT, flow_class="in", part="other")
    state = ledger.transfer(
        state,
        1000,
        source="current",
        target="savings",
        cause=system_cause("transfer"),
        flow_class="internal",
        part="transfer",
        carry_parts=True,
    )
    # The current account at −437 while savings hold money: a document from 3.3's interim,
    # before savings cover (Story 3.4) existed.
    state = _overdrawn(state, -437)
    state = ledger.transfer(
        state,
        1000,
        source="savings",
        target="current",
        cause=system_cause("transfer"),
        flow_class="internal",
        part="transfer",
        carry_parts=True,
    )
    book = section(state, LedgerSection)
    # 563 left after the deficit, split 750:250 → 422.25 and 140.75 → 422 and 141.
    assert book.current == ledger.Balance(amount=563, parts={GIFT: 141, "choice:1": 422})
    assert book.savings == ledger.Balance()


def test_a_relabelled_transfer_into_a_negative_balance_fills_the_deficit_first() -> None:
    state = ledger.receive(_with_money(), 300, cause=GIFT, flow_class="in", part="other")
    state = ledger.transfer(
        state,
        300,
        source="current",
        target="savings",
        cause=GIFT,
        flow_class="internal",
        part="transfer",
    )
    state = _overdrawn(state, -100)
    state = ledger.transfer(
        state,
        300,
        source="savings",
        target="current",
        cause=system_cause("transfer"),
        flow_class="internal",
        part="transfer",
    )
    assert section(state, LedgerSection).current == ledger.Balance(
        amount=200, parts={"system:transfer": 200}
    )


def test_no_interest_is_earned_on_a_negative_balance() -> None:
    state = ledger.pay(
        _with_money(), 10, cause=MOBILE, flow_class="out", part="costs", row="always"
    )
    with pytest.raises(LedgerError, match="no interest"):
        ledger.add_interest(state, 1, account="current", cause=system_cause("savings_interest"))


def test_interest_charged_this_month_reads_the_open_months_entries() -> None:
    state = _with_money(100)
    assert ledger.interest_charged_this_month(state) is False
    book = section(state, LedgerSection)
    charged = book.entries[0].model_copy(
        update={"flow_class": "interest", "part": "charged", "source": "current", "target": None}
    )
    state = with_section(state, book.model_copy(update={"entries": [*book.entries, charged]}))
    assert ledger.interest_charged_this_month(state) is True


def test_the_cost_and_spending_causes_are_system_causes() -> None:
    assert {"mobile", "transport", "spending"} <= ledger.SYSTEM_CAUSES


# --- savings cover and what a choice can use (Story 3.4) --------------------------------

COVER = system_cause("savings_cover")


def _accounts(current: int = 0, savings: int = 0, bsu: int = 0) -> Any:
    """A started state with `current`, `savings` and `bsu` on the accounts, each put there
    by the gift and moved with the player's own transfer."""
    state = _with_money(current + savings + bsu)
    for amount, target in ((savings, "savings"), (bsu, "bsu")):
        if amount:
            state = ledger.transfer(
                state,
                amount,
                source="current",
                target=target,
                cause=system_cause("transfer"),
                flow_class="internal",
                part="transfer",
                carry_parts=True,
            )
    return state


def _cost(state: Any, amount: int, row: Any = "always") -> Any:
    return ledger.pay(state, amount, cause=MOBILE, flow_class="out", part="costs", row=row)


def _covers(state: Any) -> list[ledger.LedgerEntry]:
    return [entry for entry in section(state, LedgerSection).entries if entry.cause == COVER]


def test_a_cost_the_current_account_covers_moves_nothing_from_savings() -> None:
    state = _cost(_accounts(1000, 5000), 537)
    book = section(state, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (463, 5000)
    assert _covers(state) == []


def test_savings_cover_the_rest_of_a_cost_right_before_it() -> None:
    state = _cost(_accounts(100, 5000), 537)
    book = section(state, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (0, 4563)
    cover, payment = book.entries[-2:]
    assert cover == ledger.LedgerEntry(
        flow_class="internal",
        part="transfer",
        amount=437,
        source="savings",
        target="current",
        cause=COVER,
    )
    assert (payment.cause, payment.amount, payment.part) == (MOBILE, 537, "costs")
    assert book.totals["internal"] == {"transfer": 5000 + 437}
    assert cause_link_errors(state) == []


def test_a_cost_takes_what_savings_hold_and_is_charged_anyway() -> None:
    state = _cost(_accounts(0, 200), 537)
    book = section(state, LedgerSection)
    assert book.current == ledger.Balance(amount=-337, parts={})
    assert book.savings == ledger.Balance()
    assert [entry.amount for entry in _covers(state)] == [200]


def test_a_cost_with_no_money_anywhere_is_charged_with_no_cover() -> None:
    state = _cost(_accounts(), 537)
    assert section(state, LedgerSection).current.amount == -537
    assert _covers(state) == []


def test_the_cover_fills_an_interim_documents_deficit_too() -> None:
    state = _overdrawn(_accounts(0, 10_000), -500)
    state = _cost(state, 300)
    book = section(state, LedgerSection)
    assert [entry.amount for entry in _covers(state)] == [800]
    assert (book.current.amount, book.savings.amount) == (0, 9200)


def test_an_option_is_paid_from_savings_when_the_current_account_is_empty() -> None:
    state = _accounts(0, 9569)
    assert ledger.missing_for_choice(state, 2500) == 0
    state = ledger.pay(
        state, 2500, cause=choice_cause(1), flow_class="out", part="purchases", row="choice"
    )
    book = section(state, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (0, 7069)
    assert [entry.amount for entry in _covers(state)] == [2500]
    # The cover is internal: only the payment counts toward the choice's money.
    assert book.choice_money["choice:1"] == -2500


def test_an_option_above_the_current_account_and_savings_is_a_ledger_error() -> None:
    state = _accounts(400, 600)
    with pytest.raises(LedgerError, match="can't pay 2500 from 1000"):
        ledger.pay(
            state, 2500, cause=choice_cause(1), flow_class="out", part="purchases", row="choice"
        )
    book = section(state, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (400, 600)


def test_spending_never_draws_on_savings() -> None:
    state = _accounts(0, 5000)
    with pytest.raises(LedgerError, match="can't take 1"):
        ledger.pay(state, 1, cause=system_cause("spending"), flow_class="out", part="spending")
    assert section(state, LedgerSection).savings.amount == 5000


def test_the_bsu_never_covers_a_payment() -> None:
    state = _cost(_accounts(bsu=5000), 537)
    book = section(state, LedgerSection)
    assert book.current.amount == -537
    assert book.bsu.amount == 5000
    assert _covers(state) == []


def test_a_covered_payment_that_leaves_savings_and_a_negative_account_is_a_ledger_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ledger, "_covered", lambda state, amount: state)
    with pytest.raises(LedgerError, match="below 0 with savings left"):
        _cost(_accounts(0, 5000), 537)


@pytest.mark.parametrize(
    ("current", "savings", "cost", "money", "missing"),
    [
        (0, 9569, 2500, 9569, 0),
        (0, 1000, 2500, 1000, 1500),
        (-300, 0, 100, 0, 100),
        (-300, 1000, 100, 700, 0),
        (500, 0, 500, 500, 0),
    ],
)
def test_what_a_choice_can_use_and_lacks(
    current: int, savings: int, cost: int, money: int, missing: int
) -> None:
    state = _accounts(max(current, 0), savings)
    if current < 0:
        state = _overdrawn(state, current)
    assert ledger.money_for_choices(state) == money
    assert ledger.missing_for_choice(state, cost) == missing


def test_the_bsu_doesnt_count_toward_what_a_choice_can_use() -> None:
    assert ledger.money_for_choices(_accounts(100, 200, 5000)) == 300


def test_savings_cover_is_a_system_cause() -> None:
    assert "savings_cover" in ledger.SYSTEM_CAUSES


# --- interest per choice (Story 4.5) ----------------------------------------------------------


def test_charged_interest_is_kept_per_choice_beside_its_money() -> None:
    """FR-39's debt line reads each choice's share of `interest/charged` (Epic 7 charges
    it; booked here with `pay`): the share is kept positive in `choice_interest`, and the
    choice money counts it as charged."""
    state = _with_money(1000)
    state, seq = record_choice(
        state, month=1, event_id="E-000", event_version=1, option=0, stress=0, social=0
    )
    cause = choice_cause(seq)
    state = ledger.pay(state, 300, cause=cause, flow_class="out", part="purchases")
    state = ledger.pay(state, 406, cause=cause, flow_class="interest", part="charged")
    state = ledger.pay(state, 4, cause=GIFT, flow_class="interest", part="charged")
    book = section(state, LedgerSection)
    assert book.choice_interest == {cause: 406}
    assert book.choice_money == {cause: -706}
    assert cause_link_errors(state) == []
    stray = book.model_copy(update={"choice_interest": {**book.choice_interest, "choice:99": 5}})
    assert cause_link_errors(with_section(state, stray)) == [
        "ledger.choice_interest: 'choice:99' points to no choice and no rule"
    ]
    # Interest earned is no debt cost.
    assert LedgerSection().choice_interest == {}


# --- the card (Story 7.1) -----------------------------------------------------------------

CARD_INTEREST = system_cause("card_interest")
CARD_BILL = system_cause("card_bill")


def _owing(state: Any, amount: int) -> Any:
    """The state with the card owing `amount`, held by card interest."""
    book = section(state, LedgerSection)
    card = ledger.Balance(amount=amount, parts={CARD_INTEREST: amount})
    return with_section(state, book.model_copy(update={"card": card}))


def test_card_interest_adds_to_the_debt_under_its_cause() -> None:
    state = ledger.charge_interest(
        _owing(_with_money(100), 3200), 60, debt="card", cause=CARD_INTEREST
    )
    book = section(state, LedgerSection)
    assert book.card.amount == 3260
    assert book.current.amount == 100
    entry = book.entries[-1]
    assert (entry.flow_class, entry.part, entry.source, entry.target) == (
        "interest",
        "charged",
        None,
        "card",
    )
    assert entry.shares == {CARD_INTEREST: 60}
    assert cause_link_errors(state) == []
    with pytest.raises(LedgerError):
        ledger.charge_interest(_with_money(100), 5, debt="card", cause=CARD_INTEREST)


def test_a_card_payment_moves_money_from_current_to_the_card() -> None:
    state = ledger.pay(
        _owing(_with_money(500), 3200),
        300,
        cause=CARD_BILL,
        flow_class="internal",
        part="transfer",
        row="card",
    )
    book = section(state, LedgerSection)
    assert (book.current.amount, book.card.amount) == (200, 2900)
    entry = book.entries[-1]
    assert (entry.source, entry.target) == ("current", "card")
    # Never more than the card owes, never more than the accounts hold, and only a transfer.
    with pytest.raises(LedgerError):
        ledger.pay(
            _owing(_with_money(5000), 100),
            200,
            cause=CARD_BILL,
            flow_class="internal",
            part="transfer",
            row="card",
        )
    with pytest.raises(LedgerError):
        ledger.pay(
            _owing(_with_money(100), 3200),
            300,
            cause=CARD_BILL,
            flow_class="internal",
            part="transfer",
            row="card",
        )
    with pytest.raises(LedgerError):
        ledger.pay(
            _owing(_with_money(500), 3200),
            300,
            cause=CARD_BILL,
            flow_class="out",
            part="costs",
            row="card",
        )
