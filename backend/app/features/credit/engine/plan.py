"""The payment plan (rule 15, rule 4, FR-32b, FR-45, worked example 12, Story 7.8). Pure.

**The option.** `payment_plan` is `credit`'s own crisis option «Del opp hele kortgjelden»
(`crisis_option`), after `withdraw_bsu` in the fixed list. It is possible while the card
owes something and no plan runs. It lands in month M + 1, the first instalment (FR-32b:
an option «with a later effect»), so it is hidden in month 60. Taking it uses a crisis step
and makes no choice record, as every crisis step (Story 7.7).

**Taking it** (`start_plan`): the whole card balance moves to the ledger's `payment_plan`
(`ledger.move_debt`, `internal/transfer` under `system:payment_plan`, entry `card →
payment_plan`) with the card's cause parts, so FR-39's interest per choice still traces.
The card's overdue amount and missed months go to 0 (rule 8: the missed-minimum trigger
counts as solved once the balance moves into a plan), the card is marked `paid_down` (A-21,
#414: it is at 0 outside a bill), and card use goes off: the card is
blocked while the plan runs (`set_card_use{on: true}` is refused `card_blocked`). The plan
is stored as a `PaymentPlan`, its payment rule 4's annuity over config's
`payment_plan_term` at the card's yearly rate / 12 (worked example 12: 10 000 kr gives
939 × 11 + 935 = 11 264 kr, 1 264 kr in interest).

**Each month** from M + 1 (rule 4), as the consumer loan's: the `debt` slot first charges
the plan's interest (`interest/charged`, `system:payment_plan_interest`, order 6, after the
consumer loan's interest and before the card bill), and later the instalment (order 40, the
last of the slot) by the ledger row `payment_plan_instalment` under `system:payment_plan`:
covered from savings, then charged even below 0 (FR-45). The instalment is the payment, or
the whole balance after interest in the term's last month or when that is at most the
payment. Each month is stored as a `PlanMonth`. When nothing is left the plan ends, and the
card is no longer blocked.

**Month 60 ends it** (rule 13): only months M + 1 to 60 charge an instalment, so a plan
taken in months 49-59 has `months_by_last` = 60 − M of its term's instalments, and what is
left at 20 is debt. The option's note and the end screen name those months and add that the
rest becomes debt (`plan.rest`); «Avdrag igjen» (`instalments_left`) counts none past 60.
The term and the payment stay the 12-month annuity.

**Paying off early** `pay_payment_plan{amount}` (a money action, FR-45): `wrong_step`,
`no_payment_plan`, then `amount_not_whole`, `amount_not_positive` and `amount_out_of_range`
above the lower of what is left and what the current account and savings hold. It pays at
once with no fee by row `payment_plan` (`system:payment_plan`); the payment stays, so the
plan ends sooner, and nothing left ends it.

**What is left each month** (`left_each_month`, the option's note): the open month's
`wage_after_tax` less the month's booked `out/costs` and the next instalments of the
consumer loan (`loan.next_instalment`) and the family loan (its first stored instalment),
as next month's debt step charges them (#468), never below 0. Spending is left out: it is
a share of what is left (rule 16).

**Facts:** `has_payment_plan` (order 107), the derived flag content reads, and
`payment_plan_offered` (order 122, #498, in `crisis_month`): a crisis is open and this
option is possible and lands by month 60, the engine's part of the step's offer, which
`explain`'s D20 reads. Not a derived flag: content doesn't read it.
"""

from collections.abc import Mapping
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, StrictFloat, StrictInt

from app.features.credit.engine.card import (
    _whole,
    card_balance,
    credit_section,
    marked_paid_down,
)
from app.features.credit.engine.loan import (
    MONTHS_PER_YEAR,
    annuity_payment,
    instalment_due,
    instalments_by_last,
    loan_interest,
    loan_left,
)
from app.features.credit.engine.loan import next_instalment as next_loan_instalment
from app.features.credit.engine.section import PaymentPlan, PlanMonth
from app.shared.engine import ledger
from app.shared.engine.actions import ActionModel
from app.shared.engine.content_model import ConfigVersion
from app.shared.engine.context import KernelContext
from app.shared.engine.crisis_options import CrisisOption
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import LAST_MONTH, GameCore, section, with_section

