"""The `explain` slice's view part (FR-36, FR-38, AD-9, AD-13, Story 9.1): «Hvorfor?». Pure.

`explain` carries one explanation for every result and every bank entry of the open
month, keyed by the result's id and the entry's `ledger.entry_id`, so the frontend only
looks them up (surface 14, on surfaces 13 and 17). Each explanation is a list of lines,
a text with an optional amount beside it; the amount is the engine's, raw and as
`amount_text`, never a placeholder in the text (AD-13).

It reads only the ledger, the choice records, the results and the pinned library and
config, and builds every line from the cause links stored there, never re-deriving them
(AD-9):

- A result names its choice («I januar valgte du «Sett alt på sparekontoen».»), then one
  line per account the choice changed, the current account first, with the change
  beside it, and, when the result has a wellbeing chip, one line saying the choice set it.
- A bank entry names its cause: a `choice:<seq>` by the choice, a `system:<name>` by its
  rule text (`explain` text `system.<name>`; the content check wants one for every name
  in `SYSTEM_CAUSES`). An entry split over a balance's parts (interest) then lists its
  stored shares: the three largest by cause, ties to the earliest cause, and «Resten»
  with the sum of the others, so the lines add up to the entry exactly (FR-36). A share
  held by a choice names the choice; one held by a rule gets the rule's short label
  (`share.<name>`, «Pengegaven»), never its whole rule sentence. An entry booked before
  the shares were kept has none, so it shows the rule line alone.

A choice is named through the `month` and `option` placeholders and a rule through
`rate` (the rule's rate from config: `system.savings_interest` and `system.bsu_interest`
the yearly interest, `system.bsu_deduction` the deduction's share, Story 3.2); nothing
else is a placeholder. `month` is the choice's month name from `format_month`
(«januar»), with its calendar year when that differs from the open month's («januar
2026»), so a share from an earlier year never reads as this year's. A choice is an
event's (the gift or a regular event: its option's text) or an open option taken (Story
5.4: the item's name, looked up by its id in the playthrough's pinned library, as an
event's option is; the record's `event_version` isn't checked; Story 6.3: a job with no
item, the after-school part-time job, by its teaser name), or an applied activity
(Story 6.2 records them: the activity's name, else its kind's name, else its id). The
part is null with no playthrough. The BSU comparison line is not built (it is on the cut list).
`explain` imports only `app.shared`.
"""

from collections.abc import Mapping

from pydantic import BaseModel, model_validator

from app.shared.engine.choices import ACTIVITY_CHOICE, ChoiceRecord, ChoicesSection
from app.shared.engine.content_model import ConfigVersion, LibraryVersion
from app.shared.engine.context import ViewContext
from app.shared.engine.format import format_month, format_percent, format_signed_kroner, render
from app.shared.engine.ledger import (
    CHOICE,
    SYSTEM,
    LedgerEntry,
    LedgerSection,
    cause_order,
    entry_id,
)
from app.shared.engine.results import ResultEntry, ResultsSection
from app.shared.engine.state import section

EXPLAIN_TEXTS = "explain"
# A taken open option (Story 6.3) is named by its FR-18 name.
TEASER_TEXTS = "teaser"
# How many shares an explanation lists before it sums the rest (FR-36).
TOP_SHARES = 3


class ExplainLine(BaseModel):
    """One line of an explanation: a text, with an amount beside it or none."""

    text: str
    # Raw signed kroner, for comparisons only; the UI shows `amount_text`. Null for a line
    # with no amount (the choice, the rule, the wellbeing line).
    amount: int | None
    amount_text: str | None

    @model_validator(mode="after")
    def _amount_has_its_text(self) -> "ExplainLine":
        if (self.amount is None) != (self.amount_text is None):
            raise ValueError("a line has an amount and its text, or neither")
        return self


class ExplainResult(BaseModel):
    """«Hvorfor?» on one result (surface 13)."""

    # The `ResultView.id` it belongs to.
    result_id: str
    lines: list[ExplainLine]


class ExplainEntry(BaseModel):
    """«Hvorfor?» on one bank entry (surface 17)."""

    # The `EntryView.id` it belongs to (`ledger.entry_id`).
    entry_id: str
    lines: list[ExplainLine]


class ExplainPart(BaseModel):
    """Every explanation of the open month (Story 9.1)."""

    # One per entry in the view's `results`, in the same order.
    results: list[ExplainResult]
    # One per ledger entry of the open month, oldest first (the bank lists them newest
    # first, by `entry_id`).
    entries: list[ExplainEntry]


def top_shares(shares: Mapping[str, int], n: int = TOP_SHARES) -> tuple[list[tuple[str, int]], int]:
    """The `n` largest shares by cause, largest first and ties to the earliest cause, and
    the sum of the others; the two always add up to the sum of `shares` (FR-36)."""
    ordered = sorted(shares.items(), key=lambda item: (-item[1], cause_order(item[0])))
    return ordered[:n], sum(amount for _, amount in ordered[n:])


