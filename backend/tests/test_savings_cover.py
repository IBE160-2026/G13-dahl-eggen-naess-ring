"""Savings cover on the real kernel (Story 3.4, FR-45, AD-9): every seed scenario's life
replayed purely, and an event option paid from savings. Story 3.5: the examiner users play
library v1, so their lives meet v1's unexpected expenses, one a year (FR-24); the CI users
play test-v1, which has none.

The replay plays each scenario as `python -m app.cli seed` does (`cli._play_seed`), with
no database: the start pins the scenario's seed, library and playthrough id, every
action is validated as a game request and applied on the state stored as JSON (as the
pipeline loads it), and `continue` takes the view's `plan_version`. After every action
the current account is below 0 only when savings are 0, AD-9's totals hold, and each
CI user's targets (and each examiner user's targets and ranges) are met, so a seed
figure that moves fails here before `test_seed` runs against Postgres.
"""

import json
import uuid
from collections.abc import Mapping
from functools import cache
from typing import Any

import pytest
from pydantic import BaseModel, TypeAdapter

from app.cli import seed_library, seed_playthrough_id, target_misses
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.life.seeds import seed_facts
from app.features.money.engine.section import MoneySection
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.content_model import ContentSet
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.kernel import SeedScenario
from app.shared.engine.ledger import LedgerSection, flow_total, system_cause
from app.shared.engine.pipeline import apply
from app.shared.engine.state import GameCore, load_state, new_state, section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set, with_event

KERNEL = build_kernel()
COVER = system_cause("savings_cover")
UNEXPECTED = system_cause("unexpected_expense")
NBSP = "\u00a0"


@cache
def _content() -> ContentSet:
    return load_content(CONTENT_ROOT, KERNEL.effect_table)


def _net(totals: Mapping[str, Mapping[str, int]]) -> int:
    interest = totals.get("interest", {})
    return (
        flow_total(totals, "in")
        - flow_total(totals, "tax")
        - flow_total(totals, "out")
        + interest.get("earned", 0)
        - interest.get("charged", 0)
    )


def _invariant(state: BaseModel) -> None:
    """FR-45's invariant and AD-9's: the current account is below 0 only when savings are
    0; each balance's parts sum to max(amount, 0); every cause links; and the balances are
    the sum of every month's net flow."""
    book = section(state, LedgerSection)
    assert book.current.amount >= 0 or book.savings.amount == 0, (
        f"month {book.month}: current {book.current.amount} with savings {book.savings.amount}"
    )
    balances = (
        book.current,
        book.savings,
        book.bsu,
        book.card,
        book.family_loan,
        book.consumer_loan,
        book.payment_plan,
    )
    for balance in balances:
        assert sum(balance.parts.values()) == max(balance.amount, 0)
    assert cause_link_errors(state) == []
    net = sum(_net(closed.totals) for closed in book.closed)
    if not book.closed or book.closed[-1].month != book.month:
        net += _net(book.totals)
    # Story 7.1: the card is owed, so it counts against the balances (AD-9's identity);
    # Story 7.4: so is the family loan, Story 7.3: the consumer loan, and Story 7.8: the
    # payment plan.
    owed = (
        book.card.amount
        + book.family_loan.amount
        + book.consumer_loan.amount
        + book.payment_plan.amount
    )
    assert book.current.amount + book.savings.amount + book.bsu.amount - owed == net


def _replay(scenario: SeedScenario) -> tuple[BaseModel | None, Any, int]:
    """The scenario's life, as `cli._play_seed` plays it: the last state and view, and how
    many times savings covered a payment. The invariant is checked after every action."""
    state, shown, covers, _ = _replay_with_expenses(scenario)
    return state, shown, covers


