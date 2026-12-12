"""What arrives in a month (AD-8): the selection step and the kernel section `selection`. Pure.

The one selection step decides what arrives when a month opens and stores it here. Each
stored item carries where it came from, `source: library` with its id and version (AD-8's
stored-item shape), so V2's generated items are a new variant and nothing stored here
changes shape. Story 2.6 selects the month's event only.

Proposing and checking are separate (AD-8). Proposers, registered by the slices
(`add_selection_proposer`), return candidates and never draw. The step alone decides:
month 1 is never drawn (its only choice is the pengegave, FR-46a), and a quiet month (not
one of config's `active_months`) gets no event. In an active month it keeps the eligible
candidates (`event_eligible`), sorts them by content id and draws one index under its own
draw key, stored in the draw store first (AD-6). With none eligible the month is quiet:
`selection` stores `{month, event: null}` (FR-46b).

The month's event is open while `selection.month` is the current month, an event is
stored, and no choice record exists for it this month; `pending` is `event` then
(AD-13), once the life is past the pengegave.

Story 5.2 adds the month's messages (FR-55), in every month the step runs, quiet or not.
Message proposers (kind `message`) return `MessageCandidate`s: a stored item with its
`category` (`bank`, `invitation`, `info`), whether it is `drawn`, the formatted `params`
its text needs (AD-13), and an optional `group` and `rank`. The step:

- keeps a drawn candidate when its message is in the pinned library at that version with
  a drawn arrival, the age is in its range, its required flags are set, no blocking flag
  is set, and, for a one-off message, it hasn't arrived before (`message_eligible`); a
  triggered candidate needs only its message at that version;
- adds last month's carried bank messages before this month's bank candidates, and drops a
  carried one when a candidate in its `group` has a higher `rank` (a higher threshold);
- fills config's `messages_per_month` in order bank, invitations, info, with at most
  `invitations_per_month` invitations (Story 6.2) and `info_messages_per_month` info
  messages. Triggered candidates of a category come first in
  proposal order; drawn ones are drawn without replacement, one draw key per slot
  (`message_slot_key`), each among the category's remaining eligible ones sorted by id;
- carries the bank messages that didn't fit to next month, except one proposed with
  `carry=False` (#473), and drops the rest.

Story 5.3 adds offers (FR-18, FR-48): category `offer`, triggered by the `phone` slice in
each offer month of the FR-18 table. The step keeps an offer candidate only when its
message's arrival is `offer` and no blocking flag is set; it is never counted toward the
cap, never carried, and stored before the capped messages. The capped fill and its slot
numbers are as before.

Story 6.6 adds the employer's offers: an offer candidate may also have an `employer`
arrival (the answer to an hours request, or the drawn extra shifts), which the `work`
slice proposes for the offers its month step made. It is let through like an FR-18 offer.

What arrives is appended to the kernel section `messages`' `arrived`, which is never
rewritten (the phone's row keys are its indexes), and `carried` is replaced. `phone` can't
write a kernel section, so the arrivals live here and not in its own section (AD-8).

Story 5.5 adds the boomerang follow-ups (FR-46c), proposer kind `follow_up`. After the
messages, the step schedules each new `FollowUpCandidate` (its delay drawn and stored)
in the kernel section `follow_ups` (`follow_ups.py`), then picks the month's event in
`EVENT_ORDER`: a follow-up due by now that fits, else the drawn event. A month a
follow-up took gets no drawn event. The drawn pool never holds a follow-up (FR-46b «never
drawn at random»), nor an opener whose longest delay lands past the last active month.

Story 6.2 adds invitations (FR-55, kind `invitation`, a drawn message that names an
invitation activity). An invitation is eligible only when it hasn't arrived in the same
game year (`ledger.year_of`), so it comes at most once a year, and config's
`invitations_per_month` caps them inside the month's cap, after the bank's and before
info, and the month's count is drawn first from 0 up to that cap (`invitation_count_key`,
review of #389: FR-55 «0-2 a month are drawn»), only in a month with an eligible one. The
`work` slice reads which invitations arrived in the open month: an invitation
activity can be placed only then.

Story 8.4 adds drawn offers (FR-55, FR-29): kind `offer` with arrival `drawn_offer`, which
a proposer proposes as a drawn candidate of category `offer` (`phone`'s drawn proposer).
Like an offer it is outside the cap, never carried, and stored with the offers. It is
eligible while every required flag is set, no blocking flag is, and it hasn't arrived
before (at most once per playthrough). The step then decides whether it comes this month
(`_drawn_offer_arrives`): one draw per game year (`drawn_offer_key`), stored at the year's
first month and made in the year's first month the offer is eligible, among that month and
the year's later ones × 10 000 outcomes, stored as the absolute index.
`slot, outcome = divmod(index, 10 000)`: it comes in the year's month `slot` (0-11) when
`outcome < chance × 10 000`, the chance being the config `Rate` figure the arrival names.
The draw picks `slot` only among the month it is made in and the year's later months
(review of #405), so a player who becomes eligible mid-year and stays eligible gets the
full chance that year; one who stops being eligible before the drawn month (buys a moped)
misses it. A month it isn't eligible in draws nothing.

Story 7.6 adds the card warning (FR-31, FR-46c), proposer kind `card_warning`, first in
`EVENT_ORDER` (the crisis, Story 7.7, goes before it). Its proposer decides the warning is
due, so the step takes the first candidate as it is: no draw, no eligibility and no
repeat rule (FR-46b: the card warning can repeat), in any month, so it makes a quiet month
active (FR-46a). A month an earlier kind takes still schedules the new follow-ups, but
takes none: a due one waits, pushed out. In month 60 every one still waiting is dropped
(`follow_ups.drop_waiting`): the due ones checked in `take_follow_up`'s order get their
reason (`flag_cleared`, `no_fit`) until the first that fits, which then gets `no_month`
with the rest. The drawn event is not drawn.

Story 7.7 adds the crisis (FR-32b, FR-31, FR-46c), proposer kind `crisis`, first in
`EVENT_ORDER`. Its proposer (`credit`'s) proposes the crisis events that fit the crisis
month and are the ones seen longest ago; the step draws one index among them, sorted by id,
under `selection_key("crisis")` (stored first, AD-6), and stores it in the section's own
`crisis` field, never as the month's `event`: the crisis is answered with `credit`'s
`crisis_choice`, not `event_choice`, and its steps make no choice record. A crisis month
gets no other event (no card warning, follow-up or drawn event; the warning's figures are
shown inside the crisis and the warning counts as shown), and it schedules the new
follow-ups and pushes the due ones out as the card warning does. With no candidate the month
goes on in `EVENT_ORDER` as an ordinary month. `crisis_item(state, month)` is the crisis
stored for `month`.
"""

