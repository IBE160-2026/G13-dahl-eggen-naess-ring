"""The `belongings` slice's view part `belongings` (FR-29, FR-48, FR-18, AD-13, UX-DR31;
Stories 8.3 and 8.4): the bank's moped rows, the moped owned and the gift card. Pure.

`moped_offers` are the two buy rows, used first, with the same fields as `phone`'s
`OptionView` plus `model`, so the frontend's option card renders them and sends
`buy_moped{model}`: a row is locked before its month («fra 16 år»), blocked with the item's
condition line (no moped licence), short of money («Mangler … kr»), or available. Its button
names the model («Kjøp brukt moped», #382), and an available row carries the confirm sheet
the button opens (`open_options.purchase_confirm`). An available row the player can't act
on now carries why in `locked_reason` (#549, UX-DR11), as `phone`'s options do: a finished
life (`LOCKED_ENDED`) before the setup (`LOCKED_SETUP`). The list
is empty while a moped is owned, and with no item or no FR-18 `moped` row for the goal.

`moped` is the moped owned, or None: its name, its value now (what a sale gets this month)
with its label, the bought line and the insurance line (the player's own monthly amount,
with the parents' share taken off when they pay part), «Selg», and the sell sheet's texts.
Every text is the library's kind `belongings` (the name, description and tip of the rows
their own keys and the item's tip); every figure comes from `format_kroner`. `locked`
follows `phone`'s rule: the life is active and the start's setup done.

Story 8.4: a gift moped's owned row says «Fikk den i gave.» in place of the bought line.
`gift` is the gift card M-081's thread shows (the thread finds it by the row's
`drawn_offer`): null until the offer has arrived, then its month, name, description, the
moped item's tip, the value («Verdi 11 645 kr»), its status (`available`, `taken`,
`expired`, `blocked`) with the status's line (none while available: «Du tok imot
mopeden.», «Tilbudet varte ut <måned>.», «Du har allerede en moped.» or the item's unmet
condition), «Ta imot», and `locked` (not available, or the player can't act now).

Story 8.5: `car` is the parents' car with the car licence held, else None: its name and
description, the fuel a borrowed month costs, whether it is borrowed now and next month,
the line saying so («Du låner bilen.» / «Du låner ikke bilen nå.»), the month a pick applies
from («Du låner bilen fra <måned>.» / «Du slutter å låne bilen fra <måned>.»), the one
button («Lån bilen» / «Slutt å låne») with what it sends, `locked` (the player can't act
now) and month 60's `locked_reason` («Siste måned …»), when a pick has no month left.
"""

from collections.abc import Mapping

from pydantic import BaseModel

from app.features.belongings.engine.car import car_fuel, car_state
from app.features.belongings.engine.moped import (
    MOPED_MODELS,
    GiftStatus,
    OfferState,
    OfferStatus,
    belongings,
    can_act,
    can_sell,
    gift_state,
    monthly_insurance,
    moped_item,
    moped_price,
    offer_state,
    owned_moped,
    resale_value,
)
from app.features.belongings.engine.section import MopedModel
from app.shared.engine.content_model import MOPED_OPTION, LibraryVersion, UnlockOption
from app.shared.engine.context import ViewContext
from app.shared.engine.format import format_kroner, format_month, render
from app.shared.engine.open_options import PurchaseConfirmView, purchase_confirm
from app.shared.engine.state import LAST_MONTH, GameCore, section
from app.shared.engine.view import TEASER_AGE

BELONGINGS_TEXTS = "belongings"
# The statuses a buy row is listed with; `taken` and `expired` aren't listed.
LISTED: frozenset[OfferStatus] = frozenset({"locked", "available", "missing_money", "blocked"})
# Why an available row's button is locked (#549, UX-DR11): a finished life, or the start's
# setup. The same lines as `phone`'s options, kept here since no slice imports another.
LOCKED_ENDED = "Spillet er avsluttet, så du kan ikke kjøpe noe."
LOCKED_SETUP = "Du kan kjøpe når oppstarten er ferdig."
# The same for the moped owned's «Selg», the gift's «Ta imot» and the car's pill (#550,
# UX-DR11), before each control's own reason (the gift's month, month 60).
SELL_LOCKED_ENDED = "Spillet er avsluttet, så du kan ikke selge mopeden."
SELL_LOCKED_SETUP = "Du kan selge mopeden når oppstarten er ferdig."
GIFT_LOCKED_ENDED = "Spillet er avsluttet, så du kan ikke ta imot mopeden."
GIFT_LOCKED_SETUP = "Du kan ta imot mopeden når oppstarten er ferdig."
CAR_LOCKED_ENDED = "Spillet er avsluttet, så du kan ikke låne bilen lenger."
CAR_LOCKED_SETUP = "Du kan låne bilen når oppstarten er ferdig."


