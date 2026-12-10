"""Costs and spending on the real kernel (Story 3.3): worked example 15 from month 1 to
37, a cost an option started and stopped from the bank, and AD-9's totals invariant with
negative balances. Story 3.4: savings cover the bills, and after every step the current
account is below 0 only when savings are 0.

`life` stores the cost and `money` charges it through the fact `everyday_costs`; a
slice's own tests can't import another slice, so these run here on the full kernel and
the engine fixtures' content. No slice provides `wage_after_tax` until Epic 6, so
nothing is spent here.
"""

import uuid
from collections.abc import Mapping
from typing import Any

import pytest

from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.costs import StopCostAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.life.engine.section import LifeSection
from app.registry import build_kernel
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.ledger import LedgerSection, flow_total, system_cause
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set, with_event

SEED = 424242
KERNEL = build_kernel()
NBSP = " "
MINUS = "−"
AT_18 = 37
COVER = system_cause("savings_cover")


def _apply(state: Any, action: Any) -> Any:
    return apply(state, action, content_set(), SEED, KERNEL)


def _view(state: Any) -> Any:
    return view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _saved_gift(gift: int = 10_000) -> Any:
    """Past the setup with the whole gift on savings and 0 kr on the current account."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = state.model_copy(update={"draws": DrawStore(values={f"1:{pengegave_key()}": gift})})
    state = _apply(state, StartAction(type="start", life_goal="save_big", library_version="v1"))
    state = _apply(state, AvatarChoiceAction(type="avatar_choice", look="look-1"))
    return _apply(state, GiftChoiceAction(type="gift_choice", option=0))


def _net(totals: Mapping[str, Mapping[str, int]]) -> int:
    """A month's totals as money in minus money out: in − tax − out + interest earned −
    interest charged. `internal` moves stay between the player's own accounts."""
    interest = totals.get("interest", {})
    return (
        flow_total(totals, "in")
        - flow_total(totals, "tax")
        - flow_total(totals, "out")
        + interest.get("earned", 0)
        - interest.get("charged", 0)
    )


def _invariant(state: Any) -> None:
    """AD-9 with negative balances: each balance's parts sum to max(amount, 0), every
    cause links, and the totals hold. Every balance starts at 0, so current + savings +
    BSU is the sum of every month's net flow: the closed months' totals plus the open
    month's running ones (once the open month is closed, its totals are in `closed`)."""
    book = section(state, LedgerSection)
    for balance in (book.current, book.savings, book.bsu):
        assert sum(balance.parts.values()) == max(balance.amount, 0)
    assert cause_link_errors(state) == []
    net = sum(_net(closed.totals) for closed in book.closed)
    if not book.closed or book.closed[-1].month != book.month:
        net += _net(book.totals)
    assert book.current.amount + book.savings.amount + book.bsu.amount == net
    # FR-45 (Story 3.4): savings cover what the current account can't.
    assert book.current.amount >= 0 or book.savings.amount == 0


def _step(state: Any) -> Any:
    """One move of the run: the month's event answered with a free option, else continue."""
    shown = _view(state)
    if shown.pending == "event":
        free = [o.option for o in shown.event.options if o.amount == 0 and not o.locked]
        return _apply(state, EventChoiceAction(type="event_choice", option=free[0]))
    plan = section(state, GameCore).plan_version
    return _apply(state, ContinueAction(type="continue", plan_version=plan))


def _play_to(state: Any, month: int) -> Any:
    while section(state, GameCore).current_month < month:
        state = _step(state)
        _invariant(state)
    return state


def _costs(state: Any) -> list[tuple[str, int]]:
    return [
        (entry.cause, entry.amount)
        for entry in section(state, LedgerSection).entries
        if (entry.flow_class, entry.part) == ("out", "costs")
    ]


