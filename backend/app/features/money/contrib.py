"""The `money` slice's registrations into the kernel (AD-21, Stories 3.1-3.5 and 6.3).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them.

Story 9.4 adds two upcoming-cost providers (FR-57): the bills from 18 at 20 (after `work`'s
tax at 10, before `belongings`' moped at 30) and the everyday costs at 40. 50-59 are left
for `credit`.

Story 7.7 adds two crisis options (`engine/crisis.py`, `register_crisis_options`): lowering
the spending level and withdrawing the BSU, with their effect handlers
(`crisis_lower_spending`, `crisis_withdraw_bsu`) and the provider at order 30.
"""

from app.features.money.engine.bsu import (
    BsuDepositAction,
    BsuWithdrawAction,
    apply_bsu_deposit,
    apply_bsu_interest,
    apply_bsu_withdraw,
    apply_december_bsu,
    bsu_closed,
    bsu_deposited_this_year,
    has_bsu,
)
from app.features.money.engine.costs import apply_everyday_costs, apply_fixed_costs, own_bills
from app.features.money.engine.crisis import register_crisis_options
from app.features.money.engine.interest import apply_savings_interest
from app.features.money.engine.section import MoneySection
from app.features.money.engine.spending import (
    SetSpendingLevelAction,
    apply_set_spending_level,
    apply_spending,
    provide_next_spending_level,
    provide_spending_level,
    provide_spending_this_month,
)
from app.features.money.engine.transfer import TransferAction, apply_transfer
from app.features.money.engine.unexpected import apply_unexpected_expense
from app.features.money.engine.upcoming import upcoming_bills, upcoming_everyday_costs
from app.features.money.engine.view import (
    BankPart,
    build_bank,
    build_bills_row,
    build_costs_row,
    build_cover_row,
    build_deduction_row,
    build_interest_chip,
    build_spending_chip,
    build_spending_row,
    build_unexpected_row,
)
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.view import HUB_MONTH, HUB_SUMMARY, YEAR_END_MONEY

SECTION_ORDER = 30
SAVINGS_INTEREST_ORDER = 10
BSU_INTEREST_ORDER = 20
DECEMBER_BSU_ORDER = 10
INTEREST_CHIP_ROW_ORDER = 30
DEDUCTION_ROW_ORDER = 10
HAS_BSU_FACT_ORDER = 50
BSU_CLOSED_FACT_ORDER = 51
BSU_DEPOSITED_FACT_ORDER = 52
# Story 3.3: the bills from 18 in `fixed_costs` (belongings' moped costs follow at 20),
# the everyday costs then the spending in `everyday_costs`, three facts and the month
# summary's rows.
FIXED_COSTS_ORDER = 10
EVERYDAY_COSTS_ORDER = 10
SPENDING_ORDER = 20
SPENDING_LEVEL_FACT_ORDER = 53
SPENDING_THIS_MONTH_FACT_ORDER = 54
OWN_BILLS_FACT_ORDER = 55
SPENDING_ROW_ORDER = 10
COSTS_ROW_ORDER = 20
# Story 3.4: the automatic transfers from savings, between the costs and the bills line.
COVER_ROW_ORDER = 25
BILLS_ROW_ORDER = 30
# Story 3.5: the year's unexpected expense in its slot (rule 1), and its summary row
# between the costs and the automatic transfers.
UNEXPECTED_EXPENSE_ORDER = 10
UNEXPECTED_ROW_ORDER = 22
# Story 6.3: the spending chip under «Denne måneden», after work's wage chip (10) and before
# the interest chip (30), and the level next month spends at, which the job view reads.
SPENDING_CHIP_ROW_ORDER = 20
NEXT_SPENDING_LEVEL_FACT_ORDER = 56
# Story 9.4: next month's known costs.
UPCOMING_BILLS_ORDER = 20
UPCOMING_EVERYDAY_COSTS_ORDER = 40


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("money", MoneySection, SECTION_ORDER)
    builder.add_action(TransferAction, apply_transfer, starts_next_month=False)
    builder.add_action(BsuDepositAction, apply_bsu_deposit, starts_next_month=False)
    builder.add_action(BsuWithdrawAction, apply_bsu_withdraw, starts_next_month=False)
    builder.add_action(SetSpendingLevelAction, apply_set_spending_level, starts_next_month=True)
    builder.add_month_step("fixed_costs", FIXED_COSTS_ORDER, apply_fixed_costs)
    builder.add_month_step("everyday_costs", EVERYDAY_COSTS_ORDER, apply_everyday_costs)
    builder.add_month_step("everyday_costs", SPENDING_ORDER, apply_spending)
    builder.add_month_step("unexpected_expense", UNEXPECTED_EXPENSE_ORDER, apply_unexpected_expense)
    builder.add_month_step("savings_interest", SAVINGS_INTEREST_ORDER, apply_savings_interest)
    builder.add_month_step("savings_interest", BSU_INTEREST_ORDER, apply_bsu_interest)
    builder.add_month_step("december_bsu", DECEMBER_BSU_ORDER, apply_december_bsu)
    builder.add_fact("has_bsu", HAS_BSU_FACT_ORDER, has_bsu)
    builder.add_fact("bsu_closed", BSU_CLOSED_FACT_ORDER, bsu_closed)
    builder.add_fact("bsu_deposited_this_year", BSU_DEPOSITED_FACT_ORDER, bsu_deposited_this_year)
    builder.add_fact("spending_level", SPENDING_LEVEL_FACT_ORDER, provide_spending_level)
    builder.add_fact(
        "spending_this_month", SPENDING_THIS_MONTH_FACT_ORDER, provide_spending_this_month
    )
    builder.add_fact("own_bills", OWN_BILLS_FACT_ORDER, own_bills)
    builder.add_fact(
        "next_spending_level", NEXT_SPENDING_LEVEL_FACT_ORDER, provide_next_spending_level
    )
    builder.add_view_part("bank", BankPart, build_bank)
    builder.add_row(HUB_MONTH, SPENDING_CHIP_ROW_ORDER, build_spending_chip)
    builder.add_row(HUB_MONTH, INTEREST_CHIP_ROW_ORDER, build_interest_chip)
    builder.add_row(HUB_SUMMARY, SPENDING_ROW_ORDER, build_spending_row)
    builder.add_row(HUB_SUMMARY, COSTS_ROW_ORDER, build_costs_row)
    builder.add_row(HUB_SUMMARY, UNEXPECTED_ROW_ORDER, build_unexpected_row)
    builder.add_row(HUB_SUMMARY, COVER_ROW_ORDER, build_cover_row)
    builder.add_row(HUB_SUMMARY, BILLS_ROW_ORDER, build_bills_row)
    builder.add_row(YEAR_END_MONEY, DEDUCTION_ROW_ORDER, build_deduction_row)
    builder.add_upcoming_costs(UPCOMING_BILLS_ORDER, upcoming_bills)
    builder.add_upcoming_costs(UPCOMING_EVERYDAY_COSTS_ORDER, upcoming_everyday_costs)
    register_crisis_options(builder)
