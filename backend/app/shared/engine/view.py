"""The player view (AD-13): one function, assembled from the slices' view parts. Pure.

`view()` takes an optional state: with no playthrough it answers `status: none` and
the parts render from the versions a start would pin now. It never reads the seed
(which isn't in the state), the draw store, an unpicked option's wellbeing effects or
anything not yet revealed. `pending` is derived, not stored: the first row of
`PENDING_PRECEDENCE` whose condition holds wins, computed once before the parts.

The kernel's own fields are the calendar (from config `start_year`; content never
writes a year or a month name) and the open month's results, rendered here from the
pinned content: the option's result heading and marker, and the `result` texts. Every
kroner string comes from `format_kroner`. One renderer serves the pengegave and the
regular events (Story 2.5): money lines become chips, then a wellbeing chip per non-zero
part of the choice's effect (Story 2.7, from its choice record), and the outcome list is the
savings and current account before → after, a fixed-cost line for a monthly cost, and
each line's own text from content (a flag change). The room's line for each result
(what changed, or «Rommet er som før.») is the `belongings` slice's `room` view part
(Story 8.1); the frontend adds it to the end of the outcome list.

The hub (surface 08, Story 2.6) is the kernel's too: its visually hidden heading, the
sentence under «Denne måneden» (`hub` texts; Story 6.3: none beside chips) and the CTA's
label, «Fortsett til <next month>», or «Se hvordan det gikk» in month 60. A completed life
has no CTA: the hub shows the `completed` text instead, until Story 4.4 builds the ending.
In month 60 the view lists the action members whose effect starts next month as having
none (FR-49).

«Denne måneden»'s chips (Story 3.1) are the hub's view rows (AD-21): each row the slices
registered in the `hub_month` slot builds a `HubChipView` or nothing, in order, under the
sentence. Their kinds (`HubChipKind`) are the hub's own, apart from the result's chips.
«Hva gikk pengene til?» (Story 3.3, UX-DR29) is the view-row slot `hub_summary`, with the
row model `MonthSummaryRow`: what the open month's money went to (spending, fixed costs,
the bills line at 18), shown as `hub.month_summary`; the frontend hides it when empty.

The year end (surface 23, Story 4.1): `year_end` is true in a December month (12, 24, 36,
48, 60) while the life is active and nothing is pending, so it follows December's event
or crisis and holds until continue. Its «Hva endret seg i år» is the view-row slot
`year_end.changed`: `view()` builds every slot's rows before the parts and hands them to
the parts in `vctx.rows`, so `year` lists what other slices add without importing them
(AD-21). The teaser (FR-15) is a single-winner field: the first row of
`TEASER_PRECEDENCE` that gives one wins (the next age unlock, then, with no unlock left,
the boomerang hint while a scheduled follow-up waits whose opener's flag isn't cleared
(Story 5.5, #378: one that will be dropped `flag_cleared` gives none), then the ending at 20
from month 55). Its age and price are view fields beside its text, never placeholders
(AD-13). The boomerang hint is one generic sentence with no name, age or price, so it is
no locked post-it (UX-DR31), and it never names a follow-up that hasn't arrived.

The recap (surface 24, Story 4.3): `last_action_at` is the row's `last_played_at`, the
time of the last applied action (null with no row), so the client can measure a break
against the envelope's `server_time`. The recap's facts are the view-row slot
`recap.facts`, with the row model `FactRow`: `year` adds where the player is and the
current account, and later slices add theirs (messages, the plan).

The plan (Story 6.2, AD-4): while the life is active and past the setup, `view()` runs
`pipeline.apply_plan` once on a copy of the state (the open month's planned activities
applied, then rule 12's step) and passes it on as `ViewContext.after_plan`, so the goal
card, the wellbeing tile and the plan read one after-the-plan state. It is never stored.

The crisis check (Story 7.5, FR-49, UX-DR26): on that copy, with its own merged facts,
`view()` runs `triggers.crisis_check` once (in December on `pipeline.apply_plan_to_bsu`'s
copy instead, which runs on to the December BSU deduction, since the month-end trigger
record is taken after it) and passes it on as `ViewContext.crisis_check`
(`credit`'s band reads it). `continue_warning` is a single-winner field: the first row of
`CONTINUE_WARNING_PRECEDENCE` that holds wins (month 60 with a trigger that was true at the
end of month 59 too, month 59 with a trigger, a trigger when the next month can be a crisis
month), else `none`; a trigger during a cooldown asks nothing. `continue_warning_text` is
its `crisis` text (`warning.<kind>`) with the month a crisis would start (`format_month`),
null for `none`.

Next month's known costs (Story 9.4, FR-57): with a playthrough, `view()` runs
`pipeline.upcoming_costs` once (the kernel's upcoming-cost providers, on the stored state)
and passes the list on as `ViewContext.upcoming_costs`; `explain` builds the bank's row
from it.
"""

