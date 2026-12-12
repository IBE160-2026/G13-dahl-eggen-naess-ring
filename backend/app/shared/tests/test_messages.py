"""The selection step's message half (FR-55, AD-6, AD-8, Story 5.2) on stub proposers,
row by row of the spec's I/O matrix: eligibility, the cap and fill order, the draws, the
carry and the append-only store. Story 5.3 adds offers, outside the cap; Story 6.2
invitations, at most `invitations_per_month` and once per game year; Story 8.4 drawn
offers, one stored draw per game year, outside the cap. The phone's
proposers are tested in its slice; the 60-month playthrough on the real kernel in
`backend/tests/test_messages.py`.
"""

import uuid
from types import MappingProxyType
from typing import Any

import pytest

from app.shared.engine.content_model import LibraryVersion, Message
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import (
    Draws,
    DrawStore,
    drawn_offer_key,
    invitation_count_key,
    message_slot_key,
    store_key,
)
from app.shared.engine.facts import default_facts
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.selection import (
    ArrivedMessage,
    MessageCandidate,
    MessagesSection,
    SelectionError,
    eligible_messages,
    select_messages,
    select_month,
)
from app.shared.engine.state import new_state, section, with_section
from app.shared.tests.engine_fixtures import (
    config,
    drawn,
    gift_moped_message,
    library,
    offer,
)

SEED = 7
KERNEL = KernelBuilder().build()
# Month 5: age 15y4m, so M-008 (from 18y0m) isn't eligible; month 37 is 18y0m.
MONTH = 5


def _library(**extra: dict[str, Any]) -> LibraryVersion:
    """The engine fixtures' library with messages added (id → arrival): drawn ones, and
    offers (kind `offer`, Story 5.3)."""
    base = library()
    added = {
        id: Message.model_validate(
            {"id": id, "version": 1, "sender": "emma", "text": "Hei."}
            | {"kind": "offer" if arrival["type"] == "offer" else "info", "arrival": arrival}
        )
        for id, arrival in extra.items()
    }
    return base.model_copy(update={"messages": {**base.messages, **added}})


def _ctx(lib: LibraryVersion | None = None, flags: frozenset[str] = frozenset(), **figures: Any):
    # A smaller cap keeps the invitations' share inside it (Story 6.2's config rule).
    figures.setdefault("invitations_per_month", min(2, figures.get("messages_per_month", 3)))
    facts = dict(default_facts()) | {"content_flags": flags}
    return KernelContext(
        content=lib or library(),
        config=config(**figures),
        facts=MappingProxyType(facts),
        draws=Draws(SEED),
    )


def _state(*arrived: str, carried: tuple[MessageCandidate, ...] = ()) -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    stored = [ArrivedMessage(id=id, version=1, month=2) for id in arrived]
    return with_section(state, MessagesSection(arrived=stored, carried=list(carried)))


def _bank(id: str, *, group: str | None = None, rank: int = 0, **params: str) -> MessageCandidate:
    return MessageCandidate(
        id=id, version=1, category="bank", drawn=False, params=params, group=group, rank=rank
    )


def _info(id: str, version: int = 1) -> MessageCandidate:
    return MessageCandidate(id=id, version=version, category="info", drawn=True)


def _offer(id: str) -> MessageCandidate:
    return MessageCandidate(id=id, version=1, category="offer", drawn=False)


def _proposer(*candidates: MessageCandidate) -> Any:
    def propose(state: Any, ctx: KernelContext, month: int) -> list[MessageCandidate]:
        return list(candidates)

    return propose


def _select(state: Any, ctx: KernelContext, *candidates: MessageCandidate, month: int = MONTH):
    return select_messages(state, ctx, month, [_proposer(*candidates)])


def _arrived_ids(state: Any, month: int = MONTH) -> list[str]:
    return [m.id for m in section(state, MessagesSection).arrived if m.month == month]


def _prefilled(state: Any, month: int, **slots: int) -> Any:
    values = dict(section(state, DrawStore).values)
    for slot, index in slots.items():
        values[store_key(month, message_slot_key(int(slot.removeprefix("s"))))] = index
    return with_section(state, DrawStore(values=values))


EXTRA = {"M-020": drawn(once=True), "M-021": drawn(once=True)}


# --- cap and fill order -------------------------------------------------------------------


