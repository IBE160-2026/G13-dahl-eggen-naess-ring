"""The spending level and the month's spending (rule 16, FR-23, FR-45, Story 3.3). Pure.

- The money action `set_spending_level{level}` picks `low`, `normal` or `high` for next
  month. It refuses `wrong_step` during the start's setup (NFR-7); a level outside the
  three, null or omitted is `invalid_input` at the request. Choosing a level other than
  the one in use sets `chosen`, and choosing the one in use again clears it. It is no
  choice and changes no wellbeing by itself.
- The spending step (`everyday_costs` slot, after the costs) makes `chosen` the level,
  then spends `round_half_up(spending_shares[level] × wage_after_tax)`, never more than
  the current account holds at that point: FR-45's row `current`, which never takes it
  below 0 and never draws on savings. With no wage (`wage_after_tax` 0 until Epic 6) it
  spends nothing. It records `money.spent` every month, 0 kr included. Story 7.2: with card
  use on (`ledger.card_use`), spending goes on the card first as far as it fits under the
  room left after the costs, and only the rest comes from the current account, up to what
  it holds; that rest is never a declined purchase (rule 16, FR-23).
- The facts: `spending_level` is the level in use; `next_spending_level` (Story 6.3) the
  level next month spends at, for the job view's previews; `spending_this_month` is the
  level of the open month's spending when it spent above 0, else None, rule 12's spending
  row (the social change is the kernel's wellbeing step, not a choice cause).
"""

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel

from app.features.money.engine.section import MoneySection, SpendingRecord, SpentRecord
from app.shared.engine import ledger
from app.shared.engine.actions import ActionModel
from app.shared.engine.content_model import ConfigVersion, SpendingLevel
from app.shared.engine.context import KernelContext
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.rounding import round_half_up
from app.shared.engine.state import GameCore, section, with_section

# The system cause of the month's spending (AD-9).
SPENDING_CAUSE = ledger.system_cause("spending")


class SetSpendingLevelAction(ActionModel):
    """Spend at `level` from next month."""

    type: Literal["set_spending_level"]
    level: SpendingLevel


def spending_record(state: BaseModel) -> SpendingRecord:
    return section(state, MoneySection).spending


def wage_after_tax(facts: Mapping[str, object]) -> int:
    """The fact `wage_after_tax`, 0 when no slice provides it (until Epic 6)."""
    wage = facts.get("wage_after_tax")
    return wage if isinstance(wage, int) and not isinstance(wage, bool) and wage > 0 else 0


def spending_amount(level: SpendingLevel, wage: int, config: ConfigVersion) -> int:
    """The level's share of the wage after tax, rounded half up (rule 2)."""
    return round_half_up(config.figures.spending_shares.value[level] * wage)


def apply_set_spending_level[S: BaseModel](
    state: S, action: SetSpendingLevelAction, ctx: KernelContext
) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    record = spending_record(state)
    chosen = None if action.level == record.level else action.level
    money = section(state, MoneySection)
    updated = record.model_copy(update={"chosen": chosen})
    return with_section(state, money.model_copy(update={"spending": updated}))


def apply_spending[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The month's spending after the costs: the chosen level first, then the level's
    share of the wage, capped at the current account; records it, 0 kr included."""
    record = spending_record(state)
    if record.chosen is not None:
        record = SpendingRecord(level=record.chosen)
    wanted = spending_amount(record.level, wage_after_tax(ctx.facts), ctx.config)
    card = ledger.card_use(ctx.facts)
    room = ledger.card_room(state, card)
    amount = min(wanted, room + max(section(state, LedgerSection).current.amount, 0))
    if amount > 0:
        state = ledger.pay(
            state,
            amount,
            cause=SPENDING_CAUSE,
            flow_class="out",
            part="spending",
            row="current",
            card=card,
        )
    spent = SpentRecord(month=month, level=record.level, amount=max(amount, 0))
    money = section(state, MoneySection)
    return with_section(state, money.model_copy(update={"spending": record, "spent": spent}))


def spent_this_month(state: BaseModel) -> SpentRecord | None:
    """The open month's spending record when it spent above 0, else None."""
    spent = section(state, MoneySection).spent
    month = section(state, GameCore).current_month
    if spent is None or spent.month != month or spent.amount <= 0:
        return None
    return spent


def provide_spending_level(state: BaseModel) -> SpendingLevel:
    """`spending_level`: the level in use."""
    return spending_record(state).level


def provide_next_spending_level(state: BaseModel) -> SpendingLevel:
    """`next_spending_level` (Story 6.3): the level next month spends at, the one picked
    this month or else the one in use."""
    record = spending_record(state)
    return record.chosen if record.chosen is not None else record.level


def provide_spending_this_month(state: BaseModel) -> SpendingLevel | None:
    """`spending_this_month`: the open month's spending level, None with no spending."""
    spent = spent_this_month(state)
    return spent.level if spent is not None else None
