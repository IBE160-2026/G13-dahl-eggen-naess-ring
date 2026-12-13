"""The built kernel against its golden files (AD-21, AD-5).

- `kernel_order.txt` lists every registration with its order and owner. A PR that
  adds a registration updates it: `uv run python -m tests.test_kernel` rewrites both.
- `state_schema.json` is the composed state document's JSON schema with its
  `STATE_SCHEMA`. A new field with a default reads every stored document as before, so
  it needs no `STATE_SCHEMA` step: rewrite the file (AD-21). Any other change to the
  composed shape (a renamed, removed or retyped field, or a new one with no default)
  needs `STATE_SCHEMA` raised and an upgrade step in `shared/engine/state.py`, then the
  file rewritten.
"""

import dataclasses
import json
import uuid
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from app.features.belongings.engine.section import BelongingsSection, OwnedMoped
from app.features.credit.engine.crisis import snapshot
from app.features.credit.engine.section import (
    Card,
    CardBill,
    CardPayment,
    ConsumerLoan,
    CreditSection,
    CrisisRun,
    FamilyAnswer,
    FamilyLoan,
    PaymentPlan,
)
from app.features.money.engine.section import MoneySection
from app.features.phone.engine.options import option_state
from app.features.work.engine.section import (
    ExtraShifts,
    Job,
    ShiftOffer,
    WageRecord,
    WorkOffer,
    WorkSection,
)
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.content_model import ContentSet, EffectRef, LibraryVersion
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws, DrawStore, pengegave_key
from app.shared.engine.facts import DERIVED_FLAGS, merged_facts
from app.shared.engine.follow_ups import FollowUpsSection, first_active_from
from app.shared.engine.kernel import Kernel
from app.shared.engine.ledger import Balance, LedgerSection, open_month
from app.shared.engine.pipeline import apply, check_sections
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import (
    ArrivedMessage,
    MessagesSection,
    SelectionSection,
    StoredItem,
    open_event,
)
from app.shared.engine.state import (
    STATE_SCHEMA,
    UPGRADES,
    GameCore,
    new_state,
    section,
    with_section,
)
from app.shared.engine.triggers import CrisisMonth, TriggersSection
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import (
    FAMILY_EVENT_ID,
    config,
    content_set,
    crisis_content_set,
    family_content_set,
    gift_moped_message,
    offer_message,
    open_option,
    with_event,
)
from app.shared.tests.engine_fixtures import library as fixture_library

HERE = Path(__file__).resolve().parent
ORDER = HERE / "kernel_order.txt"
SCHEMA = HERE / "state_schema.json"


def order_text(kernel: Kernel) -> str:
    return "\n".join(kernel.order_lines()) + "\n"


def schema_text(kernel: Kernel) -> str:
    data = {"state_schema": STATE_SCHEMA, "schema": kernel.state_type.model_json_schema()}
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def test_kernel_order_matches_the_golden_file() -> None:
    assert ORDER.read_text(encoding="utf-8") == order_text(build_kernel()), (
        "kernel_order.txt is stale: run `uv run python -m tests.test_kernel`"
    )


def test_every_ordered_registration_point_is_in_the_golden_listing() -> None:
    """A new kernel field whose entries carry an `order` must be added to `order_lines()`,
    or its run order would change unseen (AD-21; carried over from Story 1.7's check)."""
    kernel = build_kernel()
    listed = {
        "sections",
        "start_hooks",
        "facts",
        "on_account_deleted",
        "daily_jobs",
        "sign_up_guards",
        "on_action",
        "extra_locks",
        "month_steps",
        "continue_guards",
        "selection_proposers",
        "upcoming_providers",
        "crisis_option_providers",
        "after_action_hooks",
        "rows",
    }
    ordered = {
        field.name
        for field in dataclasses.fields(kernel)
        if isinstance(getattr(kernel, field.name), tuple)
        and any(hasattr(entry, "order") for entry in getattr(kernel, field.name))
    }
    assert ordered <= listed


def test_state_schema_matches_the_golden_file() -> None:
    golden = json.loads(SCHEMA.read_text(encoding="utf-8"))
    current = json.loads(schema_text(build_kernel()))
    assert golden["schema"] == current["schema"] or golden["state_schema"] < STATE_SCHEMA, (
        "the composed state changed: a new field with a default needs no STATE_SCHEMA step, "
        "so run `uv run python -m tests.test_kernel`; any other shape change needs "
        "STATE_SCHEMA raised and an upgrade in shared/engine/state.py first"
    )
    assert golden == current, "state_schema.json is stale: run `uv run python -m tests.test_kernel`"


def test_one_upgrade_step_per_schema_version() -> None:
    assert len(UPGRADES) == STATE_SCHEMA - 1


def test_every_start_hook_writes_only_its_owners_section() -> None:
    kernel = build_kernel()
    content = content_set()
    action = StartAction(type="start", life_goal="save_big", library_version="v1")
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = open_month(state, 1)  # as the pipeline does before the hooks (AD-9)
    for hook in kernel.start_hooks:
        ctx = KernelContext(
            content=content.libraries["v1"],
            config=content.configs["v1"],
            facts=merged_facts(state, kernel),
            draws=Draws(seed=7),
            effects=kernel.effects,
        )
        after = hook.on_start(state, action, ctx)
        check_sections(kernel, state, after, hook.owner)
        state = after


