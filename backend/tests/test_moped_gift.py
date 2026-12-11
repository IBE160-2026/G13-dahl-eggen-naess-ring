"""The gift moped through the whole kernel (FR-29, FR-54, FR-55, FR-23, FR-34, NFR-7; rule
14, the PRD addendum's UJ-4; AD-6, AD-8, AD-9, AD-16, AD-21; Story 8.4), row by row of the
spec's I/O matrix: the selection step brings M-081 from Mamma in the month its year's
draw names (pre-filled, AD-6), `phone` marks the row `gift_moped`, `belongings`' gift card
offers «Ta imot», `take_gift_moped` stores a used moped with no money moved, and from then
on every rule of Story 8.3 applies: the costs from the next month under the gift's choice,
no ticket while it is owned, the room's moped layer, the bank's owned row, the value after
26 months (7 860 kr) and the sale. It runs `build_kernel()` on the real v1 content.
"""

import uuid
from functools import cache
from typing import Any

import pytest

from app.features.belongings.engine.moped import (
    BuyMopedAction,
    SellMopedAction,
    TakeGiftMopedAction,
)
from app.features.belongings.engine.section import BelongingsSection
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.year.engine.choices import ending_choices
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import ContentSet
from app.shared.engine.draws import (
    DrawStore,
    drawn_offer_key,
    moped_insurance_share_key,
    pengegave_key,
    store_key,
)
from app.shared.engine.facts import merged_facts
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import MessagesSection
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view

KERNEL = build_kernel()
SEED = 8040
NBSP = " "
USED = 11_645
INSURANCE, FUEL, TICKET = 250, 186, 238
TRANSPORT = "system:transport"
GIFT = "M-081"
# The gift arrives in month 17 (May, 16 years old): game year 2 starts in month 13, so the
# year's draw is stored there, slot 4, outcome 0 (below 0.25 × 10 000).
GIFT_MONTH, YEAR_START = 17, 13
HIT = (GIFT_MONTH - YEAR_START) * 10_000
# Kept 26 months (UJ-4): sold in month 43, at 18, so the ticket runs again after the sale.
SALE_MONTH = GIFT_MONTH + 26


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


@cache
def _licensed_at_16() -> Any:
    """Month 16 on v1, past the gift (20 000 kr in savings), with the moped licence held
    from month 13 and 40 000 kr in savings, so 26 months of costs never run out; no draw
    for the gift has been made yet (it needs the licence)."""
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
    state = _until(state, 16)
    owned = section(state, BelongingsSection)
    state = with_section(state, owned.model_copy(update={"moped_licence_month": 13}))
    book = section(state, LedgerSection)
    savings = Balance(amount=40_000, parts={"system:pengegave": 40_000})
    return with_section(state, book.model_copy(update={"savings": savings}))


@cache
def _arrived() -> Any:
    """Month 17 opened with M-081, the year's draw pre-filled to hit it; the parents'
    share pre-filled to no."""
    state = _with_draw(_licensed_at_16(), YEAR_START, drawn_offer_key(GIFT), HIT)
    state = _with_draw(state, GIFT_MONTH, moped_insurance_share_key(), 9_999)
    return _until(state, GIFT_MONTH)


@cache
def _taken() -> Any:
    return _apply(_arrived(), TakeGiftMopedAction(type="take_gift_moped"))


def _gift_cause(state: Any) -> str:
    moped = section(state, BelongingsSection).moped
    assert moped is not None
    return f"choice:{moped.choice_seq}"


@cache
def _kept() -> tuple[Any, dict[int, list[tuple[str, int]]]]:
    """The gift kept from month 17 until month 43 has opened, with each month's moped and
    ticket entries (cause, amount) as that month opened."""
    state = _taken()
    cause = _gift_cause(state)
    seen: dict[int, list[tuple[str, int]]] = {}
    while _month(state) < SALE_MONTH:
        before = _month(state)
        state = _next(state)
        if _month(state) != before:
            seen[_month(state)] = [
                (e.cause, e.amount)
                for e in section(state, LedgerSection).entries
                if e.cause in (cause, TRANSPORT)
            ]
    return state, seen


@cache
def _sold() -> Any:
    return _apply(_kept()[0], SellMopedAction(type="sell_moped"))


def _refused(act: Any, state: Any) -> str:
    frozen = state.model_dump()
    with pytest.raises(ActionRefused) as refused:
        act(state)
    assert state.model_dump() == frozen
    return refused.value.code


def _take(state: Any) -> Any:
    return _apply(state, TakeGiftMopedAction(type="take_gift_moped"))


