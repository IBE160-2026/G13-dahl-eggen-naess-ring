"""Card use on the real kernel (Story 7.2, FR-26, FR-45, FR-53, rule 5, rule 16, worked
example 27): «Bruk kortet» and the four card-payable payers, `life`'s event purchase,
`money`'s everyday cost and spending, and `work`'s activities with the plan's check.

A slice's own tests can't import another slice, so these run here on the full kernel and
the engine fixtures' content: E-004's repair (2 500 kr, card-payable), E-001's monthly
cost (139 kr, card-payable), the café (A-005, 129 kr) and the gym (A-006, 349 kr), both
card-payable. The card is prepared as taken in month 37 with a 10 000 kr limit; the
months are set on the state directly.
"""

import uuid
from types import SimpleNamespace
from typing import Any

import pytest

from app.features.credit.engine.card import SetCardUseAction
from app.features.credit.engine.section import Card, CardPayment, CreditSection
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.life.engine.section import LifeSection, RecurringCost
from app.features.money.engine.spending import apply_spending
from app.features.work.engine.plan import PlaceActivityAction, RepeatPlanAction
from app.features.work.engine.section import WorkSection
from app.registry import build_kernel
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import config, content_set, with_event

SEED = 424242
KERNEL = build_kernel()
MONTH = 41
LIMIT = 10000
REPAIR = 2500
CAFE, GYM = "A-005", "A-006"
CAFE_PRICE, GYM_PRICE = 129, 349
# The engine fixtures' credit texts are «Kort <key>» (v1's words are in the library).
ON_CARD = "Kort result.on_card"
DECLINED = "Kort result.declined"


def _apply(state: Any, action: Any) -> Any:
    return apply(state, action, content_set(), SEED, KERNEL)


def _view(state: Any) -> Any:
    return view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _balance(amount: int, cause: str = "system:wage") -> Balance:
    return Balance(amount=amount, parts={cause: amount} if amount > 0 else {})


