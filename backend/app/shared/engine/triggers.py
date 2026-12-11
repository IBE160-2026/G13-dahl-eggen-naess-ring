"""Rule 8's triggers at each month's end (AD-4, spine «Shared kernel: engine»). Pure.

Rule 8 has three triggers, in its order of urgency:

- `below_zero`: the current account is below 0;
- `missed_minimum`: the card minimum was missed two months in a row and the overdue
  amount is unpaid;
- `debt`: debt is above the larger of 3 × the average wage of the last three months and
  NOK 5,000.

Story 4.4 evaluated the one that existed then, `below_zero`, and its tests of the loss rule
use prepared trigger records; Story 7.5 added the other two, below.

Story 7.5 evaluates the other two from facts and config only, never from a slice's
section: `missed_minimum` is the fact `card_minimum_missed_months` at 2 or more (the fact
is 0 once nothing is overdue), and `debt` is the fact `net_debt_excl_family` above the
larger of config's `debt_and_loan_multiplier` × the fact `average_wage_3m` and config's
`crisis_debt_floor`, compared exactly (the average is a `Fraction`). Before 18 both are
false by themselves: there is no card and no bank loan, and family loans don't count.

The kernel step `triggers` runs in the continue phase after the December step and before
the month closes (the spine's order). It keeps the triggers true at the end of the last two
months in the kernel section `triggers` (`TriggersSection`), written only here: `latest`
is the month just ended, `previous` the one before. That is all the loss rule after month
60 needs (the ending, Story 4.4), and Epic 7's «next month is a crisis month» reads
`latest`. The loss rule reads the records by month number, so a record from an earlier
month never counts as month 59's: a document stored before Story 4.4 in month 60 has no
month-59 record, so its life can't end in a loss (only development data can hit this).

**The cadence** (Story 7.5, rule 8, FR-32a, worked examples 10 and 11). Month M is *due*
a crisis when the record of month M−1's end has a true trigger and M can be a crisis
month: M is 60, or no cooldown runs (M > the last crisis month + config's
`crisis_cooldown_months`). `recheck_crisis` is the opening recheck, run by `credit`'s
`crisis_recheck` step after rule 1 up to savings interest: in a due month it checks the
triggers again on the opened state; none true keeps M as `skipped` (no stress, no
cooldown; the selection step that follows chooses the event as usual, and a quiet month
gets none), otherwise M is the section's `crisis` (`CrisisMonth`), which starts the
cooldown. Until Story 7.7 a crisis month otherwise opens as an ordinary month.

**The check before continuing** (FR-49, UX-DR26): `crisis_check(state, facts, config,
month)` is what the view reads on the after-the-plan copy: the triggers true now, the
first month after the open one a crisis can start (capped at 60, None in month 60), and in
month 60 the triggers true now that were true at the end of month 59 too (`loss`, rule 8's
loss overlap).

`ledger.py` never calls this module; it reads the ledger's balances, facts and config.
"""

from collections.abc import Mapping
from fractions import Fraction
from typing import Literal, cast, get_args

from pydantic import BaseModel, ConfigDict

from app.shared.engine.content_model import ConfigVersion
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.state import LAST_MONTH, section, with_section

Trigger = Literal["below_zero", "missed_minimum", "debt"]
# Rule 8's order of urgency.
TRIGGERS: tuple[Trigger, ...] = get_args(Trigger)
# Rule 8's missed-minimum trigger: the minimum missed this many bills in a row (Story 7.5).
MISSED_MINIMUM_MONTHS = 2


class MonthEndTriggers(BaseModel):
    """The triggers true at the end of `month`, in rule 8's order."""

    model_config = ConfigDict(frozen=True)

    month: int
    true: tuple[Trigger, ...] = ()


class CrisisMonth(BaseModel):
    """A crisis month (Story 7.5): the month it is, and the triggers true at its opening
    recheck, in rule 8's order. Its cooldown runs from `month`."""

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
    # The last crisis month (Story 7.5), or None before the first.
    crisis: CrisisMonth | None = None
    # The last month whose due crisis the opening recheck skipped (Story 7.5), or None.
    skipped: int | None = None


class CrisisCheck(BaseModel):
    """What the view shows before continuing (Story 7.5, FR-49): the triggers true now, the
    first month after the open one a crisis can start (capped at 60; None in month 60), and
    in month 60 the triggers true now and at the end of month 59 (`loss`)."""

    model_config = ConfigDict(frozen=True)

    true: tuple[Trigger, ...] = ()
    month: int | None = None
    loss: tuple[Trigger, ...] = ()


