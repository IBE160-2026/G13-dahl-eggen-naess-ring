"""Typed facts (AD-16, AD-21). Pure.

Each fact is declared here by name and default, and provided by one registered
provider in the slice that owns the field. `merged_facts` merges them; a declared
fact with no provider takes its default. Other slices read the facts, never the field.

Content sees a typed fact only as a derived flag (AD-16): each flag `lists.yaml` marks
`derived: true` is the boolean fact of the same name, declared here with the default
false (`DERIVED_FLAGS`), and set while its provider says true. Story 2.6 declares them
all; the slices that own them (belongings, work, money, credit) register providers.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType
from typing import TYPE_CHECKING

from pydantic import BaseModel

if TYPE_CHECKING:
    from app.shared.engine.kernel import Kernel


@dataclass(frozen=True, slots=True)
class FactDeclaration:
    name: str
    # What the fact holds, for readers; the provider returns a value of this type.
    type_name: str
    default: object


# The facts content may require or block as derived flags (AD-16), in `lists.yaml` order:
# the boolean facts that mirror a typed field, every one of its `derived: true` flags.
DERIVED_FLAGS: tuple[str, ...] = (
    "owns_moped",
    "has_moped_licence",
    "has_car_licence",
    "borrows_car",
    "car_licence_gift_missed",
    "has_job",
    "has_full_time_job",
    "has_summer_job",
    "has_bsu",
    "has_card",
    "has_consumer_loan",
    "has_payment_plan",
)

FACTS: Mapping[str, FactDeclaration] = MappingProxyType(
    {
        # The player's life goal, provided by `life` (FR-9).
        "life_goal": FactDeclaration("life_goal", "LifeGoal | None", None),
        # An avatar look is stored, provided by `life` (FR-10).
        "avatar_done": FactDeclaration("avatar_done", "bool", False),
        # The pengegave choice is made, provided by `life` (FR-11).
        "gift_done": FactDeclaration("gift_done", "bool", False),
        # The monthly costs started by choices and not stopped, in whole kroner, provided
        # by `life` (Story 2.5; charged by Story 3.3's everyday-cost step).
        "fixed_costs": FactDeclaration("fixed_costs", "int", 0),
        # The monthly costs choices started, each an `EverydayCost` (`shared/engine/
        # costs.py`) in the order they started, stopped ones included; provided by `life`
        # and charged by `money` (Story 3.3).
        "everyday_costs": FactDeclaration("everyday_costs", "tuple[EverydayCost, ...]", ()),
        # The spending level (rule 16, Story 3.3), provided by `money`: `low`, `normal` or
        # `high`; a change applies from next month, so this is the level in use.
        "spending_level": FactDeclaration("spending_level", "SpendingLevel", "normal"),
        # The level of the open month's spending, or None in a month with none (no wage, or
        # nothing left on the current account), provided by `money`: rule 12's spending row.
        "spending_this_month": FactDeclaration("spending_this_month", "SpendingLevel | None", None),
        # The mobile and transport ticket the open month charged from 18 (rule 14), in
        # whole kroner, provided by `money`; 0 before 18 (Story 3.3).
        "own_bills": FactDeclaration("own_bills", "int", 0),
        # The level next month spends at (Story 6.3): the one picked this month, else the
        # one in use, provided by `money`; the job view's previews read it.
        "next_spending_level": FactDeclaration("next_spending_level", "SpendingLevel", "normal"),
        # The open month's wage after tax, in whole kroner, that spending is a share of
        # (rule 16), provided by `work` (Story 6.3): the wage less the month's tax (Story
        # 6.5), never below 0.
        "wage_after_tax": FactDeclaration("wage_after_tax", "int", 0),
        # The open month's paid work hours as weekly hours, exact (rule 12's weekly work
        # hours: paid twelfths / 52), provided by `work` (Story 6.3); 0 without a job.
        "weekly_work_hours": FactDeclaration("weekly_work_hours", "Fraction", Fraction(0)),
        # Rule 8's average wage: the wages paid at the income steps of the open month and
        # the two before, / 3, exact; months with none count 0. Provided by `work`.
        "average_wage_3m": FactDeclaration("average_wage_3m", "Fraction", Fraction(0)),
        # The experience goal's purchase is made (rule 13); no provider until its story.
        "experience_bought": FactDeclaration("experience_bought", "bool", False),
        # The ending stored after month 60 (FR-41, Story 4.4), provided by `year`: `loss`,
        # `real_win`, `hollow_win` or `not_reached`; None before it is stored.
        "ending": FactDeclaration("ending", "EndingKind | None", None),
        # The open month's wage in whole kroner when all three months of rule 8 paid one
        # above 0, else None; provided by `work` (Story 6.3).
        "steady_monthly_wage": FactDeclaration("steady_monthly_wage", "int | None", None),
        # The BSU (rule 9, Story 3.2), provided by `money`: it was withdrawn and closed for
        # the rest of the playthrough, and the kroner deposited in it this calendar year.
        # `has_bsu` (opened and not closed) is a derived flag below.
        "bsu_closed": FactDeclaration("bsu_closed", "bool", False),
        "bsu_deposited_this_year": FactDeclaration("bsu_deposited_this_year", "int", 0),
        # The tax calculated for this calendar year under rule 3, in whole kroner; the BSU
        # deduction is limited to it. Provided by `work` (Story 6.5): the tax charged in
        # the open month's game year so far, the year's tax once December's step has run.
        "tax_this_year": FactDeclaration("tax_this_year", "int", 0),
        # How many card bills in a row missed their minimum while an overdue amount is
        # still owed, else 0 (rule 5, rule 8's missed-minimum trigger), provided by
        # `credit` (Story 7.1).
        "card_minimum_missed_months": FactDeclaration("card_minimum_missed_months", "int", 0),
        # Card use («Bruk kortet») is on for a card held, and the card's limit in kroner (0
        # without a card), provided by `credit` (Story 7.2): `ledger.card_use` reads them,
        # and `ledger.pay` works the room left out live from the limit, since a step's
        # facts are merged once and a second card payment in it must see the first.
        "card_use_on": FactDeclaration("card_use_on", "bool", False),
        "card_limit": FactDeclaration("card_limit", "int", 0),
        # Rule 8's net debt in whole kroner, provided by `credit` (Story 7.5): the card,
        # consumer loans and payment plans, less a positive current account and savings
        # (not BSU), never below 0; family loans don't count. Rule 8's debt trigger reads it.
        "net_debt_excl_family": FactDeclaration("net_debt_excl_family", "int", 0),
        # A family loan is running (rule 4, FR-27), provided by `credit` (Story 7.4): family
        # lends nothing more while it runs; `explain`'s D7 shows while it does (#419). Not a
        # derived flag: no content reads it.
        "has_family_loan": FactDeclaration("has_family_loan", "bool", False),
        # The open month's family-loan instalment couldn't be covered in full and moved to
        # the end of the loan (rule 4), provided by `credit` (Story 7.4): rule 12's row
        # «a postponed family-loan instalment» reads it at the month's wellbeing step.
        "family_instalment_postponed": FactDeclaration(
            "family_instalment_postponed", "bool", False
        ),
        # The kroner a taken family loan or gift for the open event brought this month, else
        # 0, provided by `credit` (#541): `life` pays the event's own card-payable cost from
        # the accounts first up to it, so the player doesn't owe both family and the card.
        # Not a derived flag: no content reads it.
        "family_money_for_event": FactDeclaration("family_money_for_event", "int", 0),
        # The open month's crisis waits for its steps (Story 7.7, FR-32b, FR-32c), provided by
        # `credit`: its run exists, the selection stored its crisis event for the month, and
        # it hasn't ended. The view's `pending` row `crisis_step` reads it.
        "crisis_open": FactDeclaration("crisis_open", "bool", False),
        # The open crisis step may offer the payment plan (Story 7.8, FR-32b, #498), provided
        # by `credit`: a crisis is open, the card owes something, no plan runs and the plan's
        # first instalment lands by month 60. Whether the stored crisis event has the
        # option's text is content, left to the reader: `explain`'s D20 checks it. Not a
        # derived flag: no content reads it.
        "payment_plan_offered": FactDeclaration("payment_plan_offered", "bool", False),
        # What the applied activities of the open month's game year cost, by activity kind
        # (FR-57, worked example 25, Story 9.5), provided by `work`: `(kind, kroner)` for
        # each kind with a cost above 0, sorted by kind. Applied only, never planned.
        "activity_spend_this_year": FactDeclaration(
            "activity_spend_this_year", "tuple[tuple[str, int], ...]", ()
        ),
        # What the applied activities of last game year cost in all, December included
        # (FR-57, Story 9.5), provided by `work`: only in January of years 2-5 (months 13,
        # 25, 37, 49), and None then too when nothing was spent last year.
        "activity_spend_last_year": FactDeclaration("activity_spend_last_year", "int | None", None),
        # The invitations that arrived in the playthrough's lived months, and how many of
        # them had their activity applied in their month (#299), provided by `work`: the
        # playtest record's CM-4 count (FR-50). Not a derived flag: no content reads them.
        "invitations_received": FactDeclaration("invitations_received", "int", 0),
        "invitations_applied": FactDeclaration("invitations_applied", "int", 0),
        # The card declined a card-payable activity of the lived month (the one before the
        # open month, or month 60 on a completed life) and the accounts paid it (#411,
        # FR-26), provided by `work`: `credit`'s month-summary row «Kortet ble avvist»
        # reads it, since the activity's ledger entry is gone once the next month opens.
        "activity_card_declined": FactDeclaration("activity_card_declined", "bool", False),
        # The content flags that are set (`flag_set` and `flag_clear` effects), provided
        # by `life` from its `flags`; the selection step reads them for `requires_flags`
        # and `blocks_flags` beside the derived flags (Story 2.6).
        "content_flags": FactDeclaration("content_flags", "frozenset[str]", frozenset()),
        # The derived flags, each false until the slice that owns it provides it.
        **{name: FactDeclaration(name, "bool", False) for name in DERIVED_FLAGS},
    }
)


def merged_facts(state: BaseModel, kernel: "Kernel") -> Mapping[str, object]:
    """Every declared fact for `state`: its provider's value, or its default."""
    values = {name: declaration.default for name, declaration in FACTS.items()}
    for provider in kernel.facts:
        values[provider.name] = provider.provide(state)
    return MappingProxyType(values)


def derived_flags_set(facts: Mapping[str, object]) -> frozenset[str]:
    """The derived flags that are set: each one whose boolean fact is true."""
    return frozenset(name for name in DERIVED_FLAGS if bool(facts.get(name)))


def event_flags_set(facts: Mapping[str, object]) -> frozenset[str]:
    """The flags an event's `requires_flags` and `blocks_flags` read: the content flags
    that are set (fact `content_flags`) and the derived flags that are set. The content
    flags must be a collection of names: a string would read as one flag per character."""
    content = facts.get("content_flags") or ()
    if not isinstance(content, (set, frozenset, list, tuple)):
        raise TypeError(f"content_flags must be a collection of flag names, not {content!r}")
    return frozenset(content) | derived_flags_set(facts)


def default_facts() -> Mapping[str, object]:
    """The facts with no state (no playthrough): every default."""
    return MappingProxyType({name: d.default for name, d in FACTS.items()})
