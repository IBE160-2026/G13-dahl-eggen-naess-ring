"""The gift moped in `belongings` (FR-29, FR-55, NFR-7, rule 14; AD-6, AD-9, AD-21; Story
8.4), engine only: `take_gift_moped` with its refusals, the moped it stores, the parents'
share it draws when none is stored, and the gift card in the view part `belongings`.

The offer M-081 is put into the kernel section `messages` as the selection step stores it
(the step's draw is tested in `shared/tests/test_messages.py`). The test kernel has the
`belongings` slice and a stub slice that provides the facts it reads (`life_goal`,
`gift_done`). The whole flow on the real v1 content is `backend/tests/test_moped_gift.py`.
"""

import uuid
from typing import Any

import pytest
from pydantic import BaseModel

from app.features.belongings import contrib
from app.features.belongings.engine.moped import (
    GIFT_OPTION,
    OWNS_MOPED,
    BuyMopedAction,
    SellMopedAction,
    TakeGiftMopedAction,
    apply_moped_costs,
    gift_offer,
    gift_state,
    resale_value,
)
from app.features.belongings.engine.moped_view import BelongingsPart
from app.features.belongings.engine.section import BelongingsSection, OwnedMoped
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import ContentSet
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws, DrawStore, moped_insurance_share_key, store_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import ArrivedMessage, MessagesSection
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import config, gift_moped_message, library, open_option

NBSP = " "
USED = 11_645
SEED = 84
GIFT_MONTH = 17
# The moped's item as v1 writes it (`options/moped.yaml`), in test wording.
MOPED = open_option(
    "moped",
    "one_at_a_time",
    held_flag="owns_moped",
    requires=[{"flag": "has_moped_licence", "missing": "Du trenger mopedlappen først."}],
    tip="En moped taper seg i verdi.",
    held="Du har en moped.",
)


class Stub(BaseModel):
    """The facts `belongings` reads from other slices."""

    goal: str | None = "save_big"
    gift_done: bool = True


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("life_goal", 10, lambda state: section(state, Stub).goal)
    builder.add_fact("gift_done", 11, lambda state: section(state, Stub).gift_done)
    builder.add_slice("belongings")
    contrib.contribute(builder)
    return builder.build()


KERNEL = _kernel()


def _library(*, options: bool = True) -> Any:
    base = library(options={"moped": MOPED} if options else {})
    return base.model_copy(update={"messages": {**base.messages, "M-081": gift_moped_message()}})


CONTENT = ContentSet(configs={"v1": config()}, libraries={"v1": _library()})
NO_ITEM = ContentSet(configs={"v1": config()}, libraries={"v1": _library(options=False)})


