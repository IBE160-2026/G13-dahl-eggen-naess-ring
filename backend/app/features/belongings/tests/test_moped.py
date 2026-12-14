"""The moped in `belongings` (FR-29, FR-23, FR-48, NFR-7, rule 14, worked example 19; AD-6,
AD-9, AD-21; Story 8.3), engine only: the resale value, the monthly costs and their step,
`buy_moped` and `sell_moped` with their refusals, the parents' insurance share draw, the
fact `owns_moped` and the view part `belongings`.

The test kernel has the `belongings` slice and a stub slice (a slice's tests never import
another slice, AD-21) that provides the facts it reads (`life_goal`, `gift_done`). The
library is the engine fixtures', with the moped's item as v1 writes it (the licence as its
condition). The whole flow on the real v1 content is `backend/tests/test_moped.py`.
"""

import uuid
from typing import Any

import pytest
from pydantic import BaseModel

from app.features.belongings import contrib
from app.features.belongings.engine.moped import (
    OWNS_MOPED,
    BuyMopedAction,
    SellMopedAction,
    apply_moped_costs,
    monthly_fuel,
    monthly_insurance,
    provide_owns_moped,
    resale_value,
    same_month_loss,
)
from app.features.belongings.engine.moped_view import BelongingsPart, build_belongings
from app.features.belongings.engine.section import BelongingsSection, OwnedMoped
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import ContentSet
from app.shared.engine.context import KernelContext, ViewContext
from app.shared.engine.draws import (
    Draws,
    DrawStore,
    moped_insurance_share_key,
    moped_same_month_loss_key,
    store_key,
)
from app.shared.engine.facts import default_facts, merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import config, library, open_option

NBSP = "\u00a0"
USED, NEW = 11_645, 29_000
SEED = 83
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
CONTENT = ContentSet(configs={"v1": config()}, libraries={"v1": library(options={"moped": MOPED})})
NO_ITEM = ContentSet(configs={"v1": config()}, libraries={"v1": library(options={})})


def _state(
    month: int = 16,
    current: int = 20_000,
    savings: int = 0,
    *,
    licence: bool = True,
    moped: OwnedMoped | None = None,
    parents_pay: bool | None = None,
    gift_done: bool = True,
    status: str = "active",
) -> Any:
    """An active life in `month` with the balances, the licence and the moped given."""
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
    state = with_section(state, Stub(gift_done=gift_done))
    owned = BelongingsSection(
        moped_licence_month=13 if licence else None, moped=moped, parents_pay_insurance=parents_pay
    )
    return with_section(state, owned)


def _owned(got: int = 16, model: str = "used", seq: int = 1) -> OwnedMoped:
    start = USED if model == "used" else NEW
    return OwnedMoped(model=model, start_value=start, got_month=got, choice_seq=seq)  # type: ignore[arg-type]


def _with_draw(state: Any, month: int, index: int) -> Any:
    """The share draw pre-filled, as tests force a draw (AD-6)."""
    where = store_key(month, moped_insurance_share_key())
    return with_section(state, DrawStore(values={where: index}))


def _buy(state: Any, model: str = "used", content: ContentSet = CONTENT) -> Any:
    action = BuyMopedAction(type="buy_moped", model=model)  # type: ignore[arg-type]
    return apply(state, action, content, SEED, KERNEL)


def _sell(state: Any, content: ContentSet = CONTENT) -> Any:
    return apply(state, SellMopedAction(type="sell_moped"), content, SEED, KERNEL)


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


# --- the value and the monthly costs ----------------------------------------------------------


@pytest.mark.parametrize(
    ("model", "got", "month", "value"),
    [
        # Worked example 19: used, bought in 16, sold in 40: 11 645 × (1 − 0.15 × 2).
        ("used", 16, 40, 8_152),
        # Sold the month it was got with no stored loss (a moped from before #423): the start
        # value.
        ("used", 16, 16, USED),
        # One month: 11 645 × (1 − 0.0125) = 11 499.4375.
        ("used", 16, 17, 11_499),
        # A new one after a year: 29 000 × 0.85.
        ("new", 13, 25, 24_650),
        # Worked example 19's other rows: a new one after two years, a used one after 7 months.
        ("new", 1, 25, 20_300),
        ("used", 1, 8, 10_626),
        # Never below 20 % of the start value: 64 months would be 0.
        ("used", 1, 65, 2_329),
    ],
)
def test_the_resale_value_falls_15_percent_a_year_to_its_floor(
    model: str, got: int, month: int, value: int
) -> None:
    assert resale_value(config(), _owned(got, model), month) == value