# One valid action per slice member, applied to a started state (AD-21), after the
# actions listed before it: the gift comes after the look (Story 2.4), and an event
# choice after the gift, with the month's event stored (Story 2.5; E-006's first option
# runs three effects: money, a monthly cost and a flag).
LOOK = {"type": "avatar_choice", "look": "look-1"}
# A gift of 30 000 (pre-drawn) spent on the gaming PC leaves 11 505 on the current account.
GIFT = 30000
PC = {"type": "gift_choice", "option": 6}
SAVE_ALL = {"type": "gift_choice", "option": 0}
BUY_USED = {"type": "buy_moped", "model": "used"}
BSU_DEPOSIT = {"type": "bsu_deposit", "amount": 2000}
TAKE_PART_TIME = {"type": "take_job", "option": "part_time_job"}
PLACE_CAFE = {"type": "place_activity", "activity": "A-005", "plan_version": 0}
HANDLER_ACTIONS: dict[str, tuple[list[dict[str, object]], dict[str, object]]] = {
    "avatar_choice": ([], LOOK),
    "gift_choice": ([LOOK], {"type": "gift_choice", "option": 0}),
    "event_choice": ([LOOK, PC], {"type": "event_choice", "option": 0}),
    "transfer": ([LOOK, PC], {"type": "transfer", "source": "current", "amount": 5000}),
    # Story 3.2: a BSU deposit, and a withdrawal after one.
    "bsu_deposit": ([LOOK, PC], BSU_DEPOSIT),
    "bsu_withdraw": ([LOOK, PC, BSU_DEPOSIT], {"type": "bsu_withdraw"}),
    # Story 3.3: a spending level for next month, and a stop of the cost E-001's first
    # option started (choice 2, no binding).
    "set_spending_level": ([LOOK, PC], {"type": "set_spending_level", "level": "high"}),
    "stop_cost": (
        [LOOK, PC, {"type": "event_choice", "option": 0}],
        {"type": "stop_cost", "cost": "choice:2"},
    ),
    # Story 6.3: the part-time job in month 3, and quitting it.
    "take_job": ([LOOK, PC], TAKE_PART_TIME),
    "quit_job": (
        [LOOK, PC, TAKE_PART_TIME],
        {"type": "quit_job"},
    ),
    # Story 5.4: a prepared consumer loan item (no price, open from month 37 for every goal);
    # a job is taken with `take_job` (Story 6.3), the card with `take_card` (Story 7.1) and
    # the moped with `buy_moped` (Story 8.3).
    "take_option": ([LOOK, PC], {"type": "take_option", "option": "consumer_loan"}),
    # Story 8.3: a used moped in month 13 (the gift all saved pays its 11 645 kr), and
    # selling it.
    "buy_moped": ([LOOK, SAVE_ALL], BUY_USED),
    "sell_moped": ([LOOK, SAVE_ALL, BUY_USED], {"type": "sell_moped"}),
    # Story 8.4: the gift moped in month 13, with its offer M-081 arrived that month.
    "take_gift_moped": ([LOOK, SAVE_ALL], {"type": "take_gift_moped"}),
    # Story 8.5: borrowing the car from next month, with the car licence held.
    "borrow_car": ([LOOK, SAVE_ALL], {"type": "borrow_car", "borrow": True}),
    # Story 6.1: the month plan's actions: place, remove the one placed, and repeat last
    # month's in the next month.
    "place_activity": ([LOOK, PC], PLACE_CAFE),
    "remove_activity": (
        [LOOK, PC, PLACE_CAFE],
        {"type": "remove_activity", "slot": 1, "plan_version": 1},
    ),
    "repeat_plan": ([LOOK, PC, PLACE_CAFE], {"type": "repeat_plan", "plan_version": 0}),
    # Story 6.6: asking for more hours with the part-time job taken; answering a prepared
    # hours offer; ending prepared extra shifts (they start next month, so they go).
    "ask_hours": ([LOOK, PC, TAKE_PART_TIME], {"type": "ask_hours", "direction": "more"}),
    "answer_work_offer": (
        [LOOK, PC, TAKE_PART_TIME],
        {"type": "answer_work_offer", "offer": "hours", "answer": "yes"},
    ),
    "end_extra_shifts": ([LOOK, PC, TAKE_PART_TIME], {"type": "end_extra_shifts"}),
    # Story 6.7: placing a prepared one-off shift with a prepared job running in month 1.
    "place_shift": (
        [LOOK, PC],
        {"type": "place_shift", "shift": "evening_shift", "plan_version": 0},
    ),
    # Story 7.1: the card in month 37 with a steady wage, and a payment change and an
    # extra payment on a card that owes 1 000 kr (`PREPARED_STATE`).
    "take_card": ([LOOK, PC], {"type": "take_card", "payment": {"mode": "full"}}),
    "set_card_payment": ([LOOK, PC], {"type": "set_card_payment", "payment": {"mode": "minimum"}}),
    "pay_card": ([LOOK, PC], {"type": "pay_card", "amount": 100}),
    "set_card_use": ([LOOK, PC], {"type": "set_card_use", "on": True}),
    "answer_card_warning": ([LOOK, PC], {"type": "answer_card_warning", "option": "pay_full"}),
    # Story 7.4: asking family in the fixtures' family event, and paying 100 kr of a family
    # loan back (`PREPARED_STATE`).
    "ask_family": ([LOOK, PC], {"type": "ask_family", "option": 2}),
    "pay_family_loan": ([LOOK, PC], {"type": "pay_family_loan", "amount": 100}),
    # Story 7.3: a consumer loan of 5 000 kr in month 37 with a steady wage, and paying
    # 100 kr of a running one back (`PREPARED_STATE`).
    "take_loan": ([LOOK, PC], {"type": "take_loan", "amount": 5000, "term": 12}),
    "pay_loan": ([LOOK, PC], {"type": "pay_loan", "amount": 100}),
    # Story 7.7: ignoring an open crisis (`PREPARED_STATE`).
    "crisis_choice": ([LOOK, PC], {"type": "crisis_choice", "option": "ignore"}),
    # Story 7.8: paying 100 kr of a running payment plan back (`PREPARED_STATE`).
    "pay_payment_plan": ([LOOK, PC], {"type": "pay_payment_plan", "amount": 100}),
    # Story 9.5: pinning the moped licence, before it opens, as the savings target.
    "pin_savings_target": ([LOOK, PC], {"type": "pin_savings_target", "target": "moped_licence"}),
}
# A transfer to savings after the gift, so the month loop below credits interest.
TO_SAVINGS = {"type": "transfer", "source": "current", "amount": 5000}
PREPARED_EVENT = {"event_choice": "E-006", "ask_family": FAMILY_EVENT_ID}
# The month's event stored before the earlier actions, for a member that needs it chosen.
PREPARED_BEFORE = {"stop_cost": "E-001"}
# The open month moved on after the earlier actions, for a member that needs it: a cost
# runs from the month after the choice that started it (Story 3.3).
PREPARED_MONTH = {"stop_cost": 2, "take_option": 37, "repeat_plan": 2}
# The open month moved on before the earlier actions: the part-time job opens in month 3
# (FR-18, Story 6.3).
PREPARED_MONTH_BEFORE = {
    "take_job": 3,
    "quit_job": 3,
    "buy_moped": 13,
    "sell_moped": 13,
    "take_gift_moped": 13,
    "ask_hours": 3,
    "answer_work_offer": 3,
    "end_extra_shifts": 3,
}


