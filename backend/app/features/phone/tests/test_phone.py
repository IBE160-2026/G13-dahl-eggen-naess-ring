"""The inbox (FR-54, AD-8, AD-13, Story 5.1): the `phone` view part, row by row of the
spec's I/O matrix, on a test kernel with the `phone` slice alone.

The slice reads kernel sections only (the core, the choice records and the month's
selection), so no stub slice is needed. Messages arrive only through tests in 5.1: the
tests write `PhoneSection` as Story 5.2's selection step will. The library is the engine
fixtures', with a sender put on E-004 (Ida) for the event copy.
"""

import uuid
from typing import Any

import pytest

from app.features.phone import contrib
from app.features.phone.engine.section import ArrivedMessage, PhoneSection
from app.features.phone.engine.view import PhonePart
from app.shared.engine.choices import record_choice
from app.shared.engine.content_model import (
    ContentIdMissing,
    ContentSet,
    Event,
    LibraryVersion,
    Message,
    Sender,
)
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.state import CORE, GameCore, load_state, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import config, library, with_event

IDA_TEXT = "Har du sett siste episode, {nickname}?"
NBSP = " "


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("phone")
    contrib.contribute(builder)
    return builder.build()


KERNEL = _kernel()


def _library(sender_text: str = IDA_TEXT, **messages: Message) -> LibraryVersion:
    """The engine fixtures' library with Ida as E-004's sender, and `messages` added."""
    base = library()
    e004 = base.events["E-004"]
    assert isinstance(e004, Event)
    events = dict(base.events)
    events["E-004"] = e004.model_copy(update={"sender": Sender(id="ida", text=sender_text)})
    return base.model_copy(update={"events": events, "messages": {**base.messages, **messages}})


def _content(lib: LibraryVersion | None = None) -> ContentSet:
    return ContentSet(configs={"v1": config()}, libraries={"v1": lib or _library()})


def _state(month: int = 4, *stored: ArrivedMessage) -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    return with_section(state, PhoneSection(messages=list(stored)))


def _arrived(id: str, month: int, **params: str) -> ArrivedMessage:
    return ArrivedMessage(id=id, version=1, month=month, params=params)


def _chosen(state: Any, month: int, event_id: str, version: int = 1) -> Any:
    state, _ = record_choice(
        state,
        month=month,
        event_id=event_id,
        event_version=version,
        option=0,
        stress=0,
        social=0,
    )
    return state


def _phone(state: Any, content: ContentSet | None = None) -> PhonePart:
    shown = view(state, content or _content(), KERNEL, nickname="Ola", start_versions=None)
    phone = shown.phone  # type: ignore[attr-defined]
    assert isinstance(phone, PhonePart)
    return phone


def _keys(phone: PhonePart) -> list[tuple[str, bool]]:
    return [(row.key, row.new) for row in phone.rows]


# --- the matrix -----------------------------------------------------------------------------


def test_two_new_this_month_and_one_earlier() -> None:
    """Two stored this month and one from month 3: the headings, the order and `new`."""
    state = _state(
        4,
        _arrived("M-003", 3, amount=f"1{NBSP}200{NBSP}kr"),
        _arrived("M-001", 4),
        _arrived("M-002", 4),
    )
    phone = _phone(state)
    assert phone.new_heading == "Nye i april"
    assert phone.earlier_heading == "Tidligere"
    assert _keys(phone) == [("m4-1", True), ("m4-2", True), ("m3-0", False)]
    family, emma, bank = phone.rows
    assert (family.sender_name, family.sender_initial, family.sender_colour) == (
        "Mamma",
        "M",
        "family",
    )
    assert (emma.sender_name, emma.sender_initial, emma.sender_colour) == ("Emma", "E", "emma")
    assert (bank.sender_name, bank.sender_colour) == ("Banken", "bank")
    assert {row.kind for row in phone.rows} == {"info"}
    # The nickname and the arrival month are filled in now; a figure comes from the
    # parameters stored when the message arrived.
    assert emma.text == "Hei Ola! Ses i april?"
    assert bank.text == f"Du har 1{NBSP}200{NBSP}kr på sparekontoen."
    assert (bank.month, bank.month_label, bank.month_name) == (3, "mar", "mars")


def test_the_open_events_copy_comes_first_and_is_never_stored() -> None:
    """Open event E-004 (sender Ida): the first row, Ida «I» in the friend colour, with
    the sender text; `phone` stays empty."""
    state = with_event(_state(4, _arrived("M-001", 4)), "E-004")
    phone = _phone(state)
    assert _keys(phone) == [("e4-E-004", True), ("m4-0", True)]
    copy = phone.rows[0]
    assert copy.kind == "event"
    assert (copy.sender_name, copy.sender_initial, copy.sender_colour) == ("Ida", "I", "friend")
    assert copy.text == "Har du sett siste episode, Ola?"
    assert section(state, PhoneSection).messages == [_arrived("M-001", 4)]


