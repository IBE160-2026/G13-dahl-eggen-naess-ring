"""Fixed and everyday costs (rule 14, FR-23, FR-45, Story 3.3): two month steps and the
`own_bills` fact. Pure.

- The fixed-cost step (`fixed_costs` slot) charges the player's own bills from the month
  they turn `own_bills_age` (18, month 37 on; rule 11's age): the mobile subscription
  (`cost_mobile`) under `system:mobile`, then, while the fact `owns_moped` is false, the
  transport ticket (`cost_transport_ticket`) under `system:transport`. Before that age the
  parents pay. Moped insurance and fuel are Story 8.3's (`belongings`, order 20). It
  records what it charged in `money.bills`.
- The everyday-cost step (`everyday_costs` slot, before spending) charges each cost an
  option started (the fact `everyday_costs`, provided by `life`) that is due this month
  (`costs.charged_in`): from `from_month`, up to the month it was stopped in, under the
  starting choice's cause, in list order. A cost stored before this story whose
  `from_month` has passed is charged from the first month that opens with this code;
  missed months are never charged back.

Both book `out/costs` by FR-45's row `always`: savings cover what the current account
lacks as far as they reach (Story 3.4, an automatic transfer `ledger.pay` books in front),
and the rest is charged even below 0. Story 7.2: a `card_payable` everyday cost while card
use is on (`ledger.card_use`, from `credit`'s facts) goes whole on the card when it fits
under the room left, else the row pays it whole and the ledger marks it declined (the
month summary's «Kortet ble avvist»); the mobile and the ticket are never card-payable
(FR-45's «always» row). `money` never reads `life`'s
section; it reads costs only through the fact. A month step never refuses.
"""

from collections.abc import Mapping

from pydantic import BaseModel

from app.features.money.engine.section import BillsRecord, MoneySection
from app.shared.engine import ledger
from app.shared.engine.content_model import ConfigVersion
from app.shared.engine.context import KernelContext
from app.shared.engine.costs import EverydayCost, charged_in
from app.shared.engine.selection import age_in_months
from app.shared.engine.state import GameCore, section, with_section

MONTHS_PER_YEAR = 12
# The system causes of the player's own bills (AD-9).
MOBILE_CAUSE = ledger.system_cause("mobile")
TRANSPORT_CAUSE = ledger.system_cause("transport")


def pays_own_bills(month: int, config: ConfigVersion) -> bool:
    """Whether the player pays mobile and transport in game month `month` (rule 14)."""
    return age_in_months(month) >= config.figures.own_bills_age.value * MONTHS_PER_YEAR


def first_bills_month(month: int, config: ConfigVersion) -> bool:
    """Whether `month` is the month the player turns `own_bills_age` (the summary's line)."""
    return age_in_months(month) == config.figures.own_bills_age.value * MONTHS_PER_YEAR


def own_bills_due(config: ConfigVersion, owns_moped: bool) -> list[tuple[str, int]]:
    """The bills from 18 as (cause, kroner), in order: the mobile, then the ticket
    without a moped."""
    figures = config.figures
    bills = [(MOBILE_CAUSE, figures.cost_mobile.value)]
    if not owns_moped:
        bills.append((TRANSPORT_CAUSE, figures.cost_transport_ticket.value))
    return bills


def _charge[S: BaseModel](
    state: S, amount: int, cause: str, card: ledger.CardUse | None = None
) -> S:
    if amount <= 0:
        return state
    # Row `always`: covered from savings first (Story 3.4), then charged even below 0; on
    # the card first when it is given and the whole cost fits (Story 7.2).
    return ledger.pay(
        state, amount, cause=cause, flow_class="out", part="costs", row="always", card=card
    )


def apply_fixed_costs[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """Charges the mobile and the ticket from 18 and records what it charged."""
    if not pays_own_bills(month, ctx.config):
        return state
    charged = 0
    for cause, amount in own_bills_due(ctx.config, bool(ctx.facts.get("owns_moped"))):
        state = _charge(state, amount, cause)
        charged += max(amount, 0)
    money = section(state, MoneySection)
    record = BillsRecord(month=month, amount=charged)
    return with_section(state, money.model_copy(update={"bills": record}))


def everyday_costs(facts: Mapping[str, object]) -> tuple[EverydayCost, ...]:
    """The fact `everyday_costs`, () when no slice provides it."""
    costs = facts.get("everyday_costs")
    if not isinstance(costs, (tuple, list)):
        return ()
    return tuple(cost for cost in costs if isinstance(cost, EverydayCost))


def apply_everyday_costs[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """Charges each everyday cost due in `month` under its starting choice's cause, on the
    card when it is card-payable and card use is on (Story 7.2)."""
    card = ledger.card_use(ctx.facts)
    for cost in everyday_costs(ctx.facts):
        if charged_in(cost, month):
            state = _charge(state, cost.amount, cost.id, card if cost.card_payable else None)
    return state


def own_bills(state: BaseModel) -> int:
    """`own_bills`: what the open month charged for the mobile and the ticket, else 0."""
    record = section(state, MoneySection).bills
    month = section(state, GameCore).current_month
    return record.amount if record is not None and record.month == month else 0
