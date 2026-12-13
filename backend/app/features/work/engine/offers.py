"""Hours requests, the employer's offers and extra shifts (FR-47, FR-55, FR-56, Story 6.6).
Pure; hours in `Decimal`, compared exactly.

A job's weekly hours change only through the employer (rule 10). The player asks from the
job view, `ask_hours{direction: more|fewer}`, one request at a time; the employer answers
next month. Every change applies from the month after it is said yes to (FR-49).

- **The employer's month step** (`employer_offers`, slot `income`, order 20, so before the
  selection step) makes the open month M's offers (`WorkOffer`):
  - the answer to last month's request (not cancelled) while a job is held, applying from
    M + 1: more → `min(setting + step, limit)`, a no (`at_limit`) when the setting is at
    the limit of M + 1 already; fewer → `max(setting − step, floor)`, a no (`at_floor`)
    at the floor. 37.5 h is offered 39.5 h, then 40 h, then the no; 5 h is offered 4 h.
    Step and floor are config (`hours_offer_step`, `hours_floor`).
  - the drawn extra shifts: whether the employer offers them in a game year is drawn once
    (`extra_shift_chance`, a share), stored at the year's first month (AD-6). The offer
    can come in a month M where a held job runs next month below the weekly limit of
    M + 1, no extra shifts run in M or later, M < 60 and no extra-shift offer came this
    month (`extra_shift_terms`), and FR-55's flags hold (below). It offers
    `min(extra_shift_hours, limit − setting)` a week for `extra_shift_months` months from
    M + 1, ending no later than month 60. Its month is drawn only among the months where
    it can come (#416 point 2): while the year's offer is due and hasn't come, each such
    month draws among the months left of the year (to month 59 at most), stored at that
    month, and the offer comes when the draw picks this month. A month where it can't
    come draws nothing, so the offer moves on to the next one that can; December (or
    month 59) picks itself whenever it is reached. So a year whose offer can come in its
    last month brings it with the chance `extra_shift_chance`, however the months before
    went. When the offer can't come at the end of the year (the job ends, or reaches the
    limit, or extra shifts run), the year can still lose it, as often as the draws fall on
    those last months (the draws count the year's months, not the candidates, since the
    future isn't known when they are made). The draws are made only when
    the rest holds, and the stored results are the same whenever they are drawn. FR-55's
    required and blocking flags (#416): the library's extra-shift message (the lowest id
    with `answer: extra_shifts`) may name them on its arrival, and the offer comes only
    while they hold over the event flags (`facts.event_flags_set`: the content flags and
    the derived flags set), checked with the rest, before the draws. No content names any
    yet, and without the message nothing is checked. They gate the drawn offer only: an
    event option's `extra_shifts` effect reads its own event's flags.
- **The messages** (proposer kind `message`, orders 31 and 32): each of the month's offers
  is proposed as the library's message with the matching `employer` arrival
  (`hours_more`, `hours_fewer`, `hours_at_limit`, `hours_at_floor`, `extra_shifts`, the
  lowest id), category `offer` (outside the cap, never carried), with its figures
  formatted (AD-13): `hours`, `weekly`, `start`, `months`.
- **`answer_work_offer{offer, answer}`** refuses `wrong_step`, then `offer_not_open` (409)
  unless an offer of that kind arrived this month, is unanswered, hasn't lapsed and is an
  offer (a no is never open). Yes to hours adds `HoursChange(M + 1, weekly)` to the held
  job (running extra shifts stay); yes to extra shifts adds `ExtraShifts(M + 1 … M +
  months)` with `min(offered hours, room)`, the room recomputed now: `invalid_option`
  when extra shifts run in M or later, or when an hours yes this month left no room
  under the limit of M + 1 (rule 10). The answer is stored, a no too (FR-56). An offer
  left unanswered lapses when the month ends: it is open only in its month.
- **`ask_hours`** refuses `wrong_step`, `no_job` (none held), `invalid_option` in month
  59 or 60 (the answer would apply after the last month), then `request_pending` (409)
  while a request of this month waits or an hours offer is open.
- **`end_extra_shifts{}`** refuses `wrong_step`, then `no_extra_shifts` (409) unless extra
  shifts run after M and weren't ended. Running ones end after M; ones that start next
  month are removed.
- **A quit or a replacement** (`jobs._ended`) winds down (`wind_down`): this month's
  request is cancelled (no answer comes), an open offer lapses at once, and extra shifts
  end after M (or are removed when they hadn't started).
- **The effect kind `extra_shifts`** (owner `work`, no params): an event option can give
  extra shifts under the extra-shift offer's conditions, with config's hours and months,
  from next month.

None of these writes a choice record this story: `year` and `explain` name every `option`
record by an item or a teaser text, so a record naming a message would break the ending
and «Hvorfor?» (AD-9 note, `deferred-work.md`).
"""