import uuid
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import datetime
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal, cast

from pydantic import BaseModel

from app.shared.engine.choices import ChoiceRecord, ChoicesSection
from app.shared.engine.content_model import (
    ConfigVersion,
    ContentIdMissing,
    ContentSet,
    EffectParams,
    LibraryVersion,
    LifeGoal,
    UnlockOption,
)
from app.shared.engine.context import NO_EFFECTS, EffectTable, ViewContext
from app.shared.engine.facts import default_facts, merged_facts
from app.shared.engine.follow_ups import has_flag_cleared, waiting
from app.shared.engine.format import (
    MONTH_LABELS,
    MONTH_NAMES,
    format_age,
    format_kroner,
    format_month,
    format_points,
    render,
)
from app.shared.engine.results import ResultEntry, ResultLine, ResultsSection
from app.shared.engine.selection import open_event
from app.shared.engine.state import LAST_MONTH, GameCore, section
from app.shared.engine.triggers import CrisisCheck, crisis_check
from app.shared.engine.unlocks import next_unlock
from app.shared.engine.upcoming import Upcoming
from app.shared.engine.wellbeing import Band

if TYPE_CHECKING:
    from app.shared.engine.kernel import Kernel

ViewStatus = Literal["none", "active", "completed", "ended"]
Pending = Literal["none", "setup_avatar", "setup_gift", "event", "crisis_step"]
# What continuing asks first (Story 7.5, FR-49): nothing, a crisis next month, or month 59's
# and month 60's own texts.
ContinueWarning = Literal["none", "trigger", "month_59", "month_60"]

# The age the game starts at: month 1 is January of the year the player turns 15.
START_AGE = 15
RESULT_TEXTS = "result"
HUB_TEXTS = "hub"
# The hub's own words beside the month name (mockup V.hjem, EXPERIENCE «Focus moves»).
HUB_HEADING = "Hjem, {month}"
CONTINUE_LABEL = "Fortsett til {month}"
LAST_CONTINUE_LABEL = "Se hvordan det gikk"
TEASER_TEXTS = "teaser"
# The age beside a teaser's name, «fra 16 år» (mockup V.aarsslutt).
TEASER_AGE = "fra {age} år"
# From this month, with nothing left to unlock, the teaser points to the ending (FR-15).
ENDING_TEASER_FROM = 55
MONTHS_PER_YEAR = 12
# The year end's «Hva endret seg i år», a view-row slot (AD-21, Story 4.1): the kernel's
# `ROW_SLOTS` gives it the row model `ChangedRow`.
YEAR_END_CHANGED = "year_end.changed"
# The year end's money rows under its chips, a view-row slot (AD-21, Story 3.2): the
# kernel's `ROW_SLOTS` gives it the row model `YearMoneyRow`. First the expected BSU
# deduction; Story 6.5's tax line joins it.
YEAR_END_MONEY = "year_end.money"
# The recap's facts (surface 24, Story 4.3), a view-row slot with the row model `FactRow`.
RECAP_FACTS = "recap.facts"
# The crisis check's texts (Story 7.5): `continue_warning`'s are `warning.<kind>`.
CRISIS_TEXTS = "crisis"


class Calendar(BaseModel):
    """The open month on the calendar (FR-46a): the timeline's heading and segments."""

    month: int
    calendar_month: int
    year: int
    age: int
    month_name: str
    # «15 år · 2026», shown beside the month name.
    meta: str
    # «Januar · 15 år · 2026».
    heading: str
    month_labels: list[str]
    # The month after this one, «Februar»; null in month 60.
    next_month_name: str | None


class SceneView(BaseModel):
    """The mirror's text alternative and its Kalam marker (UX-DR7)."""

    alt: str
    marker: str


