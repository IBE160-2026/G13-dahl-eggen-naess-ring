"""The phone's message proposers (FR-55, Story 5.2), row by row of the spec's I/O matrix:
goal 1's thresholds on exact amounts, the one savings-interest message, and the drawn
messages. Story 5.3 adds the offer messages due by the FR-18 table. Story 5.5 adds the
follow-up proposer: one candidate per opener chosen with an option that sets its
follow-up's flag. Proposers never draw or decide; the kernel's step is tested in
`shared/tests/test_messages.py` and `shared/tests/test_follow_ups.py`.

Each test builds a `KernelContext` by hand, with `life_goal` as a fact, and sets the
ledger's balances and interest totals directly, as the ledger would hold them.
"""

import uuid
from types import MappingProxyType
from typing import Any

import pytest

from app.features.phone.engine.follow_ups import propose_follow_ups
from app.features.phone.engine.messages import (
    passed_threshold,
    propose_bank_messages,
    propose_drawn_messages,
    propose_offer_messages,
)
from app.shared.engine.choices import ChoiceRecord, ChoicesSection
from app.shared.engine.content_model import EffectParams, Message
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws
from app.shared.engine.facts import default_facts
from app.shared.engine.follow_ups import FollowUpCandidate
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, ClosedMonth, LedgerSection
from app.shared.engine.selection import ArrivedMessage, MessageCandidate, MessagesSection
from app.shared.engine.state import new_state, section, with_section
from app.shared.tests.engine_fixtures import (
    FOLLOW_UP_PAIR,
    config,
    drawn,
    gift_moped_message,
    library,
    offer_message,
)

NBSP = "\u00a0"
KERNEL = KernelBuilder().build()
TARGET = 100_000


def _ctx(
    goal: str | None = "save_big", *, offers: tuple[Message, ...] = (), **figures: Any
) -> KernelContext:
    facts = dict(default_facts()) | {"life_goal": goal}
    lib = library()
    added = {message.id: message for message in offers}
    return KernelContext(
        content=lib.model_copy(update={"messages": {**lib.messages, **added}}),
        config=config(**figures),
        facts=MappingProxyType(facts),
        draws=Draws(1),
    )


def _state(
    current: int = 0,
    savings: int = 0,
    *,
    bsu: int = 0,
    interest: tuple[int, ...] = (),
    open_interest: int = 0,
    arrived: tuple[str, ...] = (),
    carried: tuple[str, ...] = (),
) -> Any:
    """Balances, each closed month's interest earned, the open month's (the month after
    the closed ones, `len(interest) + 1`), and the messages already arrived or carried."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    closed = [
        ClosedMonth(month=index + 1, totals={"interest": {"earned": amount}})
        for index, amount in enumerate(interest)
    ]
    ledger = LedgerSection(
        current=Balance(amount=current, parts={"system:pengegave": current} if current else {}),
        savings=Balance(amount=savings, parts={"system:pengegave": savings} if savings else {}),
        bsu=Balance(amount=bsu, parts={"system:pengegave": bsu} if bsu else {}),
        month=len(interest) + 1,
        totals={"interest": {"earned": open_interest}} if open_interest else {},
        closed=closed,
    )
    state = with_section(state, ledger)
    messages = MessagesSection(
        arrived=[ArrivedMessage(id=id, version=1, month=2) for id in arrived],
        carried=[
            MessageCandidate(id=id, version=1, category="bank", drawn=False) for id in carried
        ],
    )
    return with_section(state, messages)


def _ids(candidates: list[MessageCandidate]) -> list[str]:
    return [candidate.id for candidate in candidates]


# --- goal 1's thresholds -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("net", "expected"),
    [
        (24_999, None),
        (25_000, 25),
        (49_999, 25),
        (50_000, 50),
        (74_999, 50),
        (75_000, 75),
        (99_999, 75),
        (100_000, 100),
        (250_000, 100),
    ],
)
def test_a_threshold_is_passed_on_exact_amounts(net: int, expected: int | None) -> None:
    assert passed_threshold(net, TARGET) == expected


def test_75_percent_sends_the_75_message_with_the_target() -> None:
    """75 000 of 100 000, split over both accounts: the 75 % message, ranked in goal 1."""
    (candidate,) = propose_bank_messages(_state(25_000, 50_000), _ctx(), 5)
    assert (candidate.id, candidate.category, candidate.drawn) == ("M-006", "bank", False)
    assert (candidate.group, candidate.rank) == ("goal_1", 75)
    assert candidate.params == {"amount": f"100{NBSP}000{NBSP}kr"}


def test_74_999_sends_the_50_message_or_none_once_it_is_sent() -> None:
    assert _ids(propose_bank_messages(_state(0, 74_999), _ctx(), 5)) == ["M-005"]
    assert propose_bank_messages(_state(0, 74_999, arrived=("M-005",)), _ctx(), 5) == []


def test_the_bsu_counts_toward_goal_1() -> None:
    """Rule 13: net savings is the current account plus savings plus the BSU (Story
    3.2), so 25 000 + 25 000 + 25 000 sends the 75 % message."""
    state = _state(25_000, 25_000, bsu=25_000)
    (candidate,) = propose_bank_messages(state, _ctx(), 2)
    assert (candidate.id, candidate.group, candidate.rank) == ("M-006", "goal_1", 75)


def test_several_passed_in_one_month_send_only_the_highest() -> None:
    """0 → 80 000: only 75 %; 25 and 50 count as passed, so they never come later."""
    assert _ids(propose_bank_messages(_state(0, 80_000), _ctx(), 5)) == ["M-006"]
    after = _state(0, 80_000, arrived=("M-006",))
    assert propose_bank_messages(after, _ctx(), 5) == []


def test_a_carried_threshold_counts_as_sent_and_a_higher_one_still_comes() -> None:
    assert propose_bank_messages(_state(0, 60_000, carried=("M-005",)), _ctx(), 5) == []
    assert _ids(propose_bank_messages(_state(0, 76_000, carried=("M-005",)), _ctx(), 5)) == [
        "M-006"
    ]


def test_falling_below_and_rising_again_sends_nothing_twice() -> None:
    assert propose_bank_messages(_state(0, 30_000, arrived=("M-006",)), _ctx(), 5) == []


@pytest.mark.parametrize("goal", ["debt_free", "experience", None])
def test_only_goal_1_gets_threshold_messages(goal: str | None) -> None:
    assert propose_bank_messages(_state(0, 100_000), _ctx(goal), 5) == []


# --- the savings-interest message ------------------------------------------------------------


@pytest.mark.parametrize(("earned", "sent"), [(49, False), (50, False), (51, True)])
def test_the_interest_message_comes_once_the_sum_is_above_50(earned: int, sent: bool) -> None:
    """«Over 50 kr»: 49 and exactly 50 don't send it; 51 does, with `{amount}` 51 kr."""
    state = _state(interest=(earned - 10,), open_interest=10)
    candidates = propose_bank_messages(state, _ctx("debt_free"), 2)
    if not sent:
        assert candidates == []
        return
    (candidate,) = candidates
    assert (candidate.id, candidate.category, candidate.group) == ("M-003", "bank", None)
    assert candidate.params == {"amount": f"51{NBSP}kr"}


