"""The moped through the whole kernel (FR-29, FR-23, FR-24, FR-34, FR-42, FR-48, NFR-7;
rule 14, worked example 19; AD-6, AD-9, AD-16, AD-21; Story 8.3), row by row of the spec's
I/O matrix: `belongings`' `buy_moped` pays and stores the moped, the fixed-cost step charges
its insurance and fuel under the buying choice while `money` leaves out the ticket,
`sell_moped` receives the resale value, and the fact `owns_moped` moves the room's moped
layer, the bank's rows, /aaret's unlock list and the moped expenses. It runs
`build_kernel()` on the real v1 content, whose item `options/moped.yaml`, texts and figures
are what this story adds.
"""

import uuid
from functools import cache
from typing import Any

import pytest

from app.features.belongings.engine.moped import BuyMopedAction, SellMopedAction
from app.features.belongings.engine.section import BelongingsSection
from app.features.credit.engine.crisis_month import CrisisChoiceAction
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.phone.engine.options import TakeOptionAction
from app.features.year.engine.choices import ending_choices
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import ContentSet
from app.shared.engine.draws import DrawStore, moped_insurance_share_key, pengegave_key, store_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.ledger import Balance, LedgerSection, entry_id
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view

KERNEL = build_kernel()
SEED = 8030
NBSP = "\u00a0"
USED = 11_645
INSURANCE, FUEL, TICKET = 250, 186, 238
TRANSPORT = "system:transport"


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


def _past_gift() -> Any:
    """Started on v1 for goal 1, a look picked and a gift of 20 000 put in savings."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 20000}))
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    state = _apply(state, start)
    for action in (
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = _apply(state, action)
    return state


def _next(state: Any) -> Any:
    """Answers the month's event with its first free option, ignores a crisis (Story 7.7),
    or continues."""
    shown = _view(state)
    if shown.pending == "event":
        free = [o.option for o in shown.event.options if o.amount == 0 and not o.locked]
        return _apply(state, EventChoiceAction(type="event_choice", option=free[0]))
    if shown.pending == "crisis_step":
        return _apply(state, CrisisChoiceAction(type="crisis_choice", option="ignore"))
    version = section(state, GameCore).plan_version
    return _apply(state, ContinueAction(type="continue", plan_version=version))


def _month(state: Any) -> int:
    return section(state, GameCore).current_month


@cache
def _at(month: int) -> Any:
    """A life played on v1 until `month` has opened (no licence, no moped)."""
    state = _past_gift() if month <= 13 else _at(13)
    while _month(state) < month:
        state = _next(state)
    return state


def _with_money(state: Any, current: int, savings: int = 0) -> Any:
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


def _with_licence(state: Any) -> Any:
    owned = section(state, BelongingsSection)
    return with_section(state, owned.model_copy(update={"moped_licence_month": 13}))


def _with_share(state: Any, index: int) -> Any:
    """The parents' share draw pre-filled at the open month (AD-6): below 5 000 says yes."""
    store = section(state, DrawStore)
    where = store_key(_month(state), moped_insurance_share_key())
    return with_section(state, DrawStore(values={**store.values, where: index}))


def _buy(state: Any, model: str = "used") -> Any:
    return _apply(state, BuyMopedAction(type="buy_moped", model=model))  # type: ignore[arg-type]


def _sell(state: Any) -> Any:
    return _apply(state, SellMopedAction(type="sell_moped"))


def _refused(act: Any, state: Any) -> str:
    frozen = state.model_dump()
    with pytest.raises(ActionRefused) as refused:
        act(state)
    assert state.model_dump() == frozen
    return refused.value.code


def _rows(state: Any) -> list[tuple[str, str, str | None, bool]]:
    return [
        (o.model, o.status, o.status_text, o.locked) for o in _view(state).belongings.moped_offers
    ]


def _layer(state: Any) -> str:
    return {layer.layer: layer.state for layer in _view(state).room.layers}["moped"]


def _ready() -> Any:
    """Month 16 (April, 16 years old) with the licence and 20 000 kr, the share drawn no."""
    return _with_share(_with_licence(_with_money(_at(16), 20_000)), 9_999)


@cache
def _bought() -> Any:
    return _buy(_ready())


def _buy_cause(state: Any) -> str:
    moped = section(state, BelongingsSection).moped
    assert moped is not None
    return f"choice:{moped.choice_seq}"


