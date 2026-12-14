"""The month plan's view (AD-13, UX-DR14, UX-DR40, surface 15, Story 6.1). Pure.

`plan` is `/plan`, null with no playthrough: the open month's free evenings («Kveldene i
april», «3 frie kvelder · 1 planlagt»), one row per evening («Kveld 1», the activity's name
and «−129 kr · Sosialt +4 · Stress −1» or «Gratis · Stress −5», or «Tom»), the line for
what school and work take («Skole tar resten av uka»; none in a month with neither), the
basic activities the player can place now with their cost and effect, whether each is
placed and why it is locked (the turn lock, then «Alle de frie kveldene er fylt opp. Fjern
en aktivitet først.», then «Mangler 249 kr»: the same paying check as the action), the
plan's total («Aktivitetene koster», the activities' cost only, FR-52), «Samme kvelder som
i <måned>» while free evenings are left and some of last month's activities aren't placed,
what the last repeat couldn't place and why, and the free evenings left (the Plan tab's
dot while above 0, UX-DR40). `locked_reason` is the turn lock every control shares: a life
that is over, or the setup steps.

The `recap.facts` row `work.plan` is «Planlagt» (`recap` `fact.planned`) with «1 av 4 frie
kvelder». Every figure is formatted here (AD-13).

Story 6.2 reads the after-the-plan copy (`ViewContext.after_plan`, the `planned_activities`
step run on a copy by `view()`): an evening the copy drops carries its warning («Blir ikke
noe av: mangler 78 kr.»), and «Aktivitetene koster» is what the copy pays (its `applied`
costs, the step's evening-order payment). An invitation activity is listed only in the
month its invitation arrived, with «Invitasjon fra Emma». `dropped` holds the «Ble ikke noe
av» notes of the month before the open one (or of month 60 on a completed life), which Hjem
and the ending screen show. The `hub_summary` row `work.evenings` is «Kveldene i <måned>»
with what last month's applied activities cost and each one in the meta line.

Story 6.7 adds one-off shifts (FR-47): `shifts` lists this month's (the Jobb filter), each
with its name, «6,5 t · +906 kr lønn i januar» (its hours and its pay with the month it is
paid in), whether it is placed and why it is locked (the turn lock, then no free evening,
then «For mange timer: du kan jobbe høyst 52 t i oktober.», the same cap check as the
action). A shift's evening has `shift` set, its name and the same meta. The summary, `free`
and the recap count the shifts' evenings as planned; «Aktivitetene koster» counts the
activities only (FR-52).
"""

from decimal import Decimal

from pydantic import BaseModel

from app.features.work.engine.hours import format_hours, monthly_cap, weekly_paid_hours
from app.features.work.engine.income import wage_in
from app.features.work.engine.jobs import work_section
from app.features.work.engine.plan import (
    activity_price,
    eligible_activities,
    free_slots,
    invitations_in,
    missing_for,
    month_evenings,
    placed_in,
    plan_for,
    shifts_in,
    to_repeat,
)
from app.features.work.engine.section import (
    AppliedActivity,
    DroppedActivity,
    MonthPlan,
    NotPlaced,
    PlannedActivity,
    PlannedShift,
    ShiftOffer,
)
from app.features.work.engine.shifts import fits, offered_in, shift_pay
from app.shared.engine.content_model import (
    Activity,
    ConfigVersion,
    LibraryVersion,
    Message,
)
from app.shared.engine.context import ViewContext
from app.shared.engine.format import (
    format_kroner,
    format_month,
    format_points,
    format_signed_kroner,
    render,
)
from app.shared.engine.ledger import CardUse, card_use
from app.shared.engine.state import LAST_MONTH, GameCore, section
from app.shared.engine.view import FactRow, MonthSummaryRow
from app.shared.engine.wellbeing import school_hours