def _layer(state: Any) -> str:
    return {layer.layer: layer.state for layer in _view(state).room.layers}["moped"]


# --- Offer arrives ---------------------------------------------------------------------------


def test_m_081_arrives_from_mamma_in_the_drawn_month_with_the_gift_card() -> None:
    """The matrix row «Offer arrives»: the draw stored at month 13 names month 17."""
    state = _arrived()
    assert _month(state) == GIFT_MONTH
    arrived = [m for m in section(state, MessagesSection).arrived if m.id == GIFT]
    assert [(m.month, m.version) for m in arrived] == [(GIFT_MONTH, 1)]
    (row,) = [r for r in _view(state).phone.rows if r.drawn_offer is not None]
    assert (row.kind, row.drawn_offer, row.sender_name, row.month, row.new) == (
        "offer",
        "gift_moped",
        "Mamma",
        GIFT_MONTH,
        True,
    )
    assert row.text.startswith("Ola, du har flaks! Onkel Per")
    assert row.option is None
    gift = _view(state).belongings.gift
    assert gift is not None
    assert (gift.status, gift.month, gift.name, gift.value_text, gift.action_label) == (
        "available",
        GIFT_MONTH,
        "Brukt moped i gave",
        f"Verdi 11{NBSP}645{NBSP}kr",
        "Ta imot",
    )
    assert gift.tip == "En moped taper seg i verdi for hvert år du har den."
    assert gift.locked is False


def test_without_the_licence_no_gift_arrives_and_nothing_is_drawn() -> None:
    """The matrix row «Not eligible»: the same hit pre-filled, but no licence."""
    plain = _licensed_at_16()
    owned = section(plain, BelongingsSection)
    state = with_section(plain, owned.model_copy(update={"moped_licence_month": None}))
    state = _until(_with_draw(state, YEAR_START, drawn_offer_key(GIFT), HIT), GIFT_MONTH)
    assert GIFT not in [m.id for m in section(state, MessagesSection).arrived]
    # Only the pre-filled draw is stored: none was made for the months without the licence.
    drawn = {k for k in section(state, DrawStore).values if "drawn_offer" in k}
    assert drawn == {store_key(YEAR_START, drawn_offer_key(GIFT))}
    assert _view(state).belongings.gift is None


# --- Take --------------------------------------------------------------------------------------


def test_taking_the_gift_stores_a_used_moped_and_moves_no_money() -> None:
    """The matrix row «Take»: start value 11 645, `gift` true, option 2 on `moped`, no
    ledger entry."""
    before, after = _arrived(), _taken()
    record = section(after, ChoicesSection).records[-1]
    assert (record.kind, record.event_id, record.option, record.month) == (
        "option",
        "moped",
        2,
        GIFT_MONTH,
    )
    assert section(after, LedgerSection).entries == section(before, LedgerSection).entries
    moped = section(after, BelongingsSection).moped
    assert moped is not None
    assert (moped.model, moped.start_value, moped.got_month, moped.gift) == (
        "used",
        USED,
        GIFT_MONTH,
        True,
    )
    assert merged_facts(after, KERNEL)["owns_moped"] is True
    assert section(after, BelongingsSection).parents_pay_insurance is False


def test_with_the_gift_the_room_and_the_bank_show_the_moped() -> None:
    """AC 2: the room's moped layer is `owned`, and the bank shows «Mopeden din» with
    «Fikk den i gave.» and «Selg», and no buy rows."""
    state = _taken()
    assert _layer(_arrived()) == "none"
    assert _layer(state) == "owned"
    part = _view(state).belongings
    assert part.moped_offers == []
    assert part.moped is not None
    assert (part.moped.name, part.moped.action_label, part.moped.value) == (
        "Mopeden din",
        "Selg",
        USED,
    )
    assert part.moped.sub[0] == "Fikk den i gave."
    assert part.gift is not None
    assert (part.gift.status, part.gift.status_text) == ("taken", "Du tok imot mopeden.")


# --- Costs and value ---------------------------------------------------------------------------


def test_the_gifts_costs_run_from_the_next_month_and_replace_the_ticket() -> None:
    """The matrix row «Costs and value»: no cost in month 17; from month 18 insurance every
    month and fuel in April-October under the gift's choice; from 18 (month 37) no ticket
    while it is owned."""
    state, seen = _kept()
    cause = _gift_cause(state)
    assert [e for e in section(_taken(), LedgerSection).entries if e.cause == cause] == []
    assert sorted(seen) == list(range(GIFT_MONTH + 1, SALE_MONTH + 1))
    for month, entries in seen.items():
        calendar = (month - 1) % 12 + 1
        expected = [(cause, INSURANCE)] + ([(cause, FUEL)] if 4 <= calendar <= 10 else [])
        assert entries == expected, month


