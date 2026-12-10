"""`records.updated`, the pure part of the records hook (FR-50, Story 10.1): the cases the
API can't reach yet (a new life, Story 4.6; the switch turned on mid-life) and the
gap rules."""

import uuid
from datetime import UTC, date, datetime, timedelta

from pydantic import BaseModel

from app.features.playtest.records import PlaythroughEntry, Record, game_year, updated
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.results import append_result
from app.shared.engine.state import GameCore, new_state, section, with_section

# The kernel alone: a slice test never imports the registry (AD-21).
KERNEL = KernelBuilder().build()
T0 = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
DAY = date(2026, 12, 8)


def state(
    month: int = 1, status: str = "active", playthrough_id: uuid.UUID | None = None
) -> BaseModel:
    base = new_state(
        KERNEL,
        playthrough_id=playthrough_id or uuid.uuid4(),
        config_version="c",
        library_version="l",
    )
    core = section(base, GameCore).model_copy(update={"current_month": month, "status": status})
    return with_section(base, core)


def apply(
    record: Record | None, before: BaseModel | None, after: BaseModel, now: datetime
) -> Record:
    return updated(
        record, created_at=T0, before=before, after=after, goal="save_big", now=now, day=DAY
    )


def test_game_years() -> None:
    assert [game_year(m) for m in (1, 12, 13, 24, 25, 60)] == [1, 1, 2, 2, 3, 5]


def test_a_new_life_after_an_ending_is_play_again_and_before_20_start_over() -> None:
    completed = state(60, "completed")
    ended = state(30, "ended")
    active = state(30)  # only defensively: the shell refuses a start on an active life
    for before, kind in ((completed, "play_again"), (ended, "start_over"), (active, "start_over")):
        first = apply(None, None, before, T0)
        again = apply(first, before, state(1), T0 + timedelta(minutes=1))
        assert [e.started for e in again.playthroughs] == ["first", kind]
        # A new playthrough's first action never counts the gap from the old one.
        assert again.playthroughs[-1].year_seconds == (0, 0, 0, 0, 0)


def test_a_record_first_seen_mid_life_starts_an_unknown_entry() -> None:
    after = state(5)
    before = state(5, playthrough_id=section(after, GameCore).playthrough_id)
    new = apply(None, before, after, T0)
    assert new.playthroughs == (PlaythroughEntry(started=None, highest_month=5, goal="save_big"),)
    # The choice that first makes the record mid-life may follow unrecorded ones.
    chose = append_result(
        after,
        choice=1,
        event_id="E-001",
        option=0,
        lines=[],
        current_before=0,
        current_after=0,
        savings_before=0,
        savings_after=0,
    )[0]
    assert apply(None, before, chose, T0).first_choice_s is None
    # Nor does a later choice on that record: the earlier ones are still unrecorded.
    chose_again = append_result(
        after,
        choice=2,
        event_id="E-002",
        option=0,
        lines=[],
        current_before=0,
        current_after=0,
        savings_before=0,
        savings_after=0,
    )[0]
    assert apply(new, after, chose_again, T0 + timedelta(minutes=1)).first_choice_s is None


def test_a_record_first_seen_at_a_new_life_never_times_the_first_choice() -> None:
    # The switch turned on after the old life's choices: the new life's start is not the
    # account's first, so its first choice isn't either.
    started = state(1)
    new = apply(None, state(30), started, T0)
    assert [e.started for e in new.playthroughs] == ["start_over"]
    chose = append_result(
        started,
        choice=1,
        event_id="E-001",
        option=0,
        lines=[],
        current_before=0,
        current_after=0,
        savings_before=0,
        savings_after=0,
    )[0]
    assert apply(new, started, chose, T0 + timedelta(minutes=1)).first_choice_s is None


def test_only_gaps_from_zero_to_ten_minutes_count() -> None:
    started = state(1)
    first = apply(None, None, started, T0)
    for gap, counted in (
        (timedelta(seconds=-30), 0),
        (timedelta(0), 0),
        (timedelta(minutes=10), 600),
        (timedelta(minutes=10, seconds=1), 0),
    ):
        later = apply(first, started, started, T0 + gap)
        assert later.playthroughs[0].year_seconds == (counted, 0, 0, 0, 0), gap
        assert later.last_action_at == T0 + gap


