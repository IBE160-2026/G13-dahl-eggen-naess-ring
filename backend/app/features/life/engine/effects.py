"""The `life` slice's option effects (AD-21, Story 2.5): their params, `possible` and `apply`. Pure.

`lists.yaml` names `life` as the owner of four kinds, the events' own effects:

- `money`: a one-off amount at the pick, signed whole kroner (never 0). Negative is paid
  from the current account through `ledger.pay` (flow `out`, part `purchases`), positive
  is received through `ledger.receive` (flow `in`, part `other`). A cost is paid by
  FR-45's row `choice` (Story 3.4): savings cover what the current account lacks. It is
  possible only if the money a choice can use covers it (`ledger.missing_for_choice`,
  the current account plus savings, #123). Story 7.2: a `card_payable` cost while card
  use is on (`ledger.card_use`, from `credit`'s facts) goes whole on the card when it fits
  under the room left, and is possible then too; one that doesn't fit is paid whole from
  the accounts, and the ledger marks it declined for the result screen. #541 (the group's
  decision 2026-12-13, so the player doesn't owe both family and the card): in the open
  event's own options (`for_event`, from `event_choice` and the event screen), the kroner
  family gave for that event this month (`credit`'s fact `family_money_for_event`) pay a
  card-payable cost from the accounts first, and only the rest follows the card as above
  (`ledger.pay`'s `accounts_first`). No other cost reads it.
- `monthly_cost`: a cost a month (> 0). It isn't paid at the pick: it is stored in the
  `life` section with the choice's cause, and `money`'s everyday-cost step charges it from
  the next month on. Always possible.
- `flag_set`, `flag_clear`: a content flag and the text that tells the player (FR-35).
  The content check allows only listed, non-derived flags (AD-16). Always possible.

Each `apply` writes the `life` section, or the ledger through `ledger.py`, and nothing
else. Wellbeing isn't an effect: it is a kernel writer (Story 2.7), so `stress` and
`social` stay option fields stored on the choice record.
"""

from dataclasses import replace
from types import MappingProxyType
from typing import Any, Self

from pydantic import BaseModel, Field, model_validator

from app.features.life.engine.section import LifeSection, RecurringCost
from app.shared.engine import ledger
from app.shared.engine.content_model import EffectParams, Name, Text
from app.shared.engine.context import KernelContext, ViewContext
from app.shared.engine.state import GameCore, section, with_section

MONEY = "money"
MONTHLY_COST = "monthly_cost"
FLAG_SET = "flag_set"
FLAG_CLEAR = "flag_clear"
# #541: `credit`'s fact, the kroner family gave for the open event this month.
FAMILY_MONEY_FACT = "family_money_for_event"
# The key `for_event` copies it to, so only the open event's own options read it.
_EVENT_FAMILY_MONEY = "life:event_family_money"


class MoneyParams(EffectParams):
    """`{kind: money, amount, card_payable}`: signed whole kroner at the pick."""

    amount: int
    card_payable: bool = False

    @model_validator(mode="after")
    def _a_real_amount(self) -> Self:
        if self.amount == 0:
            raise ValueError("a money effect needs an amount other than 0")
        if self.card_payable and self.amount > 0:
            raise ValueError("card_payable needs a cost (a negative amount)")
        return self

    def money(self) -> int:
        return self.amount

    def amounts(self) -> list[tuple[str, int]]:
        return [("amount", abs(self.amount))]

    def exclusive_key(self) -> str | None:
        return "money"

    def result_line(self) -> tuple[str, int] | None:
        return ("spent" if self.amount < 0 else "received", self.amount)


class MonthlyCostParams(EffectParams):
    """`{kind: monthly_cost, amount, card_payable, binding_months}`: kroner a month."""

    amount: int = Field(gt=0)
    card_payable: bool = False
    binding_months: int = Field(default=0, ge=0)

    def monthly_cost(self) -> int:
        return self.amount

    def amounts(self) -> list[tuple[str, int]]:
        return [("amount", self.amount)]

    def exclusive_key(self) -> str | None:
        return "monthly cost"

    def result_line(self) -> tuple[str, int] | None:
        return (MONTHLY_COST, -self.amount)


