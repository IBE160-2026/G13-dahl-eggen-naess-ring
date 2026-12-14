"""The moped licence through the whole kernel (FR-28, FR-48, FR-18, FR-34, NFR-7; AD-9,
AD-16, AD-21; Story 8.2), row by row of the spec's I/O matrix: `phone`'s `take_option`
pays the FR-18 row's price, `belongings`' effect `licence` stores the licence, and the
fact `has_moped_licence` it provides moves the bank's list, the offer's thread and the
room's licence layer. It runs `build_kernel()` on the real v1 content, whose item
`options/moped_licence.yaml`, offer M-080 and figures are what this story adds.
"""

import uuid
from functools import cache
from typing import Any

import pytest

from app.features.belongings.engine.section import BelongingsSection
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.phone.engine.messages import propose_offer_messages
from app.features.phone.engine.options import TakeOptionAction
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import ContentSet
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws, DrawStore, pengegave_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view

KERNEL = build_kernel()
SEED = 8020
NBSP = " "
PRICE = 12_000
OPTION = "moped_licence"


@cache
def _content() -> ContentSet:
    """Library v1 and config v1 as the repo has them."""
    content = load_content(CONTENT_ROOT, KERNEL.effect_table)
    return ContentSet(
        configs={"v1": content.configs["v1"]}, libraries={"v1": content.libraries["v1"]}
    )