RECAP_TEXTS = "recap"
# The plan's own words beside the engine's figures (UX-DR14, mockup V.plan).
TITLE_TEXT = "Kveldene i {month}"
ONE_EVENING = "1 fri kveld"
MANY_EVENINGS = "{count} frie kvelder"
SUMMARY_TEXT = "{evenings} · {placed} planlagt"
EVENING_LABEL = "Kveld {slot}"
EMPTY_TEXT = "Tom"
FREE_TEXT = "Gratis"
SOCIAL_TEXT = "Sosialt {points}"
STRESS_TEXT = "Stress {points}"
META_SEPARATOR = " · "
SCHOOL_LINE = "Skole tar resten av uka"
SCHOOL_AND_WORK_LINE = "Skole og jobb tar resten av uka"
WORK_LINE = "Jobb tar resten av uka"
TOTAL_LABEL = "Aktivitetene koster"
REPEAT_TEXT = "Samme kvelder som i {month}"
FULL_TEXT = "Alle de frie kveldene er fylt opp. Fjern en aktivitet først."
MISSING_TEXT = "Mangler {amount}"
NOT_PLACED_TEXTS = {
    "no_evening": "Ingen fri kveld igjen.",
    "not_available": "Kan ikke planlegges nå.",
}
MISSING_NOTE = "Mangler {amount}."
RECAP_VALUE = "{placed} av {evenings}"
# Why the plan can't be changed now (the turn lock).
LOCKED_ENDED = "Spillet er avsluttet, så du kan ikke planlegge kveldene."
LOCKED_SETUP = "Du kan planlegge kveldene når oppstarten er ferdig."
PLAN_ROW_ID = "work.plan"
# Story 6.2: what continue will do and did with the plan.
INVITATION_TEXT = "Invitasjon fra {sender}"
WARNING_TEXTS = {
    "missing": "Blir ikke noe av: mangler {amount}.",
    "not_available": "Blir ikke noe av: kan ikke gjøres nå.",
}
DROPPED_LABEL = "Ble ikke noe av"
DROPPED_TEXTS = {
    "missing": "{name} ble ikke noe av. Du manglet {amount} da {month} var over.",
    "not_available": "{name} ble ikke noe av. Den kunne ikke gjøres da {month} var over.",
}
# Story 6.7: one-off shifts.
WORK_TEXTS = "work"
SHIFT_META = "{hours} · {pay} lønn i {month}"
SHIFT_HOURS = "{hours} t"
TOO_MANY_HOURS = "For mange timer: du kan jobbe høyst {cap} t i {month}."
EVENINGS_ROW_ID = "work.evenings"
EVENINGS_META = "{name} {cost}"
FREE_META = "gratis"


class PlanEveningView(BaseModel):
    """One free evening (UX-DR14)."""

    # 1-based, the `slot` of the plan actions.
    slot: int
    # «Kveld 1».
    label: str
    # The activity's id; null when the evening is empty.
    activity: str | None
    # The activity's name, or «Tom».
    title: str
    # «−129 kr · Sosialt +4 · Stress −1»; null when empty.
    meta: str | None
    # Why continue will drop the evening's activity as things stand (Story 6.2, the
    # after-the-plan copy): «Blir ikke noe av: mangler 78 kr.»; else null.
    warning: str | None = None
    # Story 6.7: the one-off shift's id when the evening holds one (`activity` is null
    # then, the title is the shift's name and the meta «4 t · +546 kr lønn i november»).
    shift: str | None = None


class PlanShiftView(BaseModel):
    """One of this month's one-off shifts in the Jobb filter (FR-47, Story 6.7)."""

    id: str
    # The shift's name, «Varetelling».
    title: str
    # «6,5 t · +906 kr lønn i januar»: its hours and its pay with the month it is paid in.
    meta: str
    # Its pay in whole kroner, raw, for comparisons only.
    pay: int
    # Placed this month (the list shows a check).
    placed: bool
    # Why it can't be placed: the turn lock, then no free evening, then «For mange timer:
    # du kan jobbe høyst 52 t i oktober.»; null when it can be placed (or is placed).
    locked_reason: str | None


