"""The view part `payment_plan` and the plan's month summary row (AD-13, FR-32b, FR-45,
UX-DR24, UX-DR44, rule 15, Story 7.8). Pure.

The part is null with no playthrough or no plan running. With one it is the bank's plan
row on `/penger`: the name and sub line (the card is blocked until the plan is paid), what
is left as a signed amount, the rows «Rente per år» (the card's yearly rate), «Neste
avdrag» (the next instalment: the payment, or what is left with its interest when that is
less or it is the term's last) and «Avdrag igjen», then «Rente denne måneden» (the open
month's interest, 0 kr with none), and the early payoff's range: 1 kr to the lower of what
is left and what the accounts hold, locked with «Du har ingen penger å betale med.» or the
turn lock. In the last month, or once the life is over, no instalment comes, so «Neste
avdrag» and «Avdrag igjen» are left out (what is left is debt at 20, rule 13).

It is its own part, not a field of `credit`, so this module and `view.py` don't import
each other (`view.py` is the card's and the loans' part); the name `plan` is `work`'s
evening plan.

`build_plan_instalment_row` is the month summary's row «Avdrag på nedbetalingsplanen» with
the instalment the open month charged: a move from the accounts to the plan, unsigned and
muted like the other move rows.
"""

from pydantic import BaseModel

from app.features.credit.engine.card import credit_section
from app.features.credit.engine.plan import (
    PAYOFF_MIN,
    PAYOFF_STEP,
    instalments_left,
    next_instalment,
    payoff_max,
    plan_left,
)
from app.features.credit.engine.section import PaymentPlan
from app.features.credit.engine.view import (
    CREDIT_TEXTS,
    RANGE_ERROR,
    RANGE_HINT,
    CardRowView,
    ExtraPaymentView,
    _range,
)
from app.shared.engine import ledger
from app.shared.engine.content_model import ConfigVersion, LibraryVersion
from app.shared.engine.context import ViewContext
from app.shared.engine.format import format_kroner, format_percent, format_signed_kroner, render
from app.shared.engine.state import LAST_MONTH, GameCore, section
from app.shared.engine.view import MonthSummaryRow

# The month summary's payment-plan row (Story 7.8).
PLAN_INSTALMENT_ROW_ID = "credit.plan_instalment"
PLAN_LOCKED_ENDED = "Spillet er avsluttet, så du kan ikke betale ned planen."
PLAN_LOCKED_SETUP = "Du kan betale ned planen når oppstarten er ferdig."


class PaymentPlanView(BaseModel):
    """The payment plan running in the bank (rule 15, FR-45, Story 7.8)."""

    # «Nedbetalingsplan».
    name: str
    # The card is blocked until the plan is paid.
    sub: str
    # What is left, raw kroner, and as a signed amount («−9 314 kr»).
    left: int
    left_text: str
    # «Rente per år», «Neste avdrag», «Avdrag igjen» and «Rente denne måneden».
    rows: list[CardRowView]
    # «Betal ned planen».
    payoff_label: str
    payoff: ExtraPaymentView


def _text(library: LibraryVersion, key: str) -> str:
    return render(library.text(CREDIT_TEXTS, key).text, {})


def _plan_month(state: BaseModel, month: int) -> tuple[int, int]:
    """The open month's plan interest and instalment (0 and 0 with none)."""
    record = next((r for r in credit_section(state).plan_months if r.month == month), None)
    return (record.interest, record.instalment) if record is not None else (0, 0)


def _turn_lock(state: BaseModel, vctx: ViewContext) -> str | None:
    if section(state, GameCore).status != "active":
        return PLAN_LOCKED_ENDED
    if not vctx.facts["gift_done"]:
        return PLAN_LOCKED_SETUP
    return None


def _plan(
    state: BaseModel,
    vctx: ViewContext,
    library: LibraryVersion,
    config: ConfigVersion,
    plan: PaymentPlan,
) -> PaymentPlanView:
    left = plan_left(state)
    core = section(state, GameCore)
    month = core.current_month
    # The open month's record belongs to this plan only after the month it was taken in.
    interest = _plan_month(state, month)[0] if month > plan.taken_month else 0
    locked = _turn_lock(state, vctx)
    if locked is None and ledger.money_for_choices(state) <= 0:
        locked = _text(library, "locked.no_money")
    high = payoff_max(state)
    rows = [
        CardRowView(
            label=_text(library, "row.rate"),
            value=format_percent(config.figures.card_interest_rate.value),
        ),
    ]
    if month < LAST_MONTH and core.status == "active":
        rows += [
            CardRowView(
                label=_text(library, "loan.row_next"),
                value=format_kroner(next_instalment(state, config, plan)),
            ),
            CardRowView(
                label=_text(library, "loan.row_left"),
                value=str(instalments_left(state, config, plan)),
            ),
        ]
    rows.append(CardRowView(label=_text(library, "row.interest"), value=format_kroner(interest)))
    return PaymentPlanView(
        name=_text(library, "plan.name"),
        sub=_text(library, "plan.sub"),
        left=left,
        left_text=format_signed_kroner(-left) if left else format_kroner(0),
        rows=rows,
        payoff_label=_text(library, "plan.payoff"),
        payoff=ExtraPaymentView(
            range=_range(PAYOFF_MIN, max(high, PAYOFF_MIN), PAYOFF_STEP, RANGE_HINT, RANGE_ERROR),
            locked_reason=locked,
        ),
    )


def build_payment_plan(vctx: ViewContext) -> PaymentPlanView | None:
    """The plan running; null with no playthrough or no plan."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    plan = credit_section(state).plan
    if plan is None:
        return None
    return _plan(state, vctx, library, config, plan)


def build_plan_instalment_row(vctx: ViewContext) -> MonthSummaryRow | None:
    """«Avdrag på nedbetalingsplanen» with the instalment the open month charged."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    _, amount = _plan_month(state, section(state, GameCore).current_month)
    if not amount:
        return None
    return MonthSummaryRow(
        id=PLAN_INSTALMENT_ROW_ID,
        title=_text(library, "summary.plan_instalment"),
        amount=amount,
        amount_text=format_kroner(amount),
        meta=None,
        key="move",
    )
