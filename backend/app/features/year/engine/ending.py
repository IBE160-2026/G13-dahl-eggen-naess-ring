"""The ending at 20 (FR-41, rule 13, Story 4.4). Pure.

After month 60 the kernel runs rule 13's check (`goal_check`) and then the `ending` slot,
where `store_ending` keeps exactly one of four endings in `year`'s section `year`, checked
in FR-41's order:

1. `loss`: a rule 8 trigger true at the end of month 59 is still true at the end of month
   60 (`triggers.loss_triggers`);
2. `real_win`: the goal is reached and ending wellbeing is at or above the trivselsmål;
3. `hollow_win`: the goal is reached, ending wellbeing below the trivselsmål;
4. `not_reached`: the goal isn't reached.

Ending wellbeing is `wellbeing.average_from_19` (months 19-60, rounded half up, rule 2);
with no month from 19 stored it counts as below the trivselsmål. Whether the goal is
reached is the stored `goals.goal_result`; a life completed before Story 3.6 has none, so
`goals.check` runs on read, and no goal is not reached. A trigger first true at the end of
month 60 is no loss, but the record keeps it (`new_at_60`) so the ending names it.

A life completed before this story has no stored ending: `ending_of` works it out on read
from the same function. The fact `ending` is the stored ending's kind. `year` imports only
`app.shared`.
"""

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.shared.engine import goals
from app.shared.engine.content_model import ConfigVersion
from app.shared.engine.context import KernelContext
from app.shared.engine.goals import GoalResult
from app.shared.engine.state import GameCore, section, with_section
from app.shared.engine.triggers import Trigger, loss_triggers, new_at_last
from app.shared.engine.wellbeing import average_from_19

EndingKind = Literal["loss", "real_win", "hollow_win", "not_reached"]


class EndingRecord(BaseModel):
    """The ending stored after month 60, with what decided it."""

    model_config = ConfigDict(frozen=True)

    kind: EndingKind
    # Ending wellbeing (months 19-60, rounded half up); None with no month from 19 stored.
    wellbeing: int | None
    # The trivselsmål it was judged against (config's `wellbeing_threshold`).
    threshold: int
    # Rule 13's check: the goal was reached.
    reached: bool
    # The triggers true at the end of both month 59 and month 60, in rule 8's order.
    loss_triggers: tuple[Trigger, ...] = ()
    # The triggers first true at the end of month 60: no loss, but the ending names them.
    new_at_60: tuple[Trigger, ...] = ()


class YearSection(BaseModel):
    """`year`'s state section (Story 4.4). Every field has a default, so a document stored
    before it loads with an empty section."""

    model_config = ConfigDict(frozen=True)

    # The ending after month 60; None before it.
    ending: EndingRecord | None = None


def decide(loss: bool, reached: bool, wellbeing: int | None, threshold: int) -> EndingKind:
    """FR-41's order: loss, then real win, hollow win, goal not reached. A wellbeing equal
    to the threshold counts as at it; None counts as below it."""
    if loss:
        return "loss"
    if not reached:
        return "not_reached"
    if wellbeing is not None and wellbeing >= threshold:
        return "real_win"
    return "hollow_win"


def goal_result_of(
    state: BaseModel, facts: Mapping[str, object], config: ConfigVersion
) -> GoalResult | None:
    """The stored rule 13 check, or the check run on read for a life completed before Story
    3.6; None with no goal."""
    stored = goals.goal_result(state)
    return stored if stored is not None else goals.check(state, facts, config)


def ending_for(
    state: BaseModel, facts: Mapping[str, object], config: ConfigVersion
) -> EndingRecord:
    """The ending of a life after month 60."""
    result = goal_result_of(state, facts, config)
    reached = result is not None and result.reached
    wellbeing = average_from_19(state)
    threshold = config.figures.wellbeing_threshold.value
    lost = loss_triggers(state)
    return EndingRecord(
        kind=decide(bool(lost), reached, wellbeing, threshold),
        wellbeing=wellbeing,
        threshold=threshold,
        reached=reached,
        loss_triggers=lost,
        new_at_60=new_at_last(state),
    )


def store_ending[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The `ending` slot's handler after month 60: the ending in `year`'s section."""
    own = section(state, YearSection)
    ending = ending_for(state, ctx.facts, ctx.config)
    return with_section(state, own.model_copy(update={"ending": ending}))


def stored_ending(state: BaseModel) -> EndingRecord | None:
    """The ending stored after month 60, or None."""
    return section(state, YearSection).ending


def ending_of(
    state: BaseModel, facts: Mapping[str, object], config: ConfigVersion
) -> EndingRecord | None:
    """A completed life's ending: the stored one, or for a life completed before Story 4.4
    the same function on read. None for a life that isn't completed."""
    if section(state, GameCore).status != "completed":
        return None
    stored = stored_ending(state)
    return stored if stored is not None else ending_for(state, facts, config)


def provide_ending(state: BaseModel) -> EndingKind | None:
    """The fact `ending`: the stored ending's kind, or None before it is stored."""
    stored = stored_ending(state)
    return None if stored is None else stored.kind
