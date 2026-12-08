"""The `money` slice's registrations into the kernel (AD-21, Story 3.1).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them.
"""

from app.features.money.engine.interest import apply_savings_interest
from app.features.money.engine.section import MoneySection
from app.features.money.engine.transfer import TransferAction, apply_transfer
from app.features.money.engine.view import BankPart, build_bank, build_interest_chip
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.view import HUB_MONTH

SECTION_ORDER = 30
SAVINGS_INTEREST_ORDER = 10
INTEREST_CHIP_ROW_ORDER = 30


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("money", MoneySection, SECTION_ORDER)
    builder.add_action(TransferAction, apply_transfer, starts_next_month=False)
    builder.add_month_step("savings_interest", SAVINGS_INTEREST_ORDER, apply_savings_interest)
    builder.add_view_part("bank", BankPart, build_bank)
    builder.add_row(HUB_MONTH, INTEREST_CHIP_ROW_ORDER, build_interest_chip)
