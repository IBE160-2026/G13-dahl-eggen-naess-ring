"""The savings target (FR-57, FR-55, FR-18, FR-49, FR-45, FR-48, NFR-4, NFR-7, worked example
25; AD-4, AD-8, AD-9, AD-13, AD-16; UX-DR23; Story 9.5). Pure.

**Targets.** The player pins one option with a price, even one that hasn't opened. The
targets are the player's goal's FR-18 rows with a price (`unlock_rows`, so goals 1 and 2 never
see the experience) and an item in the pinned library, in table order. The moped's row has
no price and rule 14 gives it two, so it gives two targets, `moped_used` then `moped_new`,
priced from config's `price_moped_used` and `price_moped_new` (a two-line rule-14 lookup:
`belongings` owns `moped_price` and may not change in this story, noted as a debt) and named
by `belongings`' texts for the bank's two rows. The other targets are keyed by their FR-18
option name and named by their item.

**Status.** `target_status` is the one place that decides it, so the hook, the proposer and
the view never disagree: `taken` (spent by its FR-48 rule or held, `open_options.option_taken`),
`closed` (after its last month), else `open` once its row has opened, else `locked`.

**The section.** `explain` stores the key pinned and the last cleared note (`cleared`: the
key and why). Pinning (`pin_savings_target{target}`) moves no money, records no choice and
appends no result. It is refused with `wrong_step` during the setup, and with
`invalid_option` for a key that isn't one of the player's targets or whose status is `taken`
or `closed`. It clears the note.

**Cleared.** The after-action hook (order 20, after `credit`'s 10) clears a target that is now
taken or closed, after any slice action (`take_option`, `buy_moped`, `take_gift_moped` take
one), and stores the note. The car licence's gift (a `belongings` month step) and a target
closing (the month passing) are not actions, so every reader derives it too (`pinned`): a
stored target whose status is taken or closed reads as cleared with the same note. The note
stays until the player pins again. A purchase and a gift share one note
(`target.cleared`, naming the item, so a moped pinned as new and bought used reads «Egen
moped»); a closed target has its own (`target.closed`).

**Progress.** The money counted is what can pay the option (`open_options.money_for`, the
rule `phone`'s bank row uses): the current account plus savings (FR-45, never the BSU or the
card), or for an option bought after debt (rule 13, the experience) that less debt
(`goals.available_money`), so the target never reads as reached while the bank's row says
«Mangler … kr». It is clamped to 0 and to the price, and the «have» row of an after-debt
target says so (`target.have_after_debt`). The percentage has one decimal, rounded half
up (worked example 25: 25 920 of 32 500 is 79.75…%, «79,8 %»), and is capped at 99,9 %
until the price is reached.

**Bank messages (FR-55).** The proposer (message order 21, after `phone`'s bank messages at
20) proposes the highest threshold of 25/50/75/100 % passed on the clamped sum, compared on
exact amounts (`sum × 100 ≥ t × price`), on the stored state at the selection step (after
savings interest), and only when it is above the highest one already arrived or carried for
the same target (`params.key`). Its group is `savings_target` and its rank the threshold.
Climbing back from below 0 sends 25 % once; re-pinning a target never resends. A message
that doesn't fit the month's cap is never carried (`carry=False`, #473): it is dropped, and
the proposer proposes the threshold of the target pinned then next month, so a carried
message never names a target the player has since replaced or bought.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict

from app.shared.engine import goals, ledger
from app.shared.engine.actions import ActionModel
from app.shared.engine.content_model import (
    GOAL_THRESHOLDS,
    MOPED_OPTION,
    ConfigVersion,
    LibraryVersion,
    LifeGoal,
    Message,
    OpenOption,
    SavingsTargetArrival,
    UnlockOption,
    UnlockRow,
)
from app.shared.engine.context import KernelContext
from app.shared.engine.facts import derived_flags_set
from app.shared.engine.format import (
    format_kroner,
    format_month,
    format_percent,
    format_signed_kroner,
    render,
)
from app.shared.engine.open_options import AFTER_DEBT_OPTIONS, money_for, option_taken
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.rounding import round_half_up
from app.shared.engine.selection import MessageCandidate, MessagesSection
from app.shared.engine.state import GameCore, section, with_section
from app.shared.engine.unlocks import has_closed, has_opened, opens_at, unlock_rows

EXPLAIN_TEXTS = "explain"
BELONGINGS_TEXTS = "belongings"
SAVINGS_TARGET_GROUP = "savings_target"
# The percentage in tenths of a per cent: 1 000 is 100 %.
FULL_TENTHS = 1000

# The moped's two targets (rule 14): the key, the `belongings` text naming the bank's row,
# and the config figure with the price. Used first, as the bank lists them.
MopedTarget = Literal["moped_used", "moped_new"]
MOPED_TARGETS: tuple[tuple[MopedTarget, str, str], ...] = (
    ("moped_used", "moped.used", "price_moped_used"),
    ("moped_new", "moped.new", "price_moped_new"),
)
TargetKey = UnlockOption | MopedTarget
TargetStatus = Literal["taken", "closed", "locked", "open"]
ClearedReason = Literal["taken", "closed"]


class ClearedTarget(BaseModel):
    """A target cleared because it was taken (bought or given) or closed."""

    model_config = ConfigDict(frozen=True)

    target: str
    reason: ClearedReason


class ExplainSection(BaseModel):
    """The `explain` slice's section (Story 9.5): the key of the savings target pinned, and
    the last cleared note. Every field has a default, so an older document loads with none."""

    model_config = ConfigDict(frozen=True)

    savings_target: str | None = None
    cleared: ClearedTarget | None = None


class PinSavingsTargetAction(ActionModel):
    """Pin `target` as the savings target now (FR-57). It moves no money and is no choice."""

    type: Literal["pin_savings_target"]
    target: TargetKey


@dataclass(frozen=True, slots=True)
class Target:
    """One target the player can follow: its key, the item and FR-18 row it belongs to, its
    price in kroner and its name."""

    key: str
    item: OpenOption
    row: UnlockRow
    price: int
    name: str


@dataclass(frozen=True, slots=True)
class Pinned:
    """The target pinned now (None when none, or when it was cleared), and why it was
    cleared (None when it wasn't)."""

    target: Target | None
    cleared: ClearedTarget | None


def _goal(facts: Mapping[str, object]) -> LifeGoal | None:
    return cast("LifeGoal | None", facts.get("life_goal"))


def _name(library: LibraryVersion, kind: str, key: str) -> str:
    return render(library.text(kind, key).text, {})


def catalogue(
    library: LibraryVersion, config: ConfigVersion, facts: Mapping[str, object]
) -> dict[str, Target]:
    """The player's targets by key, in table order (the moped's two in its row's place)."""
    targets: dict[str, Target] = {}
    figures = config.figures
    for row in unlock_rows(config, _goal(facts)):
        item = library.options.get(row.option)
        if item is None:
            continue
        if row.option == MOPED_OPTION:
            for key, text_key, figure in MOPED_TARGETS:
                price = getattr(figures, figure).value
                if price > 0:
                    name = _name(library, BELONGINGS_TEXTS, text_key)
                    targets[key] = Target(key, item, row, price, name)
            continue
        price = figures.unlock_price(row)
        if price is not None and price > 0:
            targets[row.option] = Target(row.option, item, row, price, item.name)
    return targets


def target_status(
    state: BaseModel, facts: Mapping[str, object], target: Target, month: int
) -> TargetStatus:
    """The target's status in `month`: taken, closed, open, or locked before it opens."""
    if option_taken(state, target.item, facts):
        return "taken"
    if has_closed(target.row, month):
        return "closed"
    return "open" if has_opened(target.row, month) else "locked"


def pinned(
    state: BaseModel, library: LibraryVersion, config: ConfigVersion, facts: Mapping[str, object]
) -> Pinned:
    """The target pinned now, or the note of the one cleared: a stored target that is now
    taken or closed reads as cleared, whether or not the hook has stored it yet."""
    stored = section(state, ExplainSection)
    if stored.savings_target is None:
        return Pinned(None, stored.cleared)
    target = catalogue(library, config, facts).get(stored.savings_target)
    if target is None:
        return Pinned(None, stored.cleared)
    month = section(state, GameCore).current_month
    status = target_status(state, facts, target, month)
    if status in ("taken", "closed"):
        return Pinned(None, ClearedTarget(target=target.key, reason=cast(ClearedReason, status)))
    return Pinned(target, None)


# --- progress ------------------------------------------------------------------------------


def money_counted(state: BaseModel, target: Target) -> int:
    """What can pay the target's option (`money_for`: after debt for the experience), never
    below 0 and never above the price."""
    return min(max(money_for(state, target.item.id), 0), target.price)


def after_debt(target: Target) -> bool:
    """Whether the target's option is bought after debt (rule 13: the experience)."""
    return target.item.id in AFTER_DEBT_OPTIONS


def raw_money(state: BaseModel, target: Target) -> int:
    """The money the target counts as it stands, below 0 too: the current account plus
    savings, less debt for an after-debt option."""
    if after_debt(target):
        return goals.available_money(state)
    book = section(state, ledger.LedgerSection)
    return book.current.amount + book.savings.amount


def progress_tenths(counted: int, price: int) -> int:
    """`counted` of `price` in tenths of a per cent, rounded half up; at most 999 until the
    price is reached."""
    tenths = round_half_up(Fraction(counted * FULL_TENTHS, price))
    return tenths if counted >= price else min(tenths, FULL_TENTHS - 1)


def percent_text(tenths: int) -> str:
    """«79,8 %», «0 %», «100 %», with the engine's percent format."""
    return format_percent(Decimal(tenths) / FULL_TENTHS)


def passed_threshold(counted: int, price: int) -> int | None:
    """The highest threshold the clamped sum has passed, on exact amounts; None for none."""
    passed = [t for t in GOAL_THRESHOLDS if counted * 100 >= t * price]
    return max(passed) if passed else None


# --- the action and the hook ---------------------------------------------------------------


def apply_pin_savings_target[S: BaseModel](
    state: S, action: PinSavingsTargetAction, ctx: KernelContext
) -> S:
    if not ctx.facts["gift_done"]:
        raise ActionRefused("wrong_step")
    month = section(state, GameCore).current_month
    target = catalogue(ctx.content, ctx.config, ctx.facts).get(action.target)
    if target is None or target_status(state, ctx.facts, target, month) in ("taken", "closed"):
        raise ActionRefused("invalid_option")
    return with_section(state, ExplainSection(savings_target=target.key))


def after_savings_action[S: BaseModel](state: S, action: BaseModel, ctx: KernelContext) -> S:
    """Clear a pinned target the action took (or that has closed), with its note."""
    stored = section(state, ExplainSection)
    if stored.savings_target is None:
        return state
    shown = pinned(state, ctx.content, ctx.config, ctx.facts)
    if shown.target is not None or shown.cleared is None:
        return state
    if shown.cleared.target != stored.savings_target:
        return state
    return with_section(state, ExplainSection(cleared=shown.cleared))


# --- the bank messages ---------------------------------------------------------------------


def _threshold_message(library: LibraryVersion, threshold: int) -> Message | None:
    for message in library.messages.values():
        arrival = message.arrival
        if isinstance(arrival, SavingsTargetArrival) and arrival.threshold == threshold:
            return message
    return None


def _sent(state: BaseModel, library: LibraryVersion, key: str) -> list[int]:
    """The thresholds already arrived or carried for the target `key`."""
    stored = section(state, MessagesSection)
    sent = []
    for item in [*stored.arrived, *stored.carried]:
        message = library.messages.get(item.id)
        if message is None or item.params.get("key") != key:
            continue
        if isinstance(message.arrival, SavingsTargetArrival):
            sent.append(message.arrival.threshold)
    return sent


def propose_savings_target_messages(
    state: BaseModel, ctx: KernelContext, month: int
) -> list[MessageCandidate]:
    """The pinned target's highest newly passed threshold, as a bank message."""
    target = pinned(state, ctx.content, ctx.config, ctx.facts).target
    if target is None:
        return []
    passed = passed_threshold(money_counted(state, target), target.price)
    if passed is None or passed <= max(_sent(state, ctx.content, target.key), default=0):
        return []
    message = _threshold_message(ctx.content, passed)
    if message is None:
        return []
    params = {"key": target.key, "target": target.name, "amount": format_kroner(target.price)}
    return [
        MessageCandidate(
            id=message.id,
            version=message.version,
            category="bank",
            drawn=False,
            params=params,
            group=SAVINGS_TARGET_GROUP,
            rank=passed,
            carry=False,
        )
    ]


# --- the view ------------------------------------------------------------------------------


class TargetRow(BaseModel):
    """A row of the panel: its label and the engine's amount beside it."""

    label: str
    # Raw kroner, for comparisons only; the UI shows `amount_text`.
    amount: int
    amount_text: str


class TargetChoice(BaseModel):
    """A target the sheet lists: one that can be pinned now (neither taken nor closed)."""

    # The key `pin_savings_target` sends.
    key: str
    name: str
    price: int
    price_text: str
    status: Literal["locked", "open"]
    # «Kan kjøpes fra januar 2029.», «Kan kjøpes nå.», or a condition's line it still lacks.
    status_text: str
    # It is the target pinned now.
    pinned: bool


class SavingsTargetView(BaseModel):
    """The bank's savings target (surface 17, UX-DR23)."""

    # «Sparemål: Billappen», or «Sparemål» with none pinned.
    heading: str
    # The key pinned, or null.
    target: str | None
    # The progress in tenths of a per cent (0-1000) and as text («79,8 %»), after the planned
    # activities; null with none pinned.
    tenths: int | None
    percent_text: str | None
    # The price, the money counted, the planned activities (when they change it) and what is
    # missing (when above 0); empty with none pinned.
    rows: list[TargetRow]
    # When it can be bought: «Kan kjøpes fra januar 2029.», «Kan kjøpes nå.», or the line of
    # a condition it still lacks («Du trenger mopedlappen først.»); null with none pinned.
    status_text: str | None
    # «Etter planlagte aktiviteter» and «Før planen: 79,8 %.», when the plan changes the sum.
    after_plan: str | None
    before_plan: str | None
    # The line with none pinned (another when nothing is left to pick); null with one.
    empty: str | None
    # The note of a target cleared since the last pin; null with none.
    cleared: str | None
    # The sheet's intro and its list, in table order.
    sheet_intro: str
    choices: list[TargetChoice]
    # Pinning can't be sent now: the setup is open or the life isn't active.
    locked: bool


def _text(library: LibraryVersion, key: str, params: Mapping[str, str] | None = None) -> str:
    return render(library.text(EXPLAIN_TEXTS, key).text, params or {})


def _row(library: LibraryVersion, key: str, amount: int, text: str | None = None) -> TargetRow:
    return TargetRow(
        label=_text(library, key), amount=amount, amount_text=text or format_kroner(amount)
    )


def _status_text(
    library: LibraryVersion,
    config: ConfigVersion,
    facts: Mapping[str, object],
    target: Target,
    status: str,
    month: int,
) -> str:
    if status == "open":
        # Open but not yet buyable: the first unmet condition's line, as the bank's row says.
        flags = derived_flags_set(facts)
        unmet = next((c for c in target.item.requires if c.flag not in flags), None)
        return unmet.missing if unmet is not None else _text(library, "target.open")
    start_year = config.figures.start_year.value
    name = format_month(opens_at(target.row), open_month=month, start_year=start_year)
    return _text(library, "target.opens", {"month": name})


def _cleared_text(
    library: LibraryVersion, targets: Mapping[str, Target], cleared: ClearedTarget | None
) -> str | None:
    target = targets.get(cleared.target) if cleared is not None else None
    if cleared is None or target is None:
        return None
    if cleared.reason == "closed":
        return _text(library, "target.closed", {"target": target.name})
    # Taken names the item: a moped bought or given is either model, whichever was pinned.
    return _text(library, "target.cleared", {"target": target.item.name})


def _choices(
    state: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
    facts: Mapping[str, object],
    targets: Mapping[str, Target],
    pinned_key: str | None,
) -> list[TargetChoice]:
    """The targets that can be pinned now, in table order."""
    month = section(state, GameCore).current_month
    choices = []
    for target in targets.values():
        status = target_status(state, facts, target, month)
        if status == "locked" or status == "open":
            choices.append(
                TargetChoice(
                    key=target.key,
                    name=target.name,
                    price=target.price,
                    price_text=format_kroner(target.price),
                    status=status,
                    status_text=_status_text(library, config, facts, target, status, month),
                    pinned=target.key == pinned_key,
                )
            )
    return choices


def _progress_rows(
    state: BaseModel, after: BaseModel, library: LibraryVersion, target: Target
) -> tuple[list[TargetRow], str | None, str | None]:
    """The rows after the plan, and the after-the-plan mark and the figure before the plan
    when the plan changes the sum (FR-49)."""
    counted = money_counted(after, target)
    have = "target.have_after_debt" if after_debt(target) else "target.have"
    rows = [
        _row(library, "target.price", target.price),
        _row(library, have, raw_money(after, target)),
    ]
    after_plan = before_plan = None
    planned = raw_money(after, target) - raw_money(state, target)
    if planned:
        before = progress_tenths(money_counted(state, target), target.price)
        after_plan = _text(library, "target.after_plan")
        before_plan = _text(library, "target.before_plan", {"percent": percent_text(before)})
        rows.append(_row(library, "target.planned", planned, format_signed_kroner(planned)))
    missing = target.price - counted
    if missing > 0:
        rows.append(_row(library, "target.missing", missing))
    return rows, after_plan, before_plan


def build_savings_target(
    state: BaseModel,
    after: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
    facts: Mapping[str, object],
) -> SavingsTargetView | None:
    """The panel on the stored state, its progress on `after` (the view's after-the-plan
    copy, AD-4); null when the player has no target to pin."""
    targets = catalogue(library, config, facts)
    if not targets:
        return None
    core = section(state, GameCore)
    shown = pinned(state, library, config, facts)
    target = shown.target
    choices = _choices(state, library, config, facts, targets, target.key if target else None)
    cleared = _cleared_text(library, targets, shown.cleared)
    locked = core.status != "active" or not facts.get("gift_done")
    intro = _text(library, "target.sheet_intro")
    if target is None:
        return SavingsTargetView(
            heading=_text(library, "target.title"),
            target=None,
            tenths=None,
            percent_text=None,
            rows=[],
            status_text=None,
            after_plan=None,
            before_plan=None,
            # With nothing left to pick, the card says so rather than asking for a pick.
            empty=_text(library, "target.none" if choices else "target.none_left"),
            cleared=cleared,
            sheet_intro=intro,
            choices=choices,
            locked=locked,
        )
    tenths = progress_tenths(money_counted(after, target), target.price)
    rows, after_plan, before_plan = _progress_rows(state, after, library, target)
    status = target_status(state, facts, target, core.current_month)
    return SavingsTargetView(
        heading=_text(library, "target.heading", {"target": target.name}),
        target=target.key,
        tenths=tenths,
        percent_text=percent_text(tenths),
        rows=rows,
        status_text=_status_text(library, config, facts, target, status, core.current_month),
        after_plan=after_plan,
        before_plan=before_plan,
        empty=None,
        cleared=cleared,
        sheet_intro=intro,
        choices=choices,
        locked=locked,
    )