class _Kept(dict[str, str]):
    """Fills the placeholders it has and leaves any other as written (an option's text is
    rendered as the event gate renders it)."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


class _Texts:
    """The explanation's texts from the pinned library and config."""

    def __init__(
        self,
        library: LibraryVersion,
        config: ConfigVersion,
        records: Mapping[int, ChoiceRecord],
        nickname: str,
        month: int,
    ) -> None:
        self.library = library
        self.config = config
        self.records = records
        self.nickname = nickname
        # The open month, whose calendar year a choice's month is compared with.
        self.month = month

    def text(self, key: str, params: Mapping[str, str] | None = None) -> str:
        return render(self.library.text(EXPLAIN_TEXTS, key).text, params or {})

    def month_name(self, month: int) -> str:
        """Game month `month` as «januar», or «januar 2026» when its calendar year isn't
        the open month's (the year from config `start_year`, as the calendar has it)."""
        start_year = self.config.figures.start_year.value
        return format_month(month, open_month=self.month, start_year=start_year)

    def choice(self, record: ChoiceRecord) -> str:
        """«I januar valgte du «…».»: the choice's month and its option's text, or for an
        open option taken (Story 5.4) the item's name; a job with no item (Story 6.3) by
        its teaser name (`name.<option>`)."""
        if record.kind == ACTIVITY_CHOICE:
            text = self.activity_name(record)
        elif record.kind == "option":
            item = self.library.options.get(record.event_id)
            if item is not None:
                text = item.name
            else:
                text = render(self.library.text(TEASER_TEXTS, f"name.{record.event_id}").text, {})
        else:
            option = self.library.event(record.event_id).options[record.option]
            text = render(option.text, _Kept(nickname=self.nickname))
        return self.text("choice", {"month": self.month_name(record.month), "option": text})

    def activity_name(self, record: ChoiceRecord) -> str:
        """An applied activity (Story 6.2 records them): the activity's name from the
        pinned library; with no such activity, its kind's name, else the stored id, so
        «Hvorfor?» never fails on one (#388)."""
        activity = self.library.activities.get(record.event_id)
        if activity is not None:
            return activity.name
        kinds = self.library.lists.activity_kinds
        kind = next((k for k in kinds if k.id == record.activity_kind), None)
        return kind.name if kind is not None else record.event_id

    def rule(self, name: str) -> str:
        """The rule's sentence; `{rate}` is filled only for a rule with a rate."""
        figures = self.config.figures
        rates = {
            "savings_interest": figures.savings_interest_rate.value,
            "bsu_interest": figures.bsu_interest_rate.value,
            "bsu_deduction": figures.bsu_deduction_rate.value,
        }
        params = {"rate": format_percent(rates[name])} if name in rates else {}
        return self.text(f"system.{name}", params)

    def _parts(self, cause: str) -> tuple[str, str]:
        kind, _, rest = cause.partition(":")
        if kind not in (CHOICE, SYSTEM):
            raise ValueError(f"{cause!r} isn't a cause key")
        return kind, rest

    def cause(self, cause: str) -> str:
        """The line naming a cause: a choice by its month and option, a rule by its text.
        The cause-link check (F10) keeps every choice cause pointing to a record."""
        kind, rest = self._parts(cause)
        if kind == CHOICE:
            return self.choice(self.records[int(rest)])
        return self.rule(rest)

    def share(self, cause: str) -> str:
        """The label of a share held by `cause`: a choice as in `cause`, a rule by its
        short label («Pengegaven»), since the share sits under the entry's own rule line."""
        kind, rest = self._parts(cause)
        if kind == CHOICE:
            return self.choice(self.records[int(rest)])
        return self.text(f"share.{rest}")


def _line(text: str, amount: int | None = None) -> ExplainLine:
    if amount is None:
        return ExplainLine(text=text, amount=None, amount_text=None)
    return ExplainLine(text=text, amount=amount, amount_text=format_signed_kroner(amount))


def _sign(entry: LedgerEntry) -> int:
    """+1 for money the player gains (in, interest earned), −1 for money that leaves."""
    if entry.flow_class == "in" or (entry.flow_class, entry.part) == ("interest", "earned"):
        return 1
    return -1


def explain_result(entry: ResultEntry, texts: _Texts) -> list[ExplainLine]:
    record = texts.records[entry.choice]
    lines = [_line(texts.choice(record))]
    accounts = (
        ("account.current", entry.current_after - entry.current_before),
        ("account.savings", entry.savings_after - entry.savings_before),
    )
    lines += [_line(texts.text(key), change) for key, change in accounts if change]
    if record.stress or record.social:
        lines.append(_line(texts.text("wellbeing")))
    return lines


def explain_entry(entry: LedgerEntry, texts: _Texts) -> list[ExplainLine]:
    lines = [_line(texts.cause(entry.cause))]
    if entry.shares:
        sign = _sign(entry)
        shown, rest = top_shares(entry.shares)
        lines += [_line(texts.share(cause), sign * share) for cause, share in shown]
        if rest:
            lines.append(_line(texts.text("rest"), sign * rest))
    return lines


def build_explain(vctx: ViewContext) -> ExplainPart | None:
    """Null with no playthrough."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    records = {record.seq: record for record in section(state, ChoicesSection).records}
    book = section(state, LedgerSection)
    texts = _Texts(library, config, records, vctx.nickname, book.month)
    return ExplainPart(
        results=[
            ExplainResult(result_id=entry.id, lines=explain_result(entry, texts))
            for entry in section(state, ResultsSection).entries
        ],
        entries=[
            ExplainEntry(entry_id=entry_id(book.month, index), lines=explain_entry(entry, texts))
            for index, entry in enumerate(book.entries)
        ],
    )