def test_the_floor_holds_at_a_faster_rate() -> None:
    """The matrix row «Floor»: 11 645 after 48 months at 25 % a year is 0 by the formula,
    and the floor's 20 % is 2 329."""
    fast = config(moped_depreciation_rate="0.25")
    assert resale_value(fast, _owned(1), 49) == 2_329


def test_insurance_is_a_twelfth_of_the_year_less_the_parents_share() -> None:
    assert monthly_insurance(config(), None) == 250
    assert monthly_insurance(config(), False) == 250
    assert monthly_insurance(config(), True) == 125
    # A share that doesn't divide evenly rounds the parents' part half up (rule 2).
    assert monthly_insurance(config(moped_parents_insurance_share="0.30"), True) == 175


@pytest.mark.parametrize(
    ("month", "fuel"), [(13, 0), (15, 0), (16, 186), (19, 186), (22, 186), (23, 0), (24, 0)]
)
def test_fuel_runs_from_april_to_october(month: int, fuel: int) -> None:
    assert monthly_fuel(config(), month) == fuel


def test_the_cost_step_charges_nothing_without_a_moped_or_in_the_month_it_was_got() -> None:
    state = _state(17)
    assert apply_moped_costs(state, _ctx(state), 17) == state
    got = _state(16, moped=_owned(16))
    assert apply_moped_costs(got, _ctx(got), 16) == got


def test_the_cost_step_charges_insurance_and_fuel_under_the_buying_choice() -> None:
    """Month 17 (May): insurance 250 and fuel 186, each `out/costs` under choice 4."""
    state = _state(17, current=1_000, moped=_owned(16, seq=4), parents_pay=False)
    after = apply_moped_costs(state, _ctx(state), 17)
    book = section(after, LedgerSection)
    assert [(e.cause, e.amount, e.flow_class, e.part) for e in book.entries] == [
        ("choice:4", 250, "out", "costs"),
        ("choice:4", 186, "out", "costs"),
    ]
    assert book.current.amount == 1_000 - 436
    assert book.choice_money["choice:4"] == -436


def test_in_winter_only_the_insurance_is_charged_and_the_share_halves_it() -> None:
    state = _state(25, current=1_000, moped=_owned(16, seq=4), parents_pay=True)
    after = apply_moped_costs(state, _ctx(state), 25)
    assert [(e.cause, e.amount) for e in section(after, LedgerSection).entries] == [
        ("choice:4", 125)
    ]


