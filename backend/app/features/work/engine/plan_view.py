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
"""

from pydantic import BaseModel

from app.features.work.engine.hours import weekly_paid_hours
from app.features.work.engine.income import wage_in
from app.features.work.engine.jobs import work_section
from app.features.work.engine.plan import (
    activity_price,
    eligible_activities,
    free_slots,
    missing_for,
    month_evenings,
    placed_in,
    plan_for,
    to_repeat,
)
from app.features.work.engine.section import NotPlaced, PlannedActivity
from app.shared.engine.content_model import Activity, ConfigVersion, LibraryVersion
from app.shared.engine.context import ViewContext
from app.shared.engine.format import format_kroner, format_month, format_points, render
from app.shared.engine.state import GameCore, section
from app.shared.engine.view import FactRow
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
LOCKED_ENDED = "Livet er ferdig, så du kan ikke planlegge kveldene."
LOCKED_SETUP = "Du kan planlegge kveldene når oppstarten er ferdig."
PLAN_ROW_ID = "work.plan"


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


class NotPlacedView(BaseModel):
    """One of last month's activities the last repeat couldn't place, and why."""

    activity: str
    title: str
    # «Ingen fri kveld igjen.», «Kan ikke planlegges nå.» or «Mangler 249 kr.».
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


def _evening(
    slot: int, planned: PlannedActivity | None, library: LibraryVersion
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
    )


def _activity(
    activity: Activity,
    state: BaseModel,
    placed: tuple[PlannedActivity, ...],
    free: int,
    config: ConfigVersion,
    turn: str | None,
) -> PlanActivityView:
    cost = activity_price(activity, config)
    is_placed = any(p.activity == activity.id for p in placed)
    locked = turn
    if locked is None and not is_placed:
        missing = missing_for(state, placed, cost)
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
    count = month_evenings(state, month, config)
    by_slot = {p.slot: p for p in placed}
    free = len(free_slots(placed, count))
    turn = _turn_lock(state, vctx)
    total = sum(p.cost for p in placed)
    plan = plan_for(work, month)
    repeat_text = None
    if free > 0 and to_repeat(work, month):
        repeat_text = REPEAT_TEXT.format(month=_month(month - 1, month, config))
    return PlanPart(
        title=TITLE_TEXT.format(month=_month(month, month, config)),
        summary=SUMMARY_TEXT.format(evenings=evenings_text(count), placed=len(placed)),
        evenings=[_evening(slot, by_slot.get(slot), library) for slot in range(1, count + 1)],
        free=free,
        locked_line=_locked_line(state, month),
        activities=[
            _activity(activity, state, placed, free, config, turn)
            for activity in eligible_activities(library, month, vctx.facts)
        ],
        total_label=TOTAL_LABEL,
        total=total,
        total_text=format_kroner(total),
        repeat_text=repeat_text,
        not_placed=(
            [_not_placed(item, library) for item in plan.not_placed] if plan is not None else []
        ),
        locked_reason=turn,
    )


def build_plan_row(vctx: ViewContext) -> FactRow | None:
    """«Planlagt» «1 av 4 frie kvelder» on the recap; None with no life."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    month = section(state, GameCore).current_month
    count = month_evenings(state, month, config)
    placed = len(placed_in(work_section(state), month))
    label = render(library.text(RECAP_TEXTS, "fact.planned").text, {})
    return FactRow(
        id=PLAN_ROW_ID,
        label=label,
        text=RECAP_VALUE.format(placed=placed, evenings=evenings_text(count)),
    )
