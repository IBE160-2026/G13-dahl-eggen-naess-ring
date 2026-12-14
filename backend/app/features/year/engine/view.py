"""The `year` slice's view part (AD-13, Story 4.1): the year end, surface 23. Pure.

`year.end` is non-null exactly when the kernel's `year_end` is true: December of a game
year, the life active and nothing pending. It carries the heading («2026 er over»), the
glad mirror's text alternative and marker, the year's money as chips (in, out, and the
interest earned when there is any), the money rows under them, the rows of «Hva endret
seg i år» and the teaser.

The money is the ledger's `year_totals`: the year's closed months plus December's
running totals, summed in the ledger and nowhere else (AD-9). The rows come from the
kernel's `year_end.changed` row slot and the money rows from its `year_end.money` slot
(the expected BSU deduction, Story 3.2; Story 6.5's tax line), so later slices add
theirs without `year` importing them (AD-21); `year` itself adds the year's average
wellbeing against the trivselsmål, banded by the engine's one band function. The teaser
is the kernel's single-winner `teaser_for`. Tax and the notes for dropped activities
come with Stories 6.5 and 6.2. Every text is from the library's `year_end` and `teaser`
texts and every amount from `format_kroner`; `year` imports only `app.shared`.

`/aaret` (surface 19, Story 4.2) reads the rest of the part, built for every life with a
month open: `months`, the twelve months of the open month's calendar year from the
ledger's `year_months` (a closed month, the open month with its running totals, an
`unknown` month closed before the totals were kept, or null for a later month); `so_far`,
the ledger's `year_totals` with the month it counts from when an earlier month is
`unknown`; `life`, the months played at each age 15-19, counting the open month; and
`unlocks`, the FR-18 table's rows for the player's goal (`unlock_rows`), each `open` once
the month it opens has come (`opens_at`, Story 5.3: the earlier of its month and its
first offer month, as the teaser reads it); a row past its last month (`has_closed`, Story
5.4: the experience after 56) leaves the list. A month's figures are in, out, tax, interest
earned and interest charged, each raw and as a signed text (`signed`: from
`format_signed_kroner`, but «0 kr» with no «+» at 0, D3 in the Epic 4 retro); the year
end's chips name their amount the same way.
Out (the chart's «Ut» and the year end's «kr ut») is the flow classes `out` and `tax`,
since in is the gross wage; `tax` is also given on its own.
After month 60 the life is completed and month 60 is closed, so everything is game year 5.

The recap (surface 24, Story 4.3): `recap` is non-null for an active life whose `pending`
isn't a setup step, the same rule by which the client raises it (a setup step would reveal
the pengegave; a completed life gets its ending, Story 4.4). The client decides when it
shows (after a login, a reset or a break of `recap_threshold`); the view only carries it.
It holds the heading («Hei igjen, <nickname>»), the lead, the selfie mirror with the
nickname as marker, the facts from the kernel's `recap.facts` row slot (`year` adds where
the player is, the calendar's heading, and the current account; Stories 5.2 and 6.1 add
the new messages and the plan), the same teaser as the year end, what the player has
(current + savings) when the teaser has a price, and the button's label («Fortsett i
<month>»). The texts are the library's `recap` texts; nothing here runs the month.

The ending (surface 25, Story 4.4): `ending` is non-null exactly when the life is
`completed`. It is the stored ending (`engine/ending.py`), or for a life completed before
Story 4.4 the same function on read. It carries the heading and lead of its kind (a loss's
lead by whether ending wellbeing reached the trivselsmål), the mirror (glad for a real win
and a goal not reached, the selfie for a hollow win and a loss) with «20 år» as marker, the
facts card and the note naming the triggers behind a loss (#378 point 2) and a trigger first
true at the end of month 60. The facts are
the goal's measure against its target (goal 1 «Spart», goal 2 «Lavest fra januar <year>»,
goal 3 «Tilgjengelig» with whether the experience was bought; the labels are `money`'s
life-goal texts), ending wellbeing against the trivselsmål with a past-tense status by the
engine's one band function, and the debt. The texts are the library's `ending` texts.
Story 4.5 adds the choices that mattered most (`engine/choices.py`): up to three entries
ranked by their kroner effect, a hollow win's wellbeing entry in third place, each with
its «if you had chosen differently» line and tip, under the heading `choices_heading`.
"""

