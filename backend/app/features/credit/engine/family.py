"""Family help and the family loan (FR-27, FR-45, rule 4, rule 12, worked example 8, Story
7.4). Pure.

**Asking.** An event option offers family help with the effect `{kind: family_help, amount,
months}`: what the player asks for, and over how many months a loan is paid back (the
event sets the instalments, FR-27; at least 500 kr over 2-12 months, PRD addendum «Option
fields»). Its `own_action` is `ask_family`, so `life` refuses the option in `event_choice`
and the screen sends `ask_family{option}` for it. The first ask in a month from a source
(the event's id, or the card warning) draws family's answer once (`draws.family_help_key`,
100 outcomes shared out by config's `family_help_odds`) and stores it with what was asked
(`FamilyAnswer`); asking again reads it back, moves no money and changes nothing. The
answer is `lend_all` (the whole amount), `lend_part` or `gift` (config's
`family_help_part_share` of it, rounded under rule 2), `advice` or `no`. A drawn loan while
a family loan is still running is `owed`: family lends nothing more until it is paid back,
though it can still give advice or a gift.

**In a regular event** `ask_family{option}` refuses `wrong_step` while the start's setup
steps are open or the month's event is the card warning (it asks through its own answer),
`already_chosen` when no event waits for a choice, and `invalid_option` for an index
outside the list, an option without family help, or one whose other effects aren't
possible now. No answer is the month's real choice (#418, the group's decision
2026-12-13): an answer with money moves it at once (a loan paid out, or a gift) under
`system:family`, as the card warning does, and the event stays open with family's answer
under the option, so the player can spend the money on what the event is about (E-004:
the repair) with one of its other options. Advice, no or owed only store the answer. No
choice is recorded and no result appended for asking, so the family option's own
wellbeing never applies; the option picked next carries the month's.

**The money.** A loan is paid out at once (`ledger.lend`, `internal/transfer`, under
`system:family`) and stored as a `FamilyLoan` with 0 % interest: each
instalment is the amount / months rounded under rule 2 and the last makes the total
exact (worked example 8: 5 000 kr over 6 months is 833 × 5 + 835). A gift is money in
(`in/other`). One family loan at a time (FR-27).

**Instalments** (`family_instalment`, the `debt` slot after the card bill): from month
M + 1 for a loan taken in M (rule 4, #123). The next instalment is paid in full from the
current account and then savings (FR-45's row `family_loan`, `system:family`), or, when
they can't cover all of it, not at all: it moves to the end of the loan, the accounts keep
what they hold, and the open month's fact `family_instalment_postponed` makes rule 12
raise stress by 5 (stopping at 50) at the month's wellbeing step. Each instalment is
stored as a `FamilyInstalment`. The loan ends with its last instalment; what is left at 20
is debt (`goals.debt`), and the loan is never in rule 8's debt trigger (no fact names it).

**Paying off early** `pay_family_loan{amount}` (a money action, FR-45): `wrong_step`,
`no_family_loan`, then `amount_not_whole`, `amount_not_positive` and `amount_out_of_range`
above the lower of what is left and what the current account and savings hold. It pays at
once with no fee by row `family_loan` (`system:family`) and takes the amount off the last
instalments, so the loan ends sooner.

**Paying the event with it** (#541, the group's decision 2026-12-13: the player shouldn't
owe both family and the card for one repair): the fact `family_money_for_event` is the
kroner a taken loan or gift for the open event brought this month, else 0. `life` passes it
to the event's own options only, and a card-payable cost there is paid from the accounts
first up to it; only the rest follows FR-26's card (`ledger.pay`'s `accounts_first`). A
free or cheaper option leaves what is over on the current account. Once the event is
answered the fact is 0, and asking again moves nothing, so no money moves twice.

**Facts:** `has_family_loan`, `family_instalment_postponed` and `family_money_for_event`
(orders 104, 105 and 108).
"""

from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, StrictFloat, StrictInt

