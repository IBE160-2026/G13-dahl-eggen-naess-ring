"""The `credit` slice's registrations into the kernel (AD-21, Story 7.1).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them. The
section takes order 50 (between `work`'s 40 and `year`'s 60). Story 7.1 adds the card:
`take_card` (now), `set_card_payment` (from the next bill, so it starts next month) and
`pay_card` (now); the bill, first in the `debt` slot (rule 1: after the unexpected
expense, before savings interest); the facts `has_card` and `card_minimum_missed_months`
(100-101, the slice's range 100-119); the `credit` view part; and the seed user
«nesten-18». The card offer message (M-070) comes through `phone`'s offer proposer, which
proposes every offer message of a due FR-18 row, so the slice has no proposer of its own.
Story 7.2 adds card use: `set_card_use` (now), the facts `card_use_on` and `card_limit`
(102-103), which `ledger.pay` reads through `ledger.card_use`, and the month summary's row
«Kortet ble avvist» (`hub_summary` order 100, after every other slice's rows).
Story 7.6 adds the card warning: its selection proposer (kind `card_warning`, order 100,
the slice's range from 100; the kind is first in `EVENT_ORDER`, so it takes the month's
event) and `answer_card_warning` (now). It adds no fact.
Story 7.4 adds family help: the effect kind `family_help` (`lists.yaml` names `credit`),
`ask_family` and `pay_family_loan` (both now), the family loan's instalment in the `debt`
slot (order 20, after the card bill: a bill short of money charges interest, a postponed
family instalment only stress), the facts `has_family_loan` (104) and
`family_instalment_postponed` (105), and the month summary's rows «Avdrag til mamma» (101)
and the postponed instalment's line (102).
Story 7.5 adds rule 8's crisis check: the fact `net_debt_excl_family` (120, which
`triggers.py`'s debt trigger reads), the opening recheck in the `crisis_recheck` slot
(order 10) and the view part `crisis` (the band and the skipped note).
Story 7.3 adds the consumer loan: `take_loan` and `pay_loan` (both now), its interest in the
`debt` slot at order 5 (before the card bill: every interest before any instalment or
bill, the spine's rule 1) and its instalment at order 30 (after the card bill and the
family loan's instalment), the fact `has_consumer_loan` (106, the derived flag), and the
month summary's row «Avdrag på forbrukslånet» (103). Its quote is the read-only
`GET /api/game/quote` in `credit/api.py`, which `main.py` mounts. Since Story 9.4 is on
main, the loan's next instalment is an upcoming cost (after every cost provider).
#422 adds the other upcoming costs (orders 50-59, in the `debt` step's order): the family
loan's next instalment (50), the consumer loan's (51, moved from 50), and the card as its
current balance (59, a balance row: FR-57 shows the card, not a forecast of its bill).
Story 7.7 adds the crisis month: its selection proposer (kind `crisis`, order 100; the kind is
first in `EVENT_ORDER`), `crisis_choice` (now), the kernel's first after-action hook (order
10: rule 8's money-in order and the recheck that ends a crisis), the fact `crisis_open`
(121, the crisis facts' range 121-129), which `pending`'s `crisis_step` row reads, and the
crisis step and its end screen in the view part `crisis` (`crisis_view.py`). It adds no
continue guard: `life`'s `choice_guard` (order 20) already refuses continue while `pending`
isn't `none`, so an open crisis gives `409 cannot_continue` with the reason `crisis_step`.
The crisis options other slices own (the sale, extra shifts, a job, the spending level, the
BSU withdrawal) are registered by those slices; `credit` collects them through the context.
It adds the seed user «i-gjeld».
Story 7.8 adds the payment plan (rule 15, FR-32b): `credit`'s own crisis option
`payment_plan` (in `crisis_month`, no registration), `pay_payment_plan` (now), the plan's
interest in the `debt` slot at order 6 (after the consumer loan's interest at 5, before the
card bill at 10) and its instalment at order 40 (after the consumer loan's at 30), the fact
`has_payment_plan` (107, the derived flag), the plan's next instalment as an upcoming cost
(52), the view part `payment_plan` (the bank's plan row, `plan_view.py`) and the month
summary's row «Avdrag på nedbetalingsplanen» (104).
#498 adds the fact `payment_plan_offered` (122, in the crisis facts' range after
`crisis_open`): the crisis step's own rule for offering the plan, which `explain`'s D20
reads instead of mirroring it.
#541 adds the fact `family_money_for_event` (108): the kroner family gave for the open
event this month, which `life` pays the event's card-payable cost with before the card.
"""