@cache
def _owned_months() -> tuple[Any, dict[int, list[tuple[str, int]]]]:
    """The used moped bought in 16 and kept to month 40, with each month's moped and
    ticket entries (cause, amount) as that month opened."""
    state = _bought()
    cause = _buy_cause(state)
    seen: dict[int, list[tuple[str, int]]] = {}
    while _month(state) < 40:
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
def _sold_in_40() -> Any:
    return _sell(_owned_months()[0])


# --- Buy used -------------------------------------------------------------------------------


def test_buy_used_pays_11_645_under_its_choice_and_the_bank_shows_the_moped() -> None:
    """The matrix row «Buy used»: month 16, the licence, 20 000 kr."""
    state, after = _ready(), _bought()
    (record,) = [r for r in section(after, ChoicesSection).records if r.event_id == "moped"]
    assert (record.kind, record.option, record.month) == ("option", 0, 16)
    cause = f"choice:{record.seq}"
    new_entries = section(after, LedgerSection).entries[
        len(section(state, LedgerSection).entries) :
    ]
    assert [(e.cause, e.amount, e.flow_class, e.part) for e in new_entries] == [
        (cause, USED, "out", "purchases")
    ]
    assert section(after, LedgerSection).current.amount == 20_000 - USED
    assert merged_facts(after, KERNEL)["owns_moped"] is True
    part = _view(after).belongings
    assert part.moped_offers == []
    assert part.moped is not None
    # #423: in the buying month the value is the price less the stored same-month loss.
    owned = section(after, BelongingsSection).moped
    assert owned is not None and 1_165 <= owned.same_month_loss <= 2_329
    value = f"{USED - owned.same_month_loss:,}".replace(",", NBSP)
    assert (part.moped.name, part.moped.value_text, part.moped.action_label) == (
        "Mopeden din",
        f"{value}{NBSP}kr",
        "Selg",
    )
    assert part.moped.sub == [
        f"Kjøpt for 11{NBSP}645{NBSP}kr.",
        f"Forsikring 250{NBSP}kr i måneden, og bensin deler av året.",
    ]
    # No result: buying changes the room through the fact on the next view.
    assert after.results == state.results  # type: ignore[attr-defined]


def test_before_buying_both_rows_are_available_and_phone_never_lists_the_moped() -> None:
    state = _ready()
    assert _rows(state) == [
        ("used", "available", None, False),
        ("new", "missing_money", f"Mangler 9{NBSP}000{NBSP}kr", True),
    ]
    used = _view(state).belongings.moped_offers[0]
    assert (used.name, used.price_text, used.action_label) == (
        "Brukt moped",
        f"11{NBSP}645{NBSP}kr",
        "Kjøp brukt moped",
    )
    # #382: the available row asks once in its confirm sheet; the short one has none.
    assert used.confirm is not None
    assert used.confirm.confirm_label == "Kjøp brukt moped"
    assert _view(state).belongings.moped_offers[1].confirm is None
    assert used.tip == "En moped taper seg i verdi for hvert år du har den."
    assert "moped" not in [o.option for o in _view(state).phone.options]
    with pytest.raises(ActionRefused) as refused:
        _apply(state, TakeOptionAction(type="take_option", option="moped"))
    assert refused.value.code == "invalid_option"


def test_a_new_moped_is_bought_for_29_000() -> None:
    after = _buy(_with_licence(_with_money(_at(16), 30_000)), "new")
    moped = section(after, BelongingsSection).moped
    assert moped is not None and (moped.model, moped.start_value) == ("new", 29_000)


# --- the room and /aaret --------------------------------------------------------------------


def test_the_room_shows_the_moped_while_owned_and_none_after_the_sale() -> None:
    """AC 2: owned, the hub's moped layer is `owned`; after a sale in the bank it is `none`
    on the next view."""
    assert _layer(_ready()) == "none"
    assert _layer(_bought()) == "owned"
    assert "Mopeden står utenfor vinduet" in _view(_bought()).room.alt
    assert _layer(_sell(_bought())) == "none"


def test_year_page_hides_egen_moped_while_owned() -> None:
    """/aaret's unlock list leaves out an option the player holds (`held_flag`)."""
    assert "moped" in [row.option for row in _view(_ready()).year.unlocks]
    assert "moped" not in [row.option for row in _view(_bought()).year.unlocks]
    assert "moped" in [row.option for row in _view(_sell(_bought())).year.unlocks]