ChipKind = Literal["saved", "spent", "received", "stress", "social"]
# The result lines shown as money chips, by their `chip.<kind>` text.
CHIP_KINDS: tuple[ChipKind, ...] = ("saved", "spent", "received")
# The wellbeing chips (Story 2.7): one per non-zero part of the choice's effect, after the
# money chips, by their `chip.<kind>` text.
WELLBEING_CHIP_KINDS: tuple[ChipKind, ...] = ("stress", "social")
# The line of a monthly cost (life's `monthly_cost` effect), shown as a fixed-cost outcome.
MONTHLY_COST_LINE = "monthly_cost"
Direction = Literal["up", "down", "same"]


class ChipView(BaseModel):
    kind: ChipKind
    # Raw signed kroner, or signed points for a wellbeing chip (`stress`, `social`), for
    # comparisons only; the UI shows `text`.
    amount: int
    text: str


# The view-row slot of «Denne måneden»'s chips on Hjem (AD-21, Story 3.1).
HUB_MONTH = "hub_month"
# The view-row slot of the month summary «Hva gikk pengene til?» on Hjem (AD-21, Story
# 3.3): the kernel's `ROW_SLOTS` gives it the row model `MonthSummaryRow`.
HUB_SUMMARY = "hub_summary"
# A hub chip's kind: `interest`, the month's savings interest (Story 3.1); `wage`, the
# month's wage (`work`), and `spending`, the month's spending (`money`), Story 6.3.
HubChipKind = Literal["wage", "spending", "interest"]


class InterestSheetView(BaseModel):
    """The interest sheet (UX-DR16): what interest is, the engine's four-line calculation
    («5 048 kr», «× 2,87 %», «÷ 12 måneder», «= 12 kr denne måneden»), a pointer to
    earning more and the BSU rate, all plain sentences."""

    title: str
    intro: str
    lines: list[str]
    pointer: str
    bsu: str


class HubChipView(BaseModel):
    """A money chip under «Denne måneden» (UX-DR10). With a `sheet` it is a button that
    opens it (the interest chip, with its (i))."""

    kind: HubChipKind
    # Raw signed kroner, for comparisons only; the UI shows `text`.
    amount: int
    # «+12 kr rente».
    text: str
    # The interest sheet the chip opens; null for a chip that is no button.
    sheet: InterestSheetView | None


class MonthSummaryRow(BaseModel):
    """One row of «Hva gikk pengene til?» (UX-DR29, Story 3.3): a slice's row in the
    `hub_summary` slot, in its order. A row with no amount is a line of text (the bills
    line at 18)."""

    # Stable within the slot, for the frontend's keys: `<slice>.<name>`.
    id: str
    # «Hverdagsforbruk», «Faste utgifter», or the line itself.
    title: str
    # Raw signed kroner, for comparisons only; the UI shows `amount_text`. Null for a line.
    amount: int | None
    # «−537 kr»; null for a line.
    amount_text: str | None
    # The line under the title: example purchases, or the costs' names; null for none.
    meta: str | None
    # How Hjem marks the amount (Story 3.4): `out` for money spent, `move` for money moved
    # between the player's own accounts (the automatic transfer from savings), muted like
    # the bank's moves.
    key: Literal["out", "move"] = "out"


class OutcomeView(BaseModel):
    direction: Direction
    text: str


class ResultView(BaseModel):
    """One entry of the open month's results, rendered (surface 13)."""

    id: str
    heading: str
    scene: SceneView
    chips: list[ChipView]
    outcomes: list[OutcomeView]


class ChangedRow(BaseModel):
    """One row of the year end's «Hva endret seg i år» (AD-21, Story 4.1): a slice's row in
    the `year_end.changed` slot, in its order."""

    # Stable within the slot, for the frontend's keys: `<slice>.<name>`.
    id: str
    direction: Direction
    text: str
    # The band of a wellbeing figure the row states, from the engine's one band function;
    # null for any other row.
    band: Band | None


class YearMoneyRow(BaseModel):
    """One line under the year end's money chips (AD-21, Story 3.2): a slice's row in the
    `year_end.money` slot, in its order."""

    # Stable within the slot, for the frontend's keys: `<slice>.<name>`.
    id: str
    text: str


class FactRow(BaseModel):
    """One row of the recap's facts card (AD-21, Story 4.3): a slice's row in the
    `recap.facts` slot, in its order. The label on the left, the value on the right."""

    # Stable within the slot, for the frontend's keys: `<slice>.<name>`.
    id: str
    # «Brukskonto».
    label: str
    # «1 250 kr».
    text: str


