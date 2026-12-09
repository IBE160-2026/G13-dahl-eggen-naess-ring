"""«Hvorfor?» (FR-36, FR-38, Story 9.1) on the real kernel, played through the pipeline:
the `explain` part has one explanation for every result and every bank row, under the
same ids, and every choice it names is in the playthrough (F10). The slice's own matrix
is `app/features/explain/tests/test_explain.py`.
"""

import uuid
from typing import Any

import pytest

from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.money.engine.transfer import TransferAction
from app.registry import build_kernel
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.format import NBSP
from app.shared.engine.kernel import Kernel
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set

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