# --- Costs and example 19 -------------------------------------------------------------------


def test_month_16_has_no_moped_cost() -> None:
    """In the buying month the buy's cause has one entry: the purchase at the moped's price."""
    state = _bought()
    cause = _buy_cause(state)
    entries = [e for e in section(state, LedgerSection).entries if e.cause == cause]
    assert [(e.part, e.amount, e.flow_class) for e in entries] == [("purchases", USED, "out")]


def test_months_17_to_40_charge_insurance_and_fuel_in_april_to_october_and_no_ticket() -> None:
    """The matrix row «Costs»: from the month after buying, insurance every month and fuel
    in April-October (calendar months 4-10), under the buying choice; from 18 (month 37)
    `money` charges no ticket while the moped is owned."""
    state, seen = _owned_months()
    cause = _buy_cause(state)
    assert sorted(seen) == list(range(17, 41))
    for month, entries in seen.items():
        calendar = (month - 1) % 12 + 1
        expected = [(cause, INSURANCE)] + ([(cause, FUEL)] if 4 <= calendar <= 10 else [])
        assert entries == expected, month


def test_example_19_insurance_is_6_000_and_the_sale_gets_8_152() -> None:
    """Worked example 19: used, bought in 16, sold in 40: insurance 24 × 250 = 6 000, and
    the sale receives 8 152 kr under its own choice."""
    _, seen = _owned_months()
    insurance = sum(a for entries in seen.values() for c, a in entries if a == INSURANCE)
    assert insurance == 6_000
    sold = _sold_in_40()
    record = section(sold, ChoicesSection).records[-1]
    assert (record.event_id, record.option, record.month) == ("moped", 1, 40)
    entry = section(sold, LedgerSection).entries[-1]
    assert (entry.cause, entry.amount, entry.flow_class, entry.part) == (
        f"choice:{record.seq}",
        8_152,
        "in",
        "other",
    )
    assert section(sold, BelongingsSection).moped is None


def test_month_41_opens_with_the_ticket_and_no_moped_cost() -> None:
    sold = _sold_in_40()
    cause = _buy_cause(_owned_months()[0])
    state = sold
    while _month(state) < 41:
        state = _next(state)
    entries = [(e.cause, e.amount) for e in section(state, LedgerSection).entries]
    assert (TRANSPORT, TICKET) in entries
    assert not any(c == cause for c, _ in entries)


def test_the_bank_shows_the_value_falling_with_the_months() -> None:
    state, _ = _owned_months()
    moped = _view(state).belongings.moped
    assert (moped.value, moped.sheet_value) == (8_152, f"Du får 8{NBSP}152{NBSP}kr nå.")


# --- the ending -----------------------------------------------------------------------------


def _ending(state: Any) -> dict[str, Any]:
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
    return {choice.id: choice for choice in choices}


def test_the_ending_names_the_sale_as_a_sale_with_what_it_brought_in() -> None:
    """AC 3 and the PR #400 review: the sale's choice money is its value, and the ending
    titles it «Selge mopeden» (T-625), says what it brought in (T-627) and gives its own tip
    (T-628), not the buy's «Egen moped»."""
    sold = _sold_in_40()
    sale = section(sold, ChoicesSection).records[-1]
    assert section(sold, LedgerSection).choice_money[f"choice:{sale.seq}"] == 8_152
    entry = _ending(sold)[f"choice:{sale.seq}"]
    assert (entry.title, entry.amount) == ("Selge mopeden", 8_152)
    assert entry.line == (
        f"Salget ga deg 8{NBSP}152{NBSP}kr, og etter det slapp du forsikring og bensin."
    )
    assert entry.tip == (
        "Jo før du selger, jo mer får du igjen, fordi mopeden taper seg i verdi hvert år."
    )


def test_the_ending_gives_the_buy_no_grown_figure() -> None:
    """The PR #400 review: the buy is ranked by what owning cost (the price, the insurance
    and the fuel), but its line (T-626) has no figure, since growing that sum from the
    buying month and leaving out the tickets the moped saved would overstate it."""
    sold = _sold_in_40()
    buy = _ending(sold)[_buy_cause(_owned_months()[0])]
    assert buy.title == "Egen moped"
    assert buy.amount < -USED - 6_000
    assert buy.line == (
        "Uten mopeden hadde du sluppet kjøpet, forsikringen og bensinen, men tatt bussen og "
        "betalt billetten selv fra du fylte 18."
    )
    assert buy.tip == "En moped taper seg i verdi for hvert år du har den."