def _with_work(state: BaseModel, **update: Any) -> BaseModel:
    return with_section(state, section(state, WorkSection).model_copy(update=update))


# The work a member needs after the earlier actions (Story 6.6): month 3's hours offer, or
# extra shifts from month 4.
HOURS_OFFER = WorkOffer(
    month=3,
    kind="hours",
    direction="more",
    weekly_hours=Decimal(12),
    extra_hours=Decimal(2),
)
SHIFTS = ExtraShifts(start_month=4, end_month=6, hours=Decimal(2), offered_month=3)
PREPARED_WORK = {
    "answer_work_offer": {"offers": (HOURS_OFFER,)},
    "end_extra_shifts": {"extra_shifts": (SHIFTS,)},
    # Story 6.7: a job running in month 1 and a shift offered then.
    "place_shift": {
        "jobs": (
            Job(option="part_time_job", weekly_hours=Decimal(10), start_month=1, choice_seq=0),
        ),
        "shift_offers": (ShiftOffer(month=1, shift="evening_shift", hours=Decimal(4)),),
    },
}
# The content a member needs beyond the fixtures': an open option to take (Story 5.4), and
# the moped's item with no condition, so no licence is needed (Story 8.3).
LOAN = open_option("consumer_loan", "one_at_a_time", held_flag="has_consumer_loan")
MOPED = open_option("moped", "one_at_a_time", held_flag="owns_moped")


def _with_gift_offer(library: LibraryVersion) -> LibraryVersion:
    """The library with the gift moped's offer M-081 (Story 8.4)."""
    return library.model_copy(
        update={"messages": {**library.messages, "M-081": gift_moped_message()}}
    )


PREPARED_CONTENT = {
    "ask_family": family_content_set,
    "crisis_choice": crisis_content_set,
    "take_option": lambda: ContentSet(
        configs={"v1": config()},
        libraries={"v1": fixture_library(options={"consumer_loan": LOAN})},
    ),
    "buy_moped": lambda: ContentSet(
        configs={"v1": config()},
        libraries={"v1": fixture_library(options={"moped": MOPED})},
    ),
    "sell_moped": lambda: ContentSet(
        configs={"v1": config()},
        libraries={"v1": fixture_library(options={"moped": MOPED})},
    ),
    # Story 9.5: the moped licence's item, a target with a price.
    "pin_savings_target": lambda: ContentSet(
        configs={"v1": config()},
        libraries={"v1": fixture_library(options={"moped_licence": open_option("moped_licence")})},
    ),
    # Story 8.4: the moped's item and the gift's offer.
    "take_gift_moped": lambda: ContentSet(
        configs={"v1": config()},
        libraries={"v1": _with_gift_offer(fixture_library(options={"moped": MOPED}))},
    ),
}
EVENT_FIRST = {"type": "event_choice", "option": 0}


def _gift_arrived(state: BaseModel) -> BaseModel:
    """The gift moped's offer M-081 arrived in the open month (Story 8.4)."""
    month = section(state, GameCore).current_month
    stored = section(state, MessagesSection)
    arrived = ArrivedMessage(id="M-081", version=1, month=month)
    return with_section(state, stored.model_copy(update={"arrived": [*stored.arrived, arrived]}))


def _card_month(state: BaseModel, *, card: bool) -> BaseModel:
    """Month 37 with a wage in months 35-37 (a steady wage, rule 8), 5 000 kr on the
    current account, and with `card` a card taken in month 37 that owes 1 000 kr."""
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": 37}))
    wages = tuple(WageRecord(month=m, amount=8000) for m in (35, 36, 37))
    state = with_section(state, WorkSection(wages=wages))
    book = section(state, LedgerSection)
    current = Balance(amount=5000, parts={"system:wage": 5000})
    owed = Balance(amount=1000, parts={"system:card_interest": 1000}) if card else Balance()
    state = with_section(state, book.model_copy(update={"current": current, "card": owed}))
    if card:
        taken = Card(taken_month=37, limit=10000, payment=CardPayment(mode="full"), choice_seq=1)
        state = with_section(state, CreditSection(card=taken))
    return state


