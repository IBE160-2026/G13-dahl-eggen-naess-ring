"""The car licence and the parents' car in `belongings` (FR-30, FR-23, FR-18, FR-55, NFR-7;
AD-6, AD-8, AD-9, AD-16, AD-21; Story 8.5), engine only: the family's gift draw (stored
once, the licence given at once), the gift's message proposer, the paid licence's guard,
`borrow_car` with its refusals, the fuel step, the facts, the upcoming cost and the view
part's `car`.

The test kernel has the `belongings` slice and a stub slice that provides the facts it
reads from others (`life_goal`, `gift_done`, the card's `card_use_on` and `card_limit`).
Draws are forced by pre-filling the store (AD-6). The whole flow on the real v1 content is
`backend/tests/test_car.py`.
"""

import uuid
from typing import Any

import pytest
from pydantic import BaseModel

from app.features.belongings import contrib
from app.features.belongings.engine.car import (
    BORROWS_CAR,
    CAR_LICENCE_GIFT_MISSED,
    BorrowCarAction,
    apply_car_fuel,
    apply_car_licence_draw,
    car_state,
    propose_car_licence_message,
    provide_car_licence_gift_missed,
)
from app.features.belongings.engine.licences import (
    HAS_CAR_LICENCE,
    LicenceParams,
    apply_licence,
    licence_possible,
)
from app.features.belongings.engine.moped_view import BelongingsPart
from app.features.belongings.engine.section import BelongingsSection, CarBorrowing
from app.features.belongings.engine.upcoming import upcoming_car_fuel
from app.shared.engine.content_model import ContentSet
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws, DrawStore, car_licence_gift_key, store_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import ArrivedMessage, MessagesSection
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import (
    car_licence_gift_message,
    config,
    library,
    offer_message,
    open_option,
)

NBSP = "\u00a0"
SEED = 85
FUEL = 658
FUEL_CAUSE = "system:car_fuel"
OPENS = 37
# Below 0.50 × 10 000 is a gift.
HIT, MISS = 0, 9_999
CAR_LICENCE = open_option(
    "car_licence",
    "once",
    held_flag="has_car_licence",
    effects=[{"kind": "licence", "licence": "car"}],
)


class Stub(BaseModel):
    """The facts `belongings` reads from other slices."""

    goal: str | None = "save_big"
    gift_done: bool = True
    card_use_on: bool = False
    card_limit: int = 0


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("life_goal", 10, lambda state: section(state, Stub).goal)
    builder.add_fact("gift_done", 11, lambda state: section(state, Stub).gift_done)
    builder.add_fact("card_use_on", 12, lambda state: section(state, Stub).card_use_on)
    builder.add_fact("card_limit", 13, lambda state: section(state, Stub).card_limit)
    builder.add_slice("belongings")
    contrib.contribute(builder)
    return builder.build()


KERNEL = _kernel()


def _library() -> Any:
    base = library(options={"car_licence": CAR_LICENCE})
    messages = {
        **base.messages,
        "M-180": offer_message("M-180", "car_licence", "has_car_licence", sender="family"),
        "M-181": car_licence_gift_message(),
    }
    return base.model_copy(update={"messages": messages})


CONTENT = ContentSet(configs={"v1": config()}, libraries={"v1": _library()})