from app.features.credit.engine.card import credit_section
from app.features.credit.engine.section import (
    MONEY_ANSWERS,
    FamilyAnswer,
    FamilyAnswerKind,
    FamilyInstalment,
    FamilyLoan,
)
from app.shared.engine import ledger
from app.shared.engine.actions import ActionModel
from app.shared.engine.content_model import (
    ConfigVersion,
    EffectParams,
    Event,
    FamilyHelpKind,
    Option,
)
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import family_help_key
from app.shared.engine.effects import handler_for, option_possible, typed_params
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.rounding import round_half_up
from app.shared.engine.selection import CARD_WARNING, SelectionSection, open_event
from app.shared.engine.state import GameCore, section, with_section

FAMILY_HELP = "family_help"
ASK_FAMILY = "ask_family"
# The system cause of every family-loan instalment and early payoff, and of family's money
# (asked for in an event or the card warning, neither of which records a choice for it).
FAMILY_CAUSE = ledger.system_cause("family")
# The draw's outcomes, shared out by config's `family_help_odds` in this order.
DRAW_OUTCOMES = 100
ODDS_ORDER: tuple[FamilyHelpKind, ...] = ("lend_all", "lend_part", "gift", "advice", "no")
# A loan's amount and term (PRD addendum «Option fields»: at least 500 kr, 2-12 months).
LOAN_MIN = 500
MONTHS_MIN = 2
MONTHS_MAX = 12
# The early payoff's smallest amount and step, in kroner (UX-DR44).
PAYOFF_MIN = 1
PAYOFF_STEP = 1


class FamilyHelpParams(EffectParams):
    """`{kind: family_help, amount, months}`: ask family for `amount` kroner, paid back over
    `months` if they lend it (FR-27)."""

    amount: int = Field(ge=LOAN_MIN)
    months: int = Field(ge=MONTHS_MIN, le=MONTHS_MAX)

    def amounts(self) -> list[tuple[str, int]]:
        return [("amount", self.amount)]

    def exclusive_key(self) -> str | None:
        return "family help"

    def own_action(self) -> str | None:
        return ASK_FAMILY


class AskFamilyAction(ActionModel):
    """Ask family for help with the month's event's option at index `option`."""

    type: Literal["ask_family"]
    option: int


class PayFamilyLoanAction(ActionModel):
    """Pay `amount` kroner of the family loan back now."""

    type: Literal["pay_family_loan"]
    amount: StrictInt | StrictFloat


# --- the rules -------------------------------------------------------------------------------


def instalments(amount: int, months: int) -> tuple[int, ...]:
    """Rule 4 at 0 %: `months` instalments of amount / months rounded under rule 2, the last
    making the total exact (worked example 8: 5 000 over 6 is 833 × 5 + 835). Never more
    instalments than kroner, and never a last one of 0 or less: when the rounded instalment
    would leave none, it is rounded down instead."""
    months = max(1, min(months, amount))
    each = round_half_up(Decimal(amount) / months)
    if each * (months - 1) >= amount:
        each = amount // months
    return (*(each,) * (months - 1), amount - each * (months - 1))


def _kind(config: ConfigVersion, roll: int) -> FamilyHelpKind:
    """The answer the drawn outcome `roll` (0-99) falls in, by config's odds in order."""
    odds = config.figures.family_help_odds.value
    upper = 0
    for kind in ODDS_ORDER:
        upper += odds[kind]
        if roll < upper:
            return kind
    raise ValueError(f"family_help_odds don't cover the outcome {roll}")


def stored_answer(state: BaseModel, month: int, source: str) -> FamilyAnswer | None:
    """Family's answer asked for in `month` from `source`, if it was asked."""
    return next(
        (
            answer
            for answer in credit_section(state).family_answers
            if answer.month == month and answer.source == source
        ),
        None,
    )