def _replay_with_expenses(
    scenario: SeedScenario,
) -> tuple[BaseModel | None, Any, int, frozenset[tuple[int, str, int]]]:
    """`_replay`, and every unexpected expense booked as (month, cause, kroner)."""
    content = _content()
    library = seed_library(scenario, content)
    versions = (library, content.libraries[library].manifest.config)
    adapter: TypeAdapter[Any] = TypeAdapter(KERNEL.game_request_type)
    state: BaseModel | None = None
    shown: Any = view(None, content, KERNEL, nickname=scenario.nickname, start_versions=versions)
    # Each automatic transfer once, by (month, its place in the month's entries).
    covers: set[tuple[int, int]] = set()
    expenses: set[tuple[int, str, int]] = set()
    index = 0
    while True:
        if scenario.rule is not None:
            action = scenario.rule(shown)
        else:
            action = scenario.actions[index] if index < len(scenario.actions) else None
        if action is None:
            return state, shown, len(covers), frozenset(expenses)
        filled = dict(action)
        if "plan_version" in filled:
            filled["plan_version"] = shown.plan_version
        body = adapter.validate_json(
            json.dumps(
                {
                    "request_id": str(uuid.uuid4()),
                    "playthrough_id": str(shown.playthrough_id) if shown.playthrough_id else None,
                    "month": shown.calendar.month if shown.calendar is not None else 1,
                    "action": filled,
                }
            )
        )
        if isinstance(body.action, StartAction):
            state = new_state(
                KERNEL,
                playthrough_id=seed_playthrough_id(scenario.name),
                config_version=versions[1],
                library_version=versions[0],
            )
        assert state is not None
        state = apply(state, body.action, content, scenario.seed, KERNEL)
        # Stored and loaded as the pipeline does, so JSONB's key order can't hide a bug.
        state = load_state(KERNEL, state.model_dump(mode="json"))
        _invariant(state)
        book = section(state, LedgerSection)
        covers |= {(book.month, i) for i, entry in enumerate(book.entries) if entry.cause == COVER}
        expenses |= {
            (book.month, entry.cause, entry.amount)
            for entry in book.entries
            if (entry.flow_class, entry.part) == ("out", "unexpected")
        }
        shown = view(state, content, KERNEL, nickname=scenario.nickname, start_versions=versions)
        index += 1


@pytest.mark.parametrize("scenario", KERNEL.seed_scenarios, ids=lambda s: s.name)
def test_every_seed_scenarios_run_keeps_the_current_account_at_0_while_savings_last(
    scenario: SeedScenario,
) -> None:
    state, shown, _ = _replay(scenario)
    assert target_misses(scenario, seed_facts(state, shown)) == []


def test_the_long_seed_runs_use_savings_cover() -> None:
    """The lives that reach 18 pay bills the current account can't: savings cover them."""
    long_runs = [s for s in KERNEL.seed_scenarios if s.name in ("ci-siste", "siste-maned")]
    assert len(long_runs) == 2
    for scenario in long_runs:
        state, _, covers = _replay(scenario)
        assert state is not None and section(state, GameCore).current_month == 60
        assert covers > 0


def test_a_v1_life_meets_one_unexpected_expense_a_year_in_its_drawn_month() -> None:
    """Story 3.5's AC: the examiner user who plays v1 to month 60 is charged exactly one
    expense in each game year, in the month its plan drew (year 1 never in month 1), under
    `system:unexpected_expense`; the state is stored and loaded after every action, so a
    reload gives the same month and expense."""
    (scenario,) = [s for s in KERNEL.seed_scenarios if s.name == "siste-maned"]
    state, _, _, booked = _replay_with_expenses(scenario)
    assert state is not None
    records = section(state, MoneySection).unexpected
    assert [record.year for record in records] == [0, 1, 2, 3, 4]
    assert section(state, MoneySection).unexpected_years == (0, 1, 2, 3, 4)
    for record in records:
        assert 12 * record.year + 1 <= record.month <= 12 * record.year + 12
        assert record.charged is not None and record.amount > 0
    assert records[0].month != 1
    assert sorted(booked) == [(r.month, UNEXPECTED, r.amount) for r in records]


def test_the_ci_lives_on_test_v1_meet_no_unexpected_expense() -> None:
    """test-v1 has no expenses: the CI users keep the worked examples' figures."""
    for scenario in KERNEL.seed_scenarios:
        if seed_library(scenario, _content()) != "test-v1":
            continue
        state, _, _, booked = _replay_with_expenses(scenario)
        assert booked == frozenset(), scenario.name
        if state is not None:
            assert section(state, MoneySection).unexpected == ()