class PlanActivityView(BaseModel):
    """A basic activity the player can place this month (FR-53)."""

    id: str
    # The `lists.yaml` kind, for grouping.
    kind: str
    title: str
    description: str
    # «−129 kr · Sosialt +4 · Stress −1» or «Gratis · Stress −5».
    meta: str
    # Raw kroner, for comparisons only.
    cost: int
    # Placed this month (the add list shows a check).
    placed: bool
    # Why it can't be placed: the turn lock, then no free evening, then «Mangler 249 kr»;
    # null when it can be placed (or is placed).
    locked_reason: str | None
    # «Invitasjon fra Emma» for an invitation activity (Story 6.2); null for a basic one.
    invitation: str | None = None


class NotPlacedView(BaseModel):
    """One of last month's activities the last repeat couldn't place, and why."""

    activity: str
    title: str
    # «Ingen fri kveld igjen.», «Kan ikke planlegges nå.» or «Mangler 249 kr.».
    text: str


class DroppedView(BaseModel):
    """A «Ble ikke noe av» note (UX-DR15, Story 6.2): a planned activity the month's end
    dropped."""

    activity: str
    # The activity's name, «Kino».
    title: str
    # «Ble ikke noe av».
    label: str
    # «Kino ble ikke noe av. Du manglet 78 kr da mars var over.»
    text: str


class PlanPart(BaseModel):
    """The month plan (surface 15)."""

    # «Kveldene i april».
    title: str
    # «3 frie kvelder · 1 planlagt».
    summary: str
    evenings: list[PlanEveningView]
    # The free evenings left; the Plan tab has a dot while above 0 (UX-DR40).
    free: int
    # «Skole tar resten av uka», «Skole og jobb …», «Jobb …»; null with neither.
    locked_line: str | None
    activities: list[PlanActivityView]
    # «Aktivitetene koster» and the placed activities' cost, raw and «129 kr».
    total_label: str
    total: int
    total_text: str
    # «Samme kvelder som i mars» while free evenings are left and some of last month's
    # activities aren't placed now; else null.
    repeat_text: str | None
    not_placed: list[NotPlacedView]
    # The turn lock every control shares; null when the plan can be changed.
    locked_reason: str | None
    # The «Ble ikke noe av» notes of last month (month 60's on a completed life), in
    # evening order (Story 6.2).
    dropped: list[DroppedView] = []
    # Story 6.7: this month's one-off shifts, in id order; empty with none.
    shifts: list[PlanShiftView] = []


def _month(month: int, open_month: int, config: ConfigVersion) -> str:
    return format_month(month, open_month=open_month, start_year=config.figures.start_year.value)


def evenings_text(count: int) -> str:
    """«1 fri kveld», «3 frie kvelder»."""
    return ONE_EVENING if count == 1 else MANY_EVENINGS.format(count=count)


def effect_meta(cost: int, stress: int, social: int) -> str:
    """«−129 kr · Sosialt +4 · Stress −1»; «Gratis» for a free one, a part of 0 left out."""
    parts = [FREE_TEXT if cost == 0 else format_kroner(-cost)]
    if social:
        parts.append(SOCIAL_TEXT.format(points=format_points(social)))
    if stress:
        parts.append(STRESS_TEXT.format(points=format_points(stress)))
    return META_SEPARATOR.join(parts)


def _turn_lock(state: BaseModel, vctx: ViewContext) -> str | None:
    if section(state, GameCore).status != "active":
        return LOCKED_ENDED
    if not vctx.facts["gift_done"]:
        return LOCKED_SETUP
    return None


def _locked_line(state: BaseModel, month: int) -> str | None:
    record = wage_in(state, month)
    works = record is not None and weekly_paid_hours(record.paid_twelfths) > 0
    if school_hours(month) > 0:
        return SCHOOL_AND_WORK_LINE if works else SCHOOL_LINE
    return WORK_LINE if works else None


