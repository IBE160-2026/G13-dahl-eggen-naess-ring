"""A choice in a regular event (FR-13, FR-45, FR-36; Story 2.5): the view, the choice, the
effects and the result, row by row of the spec's I/O matrix.

The month's event is prepared with `with_event`, as Story 2.6's selection step will store
it. The fixtures' events: E-004 costs 2 500 (or nothing), E-001 starts 139 kr a month,
E-006's first option pays 750, starts 100 kr a month and sets a flag, and E-007's first
option receives 750 and clears it. The gift is pre-drawn, so the current account after
it is known: a gift of 30 000 spent on the gaming PC leaves 11 505.
"""

import json
import uuid
from typing import Any

import pytest

from app.features.life import contrib
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.effects import MoneyParams, money_possible
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.life.engine.section import LifeSection, RecurringCost
from app.shared.engine.actions import StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.results import ResultsSection
from app.shared.engine.selection import SelectionSection, StoredItem
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import REGULAR_EVENTS, content_set, with_event

SEED = 12345
SAVE_ALL, PC = 0, 6


@pytest.fixture
def kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("life")
    contrib.contribute(builder)
    return builder.build()


def _past_gift(kernel: Kernel, gift: int = 30000, option: int = PC) -> Any:
    """Started, a look picked and the gift chosen: 11 505 on the current account."""
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": gift}))
    content = content_set()
    for action in (
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        AvatarChoiceAction(type="avatar_choice", look="look-2"),
        GiftChoiceAction(type="gift_choice", option=option),
    ):
        state = apply(state, action, content, SEED, kernel)
    return state


def _choose(kernel: Kernel, state: Any, option: int) -> Any:
    action = EventChoiceAction(type="event_choice", option=option)
    return apply(state, action, content_set(), SEED, kernel)


def _view(kernel: Kernel, state: Any) -> Any:
    return view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))


def _plain(value: Any) -> Any:
    """`value` with format_kroner's no-break spaces as plain spaces, for readable tests."""
    return json.loads(json.dumps(value, ensure_ascii=False).replace(" ", " "))


def _refused(kernel: Kernel, state: Any, option: int) -> str:
    with pytest.raises(ActionRefused) as refused:
        _choose(kernel, state, option)
    return refused.value.code


# --- the event is shown -------------------------------------------------------------------------


def test_the_event_screen_shows_the_event_facts_and_options(kernel: Kernel) -> None:
    state = with_event(_past_gift(kernel), "E-004")
    result = _view(kernel, state)
    assert result.pending == "event"
    assert _plain(result.event.model_dump()) == {
        "event_id": "E-004",
        "title": "Skjermen sprakk",
        "heading": "Hva nå?",
        "text": "Noe skjer.",
        "scene": {"alt": "Speil i skygge: Ola", "marker": "Ola"},
        "facts": [
            {"key": "current", "label": "Bruk", "amount": 11505, "text": "11 505 kr"},
            {"key": "savings", "label": "Spar", "amount": 0, "text": "0 kr"},
            {"key": "debt", "label": "Gjeld", "amount": 0, "text": "0 kr"},
            {"key": "fixed", "label": "Faste", "amount": 0, "text": "0 kr i mnd."},
        ],
        "options": [
            {
                "option": 0,
                "text": "Reparere",
                "amount": -2500,
                "amount_text": "−2 500 kr",
                "locked": False,
                "missing_text": None,
                "action": None,
            },
            {
                "option": 1,
                "text": "Leve med det",
                "amount": 0,
                "amount_text": "0 kr",
                "locked": False,
                "missing_text": None,
                "action": None,
            },
        ],
    }


