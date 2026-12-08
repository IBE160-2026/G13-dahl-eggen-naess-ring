"""`records.updated`, the pure part of the records hook (FR-50, Story 10.1): the cases the
API can't reach yet (a new life, Story 4.6; the switch turned on mid-life) and the
gap rules."""

import uuid
from datetime import UTC, date, datetime, timedelta

from pydantic import BaseModel

from app.features.playtest.records import PlaythroughEntry, Record, game_year, updated
from app.shared.engine.kernel import KernelBuilder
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
    ended = state(60, "completed")
    active = state(30)
    for before, kind in ((ended, "play_again"), (active, "start_over")):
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
