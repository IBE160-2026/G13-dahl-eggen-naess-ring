"""Open options (FR-48, FR-18, FR-45, NFR-7, rule 13, Story 5.4), row by row of the spec's
I/O matrix: `take_option`, the one status, the bank's list, the offer's thread, the offer
proposer's filter and the `experience_bought` fact.

The test kernel has the `phone` slice and a stub slice (a slice's tests never import
another slice, AD-21) that provides the facts the phone reads (`life_goal`, `gift_done`,
the derived flags `has_job` and `owns_moped`) and a `flag_set` effect handler that keeps
the cause it ran under. The library is the engine fixtures', with goal 3's experience as
in v1, its offer message M-040 and, where a row needs it, a prepared option.
"""

import uuid
from types import MappingProxyType
from typing import Any

import pytest
from pydantic import BaseModel

from app.features.phone import contrib
from app.features.phone.engine.messages import propose_offer_messages
from app.features.phone.engine.options import (
    OptionView,
    TakeOptionAction,
    option_state,
    option_view,
    provide_experience_bought,
)
from app.features.phone.engine.view import PhonePart
from app.shared.engine import goals
from app.shared.engine.choices import ChoiceRecord, ChoicesSection, record_choice
from app.shared.engine.content_model import ContentSet, EffectParams, Message
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import ArrivedMessage, MessagesSection, open_event
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import (
    OPEN_OPTIONS,
    config,
    library,
    offer_message,
    open_option,
    with_event,
)

NBSP = " "
PRICE = 60_000


class Stub(BaseModel):
    """The facts the phone reads, and the flags the stub's `flag_set` set, by cause."""

    goal: str | None = "experience"
    gift_done: bool = True
    flags: list[str] = []
    set_by: dict[str, str] = {}


class StubFlagParams(EffectParams):
    flag: str
    text: str


def _apply_flag(state: Any, params: StubFlagParams, cause: str, ctx: Any) -> Any:
    stub = section(state, Stub)
    return with_section(
        state, stub.model_copy(update={"set_by": {**stub.set_by, params.flag: cause}})
    )


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("life_goal", 10, lambda state: section(state, Stub).goal)
    builder.add_fact("gift_done", 11, lambda state: section(state, Stub).gift_done)
    builder.add_fact("has_job", 12, lambda state: "has_job" in section(state, Stub).flags)
    builder.add_fact("owns_moped", 13, lambda state: "owns_moped" in section(state, Stub).flags)
    builder.add_fact(
        "has_summer_job", 14, lambda state: "has_summer_job" in section(state, Stub).flags
    )
    builder.add_fact(
        "has_consumer_loan", 15, lambda state: "has_consumer_loan" in section(state, Stub).flags
    )
    builder.add_effect_handler("flag_set", StubFlagParams, lambda *_: True, _apply_flag)
    builder.add_slice("phone")
    contrib.contribute(builder)
    return builder.build()


KERNEL = _kernel()
OFFER = offer_message("M-040", "experience")
# Prepared options (FR-48's rules): the moped is held while the player owns one (and bought
# with `belongings`' own action, Story 8.3), a consumer loan while one runs; the card needs
# a job; the part-time job is held while the player has a job; the car licence sets a
# content flag when it is taken.
MOPED = open_option("moped", "one_at_a_time", held_flag="owns_moped")
LOAN = open_option("consumer_loan", "one_at_a_time", held_flag="has_consumer_loan")
# A licence that needs a job (Story 7.1: the card is taken with `credit`'s `take_card`, so
# the conditions and the once-per-playthrough rule are tried on the car licence).
NEEDS_JOB = open_option(
    "car_licence",
    "once",
    requires=[{"flag": "has_job", "missing": "Du trenger en jobb først."}],
)
CARD = open_option("credit_card", "one_card", held_flag="has_card")
PART_TIME = open_option("part_time_job", "one_at_a_time", held_flag="has_job")
CAR_LICENCE = open_option(
    "car_licence", effects=[{"kind": "flag_set", "flag": "drives", "text": "Du kan kjøre."}]
)


