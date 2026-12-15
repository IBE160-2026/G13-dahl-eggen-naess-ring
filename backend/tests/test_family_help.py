"""Family help on the real kernel (Story 7.4, FR-27, rule 4, rule 12, NFR-7): `life` refuses
the family option in `event_choice` and names `ask_family` for it in the event view; any
answer keeps the month from closing until another option is chosen, and money from family
pays for that option (#418), from the accounts before the card when card use is on (#541);
a postponed family-loan instalment raises stress by 5 through rule 12's row; and v1's
library offers asking family in an event that has another free option.

A slice's own tests can't import another slice, so these run here on the full kernel and
the engine fixtures' content with the family event (E-090: a cost, a free option, and
asking family for 2 500 kr over 6 months).
"""

import uuid
from types import SimpleNamespace
from typing import Any

import pytest

from app.features.credit.engine.family import AskFamilyAction
from app.features.credit.engine.section import Card, CardPayment, CreditSection, FamilyLoan
from app.features.credit.seeds import keeps_a_job
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.effects import MoneyParams, apply_money, for_event
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.life.seeds import first_free_option
from app.registry import build_kernel
from app.shared.content.loader import collect_content, load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.content_model import Event
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import (
    Draws,
    DrawStore,
    family_help_key,
    pengegave_key,
    store_key,
)
from app.shared.engine.facts import merged_facts
from app.shared.engine.ledger import Balance, LedgerSection, choice_cause
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import open_event
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.engine.wellbeing import WellbeingSection
from app.shared.tests.engine_fixtures import (
    FAMILY_EVENT_ID,
    family_content_set,
    money,
    with_event,
)
from tests.content_fixtures import FAMILY_HELP_KIND, Tree, family_event, option

SEED = 424242
KERNEL = build_kernel()
FAMILY_OPTION = 2
# Forced outcomes with the fixtures' odds (25/15/10/25/25); a gift is half (0.5) of 2 500.
LEND_ALL, LEND_PART, GIFT, NO = 0, 25, 40, 90
REPAIR, FREE = 0, 1


def _apply(state: Any, action: Any) -> Any:
    return apply(state, action, family_content_set(), SEED, KERNEL)


