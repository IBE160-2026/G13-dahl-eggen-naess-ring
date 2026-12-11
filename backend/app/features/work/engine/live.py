"""Living the month plan (FR-45, FR-53, rule 1, rule 12, worked examples 25 and 26, Story
6.2). Pure.

The `planned_activities` month step runs first in the `continue` phase, before the
kernel's wellbeing step. For each activity placed on the closing month's evenings, in
evening order, it checks again:

1. the activity is in the pinned library at the version it was placed with and still
   `available` in the month (age, flags, and for an invitation activity an invitation
   that arrived in the month), else it is dropped as `not_available`;
2. the current account and savings can pay what it cost when it was placed
   (`ledger.missing_for_choice`), else it is dropped as `missing` with the kroner. Story
   7.2: a card-payable one (as stored when placed) while card use is on can also go on the
   card when it fits whole under the room left, which `ledger.pay` then does; one that
   doesn't fit is paid whole from the accounts (worked example 27).

An activity that passes is applied: a choice record of kind `activity` (the activity's id
and version, the evening as `option`, its stress and social effects, FR-36), and, above
0 kr, its cost paid on the `choice` row as `out/activities` under the record's cause
(`choice:<seq>`), covered from savings first (FR-45). A dropped one costs nothing and
records nothing. The month's `MonthPlan` keeps what was applied and what was dropped, so
the next month's «Kveldene i <måned>» and «Ble ikke noe av» read them. The kernel's
wellbeing step then counts the `activity` records for the month only (rule 12).

A month step never refuses: every check above is a drop, not a refusal (NFR-7).
`pipeline.apply_plan` runs this step on the view's copy too, so the plan's warnings, the
goal card and the wellbeing tile read what continue will do.
"""

from pydantic import BaseModel

from app.features.work.engine.jobs import work_section
from app.features.work.engine.plan import available, invitations_in, placed_in, plan_for
from app.features.work.engine.section import AppliedActivity, DroppedActivity
from app.shared.engine.choices import ACTIVITY_CHOICE, record_choice
from app.shared.engine.context import KernelContext
from app.shared.engine.ledger import card_use, choice_cause, missing_for_choice, pay
from app.shared.engine.state import with_section


def apply_planned_activities[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The `planned_activities` step for `month`: each placed activity applied or dropped,
    in evening order, and both lists stored on the month's plan. A month with nothing
    placed is left as it is."""
    plan = plan_for(work_section(state), month)
    placed = placed_in(work_section(state), month)
    if plan is None or not placed:
        return state
    invited = invitations_in(state, ctx.content, month)
    card = card_use(ctx.facts)
    applied: list[AppliedActivity] = []
    dropped: list[DroppedActivity] = []
    for planned in placed:
        activity = ctx.content.activities.get(planned.activity)
        if (
            activity is None
            or activity.version != planned.version
            or not available(activity, month, ctx.facts, invited)
        ):
            dropped.append(
                DroppedActivity(
                    slot=planned.slot,
                    activity=planned.activity,
                    version=planned.version,
                    reason="not_available",
                )
            )
            continue
        planned_card = card if planned.card_payable else None
        missing = missing_for_choice(state, planned.cost, card=planned_card)
        if missing > 0:
            dropped.append(
                DroppedActivity(
                    slot=planned.slot,
                    activity=planned.activity,
                    version=planned.version,
                    reason="missing",
                    missing=missing,
                )
            )
            continue
        state, seq = record_choice(
            state,
            month=month,
            event_id=activity.id,
            event_version=activity.version,
            option=planned.slot,
            stress=activity.stress,
            social=activity.social,
            kind=ACTIVITY_CHOICE,
            activity_kind=activity.kind,
        )
        if planned.cost > 0:
            state = pay(
                state,
                planned.cost,
                cause=choice_cause(seq),
                flow_class="out",
                part="activities",
                row="choice",
                card=planned_card,
            )
        applied.append(
            AppliedActivity(
                slot=planned.slot,
                activity=activity.id,
                version=activity.version,
                cost=planned.cost,
                choice_seq=seq,
            )
        )
    work = work_section(state)
    lived = plan.model_copy(update={"applied": tuple(applied), "dropped": tuple(dropped)})
    plans = tuple(lived if p.month == month else p for p in work.plans)
    return with_section(state, work.model_copy(update={"plans": plans}))