def _content(*messages: Message, **options: dict[str, Any]) -> ContentSet:
    lib = library(options={**OPEN_OPTIONS, **options})
    added = {message.id: message for message in (OFFER, *messages)}
    lib = lib.model_copy(update={"messages": {**lib.messages, **added}})
    return ContentSet(configs={"v1": config()}, libraries={"v1": lib})


CONTENT = _content()


def _state(
    month: int = 44,
    current: int = 40_000,
    savings: int = 30_000,
    *,
    goal: str | None = "experience",
    flags: tuple[str, ...] = (),
    gift_done: bool = True,
    offer_in: int | None = 44,
    status: str = "active",
) -> Any:
    """An active life in `month` with the balances, the facts and, from `offer_in`, M-040
    stored as the selection step stores it."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month, "status": status}))
    ledger = LedgerSection(
        month=month,
        current=Balance(amount=current, parts={"system:pengegave": current} if current else {}),
        savings=Balance(amount=savings, parts={"system:pengegave": savings} if savings else {}),
    )
    state = with_section(state, ledger)
    state = with_section(state, Stub(goal=goal, gift_done=gift_done, flags=list(flags)))
    if offer_in is not None and offer_in <= month:
        arrived = [ArrivedMessage(id="M-040", version=1, month=offer_in)]
        state = with_section(state, MessagesSection(arrived=arrived))
    return state


def _take(state: Any, option: str = "experience", content: ContentSet = CONTENT) -> Any:
    action = TakeOptionAction(type="take_option", option=option)  # type: ignore[arg-type]
    return apply(state, action, content, 1, KERNEL)


def _refused(state: Any, option: str = "experience", content: ContentSet = CONTENT) -> str:
    with pytest.raises(ActionRefused) as refused:
        _take(state, option, content)
    return refused.value.code


def _phone(state: Any, content: ContentSet = CONTENT) -> PhonePart:
    shown = view(state, content, KERNEL, nickname="Ola", start_versions=None)
    phone = shown.phone  # type: ignore[attr-defined]
    assert isinstance(phone, PhonePart)
    return phone


def _listed(phone: PhonePart, option: str = "experience") -> OptionView | None:
    return next((o for o in phone.options if o.option == option), None)


def _thread(phone: PhonePart) -> OptionView | None:
    row = next(row for row in phone.rows if row.kind == "offer")
    return row.option


def _ctx(state: Any, content: ContentSet = CONTENT) -> KernelContext:
    return KernelContext(
        content=content.libraries["v1"],
        config=content.configs["v1"],
        facts=merged_facts(state, KERNEL),
        draws=Draws(1),
    )


# --- buy ------------------------------------------------------------------------------------


@pytest.mark.parametrize("month", [44, 50, 56])
def test_buy_pays_60_000_from_current_then_savings_under_the_options_choice(month: int) -> None:
    state = _take(_state(month))
    ledger = section(state, LedgerSection)
    assert (ledger.current.amount, ledger.savings.amount) == (0, 10_000)
    (record,) = section(state, ChoicesSection).records
    assert record == ChoiceRecord(
        seq=1,
        month=month,
        event_id="experience",
        event_version=1,
        option=0,
        stress=0,
        social=0,
        kind="option",
    )
    # The savings cover (20 000) in front of the purchase, which books under the choice.
    assert [(e.cause, e.amount, e.flow_class) for e in ledger.entries] == [
        ("system:savings_cover", 20_000, "internal"),
        ("choice:1", PRICE, "out"),
    ]
    assert provide_experience_bought(state) is True
    assert merged_facts(state, KERNEL)["experience_bought"] is True


def test_after_buying_the_thread_shows_taken_and_the_bank_drops_it() -> None:
    phone = _phone(_take(_state(44)))
    assert _listed(phone) is None
    thread = _thread(phone)
    assert thread is not None
    assert (thread.status, thread.status_text, thread.locked) == ("taken", "Kjøpt.", True)


def test_taking_an_option_isnt_the_months_choice_and_appends_no_result() -> None:
    """The month's event still waits after an option is taken (it isn't the real choice)."""
    state = with_event(_state(44), "E-004")
    after = _take(state)
    assert open_event(after) is not None
    assert after.results == state.results  # type: ignore[attr-defined]


def test_no_experience_bought_before_it_is_taken() -> None:
    assert provide_experience_bought(_state(44)) is False
    assert merged_facts(_state(44), KERNEL)["experience_bought"] is False


# --- the view: the same option in the thread and the bank (AC 1) ---------------------------


def test_the_thread_and_the_bank_show_the_same_option() -> None:
    phone = _phone(_state(44))
    listed = _listed(phone)
    assert listed is not None
    assert listed == _thread(phone)
    assert listed.model_dump() == {
        "option": "experience",
        "name": "Den store opplevelsen",
        "description": "Et valg som står åpent.",
        "tip": "Tenk deg om.",
        "price": PRICE,
        "price_text": f"60{NBSP}000{NBSP}kr",
        "status": "available",
        "status_text": None,
        "action_label": "Kjøp",
        "locked": False,
        "confirm": {
            "heading": "Vil du kjøpe dette?",
            "lines": [
                f"Den store opplevelsen koster 60{NBSP}000{NBSP}kr.",
                f"40{NBSP}000{NBSP}kr tas fra brukskontoen og 20{NBSP}000{NBSP}kr fra "
                "sparekontoen.",
                "Kjøpet kan ikke angres.",
            ],
            "confirm_label": "Kjøp",
        },
        "locked_reason": None,
    }


def test_a_finished_life_shows_the_option_locked() -> None:
    listed = _listed(_phone(_state(50, status="completed")))
    assert listed is not None and (listed.status, listed.locked) == ("available", True)
    # #382: a locked row opens no confirm sheet.
    assert listed.confirm is None
    # #549: the button says why.
    assert listed.locked_reason == "Spillet er avsluttet, så du kan ikke kjøpe noe."


def test_the_setup_open_shows_the_option_locked_with_why() -> None:
    """#549: an available option in the start's setup is locked with the engine's reason,
    in the bank and in the offer's thread, and opens no confirm sheet."""
    phone = _phone(_state(44, gift_done=False))
    for shown in (_listed(phone), _thread(phone)):
        assert shown is not None
        assert (shown.status, shown.locked, shown.confirm) == ("available", True, None)
        assert shown.locked_reason == "Du kan kjøpe når oppstarten er ferdig."