TeaserKind = Literal["unlock", "boomerang", "ending"]


class TeaserView(BaseModel):
    """What comes next (FR-15): the next age unlock, a hint that an earlier choice comes
    back (Story 5.5), or the ending at 20 (surface 23)."""

    kind: TeaserKind
    # The FR-18 row's option and name, «Mopedlappen»; null for the boomerang hint and the
    # ending.
    option: UnlockOption | None
    name: str | None
    # The age it opens at, raw and as «fra 16 år»; null for the boomerang hint and the
    # ending.
    age: int | None
    age_text: str | None
    sentence: str
    # Raw kroner and «12 000 kr» when the row has a price, else null.
    price: int | None
    price_text: str | None


class HubView(BaseModel):
    """Surface 08's own texts (Story 2.6), for an active or a completed life."""

    # The visually hidden h1, «Hjem, januar».
    heading: str
    # The mirror-selfie scene; its marker is the nickname.
    scene: SceneView
    # The sentence under «Denne måneden»: month 1's and month 60's, or, in any other month
    # with only an interest chip or none, «Ingen lønn denne måneden.»; null when the month
    # has a wage or spending chip (Story 6.3, #276).
    summary: str | None
    # «Denne måneden»'s chips, from the `hub_month` rows in order (Story 3.1).
    chips: list[HubChipView]
    # «Hva gikk pengene til?», from the `hub_summary` rows in order (Story 3.3); hidden
    # when empty.
    month_summary: list[MonthSummaryRow]
    # The CTA, «Fortsett til februar», or «Se hvordan det gikk» in month 60; null once
    # the life is completed.
    continue_label: str | None
    # Shown instead of the CTA once the life is completed (until Story 4.4); else null.
    completed: str | None


class ViewBase(BaseModel):
    """The kernel's fields of `PlayerView`; `build_kernel()` adds one field per part."""

    status: ViewStatus
    # The current row's id; null only with no row.
    playthrough_id: uuid.UUID | None
    state_version: int
    plan_version: int
    pending: Pending
    # Shown on its own (settings, the hub marker), never inside a sentence (AD-13).
    nickname: str
    # Null with no row.
    calendar: Calendar | None
    # The open month's results, in engine order; empty with no row.
    results: list[ResultView]
    # Null with no row and for an ended life.
    hub: HubView | None
    # In month 60, the action types whose effect starts next month and so has none
    # (FR-49), sorted; empty in every other month.
    no_effect_actions: list[str]
    # December's year end is due (FR-15, Story 4.1): an active life in a December month
    # with nothing pending. The frontend's gate reads it; it never infers it from the month.
    year_end: bool
    # When the last action was applied (the row's `last_played_at`); null with no row. The
    # client measures a break as `server_time − last_action_at` (Story 4.3).
    last_action_at: datetime | None
    # What continuing asks first (Story 7.5, FR-49), from `CONTINUE_WARNING_PRECEDENCE`:
    # `none` with no life, an inactive one or during the setup.
    continue_warning: ContinueWarning
    # The confirm sheet's title for it («Krise i desember hvis du fortsetter nå»); null
    # for `none`.
    continue_warning_text: str | None


# The single-winner `pending` (AD-21): the first true row wins, else `none`. Each row
# reads the core, the facts and the state (None with no playthrough). The start order is
# goal, look, gift (FR-9a): `setup_avatar` holds until a look is stored, and `setup_gift`
# needs one. A playthrough from before Story 2.4 that is past the gift has no look and
# never goes back to the look step; it shows the default look. `event` (Story 2.5) holds
# past the gift while the month's stored event waits for its choice (`selection.py`).
PendingRow = Callable[[GameCore, Mapping[str, object], BaseModel | None], bool]
PENDING_PRECEDENCE: tuple[tuple[Pending, PendingRow], ...] = (
    (
        "setup_avatar",
        lambda core, facts, state: (
            core.status == "active"
            and facts["life_goal"] is not None
            and not facts["avatar_done"]
            and not facts["gift_done"]
        ),
    ),
    (
        "setup_gift",
        lambda core, facts, state: (
            core.status == "active"
            and facts["life_goal"] is not None
            and bool(facts["avatar_done"])
            and not facts["gift_done"]
        ),
    ),
    # Story 7.7: the open month's crisis while it waits for its steps (fact `crisis_open`,
    # from `credit`). A crisis month stores no event, so the two never hold together.
    (
        "crisis_step",
        lambda core, facts, state: (
            core.status == "active" and bool(facts["gift_done"]) and bool(facts.get("crisis_open"))
        ),
    ),
    (
        "event",
        lambda core, facts, state: (
            core.status == "active"
            and bool(facts["gift_done"])
            and state is not None
            and open_event(state) is not None
        ),
    ),
)


