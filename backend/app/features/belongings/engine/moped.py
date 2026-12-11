"""The moped (FR-29, FR-23, FR-48, NFR-7, rule 14, worked example 19; AD-6, AD-9, AD-16,
AD-21; Stories 8.3 and 8.4): buying, getting as a gift, owning and selling one. Pure.

**Buying.** Rule 14 has two prices (new and used), and an FR-18 row has one, so the moped
is bought with the slice's own action `buy_moped{model}`, not `phone`'s `take_option`
(which leaves it out, as it leaves out the jobs and the card: `OWN_ACTION_OPTIONS`). It
is paid like an open option all the same: a choice record of kind `option` (`event_id` the item's id
`moped`, its version, option 0), and the price from the current account with savings
covering the rest (`ledger.pay`, row `choice`, part `purchases`), never the card. The item
`options/moped.yaml` gives the texts, the condition (the moped licence) and the
`held_flag` (`owns_moped`), and the config's FR-18 row its months.

`offer_state` is the one place that decides a model's status for a player in a month, in
`phone`'s order: no item or no row for the goal (no status, not listed, refused); `taken`
while a moped is owned (one at a time); `locked` before the row's month; `expired` after
its last month; `blocked` with the item's first unmet condition; `missing_money` when the
price is more than the current account and savings (`ledger.missing_for_choice`);
`available`.

`buy_moped{model}` refuses before anything changes (NFR-7): `wrong_step` while the start's
setup is open, then `invalid_option` when the moped isn't open now (`require_open`) or the
model's status isn't `available`. Then it records the choice, pays, and stores the moped
(model, start value = the price, the month, the choice's sequence number). At the first
moped it draws whether the parents pay part of the insurance (`moped_insurance_share_key`,
among 10 000 outcomes, yes below `chance × 10 000`) and stores the result in the section,
so a later moped reuses it.

**Selling.** `sell_moped{}` refuses `wrong_step` during the setup, then `invalid_option`
with no moped. It records a choice of kind `option` (option 1), receives the resale value
under that choice's cause (`in/other`) and removes the moped. FR-32b's crisis sale is Story
7.7's.

**Owning.** The fixed-cost step (order 20, after `money`'s bills at 10) charges insurance
and, in `moped_fuel_months`, fuel, each by FR-45's row `always` as `out/costs` under the
buying choice's cause (FR-23: an everyday cost an option started), from the month after the
moped was got up to the month it is sold in (a sale is an action, after that month's step).
`owns_moped` follows the section, so `money` charges no ticket while it is true and the
room's moped layer, the moped expenses and the item's `held_flag` read the one fact.

Resale value = `max(round(start × (1 − rate × months / 12)), round(start × floor))`, months
= this month − the month got, exact `Fraction` and rule 2's rounding. #423 (decided
2026-12-11): a bought moped sold in the month it was bought returns its price less a random
loss, a share from `moped_same_month_loss_min` to `moped_same_month_loss_max` of the price
(`moped:same_month_loss`, among 10 001 outcomes, rounded by rule 2). It is drawn and stored
when the moped is bought (AD-6), in the moped's `same_month_loss`, so the bank shows the
same value the sale gets and a reload gives the same amount. A gift moped can't be sold in
its month (8.4, unchanged). The player's monthly
insurance is `round(year / 12)`, less `round(insurance × share)` while the parents pay part.

**The gift (Story 8.4, FR-29, FR-55).** The selection step draws the family's offer M-081
(a drawn offer of kind `gift_moped`, `phone`'s drawn proposer proposes it); this slice has
no proposer and no draw of its own for it. `gift_offer` finds it among the kernel section
`messages`' arrivals. `gift_state` decides the gift card's status, in this order: `taken`
once a gift record exists (option 2 on `moped`; at most once, also after a sale), `expired`
when the open month isn't the month it arrived, `blocked` while a moped is owned or the
item's condition (the licence) isn't met, else `available`. `take_gift_moped{}` refuses
`wrong_step` during the setup, then `invalid_option` unless the gift is `available`. Then it
records a choice of kind `option` on `moped` with option 2, moves no money and makes no
ledger call, and stores a used moped with the used price as its start value (rule 14), so
every rule above applies to it: its insurance and fuel from the next month under the gift
choice's cause, its resale value, the sale, the parents' share (drawn now if it hasn't
been) and `owns_moped`.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal, cast

from pydantic import BaseModel

from app.features.belongings.engine.section import BelongingsSection, MopedModel, OwnedMoped
from app.shared.engine import ledger
from app.shared.engine.actions import ActionModel
from app.shared.engine.choices import ChoicesSection, record_choice
from app.shared.engine.content_model import (
    GIFT_MOPED,
    MOPED_BUY_OPTION,
    MOPED_GIFT_OPTION,
    MOPED_OPTION,
    MOPED_SELL_OPTION,
    ConfigVersion,
    DrawnOfferArrival,
    LibraryVersion,
    LifeGoal,
    OpenOption,
    UnlockRow,
)
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import moped_insurance_share_key, moped_same_month_loss_key
from app.shared.engine.facts import derived_flags_set
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.rounding import round_half_up
from app.shared.engine.selection import ArrivedMessage, MessagesSection
from app.shared.engine.state import GameCore, section, with_section
from app.shared.engine.unlocks import has_closed, has_opened, require_open, row_for

OWNS_MOPED = "owns_moped"
# Used first, then new: the order of the bank's rows.
MOPED_MODELS: tuple[MopedModel, ...] = ("used", "new")
# The buy, the sale and the gift's option index in their choice records (shared, so the
# ending and «Hvorfor?» tell a sale and a gift from a buy; Story 8.4 adds the gift).
BUY_OPTION, SELL_OPTION, GIFT_OPTION = MOPED_BUY_OPTION, MOPED_SELL_OPTION, MOPED_GIFT_OPTION
MONTHS_PER_YEAR = 12
# The parents' insurance share is drawn among this many outcomes (rule 14).
SHARE_OUTCOMES = 10_000
# The same-month loss's share is drawn among this many outcomes, from the minimum (index 0)
# to the maximum (the last index) (#423).
LOSS_STEPS = 10_000

OfferStatus = Literal["locked", "available", "missing_money", "blocked", "taken", "expired"]
GiftStatus = Literal["available", "taken", "expired", "blocked"]


class BuyMopedAction(ActionModel):
    """Buy a moped now: `used` or `new` (rule 14)."""

    type: Literal["buy_moped"]
    model: MopedModel


class SellMopedAction(ActionModel):
    """Sell the moped owned now, for its resale value (FR-29)."""

    type: Literal["sell_moped"]


class TakeGiftMopedAction(ActionModel):
    """Take the used moped the family offers as a gift, in the month the offer came (FR-29,
    Story 8.4)."""

    type: Literal["take_gift_moped"]


@dataclass(frozen=True, slots=True)
class OfferState:
    """A model's status for a player in a month, with what its row shows."""

    status: OfferStatus
    row: UnlockRow
    price: int
    # The kroner it lacks while `missing_money`, else 0.
    missing: int = 0
    # The unmet condition's line while `blocked`.
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class GiftState:
    """The gift card's status for a player in a month (Story 8.4)."""

    status: GiftStatus
    # The game month the offer arrived in.
    month: int
    # The item's unmet condition's line while `blocked` by it; None while `blocked` by a
    # moped owned, and for every other status.
    reason: str | None = None