def test_a_finished_life_wins_over_the_setup() -> None:
    listed = _listed(_phone(_state(50, gift_done=False, status="completed")))
    assert listed is not None
    assert listed.locked_reason == "Spillet er avsluttet, så du kan ikke kjøpe noe."


@pytest.mark.parametrize("gift_done", [True, False])
def test_another_status_has_no_locked_reason(gift_done: bool) -> None:
    """#549: only an available option carries `locked_reason`; the other locked statuses keep
    `status_text` as their reason, also in the setup."""
    short = _listed(_phone(_state(50, current=29_999, savings=30_000, gift_done=gift_done)))
    early = _listed(_phone(_state(43, offer_in=None, gift_done=gift_done)))
    assert short is not None and (short.status, short.locked_reason) == ("missing_money", None)
    assert early is not None and (early.status, early.locked_reason) == ("locked", None)
    expired = _thread(_phone(_state(57, gift_done=gift_done)))
    assert expired is not None and (expired.status, expired.locked_reason) == ("expired", None)


# --- the confirm sheet (#382): every paid purchase asks once ----------------------------------


@pytest.mark.parametrize(
    ("current", "savings", "paid_by"),
    [
        (70_000, 0, "Pengene tas fra brukskontoen."),
        (60_000, 5_000, "Pengene tas fra brukskontoen."),
        (0, 70_000, "Pengene tas fra sparekontoen."),
        (-2_000, 70_000, "Pengene tas fra sparekontoen."),
        (
            45_000,
            30_000,
            f"45{NBSP}000{NBSP}kr tas fra brukskontoen og 15{NBSP}000{NBSP}kr fra sparekontoen.",
        ),
    ],
)
def test_the_confirm_sheet_says_which_account_pays(
    current: int, savings: int, paid_by: str
) -> None:
    listed = _listed(_phone(_state(44, current=current, savings=savings)))
    assert listed is not None and listed.confirm is not None
    assert listed.confirm.lines[1] == paid_by