from collections.abc import Mapping
from typing import Literal, cast

from pydantic import BaseModel

from app.features.year.engine.choices import EndingChoice, ending_choices
from app.features.year.engine.ending import EndingKind, EndingRecord, ending_of, goal_result_of
from app.shared.engine import goals
from app.shared.engine.content_model import (
    ConfigVersion,
    LibraryVersion,
    LifeGoal,
    UnlockOption,
)
from app.shared.engine.context import ViewContext
from app.shared.engine.format import (
    MONTH_LABELS,
    MONTH_NAMES,
    format_age,
    format_kroner,
    format_month,
    format_signed_kroner,
    render,
)
from app.shared.engine.goals import GoalResult
from app.shared.engine.ledger import LedgerSection, flow_total, year_months, year_totals
from app.shared.engine.state import LAST_MONTH, GameCore, section
from app.shared.engine.unlocks import has_closed, opens_at, unlock_rows
from app.shared.engine.view import (
    MONTHS_PER_YEAR,
    RECAP_FACTS,
    START_AGE,
    TEASER_AGE,
    TEASER_TEXTS,
    YEAR_END_CHANGED,
    YEAR_END_MONEY,
    ChangedRow,
    Direction,
    FactRow,
    SceneView,
    TeaserView,
    YearMoneyRow,
    calendar_for,
    is_year_end,
    teaser_for,
)
from app.shared.engine.wellbeing import Band, band, year_average

YEAR_END_TEXTS = "year_end"
RECAP_TEXTS = "recap"
WELLBEING_ROW_ID = "year.wellbeing"
WHERE_ROW_ID = "year.where"
CURRENT_ROW_ID = "year.current"
# The pending steps that hold back the recap: they would reveal the pengegave (FR-16).
SETUP_STEPS = frozenset({"setup_avatar", "setup_gift"})
# The row's icon follows the band, so the colour is never the only signal.
BAND_DIRECTIONS: dict[Band, Direction] = {"good": "up", "warn": "same", "bad": "down"}

YearChipKind = Literal["in", "out", "interest"]


class YearChip(BaseModel):
    """One of the year's money chips: in, out, or the interest earned."""

    kind: YearChipKind
    # Raw signed kroner (out is negative), for comparisons only; the UI shows `text`.
    amount: int
    text: str


class YearEnd(BaseModel):
    """Surface 23: the year that is ending, as the engine worked it out."""

    # The calendar year, 2026 in month 12.
    year: int
    # «2026 er over», the h1 and the page title.
    heading: str
    scene: SceneView
    # In, out, then the interest earned when it is above 0.
    chips: list[YearChip]
    # The lines under the chips, the slices' `year_end.money` rows in slot order.
    money_rows: list[YearMoneyRow]
    # «Hva endret seg i år», the slices' rows in slot order.
    changed: list[ChangedRow]
    # What comes next; null when no teaser row gives one.
    teaser: TeaserView | None


class YearFigure(BaseModel):
    """One of a month's figures (Story 4.2), as `YearChip` without the kind."""

    # Raw signed kroner (out, tax and interest charged are negative), for bar lengths
    # only; the UI shows `text`.
    amount: int
    # «+1 500 kr», «−493 kr».
    text: str


class YearFigures(BaseModel):
    """A month's money, or the year's so far: the flow classes' sums (AD-9). `money_out`
    is `out` and `tax` together (`money_out()`); `tax` is the part that is tax."""

    money_in: YearFigure
    money_out: YearFigure
    tax: YearFigure
    interest_earned: YearFigure
    interest_charged: YearFigure


