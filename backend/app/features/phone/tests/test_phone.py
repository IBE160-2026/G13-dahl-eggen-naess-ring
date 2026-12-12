"""The inbox (FR-54, AD-8, AD-13, Stories 5.1 and 5.2): the `phone` view part, row by row
of the spec's I/O matrix, on a test kernel with the `phone` slice alone.

The slice reads kernel sections only (the core, the choice records, the month's selection
and the arrived messages), so no stub slice is needed. These tests write the kernel's
`messages` section as the selection step does (the step itself is tested in
`shared/tests/test_messages.py`, the proposers in `test_proposers.py`). The library is
the engine fixtures', with a sender put on E-004 (Ida) for the event copy.
"""

import uuid
from typing import Any

import pytest

from app.features.phone import contrib
from app.features.phone.engine.view import PhonePart, build_messages_row
from app.shared.engine.choices import record_choice
from app.shared.engine.content_model import (
    ContentIdMissing,
    ContentSet,
    Event,
    LibraryVersion,
    Message,
    Sender,
)
from app.shared.engine.context import ViewContext
from app.shared.engine.facts import default_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.selection import ArrivedMessage, MessagesSection
from app.shared.engine.state import CORE, GameCore, load_state, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import (
    config,
    drawn,
    gift_moped_message,
    library,
    offer_message,
    with_event,
)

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
    return with_section(state, MessagesSection(arrived=list(stored)))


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


def _vctx(state: Any) -> ViewContext:
    content = _content()
    return ViewContext(
        state=state,
        content=content.libraries["v1"] if state is not None else None,
        config=content.configs["v1"] if state is not None else None,
        facts=default_facts(),
        nickname="Ola",
        start_content=None,
        start_config=None,
        pending="none",
    )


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


def test_a_rows_age_tells_march_of_year_1_from_march_of_year_3() -> None:
    """#348: a row carries the player's age the month it arrived, never a year. March of
    year 1 (month 3) and March of year 3 (month 27) share «mar» but not the age."""
    phone = _phone(_state(28, _arrived("M-001", 3), _arrived("M-001", 27)))
    year_3, year_1 = phone.rows
    assert (year_1.month_label, year_1.age, year_1.age_label) == ("mar", 15, "15 år")
    assert (year_3.month_label, year_3.age, year_3.age_label) == ("mar", 17, "17 år")


@pytest.mark.parametrize(("month", "age"), [(1, 15), (12, 15), (13, 16), (60, 19)])
def test_a_rows_age_turns_at_january(month: int, age: int) -> None:
    """#348: the age goes up with the calendar year, from 15 in month 1 to 19 in month 60."""
    row = _phone(_state(month, _arrived("M-001", month))).rows[0]
    assert (row.age, row.age_label) == (age, f"{age} år")


def test_an_event_copys_age_is_the_month_it_came_in() -> None:
    """The copy of an event chosen in month 13 is «16 år», as a stored message would be."""
    state = _chosen(with_event(_state(13), "E-004"), 13, "E-004")
    later = with_section(state, section(state, GameCore).model_copy(update={"current_month": 14}))
    copy = _phone(later).rows[0]
    assert (copy.kind, copy.month, copy.age, copy.age_label) == ("event", 13, 16, "16 år")


def test_the_open_events_copy_comes_after_the_stored_messages_and_is_never_stored() -> None:
    """Open event E-004 (sender Ida): after the month's stored messages (Story 5.2's toast
    order), Ida «I» in the friend colour, with the sender text; nothing is stored."""
    state = with_event(_state(4, _arrived("M-001", 4)), "E-004")
    phone = _phone(state)
    assert _keys(phone) == [("m4-0", True), ("e4-E-004", True)]
    copy = phone.rows[1]
    assert copy.kind == "event"
    assert (copy.sender_name, copy.sender_initial, copy.sender_colour) == ("Ida", "I", "friend")
    assert copy.text == "Har du sett siste episode, Ola?"
    assert section(state, MessagesSection).arrived == [_arrived("M-001", 4)]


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
    arrival = {"type": "drawn", "age": {"from": "15y0m", "to": "19y11m"}, "once": True}
    boss, jonas = (
        Message.model_validate(
            {"id": id, "version": 1, "kind": "info", "sender": sender, "text": text}
            | {"arrival": arrival}
        )
        for id, sender, text in (("M-010", "boss", "Ny vakt?"), ("M-011", "jonas", "Gaming?"))
    )
    state = _state(4, _arrived("M-010", 4), _arrived("M-011", 4))
    rows = _phone(state, _content(_library(**{"M-010": boss, "M-011": jonas}))).rows
    assert [(row.sender_name, row.sender_initial, row.sender_colour) for row in rows] == [
        ("Sjefen", "S", "job"),
        ("Jonas", "J", "friend"),
    ]


