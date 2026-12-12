"""«Aktiviteter i år» (FR-57, NFR-4, NFR-8, AD-13, AD-16, UX-DR23, worked example 25, Story
9.5). Pure.

The bank's second closed row lists what this game year's applied activities cost, by kind:
the fact `activity_spend_this_year` from `work` (the stored state: applied only, never
planned), each kind with its name from `lists.yaml`'s `activity_kinds` and in that order,
then «Sum i år». A kind the list no longer has comes after, by its id. Each amount is a view
field beside its text (`format_kroner`), never a placeholder in it. With no paid activity it
holds one line; a note says a month's activities count once the month is over. It names no
free activity and never frames free time as money (NFR-8).

December's activities are booked as January opens, so they never show in their own year's
figure in years 1-4. January therefore carries last year's whole spend, December included,
as one line (`activities.last_year`, from `work`'s fact `activity_spend_last_year`) with
its raw figure; null in any other month, in year 1, and when nothing was spent last year.
"""

from collections.abc import Mapping
from typing import cast

from pydantic import BaseModel, model_validator

from app.shared.engine.content_model import LibraryVersion
from app.shared.engine.format import format_kroner, render

EXPLAIN_TEXTS = "explain"


class ActivitySpendRow(BaseModel):
    """One activity kind's spend this year."""

    # The kind's id (`lists.activity_kinds`).
    kind: str
    name: str
    # Kroner spent, for comparisons only; the UI shows `amount_text`.
    amount: int
    amount_text: str


class ExplainActivitySpend(BaseModel):
    """The bank's «Aktiviteter i år» (surface 17, UX-DR23)."""

    # The kinds with a cost this year, in `lists.yaml` order.
    rows: list[ActivitySpendRow]
    # The year's sum, and its label («Sum i år»); null with no row.
    total: int | None
    total_text: str | None
    total_label: str
    # The line with no row; null when there are rows.
    empty: str | None
    # That a month's activities count once it is over.
    note: str
    # In January of years 2-5, «I fjor brukte du 1 234 kr på aktiviteter.» and its kroner,
    # for comparisons only; both null otherwise, or with nothing spent last year.
    last_year: str | None = None
    last_year_total: int | None = None

    @model_validator(mode="after")
    def _total_has_its_text(self) -> "ExplainActivitySpend":
        if (self.total is None) != (self.total_text is None):
            raise ValueError("the total has an amount and its text, or neither")
        if (self.last_year is None) != (self.last_year_total is None):
            raise ValueError("last year's line has its amount, or neither is set")
        return self


def _text(library: LibraryVersion, key: str, params: Mapping[str, str] | None = None) -> str:
    return render(library.text(EXPLAIN_TEXTS, key).text, params or {})


def build_activity_spend(
    library: LibraryVersion, facts: Mapping[str, object]
) -> ExplainActivitySpend:
    """This year's activity spend from the fact, by kind in the list's order."""
    raw = cast("tuple[tuple[str, int], ...]", facts.get("activity_spend_this_year") or ())
    spent = dict(raw)
    names = {kind.id: kind.name for kind in library.lists.activity_kinds}
    order = [kind for kind in names if kind in spent] + sorted(k for k in spent if k not in names)
    rows = [
        ActivitySpendRow(
            kind=kind,
            name=names.get(kind, kind),
            amount=spent[kind],
            amount_text=format_kroner(spent[kind]),
        )
        for kind in order
        if spent[kind] > 0
    ]
    total = sum(row.amount for row in rows) if rows else None
    last_year = cast("int | None", facts.get("activity_spend_last_year"))
    last_year_text = (
        _text(library, "activities.last_year", {"amount": format_kroner(last_year)})
        if last_year
        else None
    )
    return ExplainActivitySpend(
        rows=rows,
        total=total,
        total_text=format_kroner(total) if total is not None else None,
        total_label=_text(library, "activities.total"),
        empty=None if rows else _text(library, "activities.empty"),
        note=_text(library, "activities.note"),
        last_year=last_year_text,
        last_year_total=last_year or None,
    )
