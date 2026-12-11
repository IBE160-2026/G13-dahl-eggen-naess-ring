"""The income step (rule 10, rule 1; Story 6.3, the summer job Story 6.4). Pure.

It runs in the `income` slot when a month opens, first of rule 1's order: the job that runs
in the month is paid its rule 10 wage into the current account, gross (`ledger.receive`,
`in/wage`, under the system cause `wage`: the PRD addendum keeps wages a system cause, never
a choice), and the wage is recorded in `work.wages` with the hours it paid for. A month with
no job running pays and records nothing. A month step never refuses.

Story 6.4: in a July with a summer job taken for it, the summer job is paid beside the job
running, cut to the twelfths the monthly cap leaves after the job's (`summer.py`; 0 cancels
it). Each pay is rounded on its own and the two are added: one `receive` of the sum and
one `WageRecord` with the sum and both jobs' twelfths, so every reader of wages (rules 3,
8, 12 and 16) sees both. The summer job keeps the twelfths it got and its pay.

Story 6.6: the job is paid for its weekly hours in the month (`hours.weekly_in`): its
setting there, raised or lowered by an hours offer, plus the extra shifts running then,
at most the weekly limit. The summer job's room is cut beside them.
"""

from decimal import Decimal

from pydantic import BaseModel

from app.features.work.engine.hours import monthly_pay, paid_twelfths, weekly_in
from app.features.work.engine.jobs import running_job, work_section
from app.features.work.engine.section import WageRecord
from app.features.work.engine.summer import (
    room_twelfths,
    summer_for,
    summer_pay,
    summer_twelfths,
)
from app.shared.engine import ledger
from app.shared.engine.context import KernelContext
from app.shared.engine.state import with_section

# The system cause of a wage (AD-9).
WAGE_CAUSE = ledger.system_cause("wage")


def apply_income[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """Pays the job running in `month` and the month's summer job, and records them."""
    work = work_section(state)
    job = running_job(work, month)
    summer = summer_for(work, month)
    if summer is not None and summer.paid:
        summer = None
    if job is None and summer is None:
        return state
    weekly = weekly_in(work, job, month, ctx.config)
    paid = paid_twelfths(weekly, month, ctx.config) if job is not None else Decimal(0)
    amount = monthly_pay(weekly, month, ctx.config) if job is not None else 0
    summers = work.summer_jobs
    if summer is not None:
        got = summer_twelfths(summer.hours, room_twelfths(work, month, ctx.config))
        pay = summer_pay(got, month, ctx.config)
        paid += got
        amount += pay
        done = summer.model_copy(update={"paid_twelfths": got, "amount": pay})
        summers = tuple(done if other is summer else other for other in summers)
    if amount > 0:
        state = ledger.receive(state, amount, cause=WAGE_CAUSE, flow_class="in", part="wage")
    record = WageRecord(month=month, amount=amount, paid_twelfths=paid)
    work = work_section(state)
    update = {"wages": (*work.wages, record), "summer_jobs": summers}
    return with_section(state, work.model_copy(update=update))


def wage_in(state: BaseModel, month: int) -> WageRecord | None:
    """The wage paid when `month` opened, or None."""
    return next((record for record in work_section(state).wages if record.month == month), None)