def test_an_option_that_cant_be_taken_has_no_confirm_sheet() -> None:
    short = _listed(_phone(_state(50, current=29_999, savings=30_000)))
    assert short is not None and (short.status, short.confirm) == ("missing_money", None)
    early = _listed(_phone(_state(43, offer_in=None)))
    assert early is not None and (early.status, early.confirm) == ("locked", None)


def test_an_option_with_no_price_has_no_confirm_sheet() -> None:
    """A job's row has no price: «Ta jobben» never asks (#382 asks only before paying)."""
    content = _content(part_time_job=PART_TIME)
    shown = option_view(
        _state(44),
        content.libraries["v1"],
        content.configs["v1"],
        merged_facts(_state(44), KERNEL),
        content.libraries["v1"].options["part_time_job"],
        44,
    )
    assert shown is not None and shown.price is None
    assert shown.confirm is None


# --- refusals -------------------------------------------------------------------------------


def test_cant_pay_shows_the_missing_kroner_stays_listed_and_is_refused() -> None:
    state = _state(50, current=29_999, savings=30_000)
    listed = _listed(_phone(state))
    assert listed is not None
    assert (listed.status, listed.status_text, listed.locked) == (
        "missing_money",
        f"Mangler 1{NBSP}kr",
        True,
    )
    assert _refused(state) == "invalid_option"


def test_debt_counts_against_the_experience(monkeypatch: pytest.MonkeyPatch) -> None:
    """Rule 13: available money after debt (`goals.available_money`), so a loan can't pay."""
    monkeypatch.setattr(goals, "debt", lambda state: 20_000)
    state = _state(44)
    listed = _listed(_phone(state))
    assert listed is not None
    assert (listed.status, listed.status_text) == ("missing_money", f"Mangler 10{NBSP}000{NBSP}kr")
    assert _refused(state) == "invalid_option"


def test_too_early_is_locked_with_its_age_and_refused() -> None:
    state = _state(43, offer_in=None)
    listed = _listed(_phone(state))
    assert listed is not None
    assert (listed.status, listed.status_text, listed.locked) == ("locked", "fra 18 år", True)
    assert _refused(state) == "invalid_option"


def test_after_its_last_month_it_is_expired_off_the_bank_and_refused() -> None:
    state = _state(57)
    phone = _phone(state)
    assert _listed(phone) is None
    thread = _thread(phone)
    assert thread is not None
    assert (thread.status, thread.status_text) == ("expired", "Tilbudet varte ut august.")
    assert _refused(state) == "invalid_option"


def test_bought_then_closed_still_shows_taken_not_expired() -> None:
    """Taken comes before expired: bought in 50, the offer's thread in 57 says «Kjøpt.»
    and the bank still doesn't list it."""
    bought = _take(_state(50))
    core = section(bought, GameCore)
    later = with_section(bought, core.model_copy(update={"current_month": 57}))
    phone = _phone(later)
    assert _listed(phone) is None
    thread = _thread(phone)
    assert thread is not None
    assert (thread.status, thread.status_text) == ("taken", "Kjøpt.")


@pytest.mark.parametrize("goal", ["save_big", "debt_free"])
def test_another_goal_gets_no_offer_no_listing_and_is_refused(goal: str) -> None:
    state = _state(44, goal=goal, offer_in=None)
    assert _phone(state).options == []
    assert propose_offer_messages(state, _ctx(state), 44) == []
    assert _refused(state) == "invalid_option"


def test_taking_the_experience_twice_is_refused() -> None:
    state = _take(_state(44, current=100_000))
    assert _refused(state) == "invalid_option"
    assert len(section(state, ChoicesSection).records) == 1


