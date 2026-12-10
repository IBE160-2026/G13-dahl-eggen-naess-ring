"""Saving in a BSU (rule 9, FR-22, FR-45, Story 3.2). Pure.

Two money actions, two month steps and three facts:

- `bsu_deposit` moves money from the current account into the BSU: `transfer()` under the
  system cause `bsu_deposit`, `internal/transfer`, with `carry_parts=True`, so the BSU
  still traces back to the pengegave choice (FR-39). The first deposit opens the BSU;
  there is no separate open action. The handler refuses, in this order (NFR-7):
  `wrong_step` during the start's setup, `bsu_closed`, `amount_not_whole` for any float,
  `amount_not_positive` for 0 or below, `bsu_cap_used` when this calendar year's cap has
  nothing left, and `amount_out_of_range` above the current account (so any deposit from
  an account at or below 0). A larger deposit is then cut to the cap left, not refused
  (worked example 14), and `last_deposit` keeps what was asked for and what went in.
- `bsu_withdraw` takes the whole BSU out (`ledger.withdraw_all`): the deductions received
  leave the BSU as `out/bsu_deduction`, the rest moves to the current account with its
  parts, and the BSU is closed for the rest of the playthrough. It refuses `wrong_step`,
  then `bsu_closed`, then `no_bsu`.
- BSU interest runs at the `savings_interest` slot under `system:bsu_interest`, rule 2's
  rounding on the BSU balance when the month opens. It writes no `InterestRecord`, so the
  hub's interest chip and sheet still describe savings only.
- The December step (`december_bsu`) pays rule 9's deduction into the current account
  as `in/bsu_deduction` and adds it to `deductions_received`. `expected_deduction` is the
  one function that works it out, for the step and for the year end's line, so the line
  always equals what the step pays (it stands in for AD-4's «run the December step on a
  copy»: the step has no other input). A BSU closed earlier gets nothing.

The calendar year is `ledger.year_of(month)`: game month 1 is January. Neither action is a
choice, and the BSU never pays for anything: the `money` effect's `possible` reads the
current account only.
"""

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, StrictFloat, StrictInt

from app.features.money.engine.interest import monthly_interest
from app.features.money.engine.section import BsuRecord, LastDeposit, MoneySection
from app.shared.engine import ledger
from app.shared.engine.actions import ActionModel
from app.shared.engine.content_model import ConfigVersion
from app.shared.engine.context import KernelContext
from app.shared.engine.ledger import LedgerSection, year_of
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.rounding import round_half_up
from app.shared.engine.state import GameCore, section, with_section

# The system causes of the BSU's ledger calls (AD-9: a money action is never a choice).
BSU_DEPOSIT_CAUSE = ledger.system_cause("bsu_deposit")
BSU_WITHDRAWAL_CAUSE = ledger.system_cause("bsu_withdrawal")
BSU_INTEREST_CAUSE = ledger.system_cause("bsu_interest")
BSU_DEDUCTION_CAUSE = ledger.system_cause("bsu_deduction")
# The smallest deposit, in kroner (UX-DR44).
MIN_DEPOSIT = 1


class BsuDepositAction(ActionModel):
    """Put `amount` kroner from the current account into the BSU."""

    type: Literal["bsu_deposit"]
    amount: StrictInt | StrictFloat


class BsuWithdrawAction(ActionModel):
    """Take the whole BSU out and close it."""

    type: Literal["bsu_withdraw"]


def bsu_record(state: BaseModel) -> BsuRecord:
    return section(state, MoneySection).bsu


def is_open(record: BsuRecord) -> bool:
    """Opened by a deposit and not closed by the withdrawal (`has_bsu`)."""
    return record.opened and record.closed_month is None


def deposited_this_year(record: BsuRecord, month: int) -> int:
    """The kroner deposited in `month`'s calendar year: 0 when the record's year is
    another."""
    return record.deposited if record.deposit_year == year_of(month) else 0


def _month(state: BaseModel) -> int:
    return section(state, GameCore).current_month


def cap_left(state: BaseModel, config: ConfigVersion) -> int:
    """What this calendar year's cap still takes, never below 0."""
    deposited = deposited_this_year(bsu_record(state), _month(state))
    return max(config.figures.bsu_yearly_cap.value - deposited, 0)


def deposit_max(state: BaseModel) -> int:
    """The most a deposit may ask for: the current account (the view's `max`), never below
    0 (Story 3.3)."""
    return max(section(state, LedgerSection).current.amount, 0)