from collections.abc import Callable, Sequence
from decimal import Decimal
from fractions import Fraction
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.shared.engine.choices import event_records
from app.shared.engine.content_model import (
    OFFER_ARRIVALS,
    DrawnArrival,
    DrawnOfferArrival,
    Event,
    Figure,
    Message,
    OfferArrival,
)
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import (
    drawn_offer_key,
    invitation_count_key,
    message_slot_key,
    selection_key,
)
from app.shared.engine.facts import event_flags_set
from app.shared.engine.follow_ups import (
    FollowUpCandidate,
    drop_waiting,
    is_active,
    opener_drawable,
    schedule,
    take_follow_up,
)
from app.shared.engine.ledger import year_of
from app.shared.engine.state import GameCore, age_in_months, section, with_section

# The kinds a proposer may propose; Story 2.6 builds the drawn event, Story 5.2 messages,
# Story 5.5 the boomerang follow-ups, Story 7.6 the card warning, Story 7.7 the crisis.
EVENT = "event"
MESSAGE = "message"
FOLLOW_UP = "follow_up"
CARD_WARNING = "card_warning"
CRISIS = "crisis"
PROPOSER_KINDS: frozenset[str] = frozenset({EVENT, MESSAGE, FOLLOW_UP, CARD_WARNING, CRISIS})
# Which kind takes the month, first that gives one (FR-46c's collision order): the crisis
# (stored in `crisis`), then the card warning, a follow-up or the drawn event (`event`).
EVENT_ORDER: tuple[str, ...] = (CRISIS, CARD_WARNING, FOLLOW_UP, EVENT)