def pending_for(
    core: GameCore | None, facts: Mapping[str, object], state: BaseModel | None = None
) -> Pending:
    if core is None:
        return "none"
    for value, holds in PENDING_PRECEDENCE:
        if holds(core, facts, state):
            return value
    return "none"


# The single-winner `continue_warning` (AD-21, Story 7.5): the first true row wins, else
# `none`. Each row reads the open month and the crisis check on the after-the-plan copy.
ContinueWarningRow = Callable[[int, CrisisCheck], bool]
CONTINUE_WARNING_PRECEDENCE: tuple[tuple[ContinueWarning, ContinueWarningRow], ...] = (
    ("month_60", lambda month, check: month == LAST_MONTH and bool(check.loss)),
    ("month_59", lambda month, check: month == LAST_MONTH - 1 and bool(check.true)),
    ("trigger", lambda month, check: bool(check.true) and check.month == month + 1),
)


def continue_warning_for(month: int, check: CrisisCheck | None) -> ContinueWarning:
    """The first row of `CONTINUE_WARNING_PRECEDENCE` that holds, else `none`; `none` with
    no check (no active life past the setup)."""
    if check is None:
        return "none"
    for value, holds in CONTINUE_WARNING_PRECEDENCE:
        if holds(month, check):
            return value
    return "none"


def continue_warning_text(
    library: LibraryVersion,
    warning: ContinueWarning,
    check: CrisisCheck | None,
    open_month: int,
    start_year: int,
) -> str | None:
    """`warning`'s `crisis` text with the month a crisis would start, by AD-13's one month
    formatter (lower case, with the year in another calendar year); None for `none`."""
    if warning == "none" or check is None:
        return None
    month = ""
    if check.month is not None:
        month = format_month(check.month, open_month=open_month, start_year=start_year)
    return render(library.text(CRISIS_TEXTS, f"warning.{warning}").text, {"month": month})


def is_year_end(core: GameCore | None, pending: str) -> bool:
    """Whether the year end is due: December of a game year (12, 24, 36, 48 or 60), the
    life active and nothing pending, so after December's event or crisis (FR-15)."""
    return (
        core is not None
        and core.status == "active"
        and pending == "none"
        and core.current_month % MONTHS_PER_YEAR == 0
    )


# --- the teaser (FR-15) -----------------------------------------------------------------


def _unlock_teaser(
    library: LibraryVersion,
    config: ConfigVersion,
    month: int,
    goal: LifeGoal | None,
    state: BaseModel | None,
    facts: Mapping[str, object],
    effects: EffectTable,
) -> TeaserView | None:
    row = next_unlock(config, month, goal)
    if row is None:
        return None
    price = config.figures.unlock_price(row)
    return TeaserView(
        kind="unlock",
        option=row.option,
        name=render(library.text(TEASER_TEXTS, f"name.{row.option}").text, {}),
        age=row.age,
        age_text=TEASER_AGE.format(age=row.age),
        sentence=render(library.text(TEASER_TEXTS, f"sentence.{row.option}").text, {}),
        price=price,
        price_text=format_kroner(price) if price is not None else None,
    )


def _boomerang_teaser(
    library: LibraryVersion,
    config: ConfigVersion,
    month: int,
    goal: LifeGoal | None,
    state: BaseModel | None,
    facts: Mapping[str, object],
    effects: EffectTable,
) -> TeaserView | None:
    """A generic hint while a scheduled follow-up waits (Story 5.5): no name, age or
    price, so nothing that hasn't arrived is shown. A follow-up whose opener's flag is
    cleared (it will be dropped `flag_cleared`, FR-46c) gives none (#378). It reads the
    flags as they are in the open month, a simplification: the drop is decided at the due
    month, so a flag set again before then brings the follow-up back with no hint now."""
    if state is None:
        return None
    if all(has_flag_cleared(state, library, effects, facts, item) for item in waiting(state)):
        return None
    return TeaserView(
        kind="boomerang",
        option=None,
        name=None,
        age=None,
        age_text=None,
        sentence=render(library.text(TEASER_TEXTS, "boomerang").text, {}),
        price=None,
        price_text=None,
    )


