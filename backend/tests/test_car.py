"""The car licence and the parents' car through the whole kernel (FR-30, FR-23, FR-18,
FR-48, FR-55, FR-34, FR-36, FR-57, NFR-7; AD-6, AD-8, AD-9, AD-16, AD-21; Story 8.5), row
by row of the spec's I/O matrix: month 37 opens with the family's draw (pre-filled, AD-6),
which on a hit gives the licence and brings M-181 from Mamma, and on a miss leaves M-180
with the paid licence's card; `take_option` pays the 32 500 kr; `borrow_car` borrows the
car from next month, whose fuel (658 kr) comes on top of the moped's costs and is listed in
«Hva kommer neste måned» the month before; and `borrows_car` opens A-022's invitation
M-054. It runs `build_kernel()` on the real v1 content.
"""

import uuid
from functools import cache
from typing import Any

import pytest

from app.features.belongings.engine.car import BorrowCarAction
from app.features.belongings.engine.moped import BuyMopedAction
from app.features.belongings.engine.section import BelongingsSection
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.phone.engine.messages import propose_drawn_messages
from app.features.phone.engine.options import TakeOptionAction
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import ContentSet
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import (
    Draws,
    DrawStore,
    car_licence_gift_key,
    moped_insurance_share_key,
    pengegave_key,
    store_key,
)
from app.shared.engine.facts import merged_facts
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply, upcoming_costs
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import MessagesSection, eligible_messages
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.upcoming import UpcomingCost
from app.shared.engine.view import view

KERNEL = build_kernel()
SEED = 8050
NBSP = " "
OPENS = 37
HIT, MISS = 0, 9_999
PRICE, FUEL = 32_500, 658
INSURANCE, MOPED_FUEL, TICKET = 250, 186, 238
FUEL_CAUSE, TRANSPORT = "system:car_fuel", "system:transport"
OPTION = "car_licence"


@cache
def _content() -> ContentSet:
    """Library v1 and config v1 as the repo has them."""
    content = load_content(CONTENT_ROOT, KERNEL.effect_table)
    return ContentSet(
        configs={"v1": content.configs["v1"]}, libraries={"v1": content.libraries["v1"]}
    )