def _warning(item: DroppedActivity | None) -> str | None:
    if item is None:
        return None
    return WARNING_TEXTS[item.reason].format(amount=format_kroner(item.missing))


def _evening(
    slot: int,
    planned: PlannedActivity | None,
    library: LibraryVersion,
    drop: DroppedActivity | None,
) -> PlanEveningView:
    label = EVENING_LABEL.format(slot=slot)
    if planned is None:
        return PlanEveningView(slot=slot, label=label, activity=None, title=EMPTY_TEXT, meta=None)
    activity = library.activity(planned.activity, planned.version)
    return PlanEveningView(
        slot=slot,
        label=label,
        activity=activity.id,
        title=activity.name,
        meta=effect_meta(planned.cost, activity.stress, activity.social),
        warning=_warning(drop),
    )


def shift_name(library: LibraryVersion, shift: str) -> str:
    """A one-off shift's name, its `work` text `shift.<id>` (Story 6.7)."""
    return render(library.text(WORK_TEXTS, f"shift.{shift}").text, {})


def shift_meta(hours: Decimal, pay: int, month: int, open_month: int, config: ConfigVersion) -> str:
    """«6,5 t · +906 kr lønn i januar»: a shift worked in `month` is paid the month after."""
    return SHIFT_META.format(
        hours=SHIFT_HOURS.format(hours=format_hours(hours)),
        pay=format_signed_kroner(pay),
        month=_month(month + 1, open_month, config),
    )


def _shift_evening(
    slot: int, planned: PlannedShift, month: int, library: LibraryVersion, config: ConfigVersion
) -> PlanEveningView:
    return PlanEveningView(
        slot=slot,
        label=EVENING_LABEL.format(slot=slot),
        activity=None,
        title=shift_name(library, planned.shift),
        meta=shift_meta(planned.hours, planned.pay, month, month, config),
        shift=planned.shift,
    )


def _shift_lock(
    offer: ShiftOffer,
    state: BaseModel,
    month: int,
    placed: bool,
    free: int | None,
    config: ConfigVersion,
    turn: str | None,
) -> str | None:
    """Why a one-off shift can't be placed: the turn lock, then no free evening (only when
    `free` is given), then the monthly cap; null when it can be placed. A placed shift keeps
    the turn lock only (its × in the plan is locked by it too)."""
    if turn is not None or placed:
        return turn
    if free == 0:
        return FULL_TEXT
    if not fits(work_section(state), month, offer.hours, config):
        return TOO_MANY_HOURS.format(
            cap=monthly_cap(month, config), month=_month(month, month, config)
        )
    return None


def shift_locks(
    state: BaseModel, vctx: ViewContext, config: ConfigVersion
) -> dict[str, str | None]:
    """Each of this month's one-off shifts' lock in the plan, by shift id, for the job view
    (F6, #529): the turn lock or the monthly cap, the same words as the plan's Jobb filter.
    No free evening is left out: the plan is where the player removes an activity to make
    room, so «Til planen» stays open then."""
    month = section(state, GameCore).current_month
    work = work_section(state)
    placed = {p.shift for p in shifts_in(work, month)}
    turn = _turn_lock(state, vctx)
    return {
        offer.shift: _shift_lock(offer, state, month, offer.shift in placed, None, config, turn)
        for offer in offered_in(work, month)
    }


def _shift(
    offer: ShiftOffer,
    state: BaseModel,
    month: int,
    shifts: tuple[PlannedShift, ...],
    free: int,
    library: LibraryVersion,
    config: ConfigVersion,
    turn: str | None,
) -> PlanShiftView:
    placed = next((p for p in shifts if p.shift == offer.shift), None)
    pay = placed.pay if placed is not None else shift_pay(offer.hours, month, config)
    locked = _shift_lock(offer, state, month, placed is not None, free, config, turn)
    return PlanShiftView(
        id=offer.shift,
        title=shift_name(library, offer.shift),
        meta=shift_meta(offer.hours, pay, month, month, config),
        pay=pay,
        placed=placed is not None,
        locked_reason=locked,
    )