def _state(
    month: int = GIFT_MONTH,
    *,
    offered: int | None = GIFT_MONTH,
    licence: bool = True,
    moped: OwnedMoped | None = None,
    parents_pay: bool | None = None,
    gift_done: bool = True,
    status: str = "active",
    current: int = 500,
) -> Any:
    """An active life in `month`, with M-081 arrived in `offered` (None: not arrived)."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month, "status": status}))
    parts = {"system:pengegave": current} if current else {}
    state = with_section(
        state, LedgerSection(month=month, current=Balance(amount=current, parts=parts))
    )
    state = with_section(state, Stub(gift_done=gift_done))
    owned = BelongingsSection(
        moped_licence_month=13 if licence else None, moped=moped, parents_pay_insurance=parents_pay
    )
    state = with_section(state, owned)
    if offered is not None:
        arrived = [ArrivedMessage(id="M-081", version=1, month=offered)]
        state = with_section(state, MessagesSection(arrived=arrived))
    return state


def _with_share_draw(state: Any, month: int, index: int) -> Any:
    where = store_key(month, moped_insurance_share_key())
    return with_section(state, DrawStore(values={where: index}))


def _take(state: Any, content: ContentSet = CONTENT) -> Any:
    return apply(state, TakeGiftMopedAction(type="take_gift_moped"), content, SEED, KERNEL)


def _buy(state: Any) -> Any:
    return apply(state, BuyMopedAction(type="buy_moped", model="used"), CONTENT, SEED, KERNEL)


def _sell(state: Any) -> Any:
    return apply(state, SellMopedAction(type="sell_moped"), CONTENT, SEED, KERNEL)


def _refused(act: Any, state: Any) -> str:
    frozen = state.model_dump()
    with pytest.raises(ActionRefused) as refused:
        act(state)
    assert state.model_dump() == frozen
    return refused.value.code


def _part(state: Any, content: ContentSet = CONTENT) -> BelongingsPart:
    part = view(state, content, KERNEL, nickname="Ola", start_versions=None).belongings  # type: ignore[attr-defined]
    assert isinstance(part, BelongingsPart)
    return part


def _ctx(state: Any) -> KernelContext:
    return KernelContext(
        content=CONTENT.libraries["v1"],
        config=CONTENT.configs["v1"],
        facts=merged_facts(state, KERNEL),
        draws=Draws(SEED),
    )


def _moved(state: Any, month: int) -> Any:
    core = section(state, GameCore)
    return with_section(state, core.model_copy(update={"current_month": month}))


# --- the offer and its status ------------------------------------------------------------------


def test_the_offer_is_the_arrived_drawn_offer_of_kind_gift_moped() -> None:
    state = _state()
    offer = gift_offer(state, CONTENT.libraries["v1"])
    assert offer is not None and (offer.id, offer.month) == ("M-081", GIFT_MONTH)
    assert gift_offer(_state(offered=None), CONTENT.libraries["v1"]) is None


@pytest.mark.parametrize(
    ("kwargs", "status", "reason"),
    [
        ({}, "available", None),
        ({"month": GIFT_MONTH + 1}, "expired", None),
        (
            {"moped": OwnedMoped(model="new", start_value=29_000, got_month=16, choice_seq=1)},
            "blocked",
            None,
        ),
        ({"licence": False}, "blocked", "Du trenger mopedlappen først."),
    ],
)
def test_the_gift_state_follows_the_month_the_moped_and_the_licence(
    kwargs: dict[str, Any], status: str, reason: str | None
) -> None:
    state = _state(**kwargs)
    month = section(state, GameCore).current_month
    shown = gift_state(
        state, CONTENT.libraries["v1"], CONTENT.configs["v1"], merged_facts(state, KERNEL), month
    )
    assert shown is not None
    assert (shown.status, shown.month, shown.reason) == (status, GIFT_MONTH, reason)


def test_with_no_offer_or_no_item_there_is_no_gift_state() -> None:
    state = _state(offered=None)
    facts = merged_facts(state, KERNEL)
    assert gift_state(state, CONTENT.libraries["v1"], config(), facts, GIFT_MONTH) is None
    offered = _state()
    assert gift_state(offered, NO_ITEM.libraries["v1"], config(), facts, GIFT_MONTH) is None


# --- taking it ---------------------------------------------------------------------------------


def test_taking_the_gift_stores_a_used_moped_with_no_money_moved() -> None:
    """The matrix row «Take»: a used moped, start value 11 645, `gift` true, a record of
    kind `option` on `moped` with option 2, and no ledger entry."""
    state = _with_share_draw(_state(), GIFT_MONTH, 9_999)
    after = _take(state)
    (record,) = section(after, ChoicesSection).records
    assert (record.kind, record.event_id, record.event_version, record.option, record.month) == (
        "option",
        "moped",
        1,
        GIFT_OPTION,
        GIFT_MONTH,
    )
    assert GIFT_OPTION == 2
    assert (record.stress, record.social) == (0, 0)
    book = section(after, LedgerSection)
    assert book.entries == []
    assert book.current.amount == 500
    assert section(after, BelongingsSection).moped == OwnedMoped(
        model="used", start_value=USED, got_month=GIFT_MONTH, choice_seq=record.seq, gift=True
    )
    assert merged_facts(after, KERNEL)[OWNS_MOPED] is True
    assert section(after, BelongingsSection).parents_pay_insurance is False


def test_a_gift_needs_no_money_at_all() -> None:
    """A gift moves no money, so an empty account doesn't refuse it."""
    after = _take(_state(current=0))
    assert section(after, BelongingsSection).moped is not None


def test_the_share_is_drawn_at_the_gift_when_none_is_stored() -> None:
    after = _take(_with_share_draw(_state(), GIFT_MONTH, 0))
    assert section(after, BelongingsSection).parents_pay_insurance is True
    seeded = _take(_state())
    stored = section(seeded, DrawStore).values[store_key(GIFT_MONTH, moped_insurance_share_key())]
    assert section(seeded, BelongingsSection).parents_pay_insurance is (stored < 5_000)


def test_a_stored_share_is_reused_and_nothing_is_drawn() -> None:
    after = _take(_state(parents_pay=True))
    assert section(after, BelongingsSection).parents_pay_insurance is True
    assert section(after, DrawStore).values == {}


def test_the_gifts_costs_run_from_the_next_month_under_its_choice() -> None:
    """The matrix row «Costs and value»: no cost in the gift's month; in May (month 17 is
    May) of the next year insurance 250 and fuel 186 under the gift choice's cause."""
    taken = _take(_state(parents_pay=False))
    seq = section(taken, ChoicesSection).records[0].seq
    assert apply_moped_costs(taken, _ctx(taken), GIFT_MONTH) == taken
    later = _moved(taken, GIFT_MONTH + 12)
    after = apply_moped_costs(later, _ctx(later), GIFT_MONTH + 12)
    assert [(e.cause, e.amount) for e in section(after, LedgerSection).entries] == [
        (f"choice:{seq}", 250),
        (f"choice:{seq}", 186),
    ]