def _warning_month(state: BaseModel) -> BaseModel:
    """`_card_month` with the card taken in month 36 on the minimum, month 37's bill not
    paid in full and its card warning the open month's event (Story 7.6)."""
    state = _card_month(state, card=True)
    credit = section(state, CreditSection)
    assert credit.card is not None
    card = credit.card.model_copy(
        update={"taken_month": 36, "payment": CardPayment(mode="minimum")}
    )
    bill = CardBill(
        month=37, balance=1000, interest=19, minimum=300, due=300, paid=300, missed=False
    )
    state = with_section(state, CreditSection(card=card, bills=(bill,)))
    warning = StoredItem(id="card_warning", version=1)
    return with_section(state, SelectionSection(month=37, event=warning))


def _family_loan(state: BaseModel) -> BaseModel:
    """A family loan of 1 000 kr taken in month 1, paid back over 2 months (Story 7.4)."""
    book = section(state, LedgerSection)
    owed = Balance(amount=1000, parts={"choice:1": 1000})
    state = with_section(state, book.model_copy(update={"family_loan": owed}))
    loan = FamilyLoan(taken_month=1, amount=1000, instalments=(500, 500))
    return with_section(state, CreditSection(family_loan=loan))


def _family_answer(state: BaseModel) -> BaseModel:
    """The fixtures' family event open with a stored loan answer, so the `family_help`
    effect has money to move (since #418 no action applies the effect: `ask_family` moves
    the money itself, so only this table test calls the handler)."""
    month = section(state, GameCore).current_month
    state = with_event(state, FAMILY_EVENT_ID)
    answer = FamilyAnswer(
        month=month, source=FAMILY_EVENT_ID, need=500, months=2, kind="lend_all", amount=500
    )
    return with_section(state, CreditSection(family_answers=(answer,)))


def _consumer_loan(state: BaseModel) -> BaseModel:
    """Month 37 (`_card_month` with no card) with a consumer loan of 5 000 kr taken in
    month 37 (Story 7.3)."""
    state = _card_month(state, card=False)
    book = section(state, LedgerSection)
    owed = Balance(amount=5000, parts={"choice:1": 5000})
    state = with_section(state, book.model_copy(update={"consumer_loan": owed}))
    loan = ConsumerLoan(taken_month=37, amount=5000, term=12, payment=451, choice_seq=1)
    return with_section(state, CreditSection(loan=loan))


def _payment_plan(state: BaseModel) -> BaseModel:
    """Month 37 (`_card_month` with the card) with a payment plan of 1 000 kr taken in month
    36 (Story 7.8)."""
    state = _card_month(state, card=True)
    book = section(state, LedgerSection)
    owed = Balance(amount=1000, parts={"system:card_interest": 1000})
    state = with_section(state, book.model_copy(update={"card": Balance(), "payment_plan": owed}))
    plan = PaymentPlan(taken_month=36, amount=1000, term=12, payment=94)
    credit = section(state, CreditSection)
    return with_section(state, credit.model_copy(update={"plan": plan}))


def _crisis_open(state: BaseModel) -> BaseModel:
    """The open month a crisis month (below zero) with its crisis event E-130 stored and its
    run open (Story 7.7)."""
    month = section(state, GameCore).current_month
    book = section(state, LedgerSection)
    state = with_section(state, book.model_copy(update={"current": Balance(amount=-500)}))
    state = with_section(
        state, TriggersSection(crisis=CrisisMonth(month=month, true=("below_zero",)))
    )
    run = CrisisRun(month=month, start=snapshot(state))
    state = with_section(state, section(state, CreditSection).model_copy(update={"crises": (run,)}))
    crisis = StoredItem(id="E-130", version=1)
    return with_section(state, SelectionSection(month=month, crisis=crisis))


# The state a member needs after the earlier actions (Story 7.1).
PREPARED_STATE = {
    "crisis_choice": _crisis_open,
    "take_card": lambda state: _card_month(state, card=False),
    "set_card_payment": lambda state: _card_month(state, card=True),
    "pay_card": lambda state: _card_month(state, card=True),
    "set_card_use": lambda state: _card_month(state, card=True),
    "answer_card_warning": _warning_month,
    "pay_family_loan": _family_loan,
    "take_loan": lambda state: _card_month(state, card=False),
    "pay_loan": _consumer_loan,
    "pay_payment_plan": _payment_plan,
    "take_gift_moped": _gift_arrived,
    "borrow_car": lambda state: with_section(
        state, BelongingsSection(car_licence_month=37, car_licence_gift=True)
    ),
}


def _started(kernel: Kernel, content: ContentSet) -> BaseModel:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": GIFT}))
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    return apply(state, start, content, 7, kernel)