def test_later_play_keeps_the_goal_and_the_highest_month() -> None:
    started = state(1)
    first = apply(None, None, started, T0)
    playthrough_id = section(started, GameCore).playthrough_id
    later = updated(
        first,
        created_at=T0,
        before=state(14, playthrough_id=playthrough_id),
        after=state(15, playthrough_id=playthrough_id),
        goal=None,
        now=T0,
        day=DAY,
    )
    (entry,) = later.playthroughs
    assert (entry.goal, entry.highest_month, later.last_month) == ("save_big", 15, 14)


def _with_money(base: BaseModel, *, current: int, savings: int, bsu: int) -> BaseModel:
    book = section(base, LedgerSection)
    return with_section(
        base,
        book.model_copy(
            update={
                "current": Balance(amount=current),
                "savings": Balance(amount=savings),
                "bsu": Balance(amount=bsu),
            }
        ),
    )


def test_the_action_that_completes_the_life_records_net_savings_at_20() -> None:
    """#299 (Story 3.6): rule 13's net savings, current + savings + BSU, set once by the
    action that completes the playthrough and kept after."""
    playthrough_id = uuid.uuid4()
    last = _with_money(
        state(60, playthrough_id=playthrough_id), current=1_000, savings=40_000, bsu=9_000
    )
    first = apply(None, None, last, T0)
    assert first.playthroughs[0].net_savings_at_20 is None
    done = _with_money(
        state(60, "completed", playthrough_id=playthrough_id),
        current=1_000,
        savings=40_000,
        bsu=9_000,
    )
    completed = apply(first, last, done, T0 + timedelta(minutes=1))
    assert completed.playthroughs[0].net_savings_at_20 == 50_000
    # A later action on the completed life keeps it, even if balances read differently.
    other = _with_money(done, current=0, savings=0, bsu=0)
    again = apply(completed, done, other, T0 + timedelta(minutes=2))
    assert again.playthroughs[0].net_savings_at_20 == 50_000


def test_an_entry_stored_before_3_6_validates_without_net_savings() -> None:
    stored = {"started": "first", "highest_month": 12, "completed": False, "goal": "save_big"}
    entry = PlaythroughEntry.model_validate(stored)
    assert entry.net_savings_at_20 is None
    # A completed entry stored before 3.6 keeps null: only the completing action sets it.
    old = PlaythroughEntry.model_validate({**stored, "highest_month": 60, "completed": True})
    record = Record(playthroughs=(old,), last_month=60, last_action_at=T0)
    playthrough_id = uuid.uuid4()
    after = state(60, "completed", playthrough_id=playthrough_id)
    later = apply(record, after, after, T0 + timedelta(minutes=1))
    assert later.playthroughs[0].net_savings_at_20 is None


def test_the_action_that_completes_the_life_records_the_ending() -> None:
    """#299 (Story 4.4): the fact `ending` after the completing action, kept after."""
    playthrough_id = uuid.uuid4()
    last = state(60, playthrough_id=playthrough_id)
    first = updated(None, created_at=T0, before=None, after=last, goal="save_big", now=T0, day=DAY)
    assert first.playthroughs[0].ending is None
    done = state(60, "completed", playthrough_id=playthrough_id)
    completed = updated(
        first,
        created_at=T0,
        before=last,
        after=done,
        goal="save_big",
        now=T0 + timedelta(minutes=1),
        day=DAY,
        ending="hollow_win",
    )
    assert completed.playthroughs[0].ending == "hollow_win"
    # A later action keeps it; an action that doesn't complete never sets it.
    again = updated(
        completed,
        created_at=T0,
        before=done,
        after=done,
        goal="save_big",
        now=T0 + timedelta(minutes=2),
        day=DAY,
        ending="loss",
    )
    assert again.playthroughs[0].ending == "hollow_win"
    active = updated(
        None,
        created_at=T0,
        before=None,
        after=last,
        goal="save_big",
        now=T0,
        day=DAY,
        ending="loss",
    )
    assert active.playthroughs[0].ending is None
