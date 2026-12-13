"""The `work` slice's registrations into the kernel (AD-21, Story 6.3).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them. The
income step is first in the `income` slot (Story 6.4's summer job and 6.7's one-off shifts
join it); the wage chip comes first under «Denne måneden», before money's spending (20) and
interest (30). The facts take 65-72.

Story 6.5 adds the tax step, first in the `tax` slot (rule 1: right after the income
step), the fact `tax_this_year`, which `money`'s December BSU step reads, the month
summary's tax row (5, before money's spending at 10) and the year end's tax line (5,
before money's BSU line at 10).

Story 6.4 adds the summer job: `take_job` takes it, the income step pays it, the derived
flag `has_summer_job` (72) holds its item, and July's note when it was cut or cancelled is
a line in the month summary (6, after the tax row).

Story 7.7 adds two crisis options (`engine/crisis.py`, `register_crisis_options`): extra
shifts (Story 6.6's effect `extra_shifts`) and taking a job (`crisis_take_job`), with the
provider at order 20.

Story 6.1 adds the month plan: the three plan actions (`plan_action=True`, so the pipeline
checks and raises `plan_version`), the `plan` view part (`/plan`) and the recap's «Planlagt»
row (40, after `phone`'s messages at 30).

Story 6.2 lives the plan: the `planned_activities` step (10, the slot's only step, before
the kernel's wellbeing step) applies or drops each placed activity, and the month
summary's «Kveldene i <måned>» row (40, after money's bills line at 30) lists what last
month's evenings cost. 6.1's fact `planned_costs` is gone: the view's after-the-plan copy
(`pipeline.apply_plan`) runs the step itself.

Story 6.6 adds hours requests, the employer's offers and extra shifts: the actions
`ask_hours`, `answer_work_offer` and `end_extra_shifts` (all from next month), the month
step `employer_offers` (20 in the `income` slot, after the income step, before the
selection step), two message proposers (31 the answer to an hours request, 32 the extra
shifts, after `phone`'s offers at 30) and the effect handler `extra_shifts`. No new fact.

Story 6.7 adds one-off shifts: the plan action `place_shift` (`plan_action=True`) and the
month step `one_off_shifts` (30 in the `income` slot, after `employer_offers`), which draws
the month's shifts. The income step pays them the month after. No new fact or proposer:
the shifts are the `work` slice's own draw (AD-6), so fact orders 73-79 and message
proposer orders 33-39 stay free.

Story 9.4 adds next month's tax as an upcoming cost (order 10, before `money`'s bills at 20):
`work`'s own income and tax steps for M + 1 run on a copy, so the listed tax is the tax
charged.

Story 9.5 adds the fact `activity_spend_this_year` (140): this game year's applied activity
cost by kind, which `explain`'s «Aktiviteter i år» in the bank reads, and
`activity_spend_last_year` (141): last year's total, shown in January.

#299 adds the facts `invitations_received` (142) and `invitations_applied` (143): the
playthrough's invitations in its lived months and how many had their activity applied,
which the playtest record reads (FR-50's CM-4 count); the `planned_activities` step stores
them per month.
"""