class SelectionError(Exception):
    """A stored selection draw that doesn't index the month's eligible list."""


class StoredItem(BaseModel):
    """A content item a month holds: where it came from, its id and its version (AD-8)."""

    model_config = ConfigDict(frozen=True)

    source: Literal["library"] = "library"
    id: str
    version: int


# A proposer's candidate has the stored item's shape, so the chosen one is stored as is.
Candidate = StoredItem
# `propose(state, ctx, month) -> [Candidate]`; it never draws.
Propose = Callable[[BaseModel, KernelContext, int], Sequence[Candidate]]


MessageCategory = Literal["offer", "bank", "invitation", "info"]
# FR-55's fill order under the cap. An offer (Story 5.3) is outside it: it always arrives.
FILL_ORDER: tuple[MessageCategory, ...] = ("bank", "invitation", "info")
OFFER: MessageCategory = "offer"
INVITATION: MessageCategory = "invitation"
# A drawn offer's year draw (Story 8.4): which of the year's 12 months, and an outcome among
# this many that the chance is measured against.
MONTHS_PER_YEAR = 12
DRAWN_OFFER_OUTCOMES = 10_000


class MessageCandidate(StoredItem):
    """A message a proposer proposes (Story 5.2): the stored item, its category, whether
    it is drawn, the formatted figures its text needs, and an optional `group` and `rank`
    (a carried message is dropped when a candidate of its group has a higher rank). A bank
    message that doesn't fit the cap is carried to the next month unless `carry` is false:
    then it is dropped, and its proposer proposes it again next month if it still holds
    (#473: the savings target's, whose params name a target that may be gone by then)."""

    model_config = ConfigDict(frozen=True)

    category: MessageCategory
    drawn: bool
    params: dict[str, str] = {}
    group: str | None = None
    rank: int = 0
    # Defaulted, so a message carried in an older document keeps arriving as before.
    carry: bool = True


class ArrivedMessage(StoredItem):
    """A message that arrived in `month`, with the formatted figures its text uses,
    captured when it arrived (AD-13)."""

    model_config = ConfigDict(frozen=True)

    month: int = Field(ge=1, le=60)
    params: dict[str, str] = {}


class MessagesSection(BaseModel):
    """The kernel section `messages` (Story 5.2): every message that has arrived, oldest
    first and never rewritten, and the bank messages waiting for a free slot. Every field
    has a default, so an older document loads with an empty section."""

    model_config = ConfigDict(frozen=True)

    arrived: list[ArrivedMessage] = []
    carried: list[MessageCandidate] = []


class SelectionSection(BaseModel):
    """The kernel section `selection`: the month it was made for, its event, and its crisis
    event (Story 7.7; defaulted, so an older document loads with none)."""

    model_config = ConfigDict(frozen=True)

    # 0 until a selection is stored.
    month: int = 0
    event: StoredItem | None = None
    crisis: StoredItem | None = None


def crisis_item(state: BaseModel, month: int) -> StoredItem | None:
    """The crisis event stored for `month` (Story 7.7), or None."""
    selection = section(state, SelectionSection)
    return selection.crisis if selection.month == month else None


def open_event(state: BaseModel) -> StoredItem | None:
    """The month's event while it waits for a choice, else None."""
    core = section(state, GameCore)
    selection = section(state, SelectionSection)
    stored = selection.event
    if stored is None or selection.month != core.current_month:
        return None
    # An open option taken (Story 5.4) is never the month's real choice.
    chosen = any(
        record.month == core.current_month and record.event_id == stored.id
        for record in event_records(state)
    )
    return None if chosen else stored


def seen_events(state: BaseModel) -> frozenset[str]:
    """The events chosen earlier in this playthrough, from the choice records."""
    return frozenset(record.event_id for record in event_records(state))