def _state(
    month: int = OPENS,
    *,
    licence: int | None = None,
    gift: bool | None = None,
    car: CarBorrowing | None = None,
    gift_done: bool = True,
    status: str = "active",
    card: int = 0,
    current: int = 5_000,
    savings: int = 0,
) -> Any:
    """An active life in `month` with `belongings`' car fields as given, and with `card` a
    card with that limit and card use on."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month, "status": status}))
    state = with_section(
        state,
        LedgerSection(
            month=month,
            current=Balance(amount=current, parts={"system:pengegave": current} if current else {}),
            savings=Balance(amount=savings, parts={"system:pengegave": savings} if savings else {}),
        ),
    )
    state = with_section(state, Stub(gift_done=gift_done, card_use_on=card > 0, card_limit=card))
    owned = BelongingsSection(
        car_licence_month=licence, car_licence_gift=gift, car=car or CarBorrowing()
    )
    return with_section(state, owned)


def _licensed(month: int = OPENS + 1, **kwargs: Any) -> Any:
    """The car licence held since month 37 (the family's gift)."""
    return _state(month, licence=OPENS, gift=True, **kwargs)


def _with_draw(state: Any, month: int, index: int) -> Any:
    store = section(state, DrawStore)
    where = store_key(month, car_licence_gift_key())
    return with_section(state, DrawStore(values={**store.values, where: index}))


def _ctx(state: Any, content: ContentSet = CONTENT) -> KernelContext:
    return KernelContext(
        content=content.libraries["v1"],
        config=content.configs["v1"],
        facts=merged_facts(state, KERNEL),
        draws=Draws(SEED),
    )


def _draw(state: Any, month: int = OPENS) -> Any:
    return apply_car_licence_draw(state, _ctx(state), month)


def _fuel(state: Any, month: int) -> Any:
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    return apply_car_fuel(state, _ctx(state), month)


def _borrow(state: Any, borrow: bool = True) -> Any:
    return apply(state, BorrowCarAction(type="borrow_car", borrow=borrow), CONTENT, SEED, KERNEL)


def _refused(act: Any, state: Any) -> str:
    frozen = state.model_dump()
    with pytest.raises(ActionRefused) as refused:
        act(state)
    assert state.model_dump() == frozen
    return refused.value.code


def _part(state: Any) -> BelongingsPart:
    part = view(state, CONTENT, KERNEL, nickname="Ola", start_versions=None).belongings  # type: ignore[attr-defined]
    assert isinstance(part, BelongingsPart)
    return part


def _proposed(state: Any, month: int) -> list[str]:
    return [c.id for c in propose_car_licence_message(state, _ctx(state), month)]


def _fuel_entries(state: Any) -> list[tuple[str, int, str | None]]:
    return [
        (e.cause, e.amount, e.source)
        for e in section(state, LedgerSection).entries
        if e.cause == FUEL_CAUSE
    ]


# --- the family's gift ---------------------------------------------------------------------


def test_a_hit_gives_the_licence_at_once_and_moves_no_money() -> None:
    """The matrix row «Gift»: the licence stored with month 37, no ledger entry."""
    after = _draw(_with_draw(_state(), OPENS, HIT))
    owned = section(after, BelongingsSection)
    assert (owned.car_licence_gift, owned.car_licence_month) == (True, OPENS)
    assert merged_facts(after, KERNEL)[HAS_CAR_LICENCE] is True
    assert section(after, LedgerSection).entries == []


def test_a_miss_stores_no_gift_and_no_licence() -> None:
    """The matrix row «No gift»."""
    after = _draw(_with_draw(_state(), OPENS, MISS))
    owned = section(after, BelongingsSection)
    assert (owned.car_licence_gift, owned.car_licence_month) == (False, None)
    assert merged_facts(after, KERNEL)[HAS_CAR_LICENCE] is False


def test_the_gift_is_drawn_below_half_of_10_000() -> None:
    assert section(_draw(_with_draw(_state(), OPENS, 4_999)), BelongingsSection).car_licence_gift
    assert not section(
        _draw(_with_draw(_state(), OPENS, 5_000)), BelongingsSection
    ).car_licence_gift


def test_an_unforced_draw_is_stored_and_read_once() -> None:
    """The matrix row «Draw once»: drawn and stored at month 37; a later month draws
    nothing more."""
    after = _draw(_state())
    stored = section(after, DrawStore).values
    assert list(stored) == [store_key(OPENS, car_licence_gift_key())]
    gift = section(after, BelongingsSection).car_licence_gift
    assert gift is (stored[store_key(OPENS, car_licence_gift_key())] < 5_000)
    later = _draw(after, OPENS + 1)
    assert later == after


def test_before_the_row_opens_nothing_is_drawn() -> None:
    state = _state(OPENS - 1)
    assert _draw(state, OPENS - 1) == state


def test_a_late_document_is_drawn_at_the_next_month_that_opens() -> None:
    """The matrix row «Late document»: a life past 37 with no stored draw."""
    after = _draw(_with_draw(_state(45), 45, HIT), 45)
    owned = section(after, BelongingsSection)
    assert (owned.car_licence_gift, owned.car_licence_month) == (True, 45)


def test_a_licence_held_already_is_left_alone() -> None:
    state = _state(licence=30)
    assert _draw(state) == state


def test_with_no_row_for_the_goal_nothing_is_drawn() -> None:
    rows = [
        row.model_dump(exclude_none=True)
        | ({"goal": "experience"} if row.option == "car_licence" else {})
        for row in config().figures.unlock_table.value
    ]
    content = ContentSet(configs={"v1": config(unlock_table=rows)}, libraries={"v1": _library()})
    state = _state()
    assert apply_car_licence_draw(state, _ctx(state, content), OPENS) == state


# --- the gift's message ----------------------------------------------------------------------


def test_a_gift_proposes_m_181_in_its_month_only() -> None:
    drawn = _draw(_with_draw(_state(), OPENS, HIT))
    assert _proposed(drawn, OPENS) == ["M-181"]
    later = with_section(drawn, section(drawn, GameCore).model_copy(update={"current_month": 38}))
    assert _proposed(later, 38) == []


def test_a_miss_in_the_offer_month_leaves_m_180_to_phone() -> None:
    """`phone`'s offer proposer sends M-180 in month 37; this proposer adds nothing."""
    drawn = _draw(_with_draw(_state(), OPENS, MISS))
    assert _proposed(drawn, OPENS) == []


def test_a_late_miss_proposes_m_180_in_its_month() -> None:
    drawn = _draw(_with_draw(_state(45), 45, MISS), 45)
    assert _proposed(drawn, 45) == ["M-180"]


def test_with_no_draw_or_the_message_arrived_nothing_is_proposed() -> None:
    assert _proposed(_state(), OPENS) == []
    drawn = _draw(_with_draw(_state(), OPENS, HIT))
    arrived = MessagesSection(arrived=[ArrivedMessage(id="M-181", version=1, month=OPENS)])
    assert _proposed(with_section(drawn, arrived), OPENS) == []


def test_the_proposal_is_an_offer_outside_the_draws() -> None:
    drawn = _draw(_with_draw(_state(), OPENS, HIT))
    (candidate,) = propose_car_licence_message(drawn, _ctx(drawn), OPENS)
    assert (candidate.category, candidate.drawn, candidate.version) == ("offer", False, 1)


# --- the paid licence's guard ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("kwargs", "missed"),
    [
        # «Paid before the draw»: no stored result, so the paid licence's condition is unset.
        ({}, False),
        # After a miss: the paid licence.
        ({"gift": False}, True),
        # «Paid after gift».
        ({"gift": True, "licence": OPENS}, False),
    ],
)
def test_the_paid_licence_condition_is_set_only_after_a_stored_miss(
    kwargs: dict[str, Any], missed: bool
) -> None:
    assert provide_car_licence_gift_missed(_state(**kwargs)) is missed
    assert merged_facts(_state(**kwargs), KERNEL)[CAR_LICENCE_GIFT_MISSED] is missed