def _with_card(*, current: int = 0, savings: int = 0, owed: int = 0, use_on: bool = True) -> Any:
    """Past the setup in month 41 (18), a card taken in month 37 that owes `owed`, its use
    on or off, and the accounts as given."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = state.model_copy(update={"draws": DrawStore(values={f"1:{pengegave_key()}": 1000})})
    state = _apply(state, StartAction(type="start", life_goal="save_big", library_version="v1"))
    state = _apply(state, AvatarChoiceAction(type="avatar_choice", look="look-1"))
    state = _apply(state, GiftChoiceAction(type="gift_choice", option=0))
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": MONTH}))
    book = section(state, LedgerSection)
    state = with_section(
        state,
        book.model_copy(
            update={
                "month": MONTH,
                "current": _balance(current),
                "savings": _balance(savings),
                "card": _balance(owed, "system:card_interest"),
                "entries": [],
            }
        ),
    )
    card = Card(
        taken_month=37,
        limit=LIMIT,
        payment=CardPayment(mode="full"),
        choice_seq=1,
        use_on=use_on,
    )
    return with_section(state, CreditSection(card=card))


def _book(state: Any) -> LedgerSection:
    return section(state, LedgerSection)


def _result_lines(state: Any) -> list[str]:
    card = _view(state).credit.card
    return [outcome.text for result in card.results for outcome in result.outcomes]


def _repair(state: Any) -> Any:
    return _apply(with_event(state, "E-004"), EventChoiceAction(type="event_choice", option=0))


# --- the switch --------------------------------------------------------------------------


def test_the_switch_is_off_when_the_card_is_taken_and_turns_on_and_off_at_once() -> None:
    state = _with_card(current=5000, use_on=False)
    facts = merged_facts(state, KERNEL)
    assert (facts["card_use_on"], facts["card_limit"]) == (False, LIMIT)
    use = _view(state).credit.card.use
    assert (use.label, use.on, use.sub, use.full_note) == (
        "Kort use.label",
        False,
        "Kort use.off",
        None,
    )
    state = _apply(state, SetCardUseAction(type="set_card_use", on=True))
    assert merged_facts(state, KERNEL)["card_use_on"] is True
    assert _view(state).credit.card.use.sub == "Kort use.on"
    # Off again at once: the next purchase is paid from the accounts.
    state = _apply(state, SetCardUseAction(type="set_card_use", on=False))
    state = _repair(state)
    assert (_book(state).current.amount, _book(state).card.amount) == (5000 - REPAIR, 0)
    assert _result_lines(state) == []


# --- an event purchase (FR-26) --------------------------------------------------------------


def test_an_event_purchase_that_fits_goes_on_the_card_and_the_result_says_so() -> None:
    state = _repair(_with_card(current=100))
    book = _book(state)
    assert (book.current.amount, book.card.amount) == (100, REPAIR)
    assert _result_lines(state) == [ON_CARD]
    assert cause_link_errors(state) == []


def test_the_bank_shows_a_card_payment_as_a_move_not_money_out_of_the_accounts() -> None:
    # The review of #401: the bank's rows add up to what the accounts did, so a purchase
    # the card paid is «Betalt med kortet» with no sign, not «Kjøp» −2 500 kr.
    state = _repair(_with_card(current=100))
    rows = [(e.key, e.kind, e.amount) for e in _view(state).bank.entries]
    assert ("move", "on_card", REPAIR) in rows
    assert not any(key == "out" for key, _, _ in rows)
    (row,) = [e for e in _view(state).bank.entries if e.kind == "on_card"]
    assert row.text == "Post on_card" and "−" not in row.amount_text


def test_the_event_screen_shows_what_the_card_owes_as_debt() -> None:
    # The review of #401: «Gjeld» reads `goals.debt`, no longer 0 kr.
    state = with_event(_with_card(current=1000, owed=8000), "E-004")
    debt = next(f for f in _view(state).event.facts if f.key == "debt")
    assert debt.amount == 8000 and debt.text.startswith("8")
    clear = with_event(_with_card(current=1000), "E-004")
    assert next(f for f in _view(clear).event.facts if f.key == "debt").amount == 0


def test_an_event_purchase_that_doesnt_fit_is_paid_whole_from_the_accounts_and_declined() -> None:
    state = _repair(_with_card(current=1000, savings=2000, owed=8000))
    book = _book(state)
    assert book.card.amount == 8000
    assert book.current.amount + book.savings.amount == 3000 - REPAIR
    assert _result_lines(state) == [DECLINED]
    # The result screen says it; the month summary's row is for everyday costs only.
    assert all(row.id != "credit.declined" for row in _view(state).hub.month_summary)


def test_an_event_purchase_that_fits_nowhere_is_locked_and_refused() -> None:
    state = with_event(_with_card(current=1000, owed=8000), "E-004")
    option = _view(state).event.options[0]
    assert option.locked is True
    assert option.missing_text is not None and "1" in option.missing_text
    with pytest.raises(ActionRefused) as refused:
        _apply(state, EventChoiceAction(type="event_choice", option=0))
    assert refused.value.code == "invalid_option"


def test_with_money_0_the_card_alone_makes_the_purchase_possible() -> None:
    state = with_event(_with_card(), "E-004")
    assert _view(state).event.options[0].locked is False


def test_over_the_limit_after_interest_the_card_takes_nothing() -> None:
    state = _with_card(current=5000, owed=10100)
    use = _view(state).credit.card.use
    assert use.full_note == "Kort use.full"
    state = _repair(state)
    assert _book(state).card.amount == 10100
    assert _result_lines(state) == [DECLINED]


# --- a monthly cost (FR-23, FR-26) ----------------------------------------------------------


def _with_cost(state: Any) -> Any:
    cost = RecurringCost(
        amount=139, card_payable=True, binding_months=0, cause="choice:1", from_month=MONTH
    )
    return with_section(state, LifeSection(costs=[cost]))


def _continue(state: Any) -> Any:
    plan = section(state, GameCore).plan_version
    return _apply(state, ContinueAction(type="continue", plan_version=plan))


def test_a_card_payable_monthly_cost_goes_on_the_card_and_one_that_doesnt_fit_is_noted() -> None:
    fits = _continue(_with_cost(_with_card(current=0, savings=20000)))
    entries = [e for e in _book(fits).entries if (e.flow_class, e.part) == ("out", "costs")]
    card_costs = [e.amount for e in entries if e.source == "card"]
    assert 139 in card_costs
    assert all(row.id != "credit.declined" for row in _view(fits).hub.month_summary)
    # «Hva gikk pengene til?»: the cost the card paid is named «på kortet» and left out of
    # the amount, which is what the accounts paid (the review of #401).
    costs = next(row for row in _view(fits).hub.month_summary if row.id == "money.costs")
    from_accounts = sum(e.amount for e in entries if e.source != "card")
    assert costs.amount == -from_accounts
    assert costs.meta is not None and "på kortet" in costs.meta

    full = _continue(_with_cost(_with_card(current=0, savings=20000, owed=LIMIT)))
    declined = [e for e in _book(full).entries if e.card_declined]
    assert [e.amount for e in declined] == [139]
    rows = {row.id: row for row in _view(full).hub.month_summary}
    assert rows["credit.declined"].title == "Kort summary.declined"
    assert rows["credit.declined"].amount is None


def test_a_second_card_payment_in_the_same_step_sees_the_room_the_first_one_left() -> None:
    # Why the facts are the switch and the limit, not the room left (Story 7.2): two
    # card-payable costs of 139 kr in one month opening, 200 kr of room. The first goes on
    # the card, the second no longer fits and is paid whole from the accounts.
    state = _with_card(current=0, savings=20000, owed=LIMIT - 200)
    cost = RecurringCost(
        amount=139, card_payable=True, binding_months=0, cause="choice:1", from_month=MONTH
    )
    state = with_section(state, LifeSection(costs=[cost, cost]))
    lived = _continue(state)
    costs = [e for e in _book(lived).entries if e.part == "costs" and e.amount == 139]
    paid = [(e.source, e.card_declined) for e in costs]
    assert paid == [("card", False), ("current", True)]
    assert section(lived, CreditSection).bills[-1].balance == LIMIT - 200 + 139


# --- spending (rule 16) ----------------------------------------------------------------------


def test_spending_goes_on_the_card_as_far_as_it_fits_then_the_current_account() -> None:
    state = _with_card(current=1500, owed=LIMIT - 1000)
    ctx = SimpleNamespace(
        facts={"card_use_on": True, "card_limit": LIMIT, "wage_after_tax": 4000},
        config=config(),
    )
    state = apply_spending(state, ctx, MONTH)
    book = _book(state)
    # 75 % of 4 000 is 3 000: 1 000 on the card, 1 500 from the current account (all it
    # holds), never declined.
    assert (book.card.amount, book.current.amount) == (LIMIT, 0)
    assert book.totals["out"]["spending"] == 2500
    assert not any(e.card_declined for e in book.entries)


# --- activities and the plan (FR-53, worked example 27) -------------------------------------


def _place(state: Any, activity: str) -> Any:
    plan = section(state, GameCore).plan_version
    return _apply(
        state, PlaceActivityAction(type="place_activity", activity=activity, plan_version=plan)
    )


def _plan_activity(state: Any, activity: str) -> Any:
    return next(a for a in _view(state).plan.activities if a.id == activity)


def test_with_no_money_a_card_payable_activity_that_fits_on_the_card_can_be_placed() -> None:
    state = _with_card(owed=LIMIT - CAFE_PRICE)
    assert _plan_activity(state, CAFE).locked_reason is None
    state = _place(state, CAFE)
    placed = section(state, WorkSection).plans[0].placed[0]
    assert (placed.activity, placed.card_payable) == (CAFE, True)
    # The room is used by the café now, so the gym fits neither the card nor the accounts.
    gym = _plan_activity(state, GYM)
    assert gym.locked_reason is not None and "Mangler" in gym.locked_reason
    with pytest.raises(ActionRefused) as refused:
        _place(state, GYM)
    assert refused.value.code == "invalid_option"
    # Continuing pays the café on the card, as the check said (worked example 27a).
    lived = _continue(state)
    # Month 42's bill found the café on the card.
    assert section(lived, CreditSection).bills[-1].balance == LIMIT
    applied = section(lived, WorkSection).plans[0].applied
    assert [a.activity for a in applied] == [CAFE]


def test_a_card_payable_activity_that_fits_nowhere_shows_mangler_with_card_use_off() -> None:
    state = _with_card(use_on=False)
    cafe = _plan_activity(state, CAFE)
    assert cafe.locked_reason is not None and "Mangler" in cafe.locked_reason


def test_an_activity_that_doesnt_fit_on_the_card_is_paid_whole_from_the_accounts() -> None:
    # Worked example 27b: the room is 100 kr, the café 129 kr, the accounts pay it whole.
    state = _place(_with_card(current=500, owed=LIMIT - 100), CAFE)
    lived = _continue(state)
    assert section(lived, CreditSection).bills[-1].balance == LIMIT - 100
    assert section(lived, LedgerSection).closed[-1].totals["out"]["activities"] == CAFE_PRICE
    applied = section(lived, WorkSection).plans[0].applied
    assert [a.activity for a in applied] == [CAFE]
    # #411: the applied activity remembers the card declined it, and next month's «Hva gikk
    # pengene til?» says «Kortet ble avvist» beside «Kveldene i <måned>».
    assert [a.card_declined for a in applied] == [True]
    rows = {row.id: row for row in _view(lived).hub.month_summary}
    assert rows["credit.declined"].title == "Kort summary.declined"
    assert "work.evenings" in rows
    # A month later (moved by hand) the row is gone with the evenings it was about.
    core = section(lived, GameCore)
    later = with_section(lived, core.model_copy(update={"current_month": MONTH + 2}))
    assert "credit.declined" not in {row.id for row in _view(later).hub.month_summary}


def test_an_activity_on_the_card_or_with_card_use_off_is_not_declined() -> None:
    """#411: only a card-payable activity the card couldn't take while its use was on is
    marked; one that fitted on the card, or one paid while card use was off, is not."""
    on_card = _continue(_place(_with_card(current=500, owed=LIMIT - CAFE_PRICE), CAFE))
    off = _continue(_place(_with_card(current=500, use_on=False), CAFE))
    for lived in (on_card, off):
        applied = section(lived, WorkSection).plans[0].applied
        assert [a.card_declined for a in applied] == [False]
        assert "credit.declined" not in {row.id for row in _view(lived).hub.month_summary}


def test_repeating_the_plan_with_no_money_puts_a_card_payable_activity_on_the_card() -> None:
    # «Samme kvelder som i <måned>» reads the same check as placing (FR-53): the café of
    # month 41 again in month 42, with the accounts empty and room on the card.
    lived = _continue(_place(_with_card(current=5000), CAFE))
    book = _book(lived)
    empty = _balance(0)
    lived = with_section(lived, book.model_copy(update={"current": empty, "savings": empty}))
    plan = section(lived, GameCore).plan_version
    lived = _apply(lived, RepeatPlanAction(type="repeat_plan", plan_version=plan))
    placed = section(lived, WorkSection).plans[-1].placed
    assert [(a.activity, a.card_payable) for a in placed] == [(CAFE, True)]
    # Continuing pays it on the card: month 43's bill finds the café.
    assert section(_continue(lived), CreditSection).bills[-1].balance == CAFE_PRICE