def event_eligible(event: Event, month: int, flags: frozenset[str], seen: frozenset[str]) -> bool:
    """FR-46b: the age in range, every required flag set, no blocking flag set, not seen."""
    age = age_in_months(month)
    return (
        event.age.from_months <= age <= event.age.to_months
        and all(flag in flags for flag in event.requires_flags)
        and not any(flag in flags for flag in event.blocks_flags)
        and event.id not in seen
    )


def eligible_events(
    state: BaseModel, ctx: KernelContext, month: int, candidates: Sequence[Candidate]
) -> list[Candidate]:
    """The candidates that may arrive in `month`, one per id, sorted by content id. Only
    a regular event of the pinned library at the proposed version is a candidate. A
    follow-up never is (it is scheduled, Story 5.5), nor an opener whose longest delay
    from `month` lands past the last active month."""
    # Content flags through the `content_flags` fact `life` provides, derived flags
    # through their boolean facts (AD-16); the kernel never reads `life` itself.
    flags = event_flags_set(ctx.facts)
    seen = seen_events(state)
    kept: dict[str, Candidate] = {}
    for candidate in candidates:
        event = ctx.content.events.get(candidate.id)
        if not isinstance(event, Event) or event.version != candidate.version:
            continue
        if event.is_follow_up or not opener_drawable(event, month, ctx.config.figures):
            continue
        if event_eligible(event, month, flags, seen):
            kept[candidate.id] = candidate
    return [kept[key] for key in sorted(kept)]


def is_active_month(month: int, ctx: KernelContext) -> bool:
    """Whether game month `month` is one of config's active months; month 1 never is drawn."""
    return is_active(ctx.config.figures, month)


def message_eligible(
    message: Message,
    month: int,
    flags: frozenset[str],
    arrived: frozenset[str],
    arrived_this_year: frozenset[str] = frozenset(),
) -> bool:
    """FR-55: a drawn message's age in range, every required flag set, no blocking flag
    set, a one-off message not arrived before, and an invitation (Story 6.2) not arrived
    in `month`'s game year (`arrived_this_year`). An offer (Story 5.3) only when no
    blocking flag is set. A drawn offer (Story 8.4) when every required flag is set, no
    blocking flag is, and it hasn't arrived before; whether it comes this month is the
    year's draw (`_drawn_offer_arrives`). A bank message is always eligible: its proposer
    decided it is due."""
    arrival = message.arrival
    if message.kind == INVITATION and message.id in arrived_this_year:
        return False
    if isinstance(arrival, OfferArrival):
        return not any(flag in flags for flag in arrival.blocks_flags)
    if isinstance(arrival, DrawnOfferArrival):
        return (
            all(flag in flags for flag in arrival.requires_flags)
            and not any(flag in flags for flag in arrival.blocks_flags)
            and message.id not in arrived
        )
    if not isinstance(arrival, DrawnArrival):
        return True
    age = age_in_months(month)
    return (
        arrival.age.from_months <= age <= arrival.age.to_months
        and all(flag in flags for flag in arrival.requires_flags)
        and not any(flag in flags for flag in arrival.blocks_flags)
        and not (arrival.once and message.id in arrived)
    )


def eligible_messages(
    state: BaseModel, ctx: KernelContext, month: int, candidates: Sequence[MessageCandidate]
) -> list[MessageCandidate]:
    """The candidates that may arrive in `month`, the first of each id, in proposal order.
    Only a message of the pinned library at the proposed version is a candidate, a drawn
    candidate only with a drawn arrival, and an offer candidate only with an offer arrival
    or, since Story 6.6, an employer arrival (and the other way round); a drawn offer
    (Story 8.4) is both."""
    flags = event_flags_set(ctx.facts)
    stored = section(state, MessagesSection).arrived
    arrived = frozenset(message.id for message in stored)
    year = year_of(month)
    this_year = frozenset(message.id for message in stored if year_of(message.month) == year)
    kept: dict[str, MessageCandidate] = {}
    for candidate in candidates:
        message = ctx.content.messages.get(candidate.id)
        if message is None or message.version != candidate.version or candidate.id in kept:
            continue
        drawn = isinstance(message.arrival, DrawnArrival | DrawnOfferArrival)
        if candidate.drawn != drawn:
            continue
        if (candidate.category == OFFER) != isinstance(message.arrival, OFFER_ARRIVALS):
            continue
        if message_eligible(message, month, flags, arrived, this_year):
            kept[candidate.id] = candidate
    return list(kept.values())


