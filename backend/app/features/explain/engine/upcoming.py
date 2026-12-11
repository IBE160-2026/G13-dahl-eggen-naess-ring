"""«Hva kommer neste måned» (FR-57, FR-49, FR-23, FR-24, AD-13, UX-DR23, Story 9.4). Pure.

The bank's closed row lists next month's known costs from `ViewContext.upcoming_costs`,
the kernel's upcoming-cost providers run once by `view()` (`work`'s tax, `money`'s bills
and everyday costs, `belongings`' moped; `credit` adds its own). `explain` reads only that
list, the facts and its own texts, and re-derives nothing.

- Each charge is a row with its engine text and the amount as money out, signed, beside
  it (`format_signed_kroner`), never a placeholder in the text (AD-13). A row marked
  `balance` (a debt's current balance, FR-57's card) follows the charges, is left out of
  the total and shows its amount with no sign (`format_kroner`, «0 kr»; review of #421).
- `total` is the sum of the charges, signed, with `upcoming.total` as its label; null with
  no charge.
- `note` says spending comes on top (`upcoming.note`) when there are rows and next month
  pays a wage: an `UpcomingWage` in the list (`work` adds it from its own income and tax
  steps, so a summer job and one-off shifts paid after a quit count too), since spending
  is a share of next month's wage after tax and isn't known (FR-23). No provider runs in
  month 60 or for a life that isn't active, so there is no note then.
- `empty` is set when there is no row: `upcoming.ended` for a life ended early,
  `upcoming.last_month` in month 60 or for a completed life (FR-49: no next month
  comes), else `upcoming.empty` (review of #421).

The unexpected expense is never listed (FR-24: it is meant to surprise), nor the planned
activities (they are charged when the open month closes, and the bank shows them as
«Etter planlagte aktiviteter»). A provider has no nickname, so a `{nickname}` left in a
row's text (an event title) is filled here.
"""

from pydantic import BaseModel, model_validator

from app.shared.engine.content_model import LibraryVersion
from app.shared.engine.context import ViewContext
from app.shared.engine.format import format_kroner, format_signed_kroner, render
from app.shared.engine.state import LAST_MONTH, GameCore, section
from app.shared.engine.upcoming import UpcomingCost, UpcomingWage

EXPLAIN_TEXTS = "explain"


class UpcomingRow(BaseModel):
    """One of next month's known costs."""

    # The provider's key, unique in the list («money.cost_mobile», «work.tax»).
    key: str
    text: str
    # Signed kroner (money out is negative), for comparisons only; the UI shows
    # `amount_text`.
    amount: int
    amount_text: str
    # A debt's current balance (the card), not a charge: shown after the charges and left
    # out of the total.
    balance: bool


class ExplainUpcoming(BaseModel):
    """The bank's «Hva kommer neste måned» (surface 17, UX-DR23)."""

    # The charges in the providers' order, then the balances.
    rows: list[UpcomingRow]
    # The charges' sum, signed; null with no charge.
    total: int | None
    total_text: str | None
    # «Sum neste måned».
    total_label: str
    # That spending comes on top, when there are rows and next month pays a wage; else null.
    note: str | None
    # The line with no row (month 60 and a life that isn't active have their own); null
    # when there are rows.
    empty: str | None

    @model_validator(mode="after")
    def _total_has_its_text(self) -> "ExplainUpcoming":
        if (self.total is None) != (self.total_text is None):
            raise ValueError("the total has an amount and its text, or neither")
        return self


class _Nickname(dict[str, str]):
    """Fills `{nickname}` and leaves any other placeholder as written."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def _text(library: LibraryVersion, key: str) -> str:
    return render(library.text(EXPLAIN_TEXTS, key).text, {})


def _empty_key(core: GameCore) -> str:
    """The line with no row: the last month (month 60, or a completed life), a life ended
    early (review of #421), else no known cost."""
    if core.status == "ended":
        return "upcoming.ended"
    if core.status == "completed" or core.current_month >= LAST_MONTH:
        return "upcoming.last_month"
    return "upcoming.empty"


def build_upcoming(vctx: ViewContext, library: LibraryVersion, state: BaseModel) -> ExplainUpcoming:
    """Next month's known costs from the providers' list."""
    names = _Nickname(nickname=vctx.nickname)
    listed = [item for item in vctx.upcoming_costs if isinstance(item, UpcomingCost)]
    wage = any(isinstance(item, UpcomingWage) for item in vctx.upcoming_costs)
    costs = sorted(listed, key=lambda cost: cost.balance)
    rows = [
        UpcomingRow(
            key=cost.key,
            text=render(cost.text, names),
            amount=-cost.amount,
            # A balance is what is owed now, not money going out: no sign («0 kr»).
            amount_text=format_kroner(cost.amount)
            if cost.balance
            else format_signed_kroner(-cost.amount),
            balance=cost.balance,
        )
        for cost in costs
    ]
    charges = [row.amount for row in rows if not row.balance]
    total = sum(charges) if charges else None
    core = section(state, GameCore)
    return ExplainUpcoming(
        rows=rows,
        total=total,
        total_text=format_signed_kroner(total) if total is not None else None,
        total_label=_text(library, "upcoming.total"),
        # Spending comes on top of the rows, only while next month pays a wage.
        note=_text(library, "upcoming.note") if rows and wage else None,
        empty=None if rows else _text(library, _empty_key(core)),
    )
