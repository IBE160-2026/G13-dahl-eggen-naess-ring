"""The `explain` slice's «Hvorfor?» (Story 9.1), «Tidligere valg» (Story 9.2) and «Forenklet»
disclosures (Story 9.3) on a stub kernel, row by row of the specs' matrices. The states are
built with the kernel's own ledger, choice and result functions; the real kernel, played
through the pipeline, is `backend/tests/test_explain.py`. A slice's tests never import
another slice (AD-21)."""

import uuid
from typing import Any

import pytest

from app.features.explain import contrib
from app.features.explain.engine.disclosures import TRIGGERS, ExplainDisclosure
from app.features.explain.engine.view import (
    ExplainLine,
    ExplainNote,
    ExplainPart,
    top_shares,
)
from app.shared.engine import ledger
from app.shared.engine.actions import StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import ChoicesSection, record_choice
from app.shared.engine.content_model import ContentSet
from app.shared.engine.follow_ups import FollowUpsSection, ScheduledFollowUp
from app.shared.engine.format import NBSP
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerSection, choice_cause, system_cause
from app.shared.engine.pipeline import apply
from app.shared.engine.results import ResultLine, append_result
from app.shared.engine.selection import SelectionSection, StoredItem
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import HUB_SUMMARY, MonthSummaryRow, view
from app.shared.engine.wellbeing import add as add_wellbeing
from app.shared.tests.engine_fixtures import (
    CRISIS_EVENTS,
    content_set,
    crisis_content_set,
    crisis_event,
    with_event,
)

INTEREST = system_cause("savings_interest")
TRANSFER = system_cause("transfer")
GIFT = system_cause("pengegave")
# The fixture's rule texts: «Regel {rate}.» for interest, «Regel system.<name>.» else.
RATE_RULE = f"Regel 2,87{NBSP}%."


def kr(amount: int) -> str:
    sign = "+" if amount >= 0 else "−"
    digits = f"{abs(amount):,}".replace(",", NBSP)
    return f"{sign}{digits}{NBSP}kr"


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("goal")
    builder.add_fact("life_goal", 10, lambda state: "save_big")
    builder.add_fact("avatar_done", 11, lambda state: True)
    builder.add_fact("gift_done", 12, lambda state: True)
    builder.add_slice("explain")
    contrib.contribute(builder)
    return builder.build()


KERNEL = _kernel()


def _started() -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    return apply(state, start, content_set(), 7, KERNEL)


def _choice(state: Any, event_id: str = "E-000", option: int = 0, **wellbeing: int) -> Any:
    state, seq = record_choice(
        state,
        month=section(state, LedgerSection).month,
        event_id=event_id,
        event_version=1,
        option=option,
        stress=wellbeing.get("stress", 0),
        social=wellbeing.get("social", 0),
    )
    return state, seq


def _explain(state: Any) -> ExplainPart:
    shown = view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    part = shown.explain  # type: ignore[attr-defined]
    assert isinstance(part, ExplainPart)
    return part


def _texts(lines: list[ExplainLine]) -> list[tuple[str, str | None]]:
    return [(line.text, line.amount_text) for line in lines]


# Distinct choices, so a share line shows which choice it names: (event, option, the
# fixture's label line).
CHOICES: list[tuple[str, int, str]] = [
    ("E-001", 1, "I januar: «Beholde gratis»."),
    ("E-000", 0, "I januar: «Spar alt»."),
    ("E-004", 0, "I januar: «Reparere»."),
    ("E-006", 1, "I januar: «Si nei»."),
    ("E-007", 0, "I januar: «Ta imot»."),
]
LABEL = [label for _, _, label in CHOICES]


def _saved(*parts: int) -> tuple[Any, list[int]]:
    """Savings built from one choice per part (the n-th part from `CHOICES[n]`), each in
    month 1, moved with their causes."""
    state = _started()
    seqs = []
    for (event_id, option, _), amount in zip(CHOICES, parts, strict=False):
        state, seq = _choice(state, event_id, option)
        seqs.append(seq)
        state = ledger.receive(
            state, amount, cause=choice_cause(seq), flow_class="in", part="other"
        )
    state = ledger.transfer(
        state,
        sum(parts),
        source="current",
        target="savings",
        cause=TRANSFER,
        flow_class="internal",
        part="transfer",
        carry_parts=True,
    )
    return state, seqs


def _interest(state: Any, amount: int) -> list[ExplainLine]:
    state = ledger.add_interest(state, amount, account="savings", cause=INTEREST)
    assert cause_link_errors(state) == []
    part = _explain(state)
    book = section(state, LedgerSection)
    assert part.entries[-1].entry_id == ledger.entry_id(book.month, len(book.entries) - 1)
    return part.entries[-1].lines


# --- top_shares ------------------------------------------------------------------------------


def test_top_shares_of_113_on_4000_and_2000() -> None:
    shares = ledger.largest_remainder(113, {"choice:1": 4000, "choice:2": 2000})
    assert top_shares(shares) == ([("choice:1", 75), ("choice:2", 38)], 0)


def test_top_shares_lists_three_and_sums_the_rest() -> None:
    shares = {"choice:1": 5, "choice:2": 40, "choice:3": 7, "choice:4": 30, "choice:5": 18}
    shown, rest = top_shares(shares)
    assert shown == [("choice:2", 40), ("choice:4", 30), ("choice:5", 18)]
    assert rest == 5 + 7
    assert sum(amount for _, amount in shown) + rest == sum(shares.values())