def _bank_with_carried(
    carried: Sequence[MessageCandidate], fresh: Sequence[MessageCandidate]
) -> list[MessageCandidate]:
    """Last month's carried bank messages, then this month's, one per id. A carried one
    is dropped when a candidate in its group has a higher rank."""
    pool = [*carried, *fresh]
    kept: list[MessageCandidate] = []
    for candidate in carried:
        outranked = candidate.group is not None and any(
            other.group == candidate.group and other.rank > candidate.rank for other in pool
        )
        if not outranked:
            kept.append(candidate)
    ids = {candidate.id for candidate in kept}
    kept += [candidate for candidate in fresh if candidate.id not in ids]
    return kept


def _draw_slot[S: BaseModel](
    state: S, ctx: KernelContext, month: int, slot: int, pool: list[MessageCandidate]
) -> tuple[S, MessageCandidate]:
    """One drawn message for `slot` among `pool` (sorted by id), stored in the draw store."""
    ordered = sorted(pool, key=lambda candidate: candidate.id)
    state, index = ctx.draws.draw(state, month, message_slot_key(slot), len(ordered))
    if not 0 <= index < len(ordered):
        raise SelectionError(
            f"month {month}'s stored message draw {index} for slot {slot} is outside "
            f"0..{len(ordered) - 1}"
        )
    return state, ordered[index]


def _invitation_count[S: BaseModel](state: S, ctx: KernelContext, month: int) -> tuple[S, int]:
    """How many invitations `month` may get: drawn from 0 to `invitations_per_month`
    (FR-55 «0-2 a month are drawn»), stored like every draw (AD-6), so they spread over
    the year instead of filling the cap until the year's pool runs out (review of #389)."""
    most = ctx.config.figures.invitations_per_month.value
    state, count = ctx.draws.draw(state, month, invitation_count_key(), most + 1)
    if not 0 <= count <= most:
        raise SelectionError(
            f"month {month}'s stored invitation count {count} is outside 0..{most}"
        )
    return state, count


def _chance(ctx: KernelContext, arrival: DrawnOfferArrival) -> Fraction:
    """The drawn offer's chance per year, from the config figure it names."""
    figure = getattr(ctx.config.figures, arrival.chance, None)
    if not isinstance(figure, Figure) or not isinstance(figure.value, Decimal):
        raise SelectionError(f"a drawn offer's chance {arrival.chance!r} isn't a rate figure")
    return Fraction(figure.value)


def _drawn_offer_arrives[S: BaseModel](
    state: S, ctx: KernelContext, month: int, message: Message
) -> tuple[S, bool]:
    """Whether an eligible drawn offer comes in `month` (Story 8.4): the year's one draw,
    stored at the game year's first month, picks a month of the year and an outcome; it
    comes when the month is `month` and the outcome is below the chance.

    The draw is made in the year's first month the offer is eligible, and picks the month
    only among that month and the year's later ones (review of #405), so a player who
    becomes eligible mid-year (the licence bought in month 13, after its selection) still
    gets the full chance that year. It stores the absolute index (place in the year × 10 000
    + outcome), so later months read it back the same way."""
    assert isinstance(message.arrival, DrawnOfferArrival)
    first = year_of(month) * MONTHS_PER_YEAR + 1
    outcomes = MONTHS_PER_YEAR * DRAWN_OFFER_OUTCOMES
    offset = (month - first) * DRAWN_OFFER_OUTCOMES
    state, index = ctx.draws.draw(
        state,
        first,
        drawn_offer_key(message.id),
        outcomes - offset,
        value=lambda drawn: drawn + offset,
    )
    if not 0 <= index < outcomes:
        raise SelectionError(
            f"the stored draw {index} for {message.id} in the year from month {first} is "
            f"outside 0..{outcomes - 1}"
        )
    slot, outcome = divmod(index, DRAWN_OFFER_OUTCOMES)
    chance = _chance(ctx, message.arrival)
    return state, slot == month - first and outcome < chance * DRAWN_OFFER_OUTCOMES