def belongings(state: BaseModel) -> BelongingsSection:
    return section(state, BelongingsSection)


def owned_moped(state: BaseModel) -> OwnedMoped | None:
    """The moped owned, or None."""
    return belongings(state).moped


def provide_owns_moped(state: BaseModel) -> bool:
    """`owns_moped`: a moped is owned."""
    return owned_moped(state) is not None


def moped_price(config: ConfigVersion, model: MopedModel) -> int:
    """The price of `model`, its start value (rule 14)."""
    figures = config.figures
    return (figures.price_moped_new if model == "new" else figures.price_moped_used).value


def resale_value(config: ConfigVersion, moped: OwnedMoped, month: int) -> int:
    """What the moped sells for in `month` (rule 14, worked example 19)."""
    figures = config.figures
    months = month - moped.got_month
    rate = Fraction(figures.moped_depreciation_rate.value)
    value = round_half_up(moped.start_value * (1 - rate * months / MONTHS_PER_YEAR))
    floor = round_half_up(moped.start_value * Fraction(figures.moped_value_floor.value))
    if months == 0:
        # #423: sold in the buying month, a bought moped loses its stored share.
        return moped.start_value - moped.same_month_loss
    return max(value, floor)


def same_month_loss(config: ConfigVersion, price: int, index: int) -> int:
    """What a moped bought for `price` loses if it is sold in its buying month, for draw
    `index` in 0 … `LOSS_STEPS`: the share `min + (max − min) × index / LOSS_STEPS` of the
    price, rounded by rule 2 (#423)."""
    figures = config.figures
    low = Fraction(figures.moped_same_month_loss_min.value)
    high = Fraction(figures.moped_same_month_loss_max.value)
    share = low + (high - low) * Fraction(index, LOSS_STEPS)
    return round_half_up(price * share)


