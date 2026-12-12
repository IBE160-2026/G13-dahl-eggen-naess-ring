"""The car licence and the parents' car (FR-30, FR-23, FR-18, FR-48, FR-55, FR-34, NFR-7;
AD-6, AD-8, AD-9, AD-16, AD-21; Story 8.5). Pure.

**The family's gift.** When the car licence's FR-18 row opens (month 37, at 18), the
family gives the licence by chance (`car_licence_gift_chance`). The draw is a state change
(the licence applies at once), and AD-8 forbids a proposer to draw, so it lives in a month
step: `apply_car_licence_draw` (the `fixed_costs` slot, order 21, before the selection step
of the open phase; it moves no money) runs in the first month whose row is open with no
stored result, so a document from before this story gets its draw at the next month it
opens. It draws `car_licence:gift` among 10 000 outcomes (a gift below `chance × 10 000`),
stores the result in the section, and on a hit stores the licence with the month. A
licence held already (an event gave it) leaves nothing to give: no draw.

`propose_car_licence_message` (a message proposer, order 33) reads the stored result in the
draw's month only: a gift sends the family's message of kind `family_gift` (M-181), an
offer outside the cap that needs no answer; a miss in a month that isn't the row's offer
month (a late document) sends the paid licence's offer (M-180), which `phone`'s offer
proposer sends in the offer month itself. So each player gets one family message about the
car licence. The paid licence is the open option `car_licence` (`take_option`), which
requires the derived flag `car_licence_gift_missed` (this module's fact): before the draw,
or after the gift, the bank shows it blocked with its line and `take_option` refuses it.
The licence effect itself (`licence_possible`) only needs the licence not to be held, so a
future event may still give the car licence.

**Borrowing the car.** With the licence, `borrow_car{borrow}` picks whether the car is
borrowed from next month, as the spending level does: `chosen` is next month's state, and
sending the state in use clears it (undo). It is no choice record: a record of kind
`option` needs an item, and the fuel is the rule's own cost. The fuel step
(`apply_car_fuel`, `fixed_costs` order 25) first applies `chosen`, then charges
`cost_car_fuel` for a borrowed month by row `always` as `out/costs` under the system cause
`car_fuel`, on the card first while card use is on and it fits (`ledger.card_use`). The
ticket (from 18) and the moped's costs are charged as before: the fuel comes on top.
`borrows_car` is the open month's state: false in the month borrowing is started, true
through the month it is stopped in (the month it was paid for). Month 60 is locked: a
pick then has no month to apply to, so the view locks the control with its reason and
`borrow_car` refuses it (#458, as `ask_hours` refuses a request with no month left).

`borrow_car` refuses before anything changes (NFR-7): `wrong_step` while the start's setup
is open, then `invalid_option` without the car licence, then `invalid_option` in month 60,
either way (a start or a stop would only apply from month 61).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal, cast

from pydantic import BaseModel

from app.features.belongings.engine.licences import belongings_section, holds
from app.features.belongings.engine.section import CarBorrowing
from app.shared.engine import ledger
from app.shared.engine.actions import ActionModel
from app.shared.engine.content_model import (
    CAR_LICENCE_GIFT,
    ConfigVersion,
    FamilyGiftArrival,
    LibraryVersion,
    LifeGoal,
    Message,
    OfferArrival,
    UnlockOption,
)
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import DrawStore, car_licence_gift_key, store_key
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import MessageCandidate, MessagesSection
from app.shared.engine.state import LAST_MONTH, GameCore, section, with_section
from app.shared.engine.unlocks import has_opened, row_for

BORROWS_CAR = "borrows_car"
# The family's gift draw is stored as a miss: the paid licence's condition (Story 8.5 review).
CAR_LICENCE_GIFT_MISSED = "car_licence_gift_missed"
CAR_FUEL = "car_fuel"
# The FR-18 row of the car licence (its month, offer month and price).
CAR_LICENCE_OPTION: UnlockOption = "car_licence"
# The family's gift is drawn among this many outcomes.
GIFT_OUTCOMES = 10_000


class BorrowCarAction(ActionModel):
    """Borrow the parents' car from next month (`borrow` true), or stop borrowing it from
    next month (false); sending the state in use undoes a pick (Story 8.5, FR-30)."""

    type: Literal["borrow_car"]
    borrow: bool


@dataclass(frozen=True, slots=True)
class CarState:
    """The car for the view: borrowed in the open month, and next month."""

    borrowing: bool
    # Next month's state: the pick when there is one, else the open month's.
    next: bool
    # A pick changes next month.
    changing: bool


def _goal(facts: Mapping[str, object]) -> LifeGoal | None:
    return cast("LifeGoal | None", facts.get("life_goal"))


def car(state: BaseModel) -> CarBorrowing:
    return belongings_section(state).car


def car_state(state: BaseModel) -> CarState | None:
    """The car's state for the view; None without the car licence (nothing to borrow)."""
    if not holds(state, "car"):
        return None
    borrowing = car(state)
    chosen = borrowing.chosen
    upcoming = borrowing.borrowing if chosen is None else chosen
    return CarState(borrowing.borrowing, upcoming, upcoming != borrowing.borrowing)


