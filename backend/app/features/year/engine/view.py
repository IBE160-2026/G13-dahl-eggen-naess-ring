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
"""

from typing import Literal, cast

from pydantic import BaseModel

from app.shared.engine.content_model import LibraryVersion
from app.shared.engine.context import ViewContext
from app.shared.engine.format import format_kroner, render
from app.shared.engine.ledger import flow_total, year_totals
from app.shared.engine.state import GameCore, section
from app.shared.engine.view import (
    YEAR_END_CHANGED,
    YEAR_END_MONEY,
    ChangedRow,
    Direction,
    SceneView,
    TeaserView,
    YearMoneyRow,
    calendar_for,
    is_year_end,
    teaser_for,
)
from app.shared.engine.wellbeing import Band, band, year_average

YEAR_END_TEXTS = "year_end"
WELLBEING_ROW_ID = "year.wellbeing"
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


class YearPart(BaseModel):
    # Non-null exactly when the view's `year_end` is true.
    end: YearEnd | None


def _text(library: LibraryVersion, key: str, params: dict[str, str] | None = None) -> str:
    return render(library.text(YEAR_END_TEXTS, key).text, params or {})


def _chip(library: LibraryVersion, kind: YearChipKind, amount: int) -> YearChip:
    text = _text(library, f"chip.{kind}", {"amount": format_kroner(amount)})
    return YearChip(kind=kind, amount=amount, text=text)


def build_year(vctx: ViewContext) -> YearPart | None:
    """Null with no row; `end` is null unless the year end is due."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    core = section(state, GameCore)
    if not is_year_end(core, vctx.pending):
        return YearPart(end=None)
    month = core.current_month
    calendar = calendar_for(month, config)
    totals = year_totals(state, month)
    earned = totals.get("interest", {}).get("earned", 0)
    chips = [
        _chip(library, "in", flow_total(totals, "in")),
        _chip(library, "out", -flow_total(totals, "out")),
    ]
    if earned > 0:
        chips.append(_chip(library, "interest", earned))
    goal = vctx.facts.get("life_goal")
    return YearPart(
        end=YearEnd(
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
            teaser=teaser_for(library, config, month, goal),  # type: ignore[arg-type]
        )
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