def _ending_teaser(
    library: LibraryVersion,
    config: ConfigVersion,
    month: int,
    goal: LifeGoal | None,
    state: BaseModel | None,
    facts: Mapping[str, object],
    effects: EffectTable,
) -> TeaserView | None:
    if month < ENDING_TEASER_FROM:
        return None
    return TeaserView(
        kind="ending",
        option=None,
        name=None,
        age=None,
        age_text=None,
        sentence=render(library.text(TEASER_TEXTS, "ending").text, {}),
        price=None,
        price_text=None,
    )


# The single-winner teaser (AD-21): the first row that gives a teaser wins, else none.
# Each row reads the pinned library and config, the open month, the life goal, the
# state (None with no playthrough; the boomerang hint reads the follow-up schedule), and
# the facts and effect handlers (the boomerang hint's flag check).
TeaserRow = Callable[
    [
        LibraryVersion,
        ConfigVersion,
        int,
        LifeGoal | None,
        BaseModel | None,
        Mapping[str, object],
        EffectTable,
    ],
    TeaserView | None,
]
TEASER_PRECEDENCE: tuple[tuple[TeaserKind, TeaserRow], ...] = (
    ("unlock", _unlock_teaser),
    ("boomerang", _boomerang_teaser),
    ("ending", _ending_teaser),
)


def teaser_for(
    library: LibraryVersion,
    config: ConfigVersion,
    month: int,
    goal: LifeGoal | None,
    state: BaseModel | None = None,
    *,
    facts: Mapping[str, object] | None = None,
    effects: EffectTable = NO_EFFECTS,
) -> TeaserView | None:
    """The teaser for open month `month` (FR-15): the first row of `TEASER_PRECEDENCE`
    that gives one, or None. `facts` (the default facts when None) and `effects` give the
    flags the boomerang hint checks."""
    shown = facts if facts is not None else default_facts()
    for _, row in TEASER_PRECEDENCE:
        teaser = row(library, config, month, goal, state, shown, effects)
        if teaser is not None:
            return teaser
    return None


def calendar_for(month: int, config: ConfigVersion) -> Calendar:
    """The calendar of game month `month` (1-60), from config `start_year`."""
    year_index, month_index = divmod(month - 1, 12)
    year = config.figures.start_year.value + year_index
    age = START_AGE + year_index
    month_name = MONTH_NAMES[month_index]
    meta = f"{format_age(age)} · {year}"
    return Calendar(
        month=month,
        calendar_month=month_index + 1,
        year=year,
        age=age,
        month_name=month_name,
        meta=meta,
        heading=f"{month_name} · {meta}",
        month_labels=list(MONTH_LABELS),
        next_month_name=MONTH_NAMES[month % 12] if month < LAST_MONTH else None,
    )


def hub_for(
    core: GameCore,
    calendar: Calendar,
    library: LibraryVersion,
    nickname: str,
    chips: list[HubChipView] | None = None,
    month_summary: list[MonthSummaryRow] | None = None,
) -> HubView | None:
    """The hub's texts for an active or a completed life; None for an ended one.
    «Denne måneden»'s chips say what the month did (wage, spending, interest), so a month
    with a wage or spending chip has no sentence beside them (#276, Story 6.3). Month 1
    says the pengegave was the first choice (its only one: month 1 never draws an event),
    and while month 60 is open, it says instead that continuing ends this life (FR-49).
    Any other month with only an interest chip, or none, says «Ingen lønn denne
    måneden.» (`summary_none`)."""
    if core.status not in ("active", "completed"):
        return None
    completed = core.status == "completed"
    label = None
    if not completed:
        nxt = calendar.next_month_name
        label = CONTINUE_LABEL.format(month=nxt.lower()) if nxt else LAST_CONTINUE_LABEL
    alt = render(library.text(HUB_TEXTS, "scene_alt").text, {"nickname": nickname})
    paid = any(chip.kind in ("wage", "spending") for chip in chips or [])
    summary_key: str | None = None if paid else "summary_none"
    if core.current_month == 1:
        summary_key = "summary_first"
    if not completed and core.current_month == LAST_MONTH:
        summary_key = "summary_last"
    summary = render(library.text(HUB_TEXTS, summary_key).text, {}) if summary_key else None
    return HubView(
        heading=HUB_HEADING.format(month=calendar.month_name.lower()),
        scene=SceneView(alt=alt, marker=nickname),
        summary=summary,
        continue_label=label,
        completed=render(library.text(HUB_TEXTS, "completed").text, {}) if completed else None,
        chips=chips or [],
        month_summary=month_summary or [],
    )


