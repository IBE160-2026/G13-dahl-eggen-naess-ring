"""The month's messages on the real kernel (FR-55, AD-8, Story 5.2): a seeded playthrough
of all 60 months, played by the engine, and an old document with Story 5.1's `phone` key.

The content is the engine fixtures': a gift of 30 000 kr, all saved, so goal 1's 25 %
message and the savings-interest message (about 72 kr of interest in month 2) arrive in
month 2, beside at most one drawn info message. Like library v1, it has no offer message,
so no offer arrives (Story 5.3); a test adds fixture offers to see them arrive in their
offer months, outside the cap.
"""

import uuid
from collections import Counter
from typing import Any

from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.registry import build_kernel
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.content_model import ContentSet
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.kernel import Kernel
from app.shared.engine.pipeline import apply
from app.shared.engine.selection import MessagesSection
from app.shared.engine.state import LAST_MONTH, GameCore, load_state, new_state, section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import MESSAGES, config, content_set, library, offer_message

KERNEL = build_kernel()
CONTENT = content_set()
CAP = 3


def _view(kernel: Kernel, state: Any) -> Any:
    return view(state, CONTENT, kernel, nickname="Ola", start_versions=("v1", "v1"))


def _played(seed: int, goal: str = "save_big", content: ContentSet = CONTENT) -> Any:
    """A life played to its end: the gift all saved, each event's first open option."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = state.model_copy(update={"draws": DrawStore(values={f"1:{pengegave_key()}": 30000})})
    start = StartAction(type="start", life_goal=goal, library_version="v1")  # type: ignore[arg-type]
    state = apply(state, start, content, seed, KERNEL)
    for action in (
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = apply(state, action, content, seed, KERNEL)
    while section(state, GameCore).status == "active":
        shown = view(state, content, KERNEL, nickname="Ola", start_versions=("v1", "v1"))
        if shown.pending == "event":
            option = next(o.option for o in shown.event.options if not o.locked)
            choice = EventChoiceAction(type="event_choice", option=option)
            state = apply(state, choice, content, seed, KERNEL)
        version = section(state, GameCore).plan_version
        state = apply(
            state, ContinueAction(type="continue", plan_version=version), content, seed, KERNEL
        )
    return state


def test_a_seeded_playthrough_keeps_the_cap_and_never_repeats_a_one_off() -> None:
    for seed in (1, 2, 3):
        state = _played(seed)
        assert section(state, GameCore).current_month == LAST_MONTH
        arrived = section(state, MessagesSection).arrived
        per_month = Counter(message.month for message in arrived)
        assert max(per_month.values()) <= CAP
        assert 1 not in per_month  # month 1 opens with the start, never the step
        # No offer message in the library, so none arrives (Story 5.3).
        assert {m.id for m in arrived} <= set(MESSAGES)
        assert not any(CONTENT.libraries["v1"].message(m.id).kind == "offer" for m in arrived)
        once = {id for id, raw in MESSAGES.items() if raw["arrival"].get("once")}
        counted = Counter(message.id for message in arrived)
        assert all(counted[id] <= 1 for id in once)
        # Each threshold and the interest message at most once, and goal 1's first two
        # bank messages in month 2, in fill order.
        bank = [m for m in arrived if m.id in {"M-003", "M-004", "M-005", "M-006", "M-007"}]
        assert len(bank) == len({m.id for m in bank})
        month_2 = [m.id for m in arrived if m.month == 2]
        assert month_2[:2] == ["M-004", "M-003"]
        assert len(month_2) == CAP


def _with_offers() -> ContentSet:
    lib = library()
    offers = {
        "M-040": offer_message("M-040", "credit_card"),
        "M-041": offer_message("M-041", "summer_job"),
        "M-042": offer_message("M-042", "experience"),
    }
    lib = lib.model_copy(update={"messages": {**lib.messages, **offers}})
    return ContentSet(configs={"v1": config()}, libraries={"v1": lib})


def test_a_fixture_offer_arrives_in_its_offer_months_outside_the_cap() -> None:
    """Story 5.3: the card's offer in 39, the summer job's in 18, 30 and 42, and the
    experience's in 44 for goal 3 only; each first in its month, and the cap holds for the
    rest."""
    for goal, experience in (("save_big", []), ("experience", [44])):
        arrived = section(_played(1, goal, _with_offers()), MessagesSection).arrived
        offers = [(m.id, m.month) for m in arrived if m.id in {"M-040", "M-041", "M-042"}]
        expected = [("M-041", 18), ("M-041", 30), ("M-040", 39), ("M-041", 42)]
        expected += [("M-042", month) for month in experience]
        assert sorted(offers, key=lambda o: o[1]) == expected, goal
        for id, month in offers:
            in_month = [m.id for m in arrived if m.month == month]
            assert in_month[0] == id
            assert len(in_month) - 1 <= CAP


def test_the_same_seed_gives_the_same_messages() -> None:
    first = section(_played(5), MessagesSection)
    second = section(_played(5), MessagesSection)
    assert first == second


def test_another_goal_gets_no_threshold_message() -> None:
    arrived = section(_played(1, goal="debt_free"), MessagesSection).arrived
    assert not {m.id for m in arrived} & {"M-004", "M-005", "M-006", "M-007"}
    assert [m.id for m in arrived].count("M-003") == 1


def test_a_reload_shows_the_same_stored_messages() -> None:
    """The view never draws: the same month viewed twice has the same rows."""
    state = _played(1)
    assert _view(KERNEL, state).phone == _view(KERNEL, state).phone


def test_an_old_document_with_a_phone_key_loads_with_empty_messages() -> None:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    document = state.model_dump(mode="json")
    del document["messages"]
    document["phone"] = {
        "messages": [{"source": "library", "id": "M-001", "version": 1, "month": 1}]
    }
    loaded = load_state(KERNEL, document)
    assert section(loaded, MessagesSection) == MessagesSection()