from collections.abc import Sequence
from decimal import Decimal
from fractions import Fraction
from typing import Any, Literal

from pydantic import BaseModel

from app.features.work.engine.hours import MONTHS_PER_YEAR, format_hours, weekly_limit
from app.features.work.engine.section import (
    ExtraShifts,
    HoursChange,
    HoursDirection,
    HoursRequest,
    Job,
    WorkOffer,
    WorkOfferAnswer,
    WorkOfferKind,
    WorkSection,
)
from app.shared.engine.actions import ActionModel
from app.shared.engine.content_model import (
    ConfigVersion,
    EffectParams,
    EmployerAnswer,
    EmployerArrival,
    LibraryVersion,
    Message,
)
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import extra_shift_chance_key, extra_shift_month_key
from app.shared.engine.facts import event_flags_set
from app.shared.engine.format import format_month
from app.shared.engine.ledger import year_of
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import MessageCandidate
from app.shared.engine.state import LAST_MONTH, GameCore, section, with_section

# The effect kind an event option gives extra shifts with (AD-21).
EXTRA_SHIFTS = "extra_shifts"
HOURS: WorkOfferKind = "hours"
EXTRA: WorkOfferKind = "extra_shifts"
# The figures an employer message's text may use (`ARRIVAL_PLACEHOLDERS["employer"]`).
HOURS_PARAM = "{hours} t"
MONTHS_ONE = "1 måned"
MONTHS_MANY = "{count} måneder"


class AskHoursAction(ActionModel):
    """Ask the employer for more or fewer hours; the answer comes next month."""

    type: Literal["ask_hours"]
    direction: HoursDirection


class AnswerWorkOfferAction(ActionModel):
    """Say yes or no to this month's hours offer or extra-shift offer."""

    type: Literal["answer_work_offer"]
    offer: WorkOfferKind
    answer: WorkOfferAnswer


class EndExtraShiftsAction(ActionModel):
    """End the extra shifts running, from next month."""

    type: Literal["end_extra_shifts"]


class ExtraShiftsParams(EffectParams):
    """`{kind: extra_shifts}` (Story 6.6): config's extra shifts from next month."""

    def exclusive_key(self) -> str | None:
        return EXTRA_SHIFTS


# --- reading the section ----------------------------------------------------------------


def _work(state: BaseModel) -> WorkSection:
    return section(state, WorkSection)


def _month(state: BaseModel) -> int:
    return section(state, GameCore).current_month


def held(work: WorkSection) -> Job | None:
    """The job held, or None (as `jobs.held_job`; `jobs` imports this module)."""
    return next((job for job in work.jobs if job.held), None)


def is_open(offer: WorkOffer, month: int) -> bool:
    """An offer that can be answered in `month`: its month, unanswered, not lapsed, no no."""
    return (
        offer.month == month
        and offer.answer is None
        and not offer.lapsed
        and offer.outcome == "offer"
    )


def open_offer(work: WorkSection, kind: WorkOfferKind, month: int) -> WorkOffer | None:
    """This month's open offer of `kind`, or None."""
    return next((o for o in work.offers if o.kind == kind and is_open(o, month)), None)


def pending_request(work: WorkSection, month: int) -> HoursRequest | None:
    """The request made in `month` that waits for its answer, or None."""
    return next((r for r in work.requests if r.month == month and not r.cancelled), None)


def month_offers(work: WorkSection, month: int) -> list[WorkOffer]:
    """The offers that arrived in `month`."""
    return [offer for offer in work.offers if offer.month == month]


def can_end(work: WorkSection, month: int) -> bool:
    """Extra shifts run after `month` and weren't ended."""
    return any(shifts.end_month > month and not shifts.ended for shifts in work.extra_shifts)


# --- the offers' terms --------------------------------------------------------------------