def ask[S: BaseModel](
    state: S, ctx: KernelContext, *, source: str, need: int, months: int
) -> tuple[S, FamilyAnswer]:
    """Family's answer for the open month and `source`: the stored one, or a new one drawn
    and stored (FR-27). Moves no money."""
    month = section(state, GameCore).current_month
    stored = stored_answer(state, month, source)
    if stored is not None:
        return state, stored
    state, roll = ctx.draws.draw(state, month, family_help_key(source), DRAW_OUTCOMES)
    drawn = _kind(ctx.config, roll)
    credit = credit_section(state)
    kind: FamilyAnswerKind = drawn
    if drawn in ("lend_all", "lend_part") and credit.family_loan is not None:
        kind = "owed"
    share = ctx.config.figures.family_help_part_share.value
    if kind == "lend_all":
        amount = need
    elif kind in ("lend_part", "gift"):
        amount = max(round_half_up(Decimal(need) * share), 1)
    else:
        amount = 0
    answer = FamilyAnswer(
        month=month, source=source, need=need, months=months, kind=kind, amount=amount
    )
    credit = credit.model_copy(update={"family_answers": (*credit.family_answers, answer)})
    return with_section(state, credit), answer


def take_money[S: BaseModel](state: S, answer: FamilyAnswer, cause: str) -> S:
    """The answer's money moved once under `cause`: a loan paid out and stored, or a gift
    received. An answer with no money, or one already taken, changes nothing."""
    if answer.kind not in MONEY_ANSWERS or answer.taken:
        return state
    if answer.kind == "gift":
        state = ledger.receive(state, answer.amount, cause=cause, flow_class="in", part="other")
        loan = credit_section(state).family_loan
    else:
        state = ledger.lend(state, answer.amount, debt="family_loan", cause=cause)
        loan = FamilyLoan(
            taken_month=answer.month,
            amount=answer.amount,
            instalments=instalments(answer.amount, answer.months),
        )
    credit = credit_section(state)
    taken = answer.model_copy(update={"taken": True})
    answers = tuple(taken if stored == answer else stored for stored in credit.family_answers)
    return with_section(
        state, credit.model_copy(update={"family_answers": answers, "family_loan": loan})
    )


# --- the effect handler ----------------------------------------------------------------------


def family_help_possible(state: BaseModel, params: FamilyHelpParams, ctx: Any) -> bool:
    """Asking family is always possible (FR-32: always offered); the answer decides."""
    return True


def apply_family_help[S: BaseModel](state: S, params: FamilyHelpParams, cause: str, ctx: Any) -> S:
    """Moves the stored answer's money for the open month's event under `cause`. No action
    applies the effect since #418 (`ask_family` moves the money itself, and `event_choice`
    refuses the option): the handler stays for the effect table's `possible` and amounts,
    and fails loudly when there is no answer with money to move."""
    month = section(state, GameCore).current_month
    selection = section(state, SelectionSection)
    event = selection.event if selection.month == month else None
    answer = stored_answer(state, month, event.id) if event is not None else None
    if answer is None or answer.kind not in MONEY_ANSWERS:
        raise ValueError("family help applies only after an answer with money is stored")
    return take_money(state, answer, cause)


# --- asking in a regular event --------------------------------------------------------------


def _family_params(option: Option, ctx: KernelContext) -> FamilyHelpParams | None:
    for ref in option.effects:
        if ref.kind != FAMILY_HELP:
            continue
        params = typed_params(handler_for(ctx.effects, ref), ref)
        if isinstance(params, FamilyHelpParams):
            return params
    return None