def select_messages[S: BaseModel](
    state: S, ctx: KernelContext, month: int, proposers: Sequence[Propose]
) -> S:
    """The message half of the selection step for `month` (FR-55, Stories 5.2 and 5.3):
    the offers, never capped or carried, then the capped fill. A drawn offer (Story 8.4) is
    one of the offers only in the month its year's draw names."""
    stored = section(state, MessagesSection)
    proposed = [
        candidate
        for propose in proposers
        for candidate in propose(state, ctx, month)
        if isinstance(candidate, MessageCandidate)
    ]
    eligible = eligible_messages(state, ctx, month, proposed)
    offers: list[MessageCandidate] = []
    for candidate in eligible:
        if candidate.category != OFFER:
            continue
        if candidate.drawn:
            message = ctx.content.messages[candidate.id]
            state, arrives = _drawn_offer_arrives(state, ctx, month, message)
            if not arrives:
                continue
        offers.append(candidate)
    by_category = {
        category: [c for c in eligible if c.category == category] for category in FILL_ORDER
    }
    # A carried message keeps its params; it still needs its message at that version.
    still_there = eligible_messages(state, ctx, month, stored.carried)
    by_category["bank"] = _bank_with_carried(still_there, by_category["bank"])
    figures = ctx.config.figures
    cap = figures.messages_per_month.value
    chosen: list[MessageCandidate] = []
    carried: list[MessageCandidate] = []
    for category in FILL_ORDER:
        room = cap - len(chosen)
        if category == "info":
            room = min(room, figures.info_messages_per_month.value)
        elif category == INVITATION:
            room = min(room, figures.invitations_per_month.value)
            if room > 0 and any(c.drawn for c in by_category[category]):
                state, count = _invitation_count(state, ctx, month)
                room = min(room, count)
        triggered = [c for c in by_category[category] if not c.drawn]
        drawn = [c for c in by_category[category] if c.drawn]
        taken = triggered[: max(room, 0)]
        chosen += taken
        room -= len(taken)
        while room > 0 and drawn:
            state, picked = _draw_slot(state, ctx, month, len(chosen), drawn)
            drawn.remove(picked)
            chosen.append(picked)
            room -= 1
        if category == "bank":
            carried = [c for c in [*triggered[len(taken) :], *drawn] if c.carry]
    arrived = [
        ArrivedMessage(id=c.id, version=c.version, month=month, params=c.params)
        for c in [*offers, *chosen]
    ]
    section_after = MessagesSection(arrived=[*stored.arrived, *arrived], carried=carried)
    return with_section(state, section_after)


def _drawn_event[S: BaseModel](
    state: S, ctx: KernelContext, month: int, proposers: Sequence[Propose]
) -> tuple[S, StoredItem | None]:
    """The month's drawn event among the eligible candidates, or None (FR-46b)."""
    if not is_active_month(month, ctx):
        return state, None
    candidates = [c for propose in proposers for c in propose(state, ctx, month)]
    eligible = eligible_events(state, ctx, month, candidates)
    if not eligible:
        return state, None
    state, index = ctx.draws.draw(state, month, selection_key(EVENT), len(eligible))
    if not 0 <= index < len(eligible):
        raise SelectionError(
            f"month {month}'s stored event draw {index} is outside 0..{len(eligible) - 1}"
        )
    return state, eligible[index]


def _schedule_follow_ups[S: BaseModel](
    state: S, ctx: KernelContext, month: int, proposers: Sequence[Propose]
) -> S:
    """The state with the new follow-ups scheduled (FR-46c). A `follow_up` proposer that
    gives anything but a `FollowUpCandidate` is a bug, so it raises: a follow-up is never
    lost without a word (#378)."""
    candidates: list[FollowUpCandidate] = []
    for propose in proposers:
        for candidate in propose(state, ctx, month):
            if not isinstance(candidate, FollowUpCandidate):
                kind = type(candidate).__name__
                raise SelectionError(f"a follow_up proposer gave a {kind}, not a follow-up")
            candidates.append(candidate)
    return schedule(state, ctx, candidates)