def test_a_stored_message_the_library_lacks_is_content_id_missing() -> None:
    with pytest.raises(ContentIdMissing):
        _phone(_state(4, _arrived("M-404", 4)))


def test_a_stored_version_the_library_doesnt_have_is_content_id_missing() -> None:
    """Story 5.2: a stored message at another version than the library's is the same
    error as a missing id, never a render with the wrong placeholders."""
    stored = ArrivedMessage(id="M-001", version=2, month=4)
    with pytest.raises(ContentIdMissing, match="M-001 version 2"):
        _phone(_state(4, stored))


def test_a_bank_message_renders_its_stored_amount() -> None:
    """M-006 (goal 1's 75 %) with the target captured when it arrived."""
    phone = _phone(_state(4, _arrived("M-006", 4, amount=f"100{NBSP}000{NBSP}kr")))
    assert phone.rows[0].text == f"75 % av 100{NBSP}000{NBSP}kr."


def test_an_offer_message_is_an_offer_row_before_the_months_other_messages() -> None:
    """Story 5.3: kind `offer`, stored first in its month, so it leads the inbox."""
    lib = _library(**{"M-040": offer_message("M-040", "credit_card")})
    state = _state(39, _arrived("M-040", 39), _arrived("M-001", 39))
    phone = _phone(state, _content(lib))
    assert [(row.key, row.kind) for row in phone.rows] == [("m39-0", "offer"), ("m39-1", "info")]
    assert phone.rows[0].text == "Tilbud: credit_card."


def test_an_invitation_is_an_invitation_row_that_names_its_activity() -> None:
    """Story 6.2: kind `invitation` carries its activity's id, which the thread looks up in
    the plan's list; any other row has none."""
    invitation = Message.model_validate(
        {
            "id": "M-030",
            "version": 1,
            "kind": "invitation",
            "sender": "ida",
            "text": "Kino i {month}?",
            "activity": "A-008",
            "arrival": drawn(once=False),
        }
    )
    lib = _library(**{"M-030": invitation})
    phone = _phone(_state(4, _arrived("M-030", 4), _arrived("M-001", 4)), _content(lib))
    assert [(row.key, row.kind, row.activity) for row in phone.rows] == [
        ("m4-0", "invitation", "A-008"),
        ("m4-1", "info", None),
    ]
    assert phone.rows[0].text == "Kino i april?"


def test_a_drawn_offer_is_an_offer_row_that_names_what_it_offers() -> None:
    """Story 8.4: M-081 is an offer row with `drawn_offer` `gift_moped` and no open option,
    so the thread shows `belongings`' gift card; any other row has no `drawn_offer`."""
    lib = _library(**{"M-081": gift_moped_message()})
    phone = _phone(_state(17, _arrived("M-081", 17), _arrived("M-001", 17)), _content(lib))
    assert [(row.key, row.kind, row.drawn_offer, row.option) for row in phone.rows] == [
        ("m17-0", "offer", "gift_moped", None),
        ("m17-1", "info", None, None),
    ]
    assert phone.rows[0].text == "Ola, du kan få en moped."


def test_a_taken_jobs_choice_has_no_event_copy() -> None:
    """Story 6.3: a job taken is an `option` record, no event, so no copy."""
    state, _ = record_choice(
        _state(4),
        month=3,
        event_id="part_time_job",
        event_version=0,
        option=0,
        stress=0,
        social=0,
        kind="option",
    )
    assert _phone(state).rows == []


def test_a_document_with_story_5_1s_phone_key_loads_with_empty_messages() -> None:
    """Old state: Story 5.1's `phone` section (only tests wrote it) is ignored, the kernel's
    `messages` section is empty, and there is no upgrade step (no schema bump)."""
    document = _state(4).model_dump(mode="json")
    del document["messages"]
    document["phone"] = {"messages": [{"source": "library", "id": "M-001", "version": 1}]}
    loaded = load_state(KERNEL, document)
    assert section(loaded, MessagesSection) == MessagesSection()
    assert section(loaded, GameCore).state_schema == document[CORE]["state_schema"]
    assert _phone(loaded).rows == []


# --- the recap's row (Story 5.2) -----------------------------------------------------------


def test_the_recap_row_counts_this_months_messages_only() -> None:
    """Two this month, one last month, and the event copy: «Nye» 2 (the copy isn't a
    message)."""
    state = with_event(
        _state(4, _arrived("M-001", 3), _arrived("M-002", 4), _arrived("M-003", 4, amount="1")),
        "E-004",
    )
    row = build_messages_row(_vctx(state))
    assert row is not None
    assert (row.id, row.label, row.text) == ("phone.messages", "Nye", "2")


def test_the_recap_row_says_0_with_no_message_and_is_none_with_no_life() -> None:
    row = build_messages_row(_vctx(_state(4)))
    assert row is not None and row.text == "0"
    assert build_messages_row(_vctx(None)) is None