def test_the_setup_open_is_wrong_step() -> None:
    assert _refused(_state(44, gift_done=False)) == "wrong_step"


def test_an_option_with_no_item_is_refused() -> None:
    """The consumer loan is open from 37 for every goal, but the library has no item for it."""
    assert _refused(_state(40, offer_in=None), "consumer_loan") == "invalid_option"


def test_the_card_is_never_taken_here() -> None:
    """Story 7.1: the card is taken with `credit`'s `take_card`, which picks how its bill is
    paid; `take_option` refuses it and the bank's list leaves it out."""
    content = _content(credit_card=CARD)
    state = _state(39, goal="save_big", flags=("has_job",), offer_in=None)
    assert _refused(state, "credit_card", content) == "invalid_option"
    assert _listed(_phone(state, content), "credit_card") is None


# --- one at a time, blocked, effects ---------------------------------------------------------


def test_a_held_one_at_a_time_option_isnt_listed_and_is_refused_until_it_is_let_go() -> None:
    content = _content(consumer_loan=LOAN)
    held = _state(40, goal="save_big", flags=("has_consumer_loan",), offer_in=None)
    assert _listed(_phone(held, content), "consumer_loan") is None
    assert _refused(held, "consumer_loan", content) == "invalid_option"
    free = _state(40, goal="save_big", offer_in=None)
    listed = _listed(_phone(free, content), "consumer_loan")
    assert listed is not None and listed.status == "available"
    after = _take(free, "consumer_loan", content)
    # Taken while not held: one at a time is held only by its flag, so it is open again.
    assert _listed(_phone(after, content), "consumer_loan") is not None


def test_the_moped_is_never_taken_or_listed_here() -> None:
    """Story 8.3: the moped has two prices, so `belongings` buys it with `buy_moped` and
    lists its own rows; `take_option` refuses it and the bank's list here leaves it out."""
    content = _content(moped=MOPED)
    free = _state(20, goal="save_big", offer_in=None)
    assert _listed(_phone(free, content), "moped") is None
    assert _refused(free, "moped", content) == "invalid_option"


def test_a_held_options_offer_isnt_proposed() -> None:
    """The part-time job is offered in month 3; a player who has a job gets no offer."""
    offer = offer_message("M-041", "part_time_job")
    content = _content(offer, part_time_job=PART_TIME)
    free = _state(3, goal="save_big", offer_in=None)
    assert [c.id for c in propose_offer_messages(free, _ctx(free, content), 3)] == ["M-041"]
    held = _state(3, goal="save_big", flags=("has_job",), offer_in=None)
    assert propose_offer_messages(held, _ctx(held, content), 3) == []


def test_a_job_is_never_taken_or_listed_here_and_reads_held_with_its_own_line() -> None:
    """Story 6.3: a job is taken with `work`'s `take_job`, so `take_option` refuses it and
    the bank leaves it out; its offer's thread still shows its item, and a held job reads
    the item's `held` line, not «Kjøpt.»."""
    held_line = PART_TIME | {"held": "Du har en jobb."}
    offer = offer_message("M-041", "part_time_job")
    content = _content(offer, part_time_job=held_line)
    free = _state(3, goal="save_big", offer_in=None)
    assert _refused(free, "part_time_job", content) == "invalid_option"
    assert _listed(_phone(free, content), "part_time_job") is None
    item = content.libraries["v1"].option("part_time_job")
    shown = option_view(free, content.libraries["v1"], config(), _ctx(free).facts, item, 3)
    assert shown is not None and shown.status == "available"
    working = _state(3, goal="save_big", flags=("has_job",), offer_in=None)
    facts = _ctx(working, content).facts
    held = option_view(working, content.libraries["v1"], config(), facts, item, 3)
    assert held is not None
    assert (held.status, held.status_text, held.locked) == ("taken", "Du har en jobb.", True)
    # An item with no `held` line keeps the shared text.
    plain = _content(offer, part_time_job=PART_TIME).libraries["v1"].option("part_time_job")
    kept = option_view(working, content.libraries["v1"], config(), facts, plain, 3)
    assert kept is not None and kept.status_text == "Kjøpt."


