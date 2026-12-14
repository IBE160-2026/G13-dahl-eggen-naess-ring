"""Open options (FR-48, FR-18, FR-45, NFR-7, rule 13, Story 5.4): `take_option`, the one
status, the view and the `experience_bought` fact. Pure.

An open option is an item of the pinned library's `options/` (`OpenOption`), keyed by its
FR-18 option name. Its months and price stay in the config's FR-18 row, which only
`unlocks.py` reads (`row_for`, `has_opened`, `has_closed`, `last_month`), and the row
names its price figure (`unlock_price`).

`option_state` is the one place that decides an option's status for a player in a month;
the action, the bank's list, the offer's thread and the offer proposer all call it. In
this order:

- no row for the player's life goal (the experience for goal 1 or 2): no status, so the
  option isn't listed and taking it is refused;
- `taken`: a `once` or `one_card` option is spent by an earlier `option` choice record
  for it (or its `held_flag` set); a `one_at_a_time` option is held while its `held_flag`
  is set, and open again once it isn't (`shared/engine/open_options.py`'s `option_taken`,
  which `explain`'s savings target asks too, Story 9.5);
- `locked`: before its month («fra 18 år», never takeable: FR-18, NFR-7);
- `expired`: after its last month (the experience after 56), or, for an option taken only
  in an offer month (`unlocks.OFFER_MONTH_ONLY`: the summer job), outside one after its
  first offer (#378), so it is locked as `take_job` refuses it; taken in that offer month,
  it reads `taken` instead. Its text names the last
  month, or the lapsed offer month, with the year when that lies in another calendar year;
- `blocked`: a condition's derived flag isn't set, with the condition's own line;
- `missing_money`: the price is more than the money a choice can use (FR-45: the current
  account plus savings, `ledger.money_for_choices`), or, for an option bought after debt
  (rule 13, `open_options.AFTER_DEBT_OPTIONS`: the experience), than
  `goals.available_money`, so debt counts and a loan can't pay it. Never the card. It
  stays open and listed;
- `available`.

`take_option{option}` refuses before anything changes (NFR-7): `wrong_step` while the
start's setup is open, then `invalid_option` (422, as Story 5.3's `require_open` and an
unaffordable event option refuse) when the library has no item for it or its status
isn't `available`, or when one of its effects isn't possible. Then it records a choice
of kind `option` (`event_id`/`event_version` the item's id and version, option 0, no
wellbeing; never the month's real choice), pays the row's price from the current account
with savings covering the rest (`ledger.pay`, row `choice`) and applies the item's
effects through their handlers, all under the choice's cause (AD-9). It appends no
result: the bank's row and «Hvorfor?» carry the cause link. Its effect is now, not next
month.

`OptionView` is the same in the bank's list (`PhonePart.options`), the offer's thread
(`MessageRowView.option`) and, from Story 6.3, the job view. Its figures come from
`format_kroner`; the texts hold none. An available option that costs money carries its
confirm sheet (#382, `open_options.purchase_confirm`): the button opens it, and only its
own button sends `take_option`. An available option the player can't act on now (the
start's setup open, or a finished life) carries why in `locked_reason` (#549, UX-DR11), as
`money` and `credit` do; a finished life wins over the setup.

Story 6.3: the jobs (`WORK_OPTIONS`, with Story 6.4's summer job) are taken with `work`'s
`take_job`, which starts the job next month with its terms, so `take_option` refuses them
(`invalid_option`) and the bank's list leaves them out: they are on /jobb. Their items give
the offer's thread the name, description and tip, and their `held_flag` (`has_job`,
`has_full_time_job`, `has_summer_job`) makes one held read as `taken` with the item's own
`held` line («Du har en jobb.») instead of «Kjøpt.».

Story 7.1: the credit card is taken the same way, with `credit`'s `take_card` (it picks how
the bill is paid), so it is in `OWN_ACTION_OPTIONS` with the jobs: `take_option` refuses it
and the bank's list leaves it out (the card panel offers it).

Story 8.3: the moped has two prices (rule 14), so `belongings` sells it with its own
`buy_moped{model}` and lists its two rows itself; it is in `OWN_ACTION_OPTIONS` too.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, cast

from pydantic import BaseModel

from app.shared.engine import ledger
from app.shared.engine.actions import ActionModel
from app.shared.engine.choices import ChoicesSection, record_choice
from app.shared.engine.content_model import (
    MOPED_OPTION,
    WORK_OPTIONS,
    ConfigVersion,
    LibraryVersion,
    LifeGoal,
    OpenOption,
    UnlockOption,
    UnlockRow,
)
from app.shared.engine.context import KernelContext
from app.shared.engine.effects import apply_effects, option_possible, own_action
from app.shared.engine.facts import derived_flags_set
from app.shared.engine.format import format_kroner, format_month, render
from app.shared.engine.open_options import (
    PurchaseConfirmView,
    money_for,
    option_taken,
    purchase_confirm,
    taken_before,
)
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, section
from app.shared.engine.unlocks import (
    has_closed,
    has_opened,
    lapsed_offer,
    last_month,
    require_open,
    row_for,
    unlock_rows,
)
from app.shared.engine.view import TEASER_AGE

PHONE_TEXTS = "phone"
EXPERIENCE: UnlockOption = "experience"
# The options another slice's own action takes (Stories 6.3, 6.4, 7.1 and 8.3): never
# `take_option`, and never in the bank's list.
OWN_ACTION_OPTIONS: frozenset[str] = frozenset({*WORK_OPTIONS, "credit_card", MOPED_OPTION})

OptionStatus = Literal["locked", "available", "missing_money", "blocked", "taken", "expired"]

# Why an available option's button is locked (#549, UX-DR11; EXPERIENCE «Open options»):
# a finished life, or the start's setup. `belongings` has its own copy (AD-21).
LOCKED_ENDED = "Spillet er avsluttet, så du kan ikke kjøpe noe."
LOCKED_SETUP = "Du kan kjøpe når oppstarten er ferdig."


class TakeOptionAction(ActionModel):
    """Take the open option `option` (its FR-18 option name) now."""

    type: Literal["take_option"]
    option: UnlockOption


@dataclass(frozen=True, slots=True)
class OptionState:
    """An option's status for a player in a month, with what its view shows."""

    status: OptionStatus
    row: UnlockRow
    # The row's price in kroner, None for an option with no price.
    price: int | None
    # The kroner it lacks while `missing_money`, else 0.
    missing: int = 0
    # The unmet condition's line while `blocked`.
    reason: str | None = None
    # The last month it could be taken while `expired` (its last month, or the lapsed
    # offer month), else None.
    last: int | None = None