def test_worked_example_15_runs_from_month_1_to_37() -> None:
    """No job, 10 000 kr in savings, 0 kr on the current account: nothing is charged and
    nothing spent before 18; month 37 charges the mobile and the ticket, savings cover
    them (Story 3.4), and the month summary says so."""
    state = _saved_gift()
    while section(state, GameCore).current_month < AT_18:
        before = section(state, LedgerSection).savings.amount
        state = _step(state)
        _invariant(state)
        if section(state, GameCore).current_month < AT_18:
            book = section(state, LedgerSection)
            assert _costs(state) == []
            assert not any(entry.part == "spending" for entry in book.entries)
            assert book.current.amount >= 0
    book = section(state, LedgerSection)
    assert _costs(state) == [(system_cause("mobile"), 299), (system_cause("transport"), 238)]
    # Savings cover both bills: the current account stays at 0, savings lose 537 (and
    # earned the month's interest).
    earned = book.totals.get("interest", {}).get("earned", 0)
    assert book.current.amount == 0 and book.current.parts == {}
    assert book.savings.amount == before + earned - 537
    assert book.savings.amount > 10_000
    # The bank's order: each bill right after the automatic transfer that covers it.
    assert [
        (entry.cause, entry.amount)
        for entry in book.entries
        if entry.flow_class in ("internal", "out")
    ] == [
        (COVER, 299),
        (system_cause("mobile"), 299),
        (COVER, 238),
        (system_cause("transport"), 238),
    ]
    hub = _view(state).hub
    assert [(r.id, r.amount_text, r.meta, r.key) for r in hub.month_summary] == [
        ("money.costs", f"{MINUS}537{NBSP}kr", "Post cost_mobile, Post cost_transport", "out"),
        ("money.cover", f"537{NBSP}kr", "Brukskontoen hadde ikke nok.", "move"),
        ("money.bills", None, None, "out"),
    ]
    bank = [(e.kind, e.amount) for e in _view(state).bank.entries if e.key in ("out", "move")]
    assert bank == [
        ("cost_transport", -238),
        ("savings_cover", 238),
        ("cost_mobile", -299),
        ("savings_cover", 299),
    ]


def test_an_option_cost_is_charged_from_next_month_and_stops_from_the_bank() -> None:
    state = _play_to(_saved_gift(), 5)
    state = with_event(state, "E-001")
    state = _apply(state, EventChoiceAction(type="event_choice", option=0))
    _invariant(state)
    # Not running before its first charge: not in the bank, and a stop is refused.
    assert _view(state).bank.everyday_costs == []
    (stored,) = section(state, LifeSection).costs
    with pytest.raises(ActionRefused) as refused:
        _apply(state, StopCostAction(type="stop_cost", cost=stored.cause))
    assert refused.value.code == "cost_not_running"
    assert _costs(state) == []
    state = _apply(state, ContinueAction(type="continue", plan_version=0))
    _invariant(state)
    assert section(state, GameCore).current_month == 6
    (cost,) = _view(state).bank.everyday_costs
    assert (cost.title, cost.amount, cost.stop_locked_reason) == ("Hendelse E-001", 139, None)
    assert _costs(state) == [(cost.id, 139)]
    book = section(state, LedgerSection)
    assert book.choice_money[cost.id] == -139
    # The current account is 0 after the gift was saved: savings cover the cost.
    assert book.current.amount == 0
    assert [(e.cause, e.amount) for e in book.entries if e.cause == COVER] == [(COVER, 139)]
    summary = _view(state).hub.month_summary
    assert [(r.id, r.meta) for r in summary] == [
        ("money.costs", "Hendelse E-001"),
        ("money.cover", "Brukskontoen hadde ikke nok."),
    ]
    # Stopped in month 6: month 6's charge stays, month 7 charges nothing.
    state = _apply(state, StopCostAction(type="stop_cost", cost=cost.id))
    assert _view(state).bank.everyday_costs == []
    state = _play_to(state, 7)
    assert _costs(state) == []
    _invariant(state)