# The system causes of the plan's money (AD-9): its interest, and the move of the card
# balance into it, its instalments and its early payoff.
PLAN_INTEREST_CAUSE = ledger.system_cause("payment_plan_interest")
PLAN_CAUSE = ledger.system_cause("payment_plan")
# The early payoff's smallest amount and step, in kroner (UX-DR44).
PAYOFF_MIN = 1
PAYOFF_STEP = 1


class PayPaymentPlanAction(ActionModel):
    """Pay `amount` kroner of the payment plan back now."""

    type: Literal["pay_payment_plan"]
    amount: StrictInt | StrictFloat


# --- the rules ---------------------------------------------------------------------------------


def plan_rate(config: ConfigVersion) -> Decimal:
    """`r`: the card's yearly rate / 12, exact (rule 15: the plan runs at the card's rate)."""
    return config.figures.card_interest_rate.value / MONTHS_PER_YEAR


def plan_payment(config: ConfigVersion, amount: int) -> int:
    """The plan's monthly payment for `amount` kroner over config's term (rule 4), at least
    1 kr: a card balance of a few kroner rounds the annuity down to 0, and an instalment of 0
    would never pay the plan."""
    payment = annuity_payment(amount, config.figures.payment_plan_term.value, plan_rate(config))
    return max(payment, 1)


def plan_left(state: BaseModel) -> int:
    """What is left of the payment plan, in kroner (the ledger's balance)."""
    return section(state, LedgerSection).payment_plan.amount


def has_payment_plan(state: BaseModel) -> bool:
    """`has_payment_plan`: a payment plan is running (the card is blocked)."""
    return credit_section(state).plan is not None


def is_last(plan: PaymentPlan, month: int) -> bool:
    """Whether `month`'s instalment is the term's last: a plan taken in month M over n
    months has its instalments in M+1 to M+n."""
    return month >= plan.taken_month + plan.term


def months_by_last(taken_month: int, term: int) -> int:
    """The instalments a plan taken in `taken_month` charges by month 60 (rule 13): its
    term, or fewer when the life ends first."""
    return max(min(term, LAST_MONTH - taken_month), 0)


def next_instalment(state: BaseModel, config: ConfigVersion, plan: PaymentPlan) -> int:
    """The instalment the next month's debt step will charge if nothing is paid early
    before then. The bank's «Neste avdrag» and next month's upcoming costs both read it."""
    month = section(state, GameCore).current_month + 1
    left = plan_left(state)
    after = left + loan_interest(left, plan_rate(config))
    return instalment_due(after, plan.payment, is_last(plan, month))


def instalments_left(state: BaseModel, config: ConfigVersion, plan: PaymentPlan) -> int:
    """How many instalments are left: the months until nothing is left, paying the payment
    each month and the rest in the term's last, but none after month 60 (rule 13: what is
    left then is debt). The consumer loan's count is the same function (#467)."""
    return instalments_by_last(
        section(state, GameCore).current_month,
        plan_left(state),
        plan_rate(config),
        plan.payment,
        plan.taken_month + plan.term,
    )


def loan_instalments(state: BaseModel, config: ConfigVersion) -> int:
    """The consumer loan's and the family loan's next instalments, as next month's debt
    step charges them (0 for a loan not running)."""
    credit = credit_section(state)
    total = 0
    if credit.loan is not None and loan_left(state) > 0:
        total += next_loan_instalment(state, config, credit.loan)
    if credit.family_loan is not None and credit.family_loan.instalments:
        total += credit.family_loan.instalments[0]
    return total


def left_each_month(state: BaseModel, facts: Mapping[str, object], config: ConfigVersion) -> int:
    """What the player has left each month (see the module's «What is left each month»)."""
    wage = facts.get("wage_after_tax")
    costs = section(state, LedgerSection).totals.get("out", {}).get("costs", 0)
    paid = (wage if isinstance(wage, int) else 0) - costs - loan_instalments(state, config)
    return max(paid, 0)


# --- the crisis option -------------------------------------------------------------------------


