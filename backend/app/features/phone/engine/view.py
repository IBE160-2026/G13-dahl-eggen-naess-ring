"""The `phone` slice's view part `phone` (FR-54, AD-13, Story 5.1): the inbox. Pure.

The part lists every message that has arrived, as rows, and the inbox's two headings,
«Nye i <måned>» and «Tidligere», from the engine's `phone` texts. Two things make a row:

- a stored message (the kernel section `messages`' `arrived`, written by the selection
  step, Story 5.2), its text from the pinned library's `messages/` at the stored version
  (another version is `ContentIdMissing`, as a missing id is), rendered with the
  parameters stored when it arrived plus `{nickname}` and `{month}` (its arrival month),
  the only two resolved now (AD-13);
- the phone's copy of a month's event with a sender (FR-54): every regular event in the
  choice records, and the month's open event. A copy shows only when its pinned library
  has the same id and version and a `sender`, so the gift (`GiftEvent`) and a missing or
  changed event are skipped, as `eligible_events` skips them. Its text is `sender.text`.
  It is never stored, and it doesn't count toward the cap.

Months run newest first. Within a month the stored messages come first, in stored order,
which is FR-55's fill order, then the event copy (Story 5.2), so the toast shows a real
message when there is one. A row is `new` in the
month it arrived: the open month, while the life is active. A life that is no longer
active opens no month, so month 60's rows aren't new once it is completed: no toast or
count comes back on a reload of a finished life. Nothing about reading is here: the
frontend keeps what was opened in its page session (AD-18), and an earlier month has no
unread mark.

A row's key is unique per arrival, even when a message id repeats:
`m<month>-<index in messages.arrived>` for a stored message (the list is append-only, so
the key is stable) and `e<month>-<event id>` for an
event copy. `/mobil/[id]` uses it. The sender's name comes from `lists.yaml`, its initial
is the name's first letter, and its colour key is `emma` for Emma, `friend` for the other
friends, `family`, `job` for the employer and `bank` (DESIGN «Senders»). The part is null
with no playthrough.

Story 5.4: an offer's row carries its open option (`OptionView`, from `options.py`) with
its status now, and the part lists the bank's open options (`options`), so the thread and
the bank show the same name, price and status. Both read the facts and the config.

Story 6.2: an invitation's row is kind `invitation` and carries its activity's id, which
the thread looks up in the plan (`/plan`'s list) to offer «Legg i planen»; the phone never
imports `work`.

Story 8.4: a drawn offer's row (kind `offer`, arrival `drawn_offer`) carries what it offers
(`drawn_offer`, `gift_moped`) and no open option; the thread finds the answer by it
(`belongings`' gift card).

#348: a row also carries the player's age the month it arrived (`age`,
`age_in_months(month) // 12`) and its text (`age_label`, «16 år», from `format_age`), the
same for a stored message and an event copy. The inbox shows it under an earlier row's
month and the thread's month line reads «I mars · 16 år», so March of year 1 and March of
year 3 differ. Never a four-digit year.

`build_messages_row` is the recap's «Nye meldinger» row (`recap.facts`, order 30, Story
5.2): how many messages arrived in the open month. The event copy isn't a message, so it
isn't counted.
"""

from typing import Literal

from pydantic import BaseModel

from app.features.phone.engine.options import OptionView, listed_options, option_view
from app.shared.engine.choices import event_records
from app.shared.engine.content_model import (
    ConfigVersion,
    ContentIdMissing,
    DrawnOfferArrival,
    DrawnOfferKind,
    Event,
    LibraryVersion,
    ListedSender,
    OfferArrival,
)
from app.shared.engine.context import ViewContext
from app.shared.engine.format import MONTH_LABELS, format_age, format_month, render
from app.shared.engine.selection import ArrivedMessage, MessagesSection, open_event
from app.shared.engine.state import GameCore, age_in_months, section
from app.shared.engine.view import FactRow

PHONE_TEXTS = "phone"
RECAP_TEXTS = "recap"
MESSAGES_ROW_ID = "phone.messages"
# Emma has her own colour (DESIGN `sender-emma`); the other friends share one.
EMMA = "emma"