def test_the_interest_message_is_sent_once() -> None:
    for held in ({"arrived": ("M-003",)}, {"carried": ("M-003",)}):
        state = _state(interest=(40, 40), **held)  # type: ignore[arg-type]
        assert propose_bank_messages(state, _ctx("debt_free"), 3) == []


def test_the_interest_threshold_is_config() -> None:
    state = _state(interest=(30,))
    assert propose_bank_messages(state, _ctx("debt_free", interest_message_threshold=20), 2)


def test_goal_1_proposes_the_threshold_before_the_interest() -> None:
    state = _state(0, 30_000, interest=(60,))
    assert _ids(propose_bank_messages(state, _ctx(), 2)) == ["M-004", "M-003"]


# --- the drawn messages ------------------------------------------------------------------------


def test_every_drawn_message_is_proposed_as_drawn_info_in_id_order() -> None:
    candidates = propose_drawn_messages(_state(), _ctx(), 5)
    assert _ids(candidates) == ["M-001", "M-002", "M-008"]
    assert {(c.category, c.drawn, c.version) for c in candidates} == {("info", True, 1)}
    assert all(c.params == {} for c in candidates)


def test_an_invitation_is_proposed_as_a_drawn_invitation_candidate() -> None:
    """Story 6.2: an invitation (kind `invitation`, drawn, not one-off) is a drawn candidate
    of its own category, which the selection step fills after the bank's and before info."""
    invitation = Message.model_validate(
        {
            "id": "M-030",
            "version": 1,
            "kind": "invitation",
            "sender": "emma",
            "text": "Kino?",
            "activity": "A-008",
            "arrival": drawn(once=False),
        }
    )
    candidates = propose_drawn_messages(_state(), _ctx(offers=(invitation,)), 5)
    (invited,) = [c for c in candidates if c.id == "M-030"]
    assert (invited.category, invited.drawn, invited.version) == ("invitation", True, 1)
    assert {c.category for c in candidates if c.id != "M-030"} == {"info"}


def test_a_drawn_offer_is_proposed_as_a_drawn_offer_candidate() -> None:
    """Story 8.4: M-081 (arrival `drawn_offer`) is a drawn candidate of category `offer`;
    the selection step decides with its year draw whether it comes."""
    candidates = propose_drawn_messages(_state(), _ctx(offers=(gift_moped_message(),)), 5)
    (gift,) = [c for c in candidates if c.id == "M-081"]
    assert (gift.category, gift.drawn, gift.version, gift.params) == ("offer", True, 1, {})


# --- the offers (Story 5.3) ---------------------------------------------------------------------

CARD = offer_message("M-040", "credit_card", "has_card")
SUMMER = offer_message("M-041", "summer_job")
EXPERIENCE = offer_message("M-042", "experience")
OFFERS = (CARD, SUMMER, EXPERIENCE)


