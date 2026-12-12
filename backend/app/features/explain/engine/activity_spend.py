"""«Aktiviteter i år» (FR-57, NFR-4, NFR-8, AD-13, AD-16, UX-DR23, worked example 25, Story
9.5). Pure.

The bank's second closed row lists what this game year's applied activities cost, by kind:
the fact `activity_spend_this_year` from `work` (the stored state: applied only, never
planned), each kind with its name from `lists.yaml`'s `activity_kinds` and in that order,
then «Sum i år». A kind the list no longer has comes after, by its id. Each amount is a view
field beside its text (`format_kroner`), never a placeholder in it. With no paid activity it
holds one line; a note says a month's activities count once the month is over. It names no
free activity and never frames free time as money (NFR-8).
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

    @model_validator(mode="after")
    def _total_has_its_text(self) -> "ExplainActivitySpend":
        if (self.total is None) != (self.total_text is None):
            raise ValueError("the total has an amount and its text, or neither")
        return self


def _text(library: LibraryVersion, key: str) -> str:
    return render(library.text(EXPLAIN_TEXTS, key).text, {})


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
    return ExplainActivitySpend(
        rows=rows,
        total=total,
        total_text=format_kroner(total) if total is not None else None,
        total_label=_text(library, "activities.total"),
        empty=None if rows else _text(library, "activities.empty"),
        note=_text(library, "activities.note"),
    )