def hours_answer(
    job: Job, direction: HoursDirection, month: int, config: ConfigVersion
) -> WorkOffer:
    """The employer's answer in `month` to a request for `direction`, applying from the
    month after: the step, stopping at the limit or the floor, or a no at it."""
    applies = month + 1
    setting = job.setting_in(applies)
    figures = config.figures
    step = figures.hours_offer_step.value
    if direction == "more":
        limit = Decimal(weekly_limit(applies, config))
        if setting >= limit:
            return WorkOffer(
                month=month,
                kind=HOURS,
                direction=direction,
                weekly_hours=setting,
                extra_hours=Decimal(0),
                outcome="at_limit",
            )
        weekly = min(setting + step, limit)
    else:
        floor = figures.hours_floor.value
        if setting <= floor:
            return WorkOffer(
                month=month,
                kind=HOURS,
                direction=direction,
                weekly_hours=setting,
                extra_hours=Decimal(0),
                outcome="at_floor",
            )
        weekly = max(setting - step, floor)
    return WorkOffer(
        month=month,
        kind=HOURS,
        direction=direction,
        weekly_hours=weekly,
        extra_hours=abs(weekly - setting),
    )


def extra_shift_terms(
    work: WorkSection, month: int, config: ConfigVersion
) -> tuple[Decimal, int] | None:
    """The hours a week and the months extra shifts offered in `month` would give, or None
    when they can't be offered (FR-47): a held job running next month below the weekly
    limit there, none running in `month` or later, a later income step left, and no
    extra-shift offer this month."""
    if month >= LAST_MONTH:
        return None
    room = extra_room(work, month, config)
    if room is None:
        return None
    if any(offer.kind == EXTRA and offer.month == month for offer in work.offers):
        return None
    figures = config.figures
    hours = min(figures.extra_shift_hours.value, room)
    months = min(figures.extra_shift_months.value, LAST_MONTH - month)
    return hours, months


def extra_room(work: WorkSection, month: int, config: ConfigVersion) -> Decimal | None:
    """The hours a week extra shifts said yes to in `month` can add from next month (rule
    10): the limit of M + 1 less the held job's setting then; None when none can be
    added: no job running next month, no room, or extra shifts running in `month` or
    later."""
    job = held(work)
    nxt = month + 1
    if job is None or not job.runs_in(nxt):
        return None
    if any(shifts.end_month >= month for shifts in work.extra_shifts):
        return None
    room = Decimal(weekly_limit(nxt, config)) - job.setting_in(nxt)
    return room if room > 0 else None


def room_terms(
    work: WorkSection, offer: WorkOffer, month: int, config: ConfigVersion
) -> WorkOffer | None:
    """The extra-shift `offer` as a yes in `month` would give it now: its hours capped by
    the room left under rule 10 (a yes to more hours this month can have used some), and
    the weekly hours with them; None with no room."""
    room = extra_room(work, month, config)
    job = held(work)
    if room is None or job is None:
        return None
    hours = min(offer.extra_hours, room)
    return offer.model_copy(
        update={"extra_hours": hours, "weekly_hours": job.setting_in(month + 1) + hours}
    )


def accepted(work: WorkSection, offer: WorkOffer, month: int, config: ConfigVersion) -> WorkSection:
    """`work` with a yes to `offer` in `month`: the held job's hours from next month, or the
    extra shifts from next month. The view's previews read it too. An hours yes keeps rule
    10 with the extra shifts running from next month (#408 review): they are cut to the
    room the new hours leave, and end after `month` when none is left."""
    start = month + 1
    if offer.kind == EXTRA:
        shifts = ExtraShifts(
            start_month=start,
            end_month=month + (offer.months or 0),
            hours=offer.extra_hours,
            offered_month=month,
        )
        return work.model_copy(update={"extra_shifts": (*work.extra_shifts, shifts)})
    job = held(work)
    if job is None:
        return work
    change = HoursChange(from_month=start, weekly_hours=offer.weekly_hours)
    kept = tuple(other for other in job.hours_changes if other.from_month < start)
    changed = job.model_copy(update={"hours_changes": (*kept, change)})
    jobs = tuple(changed if other is job else other for other in work.jobs)
    return _shifts_in_room(work.model_copy(update={"jobs": jobs}), offer, month, config)


def _shifts_in_room(
    work: WorkSection, offer: WorkOffer, month: int, config: ConfigVersion
) -> WorkSection:
    """`work` after an hours yes in `month`: the extra shifts running from next month cut to
    rule 10's room beside the new weekly hours, or ended after `month` with no room."""
    start = month + 1
    room = Decimal(weekly_limit(start, config)) - offer.weekly_hours
    if not any(item.end_month >= start for item in work.extra_shifts):
        return work
    if room <= 0:
        return ended_shifts(work, month)
    shifts = tuple(
        item.model_copy(update={"hours": room})
        if item.end_month >= start and item.hours > room
        else item
        for item in work.extra_shifts
    )
    return work.model_copy(update={"extra_shifts": shifts})


