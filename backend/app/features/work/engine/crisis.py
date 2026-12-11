"""The `work` slice's crisis options (FR-32b, FR-47, rule 10, Story 7.7). Pure.

`credit` runs the crisis month and collects each slice's options through the kernel's
crisis-option providers (`add_crisis_options`); `work` owns two:

- `extra_shifts`: possible under the extra-shift offer's conditions (`extra_shifts_possible`:
  a held job runs next month below the weekly limit and no extra shifts run); it lands next
  month. Its effect is Story 6.6's `extra_shifts`: config's hours and months from next month.
- `take_job`: possible with no job held, for the first of the FR-18 job options open now
  whose weekly hours fit the weekly limit of next month; it lands next month (FR-49). Its
  effect, `crisis_take_job{option}`, is `take_job` for that option, with its choice record.

`crisis_take_job` isn't in `lists.yaml`: no content can use it, only the crisis step.
`register_crisis_options(builder)` registers its handler and the provider.
"""

from typing import Any, cast

from pydantic import BaseModel

from app.features.work.engine.hours import within_limit
from app.features.work.engine.jobs import TakeJobAction, apply_take_job, held_job, work_section
from app.features.work.engine.offers import EXTRA_SHIFTS, ExtraShiftsParams, extra_shifts_possible
from app.shared.engine.content_model import (
    JOB_OPTIONS,
    ConfigVersion,
    EffectParams,
    EffectRef,
    JobOption,
    LifeGoal,
)
from app.shared.engine.crisis_options import CrisisOption
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.state import GameCore, section
from app.shared.engine.unlocks import is_open

CRISIS_TAKE_JOB = "crisis_take_job"
# The provider's place among the crisis-option providers (belongings 10, money 30).
CRISIS_OPTIONS_ORDER = 20


class CrisisTakeJobParams(EffectParams):
    """`{kind: crisis_take_job, option}`: take the job of FR-18 row `option` from next
    month."""

    option: JobOption


def _month(state: BaseModel) -> int:
    return section(state, GameCore).current_month


def crisis_job(state: BaseModel, ctx: Any) -> JobOption | None:
    """The job a crisis step offers: with no job held, the first job option open now whose
    hours fit the weekly limit of next month; else None."""
    config = getattr(ctx, "config", None)
    if not isinstance(config, ConfigVersion) or held_job(work_section(state)) is not None:
        return None
    month = _month(state)
    goal = cast("LifeGoal | None", ctx.facts.get("life_goal"))
    for option in JOB_OPTIONS:
        weekly = config.figures.job_weekly_hours.value[option]
        if is_open(config, option, month, goal) and within_limit(weekly, month + 1, config):
            return option
    return None


def take_job_possible(state: BaseModel, params: CrisisTakeJobParams, ctx: Any) -> bool:
    return crisis_job(state, ctx) == params.option


def apply_crisis_take_job[S: BaseModel](
    state: S, params: CrisisTakeJobParams, cause: str, ctx: Any
) -> S:
    """As `take_job` for `params.option`, with its own choice record (`cause` is unused)."""
    return apply_take_job(state, TakeJobAction(type="take_job", option=params.option), ctx)


def provide_crisis_options(state: BaseModel, ctx: Any) -> list[CrisisOption]:
    """`work`'s two crisis options, possible or not."""
    month = _month(state)
    shifts = ExtraShiftsParams()
    job = crisis_job(state, ctx)
    take: list[CrisisOption] = [
        CrisisOption(
            id="take_job",
            possible=job is not None,
            lands_month=month + 1,
            effect=(
                EffectRef(kind=CRISIS_TAKE_JOB, params=CrisisTakeJobParams(option=job))
                if job is not None
                else None
            ),
        )
    ]
    return [
        CrisisOption(
            id="extra_shifts",
            possible=extra_shifts_possible(state, shifts, ctx),
            lands_month=month + 1,
            effect=EffectRef(kind=EXTRA_SHIFTS, params=shifts),
        ),
        *take,
    ]


def register_crisis_options(builder: KernelBuilder) -> None:
    """The `crisis_take_job` handler and the provider (Story 7.7)."""
    builder.add_effect_handler(
        CRISIS_TAKE_JOB, CrisisTakeJobParams, take_job_possible, apply_crisis_take_job
    )
    builder.add_crisis_options(CRISIS_OPTIONS_ORDER, provide_crisis_options)