class MopedOfferView(BaseModel):
    """A moped the bank offers: `phone`'s `OptionView` fields and the model it buys."""

    # The FR-18 option name, `moped`.
    option: UnlockOption
    # `used` or `new`, which `buy_moped` sends.
    model: MopedModel
    name: str
    description: str
    # One sentence, or None: the item's tip.
    tip: str | None
    # The price in kroner, and as text («11 645 kr»).
    price: int
    price_text: str
    # `locked`, `available`, `missing_money` or `blocked`.
    status: OfferStatus
    # «fra 16 år», «Mangler 2 645 kr» or the condition's line; None while available.
    status_text: str | None
    # The button's label, naming the model («Kjøp brukt moped»).
    action_label: str
    # The button can't send now: the status isn't `available`, the setup is open, or the
    # life isn't active.
    locked: bool
    # The confirm sheet the button opens (#382): set while the row can be bought now
    # (`available`, not `locked`).
    confirm: PurchaseConfirmView | None = None
    # Why an available row's button is locked (#549): `LOCKED_ENDED` on a finished life,
    # else `LOCKED_SETUP` while the setup is open; None otherwise.
    locked_reason: str | None = None


class OwnedMopedView(BaseModel):
    """The moped owned, as the bank shows it, with its sell sheet's texts."""

    model: MopedModel
    # «Mopeden din».
    name: str
    # The resale value this month (what a sale gets now), and as text.
    value: int
    value_text: str
    # «Verdi nå».
    value_label: str
    # The bought line («Kjøpt for 11 645 kr.»), then the insurance line.
    sub: list[str]
    # «Selg».
    action_label: str
    # «Selg» can't send now: the setup is open, the life isn't active, or it is a gift moped
    # in the month it was taken.
    locked: bool
    # Why «Selg» is locked: a finished life or the setup (#550), else «Du kan selge
    # gavemopeden fra neste måned.» for a gift moped in the month it was taken (review of
    # #405); None otherwise.
    sell_reason: str | None = None
    # The sell sheet: its heading, the value the player gets, what changes, and the button.
    sheet_heading: str
    sheet_value: str
    sheet_changes: str
    sheet_confirm: str


class GiftMopedView(BaseModel):
    """The gift moped's card in its offer's thread (Story 8.4, FR-29)."""

    # The game month the offer arrived in, the only month it can be taken.
    month: int
    # «Brukt moped i gave», and its description.
    name: str
    description: str
    # One sentence, or None: the moped item's tip.
    tip: str | None
    # «Verdi 11 645 kr»: the used moped's price, its start value.
    value_text: str
    # `available`, `taken`, `expired` or `blocked`.
    status: GiftStatus
    # «Du tok imot mopeden.», «Tilbudet varte ut mai.», «Du har allerede en moped.» or the
    # item's unmet condition; None while available.
    status_text: str | None
    # The button's label, «Ta imot».
    action_label: str
    # The button can't send now: the status isn't `available`, the setup is open, or the
    # life isn't active.
    locked: bool
    # Why an available card's button is locked (#550): `GIFT_LOCKED_ENDED` on a finished
    # life, else `GIFT_LOCKED_SETUP` while the setup is open; None otherwise (the other
    # statuses have `status_text`).
    locked_reason: str | None = None