def test_the_cost_step_is_charged_even_below_zero() -> None:
    """Row `always`: savings cover first, then the rest is charged below 0."""
    state = _state(17, current=100, savings=200, moped=_owned(16))
    after = apply_moped_costs(state, _ctx(state), 17)
    book = section(after, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (300 - 436, 0)


# --- buying ------------------------------------------------------------------------------------


def test_buying_a_used_moped_pays_it_records_the_choice_and_stores_the_moped() -> None:
    """The matrix row «Buy used»: month 16, the licence, 8 000 + 12 000 kr: 11 645 from the
    current account first, then savings, under the choice."""
    state = _with_draw(_state(16, current=8_000, savings=12_000), 16, 9_999)
    after = _buy(state)
    (record,) = section(after, ChoicesSection).records
    assert (record.kind, record.event_id, record.event_version, record.option, record.month) == (
        "option",
        "moped",
        1,
        0,
        16,
    )
    assert (record.stress, record.social) == (0, 0)
    book = section(after, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (0, 20_000 - USED)
    assert [(e.cause, e.amount, e.flow_class) for e in book.entries] == [
        ("system:savings_cover", USED - 8_000, "internal"),
        (f"choice:{record.seq}", USED, "out"),
    ]
    moped = section(after, BelongingsSection).moped
    assert moped is not None
    assert moped.model_copy(update={"same_month_loss": 0}) == OwnedMoped(
        model="used", start_value=USED, got_month=16, choice_seq=record.seq
    )
    # #423: the loss if sold this month, 10-20 % of the price.
    assert round(USED * 0.10) <= moped.same_month_loss <= round(USED * 0.20)
    assert provide_owns_moped(after) is True
    assert merged_facts(after, KERNEL)[OWNS_MOPED] is True
    # The draw said no (9 999 is not below 5 000).
    assert section(after, BelongingsSection).parents_pay_insurance is False


def test_a_new_moped_costs_29_000() -> None:
    after = _buy(_state(16, current=30_000), "new")
    moped = section(after, BelongingsSection).moped
    assert moped is not None and (moped.model, moped.start_value) == ("new", NEW)
    assert section(after, LedgerSection).current.amount == 1_000


def test_the_share_is_drawn_at_the_first_moped_and_reused_after() -> None:
    """The matrix row «Share draw»: the draw says yes (index 0 is below 5 000), so the
    parents pay half; a later moped reads the stored result and draws nothing."""
    state = _with_draw(_state(16, current=40_000), 16, 0)
    first = _buy(state)
    assert section(first, BelongingsSection).parents_pay_insurance is True
    sold = _sell(first)
    later = _buy(sold)
    assert section(later, BelongingsSection).parents_pay_insurance is True
    assert section(later, DrawStore) == section(first, DrawStore)
    # Moved on to month 20 with the store emptied: still no new draw, the section holds it.
    moved = with_section(
        with_section(sold, section(sold, GameCore).model_copy(update={"current_month": 20})),
        DrawStore(),
    )
    again = _buy(moved)
    # Only #423's same-month loss is drawn; the share isn't.
    assert set(section(again, DrawStore).values) == {store_key(20, moped_same_month_loss_key())}
    assert section(again, BelongingsSection).parents_pay_insurance is True


def test_the_share_draw_is_the_seeded_draw_when_nothing_is_stored() -> None:
    after = _buy(_state(16, current=20_000))
    stored = section(after, DrawStore).values[store_key(16, moped_insurance_share_key())]
    assert 0 <= stored < 10_000
    assert section(after, BelongingsSection).parents_pay_insurance is (stored < 5_000)


def test_a_free_moped_pays_nothing_and_is_still_owned() -> None:
    """A price of 0 is allowed by the config; `ledger.pay` refuses 0, so nothing is paid."""
    free = ContentSet(
        configs={"v1": config(price_moped_used=0)},
        libraries={"v1": library(options={"moped": MOPED})},
    )
    after = _buy(_with_draw(_state(16), 16, 9_999), content=free)
    assert section(after, LedgerSection).entries == []
    assert section(after, BelongingsSection).moped is not None


def test_buying_before_the_setup_is_done_is_the_wrong_step() -> None:
    assert _refused(_buy, _state(16, gift_done=False)) == "wrong_step"


@pytest.mark.parametrize("model", ["used", "new"])
def test_before_month_13_buying_is_refused(model: str) -> None:
    """The matrix row «Too early»: month 12, everything else in place."""
    assert _refused(lambda s: _buy(s, model), _state(12, current=40_000)) == "invalid_option"


def test_without_the_licence_buying_is_refused() -> None:
    """The matrix row «No licence»."""
    assert _refused(_buy, _state(13, current=40_000, licence=False)) == "invalid_option"


def test_a_second_moped_is_refused() -> None:
    """The matrix row «Second moped»."""
    state = _state(20, current=40_000, moped=_owned(16))
    assert _refused(_buy, state) == "invalid_option"
    assert _refused(lambda s: _buy(s, "new"), state) == "invalid_option"


def test_a_moped_the_money_cant_pay_is_refused() -> None:
    """The matrix row «Can't pay»: 9 000 kr in all, used."""
    assert _refused(_buy, _state(16, current=4_000, savings=5_000)) == "invalid_option"


def test_with_no_item_or_no_row_buying_is_refused() -> None:
    assert _refused(lambda s: _buy(s, content=NO_ITEM), _state(16)) == "invalid_option"


# --- selling -----------------------------------------------------------------------------------


def test_selling_receives_the_value_under_its_own_choice_and_drops_the_moped() -> None:
    """Worked example 19's sale: used, got in 16, sold in 40 for 8 152 kr."""
    state = _state(40, current=0, moped=_owned(16, seq=3))
    after = _sell(state)
    (record,) = section(after, ChoicesSection).records
    assert (record.kind, record.event_id, record.option, record.month) == ("option", "moped", 1, 40)
    book = section(after, LedgerSection)
    cause = f"choice:{record.seq}"
    assert [(e.cause, e.amount, e.flow_class, e.part) for e in book.entries] == [
        (cause, 8_152, "in", "other")
    ]
    assert book.current.amount == 8_152
    assert book.choice_money[cause] == 8_152
    assert section(after, BelongingsSection).moped is None
    assert merged_facts(after, KERNEL)[OWNS_MOPED] is False


# --- #423: a bought moped sold in its buying month ---------------------------------------


@pytest.mark.parametrize(("index", "loss"), [(0, 1_165), (5_000, 1_747), (10_000, 2_329)])
def test_the_same_month_loss_runs_from_10_to_20_percent(index: int, loss: int) -> None:
    """#423: index 0 is the minimum share (0.10 × 11 645 = 1 164.5, half up), the last index
    the maximum (0.20 × 11 645 = 2 329), the middle 0.15 (1 746.75)."""
    assert same_month_loss(config(), USED, index) == loss


def test_a_bought_moped_sold_in_its_month_returns_the_price_less_the_stored_loss() -> None:
    """#423: the draw is made and stored when the moped is bought (AD-6), the bank shows the
    value the sale gets, and the sale receives it."""
    state = with_section(
        _state(16, current=20_000),
        DrawStore(values={store_key(16, moped_same_month_loss_key()): 10_000}),
    )
    bought = _buy(state)
    moped = section(bought, BelongingsSection).moped
    assert moped is not None and moped.same_month_loss == 2_329
    assert section(bought, DrawStore).values[store_key(16, moped_same_month_loss_key())] == 10_000
    assert _part(bought).moped is not None and _part(bought).moped.value == USED - 2_329
    sold = _sell(bought)
    (_, sale) = section(sold, ChoicesSection).records
    received = [
        e.amount for e in section(sold, LedgerSection).entries if e.cause == f"choice:{sale.seq}"
    ]
    assert received == [USED - 2_329]


def test_the_same_month_loss_is_the_seeded_draw_and_the_same_on_a_reload() -> None:
    """#423: with nothing pre-filled the seeded draw is stored; the stored state (a reload)
    sells for the same amount every time."""
    bought = _buy(_state(16, current=20_000))
    index = section(bought, DrawStore).values[store_key(16, moped_same_month_loss_key())]
    loss = same_month_loss(config(), USED, index)
    reloaded = type(bought).model_validate(bought.model_dump())
    assert resale_value(config(), section(reloaded, BelongingsSection).moped, 16) == USED - loss  # type: ignore[arg-type]
    assert (
        section(_sell(reloaded), LedgerSection).current.amount
        == section(_sell(bought), LedgerSection).current.amount
    )


def test_a_second_moped_in_the_same_month_loses_its_own_prices_share() -> None:
    """#423: the store keeps the index, so a new moped bought after selling a used one in the
    same month loses the same share of its own price."""
    state = with_section(
        _state(16, current=60_000),
        DrawStore(values={store_key(16, moped_same_month_loss_key()): 0}),
    )
    again = _buy(_sell(_buy(state)), "new")
    moped = section(again, BelongingsSection).moped
    assert moped is not None and moped.same_month_loss == 2_900


def test_from_the_next_month_the_loss_is_gone_and_the_value_falls_by_the_rate() -> None:
    moped = _owned(16).model_copy(update={"same_month_loss": 2_000})
    assert resale_value(config(), moped, 17) == 11_499


def test_selling_with_no_moped_is_refused() -> None:
    """The matrix row «Sell none»."""
    assert _refused(_sell, _state(40)) == "invalid_option"


def test_selling_before_the_setup_is_done_is_the_wrong_step() -> None:
    assert _refused(_sell, _state(16, moped=_owned(16), gift_done=False)) == "wrong_step"


def test_the_cost_step_stops_after_the_sale() -> None:
    """A moped sold in month m is last charged in m: m + 1's step charges nothing."""
    sold = _sell(_state(40, moped=_owned(16)))
    nxt = with_section(sold, section(sold, GameCore).model_copy(update={"current_month": 41}))
    assert apply_moped_costs(nxt, _ctx(nxt), 41) == nxt


# --- the view ---------------------------------------------------------------------------------


def _offers(part: BelongingsPart) -> list[tuple[str, str, str | None, bool]]:
    return [(o.model, o.status, o.status_text, o.locked) for o in part.moped_offers]


def test_with_the_licence_and_money_both_rows_are_available_used_first() -> None:
    part = _part(_state(16, current=30_000))
    assert _offers(part) == [("used", "available", None, False), ("new", "available", None, False)]
    used = part.moped_offers[0]
    assert used.model_dump() == {
        "option": "moped",
        "model": "used",
        "name": "Brukt moped",
        "description": "Rundt sju-åtte år gammel, fra en privat selger. Forsikring og bensin "
        "kommer i tillegg.",
        "tip": "En moped taper seg i verdi.",
        "price": USED,
        "price_text": f"11{NBSP}645{NBSP}kr",
        "status": "available",
        "status_text": None,
        "action_label": "Kjøp brukt moped",
        "locked": False,
        "confirm": {
            "heading": "Vil du kjøpe dette?",
            "lines": [
                f"Brukt moped koster 11{NBSP}645{NBSP}kr.",
                "Pengene tas fra brukskontoen.",
                "Kjøpet kan ikke angres.",
            ],
            "confirm_label": "Kjøp brukt moped",
        },
        "locked_reason": None,
    }
    assert part.moped_offers[1].action_label == "Kjøp ny moped"
    assert part.moped is None


def test_a_row_that_cant_be_bought_has_no_confirm_sheet() -> None:
    """#382: only an available row asks; a locked, blocked or short row sends nothing."""
    assert [o.confirm for o in _part(_state(12, current=30_000)).moped_offers] == [None, None]
    blocked = _part(_state(13, current=30_000, licence=False)).moped_offers
    assert [o.confirm for o in blocked] == [None, None]
    assert [o.confirm for o in _part(_state(16, current=4_000, savings=5_000)).moped_offers] == [
        None,
        None,
    ]


def test_before_month_13_the_rows_are_locked_from_16() -> None:
    assert _offers(_part(_state(12, current=30_000))) == [
        ("used", "locked", "fra 16 år", True),
        ("new", "locked", "fra 16 år", True),
    ]


def test_without_the_licence_the_rows_are_blocked_with_the_items_line() -> None:
    line = "Du trenger mopedlappen først."
    assert _offers(_part(_state(13, current=30_000, licence=False))) == [
        ("used", "blocked", line, True),
        ("new", "blocked", line, True),
    ]


def test_short_of_money_a_row_says_what_it_lacks() -> None:
    """The matrix row «Can't pay»: 9 000 kr in all lacks 2 645 for the used one."""
    assert _offers(_part(_state(16, current=4_000, savings=5_000))) == [
        ("used", "missing_money", f"Mangler 2{NBSP}645{NBSP}kr", True),
        ("new", "missing_money", f"Mangler 20{NBSP}000{NBSP}kr", True),
    ]


def test_during_the_setup_or_after_the_life_the_rows_are_locked() -> None:
    for part in (_part(_state(16, gift_done=False)), _part(_state(16, status="completed"))):
        assert all(o.locked and o.confirm is None for o in part.moped_offers)


ENDED = "Spillet er avsluttet, så du kan ikke kjøpe noe."
SETUP = "Du kan kjøpe når oppstarten er ferdig."


@pytest.mark.parametrize(
    ("gift_done", "status", "reason"),
    [
        (False, "active", SETUP),
        (True, "completed", ENDED),
        # A finished life wins over the setup.
        (False, "completed", ENDED),
        (True, "active", None),
    ],
)
def test_an_available_row_says_why_it_is_locked(
    gift_done: bool, status: str, reason: str | None
) -> None:
    """#549 (UX-DR11): an available row the player can't act on carries the engine's reason."""
    part = _part(_state(16, current=30_000, gift_done=gift_done, status=status))
    assert [(o.status, o.locked_reason) for o in part.moped_offers] == [
        ("available", reason),
        ("available", reason),
    ]


@pytest.mark.parametrize(("gift_done", "status"), [(False, "active"), (True, "completed")])
def test_another_status_has_no_locked_reason(gift_done: bool, status: str) -> None:
    """#549: a locked, blocked or short row keeps `status_text` as its reason."""
    for state in (
        _state(12, current=30_000, gift_done=gift_done, status=status),
        _state(13, current=30_000, licence=False, gift_done=gift_done, status=status),
        _state(16, current=4_000, savings=5_000, gift_done=gift_done, status=status),
    ):
        offers = _part(state).moped_offers
        assert offers and all(o.status != "available" for o in offers)
        assert [o.locked_reason for o in offers] == [None, None]


def test_with_no_item_there_are_no_rows() -> None:
    assert _part(_state(16), NO_ITEM).moped_offers == []


def test_an_owned_moped_has_no_rows_and_shows_its_value_and_sell() -> None:
    part = _part(_state(40, moped=_owned(16), parents_pay=False))
    assert part.moped_offers == []
    assert part.moped is not None
    assert part.moped.model_dump() == {
        "model": "used",
        "name": "Mopeden din",
        "value": 8_152,
        "value_text": f"8{NBSP}152{NBSP}kr",
        "value_label": "Verdi nå",
        "sub": [
            f"Kjøpt for 11{NBSP}645{NBSP}kr.",
            f"Forsikring 250{NBSP}kr i måneden, og bensin deler av året.",
        ],
        "action_label": "Selg",
        "locked": False,
        "sheet_heading": "Selge mopeden?",
        "sheet_value": f"Du får 8{NBSP}152{NBSP}kr nå.",
        "sheet_changes": "Fra neste måned slipper du forsikring og bensin, og du tar bussen "
        "igjen. Mopeden forsvinner fra rommet ditt.",
        "sheet_confirm": "Selg mopeden",
        "sell_reason": None,
    }


@pytest.mark.parametrize(
    ("gift_done", "status", "reason"),
    [
        (False, "active", "Du kan selge mopeden når oppstarten er ferdig."),
        (True, "completed", "Spillet er avsluttet, så du kan ikke selge mopeden."),
        # A finished life wins over the setup.
        (False, "completed", "Spillet er avsluttet, så du kan ikke selge mopeden."),
        (True, "active", None),
    ],
)
def test_the_owned_mopeds_sell_says_why_it_is_locked(
    gift_done: bool, status: str, reason: str | None
) -> None:
    """#550 (UX-DR11): «Selg» is locked with the engine's reason in the setup and on a
    finished life."""
    state = _state(40, moped=_owned(16), parents_pay=False, gift_done=gift_done, status=status)
    moped = _part(state).moped
    assert moped is not None
    assert (moped.locked, moped.sell_reason) == (reason is not None, reason)


def test_with_the_parents_share_the_insurance_line_says_they_pay_part() -> None:
    moped = _part(_state(20, moped=_owned(16), parents_pay=True)).moped
    assert moped is not None
    assert moped.sub[1] == (
        f"Forsikring 125{NBSP}kr i måneden, fordi foreldrene dine betaler en del. Bensin deler av "
        "året."
    )


def test_an_owned_moped_in_a_finished_life_is_locked() -> None:
    moped = _part(_state(40, moped=_owned(16), status="completed")).moped
    assert moped is not None and moped.locked


def test_with_no_playthrough_there_is_no_part() -> None:
    vctx = ViewContext(
        state=None,
        content=None,
        config=None,
        facts=default_facts(),
        nickname="Ola",
        start_content=CONTENT.libraries["v1"],
        start_config=CONTENT.configs["v1"],
        pending="none",
    )
    assert build_belongings(vctx) is None


def test_the_slice_registers_the_actions_the_cost_step_the_fact_and_the_part() -> None:
    assert {a.type for a in KERNEL.actions if a.owner == "belongings"} == {
        "buy_moped",
        "sell_moped",
        "take_gift_moped",
        # Story 8.5.
        "borrow_car",
    }
    # Story 8.5 adds the car licence draw (21) and the car's fuel (25).
    assert [(s.owner, s.order) for s in KERNEL.slot_steps("fixed_costs")] == [
        ("belongings", 20),
        ("belongings", 21),
        ("belongings", 25),
    ]
    assert [(f.name, f.order) for f in KERNEL.facts if f.name == OWNS_MOPED] == [(OWNS_MOPED, 91)]
    assert "belongings" in {p.name for p in KERNEL.view_parts}