def _view(state: Any) -> Any:
    return view(state, family_content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _refused(state: Any, action: Any) -> str:
    with pytest.raises(ActionRefused) as refused:
        _apply(state, action)
    return refused.value.code


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return _apply(state, action)


def _past_gift(month: int = 2) -> Any:
    """Past the setup in `month` (a quiet month), the gift saved, no event open."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = state.model_copy(update={"draws": DrawStore(values={f"1:{pengegave_key()}": 10000})})
    state = _apply(state, StartAction(type="start", life_goal="save_big", library_version="v1"))
    state = _apply(state, AvatarChoiceAction(type="avatar_choice", look="look-1"))
    state = _apply(state, GiftChoiceAction(type="gift_choice", option=0))
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(state, book.model_copy(update={"month": month, "entries": []}))


def _family_event(roll: int, month: int = 2) -> Any:
    state = with_event(_past_gift(month), FAMILY_EVENT_ID)
    store = section(state, DrawStore)
    where = store_key(month, family_help_key(FAMILY_EVENT_ID))
    return with_section(state, DrawStore(values={**store.values, where: roll}))


def _ask() -> AskFamilyAction:
    return AskFamilyAction(type="ask_family", option=FAMILY_OPTION)


def test_the_event_view_names_ask_family_and_event_choice_refuses_it() -> None:
    state = _family_event(NO)
    shown = _view(state)
    assert shown.event is not None
    assert [o.action for o in shown.event.options] == [None, None, "ask_family"]
    # Asking costs nothing and is never locked.
    assert (shown.event.options[2].amount_text, shown.event.options[2].locked) == (
        "0\u00a0kr",
        False,
    )
    choice = EventChoiceAction(type="event_choice", option=FAMILY_OPTION)
    assert _refused(state, choice) == "invalid_option"


def test_no_from_family_keeps_the_month_open_for_another_option() -> None:
    state = _apply(_family_event(NO), _ask())
    assert open_event(state) is not None
    shown = _view(state)
    assert shown.pending == "event"
    assert shown.credit.family.answers[0].option == FAMILY_OPTION
    # The month can't close until the event's real choice is made.
    assert _refused(state, ContinueAction(type="continue", plan_version=0)) == "cannot_continue"
    chosen = _apply(state, EventChoiceAction(type="event_choice", option=1))
    assert open_event(chosen) is None
    after = _continue(chosen)
    assert section(after, GameCore).current_month == 3


def test_a_loan_keeps_the_event_open_and_pays_for_the_option_chosen_next() -> None:
    # #418 (the group's option (b), 2026-12-13): mum's money lands at once, the event stays
    # open, and the repair it pays for is the month's choice, whose result names the money.
    state = _family_event(LEND_ALL)
    book = section(state, LedgerSection)
    current = Balance(amount=1000, parts={"system:wage": 1000})
    state = with_section(state, book.model_copy(update={"current": current, "savings": Balance()}))
    # With 1 000 kr the 2 500 kr repair is locked; mum's loan unlocks it.
    assert _view(state).event.options[0].locked
    asked = _apply(state, _ask())
    assert open_event(asked) is not None
    shown = _view(asked)
    assert shown.pending == "event"
    assert not shown.event.options[0].locked
    assert shown.credit.family.answers[0].text.startswith("Kort family.lend_all")
    assert _refused(asked, ContinueAction(type="continue", plan_version=0)) == "cannot_continue"
    repaired = _apply(asked, EventChoiceAction(type="event_choice", option=0))
    assert open_event(repaired) is None
    assert section(repaired, LedgerSection).current.amount == 1000
    # The result screen of the repair, with family's line for the money.
    lines = _view(repaired).credit.family.results[0].outcomes
    assert lines[0].text.startswith("Kort family.lend_all")
    after = _continue(repaired)
    book = section(after, LedgerSection)
    assert book.family_loan.amount == 2500 - 417
    assert cause_link_errors(after) == []


# --- #541: family's money pays the repair before the card -----------------------------------


def _money(state: Any, current: int, *, owed: int = 0) -> Any:
    """`current` kroner on the current account, no savings, and `owed` on the card."""
    book = section(state, LedgerSection)
    parts = {"system:wage": current} if current else {}
    card = Balance(amount=owed, parts={"system:card_interest": owed} if owed else {})
    return with_section(
        state,
        book.model_copy(
            update={
                "current": Balance(amount=current, parts=parts),
                "savings": Balance(),
                "card": card,
            }
        ),
    )


def _card(state: Any, *, use_on: bool = True) -> Any:
    """A card with a 10 000 kr limit, its use on or off."""
    month = section(state, GameCore).current_month
    card = Card(
        taken_month=month,
        limit=10000,
        payment=CardPayment(mode="full"),
        choice_seq=1,
        use_on=use_on,
    )
    credit = section(state, CreditSection)
    return with_section(state, credit.model_copy(update={"card": card}))


def _choose(state: Any, option: int) -> Any:
    return _apply(state, EventChoiceAction(type="event_choice", option=option))


def _repair_entries(state: Any) -> list[tuple[str | None, int]]:
    """The repair's purchase entries, (source, kroner): `current` or `card`."""
    book = section(state, LedgerSection)
    cause = choice_cause(
        max(int(c.split(":")[1]) for c in book.choice_money if c.startswith("choice:"))
    )
    return [
        (e.source, e.amount) for e in book.entries if e.cause == cause and e.part == "purchases"
    ]


def _family_money(state: Any) -> object:
    return merged_facts(state, KERNEL)["family_money_for_event"]


def test_card_use_on_family_money_pays_the_repair_and_the_card_owes_nothing() -> None:
    state = _card(_money(_family_event(LEND_ALL), 1000))
    asked = _apply(state, _ask())
    assert section(asked, LedgerSection).current.amount == 3500
    assert _family_money(asked) == 2500
    repaired = _choose(asked, REPAIR)
    book = section(repaired, LedgerSection)
    # The 2 500 kr repair came from the current account: the card isn't charged for it.
    assert (book.current.amount, book.card.amount) == (1000, 0)
    assert _repair_entries(repaired) == [("current", 2500)]
    assert book.family_loan.amount == 2500
    assert _family_money(repaired) == 0
    assert cause_link_errors(repaired) == []


def test_family_money_below_the_cost_pays_its_part_and_the_rest_goes_on_the_card() -> None:
    state = _card(_money(_family_event(GIFT), 1000))
    asked = _apply(state, _ask())
    assert _family_money(asked) == 1250
    repaired = _choose(asked, REPAIR)
    book = section(repaired, LedgerSection)
    assert (book.current.amount, book.card.amount) == (1000, 1250)
    assert _repair_entries(repaired) == [("current", 1250), ("card", 1250)]


def _card_lines(state: Any) -> list[str]:
    """The card's lines under the month's results, as the result screen gets them."""
    return [line.text for result in _view(state).credit.card.results for line in result.outcomes]


@pytest.mark.parametrize(
    ("roll", "current", "owed", "lines"),
    [
        # Mum's 1 250 kr pays its part first, so «Resten» (T-995) went on the card.
        (GIFT, 1000, 0, ["Kort result.on_card_rest"]),
        (LEND_PART, 1000, 0, ["Kort result.on_card_rest"]),
        # Family paid all of it, so the card has no line.
        (LEND_ALL, 1000, 0, []),
        # Family gave nothing, so all of it went on the card.
        (NO, 1000, 0, ["Kort result.on_card"]),
        # The rest doesn't fit under the limit: the accounts paid it.
        (GIFT, 5000, 9500, ["Kort result.declined"]),
    ],
)
def test_the_result_says_the_rest_went_on_the_card_when_family_paid_a_part(
    roll: int, current: int, owed: int, lines: list[str]
) -> None:
    state = _card(_money(_family_event(roll), current, owed=owed))
    repaired = _choose(_apply(state, _ask()), REPAIR)
    assert _card_lines(repaired) == lines
    # The same after the row is stored and read again.
    stored = type(repaired).model_validate_json(repaired.model_dump_json())
    assert _card_lines(stored) == lines


@pytest.mark.parametrize(
    ("overdrawn", "line"),
    [(1000, "Kort result.on_card_rest"), (3000, "Kort result.on_card")],
)
def test_the_line_follows_what_the_account_paid_not_what_family_gave(
    overdrawn: int, line: str
) -> None:
    """Mum's 2 500 kr on an overdrawn account: what is left above zero pays its part."""
    state = _card(_money(_family_event(LEND_ALL), 0))
    book = section(state, LedgerSection)
    minus = Balance(amount=-overdrawn)
    state = with_section(state, book.model_copy(update={"current": minus}))
    repaired = _choose(_apply(state, _ask()), REPAIR)
    assert _card_lines(repaired) == [line]


def test_family_money_unlocks_a_repair_when_the_rest_fits_on_the_card() -> None:
    # Room 1 250 kr on the card and nothing on the account: locked until mum's gift of
    # 1 250 kr pays the first half (the view and the choice read the same check).
    state = _card(_money(_family_event(GIFT), 0, owed=8750))
    assert _view(state).event.options[REPAIR].locked
    asked = _apply(state, _ask())
    shown = _view(asked).event.options[REPAIR]
    assert (shown.locked, shown.missing_text) == (False, None)
    book = section(_choose(asked, REPAIR), LedgerSection)
    assert (book.current.amount, book.card.amount) == (0, 10000)


def test_without_family_money_the_repair_goes_on_the_card_as_before() -> None:
    state = _card(_money(_family_event(NO), 1000))
    asked = _apply(state, _ask())
    assert _family_money(asked) == 0
    repaired = _choose(asked, REPAIR)
    book = section(repaired, LedgerSection)
    assert (book.current.amount, book.card.amount) == (1000, 2500)
    assert _repair_entries(repaired) == [("card", 2500)]


def test_card_use_off_pays_the_repair_from_the_accounts_as_before() -> None:
    for roll in (LEND_ALL, NO):
        state = _card(_money(_family_event(roll), 3000), use_on=False)
        repaired = _choose(_apply(state, _ask()), REPAIR)
        book = section(repaired, LedgerSection)
        assert book.card.amount == 0
        assert _repair_entries(repaired) == [("current", 2500)]


def test_a_free_option_leaves_family_money_on_the_account() -> None:
    state = _card(_money(_family_event(LEND_ALL), 1000))
    kept = _choose(_apply(state, _ask()), FREE)
    book = section(kept, LedgerSection)
    assert (book.current.amount, book.card.amount) == (3500, 0)
    assert _family_money(kept) == 0


def test_asking_again_or_choosing_again_moves_no_money_twice() -> None:
    state = _card(_money(_family_event(LEND_ALL), 1000))
    asked = _apply(state, _ask())
    again = _apply(asked, _ask())
    assert section(again, LedgerSection) == section(asked, LedgerSection)
    assert _family_money(again) == 2500
    repaired = _choose(again, REPAIR)
    assert (section(repaired, LedgerSection).current.amount, _family_money(repaired)) == (1000, 0)
    # The event is answered: no second choice, and asking now is refused.
    assert _refused(repaired, EventChoiceAction(type="event_choice", option=REPAIR)) == (
        "already_chosen"
    )
    assert _refused(repaired, _ask()) == "already_chosen"


def test_family_money_does_not_carry_into_the_next_month() -> None:
    """Mum's answer belongs to its month: the same event open in month 3 reads 0."""
    asked = _apply(_card(_money(_family_event(LEND_ALL), 1000)), _ask())
    assert _family_money(asked) == 2500
    core = section(asked, GameCore)
    later = with_section(asked, core.model_copy(update={"current_month": 3}))
    assert _family_money(later) == 0
    assert _family_money(with_event(later, FAMILY_EVENT_ID)) == 0


def test_only_the_events_own_options_pay_family_money_first() -> None:
    """Any other cost (an open option, a crisis step) gets the plain context: with the fact
    set, a card-payable cost still goes whole on the card."""
    state = _card(_money(_family_event(LEND_ALL), 1000))
    asked = _apply(state, _ask())
    ctx = KernelContext(
        content=family_content_set().libraries["v1"],
        config=family_content_set().configs["v1"],
        facts=merged_facts(asked, KERNEL),
        draws=Draws(SEED),
    )
    cost = MoneyParams(amount=-2500, card_payable=True)
    plain = section(apply_money(asked, cost, "choice:99", ctx), LedgerSection)
    assert (plain.current.amount, plain.card.amount) == (3500, 2500)
    event = section(apply_money(asked, cost, "choice:99", for_event(ctx)), LedgerSection)
    assert (event.current.amount, event.card.amount) == (1000, 0)


def _loan_month(current: int) -> Any:
    """Month 2 with a family loan of 833 + 833 taken in month 1 and `current` kroner."""
    state = _past_gift(2)
    book = section(state, LedgerSection)
    state = with_section(
        state,
        book.model_copy(
            update={
                "current": Balance(
                    amount=current, parts={"system:wage": current} if current else {}
                ),
                "savings": Balance(),
                "family_loan": Balance(amount=1666, parts={"choice:1": 1666}),
            }
        ),
    )
    loan = FamilyLoan(taken_month=1, amount=1666, instalments=(833, 833))
    return with_section(state, CreditSection(family_loan=loan))


def test_a_postponed_instalment_raises_stress_by_5_through_rule_12() -> None:
    # Month 2's continue opens month 3, whose debt step postpones the instalment; month 3's
    # continue then runs the wellbeing step with the fact set.
    postponed = _continue(_continue(_loan_month(800)))
    paid = _continue(_continue(_loan_month(5000)))
    rows = section(postponed, WellbeingSection).rule_totals
    assert rows["postponed_instalment"].stress == 5
    assert "postponed_instalment" not in section(paid, WellbeingSection).rule_totals
    month_3 = [m for m in section(postponed, WellbeingSection).months if m.month == 3][0]
    month_3_paid = [m for m in section(paid, WellbeingSection).months if m.month == 3][0]
    assert month_3.stress == month_3_paid.stress + 5


def test_v1_offers_asking_family_with_another_free_option() -> None:
    content = load_content(CONTENT_ROOT, KERNEL.effect_table)
    library = content.libraries["v1"]
    with_family = []
    for event in library.regular_events:
        assert isinstance(event, Event)
        asks = [
            index
            for index, option in enumerate(event.options)
            if any(ref.kind == "family_help" for ref in option.effects)
        ]
        if not asks:
            continue
        with_family.append(event.id)
        # Family may say no, and the event then stays open: another option must be free.
        others = [option for index, option in enumerate(event.options) if index not in asks]
        assert any(option.is_free for option in others), event.id
    assert "E-004" in with_family


def test_the_family_option_is_never_an_events_free_option(tmp_path: Any) -> None:
    """Review of #409: family may say no and leave the event open, so an event whose only
    other option costs money fails FR-17's free-option check."""
    tree = Tree(tmp_path / "content")
    tree.library["lists"]["effect_kinds"].append(FAMILY_HELP_KIND)
    tree.library["events"]["E-001"] = family_event() | {
        "id": "E-001",
        "requires_flags": [],
        "source": [{"param": "price_cinema"}, {"param": "price_clothes_wardrobe"}],
    }
    tree.library["events"]["E-001"]["options"][0] = option("Betale", money(-100))
    errors = collect_content(tree.write(), KERNEL.effect_table).errors
    assert errors == [
        "library/v1/events/E-001.yaml: (top): a regular event needs an option with no cost (FR-17)"
    ]


def test_the_seed_rules_never_send_the_family_option_as_event_choice() -> None:
    """Review of #409: the examiner rules pick the first unlocked option `event_choice` can
    choose, never one answered by its own action."""
    options = [
        SimpleNamespace(option=0, locked=True, action=None),
        SimpleNamespace(option=1, locked=False, action="ask_family"),
        SimpleNamespace(option=2, locked=False, action=None),
    ]
    shown = SimpleNamespace(
        status="active",
        calendar=SimpleNamespace(month=5),
        pending="event",
        event=SimpleNamespace(event_id="E-004", options=options),
    )
    assert first_free_option("save_big", 60)(shown) == {"type": "event_choice", "option": 2}
    assert keeps_a_job("save_big", 60)(shown) == {"type": "event_choice", "option": 2}