def crisis_option(state: BaseModel, month: int) -> CrisisOption:
    """«Del opp hele kortgjelden»: possible while the card owes something and no plan runs;
    it lands with the first instalment, the month after."""
    possible = card_balance(state) > 0 and credit_section(state).plan is None
    return CrisisOption(id="payment_plan", possible=possible, lands_month=month + 1)


def start_plan[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The whole card balance into a payment plan (see the module's «Taking it»). The caller
    has checked that the option is possible."""
    amount = card_balance(state)
    state = ledger.move_debt(state, amount, source="card", target="payment_plan", cause=PLAN_CAUSE)
    credit = credit_section(state)
    update: dict[str, object] = {
        "plan": PaymentPlan(
            taken_month=month,
            amount=amount,
            term=ctx.config.figures.payment_plan_term.value,
            payment=plan_payment(ctx.config, amount),
        )
    }
    if credit.card is not None:
        card = credit.card.model_copy(update={"overdue": 0, "missed_months": 0, "use_on": False})
        update["card"] = marked_paid_down(state, card)
    return with_section(state, credit.model_copy(update=update))


# --- the debt steps ----------------------------------------------------------------------------


def _due(state: BaseModel, month: int) -> PaymentPlan | None:
    """The plan when `month`'s debt step charges it: taken before `month`, with something
    left."""
    plan = credit_section(state).plan
    if plan is None or plan.taken_month >= month or plan_left(state) <= 0:
        return None
    return plan


def _recorded[S: BaseModel](state: S, month: int, *, interest: int = 0, instalment: int = 0) -> S:
    """`month`'s `PlanMonth` with `interest` or `instalment` added (one record a month)."""
    credit = credit_section(state)
    old = next((record for record in credit.plan_months if record.month == month), None)
    record = PlanMonth(
        month=month,
        interest=(old.interest if old else 0) + interest,
        instalment=(old.instalment if old else 0) + instalment,
    )
    months = tuple(r for r in credit.plan_months if r.month != month) + (record,)
    return with_section(state, credit.model_copy(update={"plan_months": months}))


def _ended[S: BaseModel](state: S) -> S:
    """The plan gone once nothing is left of it, which unblocks the card."""
    if plan_left(state) > 0:
        return state
    return with_section(state, credit_section(state).model_copy(update={"plan": None}))


def apply_plan_interest[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The plan's interest for `month` (rule 4): the balance × the monthly rate, raising
    what is owed, before any instalment or bill."""
    if _due(state, month) is None:
        return state
    interest = loan_interest(plan_left(state), plan_rate(ctx.config))
    if interest:
        state = ledger.charge_interest(
            state, interest, debt="payment_plan", cause=PLAN_INTEREST_CAUSE
        )
    return _recorded(state, month, interest=interest)


def apply_plan_instalment[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The plan's instalment for `month` (rule 4, FR-45): always charged, even below 0.
    Nothing left ends the plan."""
    plan = _due(state, month)
    if plan is None:
        return state
    due = instalment_due(plan_left(state), plan.payment, is_last(plan, month))
    state = ledger.pay(
        state,
        due,
        cause=PLAN_CAUSE,
        flow_class="internal",
        part="transfer",
        row="payment_plan_instalment",
    )
    state = _recorded(state, month, instalment=due)
    return _ended(state)


# --- paying off early ----------------------------------------------------------------------------


def payoff_max(state: BaseModel) -> int:
    """The most an early payoff can be: the lower of what is left and what the current
    account and savings hold (FR-45, #123)."""
    return min(plan_left(state), ledger.money_for_choices(state))


def apply_pay_payment_plan[S: BaseModel](
    state: S, action: PayPaymentPlanAction, ctx: KernelContext
) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    if credit_section(state).plan is None:
        raise ActionRefused("no_payment_plan")
    amount = _whole(action.amount)
    if amount > payoff_max(state):
        raise ActionRefused("amount_out_of_range")

    state = ledger.pay(
        state,
        amount,
        cause=PLAN_CAUSE,
        flow_class="internal",
        part="transfer",
        row="payment_plan",
    )
    return _ended(state)