def test_a_gift_kept_26_months_is_worth_7_860() -> None:
    """The PRD addendum's UJ-4: 11 645 × (1 − 0.15 × 26 / 12) = 7 860.375."""
    moped = section(_take(_state()), BelongingsSection).moped
    assert moped is not None
    assert resale_value(config(), moped, GIFT_MONTH + 26) == 7_860


def test_a_gift_moped_can_be_sold_like_a_bought_one() -> None:
    sold = _sell(_moved(_take(_state()), GIFT_MONTH + 26))
    assert section(sold, BelongingsSection).moped is None
    assert section(sold, LedgerSection).current.amount == 500 + 7_860


# --- refusals ----------------------------------------------------------------------------------


def test_taking_before_the_setup_is_done_is_the_wrong_step() -> None:
    assert _refused(_take, _state(gift_done=False)) == "wrong_step"


def test_with_no_offer_the_gift_is_refused() -> None:
    """The matrix row «No offer»."""
    assert _refused(_take, _state(offered=None)) == "invalid_option"


def test_a_month_after_the_offer_the_gift_is_refused() -> None:
    """The matrix row «Late»."""
    assert _refused(_take, _state(GIFT_MONTH + 1)) == "invalid_option"


def test_taking_the_gift_twice_is_refused_also_after_a_sale() -> None:
    """The matrix row «Twice»: taken, or taken and sold later (the sale can't be in the gift's
    month, review of #405), and the next month's offer has run out anyway."""
    taken = _take(_state())
    assert _refused(_take, taken) == "invalid_option"
    sold = _sell(_moved(taken, GIFT_MONTH + 1))
    assert _refused(_take, sold) == "invalid_option"


def test_a_gift_moped_cant_be_sold_in_the_month_it_was_taken() -> None:
    """Review of #405: at 0 months owned rule 14 gives the full used price, so the sale is
    refused in the gift's month and allowed from the next one."""
    taken = _take(_state())
    assert _refused(_sell, taken) == "invalid_option"
    sold = _sell(_moved(taken, GIFT_MONTH + 1))
    assert section(sold, BelongingsSection).moped is None


def test_a_bought_moped_can_still_be_sold_in_its_buying_month() -> None:
    """Only a gift is held back: 8.3's buy and sale in one month stay as they were."""
    bought = _buy(_state(current=20_000))
    assert section(_sell(bought), BelongingsSection).moped is None


@pytest.mark.parametrize(
    ("table", "expected"),
    [
        # No `moped` row for the goal (here: only for another goal): no gift card.
        ([{"option": "moped", "month": 13, "age": 16, "goal": "experience"}], None),
        # The row has closed before the gift's month: it can't be taken.
        ([{"option": "moped", "month": 13, "age": 16, "closes": 16}], "expired"),
    ],
)
def test_the_gift_follows_the_moped_rows_goal_and_months(
    table: list[dict[str, Any]], expected: str | None
) -> None:
    """Review of #405: as a purchase, the gift needs the FR-18 `moped` row for the goal and
    open now."""
    rows = [
        table[0] if row.option == "moped" else row.model_dump(exclude_none=True)
        for row in config().figures.unlock_table.value
    ]
    closed = config(unlock_table=rows)
    content = ContentSet(configs={"v1": closed}, libraries={"v1": _library()})
    state = _state()
    shown = gift_state(
        state, content.libraries["v1"], closed, merged_facts(state, KERNEL), GIFT_MONTH
    )
    assert (shown.status if shown else None) == expected
    assert _refused(lambda s: _take(s, content), state) == "invalid_option"


def test_with_a_moped_bought_first_the_gift_is_refused() -> None:
    """The matrix row «Bought first»: a moped bought in the gift's month."""
    bought = _buy(_state(current=20_000))
    assert _refused(_take, bought) == "invalid_option"


def test_without_the_licence_or_the_item_the_gift_is_refused() -> None:
    assert _refused(_take, _state(licence=False)) == "invalid_option"
    assert _refused(lambda s: _take(s, NO_ITEM), _state()) == "invalid_option"


# --- the view ----------------------------------------------------------------------------------


def test_with_no_offer_the_part_has_no_gift() -> None:
    assert _part(_state(offered=None)).gift is None