def _result_text(library: LibraryVersion, key: str, params: Mapping[str, str]) -> str:
    return render(library.text(RESULT_TEXTS, key).text, params)


def _balance_line(library: LibraryVersion, key: str, before: int, after: int) -> OutcomeView | None:
    if before == after:
        return None
    text = _result_text(
        library, key, {"before": format_kroner(before), "after": format_kroner(after)}
    )
    return OutcomeView(direction="up" if after > before else "down", text=text)


def line_params(
    entry: ResultEntry, line: ResultLine, library: LibraryVersion, effects: EffectTable
) -> EffectParams | None:
    """The params of the option effect a line came from, typed: for its own text, and for
    the flag it changed (the room, Story 8.1)."""
    if line.effect is None:
        return None
    option = library.event(entry.event_id).options[entry.option]
    refs = getattr(option, "effects", [])
    if not 0 <= line.effect < len(refs):
        return None
    ref = refs[line.effect]
    if isinstance(ref.params, EffectParams):
        return ref.params
    handler = effects.handlers.get(ref.kind)
    return handler.param_model.model_validate(ref.params) if handler is not None else None


def _line_outcome(
    entry: ResultEntry, line: ResultLine, library: LibraryVersion, effects: EffectTable
) -> OutcomeView | None:
    if line.kind == MONTHLY_COST_LINE:
        text = _result_text(library, "outcome.fixed_costs", {"amount": format_kroner(line.amount)})
        return OutcomeView(direction="down", text=text)
    params = line_params(entry, line, library, effects)
    own = params.result_text() if params is not None else None
    return OutcomeView(direction="same", text=own) if own else None


def render_result(
    entry: ResultEntry,
    library: LibraryVersion,
    effects: EffectTable = NO_EFFECTS,
    choice: ChoiceRecord | None = None,
) -> ResultView:
    """One result entry with its texts from the pinned library: the option's heading
    and marker, a chip per money line, a wellbeing chip per non-zero part of the
    choice's effect (`choice`, the entry's record), then the outcome list in engine
    order."""
    option = library.event(entry.event_id).options[entry.option]
    chips: list[ChipView] = []
    for line in entry.lines:
        if line.kind in CHIP_KINDS:
            amount = format_kroner(line.amount)
            text = _result_text(library, f"chip.{line.kind}", {"amount": amount})
            chips.append(ChipView(kind=line.kind, amount=line.amount, text=text))
    if choice is not None:
        for kind, points in zip(WELLBEING_CHIP_KINDS, (choice.stress, choice.social), strict=True):
            if points:
                text = _result_text(library, f"chip.{kind}", {"points": format_points(points)})
                chips.append(ChipView(kind=kind, amount=points, text=text))
    lines = [
        _balance_line(library, "outcome.savings", entry.savings_before, entry.savings_after),
        _balance_line(library, "outcome.current", entry.current_before, entry.current_after),
        *(
            _line_outcome(entry, line, library, effects)
            for line in entry.lines
            if line.kind not in CHIP_KINDS
        ),
    ]
    outcomes = [line for line in lines if line is not None]
    return ResultView(
        id=entry.id,
        heading=option.result,
        scene=SceneView(
            alt=_result_text(library, "scene_alt", {"marker": option.marker}),
            marker=option.marker,
        ),
        chips=chips,
        outcomes=outcomes,
    )


