"""The card warning on the real kernel (Story 7.6, FR-31, FR-46a, FR-46c, NFR-7): it is the
month's event in a quiet month and in an active one, keeps the month from closing until it
is answered, pushes a due follow-up out, drops the waiting ones when it takes month 60,
refuses `life`'s event choice, never starts a crisis, and its record is safe for the
slices that read every choice record (the ending's ranking, the views).

A slice's own tests can't import another slice, so these run here on the full kernel and
the engine fixtures' content. The card is prepared as taken in month 37 (as in
`test_card_use.py`) and the months are set on the state directly; month 40 is April
(active), 41 May (quiet), 43 July (active).
"""

import uuid
from typing import Any

import pytest

from app.features.credit.engine.section import Card, CardPayment, CreditSection
from app.features.credit.engine.warning import WARNING_ID, AnswerCardWarningAction, open_warning
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction, month_event
from app.features.life.engine.gift import GiftChoiceAction
from app.features.year.engine.choices import _entries, ending_choices
from app.registry import build_kernel
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.content_model import ContentIdMissing, ContentSet
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.follow_ups import FollowUpsSection, ScheduledFollowUp
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import SelectionSection, open_event
from app.shared.engine.state import LAST_MONTH, GameCore, new_state, section, with_section
from app.shared.engine.triggers import TriggersSection
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import (
    FOLLOW_UP_PAIR,
    config,
    content_set,
    library,
    with_event,
)

SEED = 424242
KERNEL = build_kernel()


def _apply(state: Any, action: Any) -> Any:
    return apply(state, action, content_set(), SEED, KERNEL)


def _view(state: Any) -> Any:
    return view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _balance(amount: int, cause: str = "system:wage") -> Balance:
    return Balance(amount=amount, parts={cause: amount} if amount > 0 else {})