class YearMonth(BaseModel):
    """One month of the year with a figure or none: closed, open or unknown."""

    # The game month, 1-60.
    month: int
    # «Mars», and the timeline's label «mar».
    name: str
    label: str
    # The open month, from the running totals.
    open: bool
    # Closed before the month totals were kept: no figures («Ingen tall»).
    unknown: bool
    # Null exactly when `unknown`.
    figures: YearFigures | None


class YearSoFar(BaseModel):
    """The year so far, summed by the ledger's `year_totals`."""

    figures: YearFigures
    # The first month it counts, «mars», when an earlier month of the year is `unknown`;
    # else null.
    from_month_name: str | None


class LifeYear(BaseModel):
    """One age of the life bar: the months played at it, counting the open month."""

    age: int
    # «15 år».
    label: str
    # 0-12.
    months: int
    # «12 av 12 måneder», the bar's text for a screen reader.
    months_text: str
    # The age of the open month.
    current: bool


class YearUnlock(BaseModel):
    """One row of the FR-18 table for the player's goal (Story 4.2)."""

    option: UnlockOption
    # «Mopedlappen», the teaser's name.
    name: str
    age: int
    # «fra 16 år».
    age_text: str
    # Raw kroner and «12 000 kr» when the row has a price, else null.
    price: int | None
    price_text: str | None
    # The month it opens has come (`opens_at(row)` ≤ the open month, Story 5.3).
    open: bool


class RecapHave(BaseModel):
    """What the player has against the teaser's price: current + savings."""

    # Raw kroner, for comparisons only; the UI shows `text`.
    amount: int
    # «9 250 kr».
    text: str


class RecapView(BaseModel):
    """Surface 24, the recap (Story 4.3): the game as the player left it."""

    # «Hei igjen, Mak», the h1 and the page title.
    heading: str
    # «Alt er som da du gikk.»
    lead: str
    # The selfie mirror; its marker is the nickname.
    scene: SceneView
    # The facts card, the slices' `recap.facts` rows in slot order.
    facts: list[FactRow]
    # What comes next, as on the year end; null when no teaser row gives one.
    teaser: TeaserView | None
    # Current + savings when the teaser has a price, else null.
    have: RecapHave | None
    # «Fortsett i november».
    continue_label: str


EndingFactId = Literal["goal", "wellbeing", "debt"]
SceneArt = Literal["glad", "selfie"]


class EndingFact(BaseModel):
    """One row of the ending's facts card (Story 4.4)."""

    id: EndingFactId
    # «Spart», «Trivsel i snitt», «Gjeld».
    label: str
    # The small line under the label: «Livsmålet var 100 000 kr», «Trivselsmålet var 50»;
    # null for the debt.
    sub: str | None
    # «100 000 kr», «62 · Det gikk bra».
    text: str
    # The wellbeing row's band (the pill's mark); null for the others.
    band: Band | None


class EndingView(BaseModel):
    """Surface 25, the ending at 20 (Story 4.4)."""

    kind: EndingKind
    # «Du klarte målet», the h1 and the page title.
    heading: str
    # The one sentence under the heading.
    lead: str
    # The mirror's text alternative and its marker, «20 år».
    scene: SceneView
    # The mirror: glad for a real win and a goal not reached, the selfie otherwise.
    scene_art: SceneArt
    # The goal's measure (with a goal), ending wellbeing (once a month from 19 is stored)
    # and the debt, in that order.
    facts: list[EndingFact]
    # On a loss, names the rule 8 triggers behind it (#378 point 2); then names a trigger
    # first true at the end of month 60; else null.
    note: str | None
    # «Valgene som betydde mest», the heading over `choices` (Story 4.5).
    choices_heading: str
    # Up to three choices that mattered most, in order (FR-42); empty with none.
    choices: list[EndingChoice]