def test_the_cap_takes_2_bank_and_1_info_of_3_eligible() -> None:
    """2 bank and 3 eligible info, cap 3, info 1: the bank in proposal order, then one
    drawn info message; nothing is carried."""
    ctx = _ctx(_library(**EXTRA))
    state = _select(
        _state(),
        ctx,
        _info("M-001"),
        _info("M-020"),
        _info("M-021"),
        _bank("M-005", amount="x"),
        _bank("M-003", amount="51 kr"),
    )
    ids = _arrived_ids(state)
    assert ids[:2] == ["M-005", "M-003"]
    assert len(ids) == 3 and ids[2] in {"M-001", "M-020", "M-021"}
    stored = section(state, MessagesSection)
    assert stored.carried == []
    assert stored.arrived[1].params == {"amount": "51 kr"}
    # The one info draw is stored under slot 2, its index into the sorted eligible ids.
    index = section(state, DrawStore).values[store_key(MONTH, message_slot_key(2))]
    assert ["M-001", "M-020", "M-021"][index] == ids[2]


def test_info_messages_per_month_limits_info_to_free_slots() -> None:
    ctx = _ctx(_library(**EXTRA), info_messages_per_month=2)
    state = _select(_state(), ctx, _info("M-001"), _info("M-020"), _info("M-021"))
    assert len(_arrived_ids(state)) == 2
    none = _select(_state(), _ctx(info_messages_per_month=0), _info("M-001"))
    assert _arrived_ids(none) == []


def test_the_draws_are_without_replacement_one_key_per_slot() -> None:
    """Pre-filled slots 0 and 1 at index 0: M-001, then M-020 among those left."""
    ctx = _ctx(_library(**EXTRA), info_messages_per_month=3)
    state = _prefilled(_state(), MONTH, s0=0, s1=0, s2=0)
    state = _select(state, ctx, _info("M-021"), _info("M-020"), _info("M-001"))
    assert _arrived_ids(state) == ["M-001", "M-020", "M-021"]


@pytest.mark.parametrize("index", [-1, 2])
def test_a_stored_slot_draw_outside_the_pool_is_a_selection_error(index: int) -> None:
    state = _prefilled(_state(), MONTH, s0=index)
    with pytest.raises(SelectionError, match="slot 0"):
        _select(state, _ctx(), _info("M-001"), _info("M-002"))


def test_the_same_seed_gives_the_same_messages() -> None:
    ctx = _ctx(_library(**EXTRA))
    candidates = (_info("M-001"), _info("M-020"), _info("M-021"))
    first = _select(_state(), ctx, *candidates)
    second = _select(_state(), ctx, *candidates)
    assert section(first, MessagesSection) == section(second, MessagesSection)
    assert section(first, DrawStore) == section(second, DrawStore)


# --- the carry ----------------------------------------------------------------------------------


def test_bank_overflow_is_carried_and_arrives_next_month() -> None:
    ctx = _ctx(messages_per_month=1, info_messages_per_month=0)
    state = _select(_state(), ctx, _bank("M-004", group="goal_1", rank=25), _bank("M-003"))
    assert _arrived_ids(state) == ["M-004"]
    assert [c.id for c in section(state, MessagesSection).carried] == ["M-003"]
    state = _select(state, ctx, month=MONTH + 1)
    assert _arrived_ids(state, MONTH + 1) == ["M-003"]
    assert section(state, MessagesSection).carried == []


def test_a_carried_message_comes_before_this_months_bank() -> None:
    ctx = _ctx(messages_per_month=1, info_messages_per_month=0)
    state = _state(carried=(_bank("M-003", amount="60 kr"),))
    state = _select(state, ctx, _bank("M-004", group="goal_1", rank=25))
    assert _arrived_ids(state) == ["M-003"]
    assert section(state, MessagesSection).arrived[0].params == {"amount": "60 kr"}
    assert [c.id for c in section(state, MessagesSection).carried] == ["M-004"]


def test_a_carried_message_is_dropped_when_a_higher_one_of_its_group_comes() -> None:
    ctx = _ctx(messages_per_month=1, info_messages_per_month=0)
    state = _state(carried=(_bank("M-005", group="goal_1", rank=50),))
    state = _select(state, ctx, _bank("M-006", group="goal_1", rank=75))
    assert _arrived_ids(state) == ["M-006"]
    assert section(state, MessagesSection).carried == []