def test_every_action_handler_writes_only_its_owners_section() -> None:
    kernel = build_kernel()
    handled = [a for a in kernel.actions if a.handler is not None]
    assert sorted(a.type for a in handled) == sorted(HANDLER_ACTIONS)
    for registration in handled:
        content = PREPARED_CONTENT.get(registration.type, content_set)()
        state = _started(kernel, content)
        before, member = HANDLER_ACTIONS[registration.type]
        if registration.type in PREPARED_BEFORE:
            state = with_event(state, PREPARED_BEFORE[registration.type])
        if registration.type in PREPARED_MONTH_BEFORE:
            core = section(state, GameCore)
            month = PREPARED_MONTH_BEFORE[registration.type]
            state = with_section(state, core.model_copy(update={"current_month": month}))
        for earlier in before:
            model = next(a.model for a in kernel.actions if a.type == earlier["type"])
            state = apply(state, model.model_validate(earlier), content, 7, kernel)
        if registration.type in PREPARED_EVENT:
            state = with_event(state, PREPARED_EVENT[registration.type])
        if registration.type in PREPARED_MONTH:
            core = section(state, GameCore)
            month = PREPARED_MONTH[registration.type]
            state = with_section(state, core.model_copy(update={"current_month": month}))
        if registration.type in PREPARED_WORK:
            state = _with_work(state, **PREPARED_WORK[registration.type])
        if registration.type in PREPARED_STATE:
            state = PREPARED_STATE[registration.type](state)
        action = registration.model.model_validate(member)
        ctx = KernelContext(
            content=content.libraries["v1"],
            config=content.configs["v1"],
            facts=merged_facts(state, kernel),
            draws=Draws(seed=7),
            effects=kernel.effects,
        )
        assert registration.handler is not None
        after = registration.handler(state, action, ctx)
        check_sections(kernel, state, after, registration.owner)
        assert after != state


def test_every_effect_handler_writes_only_its_owners_section() -> None:
    """Every effect of the fixtures' regular events, one after another, on a state past
    the gift: each kind's `apply` writes only its owner's section (AD-21). Story 6.6's
    `extra_shifts` is in no fixture event (Epic 8's content uses it): it runs with a
    part-time job held. Story 8.2's `licence` is only an open option's effect in v1 (the
    fixtures have no moped licence item), so it is added as v1's item writes it."""
    kernel = build_kernel()
    content = content_set()
    library = content.libraries["v1"]
    state = _started(kernel, content)
    for earlier in (LOOK, PC):
        model = next(a.model for a in kernel.actions if a.type == earlier["type"])
        state = apply(state, model.model_validate(earlier), content, 7, kernel)
    refs = [
        ref
        for event in library.regular_events
        for option in event.options
        for ref in option.effects
    ]
    refs.append(EffectRef(kind="extra_shifts"))
    state = _with_work(
        state,
        jobs=(Job(option="part_time_job", weekly_hours=Decimal(10), start_month=1, choice_seq=1),),
    )
    refs.append(EffectRef.model_validate({"kind": "licence", "licence": "moped"}))
    # Story 7.4: family help moves the stored answer's money, so one is prepared first.
    refs.append(EffectRef.model_validate({"kind": "family_help", "amount": 500, "months": 2}))
    # Story 7.7: the crisis options' own kinds have their test below.
    kinds = {ref.kind for ref in refs} | set(CRISIS_EFFECTS)
    assert kinds == {h.kind for h in kernel.effect_handlers}
    ctx = KernelContext(
        content=library,
        config=content.configs["v1"],
        facts=merged_facts(state, kernel),
        draws=Draws(seed=7),
        effects=kernel.effects,
    )
    first = state
    for ref in refs:
        handler = kernel.effect_table[ref.kind]
        params = handler.param_model.model_validate(ref.params)
        if ref.kind == "family_help":
            state = _family_answer(state)
        after = handler.apply(state, params, "choice:1", ctx)
        check_sections(kernel, state, after, handler.owner)
        state = after
    assert state != first


def _moped(state: BaseModel) -> BaseModel:
    moped = OwnedMoped(model="used", start_value=11645, got_month=1, choice_seq=1)
    return with_section(state, BelongingsSection(moped=moped))


def _bsu(state: BaseModel) -> BaseModel:
    kernel = build_kernel()
    model = next(a.model for a in kernel.actions if a.type == "bsu_deposit")
    return apply(state, model.model_validate(BSU_DEPOSIT), content_set(), 7, kernel)


def _no_job_month_3(state: BaseModel) -> BaseModel:
    core = section(state, GameCore)
    return with_section(state, core.model_copy(update={"current_month": 3}))


# Story 7.7: each crisis option's own effect kind, its params, and the state it needs: the
# moped owned, a BSU with money, month 3 with no job (the part-time job opens then).
CRISIS_EFFECTS: dict[str, tuple[dict[str, object], Any]] = {
    "crisis_sell": ({}, _moped),
    "crisis_withdraw_bsu": ({}, _bsu),
    "crisis_lower_spending": ({}, lambda state: state),
    "crisis_take_job": ({"option": "part_time_job"}, _no_job_month_3),
}


@pytest.mark.parametrize("kind", sorted(CRISIS_EFFECTS))
def test_every_crisis_option_effect_writes_only_its_owners_section(kind: str) -> None:
    """Story 7.7: the crisis options' effects (applied only by `crisis_choice`) write only
    their owner's section (AD-21)."""
    kernel = build_kernel()
    content = content_set()
    state = _started(kernel, content)
    for earlier in (LOOK, PC):
        model = next(a.model for a in kernel.actions if a.type == earlier["type"])
        state = apply(state, model.model_validate(earlier), content, 7, kernel)
    params, prepare = CRISIS_EFFECTS[kind]
    state = prepare(state)
    handler = kernel.effect_table[kind]
    ctx = _context(kernel, content, state)
    model = handler.param_model.model_validate(params)
    assert handler.possible(state, model, ctx)
    after = handler.apply(state, model, "system:transfer", ctx)
    check_sections(kernel, state, after, handler.owner)
    assert after != state


def _context(kernel: Kernel, content: ContentSet, state: BaseModel) -> KernelContext:
    return KernelContext(
        content=content.libraries["v1"],
        config=content.configs["v1"],
        facts=merged_facts(state, kernel),
        draws=Draws(seed=7),
        effects=kernel.effects,
    )