def view(
    state: BaseModel | None,
    content: ContentSet,
    kernel: "Kernel",
    *,
    nickname: str,
    start_versions: tuple[str, str] | None,
    last_action_at: datetime | None = None,
    seen_disclosure_ids: frozenset[str] = frozenset(),
) -> BaseModel:
    """The `PlayerView` for `state` (or for no playthrough).

    `start_versions` is the (library, config) a start would pin now, from the shell's
    one `start_versions` function; the start parts use it while no life is active.
    `last_action_at` is the row's `last_played_at` (Story 4.3), passed through as is, and
    `seen_disclosure_ids` the account's seen disclosures (Story 9.3), as the shell read them.
    """
    core = section(state, GameCore) if state is not None else None
    facts = merged_facts(state, kernel) if state is not None else default_facts()
    library = config = None
    if core is not None:
        library = content.libraries.get(core.library_version)
        config = content.configs.get(core.config_version)
        if library is None:
            raise ContentIdMissing("library", core.library_version, core.library_version)
        if config is None:
            raise ContentIdMissing("config", core.config_version, core.library_version)
    start_content = start_config = None
    if start_versions is not None and (core is None or core.status != "active"):
        start_content = content.libraries[start_versions[0]]
        start_config = content.configs[start_versions[1]]
    pending = pending_for(core, facts, state)
    after_plan = None
    upcoming: tuple[Upcoming, ...] = ()
    if state is not None and core is not None:
        # `kernel` imports this module, and `pipeline` imports `kernel` (Story 6.2).
        from app.shared.engine.pipeline import apply_plan, apply_plan_to_bsu, upcoming_costs

        if core.status == "active" and facts["gift_done"]:
            after_plan = apply_plan(state, content, kernel)
        upcoming = upcoming_costs(state, content, kernel)
    check = None
    if state is not None and after_plan is not None and core is not None and config is not None:
        # Rule 8 on the after-the-plan copy, with its own facts (Story 7.5, FR-49). In
        # December the month-end record follows the BSU deduction, so the check does too.
        checked = after_plan
        if core.current_month % 12 == 0:
            checked = apply_plan_to_bsu(state, content, kernel)
        plan_facts = merged_facts(checked, kernel)
        check = crisis_check(checked, plan_facts, config, core.current_month)
    vctx = ViewContext(
        state=state,
        content=library,
        config=config,
        facts=facts,
        nickname=nickname,
        start_content=start_content,
        start_config=start_config,
        pending=pending,
        effects=kernel.effects,
        last_action_at=last_action_at,
        after_plan=after_plan,
        seen_disclosure_ids=seen_disclosure_ids,
        crisis_check=check,
        upcoming_costs=upcoming,
        crisis_options=tuple(provider.provide for provider in kernel.crisis_option_providers),
    )
    # Every view-row slot's rows, built before the parts, which read theirs in `vctx.rows`
    # (the year end's «Hva endret seg i år», Story 4.1).
    rows: dict[str, list[BaseModel]] = {}
    if core is not None and library is not None and config is not None and state is not None:
        rows = kernel.build_rows(vctx)
        vctx = replace(vctx, rows=MappingProxyType(rows))
    parts = {part.name: part.build(vctx) for part in kernel.view_parts}
    calendar = None
    hub = None
    no_effect: list[str] = []
    results: list[ResultView] = []
    warning: ContinueWarning = "none"
    warning_text = None
    if core is not None and library is not None and config is not None and state is not None:
        warning = continue_warning_for(core.current_month, check)
        warning_text = continue_warning_text(
            library, warning, check, core.current_month, config.figures.start_year.value
        )
        calendar = calendar_for(core.current_month, config)
        # The kernel checked each row's model at build (AD-21).
        chips = cast(list[HubChipView], rows[HUB_MONTH])
        month_summary = cast(list[MonthSummaryRow], rows[HUB_SUMMARY])
        hub = hub_for(core, calendar, library, nickname, chips, month_summary)
        records = {record.seq: record for record in section(state, ChoicesSection).records}
        results = [
            render_result(entry, library, kernel.effects, records.get(entry.choice))
            for entry in section(state, ResultsSection).entries
        ]
        if core.status == "active" and core.current_month == LAST_MONTH:
            no_effect = list(kernel.last_month_no_effect_actions)
    return kernel.player_view_type.model_validate(
        {
            "status": core.status if core is not None else "none",
            "playthrough_id": core.playthrough_id if core is not None else None,
            "state_version": core.state_version if core is not None else 0,
            "plan_version": core.plan_version if core is not None else 0,
            "pending": pending,
            "nickname": nickname,
            "calendar": calendar,
            "results": results,
            "hub": hub,
            "no_effect_actions": no_effect,
            "year_end": is_year_end(core, pending),
            "last_action_at": last_action_at,
            "continue_warning": warning,
            "continue_warning_text": warning_text,
            **parts,
        }
    )