def test_a_carried_message_the_library_lost_neither_arrives_nor_stays_carried() -> None:
    """A carried message is re-checked against the pinned library: a gone id or another
    version doesn't arrive and isn't carried again."""
    gone = _bank("M-404")
    changed = MessageCandidate(id="M-003", version=2, category="bank", drawn=False)
    state = _select(_state(carried=(gone, changed)), _ctx())
    assert _arrived_ids(state) == []
    assert section(state, MessagesSection).carried == []


def test_a_bank_message_proposed_with_carry_false_is_dropped_never_carried() -> None:
    """#473: a bank message that doesn't fit is carried unless its candidate says `carry`
    false; then it is dropped, and next month only what is proposed then can arrive."""
    ctx = _ctx(messages_per_month=1, info_messages_per_month=0)
    fresh = _bank("M-005", group="goal_1", rank=50, key="a").model_copy(update={"carry": False})
    state = _select(_state(), ctx, _bank("M-003"), fresh, _bank("M-004"))
    assert _arrived_ids(state) == ["M-003"]
    assert [c.id for c in section(state, MessagesSection).carried] == ["M-004"]
    state = _select(state, ctx, month=MONTH + 1)
    assert _arrived_ids(state, MONTH + 1) == ["M-004"]
    assert section(state, MessagesSection).carried == []


def test_a_message_carried_in_an_older_document_still_arrives() -> None:
    """A carried message stored before the flag loads with `carry` true."""
    raw = {"id": "M-003", "version": 1, "category": "bank", "drawn": False}
    state = _state(carried=(MessageCandidate.model_validate(raw),))
    assert section(state, MessagesSection).carried[0].carry is True
    state = _select(state, _ctx(messages_per_month=1, info_messages_per_month=0))
    assert _arrived_ids(state) == ["M-003"]


def test_info_that_doesnt_fit_is_dropped_never_carried() -> None:
    ctx = _ctx(messages_per_month=1)
    state = _select(_state(), ctx, _bank("M-003"), _info("M-001"))
    assert _arrived_ids(state) == ["M-003"]
    assert section(state, MessagesSection).carried == []


# --- eligibility -------------------------------------------------------------------------------


def test_a_one_off_message_that_arrived_before_is_never_drawn_again() -> None:
    state = _state("M-001", "M-002")
    eligible = eligible_messages(state, _ctx(), MONTH, [_info("M-001"), _info("M-002")])
    # M-001 is once; M-002 may come again.
    assert [c.id for c in eligible] == ["M-002"]


def test_the_age_range_is_checked() -> None:
    """M-008 is drawn from 18y0m: month 36 is 17y11m, month 37 18y0m."""
    assert eligible_messages(_state(), _ctx(), 36, [_info("M-008")]) == []
    assert [c.id for c in eligible_messages(_state(), _ctx(), 37, [_info("M-008")])] == ["M-008"]


def test_required_and_blocking_flags_are_checked() -> None:
    lib = _library(
        **{
            "M-030": drawn(once=True, requires_flags=["lent_money"]),
            "M-031": drawn(once=True, blocks_flags=["lent_money"]),
        }
    )
    candidates = [_info("M-030"), _info("M-031")]
    assert [c.id for c in eligible_messages(_state(), _ctx(lib), MONTH, candidates)] == ["M-031"]
    flagged = _ctx(lib, frozenset({"lent_money"}))
    assert [c.id for c in eligible_messages(_state(), flagged, MONTH, candidates)] == ["M-030"]


def test_only_the_pinned_librarys_message_at_its_version_and_kind_is_kept() -> None:
    candidates = [
        _info("M-001", version=2),  # another version
        _info("M-404"),  # not in the library
        _info("M-003"),  # a bank message proposed as drawn
        MessageCandidate(id="M-002", version=1, category="info", drawn=False),  # drawn as not
        _info("M-002"),
        _info("M-002"),  # a repeat of an id
    ]
    eligible = eligible_messages(_state(), _ctx(), MONTH, candidates)
    assert [(c.id, c.drawn) for c in eligible] == [("M-002", True)]


# --- the store -----------------------------------------------------------------------------------