def ended_shifts(work: WorkSection, month: int) -> WorkSection:
    """`work` with its extra shifts ending after `month`: running ones end then, ones that
    start later are removed."""
    shifts: list[ExtraShifts] = []
    for item in work.extra_shifts:
        if item.start_month > month:
            continue
        if item.end_month > month:
            item = item.model_copy(update={"end_month": month, "ended": True})
        shifts.append(item)
    return work.model_copy(update={"extra_shifts": tuple(shifts)})


def wind_down[S: BaseModel](state: S, month: int) -> S:
    """A quit or a replacement in `month` (FR-47): this month's request is cancelled, an
    open offer lapses at once, and the extra shifts end after `month`."""
    work = _work(state)
    requests = tuple(
        request.model_copy(update={"cancelled": True})
        if request.month == month and not request.cancelled
        else request
        for request in work.requests
    )
    offers = tuple(
        offer.model_copy(update={"lapsed": True}) if is_open(offer, month) else offer
        for offer in work.offers
    )
    work = ended_shifts(work.model_copy(update={"requests": requests, "offers": offers}), month)
    return with_section(state, work)


# --- the month step -----------------------------------------------------------------------


def _year_offered(work: WorkSection, month: int) -> bool:
    """An extra-shift offer came in `month`'s game year already (its month at the latest)."""
    year = year_of(month)
    return any(offer.kind == EXTRA and year_of(offer.month) == year for offer in work.offers)


def _drawn_month[S: BaseModel](state: S, ctx: KernelContext, month: int) -> tuple[S, bool]:
    """Whether the employer's extra-shift offer comes in `month`, a month where it can come
    (#416): the year's chance, drawn once and stored at the year's first month (AD-6); then,
    while the year's offer hasn't come, a draw among the months left of the year (to month
    59 at most), stored at `month`, that picks this month or a later one."""
    first = year_of(month) * MONTHS_PER_YEAR + 1
    chance = Fraction(ctx.config.figures.extra_shift_chance.value)
    state, offered = ctx.draws.draw(
        state,
        first,
        extra_shift_chance_key(),
        chance.denominator,
        value=lambda index: 1 if index < chance.numerator else 0,
    )
    if not offered or _year_offered(_work(state), month):
        return state, False
    last = min(first + MONTHS_PER_YEAR - 1, LAST_MONTH - 1)
    state, picked = ctx.draws.draw(
        state, month, extra_shift_month_key(), last - month + 1, value=lambda index: month + index
    )
    return state, picked == month


def _extra_flags_hold(ctx: KernelContext) -> bool:
    """The extra-shift message's FR-55 flags hold now (#416); True without the message."""
    message = employer_message(ctx.content, "extra_shifts")
    if message is None or not isinstance(message.arrival, EmployerArrival):
        return True
    return message.arrival.flags_hold(event_flags_set(ctx.facts))