SenderColour = Literal["emma", "friend", "family", "job", "bank"]
RowKind = Literal["info", "offer", "event", "invitation"]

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
    # `info` for an info message, `offer` for an offer message (Story 5.3), `invitation`
    # for an invitation (Story 6.2), `event` for the copy of the month's event.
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
    # The player's age in whole years that month (15-19, #348).
    age: int
    # That age as text, «16 år»: under an earlier row's month and in the thread's line.
    age_label: str
    # It arrived in the open month (FR-54); an earlier month's message is never new.
    new: bool
    # An offer's open option now, with any status (Story 5.4), the same as the bank's
    # row; None for any other row, or an offer whose option has no item.
    option: OptionView | None = None
    # An invitation's activity id (Story 6.2): the thread finds it in the plan's list
    # while `month` is the open month; None for any other row.
    activity: str | None = None
    # A drawn offer's kind (Story 8.4), `gift_moped`: the thread shows the gift card the
    # `belongings` part gives; None for any other row.
    drawn_offer: DrawnOfferKind | None = None


class PhonePart(BaseModel):
    """The inbox (surface 10): its headings and every arrived message, newest month first."""

    # «Nye i mars»: over the open month's messages.
    new_heading: str
    # «Tidligere»: over the earlier months' messages.
    earlier_heading: str
    rows: list[MessageRowView]
    # The bank's «Kan kjøpes eller selges» (Story 5.4): the player's goal's open options
    # that are neither taken nor expired, in table order; a locked one with its age.
    options: list[OptionView] = []


def month_name(month: int) -> str:
    """Game month `month`'s name in running text, «mars»."""
    return format_month(month)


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
    age = age_in_months(month) // 12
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
        age=age,
        age_label=format_age(age),
        new=month == current,
    )


def _event_copies(
    state: BaseModel, library: LibraryVersion, nickname: str, current: int
) -> list[MessageRowView]:
    """The copy of each event with a sender: the chosen ones in record order, then the
    open one. An event the pinned library lacks, or has at another version, is skipped."""
    held = [
        (record.month, record.event_id, record.event_version) for record in event_records(state)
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
    vctx: ViewContext,
    state: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
    index: int,
    arrived: ArrivedMessage,
    current: int,
) -> MessageRowView:
    message = library.message(arrived.id, arrived.version)
    params = {**arrived.params, "nickname": vctx.nickname, "month": month_name(arrived.month)}
    row = _row(
        key=f"m{arrived.month}-{index}",
        kind=message.kind,
        sender=_sender(library, message.sender),
        text=render(message.text, params),
        month=arrived.month,
        current=current,
    )
    if message.kind == "invitation":
        return row.model_copy(update={"activity": message.activity})
    if isinstance(message.arrival, DrawnOfferArrival):
        return row.model_copy(update={"drawn_offer": message.arrival.offer})
    if not isinstance(message.arrival, OfferArrival):
        return row
    item = library.options.get(message.arrival.option)
    if item is None:
        return row
    shown = option_view(state, library, config, vctx.facts, item, current)
    return row.model_copy(update={"option": shown})


def build_phone(vctx: ViewContext) -> PhonePart | None:
    """The inbox; null with no playthrough."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    core = section(state, GameCore)
    current = core.current_month
    rows = [
        _stored_row(vctx, state, library, config, index, arrived, current)
        for index, arrived in enumerate(section(state, MessagesSection).arrived)
        if arrived.month <= current
    ]
    rows += _event_copies(state, library, vctx.nickname, current)
    # Newest month first; a stable sort keeps the stored messages in stored order (fill
    # order) before the event copy within a month.
    rows.sort(key=lambda row: row.month, reverse=True)
    if core.status != "active":
        rows = [row.model_copy(update={"new": False}) for row in rows]
    return PhonePart(
        new_heading=render(
            library.text(PHONE_TEXTS, "inbox.new").text, {"month": month_name(current)}
        ),
        earlier_heading=render(library.text(PHONE_TEXTS, "inbox.earlier").text, {}),
        rows=rows,
        options=listed_options(state, library, config, vctx.facts, current),
    )


def build_messages_row(vctx: ViewContext) -> FactRow | None:
    """«Nye meldinger»: how many messages arrived in the open month; None with no life."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    current = section(state, GameCore).current_month
    count = sum(1 for m in section(state, MessagesSection).arrived if m.month == current)
    label = render(library.text(RECAP_TEXTS, "fact.messages").text, {})
    return FactRow(id=MESSAGES_ROW_ID, label=label, text=str(count))