def test_arrived_is_append_only_across_months() -> None:
    """Earlier arrivals stay as they are, in place, so the phone's row keys hold."""
    ctx = _ctx()
    state = _state("M-001")
    before = list(section(state, MessagesSection).arrived)
    for month in range(MONTH, MONTH + 4):
        state = _select(
            state, ctx, _bank("M-003") if month == MONTH else _info("M-002"), month=month
        )
        arrived = section(state, MessagesSection).arrived
        assert arrived[: len(before)] == before
        before = list(arrived)
    assert [m.month for m in before] == [2, 5, 6, 7, 8]


def test_select_month_stores_messages_in_quiet_months_too() -> None:
    """Month 5 is quiet (active months 1, 4, 7, 10): no event, and the messages arrive."""
    state = select_month(_state(), _ctx(), MONTH, [], [_proposer(_bank("M-003"))])
    assert _arrived_ids(state) == ["M-003"]


# --- offers (Story 5.3) ---------------------------------------------------------------------

OFFERS = {
    "M-040": offer("credit_card", "has_card"),
    "M-041": offer("summer_job"),
}


def test_an_offer_arrives_first_and_the_cap_still_has_3_slots() -> None:
    """An offer, 2 bank and 3 eligible info, cap 3, info 1: the offer first, then 2 bank
    and 1 info; the info draw keeps slot 2, as without the offer."""
    ctx = _ctx(_library(**EXTRA, **OFFERS))
    state = _select(
        _state(),
        ctx,
        _info("M-001"),
        _info("M-020"),
        _info("M-021"),
        _bank("M-005"),
        _bank("M-003"),
        _offer("M-040"),
    )
    ids = _arrived_ids(state)
    assert ids[:3] == ["M-040", "M-005", "M-003"]
    assert len(ids) == 4 and ids[3] in {"M-001", "M-020", "M-021"}
    values = section(state, DrawStore).values
    assert store_key(MONTH, message_slot_key(2)) in values
    assert store_key(MONTH, message_slot_key(3)) not in values


def test_offers_are_never_capped_or_carried() -> None:
    ctx = _ctx(_library(**OFFERS), messages_per_month=1, info_messages_per_month=0)
    state = _select(_state(), ctx, _bank("M-003"), _offer("M-040"), _offer("M-041"))
    assert _arrived_ids(state) == ["M-040", "M-041", "M-003"]
    assert section(state, MessagesSection).carried == []


def test_an_offer_repeats_in_every_month_it_is_proposed() -> None:
    ctx = _ctx(_library(**OFFERS))
    state = _state()
    for month in (18, 30, 42):
        state = _select(state, ctx, _offer("M-041"), month=month)
    assert [(m.id, m.month) for m in section(state, MessagesSection).arrived] == [
        ("M-041", 18),
        ("M-041", 30),
        ("M-041", 42),
    ]


def test_a_blocking_flag_stops_an_offer() -> None:
    """«Taken» or the one-at-a-time rule: a blocking flag from facts stops the offer."""
    lib = _library(**OFFERS)
    assert _arrived_ids(_select(_state(), _ctx(lib), _offer("M-040"))) == ["M-040"]
    blocked = _ctx(lib, frozenset({"has_card"}))
    assert _arrived_ids(_select(_state(), blocked, _offer("M-040"))) == []


def test_an_offer_needs_an_offer_arrival_and_the_offer_category() -> None:
    lib = _library(**OFFERS)
    candidates = [
        _offer("M-003"),  # a bank message proposed as an offer
        MessageCandidate(id="M-040", version=1, category="bank", drawn=False),  # offer as bank
        MessageCandidate(id="M-041", version=1, category="offer", drawn=True),  # drawn offer
    ]
    assert eligible_messages(_state(), _ctx(lib), MONTH, candidates) == []
    assert [c.id for c in eligible_messages(_state(), _ctx(lib), MONTH, [_offer("M-041")])] == [
        "M-041"
    ]


# --- invitations (Story 6.2) -------------------------------------------------------------------

INVITATIONS = ("M-050", "M-051", "M-052")


def _invitations_library() -> LibraryVersion:
    """The engine fixtures' library with three invitations (kind `invitation`, drawn, not
    one-off), each naming an invitation activity of the same id's number."""
    base = library()
    added = {
        id: Message.model_validate(
            {
                "id": id,
                "version": 1,
                "kind": "invitation",
                "sender": "emma",
                "text": "Bli med?",
                "arrival": drawn(once=False),
                "activity": f"A-1{id[-2:]}",
            }
        )
        for id in INVITATIONS
    }
    return base.model_copy(update={"messages": {**base.messages, **added}})