@pytest.mark.parametrize(
    ("kwargs", "possible"),
    [
        # The effect itself waits for no draw, so an event could give the car licence.
        ({}, True),
        ({"gift": False}, True),
        # «Paid after gift / twice»: held already.
        ({"gift": True, "licence": OPENS}, False),
        ({"gift": False, "licence": 40}, False),
    ],
)
def test_the_car_licence_effect_is_possible_while_it_isnt_held(
    kwargs: dict[str, Any], possible: bool
) -> None:
    params = LicenceParams(licence="car")
    assert licence_possible(_state(**kwargs), params, None) is possible


def test_the_moped_licence_needs_no_draw() -> None:
    assert licence_possible(_state(), LicenceParams(licence="moped"), None) is True


def test_applying_the_paid_licence_stores_the_month() -> None:
    after = apply_licence(_state(40, gift=False), LicenceParams(licence="car"), "choice:1", None)
    assert section(after, BelongingsSection).car_licence_month == 40
    assert LicenceParams(licence="car").derived_flags_changed() == {HAS_CAR_LICENCE}


# --- borrowing: the action -------------------------------------------------------------------


def test_borrowing_before_the_setup_is_done_is_the_wrong_step() -> None:
    """The matrix row «Setup open»."""
    assert _refused(_borrow, _licensed(gift_done=False)) == "wrong_step"


def test_borrowing_without_the_licence_is_refused() -> None:
    """The matrix row «No licence»: also after a miss with no paid licence."""
    assert _refused(_borrow, _state()) == "invalid_option"
    assert _refused(_borrow, _state(gift=False)) == "invalid_option"
    assert _refused(lambda s: _borrow(s, False), _state()) == "invalid_option"