def test_every_month_step_guard_and_proposer_keeps_to_its_own_section() -> None:
    """The month loop's registrations over the worked examples (AD-21): each month-step
    handler writes only its owner's section and the kernel's open ones, at every month of
    a run to month 13; a guard or a proposer reads the state and changes nothing."""
    kernel = build_kernel()
    content = content_set()
    state = _started(kernel, content)
    for earlier in (LOOK, PC, TO_SAVINGS):
        model = next(a.model for a in kernel.actions if a.type == earlier["type"])
        state = apply(state, model.model_validate(earlier), content, 7, kernel)
    while section(state, GameCore).current_month < 13:
        month = section(state, GameCore).current_month
        for step in kernel.month_steps:
            after = step.run(state, _context(kernel, content, state), month)
            check_sections(kernel, state, after, step.owner)
        frozen = state.model_dump()
        for guard in kernel.continue_guards:
            guard.guard(state, _context(kernel, content, state))
        for proposer in kernel.selection_proposers:
            proposer.propose(state, _context(kernel, content, state), month)
        assert state.model_dump() == frozen
        if open_event(state) is not None:
            # The month's drawn event, answered with its first option.
            event_choice = next(a.model for a in kernel.actions if a.type == "event_choice")
            state = apply(state, event_choice.model_validate(EVENT_FIRST), content, 7, kernel)
        state = apply(state, ContinueAction(type="continue", plan_version=0), content, 7, kernel)


def test_derived_flags_match_the_librarys_derived_flags() -> None:
    """Every `derived: true` flag in the real `lists.yaml` has a declared boolean fact in
    `DERIVED_FLAGS`, and no other (AD-16)."""
    kernel = build_kernel()
    content = load_content(CONTENT_ROOT, kernel.effect_table)
    for library in content.libraries.values():
        derived = {flag.name for flag in library.lists.flags if flag.derived}
        assert set(DERIVED_FLAGS) == derived, library.name


def test_spending_at_18_is_a_share_of_the_wage_in_the_whole_kernel() -> None:
    """Story 6.3's I/O matrix, the spending row, through every slice: the part-time job
    taken in month 36 pays 10 h at 18 in month 37 (8 452 kr, `system:wage`), and normal
    spending takes round(0.75 × 8 452) = 6 339 kr of it (rule 16 reads `wage_after_tax`)."""
    kernel = build_kernel()
    content = content_set()
    state = _started(kernel, content)
    for earlier in (LOOK, PC):
        model = next(a.model for a in kernel.actions if a.type == earlier["type"])
        state = apply(state, model.model_validate(earlier), content, 7, kernel)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": 36}))
    book = section(state, LedgerSection)
    state = with_section(state, book.model_copy(update={"month": 36}))
    take = next(a.model for a in kernel.actions if a.type == "take_job")
    state = apply(state, take.model_validate(TAKE_PART_TIME), content, 7, kernel)
    if open_event(state) is not None:
        event_choice = next(a.model for a in kernel.actions if a.type == "event_choice")
        state = apply(state, event_choice.model_validate(EVENT_FIRST), content, 7, kernel)
    plan = section(state, GameCore).plan_version
    month37 = apply(state, ContinueAction(type="continue", plan_version=plan), content, 7, kernel)
    wages = [e.amount for e in section(month37, LedgerSection).entries if e.cause == "system:wage"]
    assert wages == [8452]
    spent = section(month37, MoneySection).spent
    assert spent is not None and (spent.month, spent.level, spent.amount) == (37, "normal", 6339)
    assert merged_facts(month37, kernel)["wage_after_tax"] == 8452


def test_uj_4_spending_is_a_share_of_the_wage_after_tax_in_the_whole_kernel() -> None:
    """Story 6.5's I/O matrix, UJ-4 W+6, through every slice: year 4's wages to month 46
    are 92 970 kr, and month 47 pays 16 903 kr (20 h a week at 18). The tax step charges
    2 556 kr under `system:tax` (flow class `tax`), so the wage after tax is 14 347 kr and
    low spending takes round(0.60 × 14 347) = 8 608 kr of it (rule 16), not a share of the
    gross wage."""
    kernel = build_kernel()
    content = content_set()
    state = _started(kernel, content)
    for earlier in (LOOK, PC):
        model = next(a.model for a in kernel.actions if a.type == earlier["type"])
        state = apply(state, model.model_validate(earlier), content, 7, kernel)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": 46}))
    book = section(state, LedgerSection)
    state = with_section(state, book.model_copy(update={"month": 46}))
    paid = tuple(
        WageRecord(month=m, amount=9297, paid_twelfths=Decimal(520)) for m in range(37, 47)
    )
    job = Job(option="part_time_job", weekly_hours=Decimal(20), start_month=47, choice_seq=0)
    work = section(state, WorkSection).model_copy(update={"wages": paid, "jobs": (job,)})
    state = with_section(state, work)
    money = section(state, MoneySection)
    low = money.spending.model_copy(update={"level": "low"})
    state = with_section(state, money.model_copy(update={"spending": low}))
    if open_event(state) is not None:
        event_choice = next(a.model for a in kernel.actions if a.type == "event_choice")
        state = apply(state, event_choice.model_validate(EVENT_FIRST), content, 7, kernel)
    plan = section(state, GameCore).plan_version
    month47 = apply(state, ContinueAction(type="continue", plan_version=plan), content, 7, kernel)
    entries = section(month47, LedgerSection).entries
    assert [e.amount for e in entries if e.cause == "system:wage"] == [16_903]
    taxes = [(e.flow_class, e.part, e.amount) for e in entries if e.cause == "system:tax"]
    assert taxes == [("tax", "tax", 2556)]
    facts = merged_facts(month47, kernel)
    assert (facts["wage_after_tax"], facts["tax_this_year"]) == (14_347, 2556)
    spent = section(month47, MoneySection).spent
    assert spent is not None and (spent.month, spent.level, spent.amount) == (47, "low", 8608)
    # «Hva gikk pengene til?» on Hjem shows the month's tax first, as money out.
    shown = view(month47, content, kernel, nickname="Ola", start_versions=("v1", "v1"))
    assert shown.hub is not None
    tax_row = shown.hub.month_summary[0]
    assert (tax_row.id, tax_row.amount, tax_row.key) == ("work.tax", -2556, "out")