def _invitation(id: str) -> MessageCandidate:
    return MessageCandidate(id=id, version=1, category="invitation", drawn=True)


def _counted(state: Any, count: int, month: int = MONTH) -> Any:
    """The state with `month`'s invitation count already drawn (AD-6: a stored draw)."""
    values = dict(section(state, DrawStore).values)
    values[store_key(month, invitation_count_key())] = count
    return with_section(state, DrawStore(values=values))


@pytest.mark.parametrize(("count", "arrive"), [(0, 0), (1, 1), (2, 2)])
def test_the_month_draws_how_many_invitations_from_0_to_the_cap(count: int, arrive: int) -> None:
    """Review of #389 (PRD FR-55 «0-2 a month are drawn»): two eligible invitations and no
    bank; the month's drawn count decides how many arrive."""
    ctx = _ctx(_invitations_library())
    state = _select(_counted(_state(), count), ctx, _invitation("M-050"), _invitation("M-051"))
    assert len(_arrived_ids(state)) == arrive


def test_the_invitation_count_is_a_stored_draw_and_spreads_over_the_months() -> None:
    """The count is drawn from 0..`invitations_per_month` and stored (AD-6); over a year of
    seeded months it isn't the cap every month. A month with no eligible invitation draws
    no count, so a library without invitations (`test-v1`) keeps its draws."""
    ctx = _ctx(_invitations_library())
    counts = []
    for month in range(1, 13):
        state = _select(_state(), ctx, _invitation("M-050"), _invitation("M-051"), month=month)
        stored = section(state, DrawStore).values[store_key(month, invitation_count_key())]
        assert 0 <= stored <= 2
        assert len(_arrived_ids(state, month)) == stored
        counts.append(stored)
    assert set(counts) != {2}
    plain = _select(_state(), ctx, _info("M-001"))
    assert store_key(MONTH, invitation_count_key()) not in section(plain, DrawStore).values


def test_invitations_per_month_caps_them_and_info_takes_what_is_left() -> None:
    """Three eligible invitations and an info message, cap 3, the month's count drawn as
    2: two invitations (the config's share), then the info message in the last slot."""
    ctx = _ctx(_invitations_library())
    state = _select(
        _counted(_state(), 2), ctx, *(_invitation(id) for id in INVITATIONS), _info("M-001")
    )
    ids = _arrived_ids(state)
    assert len(ids) == 3
    assert len([id for id in ids if id in INVITATIONS]) == 2
    assert ids[2] == "M-001"
    none = _select(
        _state(), _ctx(_invitations_library(), invitations_per_month=0), _invitation("M-050")
    )
    assert _arrived_ids(none) == []


def test_invitations_come_after_the_bank() -> None:
    ctx = _ctx(_invitations_library(), messages_per_month=2)
    state = _select(
        _counted(_state(), 2), ctx, _invitation("M-050"), _invitation("M-051"), _bank("M-003")
    )
    ids = _arrived_ids(state)
    assert ids[0] == "M-003"
    assert ids[1] in {"M-050", "M-051"}


def test_an_invitation_comes_at_most_once_per_game_year() -> None:
    """Months 2 and 5 are both in game year 1, month 13 is in year 2: an invitation that
    arrived in month 2 isn't eligible again until the next game year."""
    ctx = _ctx(_invitations_library())
    state = _state("M-050")
    assert eligible_messages(state, ctx, MONTH, [_invitation("M-050")]) == []
    assert eligible_messages(state, ctx, 12, [_invitation("M-050")]) == []
    assert [c.id for c in eligible_messages(state, ctx, 13, [_invitation("M-050")])] == ["M-050"]


def test_invitations_that_arrived_are_not_drawn_again_that_year() -> None:
    ctx = _ctx(_invitations_library())
    state = _select(_counted(_state(), 2), ctx, _invitation("M-050"), _invitation("M-051"))
    assert sorted(_arrived_ids(state)) == ["M-050", "M-051"]
    again = _select(
        _counted(state, 2, MONTH + 1),
        ctx,
        _invitation("M-050"),
        _invitation("M-051"),
        month=MONTH + 1,
    )
    assert _arrived_ids(again, MONTH + 1) == []


