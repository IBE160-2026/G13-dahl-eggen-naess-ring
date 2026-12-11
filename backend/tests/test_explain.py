"""«Hvorfor?» (FR-36, FR-38, Story 9.1) and «Tidligere valg» (FR-37, Story 9.2) on the
real kernel, played through the pipeline: the `explain` part has one explanation for every
result and every bank row, under the same ids, and every choice it names is in the
playthrough (F10). The slice's own matrix is `app/features/explain/tests/test_explain.py`.
"""

import uuid
from typing import Any

import pytest

from app.features.explain.engine.view import _Texts, explain_entry
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.money.engine.transfer import TransferAction
from app.features.work.engine.plan import PlaceActivityAction
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.format import NBSP, format_month
from app.shared.engine.kernel import Kernel
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply, apply_plan
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set, with_event
from tests.content_fixtures import EFFECTS

SEED = 424242


@pytest.fixture
def kernel() -> Kernel:
    return build_kernel()


def _past_gift(kernel: Kernel, option: int = 0) -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 20000}))
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    state = apply(state, start, content_set(), SEED, kernel)
    for action in (
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        GiftChoiceAction(type="gift_choice", option=option),
    ):
        state = apply(state, action, content_set(), SEED, kernel)
    return state


def _view(kernel: Kernel, state: Any) -> Any:
    return view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))


def _ids_match(shown: Any) -> None:
    """One explanation per result and per bank row, under the same ids and in the same
    order: the bank lists the month's entries newest first, `explain` oldest first."""
    assert [r.result_id for r in shown.explain.results] == [r.id for r in shown.results]
    explained = [entry.entry_id for entry in shown.explain.entries]
    assert [row.id for row in shown.bank.entries] == explained[::-1]


def test_the_gift_result_and_its_rows_are_explained(kernel: Kernel) -> None:
    state = _past_gift(kernel)
    shown = _view(kernel, state)
    _ids_match(shown)
    (result,) = shown.explain.results
    assert [(line.text, line.amount) for line in result.lines] == [
        ("I januar: «Spar alt».", None),
        ("Bruk", -20000),
        ("Spar", 20000),
        ("Valget endret trivselen.", None),
    ]
    assert result.lines[2].amount_text == f"+20{NBSP}000{NBSP}kr"
    rows = {entry.entry_id: entry.lines for entry in shown.explain.entries}
    assert rows["1-1"][0].text == "Regel system.pengegave."
    assert rows["1-2"][0].text == "I januar: «Spar alt»."


def test_next_months_interest_traces_back_to_the_gift_choice(kernel: Kernel) -> None:
    state = _past_gift(kernel)
    version = section(state, GameCore).plan_version
    state = apply(
        state, ContinueAction(type="continue", plan_version=version), content_set(), SEED, kernel
    )
    assert section(state, GameCore).current_month == 2
    assert cause_link_errors(state) == []
    book = section(state, LedgerSection)
    interest = [i for i, e in enumerate(book.entries) if e.flow_class == "interest"]
    assert len(interest) == 1
    entry = book.entries[interest[0]]
    assert entry.shares == {"choice:1": entry.amount}
    shown = _view(kernel, state)
    _ids_match(shown)
    lines = shown.explain.entries[interest[0]].lines
    assert lines[0].text == f"Regel 2,87{NBSP}%."
    assert [(line.text, line.amount) for line in lines[1:]] == [
        ("I januar: «Spar alt».", entry.amount)
    ]


def test_gift_money_left_after_a_purchase_holds_its_share_by_a_short_label(
    kernel: Kernel,
) -> None:
    # Gaming-PC (18 495 kr) of a 20 000 kr gift: the 1 505 kr left keeps the pengegave's
    # cause. Moved to savings in the bank with its causes, it holds next month's interest,
    # whose share line reads the rule's short label, not its whole sentence.
    state = _past_gift(kernel, option=6)
    action = TransferAction(type="transfer", source="current", amount=1505)
    state = apply(state, action, content_set(), SEED, kernel)
    version = section(state, GameCore).plan_version
    state = apply(
        state, ContinueAction(type="continue", plan_version=version), content_set(), SEED, kernel
    )
    assert cause_link_errors(state) == []
    book = section(state, LedgerSection)
    (index,) = [i for i, e in enumerate(book.entries) if e.flow_class == "interest"]
    entry = book.entries[index]
    assert entry.shares == {"system:pengegave": entry.amount}
    shown = _view(kernel, state)
    _ids_match(shown)
    assert [(line.text, line.amount) for line in shown.explain.entries[index].lines] == [
        (f"Regel 2,87{NBSP}%.", None),
        ("Andel share.pengegave.", entry.amount),
    ]