def monthly_insurance(config: ConfigVersion, parents_pay: bool | None) -> int:
    """The player's monthly moped insurance: `round(year / 12)`, less the parents' share
    while they pay part of it."""
    figures = config.figures
    insurance = round_half_up(Fraction(figures.cost_moped_insurance_year.value, MONTHS_PER_YEAR))
    if not parents_pay:
        return insurance
    share = Fraction(figures.moped_parents_insurance_share.value)
    return insurance - round_half_up(insurance * share)


def monthly_fuel(config: ConfigVersion, month: int) -> int:
    """The moped's fuel in game month `month`: `cost_moped_fuel` in a fuel month, else 0."""
    figures = config.figures
    calendar_month = (month - 1) % MONTHS_PER_YEAR + 1
    return figures.cost_moped_fuel.value if calendar_month in figures.moped_fuel_months.value else 0


def apply_moped_costs[S: BaseModel](state: S, ctx: KernelContext, month: int) -> S:
    """The fixed-cost step (order 20): insurance and fuel for a moped got before `month`,
    under its buying choice's cause, by row `always`. A month step never refuses."""
    moped = owned_moped(state)
    if moped is None or month <= moped.got_month:
        return state
    cause = ledger.choice_cause(moped.choice_seq)
    insurance = monthly_insurance(ctx.config, belongings(state).parents_pay_insurance)
    for amount in (insurance, monthly_fuel(ctx.config, month)):
        if amount > 0:
            # Row `always`: covered from savings first (Story 3.4), then charged even below 0.
            state = ledger.pay(
                state, amount, cause=cause, flow_class="out", part="costs", row="always"
            )
    return state


def _goal(facts: Mapping[str, object]) -> LifeGoal | None:
    return cast("LifeGoal | None", facts.get("life_goal"))


def moped_item(library: LibraryVersion) -> OpenOption | None:
    """The moped's item in the library, or None (test-v1 has no options)."""
    return library.options.get(MOPED_OPTION)


def offer_state(
    state: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
    facts: Mapping[str, object],
    model: MopedModel,
    month: int,
) -> OfferState | None:
    """`model`'s status in `month`; None with no item, or no FR-18 row for the goal."""
    item = moped_item(library)
    row = row_for(config, MOPED_OPTION, _goal(facts))
    if item is None or row is None:
        return None
    price = moped_price(config, model)
    if owned_moped(state) is not None:
        return OfferState("taken", row, price)
    if not has_opened(row, month):
        return OfferState("locked", row, price)
    if has_closed(row, month):
        return OfferState("expired", row, price)
    flags = derived_flags_set(facts)
    unmet = next((c for c in item.requires if c.flag not in flags), None)
    if unmet is not None:
        return OfferState("blocked", row, price, reason=unmet.missing)
    missing = ledger.missing_for_choice(state, price)
    if missing:
        return OfferState("missing_money", row, price, missing=missing)
    return OfferState("available", row, price)


def can_act(state: BaseModel, facts: Mapping[str, object]) -> bool:
    """Whether the player can buy or sell at all now: the life is active and the start's
    setup is done (as `phone`'s options)."""
    return section(state, GameCore).status == "active" and bool(facts.get("gift_done"))


def _parents_pay[S: BaseModel](state: S, ctx: KernelContext, month: int) -> tuple[S, bool]:
    """Whether the parents pay part of the moped insurance: the stored result, or at the
    first moped a draw among 10 000 outcomes, yes below `chance × 10 000` (rule 14)."""
    stored = belongings(state).parents_pay_insurance
    if stored is not None:
        return state, stored
    state, index = ctx.draws.draw(state, month, moped_insurance_share_key(), SHARE_OUTCOMES)
    chance = Fraction(ctx.config.figures.moped_parents_insurance_chance.value)
    return state, index < chance * SHARE_OUTCOMES


def gift_offer(state: BaseModel, library: LibraryVersion) -> ArrivedMessage | None:
    """The gift moped's offer that arrived (M-081: the drawn offer of kind `gift_moped`),
    with its month; None before it arrives. It arrives at most once."""
    for arrived in section(state, MessagesSection).arrived:
        message = library.messages.get(arrived.id)
        if message is None:
            continue
        arrival = message.arrival
        if isinstance(arrival, DrawnOfferArrival) and arrival.offer == GIFT_MOPED:
            return arrived
    return None


def gift_taken(state: BaseModel) -> bool:
    """A gift moped has been taken: its choice record (option 2 on `moped`) exists."""
    return any(
        record.kind == "option" and record.event_id == MOPED_OPTION and record.option == GIFT_OPTION
        for record in section(state, ChoicesSection).records
    )