class YearPart(BaseModel):
    # Non-null exactly when the view's `year_end` is true.
    end: YearEnd | None
    # Non-null for an active life whose `pending` isn't a setup step (Story 4.3).
    recap: RecapView | None
    # Non-null exactly when the life is `completed` (Story 4.4).
    ending: EndingView | None
    # `/aaret` (Story 4.2): the twelve months of the open month's calendar year, January
    # first; null for a later month.
    months: list[YearMonth | None]
    so_far: YearSoFar
    # Ages 15-19, in order.
    life: list[LifeYear]
    # The FR-18 rows for the player's goal, in table order.
    unlocks: list[YearUnlock]


def _text(library: LibraryVersion, key: str, params: dict[str, str] | None = None) -> str:
    return render(library.text(YEAR_END_TEXTS, key).text, params or {})


def signed(amount: int) -> str:
    """A flow with its sign, and «0 kr» at 0: nothing came in or went out, so no «+0 kr»
    (D3 in the Epic 4 retro, #291)."""
    return format_signed_kroner(amount) if amount else format_kroner(amount)


def _chip(library: LibraryVersion, kind: YearChipKind, amount: int) -> YearChip:
    text = _text(library, f"chip.{kind}", {"amount": signed(amount)})
    return YearChip(kind=kind, amount=amount, text=text)


# The life bar's text for a screen reader (draft copy, #291); its age is `format_age`.
LIFE_MONTHS = "{months} av 12 måneder"
LIFE_AGES = 5


def _figure(amount: int) -> YearFigure:
    return YearFigure(amount=amount, text=signed(amount))


def money_out(totals: dict[str, dict[str, int]]) -> int:
    """What went out: the flow classes `out` and `tax`, as kroner (0 or more). «Inn» is the
    gross wage, so the tax on it is money out too, as the month summary's «Skatt» is (AD-9:
    no surface counts in and out its own way; review after merge, 2026-12-10)."""
    return flow_total(totals, "out") + flow_total(totals, "tax")


def _figures(totals: dict[str, dict[str, int]]) -> YearFigures:
    interest = totals.get("interest", {})
    return YearFigures(
        money_in=_figure(flow_total(totals, "in")),
        money_out=_figure(-money_out(totals)),
        tax=_figure(-flow_total(totals, "tax")),
        interest_earned=_figure(interest.get("earned", 0)),
        interest_charged=_figure(-interest.get("charged", 0)),
    )


def _month_view(state: BaseModel, month: int) -> list[YearMonth | None]:
    shown: list[YearMonth | None] = []
    for index, row in enumerate(year_months(state, month)):
        if row.kind == "later":
            shown.append(None)
            continue
        shown.append(
            YearMonth(
                month=row.month,
                name=MONTH_NAMES[index],
                label=MONTH_LABELS[index],
                open=row.kind == "open",
                unknown=row.kind == "unknown",
                figures=_figures(row.totals) if row.totals is not None else None,
            )
        )
    return shown


def _so_far(state: BaseModel, month: int, months: list[YearMonth | None]) -> YearSoFar:
    known = [entry for entry in months if entry is not None and not entry.unknown]
    gap = any(entry is not None and entry.unknown for entry in months)
    first = known[0].name.lower() if gap and known else None
    return YearSoFar(figures=_figures(year_totals(state, month)), from_month_name=first)


def _life(month: int) -> list[LifeYear]:
    current = (month - 1) // MONTHS_PER_YEAR
    life = []
    for index in range(LIFE_AGES):
        played = min(max(month - index * MONTHS_PER_YEAR, 0), MONTHS_PER_YEAR)
        age = START_AGE + index
        life.append(
            LifeYear(
                age=age,
                label=format_age(age),
                months=played,
                months_text=LIFE_MONTHS.format(months=played),
                current=index == current,
            )
        )
    return life