SUMMER_JOB = open_option(
    "summer_job", "one_at_a_time", held_flag="has_summer_job", held="Du har tatt sommerjobben."
)


def test_the_summer_job_is_taken_like_the_jobs_never_here() -> None:
    """Story 6.4: the summer job is taken with `work`'s `take_job`, so `take_option` refuses
    it and the bank leaves it out; taken, its item reads its `held` line, and its next offer
    isn't proposed while `has_summer_job` holds it."""
    offer = offer_message("M-041", "summer_job")
    content = _content(offer, summer_job=SUMMER_JOB)
    free = _state(18, goal="save_big", offer_in=None)
    assert _refused(free, "summer_job", content) == "invalid_option"
    assert _listed(_phone(free, content), "summer_job") is None
    assert [c.id for c in propose_offer_messages(free, _ctx(free, content), 18)] == ["M-041"]
    taken = _state(30, goal="save_big", flags=("has_summer_job",), offer_in=None)
    facts = _ctx(taken, content).facts
    item = content.libraries["v1"].option("summer_job")
    held = option_view(taken, content.libraries["v1"], config(), facts, item, 30)
    assert held is not None
    assert (held.status, held.status_text) == ("taken", "Du har tatt sommerjobben.")
    assert propose_offer_messages(taken, _ctx(taken, content), 30) == []


@pytest.mark.parametrize(
    ("month", "status", "text"),
    [
        # #378: outside an offer month after its first offer, the summer job's offer has
        # lapsed (`take_job` takes it only in 18, 30 and 42), with the year in another year.
        (20, "expired", "Tilbudet varte ut juni."),
        (25, "expired", "Tilbudet varte ut juni 2027."),
        (31, "expired", "Tilbudet varte ut juni."),
        (50, "expired", "Tilbudet varte ut juni 2029."),
        (18, "available", None),
        (30, "available", None),
        (42, "available", None),
        (17, "locked", "fra 16 år"),
    ],
)
def test_the_summer_jobs_offer_lapses_outside_its_offer_months(
    month: int, status: str, text: str | None
) -> None:
    content = _content(summer_job=SUMMER_JOB)
    state = _state(month, goal="save_big", offer_in=None)
    item = content.libraries["v1"].option("summer_job")
    shown = option_view(state, content.libraries["v1"], config(), _ctx(state).facts, item, month)
    assert shown is not None
    assert (shown.status, shown.status_text) == (status, text)
    assert shown.locked == (status != "available")


def test_a_held_summer_job_reads_taken_outside_an_offer_month() -> None:
    content = _content(summer_job=SUMMER_JOB)
    held = _state(19, goal="save_big", flags=("has_summer_job",), offer_in=None)
    item = content.libraries["v1"].option("summer_job")
    facts = _ctx(held, content).facts
    shown = option_view(held, content.libraries["v1"], config(), facts, item, 19)
    assert shown is not None
    assert (shown.status, shown.status_text) == ("taken", "Du har tatt sommerjobben.")


@pytest.mark.parametrize("month", [20, 25])
def test_a_summer_job_taken_in_its_offer_month_reads_taken_after_it_is_paid(month: int) -> None:
    """Taken in 18 (work's `take_job` records it there) and paid in July, so
    `has_summer_job` is cleared: the offer was accepted, not missed."""
    content = _content(summer_job=SUMMER_JOB)
    state = _state(month, goal="save_big", offer_in=None)
    state, _ = record_choice(
        state,
        month=18,
        event_id="summer_job",
        event_version=1,
        option=0,
        stress=0,
        social=0,
        kind="option",
    )
    item = content.libraries["v1"].option("summer_job")
    shown = option_view(state, content.libraries["v1"], config(), _ctx(state).facts, item, month)
    assert shown is not None
    assert (shown.status, shown.status_text) == ("taken", "Du har tatt sommerjobben.")