def test_borrowing_in_month_60_is_refused_either_way() -> None:
    """The matrix rows «Borrow in month 60» and «Stop in month 60» (#458): a pick would
    only apply from month 61, so both directions are refused with nothing changed."""
    assert _refused(_borrow, _licensed(60)) == "invalid_option"
    borrowing = _licensed(60, car=CarBorrowing(borrowing=True))
    assert _refused(lambda s: _borrow(s, False), borrowing) == "invalid_option"


def test_in_month_60_the_setup_comes_first_and_no_licence_is_still_refused() -> None:
    """`wrong_step` still comes first; without the licence it is `invalid_option` as before."""
    assert _refused(_borrow, _licensed(60, gift_done=False)) == "wrong_step"
    assert _refused(_borrow, _state(60)) == "invalid_option"


def test_month_59_still_picks_month_60() -> None:
    """The matrix row «Month 59»: the pick is stored and the view names December."""
    after = _borrow(_licensed(59))
    assert section(after, BelongingsSection).car == CarBorrowing(borrowing=False, chosen=True)
    car = _part(after).car
    assert car is not None
    assert (car.change_text, car.locked) == ("Du låner bilen fra desember.", False)


def test_starting_picks_next_month_and_changes_nothing_now() -> None:
    """The matrix row «Start borrowing»: `borrows_car` stays false in the month it starts."""
    after = _borrow(_licensed())
    assert section(after, BelongingsSection).car == CarBorrowing(borrowing=False, chosen=True)
    assert merged_facts(after, KERNEL)[BORROWS_CAR] is False
    assert section(after, LedgerSection).entries == []


def test_start_then_stop_in_the_same_month_undoes_the_pick() -> None:
    """The matrix row «Undo»: either way round, nothing changes next month."""
    undone = _borrow(_borrow(_licensed()), False)
    assert section(undone, BelongingsSection).car == CarBorrowing()
    borrowing = _licensed(car=CarBorrowing(borrowing=True))
    redone = _borrow(_borrow(borrowing, False), True)
    assert section(redone, BelongingsSection).car == CarBorrowing(borrowing=True)


def test_stopping_keeps_this_month_borrowed() -> None:
    """The matrix row «Stop»: `borrows_car` is true through the month it is stopped in."""
    after = _borrow(_licensed(car=CarBorrowing(borrowing=True)), False)
    assert section(after, BelongingsSection).car == CarBorrowing(borrowing=True, chosen=False)
    assert merged_facts(after, KERNEL)[BORROWS_CAR] is True


# --- borrowing: the fuel step ----------------------------------------------------------------


def test_the_month_after_the_start_charges_658_under_car_fuel() -> None:
    """The matrix row «Borrowed month»: from the accounts with card use off."""
    started = _borrow(_licensed(40))
    after = _fuel(started, 41)
    assert section(after, BelongingsSection).car == CarBorrowing(borrowing=True)
    assert merged_facts(after, KERNEL)[BORROWS_CAR] is True
    (entry,) = section(after, LedgerSection).entries
    assert (entry.cause, entry.amount, entry.flow_class, entry.part, entry.source) == (
        FUEL_CAUSE,
        FUEL,
        "out",
        "costs",
        "current",
    )
    assert section(after, LedgerSection).current.amount == 5_000 - FUEL


def test_the_fuel_goes_on_the_card_when_card_use_is_on_and_it_fits() -> None:
    after = _fuel(_licensed(41, car=CarBorrowing(borrowing=True), card=5_000), 41)
    assert _fuel_entries(after) == [(FUEL_CAUSE, FUEL, "card")]
    assert section(after, LedgerSection).card.amount == FUEL
    assert section(after, LedgerSection).current.amount == 5_000


def test_a_card_with_too_little_room_leaves_the_fuel_to_the_accounts() -> None:
    after = _fuel(_licensed(41, car=CarBorrowing(borrowing=True), card=500), 41)
    assert _fuel_entries(after) == [(FUEL_CAUSE, FUEL, "current")]


