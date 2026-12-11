"""The pengegave choice (FR-11, AG-25): the `gift_choice` action and its handler. Pure.

The gift event's options are candidates, and one eligibility check decides which a
player sees for the drawn amount: a save option always, a purchase only when the gift
is in its range and covers its price. Today the candidates come from content; in V2
the AI game master may propose them, and the same check still decides.

The handler refuses before it changes anything: `wrong_step` while the look step is
still open, `already_chosen` when `pending` is otherwise not `setup_gift`,
`invalid_option` for an index outside the list (no negative indexing) or an option not
eligible now. Then it records the choice, moves the money through the
ledger under the choice's cause, appends the generic result (a `saved` and a `spent`
line, Story 2.5) and marks the gift done.
"""

from typing import Literal

from pydantic import BaseModel

from app.features.life.engine.section import LifeSection
from app.shared.engine import ledger
from app.shared.engine.actions import ActionModel
from app.shared.engine.choices import record_choice
from app.shared.engine.content_model import GiftEvent
from app.shared.engine.context import KernelContext
from app.shared.engine.facts import event_flags_set
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.results import ResultLine, append_result
from app.shared.engine.state import GameCore, section, with_section
from app.shared.engine.view import pending_for


class GiftChoiceAction(ActionModel):
    """Answer the pengegave with the option at index `option` of the gift event."""

    type: Literal["gift_choice"]
    option: int


def eligible_gift_options(event: GiftEvent, amount: int) -> list[int]:
    """The indexes of the options a gift of `amount` shows, in content order."""
    return [index for index, option in enumerate(event.options) if option.eligible_for(amount)]


def apply_gift_choice[S: BaseModel](state: S, action: GiftChoiceAction, ctx: KernelContext) -> S:
    core = section(state, GameCore)
    pending = pending_for(core, ctx.facts, state)
    if pending == "setup_avatar":
        raise ActionRefused("wrong_step")
    if pending != "setup_gift":
        raise ActionRefused("already_chosen")
    life = section(state, LifeSection)
    amount = life.gift_amount
    if amount is None:
        raise ValueError("the start stores the pengegave before setup_gift is pending")
    event = ctx.content.gift_event()
    index = action.option
    if not 0 <= index < len(event.options) or index not in eligible_gift_options(event, amount):
        raise ActionRefused("invalid_option")
    option = event.options[index]
    saved, spent = option.split(amount)

    state, seq = record_choice(
        state,
        month=core.current_month,
        event_id=event.id,
        event_version=event.version,
        option=index,
        stress=option.stress,
        social=option.social,
    )
    before = section(state, LedgerSection)
    cause = ledger.choice_cause(seq)
    if saved:
        state = ledger.transfer(
            state,
            saved,
            source="current",
            target="savings",
            cause=cause,
            flow_class="internal",
            part="transfer",
        )
    if spent:
        # FR-45's row `choice` (Story 3.4), as every choice pays.
        state = ledger.pay(
            state, spent, cause=cause, flow_class="out", part="purchases", row="choice"
        )
    after = section(state, LedgerSection)
    shares = [("saved", saved), ("spent", -spent)]
    lines = [ResultLine(kind=kind, amount=amount, cause=cause) for kind, amount in shares if amount]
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
    return with_section(state, life.model_copy(update={"gift_done": True}))
