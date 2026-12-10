"""The `work` slice's registrations into the kernel (AD-21, Story 6.3).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them. The
income step is first in the `income` slot (Story 6.4's summer job and 6.7's one-off shifts
join it); the wage chip comes first under «Denne måneden», before money's spending (20) and
interest (30). The facts take 60-64.
"""

from app.features.work.engine.facts import (
    average_wage_3m,
    has_full_time_job,
    has_job,
    steady_monthly_wage,
    wage_after_tax,
    weekly_work_hours,
)
from app.features.work.engine.income import apply_income
from app.features.work.engine.jobs import (
    QuitJobAction,
    TakeJobAction,
    apply_quit_job,
    apply_take_job,
)
from app.features.work.engine.section import WorkSection
from app.features.work.engine.view import JobPart, build_job, build_wage_chip
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.view import HUB_MONTH

SECTION_ORDER = 40
INCOME_ORDER = 10
# After `phone`'s `experience_bought` (60, Story 5.4).
HAS_JOB_FACT_ORDER = 65
HAS_FULL_TIME_JOB_FACT_ORDER = 66
WAGE_AFTER_TAX_FACT_ORDER = 67
WEEKLY_WORK_HOURS_FACT_ORDER = 68
AVERAGE_WAGE_FACT_ORDER = 69
STEADY_WAGE_FACT_ORDER = 70
WAGE_CHIP_ROW_ORDER = 10


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("work", WorkSection, SECTION_ORDER)
    builder.add_action(TakeJobAction, apply_take_job, starts_next_month=True)
    builder.add_action(QuitJobAction, apply_quit_job, starts_next_month=True)
    builder.add_month_step("income", INCOME_ORDER, apply_income)
    builder.add_fact("has_job", HAS_JOB_FACT_ORDER, has_job)
    builder.add_fact("has_full_time_job", HAS_FULL_TIME_JOB_FACT_ORDER, has_full_time_job)
    builder.add_fact("wage_after_tax", WAGE_AFTER_TAX_FACT_ORDER, wage_after_tax)
    builder.add_fact("weekly_work_hours", WEEKLY_WORK_HOURS_FACT_ORDER, weekly_work_hours)
    builder.add_fact("average_wage_3m", AVERAGE_WAGE_FACT_ORDER, average_wage_3m)
    builder.add_fact("steady_monthly_wage", STEADY_WAGE_FACT_ORDER, steady_monthly_wage)
    builder.add_view_part("job", JobPart, build_job)
    builder.add_row(HUB_MONTH, WAGE_CHIP_ROW_ORDER, build_wage_chip)
