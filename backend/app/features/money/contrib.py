"""The `money` slice's registrations into the kernel (AD-21, Stories 3.1 and 3.2).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them.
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
from app.features.money.engine.interest import apply_savings_interest
from app.features.money.engine.section import MoneySection
from app.features.money.engine.transfer import TransferAction, apply_transfer
from app.features.money.engine.view import (
    BankPart,
    build_bank,
    build_deduction_row,
    build_interest_chip,
)
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.view import HUB_MONTH, YEAR_END_MONEY

SECTION_ORDER = 30
SAVINGS_INTEREST_ORDER = 10
BSU_INTEREST_ORDER = 20
DECEMBER_BSU_ORDER = 10
INTEREST_CHIP_ROW_ORDER = 30
DEDUCTION_ROW_ORDER = 10
HAS_BSU_FACT_ORDER = 50
BSU_CLOSED_FACT_ORDER = 51
BSU_DEPOSITED_FACT_ORDER = 52


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("money", MoneySection, SECTION_ORDER)
    builder.add_action(TransferAction, apply_transfer, starts_next_month=False)
    builder.add_action(BsuDepositAction, apply_bsu_deposit, starts_next_month=False)
    builder.add_action(BsuWithdrawAction, apply_bsu_withdraw, starts_next_month=False)
    builder.add_month_step("savings_interest", SAVINGS_INTEREST_ORDER, apply_savings_interest)
    builder.add_month_step("savings_interest", BSU_INTEREST_ORDER, apply_bsu_interest)
    builder.add_month_step("december_bsu", DECEMBER_BSU_ORDER, apply_december_bsu)
    builder.add_fact("has_bsu", HAS_BSU_FACT_ORDER, has_bsu)
    builder.add_fact("bsu_closed", BSU_CLOSED_FACT_ORDER, bsu_closed)
    builder.add_fact("bsu_deposited_this_year", BSU_DEPOSITED_FACT_ORDER, bsu_deposited_this_year)
    builder.add_view_part("bank", BankPart, build_bank)
    builder.add_row(HUB_MONTH, INTEREST_CHIP_ROW_ORDER, build_interest_chip)
    builder.add_row(YEAR_END_MONEY, DEDUCTION_ROW_ORDER, build_deduction_row)