def true_triggers(
    state: BaseModel, facts: Mapping[str, object], config: ConfigVersion
) -> tuple[Trigger, ...]:
    """The rule 8 triggers true on `state`, in rule 8's order: the current account below
    0, the card minimum missed two bills in a row (`card_minimum_missed_months`), and net
    debt above the debt line (`debt_line`)."""
    true: list[Trigger] = []
    if section(state, LedgerSection).current.amount < 0:
        true.append("below_zero")
    if cast(int, facts.get("card_minimum_missed_months", 0)) >= MISSED_MINIMUM_MONTHS:
        true.append("missed_minimum")
    if Fraction(cast(int, facts.get("net_debt_excl_family", 0))) > debt_line(facts, config):
        true.append("debt")
    return tuple(true)


def debt_line(facts: Mapping[str, object], config: ConfigVersion) -> Fraction:
    """Rule 8's debt line: the larger of `debt_and_loan_multiplier` × the 3-month average wage
    (exact) and `crisis_debt_floor`. Worked example 9: 3 × 8 452 = 25 356 kr."""
    figures = config.figures
    average = cast(Fraction, facts.get("average_wage_3m", Fraction(0)))
    wages = figures.debt_and_loan_multiplier.value * Fraction(average)
    return max(wages, Fraction(figures.crisis_debt_floor.value))


def record_triggers[S: BaseModel](
    state: S, facts: Mapping[str, object], config: ConfigVersion, month: int
) -> S:
    """The kernel step `triggers`: the triggers true at the end of `month` become `latest`,
    and the old `latest` becomes `previous`."""
    own = section(state, TriggersSection)
    record = MonthEndTriggers(month=month, true=true_triggers(state, facts, config))
    return with_section(state, own.model_copy(update={"previous": own.latest, "latest": record}))


# --- the cadence (Story 7.5) -------------------------------------------------------------


def can_start(state: BaseModel, config: ConfigVersion, month: int) -> bool:
    """Whether `month` can be a crisis month: month 60 always (FR-41), otherwise when no
    cooldown runs, so `month` is past the last crisis month + `crisis_cooldown_months`."""
    if month >= LAST_MONTH:
        return True
    crisis = section(state, TriggersSection).crisis
    return crisis is None or month > crisis.month + config.figures.crisis_cooldown_months.value


def crisis_due(state: BaseModel, config: ConfigVersion, month: int) -> bool:
    """Whether `month` is due a crisis: the end of month − 1 had a true trigger, and
    `month` can be a crisis month."""
    record = at_month_end(state, month - 1)
    return record is not None and bool(record.true) and can_start(state, config, month)


def recheck_crisis[S: BaseModel](
    state: S, facts: Mapping[str, object], config: ConfigVersion, month: int
) -> S:
    """The opening recheck of `month` (rule 8, FR-32a), run by `credit`'s `crisis_recheck`
    step on the opened state. Not due: nothing changes. Due with no trigger true now: the
    crisis is skipped (`skipped`, no cooldown). Otherwise `month` is a crisis month."""
    if not crisis_due(state, config, month):
        return state
    own = section(state, TriggersSection)
    true = true_triggers(state, facts, config)
    if not true:
        return with_section(state, own.model_copy(update={"skipped": month}))
    crisis = CrisisMonth(month=month, true=true)
    return with_section(state, own.model_copy(update={"crisis": crisis}))


def crisis_in(state: BaseModel, month: int) -> CrisisMonth | None:
    """The crisis month `month` is, or None (Story 7.7 reads it)."""
    crisis = section(state, TriggersSection).crisis
    return crisis if crisis is not None and crisis.month == month else None


def skipped_in(state: BaseModel, month: int) -> bool:
    """Whether the opening recheck skipped `month`'s due crisis."""
    return section(state, TriggersSection).skipped == month


def first_crisis_month(state: BaseModel, config: ConfigVersion, month: int) -> int | None:
    """The first month after the open month `month` that can be a crisis month: the next
    month, or the first after the cooldown, never past 60; None in month 60."""
    if month >= LAST_MONTH:
        return None
    first = month + 1
    crisis = section(state, TriggersSection).crisis
    if crisis is not None:
        first = max(first, crisis.month + config.figures.crisis_cooldown_months.value + 1)
    return min(first, LAST_MONTH)


def crisis_check(
    state: BaseModel, facts: Mapping[str, object], config: ConfigVersion, month: int
) -> CrisisCheck:
    """The check before continuing from open month `month` (FR-49, UX-DR26), on `state`
    with its own `facts` (the view passes the after-the-plan copy)."""
    true = true_triggers(state, facts, config)
    loss: tuple[Trigger, ...] = ()
    if month >= LAST_MONTH:
        before = at_month_end(state, LAST_MONTH - 1)
        earlier = before.true if before is not None else ()
        loss = tuple(trigger for trigger in true if trigger in earlier)
    return CrisisCheck(true=true, month=first_crisis_month(state, config, month), loss=loss)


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
