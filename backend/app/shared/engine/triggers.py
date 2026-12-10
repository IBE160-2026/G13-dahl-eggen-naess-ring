"""Rule 8's triggers at each month's end (AD-4, spine «Shared kernel: engine»). Pure.

Rule 8 has three triggers, in its order of urgency:

- `below_zero`: the current account is below 0;
- `missed_minimum`: the card minimum was missed two months in a row and the overdue
  amount is unpaid;
- `debt`: debt is above the larger of 3 × the average wage of the last three months and
  NOK 5,000.

Story 4.4 evaluates the one that exists: `below_zero`. The card and the loans come with
Epic 7, so `missed_minimum` is always false and `debt` too (debt is 0, below the NOK 5,000
floor) until then; the tests of the loss rule use prepared trigger records.

The kernel step `triggers` runs in the continue phase after the December step and before
the month closes (the spine's order). It keeps the triggers true at the end of the last two
months in the kernel section `triggers` (`TriggersSection`), written only here: `latest`
is the month just ended, `previous` the one before. That is all the loss rule after month
60 needs (the ending, Story 4.4), and Epic 7's «next month is a crisis month» reads
`latest`. The loss rule reads the records by month number, so a record from an earlier
month never counts as month 59's: a document stored before Story 4.4 in month 60 has no
month-59 record, so its life can't end in a loss (only development data can hit this).

`ledger.py` never calls this module; it reads the ledger's balances (and, with Epic 7,
facts and config).
"""

from collections.abc import Mapping
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict

from app.shared.engine.content_model import ConfigVersion
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.state import LAST_MONTH, section, with_section

Trigger = Literal["below_zero", "missed_minimum", "debt"]
# Rule 8's order of urgency.
TRIGGERS: tuple[Trigger, ...] = get_args(Trigger)


class MonthEndTriggers(BaseModel):
    """The triggers true at the end of `month`, in rule 8's order."""

    model_config = ConfigDict(frozen=True)

    month: int
    true: tuple[Trigger, ...] = ()


class TriggersSection(BaseModel):
    """The kernel section `triggers` (Story 4.4). Every field has a default, so a document
    stored before it loads with an empty section."""

    model_config = ConfigDict(frozen=True)

    # The month-end before `latest`, or None.
    previous: MonthEndTriggers | None = None
    # The last month-end evaluated, or None before the first.
    latest: MonthEndTriggers | None = None


def true_triggers(
    state: BaseModel, facts: Mapping[str, object], config: ConfigVersion
) -> tuple[Trigger, ...]:
    """The rule 8 triggers true on `state`, in rule 8's order. Only `below_zero` can be
    true until Epic 7 adds the card (`missed_minimum`) and the loans (`debt`)."""
    true: list[Trigger] = []
    if section(state, LedgerSection).current.amount < 0:
        true.append("below_zero")
    return tuple(true)


def record_triggers[S: BaseModel](
    state: S, facts: Mapping[str, object], config: ConfigVersion, month: int
) -> S:
    """The kernel step `triggers`: the triggers true at the end of `month` become `latest`,
    and the old `latest` becomes `previous`."""
    own = section(state, TriggersSection)
    record = MonthEndTriggers(month=month, true=true_triggers(state, facts, config))
    return with_section(state, own.model_copy(update={"previous": own.latest, "latest": record}))


def at_month_end(state: BaseModel, month: int) -> MonthEndTriggers | None:
    """The record of the end of `month`, or None if it isn't one of the last two."""
    own = section(state, TriggersSection)
    for record in (own.latest, own.previous):
        if record is not None and record.month == month:
            return record
    return None


def loss_triggers(state: BaseModel) -> tuple[Trigger, ...]:
    """Rule 8's loss check (FR-41): the triggers true at the end of both month 59 and
    month 60, in rule 8's order. Empty when either record is missing."""
    last = at_month_end(state, LAST_MONTH)
    before = at_month_end(state, LAST_MONTH - 1)
    if last is None or before is None:
        return ()
    return tuple(trigger for trigger in last.true if trigger in before.true)


def new_at_last(state: BaseModel) -> tuple[Trigger, ...]:
    """The triggers true at the end of month 60 and not at the end of month 59: no loss,
    but the ending names them (FR-41)."""
    last = at_month_end(state, LAST_MONTH)
    if last is None:
        return ()
    before = at_month_end(state, LAST_MONTH - 1)
    earlier = before.true if before is not None else ()
    return tuple(trigger for trigger in last.true if trigger not in earlier)
