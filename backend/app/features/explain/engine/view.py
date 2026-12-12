"""The `explain` slice's view part (FR-36, FR-37, FR-38, FR-40, AD-9, AD-13): «Hvorfor?»
(Story 9.1), «Tidligere valg» (Story 9.2) and the «Forenklet» disclosures (Story 9.3). Pure.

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

«Tidligere valg» (FR-37, UX-DR15, Story 9.2) is a note, a label (`earlier.label`) and one
sentence (`earlier`: «Du valgte «{option}» i {month}.», `option` and `month` as above),
on a result, a bank entry or the event gate whose effect traces back to an earlier
choice (`earlier_record`): a choice record from a month before the open month, or, for
a choice this month that answers a boomerang follow-up that arrived this month (Story
5.5), the opener's record, which the stored `follow_ups` item names by its event and the
month it was opened in. A bank entry traces back only through its own `choice:<seq>`
cause: a `system:` cause, interest among them, gets no note (its shares are «Hvorfor?»'s).
The event gate's note (`event`, set while `pending` is `event`) names the opener of the
month's event when that event is a follow-up that arrived this month. A note names only a
record that exists, so with no opener record there is none (F10).

«Forenklet» (FR-40, UX-DR28, Story 9.3) is `disclosures`: every disclosure whose mechanism
is on screen now, with its screen and whether the account has seen it (`seen_disclosure_ids`,
from the kernel's `seen_disclosures` table). The trigger table is `engine/disclosures.py`.

«Hva kommer neste måned» (FR-57, UX-DR23, Story 9.4) is `upcoming`: next month's known
costs from the kernel's upcoming-cost providers (`ViewContext.upcoming_costs`), built in
`engine/upcoming.py`.

The savings target (FR-57, FR-55, UX-DR23, Story 9.5) is `savings_target`, built in
`engine/savings_target.py` from the stored state, with its progress on the view's
after-the-plan copy (`ViewContext.after_plan`, AD-4); null when the player has no target
to pin. «Aktiviteter i år» is `activity_spend`, built in `engine/activity_spend.py` from
`work`'s fact `activity_spend_this_year`.
`explain` imports only itself and `app.shared`.
"""

from collections.abc import Mapping, Sequence

from pydantic import BaseModel, model_validator

from app.features.explain.engine.activity_spend import (
    ExplainActivitySpend,
    build_activity_spend,
)
from app.features.explain.engine.disclosures import ExplainDisclosure, build_disclosures
from app.features.explain.engine.savings_target import SavingsTargetView, build_savings_target
from app.features.explain.engine.upcoming import ExplainUpcoming, build_upcoming
from app.shared.engine.choices import ACTIVITY_CHOICE, ChoiceRecord, ChoicesSection
from app.shared.engine.content_model import (
    MOPED_OPTION,
    MOPED_SELL_OPTION,
    ConfigVersion,
    LibraryVersion,
)
from app.shared.engine.context import ViewContext
from app.shared.engine.follow_ups import FollowUpsSection, ScheduledFollowUp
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
from app.shared.engine.selection import open_event
from app.shared.engine.state import GameCore, section

EXPLAIN_TEXTS = "explain"
# A taken open option (Story 6.3) is named by its FR-18 name.
TEASER_TEXTS = "teaser"
# The moped's texts (Story 8.3): a sale's name.
BELONGINGS_TEXTS = "belongings"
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


class ExplainNote(BaseModel):
    """«Tidligere valg» (Story 9.2, UX-DR15): the label and the sentence, apart, so a
    screen reader reads «Tidligere valg: <sentence>»."""

    # «Tidligere valg».
    label: str
    # «Du valgte «Låne Jonas pengene» i mai.»
    text: str


class ExplainResult(BaseModel):
    """«Hvorfor?» on one result (surface 13), and its «Tidligere valg» note."""

    # The `ResultView.id` it belongs to.
    result_id: str
    lines: list[ExplainLine]
    # Non-null when the result traces back to an earlier choice (a follow-up's answer).
    earlier: ExplainNote | None


class ExplainEntry(BaseModel):
    """«Hvorfor?» on one bank entry (surface 17), and its «Tidligere valg» note."""

    # The `EntryView.id` it belongs to (`ledger.entry_id`).
    entry_id: str
    lines: list[ExplainLine]
    # Non-null when the entry's own `choice:<seq>` cause traces back to an earlier choice.
    earlier: ExplainNote | None


class ExplainEvent(BaseModel):
    """The event gate's «Tidligere valg» note (surface 12, Story 9.2)."""

    # The `EventPart.event_id` it belongs to: the month's event.
    event_id: str
    # Non-null when the month's event is a follow-up that arrived this month and its
    # opener's record exists.
    earlier: ExplainNote | None


