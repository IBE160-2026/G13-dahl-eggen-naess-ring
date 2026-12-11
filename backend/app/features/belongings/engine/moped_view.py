"""The `belongings` slice's view part `belongings` (FR-29, FR-48, FR-18, AD-13, UX-DR31;
Story 8.3): the bank's moped rows and the moped owned. Pure.

`moped_offers` are the two buy rows, used first, with the same fields as `phone`'s
`OptionView` plus `model`, so the frontend's option card renders them and sends
`buy_moped{model}`: a row is locked before its month («fra 16 år»), blocked with the item's
condition line (no moped licence), short of money («Mangler … kr»), or available. The list
is empty while a moped is owned, and with no item or no FR-18 `moped` row for the goal.

`moped` is the moped owned, or None: its name, its value now (what a sale gets this month)
with its label, the bought line and the insurance line (the player's own monthly amount,
with the parents' share taken off when they pay part), «Selg», and the sell sheet's texts.
Every text is the library's kind `belongings` (the name, description and tip of the rows
their own keys and the item's tip); every figure comes from `format_kroner`. `locked`
follows `phone`'s rule: the life is active and the start's setup done.
"""

from collections.abc import Mapping

from pydantic import BaseModel

from app.features.belongings.engine.moped import (
    MOPED_MODELS,
    OfferState,
    OfferStatus,
    belongings,
    can_act,
    monthly_insurance,
    moped_item,
    offer_state,
    owned_moped,
    resale_value,
)
from app.features.belongings.engine.section import MopedModel
from app.shared.engine.content_model import MOPED_OPTION, LibraryVersion, UnlockOption
from app.shared.engine.context import ViewContext
from app.shared.engine.format import format_kroner, render
from app.shared.engine.state import GameCore, section
from app.shared.engine.view import TEASER_AGE

BELONGINGS_TEXTS = "belongings"
# The statuses a buy row is listed with; `taken` and `expired` aren't listed.
LISTED: frozenset[OfferStatus] = frozenset({"locked", "available", "missing_money", "blocked"})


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
    # The button's label, «Kjøp».
    action_label: str
    # The button can't send now: the status isn't `available`, the setup is open, or the
    # life isn't active.
    locked: bool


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
    # «Selg» can't send now: the setup is open or the life isn't active.
    locked: bool
    # The sell sheet: its heading, the value the player gets, what changes, and the button.
    sheet_heading: str
    sheet_value: str
    sheet_changes: str
    sheet_confirm: str


class BelongingsPart(BaseModel):
    """The moped in the bank (Story 8.3): the buy rows and the moped owned."""

    # Used first, then new; empty while a moped is owned.
    moped_offers: list[MopedOfferView]
    moped: OwnedMopedView | None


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
        offers.append(
            MopedOfferView(
                option=MOPED_OPTION,
                model=model,
                name=_text(library, f"moped.{model}"),
                description=_text(library, f"moped.{model}_sub"),
                tip=item.tip,
                price=shown.price,
                price_text=format_kroner(shown.price),
                status=shown.status,
                status_text=_status_text(library, shown),
                action_label=item.action,
                locked=shown.status != "available" or not acting,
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
            _text(library, "moped.bought", {"amount": format_kroner(moped.start_value)}),
            _text(library, costs_key, {"amount": insurance}),
        ],
        action_label=_text(library, "moped.sell"),
        locked=not can_act(state, vctx.facts),
        sheet_heading=_text(library, "sheet.heading"),
        sheet_value=_text(library, "sheet.value", {"amount": value_text}),
        sheet_changes=_text(library, "sheet.changes"),
        sheet_confirm=_text(library, "sheet.confirm"),
    )


def build_belongings(vctx: ViewContext) -> BelongingsPart | None:
    """The moped in the bank; null with no playthrough."""
    state, library = vctx.state, vctx.content
    if state is None or library is None or vctx.config is None:
        return None
    return BelongingsPart(
        moped_offers=_offers(vctx, state, library), moped=_owned(vctx, state, library)
    )
