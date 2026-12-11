"""The summer job (rule 10, FR-20, FR-47, FR-48, FR-55, Story 6.4). Pure; `Decimal` only.

The summer job is FR-18 row `summer_job`. It is taken with `take_job{option: "summer_job"}`
only in an offer month of its row (`unlocks.offered_now`: 18, 30 and 42), for the July
after it (19, 31 and 43), with config's `summer_job_hours` (120). It is stored as a
`SummerJob` in `work.summer_jobs` and is held (the derived flag `has_summer_job`) until
its July's income step has paid it, so next year's offer comes again.

Rule 10's shared cap, in twelfths of an hour, never rounded: the job running in July is
paid for `j` twelfths (its weekly hours in July × 52, at most 12 × the cap; since Story
6.6 the setting there plus the extra shifts running then, `hours.weekly_in`), and the
summer job gets
`s = max(min(hours × 12, 12 × cap − j), 0)`. Each pay is rounded on its own
(`round_half_up(twelfths × rate / 12)`) and the two are added. `s = 0` cancels it.

`take_job`'s summer branch refuses, after `wrong_step`, in this order (NFR-7):
`invalid_option` when this isn't an offer month of the row; `job_held` (409) when a summer
job is already taken for that July; `invalid_option` when July's job hours as they stand
leave 0 h (the cap is full; quitting in June makes room again). Worked example 1: 120 h
at 16 pays 16 728 kr.
"""

from decimal import Decimal
from typing import cast

from pydantic import BaseModel

from app.features.work.engine.hours import (
    MONTHS_PER_YEAR,
    monthly_cap,
    paid_twelfths,
    twelfths_pay,
    weekly_in,
)
from app.features.work.engine.section import SummerJob, WorkSection
from app.shared.engine.choices import record_choice
from app.shared.engine.content_model import SUMMER_JOB, ConfigVersion, LifeGoal
from app.shared.engine.context import KernelContext
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, section, with_section
from app.shared.engine.unlocks import offered_now


def summer_for(work: WorkSection, july: int) -> SummerJob | None:
    """The summer job taken for `july`, or None."""
    return next((summer for summer in work.summer_jobs if summer.month == july), None)


def pending_summer(work: WorkSection) -> SummerJob | None:
    """The summer job taken and not yet paid, or None; there is at most one."""
    return next((summer for summer in work.summer_jobs if not summer.paid), None)


def job_twelfths(work: WorkSection, month: int, config: ConfigVersion) -> Decimal:
    """The twelfths the job running in `month` is paid for, as it stands (extra shifts
    included); 0 with none."""
    job = next((job for job in work.jobs if job.runs_in(month)), None)
    if job is None:
        return Decimal(0)
    return paid_twelfths(weekly_in(work, job, month, config), month, config)


def room_beside(job: Decimal, month: int, config: ConfigVersion) -> Decimal:
    """The twelfths the monthly cap leaves beside `job` twelfths of a job in `month`, at
    least 0."""
    cap = Decimal(MONTHS_PER_YEAR * monthly_cap(month, config))
    return max(cap - job, Decimal(0))


def room_twelfths(work: WorkSection, month: int, config: ConfigVersion) -> Decimal:
    """The twelfths the monthly cap leaves beside the job's hours in `month`, at least 0."""
    return room_beside(job_twelfths(work, month, config), month, config)


def summer_twelfths(hours: Decimal, room: Decimal) -> Decimal:
    """The twelfths a summer job of `hours` gets with `room` left: cut to fit, not rounded."""
    return max(min(hours * MONTHS_PER_YEAR, room), Decimal(0))


def full_twelfths(hours: Decimal) -> Decimal:
    """A summer job's `hours` uncut, in twelfths."""
    return hours * MONTHS_PER_YEAR


def summer_pay(twelfths: Decimal, month: int, config: ConfigVersion) -> int:
    """The summer job's pay for `twelfths` in `month`, rounded on its own (rule 10)."""
    return twelfths_pay(twelfths, month, config)


def apply_take_summer_job[S: BaseModel](state: S, ctx: KernelContext) -> S:
    """`take_job{option: "summer_job"}` after the setup check: the refusals in order, then
    the choice record and the summer job for next month's July."""
    month = section(state, GameCore).current_month
    goal = cast("LifeGoal | None", ctx.facts.get("life_goal"))
    if not offered_now(ctx.config, SUMMER_JOB, month, goal):
        raise ActionRefused("invalid_option")
    july = month + 1
    work = section(state, WorkSection)
    if summer_for(work, july) is not None:
        raise ActionRefused("job_held")
    hours = ctx.config.figures.summer_job_hours.value
    if summer_twelfths(hours, room_twelfths(work, july, ctx.config)) <= 0:
        raise ActionRefused("invalid_option")
    item = ctx.content.options.get(SUMMER_JOB)
    state, seq = record_choice(
        state,
        month=month,
        event_id=SUMMER_JOB,
        event_version=item.version if item is not None else 0,
        option=0,
        stress=0,
        social=0,
        kind="option",
    )
    summer = SummerJob(month=july, hours=hours, choice_seq=seq)
    work = section(state, WorkSection)
    return with_section(state, work.model_copy(update={"summer_jobs": (*work.summer_jobs, summer)}))