def apply_bsu_deposit[S: BaseModel](state: S, action: BsuDepositAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    record = bsu_record(state)
    if record.closed_month is not None:
        raise ActionRefused("bsu_closed")
    amount = action.amount
    if isinstance(amount, float):
        raise ActionRefused("amount_not_whole")
    if amount < MIN_DEPOSIT:
        raise ActionRefused("amount_not_positive")
    left = cap_left(state, ctx.config)
    if left < MIN_DEPOSIT:
        raise ActionRefused("bsu_cap_used")
    if amount > deposit_max(state):
        raise ActionRefused("amount_out_of_range")
    accepted = min(amount, left)
    month = _month(state)
    year = year_of(month)
    # A deposit in a new year starts the year's sum again (no reset step).
    deposited = record.deposited + accepted if record.deposit_year == year else accepted
    state = ledger.transfer(
        state,
        accepted,
        source="current",
        target="bsu",
        cause=BSU_DEPOSIT_CAUSE,
        flow_class="internal",
        part="transfer",
        carry_parts=True,
    )
    updated = record.model_copy(
        update={
            "opened": True,
            "deposit_year": year,
            "deposited": deposited,
            "last_deposit": LastDeposit(month=month, requested=amount, accepted=accepted),
        }
    )
    return _with_record(state, updated)


def apply_bsu_withdraw[S: BaseModel](state: S, action: BsuWithdrawAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    record = bsu_record(state)
    if record.closed_month is not None:
        raise ActionRefused("bsu_closed")
    if not record.opened:
        raise ActionRefused("no_bsu")
    state = ledger.withdraw_all(
        state, source="bsu", cause=BSU_WITHDRAWAL_CAUSE, clawback=record.deductions_received
    )
    return _with_record(state, record.model_copy(update={"closed_month": _month(state)}))


def withdrawal(state: BaseModel) -> tuple[int, int]:
    """What a withdrawal now would pay to the current account, and claw back."""
    clawback = bsu_record(state).deductions_received
    return section(state, LedgerSection).bsu.amount - clawback, clawback


def _with_record[S: BaseModel](state: S, record: BsuRecord) -> S:
    money = section(state, MoneySection)
    return with_section(state, money.model_copy(update={"bsu": record}))


# --- the month steps ------------------------------------------------------------------------


def apply_bsu_interest[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """Credits the month's BSU interest (rule 2) when the month opens; 0 kr makes no call."""
    basis = section(state, LedgerSection).bsu.amount
    amount = monthly_interest(basis, ctx.config.figures.bsu_interest_rate.value)
    if not amount:
        return state
    return ledger.add_interest(state, amount, account="bsu", cause=BSU_INTEREST_CAUSE)


def full_deduction(state: BaseModel, config: ConfigVersion) -> int:
    """Rule 9's deduction before the tax limit: the rate of the open month's calendar
    year's deposits up to the cap, rounded once (1 235 kr gives 124 kr; 1-4 kr gives 0 kr);
    0 for a BSU that isn't open. The year end's line names why it is cut (#306)."""
    record = bsu_record(state)
    if not is_open(record):
        return 0
    figures = config.figures
    counted = min(deposited_this_year(record, _month(state)), figures.bsu_yearly_cap.value)
    return round_half_up(figures.bsu_deduction_rate.value * counted)


def tax_fact(facts: Mapping[str, object]) -> int:
    """The fact `tax_this_year` (Story 6.5's `work` provides it), 0 when it isn't an int."""
    tax = facts.get("tax_this_year")
    return tax if isinstance(tax, int) else 0


def expected_deduction(state: BaseModel, facts: Mapping[str, object], config: ConfigVersion) -> int:
    """Rule 9's deduction for the open month's calendar year: the full deduction, never
    above the year's tax (`tax_this_year`); 0 for a BSU that isn't open."""
    return max(min(full_deduction(state, config), tax_fact(facts)), 0)


def apply_december_bsu[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """Pays and records December's deduction (rule 9); nothing at 0 kr."""
    amount = expected_deduction(state, ctx.facts, ctx.config)
    if amount <= 0:
        return state
    state = ledger.receive(
        state, amount, cause=BSU_DEDUCTION_CAUSE, flow_class="in", part="bsu_deduction"
    )
    record = bsu_record(state)
    received = record.deductions_received + amount
    return _with_record(state, record.model_copy(update={"deductions_received": received}))


# --- the facts ------------------------------------------------------------------------------


def has_bsu(state: BaseModel) -> bool:
    return is_open(bsu_record(state))


def bsu_closed(state: BaseModel) -> bool:
    return bsu_record(state).closed_month is not None


def bsu_deposited_this_year(state: BaseModel) -> int:
    return deposited_this_year(bsu_record(state), _month(state))