def test_a_transfer_row_is_explained_by_its_rule(kernel: Kernel) -> None:
    state = _past_gift(kernel)
    action = TransferAction(type="transfer", source="savings", amount=500)
    state = apply(state, action, content_set(), SEED, kernel)
    shown = _view(kernel, state)
    _ids_match(shown)
    newest = shown.bank.entries[0]
    rows = {entry.entry_id: entry.lines for entry in shown.explain.entries}
    assert [line.text for line in rows[newest.id]] == ["Regel system.transfer."]


def test_an_applied_activity_is_its_choice_and_last_months_evening_row(kernel: Kernel) -> None:
    """Story 6.2's first acceptance criterion on v1: «Kafé med en venn» planned with 500 kr.
    The step's `out/activities` entry is booked under its `activity` record's cause, whose
    «Hvorfor?» line names the activity; next month's «Hva gikk pengene til?» lists the
    evening as «Kveldene i <måned>» with −129 kr."""
    real = load_content(CONTENT_ROOT, EFFECTS)
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 500}))
    for action in (
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = apply(state, action, real, SEED, kernel)
    book = section(state, LedgerSection)
    state = with_section(
        state,
        book.model_copy(
            update={
                "current": Balance(amount=500, parts={"system:pengegave": 500}),
                "savings": Balance(amount=0),
            }
        ),
    )
    version = section(state, GameCore).plan_version
    place = PlaceActivityAction(type="place_activity", activity="A-005", plan_version=version)
    state = apply(state, place, real, SEED, kernel)
    month = section(state, GameCore).current_month
    library, config = real.libraries["v1"], real.configs["v1"]
    name = format_month(month, open_month=month, start_year=config.figures.start_year.value)

    # The step on the view's copy, as continue runs it: the entry and its «Hvorfor?» line.
    copy = apply_plan(state, real, kernel)
    (entry,) = [e for e in section(copy, LedgerSection).entries if e.part == "activities"]
    assert (entry.flow_class, entry.amount) == ("out", 129)
    records = {r.seq: r for r in section(copy, ChoicesSection).records}
    record = records[int(entry.cause.removeprefix("choice:"))]
    assert (record.kind, record.event_id) == ("activity", "A-005")
    texts = _Texts(library, config, records, "Ola", month)
    assert explain_entry(entry, texts)[0].text == f"I {name} valgte du «Kafé med en venn»."

    state = apply(
        state,
        ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version),
        real,
        SEED,
        kernel,
    )
    shown = view(state, real, kernel, nickname="Ola", start_versions=("v1", "v1"))
    (row,) = [r for r in shown.hub.month_summary if r.id == "work.evenings"]
    assert (row.title, row.amount_text) == (f"Kveldene i {name}", f"−129{NBSP}kr")


def _continue(kernel: Kernel, state: Any) -> Any:
    version = section(state, GameCore).plan_version
    action = ContinueAction(type="continue", plan_version=version)
    return apply(state, action, content_set(), SEED, kernel)


def test_a_monthly_cost_charged_the_month_after_its_choice_has_the_note(kernel: Kernel) -> None:
    """Story 9.2: «Ta Premium» (139 kr a month) chosen in February is charged in March under
    the choice's cause; that bank row has the «Tidligere valg» note naming February, the
    choice's own result in February has none, and the bank's ids still match."""
    state = _continue(kernel, _past_gift(kernel))
    state = with_event(state, "E-001")
    choose = EventChoiceAction(type="event_choice", option=0)
    state = apply(state, choose, content_set(), SEED, kernel)
    shown = _view(kernel, state)
    assert [result.earlier for result in shown.explain.results] == [None]
    assert all(entry.earlier is None for entry in shown.explain.entries)
    (seq,) = [r.seq for r in section(state, ChoicesSection).records if r.event_id == "E-001"]

    state = _continue(kernel, state)
    assert section(state, GameCore).current_month == 3
    assert cause_link_errors(state) == []
    book = section(state, LedgerSection)
    (index,) = [i for i, e in enumerate(book.entries) if e.cause == f"choice:{seq}"]
    assert book.entries[index].amount == 139
    shown = _view(kernel, state)
    _ids_match(shown)
    notes = {entry.entry_id: entry.earlier for entry in shown.explain.entries}
    note = notes.pop(shown.explain.entries[index].entry_id)
    assert note is not None
    assert (note.label, note.text) == ("Tidligere valg", "Du valgte «Ta Premium» i februar.")
    # Every other row of March (interest, the rules) has none.
    assert all(note is None for note in notes.values())