def test_a_held_job_marks_its_item_taken_and_the_full_time_offer_stays_open() -> None:
    """Story 6.3 with Story 5.4's open options: a job taken with `take_job` turns its item's
    held flag true, so the part-time job reads `taken` and isn't offered or takeable again
    (5.4's deferral), while the full-time job, held by `has_full_time_job`, stays open to a
    part-time worker until it is taken too."""
    kernel = build_kernel()
    items = {
        "part_time_job": open_option("part_time_job", "one_at_a_time", held_flag="has_job"),
        "full_time_job": open_option(
            "full_time_job", "one_at_a_time", held_flag="has_full_time_job"
        ),
    }
    content = ContentSet(configs={"v1": config()}, libraries={"v1": fixture_library(options=items)})
    library, cfg = content.libraries["v1"], content.configs["v1"]
    state = _started(kernel, content)
    for earlier in (LOOK, PC):
        model = next(a.model for a in kernel.actions if a.type == earlier["type"])
        state = apply(state, model.model_validate(earlier), content, 7, kernel)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": 3}))
    take = next(a.model for a in kernel.actions if a.type == "take_job")

    def status(state: BaseModel, option: str, month: int) -> str | None:
        facts = merged_facts(state, kernel)
        shown = option_state(state, cfg, facts, library.option(option), month)
        return shown.status if shown is not None else None

    assert status(state, "part_time_job", 3) == "available"
    state = apply(state, take.model_validate(TAKE_PART_TIME), content, 7, kernel)
    assert status(state, "part_time_job", 3) == "taken"
    with pytest.raises(ActionRefused) as refused:
        apply(state, take.model_validate(TAKE_PART_TIME), content, 7, kernel)
    assert refused.value.code == "job_held"
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": 54}))
    assert status(state, "full_time_job", 54) == "available"
    full = {"type": "take_job", "option": "full_time_job"}
    state = apply(state, take.model_validate(full), content, 7, kernel)
    assert status(state, "full_time_job", 54) == "taken"


def test_the_summer_offer_arrives_with_a_full_cap_and_keeps_its_text_after_a_quit() -> None:
    """Story 6.4 through every slice (FR-55, rule 10, #123): with a 40 h job filling July's
    173 h cap, M-022 still arrives in month 18 (it has no blocking flag); the job view's
    summer offer is locked with why and taking it is refused. Quitting the job in June makes
    room: the same offer opens and can be taken, and the message keeps the text it arrived
    with."""
    kernel = build_kernel()
    summer_item = open_option(
        "summer_job", "one_at_a_time", held_flag="has_summer_job", held="Du har tatt den."
    )
    lib = fixture_library(options={"summer_job": summer_item})
    offer = offer_message("M-022", "summer_job", sender="boss")
    lib = lib.model_copy(update={"messages": {**lib.messages, offer.id: offer}})
    content = ContentSet(configs={"v1": config()}, libraries={"v1": lib})
    state = _started(kernel, content)
    for earlier in (LOOK, PC):
        model = next(a.model for a in kernel.actions if a.type == earlier["type"])
        state = apply(state, model.model_validate(earlier), content, 7, kernel)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": 17}))
    book = section(state, LedgerSection)
    state = with_section(state, book.model_copy(update={"month": 17}))
    # A 40 h week (Story 6.6's raised hours, prepared) runs through July: 173 h, the cap.
    job = Job(option="part_time_job", weekly_hours=Decimal(40), start_month=10, choice_seq=0)
    state = with_section(state, section(state, WorkSection).model_copy(update={"jobs": (job,)}))
    if open_event(state) is not None:
        event_choice = next(a.model for a in kernel.actions if a.type == "event_choice")
        state = apply(state, event_choice.model_validate(EVENT_FIRST), content, 7, kernel)
    plan = section(state, GameCore).plan_version
    june = apply(state, ContinueAction(type="continue", plan_version=plan), content, 7, kernel)
    assert section(june, GameCore).current_month == 18

    def shown(state: BaseModel) -> tuple[str, str | None]:
        seen = view(state, content, kernel, nickname="Ola", start_versions=("v1", "v1"))
        assert seen.phone is not None and seen.job is not None
        (row,) = [r for r in seen.phone.rows if r.kind == "offer"]
        assert row.option is not None and row.option.option == "summer_job"
        (summer,) = [o for o in seen.job.offers if o.option == "summer_job"]
        return row.text, summer.locked_reason

    text, locked = shown(june)
    assert text == "Tilbud: summer_job."
    assert locked == "Fullt: 173 t."
    take = next(a.model for a in kernel.actions if a.type == "take_job")
    summer = take.model_validate({"type": "take_job", "option": "summer_job"})
    with pytest.raises(ActionRefused) as refused:
        apply(june, summer, content, 7, kernel)
    assert refused.value.code == "invalid_option"
    quit_model = next(a.model for a in kernel.actions if a.type == "quit_job")
    quit = apply(june, quit_model.model_validate({"type": "quit_job"}), content, 7, kernel)
    assert shown(quit) == (text, None)
    taken = apply(quit, summer, content, 7, kernel)
    assert [s.month for s in section(taken, WorkSection).summer_jobs] == [19]
    assert merged_facts(taken, kernel)["has_summer_job"] is True