def test_the_experiences_offer_isnt_proposed_once_it_is_bought() -> None:
    state = _state(44, offer_in=None)
    assert [c.id for c in propose_offer_messages(state, _ctx(state), 44)] == ["M-040"]
    bought = _take(state)
    assert propose_offer_messages(bought, _ctx(bought), 44) == []


def test_a_missing_condition_is_blocked_with_its_line_and_refused() -> None:
    content = _content(car_licence=NEEDS_JOB)
    state = _state(39, goal="save_big", offer_in=None)
    listed = _listed(_phone(state, content), "car_licence")
    assert listed is not None
    assert (listed.status, listed.status_text) == ("blocked", "Du trenger en jobb først.")
    assert _refused(state, "car_licence", content) == "invalid_option"
    working = _state(39, goal="save_big", flags=("has_job",), offer_in=None)
    assert _take(working, "car_licence", content) is not None


def test_an_option_taken_once_is_spent_for_the_playthrough() -> None:
    content = _content(car_licence=NEEDS_JOB)
    state = _take(_state(39, goal="save_big", flags=("has_job",)), "car_licence", content)
    assert _listed(_phone(state, content), "car_licence") is None
    assert _refused(state, "car_licence", content) == "invalid_option"


def test_an_options_effects_apply_under_the_choices_cause() -> None:
    content = _content(car_licence=CAR_LICENCE)
    state = _take(_state(37, goal="save_big", offer_in=None), "car_licence", content)
    assert section(state, Stub).set_by == {"drives": "choice:1"}
    # The licence's price (32 500) was paid under the same cause.
    entries = section(state, LedgerSection).entries
    assert [(e.cause, e.amount) for e in entries if e.flow_class == "out"] == [("choice:1", 32_500)]


def test_an_effect_that_isnt_possible_refuses_the_option() -> None:
    impossible = KernelBuilder()
    impossible.add_slice("stub")
    impossible.add_state_section("stub", Stub, 90)
    impossible.add_fact("life_goal", 10, lambda state: section(state, Stub).goal)
    impossible.add_fact("gift_done", 11, lambda state: True)
    impossible.add_effect_handler("flag_set", StubFlagParams, lambda *_: False, _apply_flag)
    impossible.add_slice("phone")
    contrib.contribute(impossible)
    kernel = impossible.build()
    content = _content(car_licence=CAR_LICENCE)
    state = _state(37, goal="save_big", offer_in=None)
    action = TakeOptionAction(type="take_option", option="car_licence")
    with pytest.raises(ActionRefused) as refused:
        apply(state, action, content, 1, kernel)
    assert refused.value.code == "invalid_option"


class StubOwnParams(EffectParams):
    """An effect answered by its own action, as `credit`'s `family_help` (Story 7.4)."""

    flag: str
    text: str

    def own_action(self) -> str | None:
        return "stub_action"


def test_an_effect_with_its_own_action_refuses_the_option() -> None:
    """Story 7.4: an effect answered by its own action (asking family) belongs to an
    event's option; on an open option `take_option` refuses it instead of failing."""
    own = KernelBuilder()
    own.add_slice("stub")
    own.add_state_section("stub", Stub, 90)
    own.add_fact("life_goal", 10, lambda state: section(state, Stub).goal)
    own.add_fact("gift_done", 11, lambda state: True)
    own.add_effect_handler("flag_set", StubOwnParams, lambda *_: True, _apply_flag)
    own.add_slice("phone")
    contrib.contribute(own)
    kernel = own.build()
    content = _content(car_licence=CAR_LICENCE)
    state = _state(37, goal="save_big", offer_in=None)
    action = TakeOptionAction(type="take_option", option="car_licence")
    with pytest.raises(ActionRefused) as refused:
        apply(state, action, content, 1, kernel)
    assert refused.value.code == "invalid_option"


# --- the one status ----------------------------------------------------------------------------


def test_option_state_is_none_for_another_goal() -> None:
    state = _state(44, goal="save_big")
    item = CONTENT.libraries["v1"].options["experience"]
    facts = MappingProxyType(dict(merged_facts(state, KERNEL)))
    assert option_state(state, CONTENT.configs["v1"], facts, item, 44) is None