def test_savings_cover_the_fuel_and_it_is_charged_even_below_0() -> None:
    """Row `always`: covered from savings, then charged below 0."""
    after = _fuel(_licensed(41, car=CarBorrowing(borrowing=True), current=100, savings=200), 41)
    book = section(after, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (300 - FUEL, 0)


def test_after_a_stop_no_fuel_is_charged() -> None:
    """The matrix row «Stop»: the stop month was charged; from the next none."""
    stopped = _borrow(_licensed(41, car=CarBorrowing(borrowing=True)), False)
    after = _fuel(stopped, 42)
    assert section(after, BelongingsSection).car == CarBorrowing(borrowing=False)
    assert merged_facts(after, KERNEL)[BORROWS_CAR] is False
    assert _fuel_entries(after) == []


def test_no_borrowing_no_fuel() -> None:
    state = _licensed(41)
    assert _fuel(state, 41) == with_section(
        state, section(state, GameCore).model_copy(update={"current_month": 41})
    )


# --- next month's cost -----------------------------------------------------------------------


def test_the_upcoming_cost_lists_the_fuel_the_month_before() -> None:
    started = _borrow(_licensed(40))
    (cost,) = upcoming_car_fuel(started, _ctx(started))
    assert (cost.key, cost.text, cost.amount, cost.cause, cost.flow_class, cost.part) == (
        "belongings.car_fuel",
        "Bensin til bilen",
        FUEL,
        FUEL_CAUSE,
        "out",
        "costs",
    )
    stopped = _borrow(_licensed(40, car=CarBorrowing(borrowing=True)), False)
    assert upcoming_car_fuel(stopped, _ctx(stopped)) == []
    assert upcoming_car_fuel(_licensed(40), _ctx(_licensed(40))) == []


# --- the view ---------------------------------------------------------------------------------


def test_without_the_licence_there_is_no_car() -> None:
    assert _part(_state()).car is None
    assert car_state(_state(gift=False)) is None


def test_the_car_not_borrowed_offers_lan_bilen() -> None:
    car = _part(_licensed(40)).car
    assert car is not None
    assert car.model_dump() == {
        "name": "Bilen til mamma og pappa",
        "description": "Du betaler bensinen selv når du låner bilen. Den kommer i tillegg til "
        "bussbilletten eller mopeden.",
        "fuel_label": "Bensin i måneden",
        "fuel": FUEL,
        "fuel_text": f"658{NBSP}kr",
        "borrowing": False,
        "next_borrowing": False,
        "status_text": "Du låner ikke bilen nå.",
        "change_text": None,
        "action_label": "Lån bilen",
        "action_borrow": True,
        "locked": False,
        "locked_reason": None,
    }


def test_a_start_says_the_month_it_applies_from() -> None:
    """Month 40 is April, so borrowing starts in May."""
    car = _part(_borrow(_licensed(40))).car
    assert car is not None
    assert (car.borrowing, car.next_borrowing, car.status_text, car.change_text) == (
        False,
        True,
        "Du låner ikke bilen nå.",
        "Du låner bilen fra mai.",
    )
    assert (car.action_label, car.action_borrow) == ("Slutt å låne", False)


def test_a_stop_says_the_month_it_applies_from_with_its_year_in_december() -> None:
    """Month 48 is December, so the stop applies from January the next year."""
    car = _part(_borrow(_licensed(48, car=CarBorrowing(borrowing=True)), False)).car
    assert car is not None
    assert (car.borrowing, car.status_text, car.change_text) == (
        True,
        "Du låner bilen.",
        "Du slutter å låne bilen fra januar 2030.",
    )
    assert (car.action_label, car.action_borrow) == ("Lån bilen", True)


def test_month_60_locks_the_car_with_its_reason() -> None:
    """The matrix row «Month 60»."""
    car = _part(_licensed(60)).car
    assert car is not None
    assert (car.locked, car.locked_reason) == (
        True,
        "Siste måned. Endringer her gjelder fra neste måned, så de får ingen virkning.",
    )


CAR_ENDED = "Livet er ferdig, så du kan ikke endre om du låner bilen."
CAR_SETUP = "Du kan låne bilen når oppstarten er ferdig."


@pytest.mark.parametrize(
    ("month", "gift_done", "status", "reason"),
    [
        (40, False, "active", CAR_SETUP),
        (40, True, "completed", CAR_ENDED),
        # A finished life wins over the setup and over month 60's line.
        (40, False, "completed", CAR_ENDED),
        (60, True, "completed", CAR_ENDED),
        (60, False, "active", CAR_SETUP),
    ],
)
def test_the_setup_or_a_finished_life_locks_the_car_with_why(
    month: int, gift_done: bool, status: str, reason: str
) -> None:
    """#550 (UX-DR11): the car's pill says why it is locked."""
    car = _part(_licensed(month, gift_done=gift_done, status=status)).car
    assert car is not None
    assert (car.locked, car.locked_reason) == (True, reason)


def test_borrow_car_starts_next_month() -> None:
    assert "borrow_car" in KERNEL.next_month_actions
