"""The crisis month in the whole kernel (Story 7.7, FR-32b, FR-32c, FR-31, FR-27, FR-41,
rule 8, rule 12): one test per row of the spec's I/O matrix, the crisis events by trigger
and age (F4), the three-step cap, ignored debt that starts a new crisis after each cooldown,
and the loss ending on a played test-v1 life.

The fixtures' crisis events (`crisis_content_set`) are E-130 below zero, E-131 missed
minimum, E-132 debt (both from 18y0m) and E-133 general; their option texts are short test
words. A crisis is opened the way the month loop opens one: the month before ends with a
trigger true, and `continue` opens the crisis month with its recheck and selection step.
"""

import uuid
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from app.features.belongings.engine.section import BelongingsSection, OwnedMoped
from app.features.credit.engine import crisis_month
from app.features.credit.engine.crisis_month import CrisisChoiceAction, owed, run_for
from app.features.credit.engine.section import (
    Card,
    CardBill,
    CardPayment,
    CreditSection,
    FamilyAnswer,
    FamilyLoan,
)
from app.features.credit.seeds import into_debt, keeps_a_job
from app.features.work.engine.section import Job, WageRecord, WorkSection
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import StartAction
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws, DrawStore, pengegave_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import SelectionSection, StoredItem, crisis_item
from app.shared.engine.state import LAST_MONTH, GameCore, new_state, section, with_section
from app.shared.engine.triggers import CrisisMonth, TriggersSection
from app.shared.engine.view import view
from app.shared.engine.wellbeing import month_inputs
from app.shared.tests.engine_fixtures import (
    CRISIS_EVENTS,
    content_set,
    crisis_content_set,
    crisis_event,
)
from tests.content_fixtures import EFFECTS

KERNEL = build_kernel()
SEED = 7
CONTENT = crisis_content_set()
LOOK = {"type": "avatar_choice", "look": "look-1"}
PC = {"type": "gift_choice", "option": 6}
# A month with the player 18 (month 37 is 18y0m).
ADULT = 40


def _act(state: Any, action: dict[str, Any], content: Any = CONTENT) -> Any:
    model = next(a.model for a in KERNEL.actions if a.type == action["type"])
    return apply(state, model.model_validate(action), content, SEED, KERNEL)


def _refused(state: Any, action: dict[str, Any], content: Any = CONTENT) -> ActionRefused:
    with pytest.raises(ActionRefused) as refused:
        _act(state, action, content)
    return refused.value


def _continue(state: Any, content: Any = CONTENT) -> Any:
    plan = section(state, GameCore).plan_version
    return _act(state, {"type": "continue", "plan_version": plan}, content)