def test_hvorfor_names_the_buy_egen_moped_and_the_sale_selge_mopeden() -> None:
    """The PR #400 review: «Hvorfor?» on the buy's entry names the item, on the sale's
    entry the sale (T-625)."""
    for state, text in ((_bought(), "«Egen moped»"), (_sold_in_40(), "«Selge mopeden»")):
        entries = section(state, LedgerSection).entries
        last = entry_id(_month(state), len(entries) - 1)
        assert entries[-1].cause.startswith("choice:")
        (explained,) = [e for e in _view(state).explain.entries if e.entry_id == last]
        assert explained.lines[0].text.endswith(f"valgte du {text}."), explained.lines[0].text


def test_forenklet_d8_from_the_buy_and_d9_from_the_first_running_cost() -> None:
    """Story 9.3's triggers through the whole kernel: D8 on the bank from the buying month,
    D9 once insurance is charged (month 40 here), neither after the sale's month."""

    def moped_notes(state: Any) -> list[tuple[str, str]]:
        notes = _view(state).explain.disclosures
        return [(n.id, n.screen) for n in notes if n.id in {"D8", "D9"}]

    assert moped_notes(_bought()) == [("D8", "bank")]
    assert moped_notes(_owned_months()[0]) == [("D8", "bank"), ("D9", "bank")]
    state = _sold_in_40()
    while _month(state) < 41:
        state = _next(state)
    assert moped_notes(state) == []


# --- the share draw -------------------------------------------------------------------------


def test_with_the_share_the_parents_pay_half_and_a_later_moped_keeps_it() -> None:
    """The matrix row «Share draw»: the draw says yes, so the player pays 125 a month; a
    later moped reuses the stored result."""
    first = _buy(_with_share(_ready(), 0))
    assert section(first, BelongingsSection).parents_pay_insurance is True
    assert _view(first).belongings.moped.sub[1].startswith(f"Forsikring 125{NBSP}kr i måneden")
    later = _buy(_with_share(_sell(first), 9_999))
    assert section(later, BelongingsSection).parents_pay_insurance is True
    nxt = later
    while _month(nxt) < 17:
        nxt = _next(nxt)
    cause = _buy_cause(later)
    assert [
        (e.cause, e.amount) for e in section(nxt, LedgerSection).entries if e.cause == cause
    ] == [
        (cause, 125),
        (cause, FUEL),
    ]


# --- refusals -------------------------------------------------------------------------------


def test_without_the_licence_the_rows_are_blocked_and_buying_is_refused() -> None:
    """The matrix row «No licence»: month 13, no licence."""
    state = _with_money(_at(13), 40_000)
    line = "Du trenger mopedlappen først."
    assert _rows(state) == [("used", "blocked", line, True), ("new", "blocked", line, True)]
    assert _refused(_buy, state) == "invalid_option"


def test_before_month_13_the_rows_are_locked_from_16_and_buying_is_refused() -> None:
    """The matrix row «Too early»: month 12."""
    state = _with_licence(_with_money(_at(12), 40_000))
    assert _rows(state) == [
        ("used", "locked", "fra 16 år", True),
        ("new", "locked", "fra 16 år", True),
    ]
    assert _refused(_buy, state) == "invalid_option"


def test_a_second_moped_is_refused_and_no_rows_show() -> None:
    """The matrix row «Second moped»."""
    owned = _with_money(_bought(), 40_000)
    assert _rows(owned) == []
    assert _refused(_buy, owned) == "invalid_option"
    assert _refused(lambda s: _buy(s, "new"), owned) == "invalid_option"


def test_9_000_in_all_lacks_2_645_and_is_refused() -> None:
    """The matrix row «Can't pay»."""
    state = _with_licence(_with_money(_at(16), 4_000, 5_000))
    assert _rows(state)[0] == ("used", "missing_money", f"Mangler 2{NBSP}645{NBSP}kr", True)
    assert _refused(_buy, state) == "invalid_option"


def test_selling_with_no_moped_is_refused_and_shows_no_owned_row() -> None:
    """The matrix row «Sell none»."""
    state = _ready()
    assert _view(state).belongings.moped is None
    assert _refused(_sell, state) == "invalid_option"