def _sender_name(message: Message, library: LibraryVersion) -> str:
    for sender in library.lists.senders:
        if sender.id == message.sender:
            return sender.name
    return message.sender


def _activity_name(library: LibraryVersion, id: str, version: int) -> str:
    activity = library.activities.get(id)
    return activity.name if activity is not None and activity.version == version else id


def _dropped(
    item: DroppedActivity,
    month: int,
    open_month: int,
    library: LibraryVersion,
    config: ConfigVersion,
) -> DroppedView:
    name = _activity_name(library, item.activity, item.version)
    text = DROPPED_TEXTS[item.reason].format(
        name=name, amount=format_kroner(item.missing), month=_month(month, open_month, config)
    )
    return DroppedView(activity=item.activity, title=name, label=DROPPED_LABEL, text=text)


def lived_month(state: BaseModel) -> int | None:
    """The month whose lived plan the open view looks back on (Story 6.2): the one before
    the open month (also on a life that ended early: the month it ended in was never
    lived; review of #389), or month 60 on a completed life; None in month 1."""
    core = section(state, GameCore)
    if core.status == "completed":
        return LAST_MONTH
    if core.current_month > 1:
        return core.current_month - 1
    return None


def _lived_plan(state: BaseModel) -> tuple[int, MonthPlan] | None:
    month = lived_month(state)
    if month is None:
        return None
    plan = plan_for(work_section(state), month)
    return (month, plan) if plan is not None else None


def _after_plan(vctx: ViewContext, month: int) -> MonthPlan | None:
    """The open month's plan on the after-the-plan copy, or None without a copy."""
    if vctx.after_plan is None:
        return None
    return plan_for(work_section(vctx.after_plan), month)


def _activity(
    activity: Activity,
    state: BaseModel,
    placed: tuple[PlannedActivity, ...],
    free: int,
    config: ConfigVersion,
    turn: str | None,
    invitation: str | None = None,
    card: CardUse | None = None,
) -> PlanActivityView:
    cost = activity_price(activity, config)
    is_placed = any(p.activity == activity.id for p in placed)
    locked = turn
    if locked is None and not is_placed:
        missing = missing_for(state, placed, cost, activity.card_payable, card)
        if free == 0:
            locked = FULL_TEXT
        elif missing > 0:
            locked = MISSING_TEXT.format(amount=format_kroner(missing))
    return PlanActivityView(
        id=activity.id,
        kind=activity.kind,
        title=activity.name,
        description=activity.description,
        meta=effect_meta(cost, activity.stress, activity.social),
        cost=cost,
        placed=is_placed,
        locked_reason=locked,
        invitation=invitation,
    )


def _not_placed(item: NotPlaced, library: LibraryVersion) -> NotPlacedView:
    activity = library.activities.get(item.activity)
    if item.reason == "missing":
        text = MISSING_NOTE.format(amount=format_kroner(item.missing))
    else:
        text = NOT_PLACED_TEXTS[item.reason]
    return NotPlacedView(
        activity=item.activity,
        title=activity.name if activity is not None else item.activity,
        text=text,
    )


