"""The month plan (FR-45, FR-52, FR-53, rule 12, Story 6.1). Pure.

The player places basic activities (`activities/`) on the open month's free evenings. The
evenings are rule 12's free time as free evenings (`wellbeing.evenings`): school hours of
the month (rule 11) and the weekly hours its wage record paid for (`income.wage_in`; none
is 0 h). The wage record is written once, at the income step, so the count is fixed for
the month. A month with nothing planned has no `MonthPlan`, so a new month's evenings are
empty.

Three plan actions change it (`plan_action=True`: each carries `plan_version`, which the
pipeline checks before the handler and raises after it, #123). None is a choice, none
moves money and none writes wellbeing; the activities are applied when the month ends
(Story 6.2). Each refuses `wrong_step` during the setup, then `invalid_option` (NFR-7):

- `place_activity{activity, slot?, plan_version}`: the activity must be in the library,
  basic, and fit the player's age in the open month and the flags (`invalid_option`); not
  placed this month already; on `slot` (1-based, «Kveld n») when it is in 1..evenings and
  empty, else on the first free evening, when there is one; and payable (FR-45, FR-53):
  the placed activities are paid in evening order, each whole and one that no longer fits
  skipped, and the new one must fit in what is left (a free one always fits). Story 7.2:
  the check is `ledger.missing_in_order`, the one function the view and continue agree
  with: a card-payable activity goes on the card while card use is on and it fits whole
  under what is left of the room, else on the current account and savings (FR-53, FR-45).
  Its price and whether it is card-payable are stored when it is placed.
- `remove_activity{slot, plan_version}`: the evening must be in 1..evenings and hold an
  activity (or, since Story 6.7, a one-off shift). Removing is free while the month is
  open.
- `repeat_plan{plan_version}` («Samme kvelder som i <måned>»): last month's placed
  activities, in last month's evening order; one already placed now is skipped. Each
  other goes on the first free evening if it passes the placement checks, else it is
  listed in `not_placed` as `not_available`, `no_evening` or `missing` (with the kroner).
  Refused with no free evening, or with nothing of last month's left to place (one the
  last repeat listed as not placed counts as placed until the next place or remove).

`not_placed` is set by `repeat_plan` and cleared by the next place or remove.

Story 6.2 adds invitation activities: one can be placed only in a month an invitation for
it arrived (`invitations_in`: the invitation messages in the kernel's `messages` section
that arrived in that month, looked up in the pinned library at their stored version), with
its age and flags as before. The plan is applied when the month ends by the
`planned_activities` step (`live.py`).

Story 6.7 adds one-off shifts (`shifts.py`): a placed shift takes an evening like an
activity (`MonthPlan.shifts`), so the free evenings are those neither holds; every plan
change keeps the shifts, `remove_activity` removes a shift on its evening too, and
`repeat_plan` places activities only.
"""

from collections.abc import Collection, Mapping, Sequence
from typing import Literal

from pydantic import BaseModel

from app.features.work.engine.hours import weekly_paid_hours
from app.features.work.engine.income import wage_in
from app.features.work.engine.jobs import work_section
from app.features.work.engine.section import (
    MonthPlan,
    NotPlaced,
    PlannedActivity,
    PlannedShift,
    WorkSection,
)
from app.shared.engine.actions import ActionModel
from app.shared.engine.content_model import Activity, ConfigVersion, LibraryVersion, Message
from app.shared.engine.context import KernelContext
from app.shared.engine.facts import event_flags_set
from app.shared.engine.ledger import CardUse, card_use, missing_in_order
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import MessagesSection, age_in_months
from app.shared.engine.state import GameCore, section, with_section
from app.shared.engine.wellbeing import evenings, free_time, school_hours

BASIC = "basic"
INVITATION = "invitation"


class PlaceActivityAction(ActionModel):
    """Place `activity` on evening `slot` (1-based), or on the first free one without it."""

    type: Literal["place_activity"]
    activity: str
    slot: int | None = None
    plan_version: int


class RemoveActivityAction(ActionModel):
    """Remove the activity on evening `slot` (1-based)."""

    type: Literal["remove_activity"]
    slot: int
    plan_version: int


class RepeatPlanAction(ActionModel):
    """Place last month's activities again («Samme kvelder som i <måned>»)."""

    type: Literal["repeat_plan"]
    plan_version: int


# --- reading the plan ---------------------------------------------------------------------


def month_evenings(state: BaseModel, month: int, config: ConfigVersion) -> int:
    """`month`'s free evenings: rule 12's free time from its school hours and the weekly
    hours its wage record paid for, as evenings (1 to `evenings_max`)."""
    record = wage_in(state, month)
    weekly = weekly_paid_hours(record.paid_twelfths) if record is not None else 0
    return evenings(free_time(school_hours(month), weekly), config)