def _view(state: Any) -> Any:
    return view(state, _content(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _apply(state: Any, action: Any) -> Any:
    return apply(state, action, _content(), SEED, KERNEL)


def _month(state: Any) -> int:
    return section(state, GameCore).current_month


def _next(state: Any) -> Any:
    """Answers the month's event with its first free option, or continues."""
    shown = _view(state)
    if shown.pending == "event":
        free = [o.option for o in shown.event.options if o.amount == 0 and not o.locked]
        return _apply(state, EventChoiceAction(type="event_choice", option=free[0]))
    version = section(state, GameCore).plan_version
    return _apply(state, ContinueAction(type="continue", plan_version=version))


def _until(state: Any, month: int) -> Any:
    while _month(state) < month:
        state = _next(state)
    return state


def _with_draw(state: Any, month: int, key: str, index: int) -> Any:
    store = section(state, DrawStore)
    return with_section(state, DrawStore(values={**store.values, store_key(month, key): index}))


def _with_money(state: Any, current: int, savings: int) -> Any:
    book = section(state, LedgerSection)
    return with_section(
        state,
        book.model_copy(
            update={
                "current": Balance(amount=current, parts={"system:pengegave": current}),
                "savings": Balance(amount=savings, parts={"system:pengegave": savings}),
            }
        ),
    )


@cache
def _month_36() -> Any:
    """A life played on v1 until month 36 (December, age 17) has opened, with no draw for
    the car licence yet."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={store_key(1, pengegave_key()): 20000}))
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    state = _apply(state, start)
    for action in (
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = _apply(state, action)
    state = _until(state, OPENS - 1)
    assert section(state, BelongingsSection).car_licence_gift is None
    return state


@cache
def _opened(index: int) -> Any:
    """Month 37 opened with the family's draw pre-filled to `index`."""
    return _until(_with_draw(_month_36(), OPENS, car_licence_gift_key(), index), OPENS)


def _arrived(state: Any) -> list[tuple[str, int]]:
    return [(m.id, m.month) for m in section(state, MessagesSection).arrived if m.month >= OPENS]


def _row(state: Any, text_start: str) -> Any:
    (row,) = [r for r in _view(state).phone.rows if r.text.startswith(text_start)]
    return row


def _listed(state: Any) -> Any:
    return next((o for o in _view(state).phone.options if o.option == OPTION), None)


def _take(state: Any) -> Any:
    return _apply(state, TakeOptionAction(type="take_option", option=OPTION))


def _borrow(state: Any, borrow: bool = True) -> Any:
    return _apply(state, BorrowCarAction(type="borrow_car", borrow=borrow))


def _refused(act: Any, state: Any) -> str:
    frozen = state.model_dump()
    with pytest.raises(ActionRefused) as refused:
        act(state)
    assert state.model_dump() == frozen
    return refused.value.code


def _layer(state: Any) -> str:
    return {layer.layer: layer.state for layer in _view(state).room.layers}["licence"]


def _entries(state: Any, *causes: str) -> list[tuple[str, int]]:
    return [(e.cause, e.amount) for e in section(state, LedgerSection).entries if e.cause in causes]


# --- Gift ----------------------------------------------------------------------------------------


def test_a_gift_gives_the_licence_in_month_37_and_brings_m_181() -> None:
    """The matrix row «Gift»: the licence stored, no money moved, M-181 (outside the cap) and
    no M-180; the room's licence layer `car`; «Billappen» not listed."""
    before, state = _month_36(), _opened(HIT)
    owned = section(state, BelongingsSection)
    assert (owned.car_licence_gift, owned.car_licence_month) == (True, OPENS)
    assert merged_facts(state, KERNEL)["has_car_licence"] is True
    assert ("M-181", OPENS) in _arrived(state)
    assert "M-180" not in [m for m, _ in _arrived(state)]
    row = _row(state, "Gratulerer med 18 år, Ola! Gaven fra oss er billappen")
    assert (row.kind, row.sender_name, row.month, row.option, row.drawn_offer) == (
        "offer",
        "Mamma",
        OPENS,
        None,
        None,
    )
    assert row.text.endswith("Du kan låne bilen vår, men bensinen betaler du selv.")
    assert _layer(before) == "none"
    assert _layer(state) == "car"
    assert _listed(state) is None
    # The draw gave the licence without a choice record or a payment.
    assert not any(r.event_id == OPTION for r in section(state, ChoicesSection).records)
    assert not any(
        e.cause.startswith("choice:") and e.amount == PRICE
        for e in section(state, LedgerSection).entries
    )


def test_after_a_gift_the_paid_licence_is_refused() -> None:
    """The matrix row «Paid after gift»."""
    assert _refused(_take, _with_money(_opened(HIT), 40_000, 0)) == "invalid_option"


# --- No gift -------------------------------------------------------------------------------------


def test_a_miss_brings_m_180_with_the_licences_card() -> None:
    """The matrix row «No gift»: M-180 from Mamma with the `car_licence` card at 32 500 kr."""
    state = _opened(MISS)
    assert section(state, BelongingsSection).car_licence_gift is False
    assert ("M-180", OPENS) in _arrived(state)
    assert "M-181" not in [m for m, _ in _arrived(state)]
    row = _row(state, "Gratulerer med 18 år, Ola! Vi har dessverre ikke råd")
    assert (row.kind, row.sender_name, row.option.option, row.option.name) == (
        "offer",
        "Mamma",
        OPTION,
        "Billappen",
    )
    assert (row.option.price, row.option.price_text) == (PRICE, f"32{NBSP}500{NBSP}kr")
    assert _layer(state) == "none"


@cache
def _one_message_cap() -> ContentSet:
    """v1 with the capped fill cut to one message a month, so month 37's cap is full."""
    base = _content()
    figures = base.configs["v1"].figures
    one = {
        name: getattr(figures, name).model_copy(update={"value": 1})
        for name in ("messages_per_month", "info_messages_per_month", "invitations_per_month")
    }
    config = base.configs["v1"].model_copy(update={"figures": figures.model_copy(update=one)})
    return ContentSet(configs={"v1": config}, libraries=base.libraries)


@pytest.mark.parametrize(
    ("index", "sent", "not_sent"), [(HIT, "M-181", "M-180"), (MISS, "M-180", "M-181")]
)
def test_the_family_message_arrives_when_month_37s_cap_is_full(
    index: int, sent: str, not_sent: str
) -> None:
    """Review of PR #450 (FR-55): the family's message is outside the cap, so with month
    37's capped fill already full (one message, the cap cut to one) M-181 (gift) or M-180
    (miss) still arrives."""
    content = _one_message_cap()
    state = _with_draw(_month_36(), OPENS, car_licence_gift_key(), index)
    while _month(state) < OPENS:
        shown = view(state, content, KERNEL, nickname="Ola", start_versions=("v1", "v1"))
        if shown.pending == "event":
            free = [o.option for o in shown.event.options if o.amount == 0 and not o.locked]
            action: Any = EventChoiceAction(type="event_choice", option=free[0])
        else:
            version = section(state, GameCore).plan_version
            action = ContinueAction(type="continue", plan_version=version)
        state = apply(state, action, content, SEED, KERNEL)
    messages = content.libraries["v1"].messages
    arrived = [m for m, month in _arrived(state) if month == OPENS]
    capped = [m for m in arrived if messages[m].kind != "offer"]
    assert len(capped) == 1, arrived
    assert sent in arrived
    assert not_sent not in arrived


def test_the_draw_is_made_once() -> None:
    """The matrix row «Draw once»: a later month reads the stored result, no second message."""
    later = _until(_opened(MISS), OPENS + 1)
    keys = [k for k in section(later, DrawStore).values if k.endswith(car_licence_gift_key())]
    assert keys == [store_key(OPENS, car_licence_gift_key())]
    assert [m for m, _ in _arrived(later) if m in ("M-180", "M-181")] == ["M-180"]


def test_paying_takes_32_500_from_current_then_savings() -> None:
    """The matrix row «Pay»: 40 000 kr, the price under `choice:<seq>`, the licence held."""
    state = _with_money(_opened(MISS), current=10_000, savings=30_000)
    after = _take(state)
    book = section(after, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (0, 7_500)
    record = section(after, ChoicesSection).records[-1]
    assert (record.kind, record.event_id, record.month) == ("option", OPTION, OPENS)
    new = book.entries[len(section(state, LedgerSection).entries) :]
    assert [(e.cause, e.amount) for e in new] == [
        ("system:savings_cover", 22_500),
        (f"choice:{record.seq}", PRICE),
    ]
    owned = section(after, BelongingsSection)
    assert (owned.car_licence_month, owned.car_licence_gift) == (OPENS, False)
    assert merged_facts(after, KERNEL)["has_car_licence"] is True
    assert _layer(after) == "car"
    assert _listed(after) is None
    # Twice: refused.
    assert _refused(_take, after) == "invalid_option"


def test_in_month_36_the_licence_is_locked_from_18_and_refused() -> None:
    """The matrix row «Paid too early»."""
    state = _with_money(_month_36(), 40_000, 0)
    listed = _listed(state)
    assert (listed.status, listed.status_text, listed.locked) == ("locked", "fra 18 år", True)
    assert _refused(_take, state) == "invalid_option"


def test_before_the_draw_the_paid_licence_is_refused() -> None:
    """The matrix row «Paid before the draw»: a late document, the row open, no result."""
    state = _with_money(_opened(MISS), 40_000, 0)
    owned = section(state, BelongingsSection)
    undrawn = with_section(state, owned.model_copy(update={"car_licence_gift": None}))
    # Story 8.5 review: the card says why, from the option's condition.
    listed = _listed(undrawn)
    assert (listed.status, listed.status_text, listed.locked) == (
        "blocked",
        "Familien har ikke sagt ennå om de gir deg billappen.",
        True,
    )
    assert _refused(_take, undrawn) == "invalid_option"


def test_a_late_document_is_drawn_and_told_in_its_next_month() -> None:
    """The matrix row «Late document»: a life past 37 with no stored draw (here month 37's
    draw removed, as before this story) gets it when month 38 opens, with its message."""
    state = _opened(MISS)
    owned = section(state, BelongingsSection)
    state = with_section(state, owned.model_copy(update={"car_licence_gift": None}))
    store = {
        k: v for k, v in section(state, DrawStore).values.items() if car_licence_gift_key() not in k
    }
    state = with_section(state, DrawStore(values=store))
    state = _with_draw(state, OPENS + 1, car_licence_gift_key(), HIT)
    after = _until(state, OPENS + 1)
    assert section(after, BelongingsSection).car_licence_month == OPENS + 1
    assert ("M-181", OPENS + 1) in _arrived(after)


# --- Borrowing -----------------------------------------------------------------------------------


def test_the_bank_shows_the_car_and_borrowing_starts_next_month() -> None:
    """The matrix row «Start borrowing»."""
    state = _opened(HIT)
    car = _view(state).belongings.car
    assert (car.name, car.status_text, car.action_label, car.locked) == (
        "Bilen til mamma og pappa",
        "Du låner ikke bilen nå.",
        "Lån bilen",
        False,
    )
    started = _borrow(state)
    assert merged_facts(started, KERNEL)["borrows_car"] is False
    car = _view(started).belongings.car
    assert car.change_text == "Du låner bilen fra februar."
    listed = [c for c in upcoming_costs(started, _content(), KERNEL) if isinstance(c, UpcomingCost)]
    assert ("belongings.car_fuel", FUEL, FUEL_CAUSE) in [(c.key, c.amount, c.cause) for c in listed]
    rows = [(r.text, r.amount) for r in _view(started).explain.upcoming.rows]
    # Signed: money out is negative.
    assert ("Bensin til bilen", -FUEL) in rows


@cache
def _borrowed() -> Any:
    """Month 38 opened with the car borrowed from it, no moped."""
    return _until(_borrow(_with_money(_opened(HIT), 5_000, 20_000)), OPENS + 1)


def test_a_borrowed_month_charges_the_fuel_beside_the_ticket() -> None:
    """The matrix row «Borrowed month»: 658 kr under `system:car_fuel` and the ticket."""
    state = _borrowed()
    assert merged_facts(state, KERNEL)["borrows_car"] is True
    assert _entries(state, FUEL_CAUSE, TRANSPORT) == [(TRANSPORT, TICKET), (FUEL_CAUSE, FUEL)]
    (fuel,) = [e for e in section(state, LedgerSection).entries if e.cause == FUEL_CAUSE]
    assert (fuel.flow_class, fuel.part, fuel.source) == ("out", "costs", "current")


def test_stopping_ends_the_fuel_from_the_next_month() -> None:
    """The matrix row «Stop»: the stop month was charged; the next has none."""
    stopped = _borrow(_borrowed(), False)
    assert merged_facts(stopped, KERNEL)["borrows_car"] is True
    assert _view(stopped).belongings.car.change_text == "Du slutter å låne bilen fra mars."
    after = _until(stopped, OPENS + 2)
    assert merged_facts(after, KERNEL)["borrows_car"] is False
    assert _entries(after, FUEL_CAUSE) == []


def test_without_the_licence_borrowing_is_refused() -> None:
    """The matrix row «No licence»."""
    assert _refused(_borrow, _opened(MISS)) == "invalid_option"


def test_in_month_60_borrowing_is_locked_and_refused_either_way() -> None:
    """The matrix rows «Borrow in month 60» and «Stop in month 60» (#458): the view locks
    the car and `borrow_car` is refused with nothing changed, as a pick would only apply
    from month 61."""
    borrowing = _until(_with_money(_borrowed(), 50_000, 50_000), 60)
    assert _month(borrowing) == 60
    car = _view(borrowing).belongings.car
    assert (car.borrowing, car.locked) == (True, True)
    assert _refused(lambda s: _borrow(s, False), borrowing) == "invalid_option"
    assert _refused(_borrow, borrowing) == "invalid_option"


def test_with_a_moped_the_month_has_its_costs_and_the_car_and_listed_them_before() -> None:
    """AC 2: the car borrowed while a moped is owned; April (month 40, a fuel month) has the
    moped's insurance and fuel and the car's 658 kr, no ticket, and month 39 listed the
    658 kr."""
    state = _with_money(_opened(HIT), 20_000, 40_000)
    owned = section(state, BelongingsSection)
    state = with_section(state, owned.model_copy(update={"moped_licence_month": 13}))
    state = _with_draw(state, OPENS, moped_insurance_share_key(), 9_999)
    state = _borrow(_apply(state, BuyMopedAction(type="buy_moped", model="used")))
    state = _until(state, 39)
    cause = f"choice:{section(state, BelongingsSection).moped.choice_seq}"  # type: ignore[union-attr]
    listed = [(c.key, c.amount) for c in upcoming_costs(state, _content(), KERNEL)]
    assert ("belongings.car_fuel", FUEL) in listed
    assert ("belongings.moped_insurance", INSURANCE) in listed
    assert ("belongings.moped_fuel", MOPED_FUEL) in listed
    after = _until(state, 40)
    assert _entries(after, cause, FUEL_CAUSE, TRANSPORT) == [
        (cause, INSURANCE),
        (cause, MOPED_FUEL),
        (FUEL_CAUSE, FUEL),
    ]


# --- Biltur med venner ---------------------------------------------------------------------------


def _eligible(state: Any) -> list[str]:
    month = _month(state)
    ctx = KernelContext(
        content=_content().libraries["v1"],
        config=_content().configs["v1"],
        facts=merged_facts(state, KERNEL),
        draws=Draws(SEED),
    )
    proposed = propose_drawn_messages(state, ctx, month)
    return [c.id for c in eligible_messages(state, ctx, month, proposed)]


def test_borrows_car_makes_m_054_eligible_at_18_and_never_without() -> None:
    """AC 3: «Biltur med venner»'s invitation needs `borrows_car`."""
    assert "M-054" in _eligible(_borrowed())
    assert "M-054" not in _eligible(_opened(HIT))
    assert "M-054" not in _eligible(_opened(MISS))
    library = _content().libraries["v1"]
    assert library.message("M-054").activity == "A-022"