# --- drawn offers (Story 8.4) ------------------------------------------------------------------

GIFT = "M-081"
# Month 17 is game year 2's fifth month (slot 4); the year's draw is stored at month 13.
GIFT_MONTH, YEAR_START = 17, 13
OUTCOMES = 10_000


def _gift_library() -> LibraryVersion:
    base = library()
    return base.model_copy(update={"messages": {**base.messages, GIFT: gift_moped_message()}})


def _gift_ctx(*, licence: bool = True, moped: bool = False, **figures: Any) -> KernelContext:
    figures.setdefault("invitations_per_month", min(2, figures.get("messages_per_month", 3)))
    facts = dict(default_facts()) | {"has_moped_licence": licence, "owns_moped": moped}
    return KernelContext(
        content=_gift_library(),
        config=config(**figures),
        facts=MappingProxyType(facts),
        draws=Draws(SEED),
    )


def _gift() -> MessageCandidate:
    return MessageCandidate(id=GIFT, version=1, category="offer", drawn=True)


def _year_draw(state: Any, index: int, start: int = YEAR_START) -> Any:
    values = {**section(state, DrawStore).values, store_key(start, drawn_offer_key(GIFT)): index}
    return with_section(state, DrawStore(values=values))


def _gift_draws(state: Any) -> dict[str, int]:
    return {k: v for k, v in section(state, DrawStore).values.items() if "drawn_offer" in k}


def test_a_drawn_offer_arrives_in_its_drawn_month_outside_the_cap() -> None:
    """The matrix row «Offer arrives»: the year's draw names slot 4 (month 17) with an
    outcome below 0.25 × 10 000; the cap is full of info, and M-081 still arrives, first."""
    ctx = _gift_ctx(messages_per_month=1, info_messages_per_month=1)
    state = _year_draw(_state(), 4 * OUTCOMES + 2_499)
    state = _select(state, ctx, _info("M-001"), _gift(), month=GIFT_MONTH)
    assert _arrived_ids(state, GIFT_MONTH) == [GIFT, "M-001"]
    assert section(state, MessagesSection).carried == []


def test_an_outcome_at_the_chance_misses_and_the_draw_stays_stored() -> None:
    """The matrix row «Draw misses»: 2 500 isn't below 0.25 × 10 000."""
    state = _year_draw(_state(), 4 * OUTCOMES + 2_500)
    after = _select(state, _gift_ctx(), _gift(), month=GIFT_MONTH)
    assert _arrived_ids(after, GIFT_MONTH) == []
    assert _gift_draws(after) == {
        store_key(YEAR_START, drawn_offer_key(GIFT)): 4 * OUTCOMES + 2_500
    }


def test_a_drawn_offer_comes_only_in_the_month_of_its_slot() -> None:
    """Slot 5 is month 18: not month 17, and month 18 reads the same stored draw."""
    state = _year_draw(_state(), 5 * OUTCOMES)
    ctx = _gift_ctx()
    assert _arrived_ids(_select(state, ctx, _gift(), month=GIFT_MONTH), GIFT_MONTH) == []
    later = _select(state, ctx, _gift(), month=GIFT_MONTH + 1)
    assert _arrived_ids(later, GIFT_MONTH + 1) == [GIFT]
    assert section(later, DrawStore) == section(state, DrawStore)


@pytest.mark.parametrize(("licence", "moped"), [(False, False), (True, True)])
def test_without_the_licence_or_with_a_moped_nothing_arrives_or_is_drawn(
    licence: bool, moped: bool
) -> None:
    """The matrix row «Not eligible»: no M-081, and no draw stored for the year."""
    after = _select(_state(), _gift_ctx(licence=licence, moped=moped), _gift(), month=GIFT_MONTH)
    assert _arrived_ids(after, GIFT_MONTH) == []
    assert _gift_draws(after) == {}


def test_a_drawn_offer_that_arrived_before_never_comes_again() -> None:
    """The matrix row «Once»: M-081 arrived in month 2; in a later year nothing arrives,
    even with a hit stored, and with nothing stored no draw is made."""
    hit = _year_draw(_state(GIFT), 4 * OUTCOMES, start=YEAR_START)
    assert _arrived_ids(_select(hit, _gift_ctx(), _gift(), month=GIFT_MONTH), GIFT_MONTH) == []
    plain = _select(_state(GIFT), _gift_ctx(), _gift(), month=GIFT_MONTH)
    assert _arrived_ids(plain, GIFT_MONTH) == []
    assert _gift_draws(plain) == {}
    assert eligible_messages(_state(GIFT), _gift_ctx(), GIFT_MONTH, [_gift()]) == []