def build_plan(vctx: ViewContext) -> PlanPart | None:
    """Null with no playthrough."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    month = section(state, GameCore).current_month
    work = work_section(state)
    placed = placed_in(work, month)
    shifts = shifts_in(work, month)
    count = month_evenings(state, month, config)
    by_slot = {p.slot: p for p in placed}
    shift_slots = {p.slot: p for p in shifts}
    free = len(free_slots((*placed, *shifts), count))
    turn = _turn_lock(state, vctx)
    plan = plan_for(work, month)
    # What continue will pay and drop, from the after-the-plan copy (Story 6.2); a month
    # that already ended (month 60 on a completed life) has its own lists.
    copy = _after_plan(vctx, month)
    lived = copy if copy is not None else plan
    drops: dict[int, DroppedActivity] = {}
    if lived is not None and (lived.applied or lived.dropped):
        total = sum(item.cost for item in lived.applied)
        # «Blir ikke noe av» speaks of the coming continue: only the copy's drops, never
        # a month already lived (month 60 on a completed life; review of #389).
        if copy is not None:
            drops = {item.slot: item for item in copy.dropped}
    else:
        total = sum(p.cost for p in placed)
    repeat_text = None
    if free > 0 and to_repeat(work, month):
        repeat_text = REPEAT_TEXT.format(month=_month(month - 1, month, config))
    invitations = invitations_in(state, library, month)
    before = _lived_plan(state)
    return PlanPart(
        title=TITLE_TEXT.format(month=_month(month, month, config)),
        summary=SUMMARY_TEXT.format(
            evenings=evenings_text(count), placed=len(placed) + len(shifts)
        ),
        evenings=[
            _shift_evening(slot, shift_slots[slot], month, library, config)
            if slot in shift_slots
            else _evening(slot, by_slot.get(slot), library, drops.get(slot))
            for slot in range(1, count + 1)
        ],
        free=free,
        locked_line=_locked_line(state, month),
        activities=[
            _activity(
                activity,
                state,
                placed,
                free,
                config,
                turn,
                (
                    INVITATION_TEXT.format(sender=_sender_name(invitations[activity.id], library))
                    if activity.id in invitations
                    else None
                ),
                card_use(vctx.facts),
            )
            for activity in eligible_activities(library, month, vctx.facts, invitations)
        ],
        total_label=TOTAL_LABEL,
        total=total,
        total_text=format_kroner(total),
        repeat_text=repeat_text,
        not_placed=(
            [_not_placed(item, library) for item in plan.not_placed] if plan is not None else []
        ),
        locked_reason=turn,
        dropped=(
            [_dropped(item, before[0], month, library, config) for item in before[1].dropped]
            if before is not None
            else []
        ),
        shifts=[
            _shift(offer, state, month, shifts, free, library, config, turn)
            for offer in offered_in(work, month)
        ],
    )


def build_plan_row(vctx: ViewContext) -> FactRow | None:
    """«Planlagt» «1 av 4 frie kvelder» on the recap; None with no life."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    month = section(state, GameCore).current_month
    count = month_evenings(state, month, config)
    work = work_section(state)
    placed = len(placed_in(work, month)) + len(shifts_in(work, month))
    label = render(library.text(RECAP_TEXTS, "fact.planned").text, {})
    return FactRow(
        id=PLAN_ROW_ID,
        label=label,
        text=RECAP_VALUE.format(placed=placed, evenings=evenings_text(count)),
    )


def _evenings_meta(applied: tuple[AppliedActivity, ...], library: LibraryVersion) -> str:
    """«Kino −143 kr · Slappe av hjemme gratis», in evening order."""
    return META_SEPARATOR.join(
        EVENINGS_META.format(
            name=_activity_name(library, item.activity, item.version),
            cost=FREE_META if item.cost == 0 else format_kroner(-item.cost),
        )
        for item in sorted(applied, key=lambda item: item.slot)
    )


def build_evenings_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """«Kveldene i mars» in «Hva gikk pengene til?» (UX-DR29, Story 6.2): what last month's
    applied activities cost (month 60's on a completed life), «Gratis» when nothing cost
    anything, each one in the meta line; None when that month applied nothing."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    lived = _lived_plan(state)
    if lived is None or not lived[1].applied:
        return None
    month, plan = lived
    total = sum(item.cost for item in plan.applied)
    open_month = section(state, GameCore).current_month
    return MonthSummaryRow(
        id=EVENINGS_ROW_ID,
        title=TITLE_TEXT.format(month=_month(month, open_month, config)),
        amount=-total,
        amount_text=format_kroner(-total) if total else FREE_TEXT,
        meta=_evenings_meta(plan.applied, library),
        key="out",
    )