class OptionView(BaseModel):
    """An open option as the bank, the offer's thread and the job view show it."""

    # The FR-18 option name, which `take_option` sends.
    option: UnlockOption
    name: str
    description: str
    # One sentence, or None.
    tip: str | None
    # The row's price in kroner, and as text («60 000 kr»); None with no price.
    price: int | None
    price_text: str | None
    status: OptionStatus
    # «fra 18 år», «Mangler 12 000 kr», the condition's line, «Kjøpt.», or «Tilbudet varte
    # ut august.»; None while available.
    status_text: str | None
    # The button's label, naming what is bought («Kjøp opplevelsen»).
    action_label: str
    # The button can't send now: the status isn't `available`, the setup is open, or the
    # life isn't active.
    locked: bool
    # The confirm sheet the button opens (#382): set while the option can be taken now
    # (`available`, not `locked`) and costs money; None otherwise.
    confirm: PurchaseConfirmView | None = None
    # Why an available option's button is locked (#549): `LOCKED_ENDED` on a finished life,
    # else `LOCKED_SETUP` while the setup is open; None otherwise (the other locked statuses
    # have `status_text` as their reason).
    locked_reason: str | None = None


def _goal(facts: Mapping[str, object]) -> LifeGoal | None:
    return cast("LifeGoal | None", facts.get("life_goal"))


def option_state(
    state: BaseModel,
    config: ConfigVersion,
    facts: Mapping[str, object],
    item: OpenOption,
    month: int,
) -> OptionState | None:
    """The option's status in `month`; None when the table has no row for the player's
    life goal (the option isn't the player's)."""
    row = row_for(config, item.id, _goal(facts))
    if row is None:
        return None
    price = config.figures.unlock_price(row)
    if option_taken(state, item, facts):
        return OptionState("taken", row, price)
    if not has_opened(row, month):
        return OptionState("locked", row, price)
    if has_closed(row, month):
        return OptionState("expired", row, price, last=last_month(row))
    lapsed = lapsed_offer(row, month)
    if lapsed is not None:
        # Taken in the lapsed offer month (work's `take_job` records it there): the offer
        # was accepted, not missed, so it reads `taken` with its `held` line.
        if _taken_in(state, item.id, lapsed):
            return OptionState("taken", row, price)
        return OptionState("expired", row, price, last=lapsed)
    flags = derived_flags_set(facts)
    unmet = next((c for c in item.requires if c.flag not in flags), None)
    if unmet is not None:
        return OptionState("blocked", row, price, reason=unmet.missing)
    missing = max((price or 0) - money_for(state, item.id), 0)
    if missing:
        return OptionState("missing_money", row, price, missing=missing)
    return OptionState("available", row, price)


def _taken_in(state: BaseModel, option: str, month: int) -> bool:
    """Whether an `option` choice record for `option` was made in `month`."""
    return any(
        record.kind == "option" and record.event_id == option and record.month == month
        for record in section(state, ChoicesSection).records
    )