def apply_ask_family[S: BaseModel](state: S, action: AskFamilyAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    stored = open_event(state)
    if stored is None:
        raise ActionRefused("already_chosen")
    if stored.id == CARD_WARNING:
        # The card warning asks family through its own answer (`answer_card_warning`).
        raise ActionRefused("wrong_step")
    event = ctx.content.event(stored.id)
    if not isinstance(event, Event):
        raise ValueError(f"the selection stored {stored.id}, which isn't a regular event")
    index = action.option
    if not 0 <= index < len(event.options):
        raise ActionRefused("invalid_option")
    option = event.options[index]
    params = _family_params(option, ctx)
    if params is None or not option_possible(state, option.effects, ctx.effects, ctx):
        raise ActionRefused("invalid_option")

    # Every refusal is above; the writes follow.
    state, answer = ask(state, ctx, source=event.id, need=params.amount, months=params.months)
    # Never the month's real choice: the money (if any) lands now and the event stays open
    # for another option (FR-27, #418). Asking again moves nothing (`take_money`).
    return take_money(state, answer, FAMILY_CAUSE)


# --- the instalments ------------------------------------------------------------------------


def apply_family_instalment[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The family loan's next instalment for `month` (rule 4): paid in full, or moved to
    the end of the loan when the accounts can't cover all of it."""
    credit = credit_section(state)
    loan = credit.family_loan
    if loan is None or loan.taken_month >= month or not loan.instalments:
        return state
    due, rest = loan.instalments[0], loan.instalments[1:]
    paid = ledger.money_for_choices(state) >= due
    if paid:
        state = ledger.pay(
            state,
            due,
            cause=FAMILY_CAUSE,
            flow_class="internal",
            part="transfer",
            row="family_loan",
        )
        left: tuple[int, ...] = rest
    else:
        left = (*rest, due)
    credit = credit_section(state)
    record = FamilyInstalment(month=month, amount=due, paid=paid)
    return with_section(
        state,
        credit.model_copy(
            update={
                "family_loan": loan.model_copy(update={"instalments": left}) if left else None,
                "family_instalments": (*credit.family_instalments, record),
            }
        ),
    )


# --- paying off early ------------------------------------------------------------------------


def family_left(state: BaseModel) -> int:
    """What is left of the family loan, in kroner (the ledger's balance)."""
    return section(state, LedgerSection).family_loan.amount


def payoff_max(state: BaseModel) -> int:
    """The most an early payoff can be: the lower of what is left and what the current
    account and savings hold (FR-45, #123)."""
    return min(family_left(state), ledger.money_for_choices(state))


def _shortened(loan_instalments: tuple[int, ...], amount: int) -> tuple[int, ...]:
    """The instalments after `amount` is taken off the last ones (the loan ends sooner)."""
    left = list(loan_instalments)
    while amount and left:
        last = left.pop()
        if amount < last:
            left.append(last - amount)
            amount = 0
        else:
            amount -= last
    return tuple(left)


def apply_pay_family_loan[S: BaseModel](
    state: S, action: PayFamilyLoanAction, ctx: KernelContext
) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    loan = credit_section(state).family_loan
    if loan is None:
        raise ActionRefused("no_family_loan")
    amount = action.amount
    if isinstance(amount, float):
        raise ActionRefused("amount_not_whole")
    if amount < 1:
        raise ActionRefused("amount_not_positive")
    if amount > payoff_max(state):
        raise ActionRefused("amount_out_of_range")

    state = ledger.pay(
        state,
        amount,
        cause=FAMILY_CAUSE,
        flow_class="internal",
        part="transfer",
        row="family_loan",
    )
    left = _shortened(loan.instalments, amount)
    credit = credit_section(state)
    return with_section(
        state,
        credit.model_copy(
            update={"family_loan": loan.model_copy(update={"instalments": left}) if left else None}
        ),
    )


# --- facts ---------------------------------------------------------------------------------


def has_family_loan(state: BaseModel) -> bool:
    """`has_family_loan`: a family loan is running."""
    return credit_section(state).family_loan is not None


def family_money_for_event(state: BaseModel) -> int:
    """`family_money_for_event` (#541): the kroner family's taken loan or gift for the open
    month's open event brought (the card warning has none), else 0."""
    stored = open_event(state)
    if stored is None or stored.id == CARD_WARNING:
        return 0
    month = section(state, GameCore).current_month
    answer = stored_answer(state, month, stored.id)
    if answer is None or answer.kind not in MONEY_ANSWERS or not answer.taken:
        return 0
    return answer.amount


def family_instalment_postponed(state: BaseModel) -> bool:
    """`family_instalment_postponed`: the open month's instalment moved to the end, and the
    loan still runs (paid off later in the month, nothing is left to be late with)."""
    month = section(state, GameCore).current_month
    credit = credit_section(state)
    return credit.family_loan is not None and any(
        record.month == month and not record.paid for record in credit.family_instalments
    )