def test_an_option_is_paid_from_savings_on_the_real_kernel() -> None:
    """The gift saved whole (0 kr on the current account): E-004's repair, 2 500 kr, is
    pickable and paid by an automatic transfer from savings, which Hjem's month summary
    and the result show."""
    content = content_set()
    seed = 7
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = state.model_copy(update={"draws": DrawStore(values={f"1:{pengegave_key()}": 10_000})})
    for start in (
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = apply(state, start, content, seed, KERNEL)
    state = with_event(state, "E-004")
    shown: Any = view(state, content, KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    repair = shown.event.options[0]
    assert (repair.amount, repair.locked, repair.missing_text) == (-2500, False, None)

    state = apply(state, EventChoiceAction(type="event_choice", option=0), content, seed, KERNEL)
    _invariant(state)
    book = section(state, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (0, 7500)
    assert [(e.cause, e.amount) for e in book.entries if e.cause == COVER] == [(COVER, 2500)]
    shown = view(state, content, KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    cover = [row for row in shown.hub.month_summary if row.id == "money.cover"]
    assert [(row.amount, row.amount_text, row.key) for row in cover] == [
        (2500, f"2{NBSP}500{NBSP}kr", "move")
    ]
    outcomes = [outcome.text for outcome in shown.results[-1].outcomes]
    assert f"Spar: 10{NBSP}000{NBSP}kr → 7{NBSP}500{NBSP}kr" in outcomes


def _act(state: BaseModel, shown: Any, action: dict[str, Any], seed: int) -> BaseModel:
    """`action` validated as a game request from `shown`, applied, stored and loaded."""
    adapter: TypeAdapter[Any] = TypeAdapter(KERNEL.game_request_type)
    body = adapter.validate_json(
        json.dumps(
            {
                "request_id": str(uuid.uuid4()),
                "playthrough_id": str(shown.playthrough_id),
                "month": shown.calendar.month,
                "action": action,
            }
        )
    )
    state = apply(state, body.action, _content(), seed, KERNEL)
    state = load_state(KERNEL, state.model_dump(mode="json"))
    _invariant(state)
    return state


def _nesten_18() -> tuple[SeedScenario, BaseModel]:
    """«nesten-18» and its state in month 36."""
    (scenario,) = [s for s in KERNEL.seed_scenarios if s.name == "nesten-18"]
    state, _, _ = _replay(scenario)
    assert state is not None
    return scenario, state


def _look(scenario: SeedScenario, state: BaseModel) -> Any:
    content = _content()
    library = seed_library(scenario, content)
    versions = (library, content.libraries[library].manifest.config)
    return view(state, content, KERNEL, nickname=scenario.nickname, start_versions=versions)


def _onward(scenario: SeedScenario, state: BaseModel) -> BaseModel:
    """The month's event answered with its first open option, then continue."""
    shown = _look(scenario, state)
    if shown.pending == "event":
        free = [o.option for o in shown.event.options if not o.locked]
        state = _act(state, shown, {"type": "event_choice", "option": free[0]}, scenario.seed)
        shown = _look(scenario, state)
    action = {"type": "continue", "plan_version": shown.plan_version}
    return _act(state, shown, action, scenario.seed)


def _card_offers(shown: Any) -> list[Any]:
    return [r for r in shown.phone.rows if r.option and r.option.option == "credit_card"]


def test_nesten_18_takes_the_card_at_18_and_pays_its_bills() -> None:
    """Story 7.1 (NFR-6): «nesten-18» stops in month 36 with a steady wage and no card. One
    continue opens month 37, where the bank offers the card unlocked (v1's item, «Ta
    kortet»); the card is taken paying the minimum, an extra payment can't be made with
    nothing owed, and the next months' debt steps run with the totals holding. M-070, the
    card's offer in month 39, is blocked once the card is held."""
    scenario, state = _nesten_18()
    shown = _look(scenario, state)
    assert shown.calendar.month == 36
    assert shown.credit.offer is None and shown.credit.card is None
    state = _onward(scenario, state)
    shown = _look(scenario, state)
    assert shown.calendar.month == 37
    offer = shown.credit.offer
    assert offer is not None and offer.locked_reason is None
    assert offer.action_label == "Ta kortet"
    assert offer.cost_text == f"51 måneder, 15{NBSP}508{NBSP}kr i alt, 5{NBSP}508{NBSP}kr i renter"
    action = {"type": "take_card", "payment": {"mode": "minimum"}}
    state = _act(state, shown, action, scenario.seed)
    card = _look(scenario, state).credit.card
    assert card is not None and card.balance == 0
    assert card.extra.locked_reason == "Du skylder ingenting på kortet."
    for _ in range(3):
        state = _onward(scenario, state)
    shown = _look(scenario, state)
    assert shown.calendar.month == 40
    assert _card_offers(shown) == []
    # Nothing was bought on the card (card use is Story 7.2), so no bill was due.
    assert section(state, LedgerSection).card.amount == 0


def test_without_a_card_m070_brings_the_offer_in_month_39() -> None:
    """Story 7.1's AC: in month 39 the bank's M-070 arrives with the card as its open
    option, and the thread's answer (the `credit` offer) is there unlocked."""
    scenario, state = _nesten_18()
    for _ in range(3):
        state = _onward(scenario, state)
    shown = _look(scenario, state)
    assert shown.calendar.month == 39
    (row,) = _card_offers(shown)
    assert (row.kind, row.month) == ("offer", 39)
    assert shown.credit.offer is not None and shown.credit.offer.locked_reason is None