from app.features.credit.engine.bill import apply_card_bill
from app.features.credit.engine.card import (
    PayCardAction,
    SetCardPaymentAction,
    SetCardUseAction,
    TakeCardAction,
    apply_pay_card,
    apply_set_card_payment,
    apply_set_card_use,
    apply_take_card,
)
from app.features.credit.engine.crisis import apply_crisis_recheck, net_debt_excl_family
from app.features.credit.engine.crisis_month import (
    CrisisChoiceAction,
    after_crisis_action,
    apply_crisis_choice,
    crisis_open,
    payment_plan_offered,
    propose_crisis,
)
from app.features.credit.engine.crisis_view import CrisisPart, build_crisis
from app.features.credit.engine.facts import (
    card_limit,
    card_minimum_missed_months,
    card_use_on,
    has_card,
)
from app.features.credit.engine.family import (
    FAMILY_HELP,
    AskFamilyAction,
    FamilyHelpParams,
    PayFamilyLoanAction,
    apply_ask_family,
    apply_family_help,
    apply_family_instalment,
    apply_pay_family_loan,
    family_help_possible,
    family_instalment_postponed,
    family_money_for_event,
    has_family_loan,
)
from app.features.credit.engine.loan import (
    PayLoanAction,
    TakeLoanAction,
    apply_loan_instalment,
    apply_loan_interest,
    apply_pay_loan,
    apply_take_loan,
    has_consumer_loan,
)
from app.features.credit.engine.plan import (
    PayPaymentPlanAction,
    apply_pay_payment_plan,
    apply_plan_instalment,
    apply_plan_interest,
    has_payment_plan,
)
from app.features.credit.engine.plan_view import (
    PaymentPlanView,
    build_payment_plan,
    build_plan_instalment_row,
)
from app.features.credit.engine.section import CreditSection
from app.features.credit.engine.upcoming import (
    upcoming_card,
    upcoming_family,
    upcoming_loan,
    upcoming_plan,
)
from app.features.credit.engine.view import (
    CreditPart,
    build_credit,
    build_declined_row,
    build_instalment_row,
    build_loan_instalment_row,
    build_postponed_row,
)
from app.features.credit.engine.warning import (
    AnswerCardWarningAction,
    apply_answer_card_warning,
    propose_card_warning,
)
from app.features.credit.seeds import SCENARIOS
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.selection import CARD_WARNING, CRISIS
from app.shared.engine.view import HUB_SUMMARY

SECTION_ORDER = 50
CARD_BILL_ORDER = 10
HAS_CARD_FACT_ORDER = 100
MISSED_MONTHS_FACT_ORDER = 101
CARD_USE_FACT_ORDER = 102
CARD_LIMIT_FACT_ORDER = 103
DECLINED_ROW_ORDER = 100
CARD_WARNING_PROPOSER_ORDER = 100
FAMILY_INSTALMENT_ORDER = 20
HAS_FAMILY_LOAN_FACT_ORDER = 104
POSTPONED_FACT_ORDER = 105
INSTALMENT_ROW_ORDER = 101
POSTPONED_ROW_ORDER = 102
NET_DEBT_FACT_ORDER = 120
CRISIS_RECHECK_ORDER = 10
LOAN_INTEREST_ORDER = 5
LOAN_INSTALMENT_ORDER = 30
HAS_CONSUMER_LOAN_FACT_ORDER = 106
LOAN_INSTALMENT_ROW_ORDER = 103

# Story 9.4's upcoming costs (#422), after every cost provider and in the `debt` step's
# order: the family loan's instalment (20 there), the consumer loan's (30), then the card's
# balance row, which comes after the charges.
UPCOMING_FAMILY_ORDER = 50
UPCOMING_LOAN_ORDER = 51
UPCOMING_PLAN_ORDER = 52
UPCOMING_CARD_ORDER = 59

# Story 7.7's crisis month: its proposer (the slice's range from 100, as the card warning's),
# the after-action hook, and the fact in the crisis facts' range (121-129).
CRISIS_PROPOSER_ORDER = 100
CRISIS_HOOK_ORDER = 10
CRISIS_OPEN_FACT_ORDER = 121
# #498: the crisis step may offer the payment plan, after `crisis_open` in the same range.
PAYMENT_PLAN_OFFERED_FACT_ORDER = 122