def test_a_chosen_events_copy_stays_in_its_month() -> None:
    """Once chosen the copy comes from the choice record, and next month it is earlier."""
    state = _chosen(with_event(_state(4), "E-004"), 4, "E-004")
    assert _keys(_phone(state)) == [("e4-E-004", True)]
    later = with_section(state, section(state, GameCore).model_copy(update={"current_month": 5}))
    assert _keys(_phone(later)) == [("e4-E-004", False)]


def test_a_chosen_events_copy_says_the_month_it_came_in() -> None:
    """The copy's `{month}` is the month the event came in, not the open one."""
    content = _content(_library(sender_text="Husker du {month}, {nickname}?"))
    state = _chosen(with_event(_state(4), "E-004"), 4, "E-004")
    later = with_section(state, section(state, GameCore).model_copy(update={"current_month": 5}))
    assert _phone(later, content).rows[0].text == "Husker du april, Ola?"


def test_a_stored_messages_month_is_the_month_it_arrived() -> None:
    """M-002 «Hei {nickname}! Ses i {month}?» arrived in month 4, viewed in month 5."""
    assert _phone(_state(5, _arrived("M-002", 4))).rows[0].text == "Hei Ola! Ses i april?"


@pytest.mark.parametrize(
    ("event_id", "version"),
    [
        ("E-001", 1),  # no sender
        ("E-000", 1),  # the gift
        ("E-004", 2),  # the version changed
        ("E-999", 1),  # the id is gone
    ],
)
def test_no_copy_without_a_sender_or_a_matching_event(event_id: str, version: int) -> None:
    chosen = _chosen(_state(4), 4, event_id, version)
    assert _phone(chosen).rows == []
    stored = with_event(_state(4), event_id, version=version)
    assert _phone(stored).rows == []


def test_an_earlier_months_message_is_never_new() -> None:
    """Next month: a message nobody opened sits under «Tidligere» with no mark."""
    phone = _phone(_state(5, _arrived("M-001", 4)))
    assert phone.new_heading == "Nye i mai"
    assert _keys(phone) == [("m4-0", False)]


@pytest.mark.parametrize("status", ["completed", "ended"])
def test_a_life_no_longer_active_has_no_new_rows(status: str) -> None:
    """Month 60 completed: its rows stay in the inbox but aren't new, so a reload of the
    finished life brings back no toast, sticker count or badge."""
    state = _state(60, _arrived("M-001", 60), _arrived("M-002", 59))
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"status": status}))
    assert _keys(_phone(state)) == [("m60-0", False), ("m59-1", False)]


def test_empty_inbox() -> None:
    assert _phone(_state(4)).rows == []


def test_no_playthrough_has_no_phone() -> None:
    shown = view(None, _content(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    assert shown.phone is None  # type: ignore[attr-defined]


def test_a_message_from_a_later_month_isnt_shown() -> None:
    assert _phone(_state(4, _arrived("M-001", 5))).rows == []


def test_a_repeated_message_id_gets_its_own_key() -> None:
    phone = _phone(_state(4, _arrived("M-001", 3), _arrived("M-001", 4)))
    assert _keys(phone) == [("m4-1", True), ("m3-0", False)]


def test_sender_colours_follow_the_sender_kind() -> None:
    boss = Message(id="M-010", version=1, kind="info", sender="boss", text="Ny vakt?")
    jonas = Message(id="M-011", version=1, kind="info", sender="jonas", text="Gaming?")
    state = _state(4, _arrived("M-010", 4), _arrived("M-011", 4))
    rows = _phone(state, _content(_library(**{"M-010": boss, "M-011": jonas}))).rows
    assert [(row.sender_name, row.sender_initial, row.sender_colour) for row in rows] == [
        ("Sjefen", "S", "job"),
        ("Jonas", "J", "friend"),
    ]


def test_a_stored_message_the_library_lacks_is_content_id_missing() -> None:
    with pytest.raises(ContentIdMissing):
        _phone(_state(4, _arrived("M-404", 4)))


def test_a_document_from_before_story_5_1_loads_with_an_empty_phone() -> None:
    """Old state: no `phone` key in the document, and no upgrade step (no schema bump)."""
    document = _state(4).model_dump(mode="json")
    del document["phone"]
    loaded = load_state(KERNEL, document)
    assert section(loaded, PhoneSection) == PhoneSection()
    assert section(loaded, GameCore).state_schema == document[CORE]["state_schema"]