class ExplainPart(BaseModel):
    """Every explanation and past-choice note of the open month (Stories 9.1 and 9.2), the
    disclosures on screen now (Story 9.3), next month's known costs (Story 9.4), and the
    savings target and this year's activity spend (Story 9.5)."""

    # One per entry in the view's `results`, in the same order.
    results: list[ExplainResult]
    # One per ledger entry of the open month, oldest first (the bank lists them newest
    # first, by `entry_id`).
    entries: list[ExplainEntry]
    # Set while `pending` is `event`, else null.
    event: ExplainEvent | None
    # Every active «Forenklet» disclosure, in the trigger table's order (Story 9.3); the
    # frontend shows a screen's first unseen one as its note.
    disclosures: list[ExplainDisclosure]
    # The bank's «Hva kommer neste måned» (Story 9.4).
    upcoming: ExplainUpcoming
    # The bank's savings target (Story 9.5); null when the player has no target to pin.
    savings_target: SavingsTargetView | None
    # The bank's «Aktiviteter i år» (Story 9.5).
    activity_spend: ExplainActivitySpend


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
        follow_ups: Sequence[ScheduledFollowUp] = (),
    ) -> None:
        self.library = library
        self.config = config
        self.records = records
        self.nickname = nickname
        # The open month, whose calendar year a choice's month is compared with.
        self.month = month
        # The follow-ups that arrived in the open month (Story 5.5), by their event's id.
        self.arrived = {
            item.id: item for item in follow_ups if item.status == "arrived" and item.month == month
        }

    def text(self, key: str, params: Mapping[str, str] | None = None) -> str:
        return render(self.library.text(EXPLAIN_TEXTS, key).text, params or {})

    def month_name(self, month: int) -> str:
        """Game month `month` as «januar», or «januar 2026» when its calendar year isn't
        the open month's (the year from config `start_year`, as the calendar has it)."""
        start_year = self.config.figures.start_year.value
        return format_month(month, open_month=self.month, start_year=start_year)

    def option_name(self, record: ChoiceRecord) -> str:
        """The name of what was chosen: an event's option's text, an open option taken
        (Story 5.4) by the item's name, a job with no item (Story 6.3) by its teaser name
        (`name.<option>`), a moped sold (Story 8.3) by «Selge mopeden», an applied activity by
        `activity_name`."""
        if record.kind == ACTIVITY_CHOICE:
            return self.activity_name(record)
        if record.kind == "option":
            if record.event_id == MOPED_OPTION and record.option == MOPED_SELL_OPTION:
                return render(self.library.text(BELONGINGS_TEXTS, "moped.sale").text, {})
            item = self.library.options.get(record.event_id)
            if item is not None:
                return item.name
            return render(self.library.text(TEASER_TEXTS, f"name.{record.event_id}").text, {})
        option = self.library.event(record.event_id).options[record.option]
        return render(option.text, _Kept(nickname=self.nickname))

    def choice(self, record: ChoiceRecord) -> str:
        """«I januar valgte du «…».»: the choice's month and `option_name`."""
        params = {"month": self.month_name(record.month), "option": self.option_name(record)}
        return self.text("choice", params)

    def opener(self, event_id: str) -> ChoiceRecord | None:
        """The opener's record of the follow-up `event_id` when it arrived this month: the
        event record the stored item names by its opener's id and the month it was opened
        in; None when it didn't arrive this month or no such record exists."""
        item = self.arrived.get(event_id)
        if item is None:
            return None
        return next(
            (
                record
                for record in self.records.values()
                if record.kind == "event"
                and record.event_id == item.opener
                and record.month == item.opened
            ),
            None,
        )

    def earlier_record(self, record: ChoiceRecord) -> ChoiceRecord | None:
        """The earlier choice `record` traces back to (Story 9.2): the record itself when
        it is from a month before the open month; for an event choice this month that
        answers a follow-up that arrived this month, the opener's record; else None."""
        if record.month < self.month:
            return record
        if record.kind == "event" and record.month == self.month:
            return self.opener(record.event_id)
        return None

    def note(self, record: ChoiceRecord | None) -> ExplainNote | None:
        """«Tidligere valg: Du valgte «…» i mars.» for the earlier choice `record`."""
        if record is None:
            return None
        params = {"month": self.month_name(record.month), "option": self.option_name(record)}
        return ExplainNote(text=self.text("earlier", params), label=self.text("earlier.label"))

    def cause_note(self, cause: str) -> ExplainNote | None:
        """The note of an entry with `cause`: only a `choice:<seq>` traces back."""
        kind, rest = self._parts(cause)
        if kind != CHOICE:
            return None
        return self.note(self.earlier_record(self.records[int(rest)]))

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


def explain_event(vctx: ViewContext, texts: _Texts) -> ExplainEvent | None:
    """The event gate's note, while `pending` is `event` (the gate shows only then)."""
    if vctx.pending != "event" or vctx.state is None:
        return None
    stored = open_event(vctx.state)
    if stored is None:
        return None
    return ExplainEvent(event_id=stored.id, earlier=texts.note(texts.opener(stored.id)))


def build_explain(vctx: ViewContext) -> ExplainPart | None:
    """Null with no playthrough."""
    state, library, config = vctx.state, vctx.content, vctx.config
    if state is None or library is None or config is None:
        return None
    records = {record.seq: record for record in section(state, ChoicesSection).records}
    book = section(state, LedgerSection)
    follow_ups = section(state, FollowUpsSection).items
    texts = _Texts(library, config, records, vctx.nickname, book.month, follow_ups)
    # The after-the-plan copy (AD-4): a life that is over, or in its setup, has none.
    active = section(state, GameCore).status == "active"
    after = vctx.after_plan if active and vctx.after_plan is not None else state
    return ExplainPart(
        results=[
            ExplainResult(
                result_id=entry.id,
                lines=explain_result(entry, texts),
                earlier=texts.note(texts.earlier_record(texts.records[entry.choice])),
            )
            for entry in section(state, ResultsSection).entries
        ],
        entries=[
            ExplainEntry(
                entry_id=entry_id(book.month, index),
                lines=explain_entry(entry, texts),
                earlier=texts.cause_note(entry.cause),
            )
            for index, entry in enumerate(book.entries)
        ],
        event=explain_event(vctx, texts),
        disclosures=build_disclosures(vctx),
        upcoming=build_upcoming(vctx, library, state),
        savings_target=build_savings_target(state, after, library, config, vctx.facts),
        activity_spend=build_activity_spend(library, vctx.facts),
    )