class FlagParams(EffectParams):
    """A content flag and the text that tells the player it opened or closed (FR-35)."""

    flag: Name
    text: Text

    def changed_flag(self) -> str | None:
        return self.flag

    def exclusive_key(self) -> str | None:
        return f"the flag {self.flag}"

    def result_text(self) -> str | None:
        return self.text


class FlagSetParams(FlagParams):
    """`{kind: flag_set, flag, text}`."""

    def flags_set(self) -> frozenset[str]:
        return frozenset({self.flag})

    def result_line(self) -> tuple[str, int] | None:
        return (FLAG_SET, 0)


class FlagClearParams(FlagParams):
    """`{kind: flag_clear, flag, text}`."""

    def result_line(self) -> tuple[str, int] | None:
        return (FLAG_CLEAR, 0)


# --- the open event's own options (#541) --------------------------------------------------


def for_event[C: (KernelContext, ViewContext)](ctx: C) -> C:
    """`ctx` for the open event's own options (#541): the kroner family gave for the event
    this month (`credit`'s fact) reach the `money` effect, which pays a card-payable cost
    from the accounts first up to them. Every other caller (an open option, a crisis step)
    passes its `ctx` as it is, so no other cost reads them."""
    family = ctx.facts.get(FAMILY_MONEY_FACT, 0)
    if not isinstance(family, int) or family <= 0:
        return ctx
    return replace(ctx, facts=MappingProxyType({**ctx.facts, _EVENT_FAMILY_MONEY: family}))


def accounts_first(params: MoneyParams, ctx: Any) -> int:
    """The kroner a card-payable cost pays from the accounts before the card (#541): the
    family money `for_event` passed on, else 0."""
    if not params.card_payable:
        return 0
    family = ctx.facts.get(_EVENT_FAMILY_MONEY, 0)
    return family if isinstance(family, int) else 0


# --- possible ---------------------------------------------------------------------------


def _card(params: MoneyParams, ctx: Any) -> ledger.CardUse | None:
    """The card as a payment source for a card-payable cost (Story 7.2); else None."""
    return ledger.card_use(ctx.facts) if params.card_payable else None


def money_possible(state: BaseModel, params: MoneyParams, ctx: Any) -> bool:
    """Money in always fits; a cost only if the card takes it whole (a card-payable one,
    card use on, Story 7.2), or what is left after family's money for the event (#541),
    or the current account and savings together cover it (FR-45, Story 3.4): the one
    ledger function the view's «Mangler» reads."""
    cost = params.cost()
    missing = ledger.missing_for_choice(
        state, cost, card=_card(params, ctx), accounts_first=accounts_first(params, ctx)
    )
    return cost == 0 or missing == 0


def always_possible(state: BaseModel, params: EffectParams, ctx: Any) -> bool:
    return True


# --- apply ------------------------------------------------------------------------------


def apply_money[S: BaseModel](state: S, params: MoneyParams, cause: str, ctx: Any) -> S:
    if params.amount < 0:
        return ledger.pay(
            state,
            -params.amount,
            cause=cause,
            flow_class="out",
            part="purchases",
            row="choice",
            card=_card(params, ctx),
            accounts_first=accounts_first(params, ctx),
        )
    return ledger.receive(state, params.amount, cause=cause, flow_class="in", part="other")


def apply_monthly_cost[S: BaseModel](
    state: S, params: MonthlyCostParams, cause: str, ctx: Any
) -> S:
    """Stored, not paid: `money`'s everyday-cost step charges it from the next month
    (Story 3.3)."""
    life = section(state, LifeSection)
    cost = RecurringCost(
        amount=params.amount,
        card_payable=params.card_payable,
        binding_months=params.binding_months,
        cause=cause,
        from_month=section(state, GameCore).current_month + 1,
    )
    return with_section(state, life.model_copy(update={"costs": [*life.costs, cost]}))


def apply_flag_set[S: BaseModel](state: S, params: FlagSetParams, cause: str, ctx: Any) -> S:
    life = section(state, LifeSection)
    flags = sorted({*life.flags, params.flag})
    return with_section(state, life.model_copy(update={"flags": flags}))


def apply_flag_clear[S: BaseModel](state: S, params: FlagClearParams, cause: str, ctx: Any) -> S:
    life = section(state, LifeSection)
    flags = [flag for flag in life.flags if flag != params.flag]
    return with_section(state, life.model_copy(update={"flags": flags}))