def _text(library: LibraryVersion, key: str, params: Mapping[str, str] | None = None) -> str:
    return render(library.text(PHONE_TEXTS, f"option.{key}").text, params or {})


def _status_text(
    library: LibraryVersion,
    config: ConfigVersion,
    item: OpenOption,
    shown: OptionState,
    month: int,
) -> str | None:
    match shown.status:
        case "locked":
            return TEASER_AGE.format(age=shown.row.age)
        case "missing_money":
            return _text(library, "missing", {"amount": format_kroner(shown.missing)})
        case "blocked":
            return shown.reason
        case "taken":
            return item.held if item.held is not None else _text(library, "taken")
        case "expired":
            if shown.last is None:
                return None
            start_year = config.figures.start_year.value
            name = format_month(shown.last, open_month=month, start_year=start_year)
            return _text(library, "expired", {"month": name})
        case _:
            return None


def can_act(state: BaseModel, facts: Mapping[str, object]) -> bool:
    """Whether the player can take an option at all now: the life is active and the
    start's setup is done."""
    return section(state, GameCore).status == "active" and bool(facts.get("gift_done"))


def _locked_reason(state: BaseModel, facts: Mapping[str, object]) -> str | None:
    """Why an available option can't be taken now (`can_act`'s two parts, #549): a finished
    life before the setup; None when the player can act."""
    if can_act(state, facts):
        return None
    if section(state, GameCore).status != "active":
        return LOCKED_ENDED
    return LOCKED_SETUP


def option_view(
    state: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
    facts: Mapping[str, object],
    item: OpenOption,
    month: int,
) -> OptionView | None:
    """The option as the player sees it in `month`; None when it isn't the player's."""
    shown = option_state(state, config, facts, item, month)
    if shown is None:
        return None
    available = shown.status == "available"
    acting = can_act(state, facts)
    return OptionView(
        option=item.id,
        name=item.name,
        description=item.description,
        tip=item.tip,
        price=shown.price,
        price_text=format_kroner(shown.price) if shown.price is not None else None,
        status=shown.status,
        status_text=_status_text(library, config, item, shown, month),
        action_label=item.action,
        locked=not available or not acting,
        confirm=(
            purchase_confirm(state, library, item.name, shown.price, item.action)
            if available and acting
            else None
        ),
        locked_reason=_locked_reason(state, facts) if available else None,
    )


def listed_options(
    state: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
    facts: Mapping[str, object],
    month: int,
) -> list[OptionView]:
    """The bank's «Kan kjøpes eller selges» (EXPERIENCE «Open options»): the player's
    goal's options with an item, in table order, that are neither taken nor expired. A
    locked one shows with its age. The jobs are on /jobb, not here (Story 6.3), and the
    moped's two rows are `belongings`' (Story 8.3)."""
    shown = []
    for row in unlock_rows(config, _goal(facts)):
        item = library.options.get(row.option)
        if item is None or item.id in OWN_ACTION_OPTIONS:
            continue
        view = option_view(state, library, config, facts, item, month)
        if view is not None and view.status not in ("taken", "expired"):
            shown.append(view)
    return shown


def apply_take_option[S: BaseModel](state: S, action: TakeOptionAction, ctx: KernelContext) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    item = ctx.content.options.get(action.option)
    # A job, and the summer job, is taken with `take_job` (Stories 6.3, 6.4), the card with
    # `take_card` (Story 7.1) and the moped with `buy_moped` (Story 8.3), never here.
    if item is None or item.id in OWN_ACTION_OPTIONS:
        raise ActionRefused("invalid_option")
    month = section(state, GameCore).current_month
    require_open(ctx.config, item.id, month, _goal(ctx.facts))
    shown = option_state(state, ctx.config, ctx.facts, item, month)
    if shown is None or shown.status != "available":
        raise ActionRefused("invalid_option")
    if not option_possible(state, item.effects, ctx.effects, ctx):
        raise ActionRefused("invalid_option")
    # Story 7.4: an effect answered by its own action (asking family) belongs to an event's
    # option, never to an open option.
    if own_action(item.effects, ctx.effects) is not None:
        raise ActionRefused("invalid_option")

    # Every refusal is above; the writes follow.
    state, seq = record_choice(
        state,
        month=month,
        event_id=item.id,
        event_version=item.version,
        option=0,
        stress=0,
        social=0,
        kind="option",
    )
    cause = ledger.choice_cause(seq)
    if shown.price:
        # FR-45's row `choice` (Story 3.4): savings cover what the current account lacks.
        state = ledger.pay(
            state, shown.price, cause=cause, flow_class="out", part="purchases", row="choice"
        )
    state, _ = apply_effects(state, item.effects, cause, ctx)
    return state


def provide_experience_bought(state: BaseModel) -> bool:
    """`experience_bought` (rule 13): goal 3's experience was taken."""
    return taken_before(state, EXPERIENCE)
