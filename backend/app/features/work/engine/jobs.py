"""Taking and quitting a job (FR-47, FR-48, Story 6.3). Pure.

Both actions start next month (FR-49): a job taken in month M runs from M + 1, and a job
quit in M is still paid in M (its wage came at M's income step) and not from M + 1.

- `take_job{option}` refuses, in this order (NFR-7): `wrong_step` while the start's setup
  steps are open; `invalid_option` when the option isn't open for this player now
  (`unlocks.require_open`), or when its hours are over the weekly limit of the month it
  starts in (unreachable with a valid config); `job_held` when a job is held, unless the
  new one is the full-time job and the held one a part-time job. An option that is null,
  omitted or no job option is `invalid_input` at the request. Taking a job is a choice
  (FR-48 «counts as a choice»): a choice record of kind `option` (Story 5.4's model) whose
  `event_id` is the option and `event_version` its item's version (0 for the after-school
  part-time job, which has no item), with no wellbeing effect; it is never the month's
  real choice. The job's terms are
  config (`job_weekly_hours`). The full-time job replaces a part-time one: the part-time
  job ends at M, or is removed when it hadn't started, so two jobs never run in one month.
  The new job keeps the replaced one's `choice_seq` in `replaces` while the replaced one
  stays (it had started).
- Story 6.4: `take_job{option: "summer_job"}` takes the summer job (`summer.py`), with its
  own refusals after `wrong_step`; the jobs' path above is unchanged.
- `quit_job{}` refuses `wrong_step` during the setup, then `no_job` with no job held. It
  sets the job's last month to M, or removes a job that hadn't started. It is no choice
  and changes no wellbeing. A job removed before it started takes its choice record with
  it (taking it is undone, so take, quit and take again in one month leave one record and
  no 0/0 cause in FR-42's ranking), and the job it replaced this month is held again
  (taking the full-time job and quitting it in the same month keeps the part-time job;
  review after merge, 2026-12-10). This holds only for a part-time job that had started:
  the swap removing a part-time job that hadn't started removes its record too, so quitting
  the full-time job then leaves no job (review of #380; v1's offers never meet this, since
  the part-time job opens in month 3 and the full-time job in 54). Placed shifts are Story
  6.7's.
- Story 6.6: a quit or a replacement (`_ended`) winds down FR-47's hours (`offers.wind_down`):
  this month's hours request is cancelled (no answer comes), an open offer lapses at once,
  and extra shifts end after this month (or are removed when they hadn't started).
"""

from typing import Literal, cast

from pydantic import BaseModel

from app.features.work.engine.hours import within_limit
from app.features.work.engine.offers import wind_down
from app.features.work.engine.section import Job, WorkSection, WoundDown
from app.features.work.engine.summer import apply_take_summer_job
from app.shared.engine.actions import ActionModel
from app.shared.engine.choices import record_choice, withdraw_choice
from app.shared.engine.content_model import FULL_TIME_JOB, JobOption, LifeGoal, WorkOption
from app.shared.engine.context import KernelContext
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, section, with_section
from app.shared.engine.unlocks import require_open


class TakeJobAction(ActionModel):
    """Take the job of FR-18 row `option`, from next month; the summer job for the July
    after its offer month (Story 6.4)."""

    type: Literal["take_job"]
    option: WorkOption


class QuitJobAction(ActionModel):
    """Quit the job held, from next month."""

    type: Literal["quit_job"]


def work_section(state: BaseModel) -> WorkSection:
    return section(state, WorkSection)


def held_job(work: WorkSection) -> Job | None:
    """The job held (taken and not quit), or None; there is at most one."""
    return next((job for job in work.jobs if job.held), None)


def running_job(work: WorkSection, month: int) -> Job | None:
    """The job that runs in `month`, or None; never more than one."""
    return next((job for job in work.jobs if job.runs_in(month)), None)


def can_take(work: WorkSection, option: JobOption) -> bool:
    """Whether `option` can be taken beside the job held: with none held, or the full-time
    job over a part-time one."""
    held = held_job(work)
    return held is None or (option == FULL_TIME_JOB and held.option != FULL_TIME_JOB)


def _ended[S: BaseModel](state: S, job: Job, month: int) -> S:
    """`state` with `job` ending at `month`. A job that hadn't started by then is removed
    with its choice record (it never ran, so it was never taken), and the job it replaced
    this month is held again, with the hours request, offers and extra shifts the take wound
    down. Otherwise they wind down."""
    work = work_section(state)
    undo = work.wound_down
    if job.start_month > month and undo is not None and undo.choice_seq == job.choice_seq:
        work = work.model_copy(
            update={
                "requests": undo.requests,
                "offers": undo.offers,
                "extra_shifts": undo.extra_shifts,
                "wound_down": None,
            }
        )
        state = with_section(state, work)
    else:
        state = wind_down(state, month)
        work = work_section(state)
    if job.start_month <= month:
        jobs = tuple(
            other.model_copy(update={"end_month": month}) if other is job else other
            for other in work.jobs
        )
        return with_section(state, work.model_copy(update={"jobs": jobs}))
    jobs = tuple(
        other.model_copy(update={"end_month": None})
        if other.choice_seq == job.replaces and other.end_month == month
        else other
        for other in work.jobs
        if other is not job
    )
    state = withdraw_choice(state, job.choice_seq)
    return with_section(state, work.model_copy(update={"jobs": jobs}))


def apply_take_job[S: BaseModel](state: S, action: TakeJobAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    if action.option == "summer_job":
        return apply_take_summer_job(state, ctx)
    option: JobOption = action.option
    month = section(state, GameCore).current_month
    goal = cast("LifeGoal | None", ctx.facts.get("life_goal"))
    require_open(ctx.config, option, month, goal)
    weekly = ctx.config.figures.job_weekly_hours.value[option]
    start = month + 1
    if not within_limit(weekly, start, ctx.config):
        raise ActionRefused("invalid_option")
    work = work_section(state)
    if not can_take(work, option):
        raise ActionRefused("job_held")
    held = held_job(work)
    replaces = None
    before = work
    if held is not None:
        state = _ended(state, held, month)
        # A replaced job that had started stays (ending at M); one that hadn't is gone.
        replaces = held.choice_seq if held.start_month <= month else None
    item = ctx.content.options.get(option)
    state, seq = record_choice(
        state,
        month=month,
        event_id=option,
        event_version=item.version if item is not None else 0,
        option=0,
        stress=0,
        social=0,
        kind="option",
    )
    job = Job(
        option=option,
        weekly_hours=weekly,
        start_month=start,
        choice_seq=seq,
        replaces=replaces,
    )
    work = work_section(state)
    # What the replacement wound down, put back if the new job is quit before it starts.
    wound = (
        WoundDown(
            choice_seq=seq,
            requests=before.requests,
            offers=before.offers,
            extra_shifts=before.extra_shifts,
        )
        if replaces is not None
        else None
    )
    return with_section(
        state, work.model_copy(update={"jobs": (*work.jobs, job), "wound_down": wound})
    )


def apply_quit_job[S: BaseModel](state: S, action: QuitJobAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    work = work_section(state)
    held = held_job(work)
    if held is None:
        raise ActionRefused("no_job")
    month = section(state, GameCore).current_month
    return _ended(state, held, month)