def _unlocks(
    library: LibraryVersion,
    config: ConfigVersion,
    month: int,
    goal: LifeGoal | None,
    facts: Mapping[str, object],
) -> list[YearUnlock]:
    shown = []
    for row in unlock_rows(config, goal):
        # A row past its last month (the experience after 56, Story 5.4) leaves the list:
        # a yellow post-it means «not yet» (UX-DR31), and an open one would mislead.
        if has_closed(row, month):
            continue
        # So does an option the player holds (its `held_flag` is set, the moped licence
        # once taken, Story 8.2): the note would show it as still to come.
        item = library.options.get(row.option)
        if item is not None and item.held_flag is not None and facts.get(item.held_flag):
            continue
        price = config.figures.unlock_price(row)
        shown.append(
            YearUnlock(
                option=row.option,
                name=render(library.text(TEASER_TEXTS, f"name.{row.option}").text, {}),
                age=row.age,
                age_text=TEASER_AGE.format(age=row.age),
                price=price,
                price_text=format_kroner(price) if price is not None else None,
                open=opens_at(row) <= month,
            )
        )
    return shown


def build_year(vctx: ViewContext) -> YearPart | None:
    """Null with no row; `end` is null unless the year end is due. The rest is `/aaret`'s,
    for the open month, or month 60 once the life is completed."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    core = section(state, GameCore)
    month = min(max(core.current_month, 1), LAST_MONTH)
    goal = cast(LifeGoal | None, vctx.facts.get("life_goal"))
    months = _month_view(state, month)
    return YearPart(
        end=_year_end(vctx, state, library, config, core, goal),
        recap=_recap(vctx, state, library, config, core, goal),
        ending=_ending(vctx, state, library, config),
        months=months,
        so_far=_so_far(state, month, months),
        life=_life(month),
        unlocks=_unlocks(library, config, month, goal, vctx.facts),
    )


def _year_end(
    vctx: ViewContext,
    state: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
    core: GameCore,
    goal: LifeGoal | None,
) -> YearEnd | None:
    """The year end, or None unless it is due."""
    if not is_year_end(core, vctx.pending):
        return None
    month = core.current_month
    calendar = calendar_for(month, config)
    totals = year_totals(state, month)
    earned = totals.get("interest", {}).get("earned", 0)
    chips = [
        _chip(library, "in", flow_total(totals, "in")),
        _chip(library, "out", -money_out(totals)),
    ]
    if earned > 0:
        chips.append(_chip(library, "interest", earned))
    return YearEnd(
        year=calendar.year,
        heading=_text(library, "heading", {"year": str(calendar.year)}),
        scene=SceneView(
            alt=_text(library, "scene_alt", {"nickname": vctx.nickname}),
            marker=_text(library, "scene_marker"),
        ),
        chips=chips,
        # The kernel checked each row's model at build (AD-21).
        money_rows=cast(list[YearMoneyRow], vctx.rows.get(YEAR_END_MONEY, [])),
        changed=cast(list[ChangedRow], vctx.rows.get(YEAR_END_CHANGED, [])),
        teaser=teaser_for(
            library, config, month, goal, state, facts=vctx.facts, effects=vctx.effects
        ),
    )


def build_wellbeing_row(vctx: ViewContext) -> ChangedRow | None:
    """The year's average wellbeing against the trivselsmål (UX-DR35): this calendar
    year's closed months, so December isn't counted yet. None with no closed month."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    average = year_average(state, section(state, GameCore).current_month)
    if average is None:
        return None
    threshold = config.figures.wellbeing_threshold.value
    level = band(average, threshold, config.figures.wellbeing_band_offset.value)
    text = _text(library, "wellbeing", {"average": str(average), "threshold": str(threshold)})
    return ChangedRow(id=WELLBEING_ROW_ID, direction=BAND_DIRECTIONS[level], text=text, band=level)