def test_an_available_gift_shows_its_card() -> None:
    gift = _part(_state()).gift
    assert gift is not None
    assert gift.model_dump() == {
        "month": GIFT_MONTH,
        "name": "Brukt moped i gave",
        "description": "Rundt sju-åtte år gammel. Den er gratis, men forsikring og bensin "
        "kommer i tillegg.",
        "tip": "En moped taper seg i verdi.",
        "value_text": f"Verdi 11{NBSP}645{NBSP}kr",
        "status": "available",
        "status_text": None,
        "action_label": "Ta imot",
        "locked": False,
        "locked_reason": None,
    }


def test_after_the_take_the_card_says_taken_and_the_owned_row_says_gift() -> None:
    part = _part(_take(_state(parents_pay=False)))
    assert part.gift is not None
    assert (part.gift.status, part.gift.status_text, part.gift.locked) == (
        "taken",
        "Du tok imot mopeden.",
        True,
    )
    assert part.moped is not None
    assert part.moped.sub[0] == "Fikk den i gave."
    assert part.moped.value == USED
    assert part.moped_offers == []


def test_taken_comes_before_expired() -> None:
    gift = _part(_moved(_take(_state()), GIFT_MONTH + 3)).gift
    assert gift is not None and gift.status == "taken"


def test_a_month_later_the_card_says_when_it_ran_out() -> None:
    """The matrix row «Late»: month 17 is May."""
    gift = _part(_state(GIFT_MONTH + 1)).gift
    assert gift is not None
    assert (gift.status, gift.status_text, gift.locked) == (
        "expired",
        "Tilbudet varte ut mai.",
        True,
    )


def test_an_offer_from_an_earlier_year_names_its_year() -> None:
    """Review of #405: month 17 (May) seen from month 25 (the next year) reads with its year,
    as «Hvorfor?» names an earlier year's month (Story 9.1)."""
    gift = _part(_state(25)).gift
    start = config().figures.start_year.value
    assert gift is not None and gift.status_text == f"Tilbudet varte ut mai {start + 1}."


def test_the_owned_gift_cant_be_sold_in_its_month_and_says_why() -> None:
    """Review of #405: «Selg» is locked with its reason in the gift's month, open after."""
    taken = _take(_state())
    moped = _part(taken).moped
    assert moped is not None
    assert (moped.locked, moped.sell_reason) == (True, "Du kan selge gavemopeden fra neste måned.")
    later = _part(_moved(taken, GIFT_MONTH + 1)).moped
    assert later is not None and (later.locked, later.sell_reason) == (False, None)


def test_with_a_moped_owned_the_card_is_blocked() -> None:
    """The matrix row «Bought first»."""
    gift = _part(_buy(_state(current=20_000))).gift
    assert gift is not None
    assert (gift.status, gift.status_text, gift.locked) == (
        "blocked",
        "Du har allerede en moped.",
        True,
    )


GIFT_ENDED = "Spillet er avsluttet, så du kan ikke ta imot mopeden."
GIFT_SETUP = "Du kan ta imot mopeden når oppstarten er ferdig."


@pytest.mark.parametrize(
    ("gift_done", "status", "reason"),
    [
        (False, "active", GIFT_SETUP),
        (True, "completed", GIFT_ENDED),
        # A finished life wins over the setup.
        (False, "completed", GIFT_ENDED),
    ],
)
def test_during_the_setup_or_after_the_life_the_card_is_locked_with_why(
    gift_done: bool, status: str, reason: str
) -> None:
    """#550 (UX-DR11): «Ta imot» says why it is locked."""
    gift = _part(_state(gift_done=gift_done, status=status)).gift
    assert gift is not None and gift.status == "available" and gift.locked
    assert gift.locked_reason == reason


def test_a_gift_not_available_has_no_locked_reason() -> None:
    """#550: a taken, blocked or expired card keeps `status_text` as its reason."""
    for state in (
        _take(_state()),
        _buy(_state(current=20_000)),
        _moved(_state(), GIFT_MONTH + 1),
    ):
        for life in (
            state,
            with_section(
                state, section(state, GameCore).model_copy(update={"status": "completed"})
            ),
        ):
            gift = _part(life).gift
            assert gift is not None and gift.status != "available"
            assert gift.locked_reason is None


def test_a_finished_life_wins_over_the_gifts_sell_reason() -> None:
    """#550: in the gift's month on a finished life, «Selg» says the life is over."""
    taken = _take(_state())
    ended = with_section(taken, section(taken, GameCore).model_copy(update={"status": "completed"}))
    moped = _part(ended).moped
    assert moped is not None
    assert (moped.locked, moped.sell_reason) == (
        True,
        "Spillet er avsluttet, så du kan ikke selge mopeden.",
    )


def test_the_slice_registers_take_gift_moped_now() -> None:
    (registration,) = [a for a in KERNEL.actions if a.type == "take_gift_moped"]
    assert (registration.owner, registration.starts_next_month) == ("belongings", False)