def _first_open_option(state: BaseModel, content: ContentSet, kernel: Kernel) -> int:
    shown = view(state, content, kernel, nickname="Ola", start_versions=("v1", "v1"))
    return next(option.option for option in shown.event.options if not option.locked)  # type: ignore[attr-defined]


def test_jonas_pays_back_in_the_first_active_month_at_or_after_the_drawn_due_month() -> None:
    """Story 5.5's acceptance on library v1, through every slice: Jonas borrows in month 4
    (E-006, «Låne Jonas pengene»), so the step schedules E-007 at month 5's opening with a
    delay drawn at month 4. E-007 arrives in the first active month at or after the due
    month and never before, and choosing it clears the flag."""
    kernel = build_kernel()
    content = load_content(CONTENT_ROOT, kernel.effect_table)
    content = ContentSet(
        configs={"v1": content.configs["v1"]}, libraries={"v1": content.libraries["v1"]}
    )
    state = _started(kernel, content)
    for earlier in (LOOK, {"type": "gift_choice", "option": 0}):
        model = next(a.model for a in kernel.actions if a.type == earlier["type"])
        state = apply(state, model.model_validate(earlier), content, 7, kernel)
    event_choice = next(a.model for a in kernel.actions if a.type == "event_choice")
    while section(state, GameCore).current_month < 4:
        state = apply(state, ContinueAction(type="continue", plan_version=0), content, 7, kernel)
    state = with_event(state, "E-006")
    state = apply(state, event_choice.model_validate(EVENT_FIRST), content, 7, kernel)
    assert "lent_money_to_jonas" in merged_facts(state, kernel)["content_flags"]  # type: ignore[operator]

    arrived_in = None
    while arrived_in is None and section(state, GameCore).current_month < 30:
        plan = section(state, GameCore).plan_version
        state = apply(state, ContinueAction(type="continue", plan_version=plan), content, 7, kernel)
        month = section(state, GameCore).current_month
        stored = open_event(state)
        if stored is not None and stored.id == "E-007":
            arrived_in = month
            state = apply(state, event_choice.model_validate(EVENT_FIRST), content, 7, kernel)
        elif stored is not None:
            option = _first_open_option(state, content, kernel)
            state = apply(
                state,
                event_choice.model_validate({**EVENT_FIRST, "option": option}),
                content,
                7,
                kernel,
            )

    delay = section(state, DrawStore).values["4:follow_up:delay:E-007"]
    assert 2 <= delay <= 6
    due = 4 + delay
    figures = content.configs["v1"].figures
    assert arrived_in == first_active_from(figures, due)
    (item,) = section(state, FollowUpsSection).items
    assert (item.id, item.opener, item.opened, item.due) == ("E-007", "E-006", 4, due)
    assert (item.status, item.month) == ("arrived", arrived_in)
    assert "lent_money_to_jonas" not in merged_facts(state, kernel)["content_flags"]  # type: ignore[operator]


if __name__ == "__main__":
    kernel = build_kernel()
    ORDER.write_text(order_text(kernel), encoding="utf-8")
    SCHEMA.write_text(schema_text(kernel), encoding="utf-8")
    print(f"wrote {ORDER.name} and {SCHEMA.name}")


def test_placing_an_activity_moves_no_money_and_the_goal_card_reads_after_the_plan() -> None:
    """Story 6.1's first acceptance criterion through every slice: month 20 (4 free
    evenings) with 500 kr, «Kafé med en venn» goes on «Kveld 1» with its cost and effect,
    the total is 129 kr, the bank still shows 500 kr, the goal card is marked «Etter
    planlagte aktiviteter» and the recap says «1 av 4 frie kvelder»."""
    kernel = build_kernel()
    content = content_set()
    state = _started(kernel, content)
    for earlier in (LOOK, PC):
        model = next(a.model for a in kernel.actions if a.type == earlier["type"])
        state = apply(state, model.model_validate(earlier), content, 7, kernel)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": 20}))
    gift = {"system:pengegave": 500}
    book = section(state, LedgerSection)
    update = {
        "month": 20,
        "current": Balance(amount=500, parts=gift),
        "savings": Balance(amount=0),
    }
    state = with_section(state, book.model_copy(update=update))
    place = next(a.model for a in kernel.actions if a.type == "place_activity")
    after = apply(state, place.model_validate(PLACE_CAFE), content, 7, kernel)
    assert section(after, GameCore).plan_version == 1
    assert section(after, LedgerSection) == section(state, LedgerSection)
    shown: Any = view(after, content, kernel, nickname="Ola", start_versions=("v1", "v1"))
    first = shown.plan.evenings[0]
    assert (first.label, first.title) == ("Kveld 1", "Kafé med en venn")
    assert first.meta == "−129 kr · Sosialt +4 · Stress −1"
    assert shown.plan.total_text == "129 kr"
    assert shown.plan.free == 3
    assert shown.bank.accounts[0].amount_text == "500 kr"
    assert shown.bank.life_goal.after_plan == "Etter planlagte aktiviteter"
    assert shown.year.recap is not None
    facts = [(row.label, row.text) for row in shown.year.recap.facts]
    assert ("Planlagt", "1 av 4 frie kvelder") in facts
    stale = place.model_validate(PLACE_CAFE | {"activity": "A-001"})
    with pytest.raises(ActionRefused) as refused:
        apply(after, stale, content, 7, kernel)
    assert refused.value.code == "plan_changed"
