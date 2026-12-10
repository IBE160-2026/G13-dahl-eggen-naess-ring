"""The income step (rule 10, rule 1; Story 6.3). Pure.

It runs in the `income` slot when a month opens, first of rule 1's order: the job that runs
in the month is paid its rule 10 wage into the current account, gross (`ledger.receive`,
`in/wage`, under the system cause `wage`: the PRD addendum keeps wages a system cause, never
a choice), and the wage is recorded in `work.wages` with the hours it paid for. A month with
no job running pays and records nothing. A month step never refuses.
"""

from pydantic import BaseModel

from app.features.work.engine.hours import monthly_pay, paid_twelfths
from app.features.work.engine.jobs import running_job, work_section
from app.features.work.engine.section import WageRecord
from app.shared.engine import ledger
from app.shared.engine.context import KernelContext
from app.shared.engine.state import with_section

# The system cause of a wage (AD-9).
WAGE_CAUSE = ledger.system_cause("wage")


def apply_income[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """Pays the job running in `month` its wage and records it."""
    work = work_section(state)
    job = running_job(work, month)
    if job is None:
        return state
    paid = paid_twelfths(job.weekly_hours, month, ctx.config)
    amount = monthly_pay(job.weekly_hours, month, ctx.config)
    if amount > 0:
        state = ledger.receive(state, amount, cause=WAGE_CAUSE, flow_class="in", part="wage")
    record = WageRecord(month=month, amount=amount, paid_twelfths=paid)
    work = work_section(state)
    return with_section(state, work.model_copy(update={"wages": (*work.wages, record)}))


def wage_in(state: BaseModel, month: int) -> WageRecord | None:
    """The wage paid when `month` opened, or None."""
    return next((record for record in work_section(state).wages if record.month == month), None)