def test_kept_26_months_the_gift_is_worth_7_860() -> None:
    """The PRD addendum's UJ-4: 11 645 × (1 − 0.15 × 26 / 12), rounded."""
    moped = _view(_kept()[0]).belongings.moped
    assert (moped.value, moped.value_text) == (7_860, f"7{NBSP}860{NBSP}kr")


def test_the_gift_sold_gets_its_value_and_the_ticket_comes_back() -> None:
    """AC 3: the sale receives 7 860 kr; when the next month opens the ticket is charged
    (from 18) and there is no moped cost."""
    sold = _sold()
    record = section(sold, ChoicesSection).records[-1]
    entry = section(sold, LedgerSection).entries[-1]
    assert (record.option, entry.cause, entry.amount) == (1, f"choice:{record.seq}", 7_860)
    assert _layer(sold) == "none"
    cause = _gift_cause(_kept()[0])
    state = _until(sold, SALE_MONTH + 1)
    entries = [(e.cause, e.amount) for e in section(state, LedgerSection).entries]
    assert (TRANSPORT, TICKET) in entries
    assert not any(c == cause for c, _ in entries)
    gift = _view(state).belongings.gift
    assert gift is not None and gift.status == "taken"


def test_the_ending_names_the_gift_egen_moped_and_counts_its_running_costs() -> None:
    """The gift's record is option 2 on `moped`: «Egen moped», ranked by its choice money,
    the insurance and fuel charged under it, with the gift's own line (T-698), which names no
    purchase."""
    state = _kept()[0]
    content = _content()
    choices = ending_choices(
        state,
        content.libraries["v1"],
        content.configs["v1"],
        merged_facts(state, KERNEL),
        KERNEL.effects,
        "Ola",
        hollow=False,
    )
    cause = _gift_cause(state)
    money = section(state, LedgerSection).choice_money[cause]
    charged = sum(a for entries in _kept()[1].values() for _, a in entries)
    assert money == -charged
    entry = {choice.id: choice for choice in choices}[cause]
    assert entry.title == "Egen moped"
    assert entry.line.startswith("Uten gavemopeden hadde du sluppet forsikringen og bensinen")


# --- refusals ----------------------------------------------------------------------------------


def test_a_month_later_the_gift_has_run_out_and_is_refused() -> None:
    """The matrix row «Late»: month 18, not taken."""
    state = _until(_arrived(), GIFT_MONTH + 1)
    gift = _view(state).belongings.gift
    assert (gift.status, gift.status_text, gift.locked) == (
        "expired",
        "Tilbudet varte ut mai.",
        True,
    )
    assert _refused(_take, state) == "invalid_option"


def test_taking_twice_or_after_selling_is_refused() -> None:
    """The matrix row «Twice»: taken again, or after the gift is sold (from month 43)."""
    taken = _taken()
    assert _refused(_take, taken) == "invalid_option"
    assert _refused(_take, _sold()) == "invalid_option"


def test_the_gift_cant_be_sold_in_the_month_it_was_taken() -> None:
    """Review of #405: selling the gift in its own month would bring the full used price for
    nothing, so the sale is refused and «Selg» is locked with its reason; from the next month
    it can be sold."""
    taken = _taken()
    assert _refused(lambda s: _apply(s, SellMopedAction(type="sell_moped")), taken) == (
        "invalid_option"
    )
    moped = _view(taken).belongings.moped
    assert (moped.locked, moped.sell_reason) == (True, "Du kan selge gavemopeden fra neste måned.")
    later = _until(taken, GIFT_MONTH + 1)
    assert _view(later).belongings.moped.sell_reason is None
    sold = _apply(later, SellMopedAction(type="sell_moped"))
    assert section(sold, BelongingsSection).moped is None


def test_with_a_moped_bought_first_the_gift_is_blocked_and_refused() -> None:
    """The matrix row «Bought first»."""
    bought = _apply(_arrived(), BuyMopedAction(type="buy_moped", model="used"))
    gift = _view(bought).belongings.gift
    assert (gift.status, gift.status_text) == ("blocked", "Du har allerede en moped.")
    assert _refused(_take, bought) == "invalid_option"


def test_with_no_offer_the_gift_is_refused() -> None:
    """The matrix row «No offer»."""
    state = _licensed_at_16()
    assert _view(state).belongings.gift is None
    assert _refused(_take, state) == "invalid_option"