class CarView(BaseModel):
    """The parents' car in the bank (Story 8.5, FR-30), with the car licence held."""

    # «Bilen til mamma og pappa», and its description.
    name: str
    description: str
    # «Bensin i måneden», and a borrowed month's fuel in kroner and as text.
    fuel_label: str
    fuel: int
    fuel_text: str
    # Borrowed in the open month (`borrows_car`), and next month (a pick applied).
    borrowing: bool
    next_borrowing: bool
    # «Du låner bilen.» or «Du låner ikke bilen nå.»: the open month's state.
    status_text: str
    # «Du låner bilen fra <måned>.» or «Du slutter å låne bilen fra <måned>.» while a pick
    # changes next month; None otherwise.
    change_text: str | None
    # «Lån bilen» or «Slutt å låne», and the `borrow` it sends (the opposite of next month's
    # state, so a second press undoes a pick).
    action_label: str
    action_borrow: bool
    # The button can't send now: the setup is open, the life isn't active, or it is month 60.
    locked: bool
    # Why: a finished life or the setup (#550), else in month 60 «Siste måned. Endringer
    # her gjelder fra neste måned, …»; None otherwise.
    locked_reason: str | None


class BelongingsPart(BaseModel):
    """The moped in the bank (Story 8.3): the buy rows and the moped owned; the gift
    moped's card (Story 8.4); and the parents' car (Story 8.5)."""

    # Used first, then new; empty while a moped is owned.
    moped_offers: list[MopedOfferView]
    moped: OwnedMopedView | None
    # Null until the gift moped's offer has arrived.
    gift: GiftMopedView | None = None
    # Null without the car licence.
    car: CarView | None = None


def _text(library: LibraryVersion, key: str, params: Mapping[str, str] | None = None) -> str:
    return render(library.text(BELONGINGS_TEXTS, key).text, params or {})


def _status_text(library: LibraryVersion, shown: OfferState) -> str | None:
    match shown.status:
        case "locked":
            return TEASER_AGE.format(age=shown.row.age)
        case "missing_money":
            return _text(library, "moped.missing", {"amount": format_kroner(shown.missing)})
        case "blocked":
            return shown.reason
        case _:
            return None


def _locked_reason(
    state: BaseModel,
    facts: Mapping[str, object],
    ended: str = LOCKED_ENDED,
    setup: str = LOCKED_SETUP,
) -> str | None:
    """Why a control can't send now (`can_act`'s two parts, #549 and #550): `ended` on a
    finished life before `setup`; None when the player can act."""
    if can_act(state, facts):
        return None
    if section(state, GameCore).status != "active":
        return ended
    return setup


def _offers(vctx: ViewContext, state: BaseModel, library: LibraryVersion) -> list[MopedOfferView]:
    assert vctx.config is not None
    item = moped_item(library)
    month = section(state, GameCore).current_month
    acting = can_act(state, vctx.facts)
    offers = []
    for model in MOPED_MODELS:
        shown = offer_state(state, library, vctx.config, vctx.facts, model, month)
        if item is None or shown is None or shown.status not in LISTED:
            continue
        name = _text(library, f"moped.{model}")
        label = _text(library, f"moped.{model}_buy")
        offers.append(
            MopedOfferView(
                option=MOPED_OPTION,
                model=model,
                name=name,
                description=_text(library, f"moped.{model}_sub"),
                tip=item.tip,
                price=shown.price,
                price_text=format_kroner(shown.price),
                status=shown.status,
                status_text=_status_text(library, shown),
                action_label=label,
                locked=shown.status != "available" or not acting,
                confirm=(
                    purchase_confirm(state, library, name, shown.price, label)
                    if shown.status == "available" and acting
                    else None
                ),
                locked_reason=(
                    _locked_reason(state, vctx.facts) if shown.status == "available" else None
                ),
            )
        )
    return offers