# Story 7.8's payment plan: its interest after the consumer loan's (5) and before the card
# bill (10), its instalment after the consumer loan's (30), its fact after
# `has_consumer_loan` (106) and its month summary row after the consumer loan's (103).
PLAN_INTEREST_ORDER = 6
PLAN_INSTALMENT_ORDER = 40
HAS_PAYMENT_PLAN_FACT_ORDER = 107
# #541: family's money for the open event, which `life` pays the event's cost with first.
FAMILY_MONEY_FACT_ORDER = 108
PLAN_INSTALMENT_ROW_ORDER = 104


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("credit", CreditSection, SECTION_ORDER)
    builder.add_action(TakeCardAction, apply_take_card, starts_next_month=False)
    builder.add_action(SetCardPaymentAction, apply_set_card_payment, starts_next_month=True)
    builder.add_action(PayCardAction, apply_pay_card, starts_next_month=False)
    builder.add_action(SetCardUseAction, apply_set_card_use, starts_next_month=False)
    builder.add_action(AnswerCardWarningAction, apply_answer_card_warning, starts_next_month=False)
    builder.add_month_step("debt", CARD_BILL_ORDER, apply_card_bill)
    builder.add_month_step("debt", FAMILY_INSTALMENT_ORDER, apply_family_instalment)
    builder.add_action(AskFamilyAction, apply_ask_family, starts_next_month=False)
    builder.add_action(PayFamilyLoanAction, apply_pay_family_loan, starts_next_month=False)
    builder.add_effect_handler(
        FAMILY_HELP, FamilyHelpParams, family_help_possible, apply_family_help
    )
    builder.add_fact("has_family_loan", HAS_FAMILY_LOAN_FACT_ORDER, has_family_loan)
    builder.add_fact(
        "family_instalment_postponed", POSTPONED_FACT_ORDER, family_instalment_postponed
    )
    builder.add_fact("family_money_for_event", FAMILY_MONEY_FACT_ORDER, family_money_for_event)
    builder.add_row(HUB_SUMMARY, INSTALMENT_ROW_ORDER, build_instalment_row)
    builder.add_row(HUB_SUMMARY, POSTPONED_ROW_ORDER, build_postponed_row)
    builder.add_action(TakeLoanAction, apply_take_loan, starts_next_month=False)
    builder.add_action(PayLoanAction, apply_pay_loan, starts_next_month=False)
    builder.add_month_step("debt", LOAN_INTEREST_ORDER, apply_loan_interest)
    builder.add_month_step("debt", LOAN_INSTALMENT_ORDER, apply_loan_instalment)
    builder.add_fact("has_consumer_loan", HAS_CONSUMER_LOAN_FACT_ORDER, has_consumer_loan)
    builder.add_row(HUB_SUMMARY, LOAN_INSTALMENT_ROW_ORDER, build_loan_instalment_row)
    builder.add_upcoming_costs(UPCOMING_FAMILY_ORDER, upcoming_family)
    builder.add_upcoming_costs(UPCOMING_LOAN_ORDER, upcoming_loan)
    builder.add_upcoming_costs(UPCOMING_PLAN_ORDER, upcoming_plan)
    builder.add_upcoming_costs(UPCOMING_CARD_ORDER, upcoming_card)
    builder.add_fact("has_card", HAS_CARD_FACT_ORDER, has_card)
    builder.add_fact(
        "card_minimum_missed_months", MISSED_MONTHS_FACT_ORDER, card_minimum_missed_months
    )
    builder.add_fact("card_use_on", CARD_USE_FACT_ORDER, card_use_on)
    builder.add_fact("card_limit", CARD_LIMIT_FACT_ORDER, card_limit)
    builder.add_view_part("credit", CreditPart, build_credit)
    builder.add_row(HUB_SUMMARY, DECLINED_ROW_ORDER, build_declined_row)
    builder.add_selection_proposer(CARD_WARNING, CARD_WARNING_PROPOSER_ORDER, propose_card_warning)
    builder.add_fact("net_debt_excl_family", NET_DEBT_FACT_ORDER, net_debt_excl_family)
    builder.add_month_step("crisis_recheck", CRISIS_RECHECK_ORDER, apply_crisis_recheck)
    builder.add_view_part("crisis", CrisisPart, build_crisis)
    builder.add_selection_proposer(CRISIS, CRISIS_PROPOSER_ORDER, propose_crisis)
    builder.add_action(CrisisChoiceAction, apply_crisis_choice, starts_next_month=False)
    builder.add_after_action(CRISIS_HOOK_ORDER, after_crisis_action)
    builder.add_fact("crisis_open", CRISIS_OPEN_FACT_ORDER, crisis_open)
    builder.add_fact("payment_plan_offered", PAYMENT_PLAN_OFFERED_FACT_ORDER, payment_plan_offered)
    builder.add_action(PayPaymentPlanAction, apply_pay_payment_plan, starts_next_month=False)
    builder.add_month_step("debt", PLAN_INTEREST_ORDER, apply_plan_interest)
    builder.add_month_step("debt", PLAN_INSTALMENT_ORDER, apply_plan_instalment)
    builder.add_fact("has_payment_plan", HAS_PAYMENT_PLAN_FACT_ORDER, has_payment_plan)
    builder.add_view_part("payment_plan", PaymentPlanView, build_payment_plan)
    builder.add_row(HUB_SUMMARY, PLAN_INSTALMENT_ROW_ORDER, build_plan_instalment_row)
    for scenario in SCENARIOS:
        builder.add_seed_scenario(scenario)
