"""The payment plan (Story 7.8, rule 15, rule 4, FR-32b, FR-45, NFR-7; worked example 12) on
a test kernel of `credit` and a stub slice that provides the facts other slices own (the
setup, the life goal, the steady wage, the 3-month average wage and the wage after tax):
the annuity, the crisis option (offered, hidden, taken), the debt steps (interest first,
the instalment charged even below 0, the last instalment), the early payoff and its
refusals (null and omitted fields too), the blocked card, the plan as debt (#432: the
loan's cap, rule 8's net debt, the goal at 20), the upcoming cost, the views and an old
document.

The crisis events are the engine fixtures' (`crisis_content_set`), whose option texts are
short test words («Del opp»); the texts are the fixtures' test wording («Kort <key>»,
«Krise <key> <placeholders>»).
"""

import uuid
from fractions import Fraction
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from app.features.credit import contrib
from app.features.credit.engine.card import SetCardUseAction
from app.features.credit.engine.crisis import net_debt_excl_family
from app.features.credit.engine.crisis_month import CrisisChoiceAction, _pay_overdue, run_for
from app.features.credit.engine.loan import (
    TakeLoanAction,
    annuity_payment,
    loan_cap,
    monthly_rate,
    next_instalment,
    other_debt,
)
from app.features.credit.engine.plan import (
    PLAN_CAUSE,
    PLAN_INTEREST_CAUSE,
    PayPaymentPlanAction,
    left_each_month,
    plan_payment,
)
from app.features.credit.engine.plan_view import PLAN_LOCKED_ENDED
from app.features.credit.engine.section import (
    Card,
    CardPayment,
    ConsumerLoan,
    CreditSection,
    FamilyLoan,
    PaymentPlan,
)
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.facts import merged_facts
from app.shared.engine.format import format_kroner
from app.shared.engine.goals import debt
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection, system_cause
from app.shared.engine.pipeline import apply, upcoming_costs
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import (
    LAST_MONTH,
    GameCore,
    load_state,
    new_state,
    section,
    with_section,
)
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import config, crisis_content_set

SEED = 7
CONFIG = config()
CONTENT = crisis_content_set()
NBSP = " "
# A month with the player 18 (month 37 is 18y0m).
ADULT = 40
# Spending put on the card, one of its cause parts.
SPENT = "system:spending"


class Stub(BaseModel):
    """The stub slice's section: the facts other slices provide."""

    model_config = ConfigDict(frozen=True)
    gift_done: bool = True
    wage: int | None = 8000
    average: int = 0
    after_tax: int = 0


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("credit")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("gift_done", 90, lambda state: section(state, Stub).gift_done)
    builder.add_fact("life_goal", 91, lambda state: "save_big")
    builder.add_fact("steady_monthly_wage", 92, lambda state: section(state, Stub).wage)
    builder.add_fact("average_wage_3m", 93, lambda state: Fraction(section(state, Stub).average))
    builder.add_fact("wage_after_tax", 94, lambda state: section(state, Stub).after_tax)
    return builder.build()


KERNEL = _kernel()


def _balance(amount: int, cause: str = "system:wage") -> Balance:
    return Balance(amount=amount, parts={cause: amount} if amount > 0 else {})