def gift_state(
    state: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
    facts: Mapping[str, object],
    month: int,
) -> GiftState | None:
    """The gift card's status in `month`; None before the offer arrives, with no item, or
    with no FR-18 `moped` row for the goal (as a purchase, review of #405). Outside the
    row's months (not yet open, or closed) the offer can't be taken: `expired`."""
    offer = gift_offer(state, library)
    item = moped_item(library)
    row = row_for(config, MOPED_OPTION, _goal(facts))
    if offer is None or item is None or row is None:
        return None
    if gift_taken(state):
        return GiftState("taken", offer.month)
    if offer.month != month or not has_opened(row, month) or has_closed(row, month):
        return GiftState("expired", offer.month)
    if owned_moped(state) is not None:
        return GiftState("blocked", offer.month)
    flags = derived_flags_set(facts)
    unmet = next((c for c in item.requires if c.flag not in flags), None)
    if unmet is not None:
        return GiftState("blocked", offer.month, reason=unmet.missing)
    return GiftState("available", offer.month)


def apply_buy_moped[S: BaseModel](state: S, action: BuyMopedAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    month = section(state, GameCore).current_month
    require_open(ctx.config, MOPED_OPTION, month, _goal(ctx.facts))
    shown = offer_state(state, ctx.content, ctx.config, ctx.facts, action.model, month)
    item = moped_item(ctx.content)
    if shown is None or item is None or shown.status != "available":
        raise ActionRefused("invalid_option")

    # Every refusal is above; the writes follow.
    state, seq = record_choice(
        state,
        month=month,
        event_id=item.id,
        event_version=item.version,
        option=BUY_OPTION,
        stress=0,
        social=0,
        kind="option",
    )
    # FR-45's row `choice`: savings cover what the current account lacks, never the card. A
    # price of 0 (the config allows it) pays nothing, since `ledger.pay` refuses 0.
    if shown.price > 0:
        state = ledger.pay(
            state,
            shown.price,
            cause=ledger.choice_cause(seq),
            flow_class="out",
            part="purchases",
            row="choice",
        )
    state, parents_pay = _parents_pay(state, ctx, month)
    # #423: the loss if it is sold this month, drawn and stored now (AD-6). The store keeps
    # the index, so a second moped bought in the same month gets its own price's share.
    state, index = ctx.draws.draw(state, month, moped_same_month_loss_key(), LOSS_STEPS + 1)
    loss = same_month_loss(ctx.config, shown.price, index)
    moped = OwnedMoped(
        model=action.model,
        start_value=shown.price,
        got_month=month,
        choice_seq=seq,
        same_month_loss=loss,
    )
    updated = belongings(state).model_copy(
        update={"moped": moped, "parents_pay_insurance": parents_pay}
    )
    return with_section(state, updated)


def can_sell(moped: OwnedMoped, month: int) -> bool:
    """Whether the moped can be sold in `month`: a gift moped not in the month it was taken
    (review of #405: at 0 months owned rule 14 gives its full used price, so taking and
    selling it at once would be 11 645 kr for nothing); a bought moped any month."""
    return not (moped.gift and month == moped.got_month)


def apply_sell_moped[S: BaseModel](state: S, action: SellMopedAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    moped = owned_moped(state)
    month = section(state, GameCore).current_month
    if moped is None or not can_sell(moped, month):
        raise ActionRefused("invalid_option")

    # Every refusal is above; the writes follow.
    value = resale_value(ctx.config, moped, month)
    item = moped_item(ctx.content)
    state, seq = record_choice(
        state,
        month=month,
        event_id=MOPED_OPTION,
        event_version=item.version if item is not None else 0,
        option=SELL_OPTION,
        stress=0,
        social=0,
        kind="option",
    )
    if value > 0:
        state = ledger.receive(
            state, value, cause=ledger.choice_cause(seq), flow_class="in", part="other"
        )
    return with_section(state, belongings(state).model_copy(update={"moped": None}))


def apply_take_gift_moped[S: BaseModel](
    state: S, action: TakeGiftMopedAction, ctx: KernelContext
) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    month = section(state, GameCore).current_month
    shown = gift_state(state, ctx.content, ctx.config, ctx.facts, month)
    item = moped_item(ctx.content)
    if shown is None or item is None or shown.status != "available":
        raise ActionRefused("invalid_option")

    # Every refusal is above; the writes follow. A gift moves no money: no ledger call.
    state, seq = record_choice(
        state,
        month=month,
        event_id=item.id,
        event_version=item.version,
        option=GIFT_OPTION,
        stress=0,
        social=0,
        kind="option",
    )
    state, parents_pay = _parents_pay(state, ctx, month)
    moped = OwnedMoped(
        model="used",
        start_value=moped_price(ctx.config, "used"),
        got_month=month,
        choice_seq=seq,
        gift=True,
    )
    updated = belongings(state).model_copy(
        update={"moped": moped, "parents_pay_insurance": parents_pay}
    )
    return with_section(state, updated)
