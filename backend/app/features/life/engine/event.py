"""A choice in a regular event (FR-13, FR-45, FR-36): `event_choice` and its handler. Pure.

The month's event is the item stored in the kernel's `selection` section (AD-8); Story
2.6's selection step writes it, and until then tests prepare it. The handler refuses
before it changes anything: `wrong_step` while a setup step (the look or the gift) is
still open or the month's event is the card warning (Story 7.6, answered with its own
action), `already_chosen` when no event waits for a choice (it was made, or the
month has none), and `invalid_option` for an index outside the list (no negative
indexing) or an option that isn't possible now: every effect's `possible` must hold on
the state before the option, so an option whose cost the current account and savings
together can't cover is refused (FR-45, Story 3.4; the view shows it locked with the
missing amount, from the same `ledger.missing_for_choice`). A cost savings can cover is
paid with an automatic transfer from savings in front of it. An option with an effect that
names its own action (Story 7.4: family help, answered by `credit`'s `ask_family`) is
refused `invalid_option` here.

Then it records the choice with the option's wellbeing (applied from Story 2.7),
applies the option's effects in content order under the choice's cause (AD-9, AD-21),
and appends the result with the balances around it and the effects' lines. Both the
check and the effects get `for_event(ctx)` (#541): money family gave for this event this
month pays a card-payable cost from the accounts before the card.
"""

from typing import Literal

from pydantic import BaseModel

from app.features.life.engine.effects import for_event
from app.shared.engine.actions import ActionModel
from app.shared.engine.choices import record_choice
from app.shared.engine.content_model import Event, LibraryVersion
from app.shared.engine.context import KernelContext
from app.shared.engine.effects import apply_effects, option_possible, own_action
from app.shared.engine.facts import event_flags_set
from app.shared.engine.ledger import LedgerSection, choice_cause
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.results import append_result
from app.shared.engine.selection import CARD_WARNING, open_event
from app.shared.engine.state import GameCore, section
from app.shared.engine.view import pending_for

SETUP_STEPS = ("setup_avatar", "setup_gift")


class EventChoiceAction(ActionModel):
    """Answer the month's event with the option at index `option`."""

    type: Literal["event_choice"]
    option: int


def month_event(state: BaseModel, library: LibraryVersion) -> Event | None:
    """The month's event while it waits for a choice, from the pinned library. None when
    the month's event is the card warning (Story 7.6), which is `credit`'s and no library
    event; any other id missing from the pinned library still fails loudly."""
    stored = open_event(state)
    if stored is None or stored.id == CARD_WARNING:
        return None
    event = library.event(stored.id)
    if not isinstance(event, Event):
        raise ValueError(f"the selection stored {stored.id}, which isn't a regular event")
    return event


def apply_event_choice[S: BaseModel](state: S, action: EventChoiceAction, ctx: KernelContext) -> S:
    core = section(state, GameCore)
    pending = pending_for(core, ctx.facts, state)
    if pending in SETUP_STEPS:
        raise ActionRefused("wrong_step")
    if pending != "event":
        raise ActionRefused("already_chosen")
    stored = open_event(state)
    event = month_event(state, ctx.content)
    if stored is None:
        raise ValueError("pending is event, so the month holds an open event")
    if event is None:
        # The month's event is another slice's, the card warning (Story 7.6).
        raise ActionRefused("wrong_step")
    index = action.option
    if not 0 <= index < len(event.options):
        raise ActionRefused("invalid_option")
    option = event.options[index]
    if own_action(option.effects, ctx.effects) is not None:
        raise ActionRefused("invalid_option")
    # #541: family's money for this event pays its cost from the accounts first.
    event_ctx = for_event(ctx)
    if not option_possible(state, option.effects, ctx.effects, event_ctx):
        raise ActionRefused("invalid_option")

    # Every refusal is above; the writes follow.
    state, seq = record_choice(
        state,
        month=core.current_month,
        event_id=event.id,
        event_version=stored.version,
        option=index,
        stress=option.stress,
        social=option.social,
    )
    before = section(state, LedgerSection)
    state, lines = apply_effects(state, option.effects, choice_cause(seq), event_ctx)
    after = section(state, LedgerSection)
    state, _ = append_result(
        state,
        choice=seq,
        event_id=event.id,
        option=index,
        lines=lines,
        current_before=before.current.amount,
        current_after=after.current.amount,
        savings_before=before.savings.amount,
        savings_after=after.savings.amount,
        # The facts were merged before this action (pipeline), so these are the flags
        # before the choice: the room compares them with the flags after (Story 8.6).
        flags_before=event_flags_set(ctx.facts),
    )
    return state