def test_eligible_from_mid_year_the_month_is_drawn_among_the_remaining_ones() -> None:
    """Review of #405: the licence comes only in month 15, so the year's draw is made then,
    among months 15-24 (slot 2 and up), stored under the year's first-month key; with chance
    1 the offer then arrives in the drawn month, so a mid-year player keeps the full chance."""
    state = _state()
    for month in range(YEAR_START, YEAR_START + 12):
        ctx = _gift_ctx(licence=month >= 15, gift_moped_chance="1")
        state = _select(state, ctx, _gift(), month=month)
    ((key, index),) = _gift_draws(state).items()
    assert key == store_key(YEAR_START, drawn_offer_key(GIFT))
    slot = index // OUTCOMES
    assert 2 <= slot <= 11
    arrived = [m for m in range(YEAR_START, YEAR_START + 12) if _arrived_ids(state, m) == [GIFT]]
    assert arrived == [YEAR_START + slot]


def test_the_year_draw_is_stored_at_the_years_first_month_and_seeded() -> None:
    """With nothing stored, the seeded draw among 12 × 10 000 is stored under
    `<year's first month>:drawn_offer:M-081`, and the arrival follows the rule; a later
    month of the year reads it back and draws nothing new."""
    ctx = _gift_ctx()
    first = _select(_state(), ctx, _gift(), month=GIFT_MONTH)
    (key, index), *_ = _gift_draws(first).items()
    assert key == store_key(YEAR_START, drawn_offer_key(GIFT))
    # Drawn in the offer's month, among it and the year's later months (review of #405).
    assert (GIFT_MONTH - YEAR_START) * OUTCOMES <= index < 12 * OUTCOMES
    slot, outcome = divmod(index, OUTCOMES)
    hits = slot == GIFT_MONTH - YEAR_START and outcome < 2_500
    assert (_arrived_ids(first, GIFT_MONTH) == [GIFT]) is hits
    later = _select(first, ctx, _gift(), month=GIFT_MONTH + 1)
    assert _gift_draws(later) == _gift_draws(first)


def test_each_game_year_has_its_own_draw() -> None:
    """Month 5 is in year 1 (stored at month 1), month 29 in year 3 (at month 25). Chance 0,
    so month 5's draw never brings the offer and month 29 still draws."""
    ctx = _gift_ctx(gift_moped_chance="0")
    after = _select(_select(_state(), ctx, _gift(), month=5), ctx, _gift(), month=29)
    keys = set(_gift_draws(after))
    assert {store_key(1, drawn_offer_key(GIFT)), store_key(25, drawn_offer_key(GIFT))} <= keys


@pytest.mark.parametrize(("chance", "arrives"), [("0", False), ("1", True)])
def test_the_chance_is_the_config_figure_the_arrival_names(chance: str, arrives: bool) -> None:
    """Chance 0 never comes, chance 1 always comes in its slot's month."""
    state = _year_draw(_state(), 4 * OUTCOMES + 9_999)
    after = _select(state, _gift_ctx(gift_moped_chance=chance), _gift(), month=GIFT_MONTH)
    assert (_arrived_ids(after, GIFT_MONTH) == [GIFT]) is arrives


def test_a_stored_year_draw_outside_the_outcomes_is_a_selection_error() -> None:
    state = _year_draw(_state(), 12 * OUTCOMES)
    with pytest.raises(SelectionError, match=GIFT):
        _select(state, _gift_ctx(), _gift(), month=GIFT_MONTH)


@pytest.mark.parametrize(("category", "drawn_"), [("offer", False), ("info", True)])
def test_a_drawn_offer_is_only_a_drawn_offer_candidate(category: str, drawn_: bool) -> None:
    candidate = MessageCandidate(id=GIFT, version=1, category=category, drawn=drawn_)  # type: ignore[arg-type]
    assert eligible_messages(_state(), _gift_ctx(), GIFT_MONTH, [candidate]) == []