def test_top_shares_ties_go_to_the_earliest_cause() -> None:
    # Cause order, not dict order: system causes by name, then choices by number.
    shares = {"choice:10": 4, "choice:2": 4, "system:transfer": 4, "choice:3": 4}
    assert top_shares(shares) == ([("system:transfer", 4), ("choice:2", 4), ("choice:3", 4)], 4)


@pytest.mark.parametrize("n", [1, 2, 3, 5])
def test_top_shares_always_add_up(n: int) -> None:
    shares = {f"choice:{seq}": seq * 7 % 11 + 1 for seq in range(1, 8)}
    shown, rest = top_shares(shares, n)
    assert len(shown) == min(n, len(shares))
    assert sum(amount for _, amount in shown) + rest == sum(shares.values())


# --- the view part -----------------------------------------------------------------------------


def test_no_playthrough_no_part() -> None:
    shown = view(None, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    assert shown.explain is None  # type: ignore[attr-defined]


def test_an_empty_month_has_no_explanation() -> None:
    state = _started()
    state = with_section(state, section(state, LedgerSection).model_copy(update={"entries": []}))
    part = _explain(state)
    assert (part.results, part.entries, part.event) == ([], [], None)


def test_a_gift_result_names_the_choice_then_each_account_and_the_wellbeing() -> None:
    state = ledger.receive(_started(), 18000, cause=GIFT, flow_class="in", part="other")
    state, seq = _choice(state, "E-000", 0, stress=-2, social=-2)
    state = ledger.transfer(
        state,
        18000,
        source="current",
        target="savings",
        cause=choice_cause(seq),
        flow_class="internal",
        part="transfer",
    )
    state, result_id = append_result(
        state,
        choice=seq,
        event_id="E-000",
        option=0,
        lines=[ResultLine(kind="saved", amount=18000, cause=choice_cause(seq))],
        current_before=18000,
        current_after=0,
        savings_before=0,
        savings_after=18000,
    )
    assert cause_link_errors(state) == []
    part = _explain(state)
    (result,) = part.results
    assert result.result_id == result_id
    assert _texts(result.lines) == [
        ("I januar: «Spar alt».", None),
        ("Bruk", kr(-18000)),
        ("Spar", kr(18000)),
        ("Valget endret trivselen.", None),
    ]
    assert [line.amount for line in result.lines] == [None, -18000, 18000, None]
    # The month's two bank rows: the pengegave's rule, then the move under the choice.
    assert [entry.entry_id for entry in part.entries] == ["1-1", "1-2"]
    assert [_texts(entry.lines) for entry in part.entries] == [
        [("Regel system.pengegave.", None)],
        [("I januar: «Spar alt».", None)],
    ]


def test_a_result_with_no_wellbeing_change_has_no_wellbeing_line() -> None:
    state = ledger.receive(_started(), 1000, cause=GIFT, flow_class="in", part="other")
    state, seq = _choice(state, "E-004", 0)
    state = ledger.pay(state, 1000, cause=choice_cause(seq), flow_class="out", part="purchases")
    state, _ = append_result(
        state,
        choice=seq,
        event_id="E-004",
        option=0,
        lines=[ResultLine(kind="spent", amount=-1000, cause=choice_cause(seq), effect=0)],
        current_before=1000,
        current_after=0,
        savings_before=0,
        savings_after=0,
    )
    (result,) = _explain(state).results
    assert _texts(result.lines) == [("I januar: «Reparere».", None), ("Bruk", kr(-1000))]


def test_interest_with_one_cause_lists_the_rule_then_that_choice() -> None:
    state, _ = _saved(5000)
    lines = _interest(state, 12)
    assert _texts(lines) == [(RATE_RULE, None), ("I januar: «Beholde gratis».", kr(12))]


def test_a_choice_in_this_year_is_named_by_its_month_alone() -> None:
    state, _ = _saved(5000)
    state = ledger.open_month(state, 12)
    lines = _interest(state, 12)
    assert lines[1].text == "I januar: «Beholde gratis»."


def test_a_choice_in_an_earlier_year_is_named_with_its_year() -> None:
    # Month 13 is January of the second year; the choice was January 2026 (start_year).
    state, _ = _saved(5000)
    state = ledger.open_month(state, 13)
    lines = _interest(state, 12)
    assert lines[1].text == "I januar 2026: «Beholde gratis»."


def test_a_taken_job_is_named_by_its_fr18_name() -> None:
    """Story 6.3: a job taken is an `option` record; with no item in the library (the
    after-school part-time job has none) «Hvorfor?» names it by the teaser's name for its
    FR-18 row."""
    state = _started()
    state, seq = record_choice(
        state,
        month=1,
        event_id="part_time_job",
        event_version=0,
        option=0,
        stress=0,
        social=0,
        kind="option",
    )
    state = ledger.receive(state, 100, cause=f"choice:{seq}", flow_class="in", part="other")
    lines = _explain(state).entries[-1].lines
    assert lines[0].text == "I januar: «name part_time_job»."


@pytest.mark.parametrize(
    ("event_id", "activity_kind", "name"),
    [
        ("A-005", "friends", "Kafé med en venn"),
        ("A-999", "concerts", "Konserter og arrangementer"),
        ("A-999", None, "A-999"),
    ],
)
def test_an_applied_activity_is_named_by_the_activity(
    event_id: str, activity_kind: str | None, name: str
) -> None:
    """#388: an `activity` record (Story 6.2 records them; a prepared state here) is named
    by the activity's name from the pinned library; with no such activity, by its kind's
    name, else by its id; never `ContentIdMissing` as an event lookup would raise."""
    state = _started()
    state = ledger.receive(state, 1000, cause=GIFT, flow_class="in", part="other")
    state, seq = record_choice(
        state,
        month=1,
        event_id=event_id,
        event_version=1,
        option=0,
        stress=-1,
        social=4,
        kind="activity",
        activity_kind=activity_kind,
    )
    state = ledger.pay(
        state, 129, cause=choice_cause(seq), flow_class="out", part="activities", row="choice"
    )
    lines = _explain(state).entries[-1].lines
    assert lines[0].text == f"I januar: «{name}»."


def test_a_wage_is_explained_by_its_rule() -> None:
    state = ledger.receive(_started(), 8452, cause="system:wage", flow_class="in", part="wage")
    lines = _explain(state).entries[-1].lines
    assert [line.text for line in lines] == ["Regel system.wage."]


def test_interest_with_two_causes_splits_113_into_75_and_38() -> None:
    state, _ = _saved(4000, 2000)
    lines = _interest(state, 113)
    assert _texts(lines) == [(RATE_RULE, None), (LABEL[0], kr(75)), (LABEL[1], kr(38))]
    assert sum(line.amount or 0 for line in lines) == 113


def test_interest_with_five_causes_lists_three_and_the_rest() -> None:
    state, _ = _saved(100, 400, 200, 400, 300)
    lines = _interest(state, 140)
    # 140 over 100/400/200/400/300 (of 1 400): 10, 40, 20, 40, 30. The tie of 40 goes to
    # the earlier choice.
    assert _texts(lines) == [
        (RATE_RULE, None),
        (LABEL[1], kr(40)),
        (LABEL[3], kr(40)),
        (LABEL[4], kr(30)),
        ("Resten", kr(30)),
    ]
    assert sum(line.amount or 0 for line in lines) == 140


def test_the_tied_shares_name_the_earlier_choice_first() -> None:
    state, seqs = _saved(100, 400, 200, 400, 300)
    state = ledger.add_interest(state, 140, account="savings", cause=INTEREST)
    entry = section(state, LedgerSection).entries[-1]
    shown, rest = top_shares(entry.shares)
    assert shown == [
        (choice_cause(seqs[1]), 40),
        (choice_cause(seqs[3]), 40),
        (choice_cause(seqs[4]), 30),
    ]
    assert rest == 30


def test_a_share_held_by_a_rule_reads_its_short_label() -> None:
    # Gift money never tied to a choice (what is left after a purchase) keeps the
    # pengegave's cause; moved to savings with its causes, it holds a share of the
    # interest, which reads the rule's short label, not its whole sentence.
    state = ledger.receive(_started(), 3000, cause=GIFT, flow_class="in", part="other")
    state, seq = _choice(state, "E-004", 0)
    state = ledger.receive(state, 1000, cause=choice_cause(seq), flow_class="in", part="other")
    state = ledger.transfer(
        state,
        4000,
        source="current",
        target="savings",
        cause=TRANSFER,
        flow_class="internal",
        part="transfer",
        carry_parts=True,
    )
    lines = _interest(state, 40)
    assert _texts(lines) == [
        (RATE_RULE, None),
        ("Andel share.pengegave.", kr(30)),
        ("I januar: «Reparere».", kr(10)),
    ]


def test_a_line_has_an_amount_and_its_text_or_neither() -> None:
    with pytest.raises(ValueError, match="amount and its text"):
        ExplainLine(text="x", amount=5, amount_text=None)
    with pytest.raises(ValueError, match="amount and its text"):
        ExplainLine(text="x", amount=None, amount_text="+5 kr")


def test_an_interest_entry_from_before_the_shares_shows_the_rule_alone() -> None:
    state, _ = _saved(5000)
    state = ledger.add_interest(state, 12, account="savings", cause=INTEREST)
    book = section(state, LedgerSection)
    old = book.entries[-1].model_copy(update={"shares": {}})
    state = with_section(state, book.model_copy(update={"entries": [*book.entries[:-1], old]}))
    assert _texts(_explain(state).entries[-1].lines) == [(RATE_RULE, None)]


def test_a_transfer_row_is_explained_by_its_rule() -> None:
    state, _ = _saved(300)
    assert _texts(_explain(state).entries[-1].lines) == [("Regel system.transfer.", None)]


def test_every_named_choice_exists_in_the_playthrough() -> None:
    # F10: each share line names the choice record behind its share, in the order
    # `top_shares` gives, so no line names another choice than the one it is paid for.
    state, seqs = _saved(100, 200, 300)
    state = ledger.add_interest(state, 6, account="savings", cause=INTEREST)
    assert cause_link_errors(state) == []
    records = {record.seq: record for record in section(state, ChoicesSection).records}
    assert sorted(records) == seqs
    entry = section(state, LedgerSection).entries[-1]
    shown, _ = top_shares(entry.shares)
    expected = [
        (LABEL[seqs.index(int(cause.partition(":")[2]))], kr(share)) for cause, share in shown
    ]
    assert _texts(_explain(state).entries[-1].lines[1:]) == expected
    assert [text for text, _ in expected] == [LABEL[2], LABEL[1], LABEL[0]]


def test_an_open_option_taken_is_named_by_its_item() -> None:
    """Story 5.4: an `option` record names the open option's name, looked up by its id in
    the pinned library (the fixtures' experience)."""
    state = _started()
    state = ledger.receive(state, 60_000, cause=GIFT, flow_class="in", part="other")
    state, seq = record_choice(
        state,
        month=section(state, LedgerSection).month,
        event_id="experience",
        event_version=1,
        option=0,
        stress=0,
        social=0,
        kind="option",
    )
    state = ledger.pay(
        state, 60_000, cause=choice_cause(seq), flow_class="out", part="purchases", row="choice"
    )
    assert cause_link_errors(state) == []
    lines = _explain(state).entries[-1].lines
    assert _texts(lines) == [("I januar: «Den store opplevelsen».", None)]


# --- «Tidligere valg» (Story 9.2) ------------------------------------------------------------

LABEL_EARLIER = "Tidligere valg"


def _note(text: str) -> ExplainNote:
    return ExplainNote(label=LABEL_EARLIER, text=text)


def _at(state: Any, month: int) -> Any:
    """The state with `month` open, in the ledger and in the core, as a month opening
    leaves it (the entries and results emptied)."""
    state = ledger.open_month(state, month)
    core = section(state, GameCore).model_copy(update={"current_month": month})
    return with_section(state, core)


def _record(state: Any, month: int, event_id: str, option: int = 0) -> tuple[Any, int]:
    return record_choice(
        state,
        month=month,
        event_id=event_id,
        event_version=1,
        option=option,
        stress=0,
        social=0,
    )


def _arrived(state: Any, *, opener: str = "E-006", opened: int = 5, month: int = 7) -> Any:
    """E-007 arrived in `month` as the follow-up of `opener`, opened in `opened` (Story 5.5),
    as the selection step stores it: the `follow_ups` item and the month's event."""
    item = ScheduledFollowUp(
        id="E-007",
        version=1,
        opener=opener,
        opened=opened,
        due=month,
        status="arrived",
        month=month,
    )
    return with_event(with_section(state, FollowUpsSection(items=[item])), "E-007")


def _lent_in_may() -> Any:
    """E-006 «Låne bort» chosen in May (month 5), then July (month 7) open."""
    state = _at(_started(), 5)
    state, _ = _record(state, 5, "E-006", 0)
    return _at(state, 7)


def _answered(state: Any) -> tuple[Any, str]:
    """The month's E-007 answered with «Ta imot»: +750 kr under the choice, and its result."""
    month = section(state, LedgerSection).month
    state, seq = _record(state, month, "E-007", 0)
    state = ledger.receive(state, 750, cause=choice_cause(seq), flow_class="in", part="other")
    state, result_id = append_result(
        state,
        choice=seq,
        event_id="E-007",
        option=0,
        lines=[ResultLine(kind="received", amount=750, cause=choice_cause(seq), effect=0)],
        current_before=0,
        current_after=750,
        savings_before=0,
        savings_after=0,
    )
    return state, result_id


def test_a_monthly_cost_from_an_earlier_choice_has_the_note() -> None:
    # «Ta Premium» chosen in March, its cost charged in May under the choice's cause.
    state = _at(_started(), 3)
    state, seq = _record(state, 3, "E-001", 0)
    state = _at(state, 5)
    state = ledger.receive(state, 1000, cause=GIFT, flow_class="in", part="other")
    state = ledger.pay(state, 139, cause=choice_cause(seq), flow_class="out", part="purchases")
    assert cause_link_errors(state) == []
    gift, cost = _explain(state).entries
    assert gift.earlier is None
    assert cost.earlier == _note("Du valgte «Ta Premium» i mars.")


def test_a_choice_in_an_earlier_year_names_the_year() -> None:
    state = _at(_started(), 3)
    state, seq = _record(state, 3, "E-001", 0)
    state = _at(state, 15)
    state = ledger.receive(state, 1000, cause=GIFT, flow_class="in", part="other")
    state = ledger.pay(state, 139, cause=choice_cause(seq), flow_class="out", part="purchases")
    assert _explain(state).entries[-1].earlier == _note("Du valgte «Ta Premium» i mars 2026.")


def test_a_choice_this_month_has_no_note() -> None:
    # The gift result and its two rows, all in the month the choice was made.
    state = ledger.receive(_started(), 1000, cause=GIFT, flow_class="in", part="other")
    state, seq = _choice(state, "E-004", 0)
    state = ledger.pay(state, 1000, cause=choice_cause(seq), flow_class="out", part="purchases")
    state, _ = append_result(
        state,
        choice=seq,
        event_id="E-004",
        option=0,
        lines=[ResultLine(kind="spent", amount=-1000, cause=choice_cause(seq), effect=0)],
        current_before=1000,
        current_after=0,
        savings_before=0,
        savings_after=0,
    )
    part = _explain(state)
    assert [result.earlier for result in part.results] == [None]
    assert [entry.earlier for entry in part.entries] == [None, None]
    assert part.event is None


def test_an_event_result_this_month_has_no_note() -> None:
    state = _at(_started(), 4)
    state, result_id = _answered(state)
    (result,) = _explain(state).results
    assert (result.result_id, result.earlier) == (result_id, None)


def test_system_causes_have_no_note() -> None:
    # Savings built from a January choice, then a later month's wage, transfer and interest:
    # the interest's share is that choice's, but the entry's own cause is a rule.
    state, _ = _saved(5000)
    state = _at(state, 3)
    state = ledger.receive(state, 8452, cause="system:wage", flow_class="in", part="wage")
    state = ledger.transfer(
        state,
        452,
        source="current",
        target="savings",
        cause=TRANSFER,
        flow_class="internal",
        part="transfer",
    )
    state = ledger.add_interest(state, 12, account="savings", cause=INTEREST)
    entries = _explain(state).entries
    assert len(entries) == 3
    assert [entry.earlier for entry in entries] == [None, None, None]


def test_an_arrived_follow_up_shows_its_openers_note_on_the_event_gate() -> None:
    state = _arrived(_lent_in_may())
    part = _explain(state)
    assert part.event is not None
    assert part.event.event_id == "E-007"
    assert part.event.earlier == _note("Du valgte «Låne bort» i mai.")


def test_a_drawn_event_has_the_gate_but_no_note() -> None:
    state = with_event(_at(_started(), 4), "E-004")
    part = _explain(state)
    assert part.event is not None
    assert (part.event.event_id, part.event.earlier) == ("E-004", None)


def test_an_answered_follow_up_shows_its_openers_note_on_the_result_and_its_row() -> None:
    state, result_id = _answered(_arrived(_lent_in_may()))
    assert cause_link_errors(state) == []
    part = _explain(state)
    note = _note("Du valgte «Låne bort» i mai.")
    (result,) = part.results
    assert (result.result_id, result.earlier) == (result_id, note)
    (row,) = part.entries
    assert row.earlier == note
    # Answered, the event no longer waits, so the gate (and its note) is gone.
    assert part.event is None


def test_a_follow_up_whose_opener_record_is_missing_has_no_note() -> None:
    # The item names E-006 opened in May, but May's record is of another event.
    state = _at(_started(), 5)
    state, _ = _record(state, 5, "E-004", 0)
    state = _arrived(_at(state, 7))
    part = _explain(state)
    assert part.event is not None
    assert part.event.earlier is None
    state, _ = _answered(state)
    part = _explain(state)
    assert [result.earlier for result in part.results] == [None]
    assert [entry.earlier for entry in part.entries] == [None]


def test_a_follow_up_from_an_earlier_month_doesnt_mark_this_months_choice() -> None:
    # E-007 arrived in month 7; a choice of E-007 in month 8 (an older state) gets no note.
    state = _arrived(_lent_in_may())
    state, _ = _answered(_at(state, 8))
    part = _explain(state)
    assert [result.earlier for result in part.results] == [None]
    assert [entry.earlier for entry in part.entries] == [None]


def test_every_note_names_a_record_that_exists() -> None:
    """F10: a note names only a record of the playthrough, by its month and option, so the
    sentence of every note is one of the records' own sentences."""
    state, _ = _answered(_arrived(_lent_in_may()))
    state, seq = _record(state, 3, "E-001", 0)
    state = ledger.pay(state, 139, cause=choice_cause(seq), flow_class="out", part="purchases")
    assert cause_link_errors(state) == []
    part = _explain(state)
    notes = [item.earlier for item in [*part.results, *part.entries] if item.earlier]
    assert len(notes) == 3
    months = {3: "mars", 5: "mai", 7: "juli"}
    options = {("E-001", 0): "Ta Premium", ("E-006", 0): "Låne bort", ("E-007", 0): "Ta imot"}
    sentences = {
        f"Du valgte «{options[(r.event_id, r.option)]}» i {months[r.month]}."
        for r in section(state, ChoicesSection).records
    }
    assert all(note.label == LABEL_EARLIER and note.text in sentences for note in notes)


# --- «Forenklet» (Story 9.3) -----------------------------------------------------------------


def _summary_row(vctx: Any) -> MonthSummaryRow | None:
    return MonthSummaryRow(
        id="money.spending", title="Hverdag", amount=-500, amount_text="−500 kr", meta=None
    )


def _disclosure_kernel(
    *,
    has_bsu: bool = False,
    bsu_closed: bool = False,
    summary: bool = False,
    owns_moped: bool = False,
    payment_plan_offered: bool = False,
    has_family_loan: bool = False,
    has_consumer_loan: bool = False,
):
    """The stub kernel with the BSU facts, `owns_moped` and `credit`'s facts
    `has_family_loan`, `has_consumer_loan` and `payment_plan_offered` set and, when
    `summary`, one month-summary row."""
    builder = KernelBuilder()
    builder.add_slice("goal")
    builder.add_fact("life_goal", 10, lambda state: "save_big")
    builder.add_fact("avatar_done", 11, lambda state: True)
    builder.add_fact("gift_done", 12, lambda state: True)
    builder.add_slice("money")
    builder.add_fact("has_bsu", 20, lambda state: has_bsu)
    builder.add_fact("bsu_closed", 21, lambda state: bsu_closed)
    builder.add_slice("belongings")
    builder.add_fact("owns_moped", 91, lambda state: owns_moped)
    builder.add_slice("credit")
    builder.add_fact("has_family_loan", 104, lambda state: has_family_loan)
    builder.add_fact("has_consumer_loan", 106, lambda state: has_consumer_loan)
    builder.add_fact("payment_plan_offered", 122, lambda state: payment_plan_offered)
    if summary:
        builder.add_row(HUB_SUMMARY, 10, _summary_row)
    builder.add_slice("explain")
    contrib.contribute(builder)
    return builder.build()


def _disclosures(
    state: Any,
    kernel: Kernel = KERNEL,
    seen: frozenset[str] = frozenset(),
    content: ContentSet | None = None,
) -> list[ExplainDisclosure]:
    shown = view(
        state,
        content or content_set(),
        kernel,
        nickname="Ola",
        start_versions=("v1", "v1"),
        seen_disclosure_ids=seen,
    )
    part = shown.explain  # type: ignore[attr-defined]
    assert isinstance(part, ExplainPart)
    return part.disclosures


def _ids(items: list[ExplainDisclosure]) -> list[str]:
    return [item.id for item in items]


def _status(state: Any, status: str) -> Any:
    return with_section(state, section(state, GameCore).model_copy(update={"status": status}))


def test_a_new_life_shows_the_first_sessions_disclosures_in_table_order() -> None:
    items = _disclosures(_started())
    assert [(item.id, item.screen) for item in items] == [
        ("D17", "hub"),
        ("D26", "plan"),
        ("D6", "bank"),
        ("D14", "recap"),
    ]
    first = items[0]
    assert (first.label, first.title, first.text, first.seen) == (
        "Forenklet",
        "Tittel D17",
        "Forenklet D17.",
        False,
    )


def test_seen_comes_from_the_accounts_record() -> None:
    items = _disclosures(_started(), seen=frozenset({"D26", "D4"}))
    assert {item.id: item.seen for item in items} == {
        "D17": False,
        "D26": True,
        "D6": False,
        "D14": False,
    }


def test_no_playthrough_has_no_disclosures() -> None:
    shown = view(
        None,
        content_set(),
        KERNEL,
        nickname="Ola",
        start_versions=("v1", "v1"),
        seen_disclosure_ids=frozenset({"D26"}),
    )
    assert shown.explain is None  # type: ignore[attr-defined]


def test_the_month_summary_and_a_wellbeing_change_show_on_the_hub() -> None:
    state = _started()
    assert "D23" not in _ids(_disclosures(state))
    assert "D23" in _ids(_disclosures(state, _disclosure_kernel(summary=True)))
    assert "D16" not in _ids(_disclosures(state))
    changed = add_wellbeing(state, "stress", 2, choice_cause(1))
    hub = [item.id for item in _disclosures(changed, _disclosure_kernel(summary=True))]
    assert hub[:3] == ["D17", "D23", "D16"]


def test_a_wellbeing_total_of_zero_isnt_a_change() -> None:
    state = add_wellbeing(_started(), "stress", 0, choice_cause(1))
    assert "D16" not in _ids(_disclosures(state))


def test_the_bsu_disclosures_follow_the_bsu() -> None:
    state = _started()
    assert not {"D24", "D3", "D22"} & set(_ids(_disclosures(state)))
    opened = _ids(_disclosures(state, _disclosure_kernel(has_bsu=True)))
    assert [id for id in opened if id in {"D24", "D3", "D22"}] == ["D24", "D3"]
    book = section(state, LedgerSection)
    with_money = with_section(state, book.model_copy(update={"bsu": ledger.Balance(amount=500)}))
    deposited = _ids(_disclosures(with_money, _disclosure_kernel(has_bsu=True)))
    assert [id for id in deposited if id in {"D24", "D3", "D22"}] == ["D24", "D3", "D22"]
    closed = _ids(_disclosures(state, _disclosure_kernel(bsu_closed=True)))
    assert [id for id in closed if id in {"D24", "D3", "D22"}] == ["D24", "D22"]


def test_the_automatic_transfer_and_a_negative_balance_show_on_the_bank() -> None:
    state = _started()
    state = ledger.receive(state, 1000, cause=GIFT, flow_class="in", part="other")
    state = ledger.transfer(
        state,
        1000,
        source="current",
        target="savings",
        cause=TRANSFER,
        flow_class="internal",
        part="transfer",
    )
    assert not {"D18", "D19"} & set(_ids(_disclosures(state)))
    covered = ledger.transfer(
        state,
        300,
        source="savings",
        target="current",
        cause=system_cause("savings_cover"),
        flow_class="internal",
        part="transfer",
    )
    assert "D18" in _ids(_disclosures(covered))
    book = section(state, LedgerSection)
    minus = with_section(state, book.model_copy(update={"current": ledger.Balance(amount=-1)}))
    assert "D19" in _ids(_disclosures(minus))


def test_the_first_wage_and_tax_show_in_any_later_month() -> None:
    state = _started()
    assert not {"D25", "D1"} & set(_ids(_disclosures(state)))
    paid = ledger.receive(state, 4000, cause=system_cause("wage"), flow_class="in", part="wage")
    assert "D25" in _ids(_disclosures(paid))
    assert "D1" not in _ids(_disclosures(paid))
    # Closed, the wage still counts: the closed months' totals are read too.
    later = _at(ledger.close_month(paid, 1), 2)
    assert section(later, LedgerSection).totals == {}
    assert "D25" in _ids(_disclosures(later))
    taxed = ledger.pay(later, 300, cause=system_cause("tax"), flow_class="tax", part="tax")
    bank = [item.id for item in _disclosures(taxed) if item.screen == "bank"]
    assert bank == ["D6", "D25", "D1"]


def test_the_jobs_disclosures_follow_the_unlock_table() -> None:
    state = _started()
    assert not {"D12", "D2", "D13"} & set(_ids(_disclosures(state)))
    job = [item.id for item in _disclosures(_at(state, 3)) if item.screen == "job"]
    assert job == ["D12", "D2"]
    # The full-time job is offered in month 54, before it starts in 55.
    job = [item.id for item in _disclosures(_at(state, 54)) if item.screen == "job"]
    assert job == ["D12", "D2", "D13"]


def test_the_licence_offer_and_the_card_follow_the_unlock_table() -> None:
    state = _started()
    assert not {"D10", "D11"} & set(_ids(_disclosures(state)))
    # The moped licence is offered in month 13 (Story 8.2).
    assert not {"D10", "D11"} & set(_ids(_disclosures(_at(state, 12))))
    bank = [item.id for item in _disclosures(_at(state, 13)) if item.id in {"D10", "D11"}]
    assert bank == ["D10"]
    # The card opens in month 37 (Story 7.1), before its offer message in 39.
    assert "D11" not in _ids(_disclosures(_at(state, 36)))
    opened = [item for item in _disclosures(_at(state, 37)) if item.id in {"D10", "D11"}]
    assert [(item.id, item.screen) for item in opened] == [("D10", "bank"), ("D11", "bank")]


def test_the_card_shows_d4_from_month_37_and_the_loan_d21_and_d5_from_m_130() -> None:
    """#426: the card's and the loan's FR-18 rows open in month 37, and D4 (credit approval)
    follows D11 on the bank from then. #497: D21 (the loan) and D5 (its rate) wait for the
    loan's offer message M-130 (its row's first offer month, 49), so month 37 brings two
    notes, not four."""
    state = _started()
    assert not {"D4", "D21", "D5"} & set(_ids(_disclosures(_at(state, 36))))
    bank = [item for item in _disclosures(_at(state, 37)) if item.screen == "bank"]
    assert [item.id for item in bank][-2:] == ["D11", "D4"]
    assert not {"D21", "D5"} & set(_ids(bank))
    assert not {"D21", "D5"} & set(_ids(_disclosures(_at(state, 48))))
    offered = [item for item in _disclosures(_at(state, 49)) if item.screen == "bank"]
    assert [item.id for item in offered][-4:] == ["D11", "D4", "D21", "D5"]
    assert [item.text for item in offered][-3:] == [
        "Forenklet D4.",
        "Forenklet D21.",
        "Forenklet D5.",
    ]
    assert not [item for item in _disclosures(_at(state, 37)) if item.id == "D20"]


LOAN_NOTES = {"D4", "D21", "D5"}


def test_a_loan_taken_before_m_130_shows_d21_and_d5() -> None:
    """#497: a consumer loan taken from the bank in months 37-48 runs before M-130 is due;
    while it runs (`has_consumer_loan`) the bank shows D21 and D5 with it."""
    borrower = _disclosure_kernel(has_consumer_loan=True)
    bank = [i for i in _ids(_disclosures(_at(_started(), 40), borrower)) if i in LOAN_NOTES]
    assert bank == ["D4", "D21", "D5"]


def _moped(state: Any, month: int, option: int) -> tuple[Any, int]:
    """A moped buy (option 0) or sale (option 1): a choice record of kind `option`."""
    return record_choice(
        state,
        month=month,
        event_id="moped",
        event_version=1,
        option=option,
        stress=0,
        social=0,
        kind="option",
    )


def test_the_owned_moped_shows_d8_and_its_running_costs_d9_on_the_bank() -> None:
    """Story 8.3: D8 while a moped is owned (`owns_moped`); D9 while the open month has a
    running cost under a moped buy's cause: not in the buying month (only the purchase),
    from the next month on, and not for a sale's money or another choice's cost."""
    owner = _disclosure_kernel(owns_moped=True)
    state, seq = _moped(_at(_started(), 16), 16, 0)
    buy = choice_cause(seq)
    assert not {"D8", "D9"} & set(_ids(_disclosures(state)))
    bought = ledger.pay(state, 11_645, cause=buy, flow_class="out", part="purchases", row="always")
    assert [i for i in _ids(_disclosures(bought, owner)) if i in {"D8", "D9"}] == ["D8"]
    charged = ledger.pay(
        _at(bought, 17), 250, cause=buy, flow_class="out", part="costs", row="always"
    )
    shown = [item for item in _disclosures(charged, owner) if item.id in {"D8", "D9"}]
    assert [(item.id, item.screen) for item in shown] == [("D8", "bank"), ("D9", "bank")]
    # The moped's rows sit after the licence's offer and before the card's (month 37).
    later = ledger.pay(
        _at(bought, 37), 250, cause=buy, flow_class="out", part="costs", row="always"
    )
    bank = [i for i in _ids(_disclosures(later, owner)) if i in {"D10", "D8", "D9", "D11"}]
    assert bank == ["D10", "D8", "D9", "D11"]
    # A sale's record (option 1) and another choice's cost don't count as running costs.
    sold, sale = _moped(_at(bought, 40), 40, 1)
    sold = ledger.receive(sold, 8_152, cause=choice_cause(sale), flow_class="in", part="other")
    other, cost = _record(sold, 40, "E-000")
    other = ledger.pay(
        other, 100, cause=choice_cause(cost), flow_class="out", part="costs", row="always"
    )
    assert not {"D8", "D9"} & set(_ids(_disclosures(other)))


def test_a_gift_mopeds_running_costs_show_d9_too() -> None:
    """Story 8.4: a gift moped's record is option 2 on `moped`; its insurance and fuel, booked
    under its cause from the next month, show D9 like a bought moped's."""
    owner = _disclosure_kernel(owns_moped=True)
    state, seq = _moped(_at(_started(), 16), 16, 2)
    charged = ledger.pay(
        _at(state, 17), 250, cause=choice_cause(seq), flow_class="out", part="costs", row="always"
    )
    assert [i for i in _ids(_disclosures(charged, owner)) if i in {"D8", "D9"}] == ["D8", "D9"]


# --- D7: a family loan runs (#419) ----------------------------------------------------------


def test_a_running_family_loan_shows_d7_on_the_bank_after_the_loans() -> None:
    """D7 while `credit`'s fact `has_family_loan` is true, on the bank, after D5 (the
    consumer loan's rate), with its `d7` text; none without a loan."""
    lender = _disclosure_kernel(has_family_loan=True)
    assert "D7" not in _ids(_disclosures(_at(_started(), 16)))
    shown = [item for item in _disclosures(_at(_started(), 16), lender) if item.id == "D7"]
    assert [(item.screen, item.title, item.text, item.seen) for item in shown] == [
        ("bank", "Tittel D7", "Forenklet D7.", False)
    ]
    later = [i for i in _ids(_disclosures(_at(_started(), 49), lender)) if i in {"D5", "D7"}]
    assert later == ["D5", "D7"]
    seen = _disclosures(_at(_started(), 16), lender, seen=frozenset({"D7"}))
    assert [item.seen for item in seen if item.id == "D7"] == [True]


# --- D20: the crisis step offers the payment plan (#426) --------------------------------------

CRISIS = crisis_content_set()
OFFERED = _disclosure_kernel(payment_plan_offered=True)


def _crisis(month: int = 45, *, card: int = 4000, event: str = "E-131") -> Any:
    """`month` open with the crisis event `event` stored for it and the card owing `card`."""
    state = _at(_started(), month)
    book = section(state, LedgerSection)
    state = with_section(state, book.model_copy(update={"card": ledger.Balance(amount=card)}))
    return with_section(
        state, SelectionSection(month=month, crisis=StoredItem(id=event, version=1))
    )


def test_the_crisis_step_offering_the_plan_shows_d20_on_the_crisis_screen() -> None:
    items = [item for item in _disclosures(_crisis(), OFFERED, content=CRISIS) if item.id == "D20"]
    assert [(item.id, item.screen, item.text) for item in items] == [
        ("D20", "crisis", "Forenklet D20.")
    ]


def _without_plan_text() -> ContentSet:
    raw = crisis_event("E-131", "missed_minimum")
    del raw["engine_options"]["payment_plan"]
    return crisis_content_set({**CRISIS_EVENTS, "E-131": raw})


# #498: D20 reads `credit`'s fact for the engine's part (an open crisis, a card that owes, no
# plan, the first instalment by month 60; `tests/test_crisis_month.py` checks it agrees with
# the step) and the stored event's text for content's part.
@pytest.mark.parametrize(
    ("state", "kernel", "content"),
    [
        # `credit` doesn't offer the plan (card 0, a plan runs, month 60 or no open crisis).
        (lambda: _crisis(), _disclosure_kernel(), CRISIS),
        # The event has no text for the plan.
        (lambda: _crisis(), OFFERED, _without_plan_text()),
        # The fact says offered, but no event is stored for this month.
        (lambda: _at(_started(), 45), OFFERED, CRISIS),
    ],
    ids=["not-offered", "no-text", "no-event"],
)
def test_no_plan_offer_no_d20(state: Any, kernel: Kernel, content: ContentSet) -> None:
    assert "D20" not in _ids(_disclosures(state(), kernel, content=content))


def test_the_ending_shows_d15_and_a_finished_life_drops_the_first_session() -> None:
    state = _status(_started(), "completed")
    ids = _ids(_disclosures(state))
    assert "D15" in ids
    assert not {"D17", "D26"} & set(ids)
    ended = _ids(_disclosures(_status(_started(), "ended")))
    assert "D15" not in ended


def test_the_trigger_table_lists_each_disclosure_once_on_one_of_seven_screens() -> None:
    ids = [id for id, _, _ in TRIGGERS]
    assert len(ids) == len(set(ids))
    assert {screen for _, screen, _ in TRIGGERS} == {
        "hub",
        "plan",
        "bank",
        "job",
        "recap",
        "ending",
        "crisis",
    }
    # Every disclosure has its row: D7 (family loans) was the last (#419).
    assert set(ids) == {f"D{n}" for n in range(1, 27)}