def plan_for(work: WorkSection, month: int) -> MonthPlan | None:
    """`month`'s plan, or None when nothing was ever planned in it."""
    return next((plan for plan in work.plans if plan.month == month), None)


def placed_in(work: WorkSection, month: int) -> tuple[PlannedActivity, ...]:
    """`month`'s placed activities in evening order."""
    plan = plan_for(work, month)
    return tuple(sorted(plan.placed, key=lambda p: p.slot)) if plan is not None else ()


def shifts_in(work: WorkSection, month: int) -> tuple[PlannedShift, ...]:
    """`month`'s placed one-off shifts in evening order (Story 6.7)."""
    plan = plan_for(work, month)
    return tuple(sorted(plan.shifts, key=lambda p: p.slot)) if plan is not None else ()


def taken_in(work: WorkSection, month: int) -> tuple[PlannedActivity | PlannedShift, ...]:
    """Everything placed on `month`'s evenings: its activities and its shifts."""
    return (*placed_in(work, month), *shifts_in(work, month))


def free_slots(placed: Sequence[PlannedActivity | PlannedShift], count: int) -> list[int]:
    """The empty evenings among 1..`count`, in order."""
    taken = {p.slot for p in placed}
    return [slot for slot in range(1, count + 1) if slot not in taken]


def activity_price(activity: Activity, config: ConfigVersion) -> int:
    """The activity's price in whole kroner: its config figure, 0 for a free one."""
    if activity.price is None:
        return 0
    value: int = getattr(config.figures, activity.price).value
    return value


def invitation_messages_in(state: BaseModel, library: LibraryVersion, month: int) -> list[Message]:
    """Every invitation message of the kernel's `messages` section that arrived in `month`,
    in arrival order, as the pinned library has it at the stored version (one the library
    lacks is skipped). Two may invite to the same activity (#299 counts both)."""
    found: list[Message] = []
    for arrived in section(state, MessagesSection).arrived:
        if arrived.month != month:
            continue
        message = library.messages.get(arrived.id)
        if message is None or message.version != arrived.version:
            continue
        if message.kind == INVITATION and message.activity is not None:
            found.append(message)
    return found


def invitations_in(state: BaseModel, library: LibraryVersion, month: int) -> dict[str, Message]:
    """The invitations that arrived in `month` (Story 6.2), by their activity's id: the
    first of `invitation_messages_in` for each activity."""
    found: dict[str, Message] = {}
    for message in invitation_messages_in(state, library, month):
        if message.activity is not None:  # always: the narrowing for the type checker
            found.setdefault(message.activity, message)
    return found


def available(
    activity: Activity,
    month: int,
    facts: Mapping[str, object],
    invited: Collection[str] = (),
) -> bool:
    """An activity that fits the player's age in `month` and the flags set: a basic one,
    or an invitation one whose invitation arrived in `month` (its id in `invited`)."""
    if activity.availability == INVITATION:
        if activity.id not in invited:
            return False
    elif activity.availability != BASIC:
        return False
    return activity.fits(age_in_months(month), event_flags_set(facts))


def eligible_activities(
    library: LibraryVersion,
    month: int,
    facts: Mapping[str, object],
    invited: Collection[str] = (),
) -> list[Activity]:
    """The activities the player can place in `month`, in id order."""
    return [a for a in library.activities.values() if available(a, month, facts, invited)]


def missing_for(
    state: BaseModel,
    placed: Sequence[PlannedActivity],
    cost: int,
    card_payable: bool = False,
    card: CardUse | None = None,
) -> int:
    """What an activity costing `cost` lacks on top of the placed ones (FR-45, FR-53): the
    placed ones are paid in evening order, each whole and one that no longer fits skipped,
    then the new one; 0 when it fits in what is left (a free one always does). With `card`
    (card use on, Story 7.2) a card-payable one goes on the card when it fits whole under
    what is left of the room, else on the accounts (`ledger.missing_in_order`)."""
    items = [(p.cost, p.card_payable) for p in sorted(placed, key=lambda p: p.slot)]
    return missing_in_order(state, [*items, (cost, card_payable)], card)[-1]


# --- the actions -----------------------------------------------------------------------------


