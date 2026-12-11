"""The `credit` slice's registrations into the kernel (AD-21, Story 7.1).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them. The
section takes order 50 (between `work`'s 40 and `year`'s 60). Story 7.1 adds the card:
`take_card` (now), `set_card_payment` (from the next bill, so it starts next month) and
`pay_card` (now); the bill, first in the `debt` slot (rule 1: after the unexpected
expense, before savings interest); the facts `has_card` and `card_minimum_missed_months`
(100-101, the slice's range 100-119); the `credit` view part; and the seed user
«nesten-18». The card offer message (M-070) comes through `phone`'s offer proposer, which
proposes every offer message of a due FR-18 row, so the slice has no proposer of its own.
"""

from app.features.credit.engine.bill import apply_card_bill
from app.features.credit.engine.card import (
    PayCardAction,
    SetCardPaymentAction,
    TakeCardAction,
    apply_pay_card,
    apply_set_card_payment,
    apply_take_card,
)
from app.features.credit.engine.facts import card_minimum_missed_months, has_card
from app.features.credit.engine.section import CreditSection
from app.features.credit.engine.view import CreditPart, build_credit
from app.features.credit.seeds import SCENARIOS
from app.shared.engine.kernel import KernelBuilder

SECTION_ORDER = 50
CARD_BILL_ORDER = 10
HAS_CARD_FACT_ORDER = 100
MISSED_MONTHS_FACT_ORDER = 101


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("credit", CreditSection, SECTION_ORDER)
    builder.add_action(TakeCardAction, apply_take_card, starts_next_month=False)
    builder.add_action(SetCardPaymentAction, apply_set_card_payment, starts_next_month=True)
    builder.add_action(PayCardAction, apply_pay_card, starts_next_month=False)
    builder.add_month_step("debt", CARD_BILL_ORDER, apply_card_bill)
    builder.add_fact("has_card", HAS_CARD_FACT_ORDER, has_card)
    builder.add_fact(
        "card_minimum_missed_months", MISSED_MONTHS_FACT_ORDER, card_minimum_missed_months
    )
    builder.add_view_part("credit", CreditPart, build_credit)
    for scenario in SCENARIOS:
        builder.add_seed_scenario(scenario)