def recap_due_rule(core: GameCore, pending: str) -> bool:
    """Whether the life can show a recap: active, and no setup step pending (FR-16)."""
    return core.status == "active" and pending not in SETUP_STEPS


def _recap_text(library: LibraryVersion, key: str, params: dict[str, str] | None = None) -> str:
    return render(library.text(RECAP_TEXTS, key).text, params or {})


def _recap(
    vctx: ViewContext,
    state: BaseModel,
    library: LibraryVersion,
    config: ConfigVersion,
    core: GameCore,
    goal: LifeGoal | None,
) -> RecapView | None:
    """The recap, or None for a life that can't show one. Reads the stored state only."""
    if not recap_due_rule(core, vctx.pending):
        return None
    month = core.current_month
    calendar = calendar_for(month, config)
    teaser = teaser_for(library, config, month, goal, state, facts=vctx.facts, effects=vctx.effects)
    have = None
    if teaser is not None and teaser.price is not None:
        book = section(state, LedgerSection)
        amount = book.current.amount + book.savings.amount
        have = RecapHave(amount=amount, text=format_kroner(amount))
    return RecapView(
        heading=_recap_text(library, "heading", {"nickname": vctx.nickname}),
        lead=_recap_text(library, "lead"),
        scene=SceneView(alt=_recap_text(library, "scene_alt"), marker=vctx.nickname),
        # The kernel checked each row's model at build (AD-21).
        facts=cast(list[FactRow], vctx.rows.get(RECAP_FACTS, [])),
        teaser=teaser,
        have=have,
        continue_label=_recap_text(library, "continue", {"month": calendar.month_name.lower()}),
    )


def build_where_row(vctx: ViewContext) -> FactRow | None:
    """«Du er her»: the calendar's heading, «November · 16 år · 2027», as «Året ›» reads."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    month = min(max(section(state, GameCore).current_month, 1), LAST_MONTH)
    calendar = calendar_for(month, config)
    label = _recap_text(library, "fact.where")
    return FactRow(id=WHERE_ROW_ID, label=label, text=calendar.heading)


def build_current_row(vctx: ViewContext) -> FactRow | None:
    """«Brukskonto»: the current account's balance."""
    state, library = vctx.state, vctx.content
    if state is None or library is None:
        return None
    amount = section(state, LedgerSection).current.amount
    label = _recap_text(library, "fact.current")
    return FactRow(id=CURRENT_ROW_ID, label=label, text=format_kroner(amount))


# --- the ending (surface 25, Story 4.4) -------------------------------------------------------

ENDING_TEXTS = "ending"
MONEY_TEXTS = "money"
# The age the life ends at, the mirror's marker («20 år»).
ENDING_AGE = START_AGE + LIFE_AGES
# The month after the last: month 49 is named with its year on the ending («januar 2030»).
AFTER_LAST_MONTH = LAST_MONTH + 1
# The mirror by ending: glad for a real win and a goal not reached (UX mockup `#slutt`).
SCENE_ARTS: dict[EndingKind, SceneArt] = {
    "real_win": "glad",
    "not_reached": "glad",
    "hollow_win": "selfie",
    "loss": "selfie",
}
SCENE_ALTS: dict[SceneArt, str] = {"glad": "scene_alt.glad", "selfie": "scene_alt.serious"}
# Rule 8's triggers with a note on the ending; the card's and the loans' come with Epic 7.
NOTED_TRIGGERS = ("below_zero",)


def _ending_text(library: LibraryVersion, key: str, params: dict[str, str] | None = None) -> str:
    return render(library.text(ENDING_TEXTS, key).text, params or {})


def _lead(library: LibraryVersion, record: EndingRecord) -> str:
    if record.kind != "loss":
        return _ending_text(library, f"lead.{record.kind}")
    good = record.wellbeing is not None and record.wellbeing >= record.threshold
    return _ending_text(library, "lead.loss_good" if good else "lead.loss_bad")