def _view(state: Any, content: Any = CONTENT) -> Any:
    return view(state, content, KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _setup(content: Any = CONTENT) -> Any:
    """Started, the look and the gaming PC (11 505 kr left on the current account)."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 30000}))
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    state = apply(state, start, content, SEED, KERNEL)
    return _act(_act(state, LOOK, content), PC, content)


def _at(state: Any, month: int) -> Any:
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(state, book.model_copy(update={"month": month}))


def _money(state: Any, **rows: int) -> Any:
    book = section(state, LedgerSection)
    update = {
        name: Balance(amount=amount, parts={"system:wage": amount} if amount > 0 else {})
        for name, amount in rows.items()
    }
    return with_section(state, book.model_copy(update=update))


def _card(state: Any, *, overdue: int = 0, missed: int = 0, use_on: bool = True) -> Any:
    month = section(state, GameCore).current_month
    card = Card(
        taken_month=month - 3,
        limit=20000,
        payment=CardPayment(mode="minimum"),
        overdue=overdue,
        missed_months=missed,
        choice_seq=1,
        use_on=use_on,
    )
    credit = section(state, CreditSection)
    return with_section(state, credit.model_copy(update={"card": card}))


def _family_loan(state: Any) -> Any:
    """A family loan running, so asking family again is answered `owed` (no money)."""
    loan = FamilyLoan(taken_month=1, amount=1000, instalments=(500, 500))
    credit = section(state, CreditSection)
    return with_section(state, credit.model_copy(update={"family_loan": loan}))


def _crisis(state: Any) -> bool:
    return month_inputs(state, merged_facts(state, KERNEL)).crisis


def _opened(month: int = 10, *, content: Any = CONTENT, current: int = -5000, **rows: int) -> Any:
    """The crisis month `month` opened by the month loop: month − 1 ends below zero (or with
    the rows given) and `continue` opens `month`."""
    state = _money(_at(_setup(content), month - 1), current=current, **rows)
    return _continue(state, content)


def _step(state: Any, option: str, content: Any = CONTENT) -> Any:
    return _act(state, {"type": "crisis_choice", "option": option}, content)


def _offered(state: Any, content: Any = CONTENT) -> list[str]:
    step = _view(state, content).crisis.step
    assert step is not None
    return [option.id for option in step.options]


# --- a crisis opens --------------------------------------------------------------------------


def test_a_crisis_month_stores_its_event_as_the_crisis_and_waits_for_a_step() -> None:
    state = _opened(10)
    stored = section(state, SelectionSection)
    assert stored.crisis == StoredItem(id="E-130", version=1)
    assert stored.event is None
    shown = _view(state)
    assert shown.pending == "crisis_step"
    assert shown.crisis.step is not None and shown.crisis.step.event_id == "E-130"
    assert shown.crisis.ended is None
    # Rule 12: the crisis month's stress rise.
    assert _crisis(state) is True
    run = run_for(state, 10)
    assert run is not None and run.start.current == -5000 and run.steps == ()


def test_a_crisis_month_with_no_crisis_event_opens_as_an_ordinary_month() -> None:
    plain = content_set()
    state = _opened(10, content=plain)
    assert crisis_item(state, 10) is None
    assert _view(state, plain).pending != "crisis_step"
    assert _view(state, plain).crisis.step is None
    assert _crisis(state) is False


def test_the_most_urgent_true_trigger_picks_the_event() -> None:
    # Below zero and debt both true at 18: below zero comes first in rule 8's order.
    state = _opened(ADULT, card=30000)
    assert crisis_item(state, ADULT) == StoredItem(id="E-130", version=1)


def test_with_no_event_for_the_most_urgent_trigger_the_next_true_one_is_used() -> None:
    events = {id: CRISIS_EVENTS[id] for id in ("E-132", "E-133")}
    content = crisis_content_set(events)
    state = _opened(ADULT, content=content, card=30000)
    assert crisis_item(state, ADULT) == StoredItem(id="E-132", version=1)


def test_with_no_event_for_any_true_trigger_the_general_one_is_used() -> None:
    # Below zero at 15: no below-zero event, so the general one.
    events = {id: CRISIS_EVENTS[id] for id in ("E-131", "E-132", "E-133")}
    content = crisis_content_set(events)
    state = _opened(10, content=content)
    assert crisis_item(state, 10) == StoredItem(id="E-133", version=1)


def test_an_event_outside_its_age_range_is_never_picked() -> None:
    young = crisis_event("E-134", "below_zero", age={"from": "15y0m", "to": "15y11m"})
    content = crisis_content_set({"E-133": CRISIS_EVENTS["E-133"], "E-134": young})
    assert crisis_item(_opened(10, content=content), 10) == StoredItem(id="E-134", version=1)
    later = _opened(20, content=content)
    assert crisis_item(later, 20) == StoredItem(id="E-133", version=1)


def test_the_event_seen_longest_ago_is_picked_never_seen_first() -> None:
    second = crisis_event("E-135", "below_zero")
    content = crisis_content_set({"E-130": CRISIS_EVENTS["E-130"], "E-135": second})
    state = _opened(10, content=content)
    first = crisis_item(state, 10)
    assert first is not None
    state = _continue(_step(state, "ignore", content), content)
    # Month 11 is in the cooldown (2 months); month 13 is the next crisis month.
    state = _continue(_continue(state, content), content)
    assert section(state, GameCore).current_month == 13
    again = crisis_item(state, 13)
    assert again is not None and again.id != first.id
    state = _continue(_step(state, "ignore", content), content)
    state = _continue(_continue(state, content), content)
    assert crisis_item(state, 16) == first


def test_a_tie_is_drawn_under_the_crisis_key_and_the_draw_is_stored() -> None:
    second = crisis_event("E-135", "below_zero")
    content = crisis_content_set({"E-130": CRISIS_EVENTS["E-130"], "E-135": second})
    state = _opened(10, content=content)
    draws = section(state, DrawStore).values
    assert any(key.startswith("10:") and "crisis" in key for key in draws)


@pytest.mark.parametrize(
    ("trigger", "event_id"),
    [("below_zero", "E-130"), ("missed_minimum", "E-131"), ("debt", "E-132")],
)
def test_f4_each_trigger_opens_its_crisis_event(trigger: str, event_id: str) -> None:
    """F4: a crisis month whose most urgent true trigger is `trigger` (at 18, where every
    trigger's event fits) proposes that trigger's event."""
    state = _at(_setup(), ADULT)
    crisis = CrisisMonth(month=ADULT, true=(trigger,))
    state = with_section(state, TriggersSection(crisis=crisis))
    ctx = KernelContext(
        content=CONTENT.libraries["v1"],
        config=CONTENT.configs["v1"],
        facts=merged_facts(state, KERNEL),
        draws=Draws(seed=SEED),
        effects=KERNEL.effects,
    )
    assert [c.id for c in crisis_month.propose_crisis(state, ctx, ADULT)] == [event_id]


def test_a_debt_crisis_opens_in_the_month_loop() -> None:
    # Savings pay the month's costs, so only the card debt above the 5 000 kr floor is true.
    state = _money(_at(_setup(), ADULT - 1), current=0, savings=100000, card=130000)
    state = _continue(state)
    assert section(state, TriggersSection).crisis.true == ("debt",)
    assert crisis_item(state, ADULT) == StoredItem(id="E-132", version=1)
    assert _view(state).pending == "crisis_step"


def test_the_card_warning_in_a_crisis_month_is_shown_first_in_the_step() -> None:
    state = _opened(ADULT, current=-2000)
    state = _card(state)
    bill = CardBill(
        month=ADULT, balance=1000, interest=19, minimum=300, due=300, paid=300, missed=False
    )
    credit = section(state, CreditSection)
    state = with_section(state, credit.model_copy(update={"bills": (bill,)}))
    step = _view(state).crisis.step
    assert step is not None and step.warning is not None
    assert [row.key for row in step.warning.rows][0] == "bill"
    # The crisis took the month: no card warning waits as the event.
    assert section(state, SelectionSection).event is None


def test_d20_shows_on_the_crisis_screen_while_the_step_offers_the_plan() -> None:
    """#426: «Forenklet» D20 is active on the `crisis` screen exactly while the step offers
    «Del opp hele kortgjelden»; once the plan runs it goes."""
    state = _money(_at(_setup(), ADULT - 1), current=0, savings=100000, card=130000)
    state = _continue(state)

    def d20(state: Any) -> list[str]:
        items = _view(state).explain.disclosures
        return [item.screen for item in items if item.id == "D20"]

    assert "payment_plan" in _offered(state)
    assert d20(state) == ["crisis"]
    state = _step(state, "payment_plan")
    assert d20(state) == []


@pytest.mark.parametrize(
    ("build", "step_open", "offered"),
    [
        (lambda: _opened(ADULT, card=4000), True, True),
        # The card owes nothing.
        (lambda: _opened(ADULT), True, False),
        # A plan runs: below zero still holds, so the crisis stays open.
        (lambda: _step(_opened(ADULT, card=4000), "payment_plan"), True, False),
        # Month 60: the plan's first instalment would land in month 61.
        (lambda: _opened(LAST_MONTH, card=4000), True, False),
        # No crisis this month.
        (lambda: _money(_at(_setup(), ADULT), current=1000, card=4000), False, False),
        # The crisis ended (ignored).
        (lambda: _step(_opened(ADULT, card=4000), "ignore"), False, False),
    ],
    ids=["offered", "card-0", "plan-runs", "month-60", "no-crisis", "ended"],
)
def test_the_fact_and_d20_agree_with_the_step_on_the_plan(
    build: Any, step_open: bool, offered: bool
) -> None:
    """#498: `credit`'s fact `payment_plan_offered` is true exactly when the crisis step
    offers «Del opp hele kortgjelden», and D20 is on `crisis` exactly then."""
    state = build()
    shown = _view(state)
    assert (shown.crisis.step is not None) is step_open
    step_offers = [option.id for option in shown.crisis.step.options] if step_open else []
    assert ("payment_plan" in step_offers) is offered
    assert merged_facts(state, KERNEL)["payment_plan_offered"] is offered
    d20 = [item.screen for item in shown.explain.disclosures if item.id == "D20"]
    assert d20 == (["crisis"] if offered else [])


# --- a step ----------------------------------------------------------------------------------


def test_ignore_ends_the_crisis_ignored_and_continue_opens_the_next_month() -> None:
    state = _step(_opened(10), "ignore")
    run = run_for(state, 10)
    assert run is not None and run.ended == "ignored" and len(run.steps) == 1
    shown = _view(state)
    assert shown.pending == "none"
    assert shown.crisis.step is None
    assert shown.crisis.ended is not None and shown.crisis.ended.outcome == "ignored"
    assert shown.crisis.ended.heading == "Latt være."
    assert section(_continue(state), GameCore).current_month == 11


def test_a_step_that_clears_every_trigger_solves_the_crisis() -> None:
    state = _act(_at(_setup(), 9), {"type": "bsu_deposit", "amount": 2000})
    state = _continue(_money(state, current=-1000))
    state = _step(state, "withdraw_bsu")
    run = run_for(state, 10)
    assert run is not None and run.ended == "solved"
    ended = _view(state).crisis.ended
    assert ended is not None and ended.outcome == "solved"
    assert ended.lines[0].tone == "better"
    assert ended.lines[-1].text == "Krise end.step BSU ut"


def test_the_third_step_without_a_solution_ends_the_crisis_used_up() -> None:
    state = _money(_at(_setup(), ADULT - 1), current=-50000)
    state = _family_loan(_card(state, use_on=True))
    state = _continue(state)
    state = _step(state, "card_off")
    assert run_for(state, ADULT).ended is None
    assert _view(state).crisis.step.step == 2
    state = _step(state, "lower_spending")
    assert _view(state).crisis.step.counter == "Krise step.counter 3 3"
    state = _step(state, "ask_family")
    run = run_for(state, ADULT)
    assert run is not None and run.ended == "used_up" and len(run.steps) == 3
    shown = _view(state)
    assert shown.pending == "none"
    # The end screen shows family's answer after its step (FR-27; review of PR #453).
    texts = [line.text for line in shown.crisis.ended.lines]
    answer = section(state, CreditSection).family_answers[-1]
    assert texts[-2:] == ["Krise end.step Mamma", f"Kort family.{answer.kind}"]


def test_asking_family_again_shows_the_stored_answer_and_uses_no_step() -> None:
    state = _family_loan(_money(_at(_setup(), ADULT - 1), current=-50000))
    state = _continue(state)
    state = _step(state, "ask_family")
    asked = state
    run = run_for(asked, ADULT)
    assert run is not None and run.ended is None and len(run.steps) == 1
    again = _step(asked, "ask_family")
    assert again == asked
    option = next(o for o in _view(asked).crisis.step.options if o.id == "ask_family")
    assert option.note is not None


def test_ask_family_asks_for_what_is_owed_over_the_configs_months() -> None:
    state = _step(_opened(10, current=-1234), "ask_family")
    answer = section(state, CreditSection).family_answers[-1]
    assert (answer.source, answer.need, answer.months) == ("E-130", 1234, 6)


def test_card_off_turns_card_use_off() -> None:
    state = _money(_at(_setup(), ADULT - 1), current=-50000)
    state = _continue(_card(state, use_on=True))
    assert "card_off" in _offered(state)
    state = _step(state, "card_off")
    card = section(state, CreditSection).card
    assert card is not None and card.use_on is False
    assert "card_off" not in _offered(state)


def test_lower_spending_picks_the_level_one_down_from_next_month() -> None:
    state = _step(_opened(10, current=-50000), "lower_spending")
    facts = merged_facts(state, KERNEL)
    assert facts["next_spending_level"] == "low"
    options = _view(_opened(10, current=-50000)).crisis.step.options
    option = next(o for o in options if o.id == "lower_spending")
    assert option.lands == "Krise lands.later november"


def test_sell_sells_the_moped_now_for_its_resale_value() -> None:
    state = _money(_at(_setup(), 19), current=-50000)
    moped = OwnedMoped(model="used", start_value=11645, got_month=14, choice_seq=1)
    state = _continue(with_section(state, BelongingsSection(moped=moped)))
    option = next(o for o in _view(state).crisis.step.options if o.id == "sell")
    assert option.amount is not None and option.amount > 0
    assert option.lands == "Krise lands.now"
    before = section(state, LedgerSection).current.amount
    state = _step(state, "sell")
    assert section(state, BelongingsSection).moped is None
    assert section(state, LedgerSection).current.amount == before + option.amount


def test_withdraw_bsu_brings_what_reaches_the_current_account() -> None:
    state = _at(_setup(), 9)
    state = _act(state, {"type": "bsu_deposit", "amount": 2000})
    state = _continue(_money(state, current=-5000))
    option = next(o for o in _view(state).crisis.step.options if o.id == "withdraw_bsu")
    assert option.amount == section(state, LedgerSection).bsu.amount
    state = _step(state, "withdraw_bsu")
    assert section(state, LedgerSection).bsu.amount == 0
    assert section(state, LedgerSection).current.amount == -5000 + option.amount


def test_take_job_is_offered_with_no_job_and_lands_next_month() -> None:
    state = _opened(ADULT, current=-5000)
    option = next(o for o in _view(state).crisis.step.options if o.id == "take_job")
    assert option.lands.startswith("Krise lands.later")
    state = _step(state, "take_job")
    jobs = section(state, WorkSection).jobs
    assert jobs and jobs[-1].start_month == ADULT + 1


def test_extra_shifts_is_offered_with_a_job_and_lands_next_month() -> None:
    state = _money(_at(_setup(), ADULT - 1), current=-50000)
    job = Job(option="part_time_job", weekly_hours=10, start_month=ADULT - 3, choice_seq=1)
    wages = tuple(WageRecord(month=m, amount=3000) for m in range(ADULT - 3, ADULT))
    state = with_section(state, WorkSection(jobs=(job,), wages=wages))
    state = _continue(state)
    assert "extra_shifts" in _offered(state)
    assert "take_job" not in _offered(state)
    state = _step(state, "extra_shifts")
    assert section(state, WorkSection).extra_shifts[-1].start_month == ADULT + 1


def test_money_in_pays_the_cards_overdue_minimum_then_rechecks() -> None:
    # FR-32b: the BSU's money reaches the current account, which pays the card's overdue
    # minimum first; then no trigger is true and the crisis is solved.
    state = _act(_at(_setup(), 9), {"type": "bsu_deposit", "amount": 2000})
    state = _continue(_money(state, current=-5000))
    state = _money(_card(state, overdue=600, missed=2), current=0, card=600)
    option = next(o for o in _view(state).crisis.step.options if o.id == "withdraw_bsu")
    assert option.amount is not None
    state = _step(state, "withdraw_bsu")
    card = section(state, CreditSection).card
    assert card is not None and (card.overdue, card.missed_months) == (0, 0)
    book = section(state, LedgerSection)
    assert (book.card.amount, book.current.amount) == (0, option.amount - 600)
    assert run_for(state, 10).ended == "solved"


def test_month_60_hides_the_options_that_land_in_month_61() -> None:
    state = _money(_at(_setup(), LAST_MONTH - 1), current=-5000)
    state = _continue(state)
    offered = _offered(state)
    assert "lower_spending" not in offered and "take_job" not in offered
    # FR-32b: asking family and ignoring are always offered, also in month 60.
    assert offered[-2:] == ["ask_family", "ignore"]


def test_the_step_text_and_owed_fill_in_what_is_owed() -> None:
    state = _opened(10, current=-1234)
    step = _view(state).crisis.step
    assert step.owed == 1234
    assert step.step_text == f"Steg 1 {step.owed_text}"
    assert step.triggers == ["Krise trigger.below_zero"]


def test_owed_adds_the_minus_the_overdue_and_the_debt_above_the_line() -> None:
    state = _money(_at(_setup(), ADULT), current=-100, card=6000)
    state = _card(state, overdue=200, missed=2)
    facts = merged_facts(state, KERNEL)
    # Net debt 6 000 (a negative current account isn't debt) against the 5 000 kr floor:
    # 100 lifts the current account to 0, then 1 000 both pays the 200 overdue and brings
    # net debt down to the line, so the two share it (review of spec 7.7).
    assert owed(state, facts, CONTENT.configs["v1"]) == 100 + max(200, 1000)
    # With more overdue than debt above the line, the overdue decides.
    state = _card(state, overdue=1500, missed=2)
    assert owed(state, merged_facts(state, KERNEL), CONTENT.configs["v1"]) == 100 + 1500


def test_a_money_action_that_clears_the_triggers_solves_the_crisis_with_no_step() -> None:
    # FR-32b: a /penger action uses no step, and the triggers are rechecked after it.
    state = _opened(10, current=-1000, savings=5000)
    assert _view(state).pending == "crisis_step"
    state = _act(state, {"type": "transfer", "source": "savings", "amount": 2000})
    run = run_for(state, 10)
    assert run is not None and run.ended == "solved" and run.steps == ()
    assert _view(state).pending == "none"


def test_a_money_action_that_leaves_a_trigger_true_keeps_the_crisis_open() -> None:
    state = _opened(10, current=-3000, savings=1000)
    state = _act(state, {"type": "transfer", "source": "savings", "amount": 1000})
    run = run_for(state, 10)
    assert run is not None and run.ended is None and run.steps == ()
    assert _view(state).pending == "crisis_step"


def test_an_ignored_crisis_never_pays_the_card_afterwards() -> None:
    # The money-in order ends with the crisis: after ignoring it, money moved to the current
    # account stays there and the overdue minimum stays unpaid (review of spec 7.7).
    state = _opened(ADULT)
    state = _money(_card(state, overdue=600, missed=2), current=-1000, savings=5000, card=600)
    state = _step(state, "ignore")
    state = _act(state, {"type": "transfer", "source": "savings", "amount": 3000})
    card = section(state, CreditSection).card
    assert card is not None and card.overdue == 600
    assert section(state, LedgerSection).current.amount == 2000


# --- refusals --------------------------------------------------------------------------------


def test_continue_while_the_crisis_is_open_is_refused_with_the_crisis_step() -> None:
    refused = _refused(_opened(10), {"type": "continue", "plan_version": 0})
    assert (refused.code, refused.reason) == ("cannot_continue", "crisis_step")


def test_a_step_with_no_crisis_open_is_wrong_step() -> None:
    state = _at(_setup(), 10)
    assert _refused(state, {"type": "crisis_choice", "option": "ignore"}).code == "wrong_step"
    ended = _step(_opened(10), "ignore")
    assert _refused(ended, {"type": "crisis_choice", "option": "ignore"}).code == "wrong_step"


def test_a_step_during_the_setup_is_wrong_step() -> None:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    state = apply(state, start, CONTENT, SEED, KERNEL)
    assert _refused(state, {"type": "crisis_choice", "option": "ignore"}).code == "wrong_step"


def test_an_option_not_offered_now_is_invalid_option() -> None:
    state = _opened(10)
    for option in ("sell", "withdraw_bsu", "card_off", "payment_plan", "extra_shifts"):
        refused = _refused(state, {"type": "crisis_choice", "option": option})
        assert refused.code == "invalid_option"


def test_an_event_without_the_options_text_never_offers_it() -> None:
    raw = crisis_event("E-130", "below_zero")
    del raw["engine_options"]["lower_spending"]
    content = crisis_content_set({"E-130": raw})
    state = _opened(10, content=content)
    assert "lower_spending" not in _offered(state, content)
    refused = _refused(state, {"type": "crisis_choice", "option": "lower_spending"}, content)
    assert refused.code == "invalid_option"


@pytest.mark.parametrize(
    "body",
    [
        {"type": "crisis_choice", "option": "rob_a_bank"},
        {"type": "crisis_choice", "option": None},
        {"type": "crisis_choice"},
    ],
)
def test_an_unknown_null_or_omitted_option_is_invalid_input(body: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(CrisisChoiceAction).validate_python(body)


def test_the_other_choices_in_a_crisis_month_are_refused_as_before() -> None:
    state = _opened(ADULT, current=-5000)
    assert _refused(state, {"type": "event_choice", "option": 0}).code == "already_chosen"
    warning = {"type": "answer_card_warning", "option": "pay_full"}
    assert _refused(state, warning).code == "already_chosen"
    ask = {"type": "ask_family", "option": 0}
    assert _refused(state, ask).code == "already_chosen"


# --- the cadence over a life -----------------------------------------------------------------


def test_ignored_debt_starts_a_new_crisis_after_each_cooldown() -> None:
    state = _money(_at(_setup(), ADULT - 1), current=-50000)
    months = []
    while section(state, GameCore).current_month < ADULT + 9:
        month = section(state, GameCore).current_month
        if _view(state).pending == "crisis_step":
            months.append(month)
            state = _step(state, "ignore")
        state = _continue(_money(state, current=-50000))
    # The cooldown is 2 months: a crisis every third month.
    assert months == [ADULT, ADULT + 3, ADULT + 6]
    ended = [run.ended for run in section(state, CreditSection).crises]
    assert ended[:3] == ["ignored"] * 3


def test_a_crisis_with_its_crisis_answer_stored_keeps_family_from_the_event() -> None:
    # FR-27: the crisis's family answer is keyed by the crisis event, not by a regular event.
    state = _step(
        _money(_continue(_money(_at(_setup(), ADULT - 1), current=-50000)), current=-50000),
        "ask_family",
    )
    answers = section(state, CreditSection).family_answers
    assert answers and isinstance(answers[-1], FamilyAnswer) and answers[-1].source == "E-130"


def test_crisis_steps_make_no_choice_record() -> None:
    from app.shared.engine.choices import ChoicesSection

    state = _opened(10)
    before = section(state, ChoicesSection)
    after = _step(state, "ignore")
    assert section(after, ChoicesSection) == before


def test_ignoring_every_crisis_on_test_v1_ends_in_a_loss() -> None:
    """Story 7.7 (FR-41): a played test-v1 life that ignores every crisis while the current
    account stays below 0, so months 59 and 60 hold the same trigger, ends in a loss."""
    content = load_content(CONTENT_ROOT, EFFECTS)
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="test-v1"
    )
    start = StartAction(type="start", life_goal="save_big", library_version="test-v1")
    state = apply(state, start, content, SEED, KERNEL)
    state = _act(state, LOOK, content)
    state = _act(state, {"type": "gift_choice", "option": 0}, content)
    state = _money(state, current=-200000, savings=0)
    crises = 0
    for _ in range(200):
        core = section(state, GameCore)
        if core.status != "active":
            break
        shown = _view(state, content)
        pending = shown.pending
        if pending == "crisis_step":
            crises += 1
            state = _act(state, {"type": "crisis_choice", "option": "ignore"}, content)
        elif pending == "event" and shown.event is None:
            # The card warning (Story 7.6) is the month's event too.
            state = _act(state, {"type": "answer_card_warning", "option": "nothing"}, content)
        elif pending == "event":
            free = [o.option for o in shown.event.options if not o.locked and o.action is None]
            state = _act(state, {"type": "event_choice", "option": free[0]}, content)
        elif pending != "none":
            pytest.fail(f"unexpected pending {pending}")
        else:
            state = _continue(state, content)
    assert crises > 0
    ending = _view(state, content).year
    assert ending is not None and ending.ending is not None
    assert ending.ending.kind == "loss"


def test_the_crisis_option_list_order_is_the_fixed_lists() -> None:
    assert crisis_month.CRISIS_STEPS_MAX == 3
    state = _money(_at(_setup(), ADULT - 1), current=-5000)
    state = _continue(_card(state, use_on=True))
    offered = _offered(state)
    assert offered == sorted(offered, key=list(crisis_month.CRISIS_OPTION_IDS).index)
    assert offered[-1] == "ignore"


def test_a_due_crisis_with_no_run_and_no_stored_event_shows_no_step() -> None:
    # Only the triggers' record (no run, no `selection.crisis`): the month isn't a crisis.
    state = _at(_setup(), 10)
    state = with_section(state, TriggersSection(crisis=CrisisMonth(month=10, true=("below_zero",))))
    assert run_for(state, 10) is None and crisis_item(state, 10) is None
    shown = _view(state)
    assert shown.pending == "none" and shown.crisis.step is None


@pytest.mark.parametrize("month", [40, LAST_MONTH])
def test_the_credit_seed_rules_ignore_an_open_crisis(month: int) -> None:
    """Review of PR #453: «nesten-18»'s rule (`keeps_a_job`) and «i-gjeld»'s ignore an open
    crisis, also in the stop month, so a seeded life never stops on a crisis step."""
    shown = SimpleNamespace(status="active", calendar=SimpleNamespace(month=month))
    shown.pending = "crisis_step"
    ignore = {"type": "crisis_choice", "option": "ignore"}
    assert keeps_a_job("save_big", LAST_MONTH)(shown) == ignore
    assert into_debt("save_big")(shown) == ignore