def with_plan[S: BaseModel](
    state: S,
    month: int,
    placed: Sequence[PlannedActivity],
    not_placed: Sequence[NotPlaced] = (),
    shifts: Sequence[PlannedShift] | None = None,
) -> S:
    """The state with `month`'s plan replaced; a plan with nothing in it is dropped. Its
    one-off shifts are kept unless `shifts` is given (Story 6.7)."""
    work = work_section(state)
    others = tuple(plan for plan in work.plans if plan.month != month)
    ordered = tuple(sorted(placed, key=lambda p: p.slot))
    kept = shifts_in(work, month) if shifts is None else shifts
    shift_order = tuple(sorted(kept, key=lambda p: p.slot))
    plans = others
    if ordered or not_placed or shift_order:
        plan = MonthPlan(
            month=month, placed=ordered, not_placed=tuple(not_placed), shifts=shift_order
        )
        plans = (*others, plan)
    plans = tuple(sorted(plans, key=lambda plan: plan.month))
    return with_section(state, work.model_copy(update={"plans": plans}))


def _set_up(ctx: KernelContext) -> None:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")


def apply_place_activity[S: BaseModel](
    state: S, action: PlaceActivityAction, ctx: KernelContext
) -> S:
    _set_up(ctx)
    month = section(state, GameCore).current_month
    activity = ctx.content.activities.get(action.activity)
    invited = invitations_in(state, ctx.content, month)
    if activity is None or not available(activity, month, ctx.facts, invited):
        raise ActionRefused("invalid_option")
    work = work_section(state)
    placed = placed_in(work, month)
    if any(p.activity == activity.id for p in placed):
        raise ActionRefused("invalid_option")
    free = free_slots(taken_in(work, month), month_evenings(state, month, ctx.config))
    if action.slot is None:
        if not free:
            raise ActionRefused("invalid_option")
        slot = free[0]
    elif action.slot in free:
        slot = action.slot
    else:
        raise ActionRefused("invalid_option")
    cost = activity_price(activity, ctx.config)
    if missing_for(state, placed, cost, activity.card_payable, card_use(ctx.facts)) > 0:
        raise ActionRefused("invalid_option")
    new = PlannedActivity(
        slot=slot,
        activity=activity.id,
        version=activity.version,
        cost=cost,
        card_payable=activity.card_payable,
    )
    return with_plan(state, month, (*placed, new))


def apply_remove_activity[S: BaseModel](
    state: S, action: RemoveActivityAction, ctx: KernelContext
) -> S:
    _set_up(ctx)
    month = section(state, GameCore).current_month
    work = work_section(state)
    placed = placed_in(work, month)
    if any(p.slot == action.slot for p in placed):
        return with_plan(state, month, [p for p in placed if p.slot != action.slot])
    # Story 6.7: a one-off shift is removed from its evening the same way.
    shifts = shifts_in(work, month)
    if any(p.slot == action.slot for p in shifts):
        kept = [p for p in shifts if p.slot != action.slot]
        return with_plan(state, month, placed, shifts=kept)
    raise ActionRefused("invalid_option")


def to_repeat(work: WorkSection, month: int) -> list[PlannedActivity]:
    """Last month's placed activities, in its evening order, that aren't placed now and
    that the last repeat didn't already list as not placed (so a repeat that placed
    nothing isn't offered again until the plan changes)."""
    plan = plan_for(work, month)
    done = {p.activity for p in placed_in(work, month)}
    if plan is not None:
        done |= {item.activity for item in plan.not_placed}
    return [p for p in placed_in(work, month - 1) if p.activity not in done]


def apply_repeat_plan[S: BaseModel](state: S, action: RepeatPlanAction, ctx: KernelContext) -> S:
    _set_up(ctx)
    month = section(state, GameCore).current_month
    work = work_section(state)
    placed = list(placed_in(work, month))
    shifts = shifts_in(work, month)
    count = month_evenings(state, month, ctx.config)
    repeat = to_repeat(work, month)
    if not repeat or not free_slots([*placed, *shifts], count):
        raise ActionRefused("invalid_option")
    invited = invitations_in(state, ctx.content, month)
    not_placed: list[NotPlaced] = []
    for earlier in repeat:
        activity = ctx.content.activities.get(earlier.activity)
        free = free_slots([*placed, *shifts], count)
        if activity is None or not available(activity, month, ctx.facts, invited):
            not_placed.append(NotPlaced(activity=earlier.activity, reason="not_available"))
            continue
        if not free:
            not_placed.append(NotPlaced(activity=activity.id, reason="no_evening"))
            continue
        cost = activity_price(activity, ctx.config)
        missing = missing_for(state, placed, cost, activity.card_payable, card_use(ctx.facts))
        if missing > 0:
            not_placed.append(NotPlaced(activity=activity.id, reason="missing", missing=missing))
            continue
        placed.append(
            PlannedActivity(
                slot=free[0],
                activity=activity.id,
                version=activity.version,
                cost=cost,
                card_payable=activity.card_payable,
            )
        )
    return with_plan(state, month, placed, not_placed)