def provide_car_licence_gift_missed(state: BaseModel) -> bool:
    """`car_licence_gift_missed`: the family's gift draw is stored as a miss, so the paid
    licence (`car_licence`, which requires it) can be bought."""
    return belongings_section(state).car_licence_gift is False


def provide_borrows_car(state: BaseModel) -> bool:
    """`borrows_car`: the car is borrowed in the open month."""
    return car(state).borrowing


def car_fuel(config: ConfigVersion) -> int:
    """A borrowed month's fuel."""
    return config.figures.cost_car_fuel.value


def borrows_next_month(state: BaseModel) -> bool:
    """Whether the next month's fuel step will find the car borrowed (its pick applied)."""
    borrowing = car(state)
    return borrowing.borrowing if borrowing.chosen is None else borrowing.chosen


# --- the family's gift --------------------------------------------------------------------


def apply_car_licence_draw[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The `fixed_costs` step at order 21: the family's car licence gift, drawn in the first
    month the car licence's row is open with no stored result. Moves no money."""
    owned = belongings_section(state)
    if owned.car_licence_gift is not None or holds(state, "car"):
        return state
    row = row_for(ctx.config, CAR_LICENCE_OPTION, _goal(ctx.facts))
    if row is None or not has_opened(row, month):
        return state
    state, index = ctx.draws.draw(state, month, car_licence_gift_key(), GIFT_OUTCOMES)
    chance = Fraction(ctx.config.figures.car_licence_gift_chance.value)
    gift = index < chance * GIFT_OUTCOMES
    update: dict[str, object] = {"car_licence_gift": gift}
    if gift:
        update["car_licence_month"] = month
    return with_section(state, belongings_section(state).model_copy(update=update))


def drawn_in(state: BaseModel, month: int) -> bool:
    """Whether the family's gift was drawn in `month` (its stored draw is that month's)."""
    return store_key(month, car_licence_gift_key()) in section(state, DrawStore).values


def gift_message(library: LibraryVersion) -> Message | None:
    """The family's car licence message (M-181: arrival `family_gift`, `car_licence`), the
    lowest id; None with none."""
    matches = [
        message
        for message in library.messages.values()
        if isinstance(message.arrival, FamilyGiftArrival)
        and message.arrival.gift == CAR_LICENCE_GIFT
    ]
    return min(matches, key=lambda message: message.id) if matches else None


def licence_offer_message(library: LibraryVersion) -> Message | None:
    """The paid car licence's offer (M-180: arrival `offer`, `car_licence`), the lowest id."""
    matches = [
        message
        for message in library.messages.values()
        if isinstance(message.arrival, OfferArrival)
        and message.arrival.option == CAR_LICENCE_OPTION
    ]
    return min(matches, key=lambda message: message.id) if matches else None


def propose_car_licence_message(
    state: BaseModel, ctx: KernelContext, month: int
) -> list[MessageCandidate]:
    """In the month the family's gift was drawn: its message on a gift; on a miss outside the
    row's offer months (a late document), the paid licence's offer."""
    gift = belongings_section(state).car_licence_gift
    if gift is None or not drawn_in(state, month):
        return []
    if gift:
        message = gift_message(ctx.content)
    else:
        row = row_for(ctx.config, CAR_LICENCE_OPTION, _goal(ctx.facts))
        # In an offer month `phone`'s offer proposer sends it already.
        message = None if row is None or month in row.offers else licence_offer_message(ctx.content)
    arrived = {item.id for item in section(state, MessagesSection).arrived}
    if message is None or message.id in arrived:
        return []
    return [MessageCandidate(id=message.id, version=message.version, category="offer", drawn=False)]


# --- borrowing the car ----------------------------------------------------------------------


def apply_borrow_car[S: BaseModel](state: S, action: BorrowCarAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    if not holds(state, "car"):
        raise ActionRefused("invalid_option")
    # Month 60: a pick applies from next month, and there is none (#458).
    if section(state, GameCore).current_month >= LAST_MONTH:
        raise ActionRefused("invalid_option")

    # Every refusal is above; the write follows. The state in use clears a pick (undo).
    borrowing = car(state)
    chosen = None if action.borrow == borrowing.borrowing else action.borrow
    updated = belongings_section(state).model_copy(
        update={"car": borrowing.model_copy(update={"chosen": chosen})}
    )
    return with_section(state, updated)


def apply_car_fuel[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The `fixed_costs` step at order 25: last month's pick applied, then a borrowed month's
    fuel under `system:car_fuel`, by row `always`, on the card first. Never refuses."""
    borrowing = car(state)
    if borrowing.chosen is not None:
        borrowing = CarBorrowing(borrowing=borrowing.chosen)
        state = with_section(state, belongings_section(state).model_copy(update={"car": borrowing}))
    amount = car_fuel(ctx.config)
    if not borrowing.borrowing or not holds(state, "car") or amount <= 0:
        return state
    # Row `always`: on the card when card use is on and it fits, else covered from savings
    # first (Story 3.4) and charged even below 0.
    return ledger.pay(
        state,
        amount,
        cause=ledger.system_cause(CAR_FUEL),
        flow_class="out",
        part="costs",
        row="always",
        card=ledger.card_use(ctx.facts),
    )