from app.features.work.engine.crisis import register_crisis_options
from app.features.work.engine.facts import (
    activity_card_declined,
    activity_spend_last_year,
    activity_spend_this_year,
    average_wage_3m,
    has_full_time_job,
    has_job,
    has_summer_job,
    invitations_applied,
    invitations_received,
    steady_monthly_wage,
    tax_this_year,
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
from app.features.work.engine.live import apply_planned_activities
from app.features.work.engine.offers import (
    EXTRA_SHIFTS,
    AnswerWorkOfferAction,
    AskHoursAction,
    EndExtraShiftsAction,
    ExtraShiftsParams,
    apply_answer_work_offer,
    apply_ask_hours,
    apply_employer_offers,
    apply_end_extra_shifts,
    apply_extra_shifts,
    extra_shifts_possible,
    propose_extra_shifts,
    propose_hours_answer,
)
from app.features.work.engine.plan import (
    PlaceActivityAction,
    RemoveActivityAction,
    RepeatPlanAction,
    apply_place_activity,
    apply_remove_activity,
    apply_repeat_plan,
)
from app.features.work.engine.plan_view import (
    PlanPart,
    build_evenings_row,
    build_plan,
    build_plan_row,
)
from app.features.work.engine.section import WorkSection
from app.features.work.engine.shifts import (
    PlaceShiftAction,
    apply_one_off_shifts,
    apply_place_shift,
)
from app.features.work.engine.tax import apply_tax
from app.features.work.engine.upcoming import upcoming_tax
from app.features.work.engine.view import (
    JobPart,
    build_job,
    build_summer_row,
    build_tax_row,
    build_tax_year_row,
    build_wage_chip,
)
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.view import HUB_MONTH, HUB_SUMMARY, RECAP_FACTS, YEAR_END_MONEY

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
# Story 6.5: tax.
TAX_ORDER = 10
TAX_THIS_YEAR_FACT_ORDER = 71
TAX_ROW_ORDER = 5
TAX_YEAR_ROW_ORDER = 5
# Story 6.4: the summer job.
HAS_SUMMER_JOB_FACT_ORDER = 72
SUMMER_ROW_ORDER = 6
# Story 6.1: the month plan.
PLAN_ROW_ORDER = 40
# Story 6.2: living the plan.
PLANNED_ACTIVITIES_ORDER = 10
EVENINGS_ROW_ORDER = 40
# Story 6.6: hours offers and extra shifts.
EMPLOYER_OFFERS_ORDER = 20
HOURS_ANSWER_PROPOSER_ORDER = 31
EXTRA_SHIFTS_PROPOSER_ORDER = 32
# Story 6.7: one-off shifts.
ONE_OFF_SHIFTS_ORDER = 30
# Story 9.4: next month's tax, first of the upcoming costs.
UPCOMING_TAX_ORDER = 10
# Story 9.5: this year's activity spend, read by `explain` (FR-57).
ACTIVITY_SPEND_FACT_ORDER = 140
# Story 9.5: last year's activity spend, shown in January (a fact has one name per order).
ACTIVITY_SPEND_LAST_YEAR_FACT_ORDER = 141
# #299: the invitations received and applied, read by the playtest record (FR-50, CM-4).
INVITATIONS_RECEIVED_FACT_ORDER = 142
INVITATIONS_APPLIED_FACT_ORDER = 143
# #411: the card declined an activity of the lived month, read by `credit`'s summary row.
ACTIVITY_CARD_DECLINED_FACT_ORDER = 144


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("work", WorkSection, SECTION_ORDER)
    builder.add_action(TakeJobAction, apply_take_job, starts_next_month=True)
    builder.add_action(QuitJobAction, apply_quit_job, starts_next_month=True)
    builder.add_action(
        PlaceActivityAction, apply_place_activity, starts_next_month=False, plan_action=True
    )
    builder.add_action(
        RemoveActivityAction, apply_remove_activity, starts_next_month=False, plan_action=True
    )
    builder.add_action(
        RepeatPlanAction, apply_repeat_plan, starts_next_month=False, plan_action=True
    )
    builder.add_action(
        PlaceShiftAction, apply_place_shift, starts_next_month=False, plan_action=True
    )
    # The handler refuses asking in month 60, so month 60 doesn't list it (#505).
    builder.add_action(
        AskHoursAction, apply_ask_hours, starts_next_month=True, refused_in_last_month=True
    )
    builder.add_action(AnswerWorkOfferAction, apply_answer_work_offer, starts_next_month=True)
    builder.add_action(EndExtraShiftsAction, apply_end_extra_shifts, starts_next_month=True)
    builder.add_month_step("income", INCOME_ORDER, apply_income)
    builder.add_month_step("income", EMPLOYER_OFFERS_ORDER, apply_employer_offers)
    builder.add_month_step("income", ONE_OFF_SHIFTS_ORDER, apply_one_off_shifts)
    builder.add_selection_proposer("message", HOURS_ANSWER_PROPOSER_ORDER, propose_hours_answer)
    builder.add_selection_proposer("message", EXTRA_SHIFTS_PROPOSER_ORDER, propose_extra_shifts)
    builder.add_effect_handler(
        EXTRA_SHIFTS, ExtraShiftsParams, extra_shifts_possible, apply_extra_shifts
    )
    builder.add_month_step("tax", TAX_ORDER, apply_tax)
    builder.add_month_step("planned_activities", PLANNED_ACTIVITIES_ORDER, apply_planned_activities)
    builder.add_fact("has_job", HAS_JOB_FACT_ORDER, has_job)
    builder.add_fact("has_full_time_job", HAS_FULL_TIME_JOB_FACT_ORDER, has_full_time_job)
    builder.add_fact("wage_after_tax", WAGE_AFTER_TAX_FACT_ORDER, wage_after_tax)
    builder.add_fact("weekly_work_hours", WEEKLY_WORK_HOURS_FACT_ORDER, weekly_work_hours)
    builder.add_fact("average_wage_3m", AVERAGE_WAGE_FACT_ORDER, average_wage_3m)
    builder.add_fact("steady_monthly_wage", STEADY_WAGE_FACT_ORDER, steady_monthly_wage)
    builder.add_fact("tax_this_year", TAX_THIS_YEAR_FACT_ORDER, tax_this_year)
    builder.add_fact("has_summer_job", HAS_SUMMER_JOB_FACT_ORDER, has_summer_job)
    builder.add_fact(
        "activity_spend_this_year", ACTIVITY_SPEND_FACT_ORDER, activity_spend_this_year
    )
    builder.add_fact(
        "activity_spend_last_year", ACTIVITY_SPEND_LAST_YEAR_FACT_ORDER, activity_spend_last_year
    )
    builder.add_fact("invitations_received", INVITATIONS_RECEIVED_FACT_ORDER, invitations_received)
    builder.add_fact("invitations_applied", INVITATIONS_APPLIED_FACT_ORDER, invitations_applied)
    builder.add_fact(
        "activity_card_declined", ACTIVITY_CARD_DECLINED_FACT_ORDER, activity_card_declined
    )
    builder.add_view_part("job", JobPart, build_job)
    builder.add_view_part("plan", PlanPart, build_plan)
    builder.add_row(HUB_MONTH, WAGE_CHIP_ROW_ORDER, build_wage_chip)
    builder.add_row(HUB_SUMMARY, TAX_ROW_ORDER, build_tax_row)
    builder.add_row(HUB_SUMMARY, SUMMER_ROW_ORDER, build_summer_row)
    builder.add_row(HUB_SUMMARY, EVENINGS_ROW_ORDER, build_evenings_row)
    builder.add_row(YEAR_END_MONEY, TAX_YEAR_ROW_ORDER, build_tax_year_row)
    builder.add_row(RECAP_FACTS, PLAN_ROW_ORDER, build_plan_row)
    builder.add_upcoming_costs(UPCOMING_TAX_ORDER, upcoming_tax)
    register_crisis_options(builder)