def _view(state: Any) -> Any:
    return view(state, _content(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _past_gift(goal: str = "save_big") -> Any:
    """Started on v1, a look picked and a gift of 20 000 put in savings."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 20000}))
    start = StartAction(type="start", life_goal=goal, library_version="v1")  # type: ignore[arg-type]
    state = apply(state, start, _content(), SEED, KERNEL)
    for action in (
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = apply(state, action, _content(), SEED, KERNEL)
    return state


def _answer_or_continue(state: Any) -> Any:
    """Answers the month's event with its first free option, or continues."""
    shown = _view(state)
    if shown.pending == "event":
        free = [o.option for o in shown.event.options if o.amount == 0 and not o.locked]
        action: Any = EventChoiceAction(type="event_choice", option=free[0])
    else:
        version = section(state, GameCore).plan_version
        action = ContinueAction(type="continue", plan_version=version)
    return apply(state, action, _content(), SEED, KERNEL)


@cache
def _month_13() -> Any:
    """A life played on v1 until month 13 (January, age 16) has opened."""
    state = _past_gift()
    while section(state, GameCore).current_month < 13:
        state = _answer_or_continue(state)
    return state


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


def _take(state: Any) -> Any:
    return apply(
        state, TakeOptionAction(type="take_option", option=OPTION), _content(), SEED, KERNEL
    )


def _listed(state: Any) -> Any:
    return next((o for o in _view(state).phone.options if o.option == OPTION), None)


def _thread(state: Any) -> Any:
    rows = [row for row in _view(state).phone.rows if row.option and row.option.option == OPTION]
    assert len(rows) == 1
    return rows[0]


# --- Offer ----------------------------------------------------------------------------------


def test_month_13_brings_m_080_from_mamma_with_the_option_card() -> None:
    row = _thread(_month_13())
    assert (row.kind, row.sender_name, row.month, row.new) == ("offer", "Mamma", 13, True)
    assert row.text == (
        "Gratulerer med 16 år, Ola! Nå er du gammel nok til å ta mopedlappen, hvis du vil."
    )
    assert row.option == _listed(_month_13())
    shown = row.option.model_dump()
    # #382: the confirm sheet follows the status, which the balances decide; #549: so does
    # the locked reason, which the setup and the life decide.
    unset = {
        "status": None,
        "status_text": None,
        "locked": None,
        "confirm": None,
        "locked_reason": None,
    }
    assert shown | unset == {
        "option": OPTION,
        "name": "Mopedlappen",
        "description": "Kjøretimer, obligatorisk kurs og selve lappen, så du kan kjøre moped.",
        "tip": "Med mopedlappen kan du kjøpe moped, men den koster forsikring hver måned og "
        "bensin deler av året.",
        "price": PRICE,
        "price_text": f"12{NBSP}000{NBSP}kr",
        "status": None,
        "status_text": None,
        "action_label": "Kjøp mopedlappen",
        "locked": None,
        "confirm": None,
        "locked_reason": None,
    }


# --- Buy ------------------------------------------------------------------------------------


def test_buy_pays_12_000_from_current_then_savings_and_gives_the_licence() -> None:
    state = _with_money(_month_13(), current=8_000, savings=12_000)
    after = _take(state)
    book = section(after, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (0, 8_000)
    record = section(after, ChoicesSection).records[-1]
    assert (record.kind, record.event_id, record.month) == ("option", OPTION, 13)
    cause = f"choice:{record.seq}"
    # The savings cover (4 000) in front of the purchase, which books under the choice.
    new_entries = book.entries[len(section(state, LedgerSection).entries) :]
    assert [(e.cause, e.amount, e.flow_class) for e in new_entries] == [
        ("system:savings_cover", 4_000, "internal"),
        (cause, PRICE, "out"),
    ]
    assert section(after, BelongingsSection).moped_licence_month == 13
    assert merged_facts(after, KERNEL)["has_moped_licence"] is True
    # No result: the month's event and results are as they were.
    assert after.results == state.results  # type: ignore[attr-defined]


def test_after_buying_the_room_shows_the_card_the_bank_drops_it_and_the_thread_reads_kjopt() -> (
    None
):
    after = _take(_with_money(_month_13(), current=20_000, savings=0))
    shown = _view(after)
    assert {layer.layer: (layer.state, layer.picture) for layer in shown.room.layers}[
        "licence"
    ] == ("moped", "card")
    assert "Mopedlappen henger på speilet." in shown.room.alt
    assert _listed(after) is None
    option = _thread(after).option
    assert (option.status, option.status_text, option.locked) == ("taken", "Kjøpt.", True)


def test_after_buying_the_year_page_drops_the_licence_post_it() -> None:
    """/aaret's unlock list leaves out an option the player holds (code review of #397)."""
    state = _with_money(_month_13(), current=20_000, savings=0)
    assert "moped_licence" in [row.option for row in _view(state).year.unlocks]
    after = _take(state)
    assert "moped_licence" not in [row.option for row in _view(after).year.unlocks]


# --- Too early ------------------------------------------------------------------------------


@pytest.mark.parametrize("goal", ["save_big", "debt_free", "experience"])
def test_before_month_13_it_is_listed_locked_from_16_and_refused(goal: str) -> None:
    """AC 1: in month 1, for a goal of any kind, the bank lists it locked «fra 16 år» at
    12 000 kr; taking it is refused with the state unchanged."""
    state = _with_money(_past_gift(goal), current=20_000, savings=20_000)
    listed = _listed(state)
    assert listed is not None
    assert (listed.status, listed.status_text, listed.price_text, listed.locked) == (
        "locked",
        "fra 16 år",
        f"12{NBSP}000{NBSP}kr",
        True,
    )
    with pytest.raises(ActionRefused) as refused:
        _take(state)
    assert refused.value.code == "invalid_option"


def test_in_month_12_it_is_still_locked_and_refused() -> None:
    state = _with_money(_month_13(), current=20_000, savings=0)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": 12}))
    listed = _listed(state)
    assert listed is not None and (listed.status, listed.status_text) == ("locked", "fra 16 år")
    frozen = state.model_dump()
    with pytest.raises(ActionRefused) as refused:
        _take(state)
    assert refused.value.code == "invalid_option"
    assert state.model_dump() == frozen


# --- Can't pay ------------------------------------------------------------------------------


def test_with_8_000_in_all_it_lacks_4_000_stays_listed_and_is_refused() -> None:
    state = _with_money(_month_13(), current=3_000, savings=5_000)
    listed = _listed(state)
    assert listed is not None
    assert (listed.status, listed.status_text, listed.locked) == (
        "missing_money",
        f"Mangler 4{NBSP}000{NBSP}kr",
        True,
    )
    frozen = state.model_dump()
    with pytest.raises(ActionRefused) as refused:
        _take(state)
    assert refused.value.code == "invalid_option"
    assert state.model_dump() == frozen


# --- Twice ----------------------------------------------------------------------------------


def test_a_second_licence_is_refused_and_its_offer_isnt_proposed_again() -> None:
    after = _take(_with_money(_month_13(), current=30_000, savings=0))
    frozen = after.model_dump()
    with pytest.raises(ActionRefused) as refused:
        _take(after)
    assert refused.value.code == "invalid_option"
    assert after.model_dump() == frozen
    # The status is `taken` from the fact alone, too: a licence got another way (8.4, 8.5)
    # holds the item with no choice record.
    held = with_section(
        _with_money(_month_13(), current=30_000, savings=0),
        BelongingsSection(moped_licence_month=12),
    )
    assert _listed(held) is None
    with pytest.raises(ActionRefused):
        _take(held)
    content = _content()
    for state in (after, held):
        ctx = KernelContext(
            content=content.libraries["v1"],
            config=content.configs["v1"],
            facts=merged_facts(state, KERNEL),
            draws=Draws(SEED),
            effects=KERNEL.effects,
        )
        assert propose_offer_messages(state, ctx, 13) == []