def apply_employer_offers[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """Makes `month`'s offers: the answer to last month's request, and the drawn extra
    shifts when they come this month."""
    work = _work(state)
    offers: list[WorkOffer] = []
    request = pending_request(work, month - 1)
    job = held(work)
    if request is not None and job is not None:
        offers.append(hours_answer(job, request.direction, month, ctx.config))
    terms = extra_shift_terms(work, month, ctx.config)
    if terms is not None and job is not None and _extra_flags_hold(ctx):
        state, comes = _drawn_month(state, ctx, month)
        if comes:
            hours, months = terms
            offers.append(
                WorkOffer(
                    month=month,
                    kind=EXTRA,
                    weekly_hours=job.setting_in(month + 1) + hours,
                    extra_hours=hours,
                    months=months,
                )
            )
    if not offers:
        return state
    work = _work(state)
    return with_section(state, work.model_copy(update={"offers": (*work.offers, *offers)}))


# --- the messages -------------------------------------------------------------------------


def employer_answer(offer: WorkOffer) -> EmployerAnswer:
    """Which employer message carries `offer`."""
    if offer.kind == EXTRA:
        return "extra_shifts"
    if offer.outcome == "at_limit":
        return "hours_at_limit"
    if offer.outcome == "at_floor":
        return "hours_at_floor"
    return "hours_more" if offer.direction == "more" else "hours_fewer"


def employer_message(library: LibraryVersion, answer: EmployerAnswer) -> Message | None:
    """The library's message for `answer`, the lowest id; None with none."""
    matches = [
        message
        for message in library.messages.values()
        if isinstance(message.arrival, EmployerArrival) and message.arrival.answer == answer
    ]
    return min(matches, key=lambda message: message.id) if matches else None


def months_text(months: int) -> str:
    """«1 måned», «3 måneder»."""
    return MONTHS_ONE if months == 1 else MONTHS_MANY.format(count=months)


def offer_params(offer: WorkOffer) -> dict[str, str]:
    """The figures an employer message's text uses, formatted (AD-13)."""
    return {
        "hours": HOURS_PARAM.format(hours=format_hours(offer.extra_hours)),
        "weekly": HOURS_PARAM.format(hours=format_hours(offer.weekly_hours)),
        "start": format_month(offer.month + 1),
        "months": months_text(offer.months or 0),
    }


def _propose(
    state: BaseModel, ctx: KernelContext, month: int, kind: WorkOfferKind
) -> Sequence[MessageCandidate]:
    candidates = []
    for offer in month_offers(_work(state), month):
        if offer.kind != kind:
            continue
        message = employer_message(ctx.content, employer_answer(offer))
        if message is None:
            continue
        candidates.append(
            MessageCandidate(
                id=message.id,
                version=message.version,
                category="offer",
                drawn=False,
                params=offer_params(offer),
            )
        )
    return candidates


def propose_hours_answer(
    state: BaseModel, ctx: KernelContext, month: int
) -> Sequence[MessageCandidate]:
    """The message of this month's answer to an hours request."""
    return _propose(state, ctx, month, HOURS)


def propose_extra_shifts(
    state: BaseModel, ctx: KernelContext, month: int
) -> Sequence[MessageCandidate]:
    """The message of this month's extra-shift offer."""
    return _propose(state, ctx, month, EXTRA)


# --- the actions --------------------------------------------------------------------------


def apply_ask_hours[S: BaseModel](state: S, action: AskHoursAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    work = _work(state)
    if held(work) is None:
        raise ActionRefused("no_job")
    month = _month(state)
    if month >= LAST_MONTH - 1:
        raise ActionRefused("invalid_option")
    if pending_request(work, month) is not None or open_offer(work, HOURS, month) is not None:
        raise ActionRefused("request_pending")
    request = HoursRequest(month=month, direction=action.direction)
    return with_section(state, work.model_copy(update={"requests": (*work.requests, request)}))


def apply_answer_work_offer[S: BaseModel](
    state: S, action: AnswerWorkOfferAction, ctx: KernelContext
) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    work = _work(state)
    month = _month(state)
    offer = open_offer(work, action.offer, month)
    if offer is None or (offer.kind == HOURS and held(work) is None):
        raise ActionRefused("offer_not_open")
    taken = offer
    if action.answer == "yes":
        if offer.kind == EXTRA:
            capped = room_terms(work, offer, month, ctx.config)
            if capped is None:
                raise ActionRefused("invalid_option")
            taken = capped
        work = accepted(work, taken, month, ctx.config)
    # The answer is stored on the terms taken, so the card and M-064 show the hours paid.
    answered = taken.model_copy(update={"answer": action.answer})
    offers = tuple(answered if other == offer else other for other in work.offers)
    return with_section(state, work.model_copy(update={"offers": offers}))


def apply_end_extra_shifts[S: BaseModel](
    state: S, action: EndExtraShiftsAction, ctx: KernelContext
) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    work = _work(state)
    month = _month(state)
    if not can_end(work, month):
        raise ActionRefused("no_extra_shifts")
    return with_section(state, ended_shifts(work, month))


# --- the effect handler -------------------------------------------------------------------


def _config(ctx: Any) -> ConfigVersion | None:
    config = getattr(ctx, "config", None)
    return config if isinstance(config, ConfigVersion) else None


def extra_shifts_possible(state: BaseModel, params: ExtraShiftsParams, ctx: Any) -> bool:
    """Extra shifts can be given now under the extra-shift offer's conditions."""
    config = _config(ctx)
    return config is not None and extra_shift_terms(_work(state), _month(state), config) is not None


def apply_extra_shifts[S: BaseModel](
    state: S, params: ExtraShiftsParams, cause: str, ctx: Any
) -> S:
    """Config's extra shifts from next month. The wage they bring is booked under
    `system:wage` with the job's; the event's choice record is the cause link, so `cause`
    is unused."""
    config = _config(ctx)
    month = _month(state)
    work = _work(state)
    terms = extra_shift_terms(work, month, config) if config is not None else None
    if terms is None:
        return state
    hours, months = terms
    shifts = ExtraShifts(
        start_month=month + 1, end_month=month + months, hours=hours, offered_month=month
    )
    update = {"extra_shifts": (*work.extra_shifts, shifts)}
    return with_section(state, work.model_copy(update=update))