def test_the_view_holds_no_wellbeing_effect_of_an_option_before_the_pick(kernel: Kernel) -> None:
    past_gift = _past_gift(kernel)
    tile = _view(kernel, past_gift).wellbeing
    for event_id in REGULAR_EVENTS:
        shown = _view(kernel, with_event(past_gift, event_id))
        dumped = shown.model_dump_json()
        assert '"event_id"' in dumped
        for hidden in ("draws", "card_payable", "binding"):
            assert hidden not in dumped, (event_id, hidden)
        # The event part's options carry no stress or social field (FR-13, AD-13) ...
        event = shown.event.model_dump_json()
        assert "stress" not in event and "social" not in event, event_id
        # ... and the wellbeing tile is the same as before the event: no option is in it.
        assert shown.wellbeing == tile, event_id
        # No other part names stress or social life: only the tile and the results do.
        rest = shown.model_dump_json(exclude={"wellbeing", "results"})
        assert "stress" not in rest and "social" not in rest, event_id


def test_a_monthly_cost_and_money_received_show_their_amounts(kernel: Kernel) -> None:
    premium = _view(kernel, with_event(_past_gift(kernel), "E-001")).event.options[0]
    assert (premium.amount, _plain(premium.amount_text)) == (-139, "−139 kr i mnd.")
    lend = _view(kernel, with_event(_past_gift(kernel), "E-006")).event.options[0]
    assert (lend.amount, _plain(lend.amount_text)) == (-750, "−750 kr, −100 kr i mnd.")
    repaid = _view(kernel, with_event(_past_gift(kernel), "E-007")).event.options[0]
    assert (repaid.amount, _plain(repaid.amount_text)) == (750, "750 kr")


def _accounts(state: Any, current: int, savings: int) -> Any:
    """`state` with the current account and savings set by hand, the money all the gift's
    (choice 1): a negative balance has no parts (Story 3.3)."""
    book = section(state, LedgerSection)
    balances = {
        name: Balance(amount=amount, parts={"choice:1": amount} if amount > 0 else {})
        for name, amount in (("current", current), ("savings", savings))
    }
    return with_section(state, book.model_copy(update=balances))


@pytest.mark.parametrize(
    ("current", "savings", "missing"),
    [
        # Neither account has it: the 2 500 is missing in full.
        (0, 0, "Mangler 2 500 kr"),
        # Savings count (FR-45, Story 3.4): 1 000 of the 2 500 is there.
        (0, 1000, "Mangler 1 500 kr"),
        (1000, 500, "Mangler 1 000 kr"),
        # A negative current account counts as nothing, never less (#123).
        (-300, 0, "Mangler 2 500 kr"),
        (-300, 1000, "Mangler 1 800 kr"),
    ],
)
def test_an_option_the_current_account_and_savings_cant_cover_is_locked_with_the_missing_amount(
    kernel: Kernel, current: int, savings: int, missing: str
) -> None:
    state = _accounts(with_event(_past_gift(kernel), "E-004"), current, savings)
    repair, live_with_it = _view(kernel, state).event.options
    assert (repair.locked, _plain(repair.missing_text)) == (True, missing)
    assert (live_with_it.locked, live_with_it.missing_text) == (False, None)


