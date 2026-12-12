"""Whether an open option is taken (FR-48, Stories 5.4 and 9.5). Pure.

`phone`'s option status and `explain`'s savings target both ask it, so it lives here (the
rule of two, AD-21). An option is taken when its FR-48 rule says so:

- a `once` or `one_card` option is spent by an earlier `option` choice record for it;
- any option is taken while its item's `held_flag` (a derived flag, AD-16) is set, so a
  `one_at_a_time` option (a job, the moped) is open again once it isn't held, and a gift
  that sets the flag with no choice record (the car licence, Story 8.5) counts too.

What can pay an option (`money_for`, FR-45, rule 13) lives here too: `phone`'s missing
money and `explain`'s savings-target progress must agree on it.
"""

from collections.abc import Mapping

from pydantic import BaseModel

from app.shared.engine import goals, ledger
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import OpenOption
from app.shared.engine.state import section

# The rules whose option is spent once it has been taken (FR-48).
SPENT_RULES = frozenset({"once", "one_card"})
# The options bought after debt (rule 13): goal 3's experience is refused while
# `goals.available_money` (current account plus savings, less debt) is below its price.
AFTER_DEBT_OPTIONS: frozenset[str] = frozenset({"experience"})


def taken_before(state: BaseModel, option: str) -> bool:
    """Whether an earlier `option` choice record took `option` in this playthrough."""
    return any(
        record.kind == "option" and record.event_id == option
        for record in section(state, ChoicesSection).records
    )


def held(item: OpenOption, facts: Mapping[str, object]) -> bool:
    """Whether the item's held flag is set now."""
    return item.held_flag is not None and bool(facts.get(item.held_flag))


def option_taken(state: BaseModel, item: OpenOption, facts: Mapping[str, object]) -> bool:
    """Whether `item` is taken now: spent by its FR-48 rule, or held."""
    spent = item.rule in SPENT_RULES and taken_before(state, item.id)
    return spent or held(item, facts)


def money_for(state: BaseModel, option: str) -> int:
    """What can pay `option` (FR-45, rule 13): available money after debt for the
    experience, else the current account plus savings. Never the card."""
    if option in AFTER_DEBT_OPTIONS:
        return goals.available_money(state)
    return ledger.money_for_choices(state)