def _goal_fact(
    result: GoalResult | None, library: LibraryVersion, config: ConfigVersion
) -> EndingFact | None:
    """The goal's measure against its target, labelled as the bank's life-goal card."""
    if result is None:
        return None
    if result.goal == goals.SAVE_BIG:
        label = render(library.text(MONEY_TEXTS, "goal.saved").text, {})
    elif result.goal == goals.DEBT_FREE:
        month = format_month(
            goals.BUFFER_FROM_MONTH,
            open_month=AFTER_LAST_MONTH,
            start_year=config.figures.start_year.value,
        )
        label = render(library.text(MONEY_TEXTS, "goal.lowest").text, {"month": month})
    else:
        label = render(library.text(MONEY_TEXTS, "goal.available").text, {})
    if result.goal == goals.EXPERIENCE:
        sub = _ending_text(library, "fact.bought" if result.bought else "fact.not_bought")
    else:
        sub = _ending_text(library, "fact.target", {"amount": format_kroner(result.target)})
    return EndingFact(
        id="goal", label=label, sub=sub, text=format_kroner(result.measure), band=None
    )


def _wellbeing_fact(
    library: LibraryVersion, config: ConfigVersion, record: EndingRecord
) -> EndingFact | None:
    """Ending wellbeing against the trivselsmål with its past-tense status; None with no
    month from 19 stored."""
    if record.wellbeing is None:
        return None
    level = band(record.wellbeing, record.threshold, config.figures.wellbeing_band_offset.value)
    status = _ending_text(library, f"status.{level}")
    return EndingFact(
        id="wellbeing",
        label=_ending_text(library, "fact.wellbeing"),
        sub=_ending_text(library, "fact.threshold", {"threshold": str(record.threshold)}),
        text=f"{record.wellbeing} · {status}",
        band=level,
    )


def _ending(
    vctx: ViewContext, state: BaseModel, library: LibraryVersion, config: ConfigVersion
) -> EndingView | None:
    """The ending, or None unless the life is completed."""
    record = ending_of(state, vctx.facts, config)
    if record is None:
        return None
    art = SCENE_ARTS[record.kind]
    # Saved and debt from `state.goal_result` (rule 13's check after month 60).
    result = goal_result_of(state, vctx.facts, config)
    debt = EndingFact(
        id="debt",
        label=render(library.text(MONEY_TEXTS, "goal.debt").text, {}),
        sub=None,
        text=format_kroner(result.debt if result is not None else goals.debt(state)),
        band=None,
    )
    facts = [
        fact
        for fact in (
            _goal_fact(result, library, config),
            _wellbeing_fact(library, config, record),
            debt,
        )
        if fact is not None
    ]
    noted = next((t for t in record.new_at_60 if t in NOTED_TRIGGERS), None)
    # A loss names the triggers behind it first, in rule 8's order (FR-41, #378 point 2);
    # a trigger first true at the end of month 60 follows, as on any other ending.
    lines = [
        _ending_text(library, f"loss.{t}")
        for t in (record.loss_triggers if record.kind == "loss" else ())
    ]
    if noted is not None:
        lines.append(_ending_text(library, f"note.{noted}"))
    note = " ".join(lines) or None
    return EndingView(
        kind=record.kind,
        heading=_ending_text(library, f"heading.{record.kind}"),
        lead=_lead(library, record),
        scene=SceneView(alt=_ending_text(library, SCENE_ALTS[art]), marker=format_age(ENDING_AGE)),
        scene_art=art,
        facts=facts,
        note=note,
        choices_heading=_ending_text(library, "choices.heading"),
        choices=ending_choices(
            state,
            library,
            config,
            vctx.facts,
            vctx.effects,
            vctx.nickname,
            hollow=record.kind == "hollow_win",
        ),
    )