def test_the_gaming_pc_from_20_000_leaves_1_505_and_the_repair_lacks_995(kernel: Kernel) -> None:
    state = with_event(_past_gift(kernel, 20000, PC), "E-004")
    book = section(state, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (1505, 0)
    repair = _view(kernel, state).event.options[0]
    assert (repair.locked, _plain(repair.missing_text)) == (True, "Mangler 995 kr")


def test_an_option_savings_can_cover_is_pickable_and_paid_from_savings(kernel: Kernel) -> None:
    # Save it all: 0 on the current account and 10 000 in savings.
    state = with_event(_past_gift(kernel, 10000, SAVE_ALL), "E-004")
    book = section(state, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (0, 10000)
    repair = _view(kernel, state).event.options[0]
    assert (repair.locked, repair.missing_text) == (False, None)

    state = _choose(kernel, state, 0)
    book = section(state, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (0, 7500)
    cover, payment = book.entries[-2:]
    assert (cover.cause, cover.flow_class, cover.source, cover.target, cover.amount) == (
        "system:savings_cover",
        "internal",
        "savings",
        "current",
        2500,
    )
    assert (payment.cause, payment.amount) == ("choice:2", 2500)
    # The cover is internal: the choice's money total is the payment alone.
    assert book.choice_money["choice:2"] == -2500
    entry = section(state, ResultsSection).entries[-1]
    assert (entry.current_before, entry.current_after) == (0, 0)
    assert (entry.savings_before, entry.savings_after) == (10000, 7500)
    assert cause_link_errors(state) == []


def test_the_event_part_is_null_unless_the_event_is_pending(kernel: Kernel) -> None:
    state = _past_gift(kernel)
    assert (_view(kernel, state).pending, _view(kernel, state).event) == ("none", None)
    chosen = _choose(kernel, with_event(state, "E-004"), 1)
    assert (_view(kernel, chosen).pending, _view(kernel, chosen).event) == ("none", None)


# --- the choice -----------------------------------------------------------------------------------


def test_choosing_pays_under_the_choice_and_records_the_wellbeing(kernel: Kernel) -> None:
    state = _choose(kernel, with_event(_past_gift(kernel), "E-004"), 0)
    book = section(state, LedgerSection)
    assert book.current.amount == 11505 - 2500
    # The gift was choice 1; this is choice 2.
    assert book.choice_money["choice:2"] == -2500
    assert book.totals["out"]["purchases"] == 18495 + 2500
    record = section(state, ChoicesSection).records[-1]
    assert (record.seq, record.event_id, record.event_version, record.option) == (2, "E-004", 1, 0)
    assert (record.stress, record.social) == (-3, 0)
    entry = section(state, ResultsSection).entries[-1]
    assert (entry.id, entry.choice, entry.event_id, entry.option) == ("1-2", 2, "E-004", 0)
    assert (entry.current_before, entry.current_after) == (11505, 9005)
    assert [line.model_dump() for line in entry.lines] == [
        {"kind": "spent", "amount": -2500, "cause": "choice:2", "effect": 0}
    ]
    assert _view(kernel, state).pending == "none"


def test_several_effects_apply_in_content_order_under_one_choice(kernel: Kernel) -> None:
    state = _choose(kernel, with_event(_past_gift(kernel), "E-006"), 0)
    life = section(state, LifeSection)
    assert life.costs == [
        RecurringCost(
            amount=100, card_payable=False, binding_months=3, cause="choice:2", from_month=2
        )
    ]
    assert life.flags == ["lent_money"]
    assert merged_facts(state, kernel)["fixed_costs"] == 100
    entry = section(state, ResultsSection).entries[-1]
    assert [(line.kind, line.amount, line.cause, line.effect) for line in entry.lines] == [
        ("spent", -750, "choice:2", 0),
        ("monthly_cost", -100, "choice:2", 1),
        ("flag_set", 0, "choice:2", 2),
    ]
    # The monthly cost isn't paid at the pick (Story 3.3 charges it).
    assert section(state, LedgerSection).current.amount == 11505 - 750


def test_money_received_and_a_cleared_flag(kernel: Kernel) -> None:
    lent = _choose(kernel, with_event(_past_gift(kernel), "E-006"), 0)
    # The next month's event, as Story 2.6 will store it; the month is moved by hand.
    core = section(lent, GameCore)
    lent = with_section(lent, core.model_copy(update={"current_month": 2}))
    state = _choose(kernel, with_event(lent, "E-007"), 0)
    assert section(state, LifeSection).flags == []
    assert section(state, LedgerSection).current.amount == 11505
    book = section(state, LedgerSection)
    assert book.choice_money["choice:3"] == 750
    assert book.totals["in"]["other"] == 30000 + 750
    entry = section(state, ResultsSection).entries[-1]
    assert [(line.kind, line.amount) for line in entry.lines] == [
        ("received", 750),
        ("flag_clear", 0),
    ]


def test_the_result_renders_chips_balances_fixed_costs_and_flag_texts(kernel: Kernel) -> None:
    state = _choose(kernel, with_event(_past_gift(kernel), "E-006"), 0)
    entry = _view(kernel, state).results[-1]
    assert _plain(entry.model_dump()) == {
        "id": "1-2",
        "heading": "Du valgte: Låne bort.",
        "scene": {"alt": "Smil: Låne bort", "marker": "Låne bort"},
        "chips": [
            {"kind": "spent", "amount": -750, "text": "−750 kr brukt"},
            # The option's wellbeing effect, one chip per non-zero part (Story 2.7).
            {"kind": "stress", "amount": 2, "text": "Stress +2"},
            {"kind": "social", "amount": 5, "text": "Sosialt +5"},
        ],
        "outcomes": [
            {"direction": "down", "text": "Bruk: 11 505 kr → 10 755 kr"},
            {"direction": "down", "text": "Faste: −100 kr i mnd."},
            {"direction": "same", "text": "Jonas skylder deg penger."},
        ],
    }


def test_a_received_chip(kernel: Kernel) -> None:
    lent = _choose(kernel, with_event(_past_gift(kernel), "E-006"), 0)
    core = section(lent, GameCore)
    lent = with_section(lent, core.model_copy(update={"current_month": 2}))
    entry = _view(kernel, _choose(kernel, with_event(lent, "E-007"), 0)).results[-1]
    assert _plain([chip.model_dump() for chip in entry.chips]) == [
        {"kind": "received", "amount": 750, "text": "750 kr inn"},
        {"kind": "stress", "amount": -3, "text": "Stress −3"},
        {"kind": "social", "amount": 1, "text": "Sosialt +1"},
    ]
    assert _plain([o.text for o in entry.outcomes]) == [
        "Bruk: 10 755 kr → 11 505 kr",
        "Jonas har betalt tilbake.",
    ]


def test_a_free_option_has_no_lines(kernel: Kernel) -> None:
    # The room's «Rommet er som før.» is the `belongings` slice's (Story 8.1).
    state = _choose(kernel, with_event(_past_gift(kernel), "E-004"), 1)
    entry = _view(kernel, state).results[-1]
    assert entry.outcomes == []
    assert section(state, ChoicesSection).records[-1].stress == 4
    # No money chip; its wellbeing effect (stress +4, social −1) shows as chips (Story 2.7).
    assert [(c.kind, c.text) for c in entry.chips] == [
        ("stress", "Stress +4"),
        ("social", "Sosialt \u22121"),
    ]


def test_a_choice_with_no_wellbeing_effect_gets_no_wellbeing_chip(kernel: Kernel) -> None:
    state = _choose(kernel, with_event(_past_gift(kernel), "E-004"), 1)
    choices = section(state, ChoicesSection)
    record = choices.records[-1].model_copy(update={"stress": 0, "social": 0})
    state = with_section(
        state, choices.model_copy(update={"records": [*choices.records[:-1], record]})
    )
    # A part of 0 gets no chip, and both 0 gives none (Story 2.7).
    assert _view(kernel, state).results[-1].chips == []


# --- refusals ---------------------------------------------------------------------------------


@pytest.mark.parametrize(("current", "savings"), [(0, 1000), (-300, 0), (-300, 2700)])
def test_an_option_the_accounts_cant_cover_is_refused_and_nothing_changes(
    kernel: Kernel, current: int, savings: int
) -> None:
    state = _accounts(with_event(_past_gift(kernel), "E-004"), current, savings)
    assert _refused(kernel, state, 0) == "invalid_option"
    # The refusal is raised before the first write: the free option still works after.
    assert _choose(kernel, state, 1) != state


def test_a_second_choice_is_already_chosen(kernel: Kernel) -> None:
    state = _choose(kernel, with_event(_past_gift(kernel), "E-004"), 1)
    assert _refused(kernel, state, 0) == "already_chosen"
    assert _refused(kernel, state, 1) == "already_chosen"


def test_no_event_this_month_is_already_chosen(kernel: Kernel) -> None:
    assert _refused(kernel, _past_gift(kernel), 0) == "already_chosen"


def test_an_event_stored_for_another_month_is_not_open(kernel: Kernel) -> None:
    state = with_section(
        _past_gift(kernel), SelectionSection(month=2, event=StoredItem(id="E-004", version=1))
    )
    assert _view(kernel, state).pending == "none"
    assert _refused(kernel, state, 0) == "already_chosen"


def test_an_event_choice_during_setup_is_the_wrong_step(kernel: Kernel) -> None:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    state = apply(state, start, content_set(), SEED, kernel)
    # Even with an event stored, the look and the gift come first.
    assert _refused(kernel, with_event(state, "E-004"), 1) == "wrong_step"
    look = AvatarChoiceAction(type="avatar_choice", look="look-1")
    state = apply(state, look, content_set(), SEED, kernel)
    assert _refused(kernel, with_event(state, "E-004"), 1) == "wrong_step"


@pytest.mark.parametrize("option", [2, 9, -1])
def test_an_index_outside_the_options_is_invalid(kernel: Kernel, option: int) -> None:
    assert _refused(kernel, with_event(_past_gift(kernel), "E-004"), option) == "invalid_option"


# --- cause links (F10, FR-36) -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("event_id", "option"),
    [
        (event_id, index)
        for event_id, raw in REGULAR_EVENTS.items()
        for index in range(len(raw["options"]))
    ],
)
def test_every_result_line_and_ledger_part_links_to_a_choice_or_a_rule(
    kernel: Kernel, event_id: str, option: int
) -> None:
    """Runs every option of every fixture event; later stories' effects run through it
    by adding events to the fixtures."""
    state = _choose(kernel, with_event(_past_gift(kernel), event_id), option)
    assert cause_link_errors(state) == []
    seqs = {record.seq for record in section(state, ChoicesSection).records}
    for entry in section(state, ResultsSection).entries:
        assert entry.choice in seqs
        assert all(line.cause == f"choice:{entry.choice}" for line in entry.lines)


def test_the_cause_link_check_finds_a_cause_that_points_nowhere(kernel: Kernel) -> None:
    state = _choose(kernel, with_event(_past_gift(kernel), "E-004"), 0)
    book = section(state, LedgerSection)
    parts = {**book.current.parts, "choice:99": 0, "system:magic": 0}
    broken = with_section(
        state, book.model_copy(update={"current": book.current.model_copy(update={"parts": parts})})
    )
    assert cause_link_errors(broken) == [
        "ledger.current.parts: 'choice:99' points to no choice and no rule",
        "ledger.current.parts: 'system:magic' points to no choice and no rule",
    ]


def test_the_fixed_cost_fact_shows_a_stored_monthly_cost(kernel: Kernel) -> None:
    lent = _choose(kernel, with_event(_past_gift(kernel), "E-006"), 0)
    core = section(lent, GameCore)
    lent = with_section(lent, core.model_copy(update={"current_month": 2}))
    event = _view(kernel, with_event(lent, "E-007")).event
    assert event is not None
    fixed = event.facts[3]
    assert (fixed.key, fixed.amount, fixed.text) == ("fixed", -100, "−100\u00a0kr i mnd.")


def test_money_in_is_possible_on_a_negative_current_account(kernel: Kernel) -> None:
    # No rule overdraws the account yet (the card comes in Epic 7); set it by hand.
    state = _past_gift(kernel)
    book = section(state, LedgerSection)
    state = with_section(state, book.model_copy(update={"current": Balance(amount=-200, parts={})}))
    assert money_possible(state, MoneyParams(amount=750), None)
    assert not money_possible(state, MoneyParams(amount=-1), None)


@pytest.mark.parametrize(
    ("current", "savings", "cost", "possible"),
    [
        (0, 9569, 2500, True),
        (0, 1000, 2500, False),
        (-300, 0, 100, False),
        (-300, 400, 100, True),
        (-300, 399, 100, False),
    ],
)
def test_a_cost_is_possible_when_the_current_account_and_savings_cover_it(
    kernel: Kernel, current: int, savings: int, cost: int, possible: bool
) -> None:
    state = _accounts(_past_gift(kernel), current, savings)
    assert money_possible(state, MoneyParams(amount=-cost), None) is possible