def _started(
    month: int = ADULT,
    *,
    current: int = 0,
    savings: int = 0,
    card: int = 0,
    overdue: int = 0,
    missed: int = 0,
    use_on: bool = True,
    **stub: Any,
) -> Any:
    """`month` open with the money given and, with `card`, a card (taken in month 37, paid
    in full) that owes it, its parts the card's interest and spending put on it."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    state = apply(state, start, CONTENT, SEED, KERNEL)
    state = with_section(state, Stub(**stub))
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    owed = Balance()
    if card:
        interest = card // 4
        owed = Balance(
            amount=card,
            parts={"system:card_interest": interest, SPENT: card - interest},
        )
    state = with_section(
        state,
        book.model_copy(
            update={
                "month": month,
                "current": _balance(current),
                "savings": _balance(savings),
                "card": owed,
            }
        ),
    )
    if not card:
        return state
    held = Card(
        taken_month=37,
        limit=10000,
        payment=CardPayment(mode="full"),
        overdue=overdue,
        missed_months=missed,
        choice_seq=1,
        use_on=use_on,
    )
    return with_section(state, CreditSection(card=held))


def _apply(state: Any, action: BaseModel) -> Any:
    return apply(state, action, CONTENT, SEED, KERNEL)


def _act(state: Any, body: dict[str, Any]) -> Any:
    model = next(a.model for a in KERNEL.actions if a.type == body["type"])
    return _apply(state, model.model_validate(body))


def _refused(state: Any, body: dict[str, Any]) -> str:
    with pytest.raises(ActionRefused) as refused:
        _act(state, body)
    return refused.value.code


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return _apply(state, action)


def _months(state: Any, count: int) -> Any:
    for _ in range(count):
        state = _continue(state)
    return state


def _view(state: Any) -> Any:
    return view(state, CONTENT, KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _book(state: Any) -> LedgerSection:
    return section(state, LedgerSection)


def _credit(state: Any) -> CreditSection:
    return section(state, CreditSection)


def _with_plan(state: Any, left: int, *, taken: int = ADULT - 1, amount: int | None = None) -> Any:
    """A plan of `amount` (default `left`) taken in month `taken`, `left` of it owed."""
    book = section(state, LedgerSection)
    held = _balance(left, "system:card_interest")
    state = with_section(state, book.model_copy(update={"payment_plan": held}))
    amount = left if amount is None else amount
    plan = PaymentPlan(
        taken_month=taken, amount=amount, term=12, payment=plan_payment(CONFIG, amount)
    )
    return with_section(state, _credit(state).model_copy(update={"plan": plan}))


def _crisis(month: int = ADULT, *, current: int = -2000, **kwargs: Any) -> Any:
    """Crisis month `month` opened by the month loop: month − 1 ends below 0 (with the card
    given), and `continue` opens `month` with its crisis event."""
    return _continue(_started(month - 1, current=current, **kwargs))


def _step(state: Any, option: str) -> Any:
    return _act(state, {"type": "crisis_choice", "option": option})


def _offered(state: Any) -> dict[str, Any]:
    step = _view(state).crisis.step
    assert step is not None
    return {option.id: option for option in step.options}


def _pay(amount: Any) -> dict[str, Any]:
    return {"type": "pay_payment_plan", "amount": amount}


def _use(on: bool) -> dict[str, Any]:
    return {"type": "set_card_use", "on": on}


# --- worked example 12 ---------------------------------------------------------------------


def test_worked_example_12_a_10_000_kr_plan_over_12_months() -> None:
    """939 × 11 + 935 = 11 264 kr, 1 264 kr in interest; the plan ends and the card is
    unblocked."""
    assert plan_payment(CONFIG, 10000) == 939
    state = _with_plan(_started(ADULT, current=20000, card=0), 10000, taken=ADULT)
    state = _months(state, 12)
    months = _credit(state).plan_months
    assert [record.instalment for record in months] == [939] * 11 + [935]
    assert sum(record.instalment for record in months) == 11264
    assert sum(record.interest for record in months) == 1264
    assert (_credit(state).plan, _book(state).payment_plan.amount) == (None, 0)
    assert merged_facts(state, KERNEL)["has_payment_plan"] is False


def test_a_plan_of_a_few_kroner_pays_at_least_1_kr_a_month_and_ends() -> None:
    """5 kr rounds the annuity down to 0 kr: the payment is 1 kr, so every instalment is
    charged and the plan ends."""
    assert plan_payment(CONFIG, 5) == 1
    state = _with_plan(_started(ADULT, current=1000), 5, taken=ADULT)
    state = _months(state, 5)
    assert [record.instalment for record in _credit(state).plan_months] == [1] * 5
    assert (_credit(state).plan, _book(state).payment_plan.amount) == (None, 0)


# --- the crisis option ---------------------------------------------------------------------


def test_the_option_is_offered_with_its_note_and_lands_next_month() -> None:
    state = _crisis(card=4000, use_on=False, after_tax=2500)
    option = _offered(state)["payment_plan"]
    card = _book(state).card.amount
    payment = plan_payment(CONFIG, card)
    assert option.label == "Del opp"
    assert option.amount is None
    assert option.lands == "Krise lands.later mai"
    # The instalment and months, then what is left each month (2 500 kr after tax, no
    # costs booked in this kernel); above the instalment, so no line that it is charged
    # even when the money doesn't reach.
    assert option.note == (
        f"Krise plan.note {format_kroner(payment)} 12 måneder Krise plan.left 2{NBSP}500{NBSP}kr"
    )


def test_the_note_says_instalments_are_charged_when_too_little_is_left() -> None:
    state = _crisis(card=9000, use_on=False, after_tax=500)
    note = _offered(state)["payment_plan"].note
    assert note is not None and note.endswith("Krise plan.short")


def test_what_is_left_each_month_is_the_wage_after_tax_less_the_months_costs() -> None:
    state = _crisis(card=9000, use_on=False, after_tax=2500)
    payment = plan_payment(CONFIG, _book(state).card.amount)
    # The wage after tax is above the instalment, what is left after 2 000 kr of the open
    # month's booked costs is below it.
    assert 2500 > payment > 500
    book = _book(state)
    state = with_section(state, book.model_copy(update={"totals": {"out": {"costs": 2000}}}))
    note = _offered(state)["payment_plan"].note
    assert note is not None
    assert f"Krise plan.left 500{NBSP}kr" in note
    assert note.endswith("Krise plan.short")


def _with_loans(state: Any, *, loan: int = 0, family: tuple[int, ...] = ()) -> Any:
    """A consumer loan of `loan` kroner over 12 months taken in the open month (its next
    instalment the annuity) and a family loan with the `family` instalments left."""
    book = _book(state)
    update: dict[str, Any] = {}
    credit: dict[str, Any] = {}
    if loan:
        update["consumer_loan"] = _balance(loan, "system:consumer_loan")
        month = section(state, GameCore).current_month
        payment = annuity_payment(loan, 12, monthly_rate(CONFIG))
        credit["loan"] = ConsumerLoan(
            taken_month=month, amount=loan, term=12, payment=payment, choice_seq=1
        )
    if family:
        update["family_loan"] = _balance(sum(family), "system:family")
        credit["family_loan"] = FamilyLoan(taken_month=1, amount=sum(family), instalments=family)
    state = with_section(state, book.model_copy(update=update))
    return with_section(state, _credit(state).model_copy(update=credit))


def test_what_is_left_each_month_takes_off_the_loans_next_instalments() -> None:
    # #468: 2 500 kr after tax, no costs, a consumer loan whose next instalment is 1 805 kr:
    # 695 kr is left, below the plan's instalment, so the note says it is charged anyway.
    state = _with_loans(_crisis(card=9000, use_on=False, after_tax=2500), loan=20000)
    assert next_instalment(state, CONFIG, _credit(state).loan) == 1805
    assert left_each_month(state, merged_facts(state, KERNEL), CONFIG) == 695
    assert plan_payment(CONFIG, _book(state).card.amount) > 695
    note = _offered(state)["payment_plan"].note
    assert note is not None
    assert f"Krise plan.left 695{NBSP}kr" in note
    assert note.endswith("Krise plan.short")
    # The family loan's next stored instalment comes off too.
    both = _with_loans(state, family=(500, 500))
    assert left_each_month(both, merged_facts(both, KERNEL), CONFIG) == 195
    # Never below 0.
    more = _with_loans(state, family=(1000,))
    assert left_each_month(more, merged_facts(more, KERNEL), CONFIG) == 0


def test_the_plan_and_the_crisis_months_overdue_payment_mark_the_card_paid_down() -> None:
    # #414 (A-21): a payment outside the bill that leaves the card at 0 marks it, so the
    # next bill is the first after one that left nothing.
    planned = _step(_crisis(card=4000, use_on=False), "payment_plan")
    card = _credit(planned).card
    assert card is not None and card.paid_down is True
    # The crisis month's overdue payment: 300 kr overdue is all the card owes.
    state = _started(ADULT, current=1000, card=300, overdue=300)
    card = _credit(_pay_overdue(state)).card
    assert card is not None and (card.overdue, card.paid_down) == (0, True)
    # Something left on the card: no mark.
    state = _started(ADULT, current=1000, card=900, overdue=300)
    card = _credit(_pay_overdue(state)).card
    assert card is not None and (card.overdue, card.paid_down) == (0, False)


@pytest.mark.parametrize(
    ("month", "kwargs"),
    [
        # No card balance.
        (ADULT, {}),
        # Month 60: the first instalment would land in month 61.
        (LAST_MONTH, {"card": 4000, "use_on": False}),
    ],
)
def test_the_option_is_hidden_without_a_balance_and_in_month_60(
    month: int, kwargs: dict[str, Any]
) -> None:
    state = _crisis(month, **kwargs)
    assert "payment_plan" not in _offered(state)
    assert _refused(state, {"type": "crisis_choice", "option": "payment_plan"}) == "invalid_option"


def test_the_option_is_hidden_while_a_plan_runs() -> None:
    state = _with_plan(_crisis(card=4000, use_on=False), 3000)
    assert "payment_plan" not in _offered(state)
    assert _refused(state, {"type": "crisis_choice", "option": "payment_plan"}) == "invalid_option"


def test_taking_the_plan_moves_the_whole_card_balance_and_blocks_the_card() -> None:
    state = _crisis(card=1000)
    # The crisis step's card: 4 000 kr owed, 300 kr overdue, two missed minimums, use on.
    book = _book(state)
    owed = Balance(amount=4000, parts={"system:card_interest": 1000, SPENT: 3000})
    state = with_section(state, book.model_copy(update={"card": owed}))
    card = _credit(state).card
    assert card is not None
    held = card.model_copy(update={"overdue": 300, "missed_months": 2, "use_on": True})
    state = with_section(state, _credit(state).model_copy(update={"card": held}))
    assert merged_facts(state, KERNEL)["card_minimum_missed_months"] == 2
    records = len(section(state, ChoicesSection).records)
    before = debt(state)

    taken = _step(state, "payment_plan")
    book = _book(taken)
    assert (book.card.amount, book.payment_plan.amount) == (0, 4000)
    assert book.payment_plan.parts == {"system:card_interest": 1000, SPENT: 3000}
    entry = book.entries[-1]
    assert (entry.flow_class, entry.part, entry.source, entry.target, entry.cause) == (
        "internal",
        "transfer",
        "card",
        "payment_plan",
        PLAN_CAUSE,
    )
    card = _credit(taken).card
    assert card is not None and (card.overdue, card.missed_months, card.use_on) == (0, 0, False)
    assert _credit(taken).plan == PaymentPlan(
        taken_month=ADULT, amount=4000, term=12, payment=plan_payment(CONFIG, 4000)
    )
    # Rule 8: the missed-minimum trigger is solved; the debt is the same, now in the plan.
    facts = merged_facts(taken, KERNEL)
    assert (facts["card_minimum_missed_months"], facts["has_payment_plan"]) == (0, True)
    assert debt(taken) == before
    # The step is taken and makes no choice record (Story 7.7).
    run = run_for(taken, ADULT)
    assert run is not None and [step.option for step in run.steps] == ["payment_plan"]
    assert len(section(taken, ChoicesSection).records) == records
    assert cause_link_errors(taken) == []
    # The card panel: 0 kr owed, «Bruk kortet» off and locked.
    shown = _view(taken)
    assert (shown.credit.card.balance, shown.credit.card.use.on) == (0, False)
    assert shown.credit.card.use.locked_reason == "Kort use.blocked"
    # The bank's plan.
    assert shown.payment_plan is not None and shown.payment_plan.left == 4000


def test_the_end_screen_lists_the_plan_after_its_step() -> None:
    # Only the card's debt above the line (5 000 kr floor) is true: below 0 is not.
    state = _crisis(current=0, card=9000, use_on=False)
    payment = plan_payment(CONFIG, _book(state).card.amount)
    taken = _step(_step(state, "payment_plan"), "ignore")
    ended = _view(taken).crisis.ended
    assert ended is not None
    lines = [line.text for line in ended.lines]
    step = lines.index("Krise end.step Del opp")
    plan_line = f"Krise end.plan {format_kroner(payment)} 12 måneder"
    assert lines[step + 1] == plan_line
    # Taken in month 40, all 12 instalments come by month 60: no line that the rest is debt.
    assert "Krise plan.rest" not in lines


# --- a plan that runs past month 60 (rule 13) -----------------------------------------------

LATE = 55


def test_a_late_plan_names_the_months_by_60_and_that_the_rest_is_debt() -> None:
    state = _crisis(LATE, card=9000, use_on=False)
    payment = plan_payment(CONFIG, _book(state).card.amount)
    note = _offered(state)["payment_plan"].note
    assert note is not None
    # Months 56-60: five of the twelve instalments.
    assert note.startswith(f"Krise plan.note {format_kroner(payment)} 5 måneder ")
    assert note.endswith("Krise plan.rest")
    # The term and the payment stay the 12-month annuity.
    taken = _step(state, "payment_plan")
    plan = _credit(taken).plan
    assert plan is not None and (plan.term, plan.payment) == (12, payment)
    ended = _view(_step(taken, "ignore")).crisis.ended
    assert ended is not None
    lines = [line.text for line in ended.lines]
    plan_line = lines.index(f"Krise end.plan {format_kroner(payment)} 5 måneder")
    assert lines[plan_line + 1] == "Krise plan.rest"


def test_instalments_left_never_count_past_month_60() -> None:
    state = _with_plan(_started(LAST_MONTH - 2, current=20000), 9000, taken=LATE)
    rows = {row.label: row.value for row in _view(state).payment_plan.rows}
    # Months 59 and 60 are left; the rest is debt at 20.
    assert rows["Kort loan.row_left"] == "2"


# --- the debt steps ------------------------------------------------------------------------


def test_the_first_interest_and_instalment_come_the_month_after() -> None:
    state = _with_plan(_started(ADULT, current=5000), 4000, taken=ADULT)
    assert _credit(state).plan_months == ()
    after = _continue(state)
    entries = [e for e in _book(after).entries if "payment_plan" in (e.source, e.target)]
    interest, instalment = entries
    assert (interest.flow_class, interest.part, interest.cause, interest.amount) == (
        "interest",
        "charged",
        PLAN_INTEREST_CAUSE,
        75,
    )
    assert (instalment.source, instalment.target, instalment.cause, instalment.amount) == (
        "current",
        "payment_plan",
        PLAN_CAUSE,
        376,
    )
    assert _book(after).payment_plan.amount == 4000 + 75 - 376
    summary = [row for row in _view(after).hub.month_summary if row.id == "credit.plan_instalment"]
    assert [(row.title, row.amount) for row in summary] == [("Kort summary.plan_instalment", 376)]


def test_plan_interest_comes_after_the_loans_and_the_instalment_last() -> None:
    state = _started(ADULT, current=30000, average=20000)
    state = _act(state, {"type": "take_loan", "amount": 20000, "term": 12})
    state = _with_plan(state, 4000, taken=ADULT)
    after = _continue(state)
    loan = system_cause("consumer_loan")
    loan_interest = system_cause("consumer_loan_interest")
    causes = (loan_interest, PLAN_INTEREST_CAUSE, loan, PLAN_CAUSE)
    order = [e.cause for e in _book(after).entries if e.cause in causes]
    assert order == [loan_interest, PLAN_INTEREST_CAUSE, loan, PLAN_CAUSE]


def test_an_instalment_is_charged_even_below_0() -> None:
    state = _with_plan(_started(ADULT, current=300, savings=500), 10000, taken=ADULT)
    after = _continue(state)
    book = _book(after)
    assert (book.current.amount, book.savings.amount) == (300 + 500 - 939, 0)
    assert book.payment_plan.amount == 10000 + 188 - 939


# --- paying off early ----------------------------------------------------------------------


def test_pay_payment_plan_refusals_in_order() -> None:
    assert _refused(_started(gift_done=False), _pay(100)) == "wrong_step"
    assert _refused(_started(current=500), _pay(100)) == "no_payment_plan"
    state = _with_plan(_started(current=600, savings=400), 4000)
    assert _refused(state, _pay(100.5)) == "amount_not_whole"
    assert _refused(state, _pay(0)) == "amount_not_positive"
    assert _refused(state, _pay(-5)) == "amount_not_positive"
    # The accounts hold 1 000 kr: the most.
    assert _refused(state, _pay(1001)) == "amount_out_of_range"
    # Less left than money: what is left is the most.
    rich = _with_plan(_started(current=9000), 4000)
    assert _refused(rich, _pay(4001)) == "amount_out_of_range"


def test_a_refused_payoff_leaves_the_game_unchanged() -> None:
    state = _with_plan(_started(current=600), 4000)
    with pytest.raises(ActionRefused):
        _act(state, _pay(601))
    assert _book(state).payment_plan.amount == 4000
    assert _book(state).current.amount == 600


@pytest.mark.parametrize(
    "body",
    [
        {"type": "pay_payment_plan", "amount": None},
        {"type": "pay_payment_plan"},
        {"type": "pay_payment_plan", "amount": "100"},
    ],
)
def test_a_null_or_missing_amount_is_a_validation_error(body: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        PayPaymentPlanAction.model_validate(body)


def test_an_early_payoff_is_free_keeps_the_payment_and_ends_the_plan_sooner() -> None:
    state = _with_plan(_started(ADULT, current=10000, card=0), 10000, taken=ADULT)
    paid = _act(state, _pay(5000))
    book = _book(paid)
    assert (book.current.amount, book.payment_plan.amount) == (5000, 5000)
    entry = book.entries[-1]
    assert (entry.source, entry.target, entry.cause) == ("current", "payment_plan", PLAN_CAUSE)
    plan = _credit(paid).plan
    assert plan is not None and plan.payment == 939
    months = 0
    while _credit(paid).plan is not None:
        paid = _continue(paid)
        months += 1
    assert months == 6


def test_paying_off_all_that_is_left_ends_the_plan_and_unblocks_the_card() -> None:
    state = _with_plan(_started(current=5000, card=100, use_on=False), 4000)
    assert _refused(state, _use(True)) == "card_blocked"
    cleared = _act(state, _pay(4000))
    assert (_credit(cleared).plan, _book(cleared).payment_plan.amount) == (None, 0)
    assert merged_facts(cleared, KERNEL)["has_payment_plan"] is False
    assert _view(cleared).payment_plan is None
    assert _view(cleared).credit.card.use.locked_reason is None
    on = _act(cleared, _use(True))
    card = _credit(on).card
    assert card is not None and card.use_on is True


# --- the blocked card ----------------------------------------------------------------------


def test_turning_card_use_on_while_a_plan_runs_is_refused() -> None:
    state = _with_plan(_started(current=500, card=100, use_on=False), 3000)
    assert _refused(state, _use(True)) == "card_blocked"
    card = _credit(state).card
    assert card is not None and card.use_on is False
    # Turning it off is allowed (it is already off).
    assert _credit(_act(state, _use(False))).card == card
    # The order: the setup, then no card, then the blocked card.
    assert _refused(_with_plan(_started(gift_done=False), 3000), _use(True)) == "wrong_step"
    assert _refused(_with_plan(_started(), 3000), _use(True)) == "no_card"


def test_set_card_use_without_on_is_a_validation_error() -> None:
    for body in ({"type": "set_card_use", "on": None}, {"type": "set_card_use"}):
        with pytest.raises(ValidationError):
            SetCardUseAction.model_validate(body)
    with pytest.raises(ValidationError):
        CrisisChoiceAction.model_validate({"type": "crisis_choice", "option": None})


# --- the plan as debt (#432) ---------------------------------------------------------------


def test_the_plan_counts_in_the_loan_cap_and_in_net_debt() -> None:
    # 6 000 kr left of a plan, the card at 0.
    state = _with_plan(_started(37, current=1000, card=100, average=8452), 6000)
    book = _book(state)
    state = with_section(state, book.model_copy(update={"card": Balance()}))
    assert other_debt(state) == 6000
    # 3 × 8 452 − 6 000 = 19 356, rounded down to 19 000.
    assert loan_cap(state, CONFIG, merged_facts(state, KERNEL)) == 19000
    # Rule 8: 6 000 kr less the 1 000 kr on the current account.
    assert net_debt_excl_family(state) == 5000
    assert merged_facts(state, KERNEL)["net_debt_excl_family"] == 5000


def test_what_is_left_at_20_is_debt() -> None:
    state = _with_plan(_started(LAST_MONTH - 1, current=20000), 10000, taken=LAST_MONTH - 2)
    state = _continue(state)
    assert section(state, GameCore).current_month == LAST_MONTH
    left = _book(state).payment_plan.amount
    assert left > 0 and debt(state) == left
    # The last month, still active: no instalment comes, so the bank shows no «Neste avdrag»
    # and no «Avdrag igjen».
    assert section(state, GameCore).status == "active"
    rows = _view(state).payment_plan.rows
    assert [row.label for row in rows] == ["Kort row.rate", "Kort row.interest"]


def test_a_loan_can_be_taken_only_below_the_cap_less_the_plan() -> None:
    state = _with_plan(_started(37, average=8452), 20000)
    # 3 × 8 452 − 20 000 = 5 356: the smallest loan fits, 6 000 kr doesn't.
    assert _refused(state, {"type": "take_loan", "amount": 6000, "term": 12}) == (
        "amount_out_of_range"
    )
    taken = _apply(state, TakeLoanAction(type="take_loan", amount=5000, term=12))
    assert _credit(taken).loan is not None


# --- the views -----------------------------------------------------------------------------


def test_the_bank_shows_the_plan_with_its_rows() -> None:
    state = _with_plan(_started(ADULT, current=300), 10000, taken=ADULT)
    shown = _view(state).payment_plan
    assert (shown.name, shown.sub, shown.payoff_label) == (
        "Kort plan.name",
        "Kort plan.sub",
        "Kort plan.payoff",
    )
    assert (shown.left, shown.left_text) == (10000, f"−10{NBSP}000{NBSP}kr")
    assert [(row.label, row.value) for row in shown.rows] == [
        ("Kort row.rate", f"22,6{NBSP}%"),
        ("Kort loan.row_next", f"939{NBSP}kr"),
        ("Kort loan.row_left", "12"),
        ("Kort row.interest", f"0{NBSP}kr"),
    ]
    assert (shown.payoff.range.min, shown.payoff.range.max) == (1, 300)
    assert shown.payoff.locked_reason is None
    after = _continue(state)
    rows = [row.value for row in _view(after).payment_plan.rows]
    assert rows[1:] == [f"939{NBSP}kr", "11", f"188{NBSP}kr"]


def test_the_payoff_is_locked_with_no_money_and_once_the_life_is_over() -> None:
    state = _with_plan(_started(current=0), 4000)
    assert _view(state).payment_plan.payoff.locked_reason == "Kort locked.no_money"
    core = section(state, GameCore)
    ended = with_section(state, core.model_copy(update={"status": "ended"}))
    shown = _view(ended).payment_plan
    assert shown.payoff.locked_reason == PLAN_LOCKED_ENDED
    assert [row.label for row in shown.rows] == ["Kort row.rate", "Kort row.interest"]


def test_no_plan_part_without_a_plan() -> None:
    assert _view(_started(current=500, card=1000)).payment_plan is None


# --- next month's upcoming costs -----------------------------------------------------------


def _upcoming(state: Any) -> list[Any]:
    return [
        row
        for row in upcoming_costs(state, CONTENT, KERNEL)
        if getattr(row, "key", None) == "credit.payment_plan"
    ]


def _booked_instalment(state: Any) -> int:
    entries = section(state, LedgerSection).entries
    return sum(e.amount for e in entries if e.cause == PLAN_CAUSE and e.target == "payment_plan")


def test_the_next_instalment_is_an_upcoming_cost_equal_to_what_the_next_month_books() -> None:
    state = _with_plan(_started(ADULT, current=20000), 10000, taken=ADULT)
    (row,) = _upcoming(state)
    assert (row.amount, row.cause, row.flow_class, row.part, row.text) == (
        939,
        PLAN_CAUSE,
        "internal",
        "transfer",
        "Kort summary.plan_instalment",
    )
    state = _continue(state)
    assert _booked_instalment(state) == 939
    state = _months(state, 10)
    # The term's last month: what is left with its interest.
    (row,) = _upcoming(state)
    assert row.amount == 935
    state = _continue(state)
    assert _booked_instalment(state) == 935
    assert _upcoming(state) == []


# --- an old document ------------------------------------------------------------------------


def test_a_document_without_the_plan_loads_with_no_plan_and_nothing_owed() -> None:
    state = _started(ADULT, current=500)
    document = state.model_dump(mode="json")
    credit_key = next(
        key
        for key, value in document.items()
        if isinstance(value, dict) and "plan" in value and "plan_months" in value
    )
    del document[credit_key]["plan"]
    del document[credit_key]["plan_months"]
    ledger_key = next(
        key
        for key, value in document.items()
        if isinstance(value, dict) and "payment_plan" in value
    )
    del document[ledger_key]["payment_plan"]
    loaded = load_state(KERNEL, document)
    assert (_credit(loaded).plan, _credit(loaded).plan_months) == (None, ())
    assert _book(loaded).payment_plan.amount == 0
    assert debt(loaded) == 0
