"""The `phone` slice's view part `phone` (FR-54, AD-13, Story 5.1): the inbox. Pure.

The part lists every message that has arrived, as rows, and the inbox's two headings,
«Nye i <måned>» and «Tidligere», from the engine's `phone` texts. Two things make a row:

- a stored message (`PhoneSection.messages`), its text from the pinned library's
  `messages/`, rendered with the parameters stored when it arrived plus `{nickname}` and
  `{month}` (its arrival month), the only two resolved now (AD-13);
- the phone's copy of a month's event with a sender (FR-54): every regular event in the
  choice records, and the month's open event. A copy shows only when its pinned library
  has the same id and version and a `sender`, so the gift (`GiftEvent`) and a missing or
  changed event are skipped, as `eligible_events` skips them. Its text is `sender.text`.
  It is never stored in `phone`, and it doesn't count toward Story 5.2's cap.

Months run newest first. Within a month the event copy comes first, then the stored
messages in stored order, until Story 5.2 sets the fill order. A row is `new` in the
month it arrived: the open month, while the life is active. A life that is no longer
active opens no month, so month 60's rows aren't new once it is completed: no toast or
count comes back on a reload of a finished life. Nothing about reading is here: the
frontend keeps what was opened in its page session (AD-18), and an earlier month has no
unread mark.

A row's key is unique per arrival, even when Story 5.2 repeats a message id:
`m<month>-<index in phone.messages>` for a stored message and `e<month>-<event id>` for an
event copy. `/mobil/[id]` uses it. The sender's name comes from `lists.yaml`, its initial
is the name's first letter, and its colour key is `emma` for Emma, `friend` for the other
friends, `family`, `job` for the employer and `bank` (DESIGN «Senders»). The part is null
with no playthrough.
"""

from typing import Literal

from pydantic import BaseModel

from app.features.phone.engine.section import ArrivedMessage, PhoneSection
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import (
    ContentIdMissing,
    Event,
    LibraryVersion,
    ListedSender,
)
from app.shared.engine.context import ViewContext
from app.shared.engine.format import MONTH_LABELS, MONTH_NAMES, render
from app.shared.engine.selection import open_event
from app.shared.engine.state import GameCore, section

PHONE_TEXTS = "phone"
# Emma has her own colour (DESIGN `sender-emma`); the other friends share one.
EMMA = "emma"

SenderColour = Literal["emma", "friend", "family", "job", "bank"]
RowKind = Literal["info", "event"]

_KIND_COLOURS: dict[str, SenderColour] = {
    "friend": "friend",
    "family": "family",
    "employer": "job",
    "bank": "bank",
}


class MessageRowView(BaseModel):
    """One row of the inbox (surface 10), and the thread it opens (surface 11)."""

    # `m<month>-<index>` for a stored message, `e<month>-<event id>` for an event copy.
    key: str
    # `info` for an info message, `event` for the copy of the month's event.
    kind: RowKind
    # The fictional name from `lists.yaml`, «Emma».
    sender_name: str
    # The name's first letter, in the round avatar.
    sender_initial: str
    # The avatar's colour key (DESIGN «Senders»).
    sender_colour: SenderColour
    # The rendered text.
    text: str
    # The game month it arrived in (1-60).
    month: int
    # That month's short label, «mar», beside the row.
    month_label: str
    # That month's name, «mars», in the thread.
    month_name: str
    # It arrived in the open month (FR-54); an earlier month's message is never new.
    new: bool


class PhonePart(BaseModel):
    """The inbox (surface 10): its headings and every arrived message, newest month first."""

    # «Nye i mars»: over the open month's messages.
    new_heading: str
    # «Tidligere»: over the earlier months' messages.
    earlier_heading: str
    rows: list[MessageRowView]


def month_name(month: int) -> str:
    """Game month `month`'s name in running text, «mars»."""
    return MONTH_NAMES[(month - 1) % 12].lower()


def _sender(library: LibraryVersion, sender_id: str) -> ListedSender:
    """The listed sender; the content check makes sure it is there."""
    for sender in library.lists.senders:
        if sender.id == sender_id:
            return sender
    raise ContentIdMissing("sender", sender_id, library.name)


def _colour(sender: ListedSender) -> SenderColour:
    return "emma" if sender.id == EMMA else _KIND_COLOURS[sender.kind]


def _row(
    *,
    key: str,
    kind: RowKind,
    sender: ListedSender,
    text: str,
    month: int,
    current: int,
) -> MessageRowView:
    return MessageRowView(
        key=key,
        kind=kind,
        sender_name=sender.name,
        sender_initial=sender.name[:1],
        sender_colour=_colour(sender),
        text=text,
        month=month,
        month_label=MONTH_LABELS[(month - 1) % 12],
        month_name=month_name(month),
        new=month == current,
    )


def _event_copies(
    state: BaseModel, library: LibraryVersion, nickname: str, current: int
) -> list[MessageRowView]:
    """The copy of each event with a sender: the chosen ones in record order, then the
    open one. An event the pinned library lacks, or has at another version, is skipped."""
    held = [
        (record.month, record.event_id, record.event_version)
        for record in section(state, ChoicesSection).records
    ]
    stored = open_event(state)
    if stored is not None:
        held.append((current, stored.id, stored.version))
    rows = []
    for month, event_id, version in held:
        event = library.events.get(event_id)
        if not isinstance(event, Event) or event.version != version or event.sender is None:
            continue
        if month > current:
            continue
        text = render(event.sender.text, {"nickname": nickname, "month": month_name(month)})
        rows.append(
            _row(
                key=f"e{month}-{event_id}",
                kind="event",
                sender=_sender(library, event.sender.id),
                text=text,
                month=month,
                current=current,
            )
        )
    return rows


def _stored_row(
    library: LibraryVersion, index: int, arrived: ArrivedMessage, nickname: str, current: int
) -> MessageRowView:
    message = library.message(arrived.id)
    params = {**arrived.params, "nickname": nickname, "month": month_name(arrived.month)}
    return _row(
        key=f"m{arrived.month}-{index}",
        kind=message.kind,
        sender=_sender(library, message.sender),
        text=render(message.text, params),
        month=arrived.month,
        current=current,
    )


def build_phone(vctx: ViewContext) -> PhonePart | None:
    """The inbox; null with no playthrough."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    core = section(state, GameCore)
    current = core.current_month
    rows = _event_copies(state, library, vctx.nickname, current)
    rows += [
        _stored_row(library, index, arrived, vctx.nickname, current)
        for index, arrived in enumerate(section(state, PhoneSection).messages)
        if arrived.month <= current
    ]
    # Newest month first; a stable sort keeps the copy before the stored messages and
    # the stored messages in stored order within a month.
    rows.sort(key=lambda row: row.month, reverse=True)
    if core.status != "active":
        rows = [row.model_copy(update={"new": False}) for row in rows]
    return PhonePart(
        new_heading=render(
            library.text(PHONE_TEXTS, "inbox.new").text, {"month": month_name(current)}
        ),
        earlier_heading=render(library.text(PHONE_TEXTS, "inbox.earlier").text, {}),
        rows=rows,
    )