def _follow_up_event[S: BaseModel](
    state: S, ctx: KernelContext, month: int, proposers: Sequence[Propose]
) -> tuple[S, StoredItem | None]:
    """The new follow-ups scheduled, then the one that takes `month`, or None (FR-46c)."""
    state = _schedule_follow_ups(state, ctx, month, proposers)
    state, taken = take_follow_up(state, ctx, month)
    if taken is None:
        return state, None
    return state, StoredItem(id=taken.id, version=taken.version)


def _triggered_event(
    state: BaseModel, ctx: KernelContext, month: int, proposers: Sequence[Propose]
) -> StoredItem | None:
    """The first candidate a triggered kind's proposers give for `month`, as it is (Story
    7.6: the card warning); its proposer decided it is due, so nothing is drawn."""
    for propose in proposers:
        for candidate in propose(state, ctx, month):
            return StoredItem(id=candidate.id, version=candidate.version)
    return None


def _follow_ups_pushed[S: BaseModel](
    state: S, ctx: KernelContext, month: int, proposers: Sequence[Propose]
) -> S:
    """A month an earlier kind took: the new follow-ups scheduled, none taken, and in
    month 60 the waiting ones dropped, with `take_follow_up`'s reasons (FR-46c «pushed
    out»)."""
    state = _schedule_follow_ups(state, ctx, month, proposers)
    return drop_waiting(state, ctx, month)


def select_month[S: BaseModel](
    state: S,
    ctx: KernelContext,
    month: int,
    proposers: Sequence[Propose],
    message_proposers: Sequence[Propose] = (),
    follow_up_proposers: Sequence[Propose] = (),
    card_warning_proposers: Sequence[Propose] = (),
    crisis_proposers: Sequence[Propose] = (),
) -> S:
    """The selection step for the month just opened: its messages (Story 5.2), then in
    `EVENT_ORDER` its crisis (Story 7.7), or its event: the card warning (Story 7.6), a
    follow-up (Story 5.5) or the drawn one, or none (AD-8)."""
    state = select_messages(state, ctx, month, message_proposers)
    event: StoredItem | None = None
    crisis: StoredItem | None = None
    for kind in EVENT_ORDER:
        if kind == CRISIS:
            state, crisis = _crisis_event(state, ctx, month, crisis_proposers)
            if crisis is not None:
                state = _follow_ups_pushed(state, ctx, month, follow_up_proposers)
                break
        elif kind == CARD_WARNING:
            event = _triggered_event(state, ctx, month, card_warning_proposers)
            if event is not None:
                state = _follow_ups_pushed(state, ctx, month, follow_up_proposers)
        elif kind == FOLLOW_UP:
            state, event = _follow_up_event(state, ctx, month, follow_up_proposers)
        elif kind == EVENT:
            state, event = _drawn_event(state, ctx, month, proposers)
        else:
            raise SelectionError(f"the selection step has no event step for kind {kind!r}")
        if event is not None:
            break
    return with_section(state, SelectionSection(month=month, event=event, crisis=crisis))


def _crisis_event[S: BaseModel](
    state: S, ctx: KernelContext, month: int, proposers: Sequence[Propose]
) -> tuple[S, StoredItem | None]:
    """The month's crisis event (Story 7.7): one drawn among the proposers' candidates,
    one per id and sorted by id, stored in the draw store first; None with none."""
    kept: dict[str, Candidate] = {}
    for propose in proposers:
        for candidate in propose(state, ctx, month):
            kept.setdefault(candidate.id, candidate)
    if not kept:
        return state, None
    candidates = [kept[key] for key in sorted(kept)]
    state, index = ctx.draws.draw(state, month, selection_key(CRISIS), len(candidates))
    if not 0 <= index < len(candidates):
        raise SelectionError(
            f"month {month}'s stored crisis draw {index} is outside 0..{len(candidates) - 1}"
        )
    chosen = candidates[index]
    return state, StoredItem(id=chosen.id, version=chosen.version)