def _with_card(month: int, *, current: int, owed: int, mode: str = "full") -> Any:
    """Past the setup in `month`, with no event open, a card taken in month 37 that owes
    `owed` on the payment choice `mode`, and `current` kroner on the current account."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = state.model_copy(update={"draws": DrawStore(values={f"1:{pengegave_key()}": 1000})})
    state = _apply(state, StartAction(type="start", life_goal="save_big", library_version="v1"))
    state = _apply(state, AvatarChoiceAction(type="avatar_choice", look="look-1"))
    state = _apply(state, GiftChoiceAction(type="gift_choice", option=0))
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    state = with_section(
        state,
        book.model_copy(
            update={
                "month": month,
                "current": _balance(current),
                "savings": _balance(0),
                "card": _balance(owed, "system:spending"),
                "entries": [],
            }
        ),
    )
    card = Card(taken_month=37, limit=10000, payment=CardPayment(mode=mode), choice_seq=1)  # type: ignore[arg-type]
    return with_section(state, CreditSection(card=card))


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return _apply(state, action)


def _answer(option: str) -> AnswerCardWarningAction:
    return AnswerCardWarningAction(type="answer_card_warning", option=option)  # type: ignore[arg-type]


def _refused(state: Any, action: Any) -> str:
    with pytest.raises(ActionRefused) as refused:
        _apply(state, action)
    return refused.value.code


def _warned(month: int, **kwargs: Any) -> Any:
    """`month` + 1 opened with the bill not paid in full: 6 000 kr owed on the whole bill
    with 4 000 kr there (worked example 7, less the month's own costs)."""
    return _continue(_with_card(month, current=4000, owed=6000, **kwargs))


def test_the_warning_makes_a_quiet_month_active() -> None:
    state = _warned(40)
    assert section(state, GameCore).current_month == 41
    stored = open_event(state)
    assert stored is not None and stored.id == WARNING_ID
    shown = _view(state)
    assert shown.pending == "event"
    # `life`'s event part is null: the warning is `credit`'s.
    assert shown.event is None
    warning = shown.credit.card.warning
    assert warning is not None and warning.reason == "couldnt"
    assert [option.option for option in warning.options] == ["ask_family", "nothing"]
    # The month's interest was charged before it, and the next bill comes after it.
    assert section(state, CreditSection).bills[-1].interest > 0


def test_continue_waits_for_the_answer_and_the_answer_lets_it_go() -> None:
    state = _warned(40)
    assert _refused(state, ContinueAction(type="continue", plan_version=0)) in (
        "cannot_continue",
        "stale_plan",
    )
    plan = section(state, GameCore).plan_version
    assert _refused(state, ContinueAction(type="continue", plan_version=plan)) == (
        "cannot_continue"
    )
    # `life`'s event choice doesn't answer it.
    assert _refused(state, EventChoiceAction(type="event_choice", option=0)) == "wrong_step"
    answered = _apply(state, _answer("nothing"))
    assert _view(answered).pending == "none"
    assert _view(answered).credit.card.warning is None
    after = _continue(answered)
    assert section(after, GameCore).current_month == 42
    assert cause_link_errors(after) == []


def test_the_warning_takes_an_active_month_before_the_drawn_event() -> None:
    state = _warned(42)
    assert section(state, GameCore).current_month == 43
    selection = section(state, SelectionSection)
    assert selection.event is not None and selection.event.id == WARNING_ID
    # Without the warning the same month draws a regular event.
    plain = section(_continue(_with_card(42, current=4000, owed=0)), SelectionSection)
    assert plain.event is not None and plain.event.id != WARNING_ID


def test_a_due_follow_up_is_pushed_out_and_month_60_drops_the_waiting_ones() -> None:
    waiting = ScheduledFollowUp(id="E-999", version=1, opener="E-998", opened=40, due=43)
    state = _with_card(42, current=4000, owed=6000)
    state = with_section(state, FollowUpsSection(items=[waiting]))
    after = _continue(state)
    assert open_event(after) is not None and open_event(after).id == WARNING_ID  # type: ignore[union-attr]
    assert section(after, FollowUpsSection).items[0].status == "waiting"
    # The warning takes month 60: the follow-ups still waiting are dropped. A due one gets
    # the reason `take_follow_up` would have found (E-999 isn't in the library: `no_fit`),
    # one not yet due `no_month`.
    later = ScheduledFollowUp(id="E-997", version=1, opener="E-996", opened=58, due=62)
    state = _with_card(LAST_MONTH - 1, current=4000, owed=6000)
    state = with_section(state, FollowUpsSection(items=[waiting, later]))
    after = _continue(state)
    assert section(after, GameCore).current_month == LAST_MONTH
    assert open_event(after) is not None
    dropped = [
        (item.id, item.status, item.reason, item.month)
        for item in section(after, FollowUpsSection).items
    ]
    assert dropped == [
        ("E-999", "dropped", "no_fit", LAST_MONTH),
        ("E-997", "dropped", "no_month", LAST_MONTH),
    ]


def test_a_follow_up_opened_in_month_59_is_recorded_dropped_when_the_warning_takes_60() -> None:
    """The step still schedules the month's new follow-ups when the warning takes the month
    (FR-46c), so month 60 records the one an opener in month 59 set up as dropped (FR-58's
    report). Then the warning is answered without «pay the whole bill» (no next bill), and
    continue ends the life."""
    paired = ContentSet(
        configs={"v1": config()}, libraries={"v1": library(extra_events=FOLLOW_UP_PAIR)}
    )

    def play(state: Any, action: Any) -> Any:
        return apply(state, action, paired, SEED, KERNEL)

    def shown(state: Any) -> Any:
        return view(state, paired, KERNEL, nickname="Ola", start_versions=("v1", "v1"))

    state = _with_card(LAST_MONTH - 1, current=4000, owed=6000)
    state = with_event(state, "E-010")
    state = play(state, EventChoiceAction(type="event_choice", option=0))
    plan = section(state, GameCore).plan_version
    after = play(state, ContinueAction(type="continue", plan_version=plan))
    assert section(after, GameCore).current_month == LAST_MONTH
    assert open_event(after) is not None and open_event(after).id == WARNING_ID  # type: ignore[union-attr]
    items = section(after, FollowUpsSection).items
    assert [(item.id, item.opener, item.opened) for item in items] == [
        ("E-011", "E-010", LAST_MONTH - 1)
    ]
    assert (items[0].status, items[0].reason, items[0].month) == (
        "dropped",
        "no_month",
        LAST_MONTH,
    )
    warning = shown(after).credit.card.warning
    assert warning is not None
    assert "pay_full" not in [option.option for option in warning.options]
    answered = play(after, _answer("nothing"))
    assert shown(answered).pending == "none"
    plan = section(answered, GameCore).plan_version
    ended = play(answered, ContinueAction(type="continue", plan_version=plan))
    assert section(ended, GameCore).current_month == LAST_MONTH
    assert shown(ended).pending != "event"


def test_the_warning_never_starts_a_crisis() -> None:
    state = _apply(_warned(40), _answer("nothing"))
    facts_before = merged_facts(state, KERNEL)
    after = _continue(state)
    latest = section(after, TriggersSection).latest
    assert latest is not None and latest.month == 41
    # The bill never takes the current account below 0, and the warning adds no trigger.
    assert latest.true == ()
    assert "card_warning" not in facts_before


def test_the_answer_is_safe_for_every_reader_of_the_choice_records() -> None:
    state = _apply(_warned(40), _answer("nothing"))
    # Every view part builds (explain, phone, year, money read the records).
    shown = _view(state)
    assert shown.pending == "none"
    # The ending's ranking never picks it: 0 kr and no wellbeing.
    facts = merged_facts(state, KERNEL)
    library = content_set().libraries["v1"]
    for hollow in (False, True):
        choices = ending_choices(
            state, library, config(), facts, KERNEL.effects, "Ola", hollow=hollow
        )
        assert all(choice.title for choice in choices)
    # `year` leaves the record out of what it ranks: no library event to read.
    entries, _ = _entries(state, None)
    assert all(record.event_id != WARNING_ID for entry in entries for record in entry.records)


def test_the_answer_waits_while_a_library_event_is_open() -> None:
    """A month whose event is a library event answers it with `event_choice`: the card
    warning's answer is the wrong step, not «already chosen»."""
    state = with_event(_with_card(41, current=4000, owed=0), "E-006")
    assert _refused(state, _answer("nothing")) == "wrong_step"


def test_only_the_card_warning_is_a_month_event_outside_the_library() -> None:
    """`life` reads the card warning's id as «not mine»; any other id missing from the
    pinned library still fails loudly instead of locking the month."""
    library_v1 = content_set().libraries["v1"]
    state = _with_card(41, current=4000, owed=0)
    assert month_event(with_event(state, WARNING_ID), library_v1) is None
    with pytest.raises(ContentIdMissing):
        month_event(with_event(state, "E-404"), library_v1)


def test_an_open_warning_without_its_bill_fails_loudly() -> None:
    state = _warned(40)
    credit = section(state, CreditSection)
    broken = with_section(state, credit.model_copy(update={"bills": ()}))
    with pytest.raises(ValueError, match="no card bill"):
        open_warning(broken)