@pytest.mark.parametrize(("month", "ids"), [(38, []), (39, ["M-040"]), (40, [])])
def test_an_offer_is_proposed_in_its_offer_month_only(month: int, ids: list[str]) -> None:
    candidates = propose_offer_messages(_state(), _ctx(offers=OFFERS), month)
    assert _ids(candidates) == ids
    assert all((c.category, c.drawn, c.params) == ("offer", False, {}) for c in candidates)


def test_the_summer_job_offer_comes_each_year() -> None:
    """Every month with an offer for goal 1: the summer job's three and the card's 39."""
    ctx = _ctx(offers=OFFERS)
    proposed = [(m, _ids(propose_offer_messages(_state(), ctx, m))) for m in range(1, 61)]
    assert [(m, ids) for m, ids in proposed if ids] == [
        (18, ["M-041"]),
        (30, ["M-041"]),
        (39, ["M-040"]),
        (42, ["M-041"]),
    ]


@pytest.mark.parametrize(("goal", "ids"), [("experience", ["M-042"]), ("save_big", [])])
def test_the_experience_offer_is_for_goal_3_only(goal: str, ids: list[str]) -> None:
    assert _ids(propose_offer_messages(_state(), _ctx(goal, offers=OFFERS), 44)) == ids


def test_a_row_with_no_offer_message_proposes_nothing() -> None:
    """As in v1: the part-time job is offered in month 3, but no message names it."""
    assert propose_offer_messages(_state(), _ctx(offers=OFFERS), 3) == []
    assert propose_offer_messages(_state(), _ctx(), 39) == []


def test_two_rows_due_in_one_month_are_proposed_in_table_order() -> None:
    """Moped licence and moped both offered in 13 (a test table): table order."""
    rows = [
        {"option": "moped_licence", "month": 13, "age": 16, "offers": [13]},
        {"option": "moped", "month": 13, "age": 16, "offers": [13]},
    ]
    offers = (offer_message("M-051", "moped"), offer_message("M-050", "moped_licence"))
    assert _ids(propose_offer_messages(_state(), _ctx(offers=offers, unlock_table=rows), 13)) == [
        "M-050",
        "M-051",
    ]


# --- the follow-up proposer (Story 5.5) -------------------------------------------------


class _Money(EffectParams):
    amount: int


class _Flag(EffectParams):
    flag: str
    text: str

    def flags_set(self) -> frozenset[str]:
        return frozenset({self.flag})


class _Cleared(EffectParams):
    flag: str
    text: str


def _effects_kernel() -> Kernel:
    """The effect kinds the fixtures' pair uses, typed by stand-in handlers (the real ones
    are `life`'s): only `flag_set` sets a flag."""
    builder = KernelBuilder()
    builder.add_slice("stub")
    for kind, params in (("money", _Money), ("flag_set", _Flag), ("flag_clear", _Cleared)):
        builder.add_effect_handler(kind, params, lambda *_: True, lambda state, *_: state)
    return builder.build()


EFFECTS_KERNEL = _effects_kernel()


def _pair_ctx() -> KernelContext:
    return KernelContext(
        content=library(extra_events=FOLLOW_UP_PAIR),
        config=config(),
        facts=MappingProxyType(dict(default_facts())),
        draws=Draws(1),
        effects=EFFECTS_KERNEL.effects,
    )


def _chosen(*records: tuple[int, str, int]) -> Any:
    """Event choice records (month, event, option), in order."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    return with_section(
        state,
        ChoicesSection(
            next_seq=len(records) + 1,
            records=[
                ChoiceRecord(
                    seq=seq,
                    month=month,
                    event_id=event,
                    event_version=1,
                    option=option,
                    stress=0,
                    social=0,
                )
                for seq, (month, event, option) in enumerate(records, start=1)
            ],
        ),
    )


def test_an_opener_chosen_with_the_flag_option_proposes_its_follow_up() -> None:
    proposed = propose_follow_ups(_chosen((1, "E-000", 0), (4, "E-010", 0)), _pair_ctx(), 5)
    assert proposed == [FollowUpCandidate(id="E-011", version=1, opener="E-010", opened=4)]


def test_the_openers_other_option_opens_nothing() -> None:
    assert propose_follow_ups(_chosen((4, "E-010", 1)), _pair_ctx(), 5) == []


def test_an_option_record_or_an_event_outside_a_pair_proposes_nothing() -> None:
    """E-006 sets `lent_money` too, but has no boomerang; an open option's record isn't an
    event's choice."""
    state = _chosen((4, "E-006", 0))
    records = section(state, ChoicesSection).records
    option = records[0].model_copy(update={"event_id": "E-010", "kind": "option", "seq": 2})
    state = with_section(state, ChoicesSection(next_seq=3, records=[*records, option]))
    assert propose_follow_ups(state, _pair_ctx(), 5) == []


def test_a_follow_up_already_chosen_isnt_proposed_again() -> None:
    state = _chosen((4, "E-010", 0), (10, "E-011", 0))
    assert propose_follow_ups(state, _pair_ctx(), 11) == []