def _owned(vctx: ViewContext, state: BaseModel, library: LibraryVersion) -> OwnedMopedView | None:
    assert vctx.config is not None
    moped = owned_moped(state)
    if moped is None:
        return None
    month = section(state, GameCore).current_month
    value = resale_value(vctx.config, moped, month)
    sellable = can_sell(moped, month)
    parents_pay = belongings(state).parents_pay_insurance
    insurance = format_kroner(monthly_insurance(vctx.config, parents_pay))
    costs_key = "moped.costs_shared" if parents_pay else "moped.costs"
    value_text = format_kroner(value)
    return OwnedMopedView(
        model=moped.model,
        name=_text(library, "moped.owned"),
        value=value,
        value_text=value_text,
        value_label=_text(library, "moped.value"),
        sub=[
            _text(library, "moped.gift")
            if moped.gift
            else _text(library, "moped.bought", {"amount": format_kroner(moped.start_value)}),
            _text(library, costs_key, {"amount": insurance}),
        ],
        action_label=_text(library, "moped.sell"),
        locked=not can_act(state, vctx.facts) or not sellable,
        sell_reason=(
            _locked_reason(state, vctx.facts, SELL_LOCKED_ENDED, SELL_LOCKED_SETUP)
            or (None if sellable else _text(library, "moped.sell_later"))
        ),
        sheet_heading=_text(library, "sheet.heading"),
        sheet_value=_text(library, "sheet.value", {"amount": value_text}),
        sheet_changes=_text(library, "sheet.changes"),
        sheet_confirm=_text(library, "sheet.confirm"),
    )


def _gift_status_text(
    library: LibraryVersion, status: GiftStatus, month: int, reason: str | None, when: str
) -> str | None:
    match status:
        case "taken":
            return _text(library, "gift.taken")
        case "expired":
            return _text(library, "gift.expired", {"month": when})
        case "blocked":
            return reason if reason is not None else _text(library, "gift.owned")
        case _:
            return None


def _gift(vctx: ViewContext, state: BaseModel, library: LibraryVersion) -> GiftMopedView | None:
    assert vctx.config is not None
    month = section(state, GameCore).current_month
    shown = gift_state(state, library, vctx.config, vctx.facts, month)
    item = moped_item(library)
    if shown is None or item is None:
        return None
    price = format_kroner(moped_price(vctx.config, "used"))
    return GiftMopedView(
        month=shown.month,
        name=_text(library, "gift.name"),
        description=_text(library, "gift.description"),
        tip=item.tip,
        value_text=_text(library, "gift.value", {"amount": price}),
        status=shown.status,
        status_text=_gift_status_text(
            library,
            shown.status,
            shown.month,
            shown.reason,
            # The offer's month, with its year when that isn't the open month's (Story 9.1).
            format_month(
                shown.month, open_month=month, start_year=vctx.config.figures.start_year.value
            ),
        ),
        action_label=_text(library, "gift.take"),
        locked=shown.status != "available" or not can_act(state, vctx.facts),
        locked_reason=(
            _locked_reason(state, vctx.facts, GIFT_LOCKED_ENDED, GIFT_LOCKED_SETUP)
            if shown.status == "available"
            else None
        ),
    )


def _car(vctx: ViewContext, state: BaseModel, library: LibraryVersion) -> CarView | None:
    assert vctx.config is not None
    shown = car_state(state)
    if shown is None:
        return None
    month = section(state, GameCore).current_month
    fuel = car_fuel(vctx.config)
    change_text = None
    if shown.changing:
        when = format_month(
            month + 1, open_month=month, start_year=vctx.config.figures.start_year.value
        )
        key = "car.starting" if shown.next else "car.stopping"
        change_text = _text(library, key, {"month": when})
    last = month >= LAST_MONTH
    return CarView(
        name=_text(library, "car.name"),
        description=_text(library, "car.description"),
        fuel_label=_text(library, "car.fuel"),
        fuel=fuel,
        fuel_text=format_kroner(fuel),
        borrowing=shown.borrowing,
        next_borrowing=shown.next,
        status_text=_text(library, "car.on" if shown.borrowing else "car.off"),
        change_text=change_text,
        action_label=_text(library, "car.stop" if shown.next else "car.start"),
        action_borrow=not shown.next,
        locked=not can_act(state, vctx.facts) or last,
        locked_reason=(
            _locked_reason(state, vctx.facts, CAR_LOCKED_ENDED, CAR_LOCKED_SETUP)
            or (_text(library, "car.last_month") if last else None)
        ),
    )


def build_belongings(vctx: ViewContext) -> BelongingsPart | None:
    """The moped in the bank, the gift card and the car; null with no playthrough."""
    state, library = vctx.state, vctx.content
    if state is None or library is None or vctx.config is None:
        return None
    return BelongingsPart(
        moped_offers=_offers(vctx, state, library),
        moped=_owned(vctx, state, library),
        gift=_gift(vctx, state, library),
        car=_car(vctx, state, library),
    )
