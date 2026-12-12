"""`records.updated`, the pure part of the records hook (FR-50, Story 10.1): the cases the
API can't reach yet (a new life, Story 4.6; the switch turned on mid-life), the gap rules,
and the month plan and invitation counts of CM-4 (#299)."""

import uuid
from datetime import UTC, date, datetime, timedelta

from pydantic import BaseModel

from app.features.playtest.records import (
    PlaythroughEntry,
    Record,
    activity_months,
    game_year,
    updated,
)
from app.shared.engine.choices import ACTIVITY_CHOICE, record_choice
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.results import append_result
from app.shared.engine.state import GameCore, new_state, section, with_section

# The kernel alone: a slice test never imports the registry (AD-21).
KERNEL = KernelBuilder().build()
T0 = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
DAY = date(2026, 12, 8)


def state(
    month: int = 1,
    status: str = "active",
    playthrough_id: uuid.UUID | None = None,
    plan_version: int = 0,
) -> BaseModel:
    base = new_state(
        KERNEL,
        playthrough_id=playthrough_id or uuid.uuid4(),
        config_version="c",
        library_version="l",
    )
    core = section(base, GameCore).model_copy(
        update={"current_month": month, "status": status, "plan_version": plan_version}
    )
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
    # The CM-4 counts are read from the state (#299), so a mid-life entry gets them too.
    counts = dict.fromkeys(
        (
            "months_with_activities",
            "months_activities_changed",
            "invitations_received",
            "invitations_applied",
            "plan_seconds",
            "months_planned",
        ),
        0,
    )
    assert new.playthroughs == (
        PlaythroughEntry(started=None, highest_month=5, goal="save_big", **counts),
    )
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


# --- the month plan and the invitations (CM-4, #299) ----------------------------------------


def _same(base: BaseModel, month: int, plan_version: int = 0) -> BaseModel:
    """`base`'s playthrough in `month` at `plan_version`."""
    core = section(base, GameCore).model_copy(
        update={"current_month": month, "plan_version": plan_version}
    )
    return with_section(base, core)


def _lived(base: BaseModel, *months: tuple[int, str]) -> BaseModel:
    """`base` with an applied activity record (kind `activity`) per (month, activity)."""
    for month, activity in months:
        base = record_choice(
            base,
            month=month,
            event_id=activity,
            event_version=1,
            option=1,
            stress=0,
            social=4,
            kind=ACTIVITY_CHOICE,
            activity_kind="friends",
        )[0]
    return base


def test_plan_time_runs_from_the_first_plan_change_to_the_continue() -> None:
    """An event choice, then place at t1, remove at t1 + 2 min, continue at t1 + 5 min: the
    time before the first change isn't planning, the rest is, and the month is planned."""
    month = 3
    t1 = T0 + timedelta(minutes=4)
    opened = state(month)
    record = apply(None, None, opened, T0)
    chose = apply(record, opened, _same(opened, month), T0 + timedelta(minutes=1))
    placed = apply(chose, _same(opened, month), _same(opened, month, 1), t1)
    assert (placed.playthroughs[0].plan_seconds, placed.playthroughs[0].months_planned) == (0, 1)
    removed = apply(
        placed, _same(opened, month, 1), _same(opened, month, 2), t1 + timedelta(minutes=2)
    )
    continued = apply(
        removed, _same(opened, month, 2), _same(opened, month + 1), t1 + timedelta(minutes=5)
    )
    entry = continued.playthroughs[0]
    assert (entry.plan_seconds, entry.months_planned) == (300, 1)
    # The next month isn't planned until its plan changes: its continue adds nothing.
    later = apply(
        continued,
        _same(opened, month + 1),
        _same(opened, month + 2),
        t1 + timedelta(minutes=6),
    )
    assert (later.playthroughs[0].plan_seconds, later.playthroughs[0].months_planned) == (300, 1)


def test_a_break_while_planning_is_not_plan_time() -> None:
    month = 3
    opened = state(month)
    record = apply(None, None, opened, T0)
    placed = apply(record, _same(opened, month), _same(opened, month, 1), T0)
    away = apply(
        placed,
        _same(opened, month, 1),
        _same(opened, month, 2),
        T0 + timedelta(minutes=10, seconds=1),
    )
    back = apply(
        away,
        _same(opened, month, 2),
        _same(opened, month + 1),
        T0 + timedelta(minutes=12, seconds=1),
    )
    entry = back.playthroughs[0]
    assert (entry.plan_seconds, entry.months_planned) == (120, 1)


def test_a_continue_with_no_plan_change_is_no_plan_time() -> None:
    month = 3
    opened = state(month)
    record = apply(None, None, opened, T0)
    continued = apply(
        record, _same(opened, month), _same(opened, month + 1), T0 + timedelta(minutes=2)
    )
    entry = continued.playthroughs[0]
    assert (entry.plan_seconds, entry.months_planned) == (0, 0)


def test_the_activity_months_count_the_lived_months_and_the_changes() -> None:
    """Months 1 {A}, 2 {A}, 3 {}, 4 {B}, month 5 open: three months with activities, and
    three that differ from the month before (1 against an empty month 0, 3 and 4)."""
    lived = _lived(state(5), (1, "A-001"), (2, "A-001"), (4, "A-005"))
    assert activity_months(lived) == (3, 3)
    entry = apply(None, None, lived, T0).playthroughs[0]
    assert (entry.months_with_activities, entry.months_activities_changed) == (3, 3)
    # The evening order and a second activity count as a change only when the set changes.
    same_set = _lived(state(3), (1, "A-001"), (1, "A-005"), (2, "A-005"), (2, "A-001"))
    assert activity_months(same_set) == (2, 1)
    # Two empty months don't differ; the open month isn't lived, month 60 is once completed.
    assert activity_months(state(4)) == (0, 0)
    assert activity_months(_lived(state(60, "completed"), (60, "A-001"))) == (1, 1)


def test_the_invitation_counts_are_works_facts_after_the_action() -> None:
    opened = state(5)
    new = updated(
        None,
        created_at=T0,
        before=None,
        after=opened,
        goal="save_big",
        now=T0,
        day=DAY,
        invitations_received=3,
        invitations_applied=1,
    )
    entry = new.playthroughs[0]
    assert (entry.invitations_received, entry.invitations_applied) == (3, 1)


def test_an_entry_stored_before_299_validates_and_is_filled_by_its_next_action() -> None:
    stored = {"started": "first", "highest_month": 4, "completed": False, "goal": "save_big"}
    entry = PlaythroughEntry.model_validate(stored)
    assert (
        entry.months_with_activities,
        entry.months_activities_changed,
        entry.invitations_received,
        entry.invitations_applied,
        entry.plan_seconds,
        entry.months_planned,
    ) == (None,) * 6
    old = Record(playthroughs=(entry,), last_month=4, last_action_at=T0)
    after = _lived(state(4), (1, "A-001"), (3, "A-001"))
    later = apply(old, after, after, T0 + timedelta(minutes=1)).playthroughs[0]
    # The counts from the state cover the whole playthrough; the plan time starts now.
    assert (later.months_with_activities, later.months_activities_changed) == (2, 3)
    assert (later.plan_seconds, later.months_planned) == (0, 0)


def test_a_month_first_seen_with_its_plan_changed_counts_once_its_seen() -> None:
    """The month's first change came before the hook saw it (an entry from before #299, or
    the switch turned on): the next action counts the month, and only the gaps after it
    are plan time, so plan seconds never come without a planned month."""
    month = 3
    opened = state(month)
    stored = {"started": "first", "highest_month": month, "completed": False}
    old = Record(
        playthroughs=(PlaythroughEntry.model_validate(stored),),
        last_month=month,
        last_action_at=T0,
    )
    seen = apply(old, _same(opened, month, 1), _same(opened, month, 2), T0 + timedelta(minutes=1))
    assert (seen.playthroughs[0].plan_seconds, seen.playthroughs[0].months_planned) == (0, 1)
    continued = apply(
        seen, _same(opened, month, 2), _same(opened, month + 1), T0 + timedelta(minutes=3)
    )
    entry = continued.playthroughs[0]
    assert (entry.plan_seconds, entry.months_planned) == (120, 1)
    # The switch turned on mid-month with the plan already changed: the same.
    fresh = apply(None, _same(opened, month, 1), _same(opened, month, 2), T0)
    assert (fresh.playthroughs[0].plan_seconds, fresh.playthroughs[0].months_planned) == (0, 1)


def test_a_first_change_the_hook_missed_after_a_recorded_action_still_counts_the_month() -> None:
    """Review of PR #520: an event choice recorded in month 3 (`plan_version` 0), the place
    taken while the switch was off (or the account marked a test account), then a remove
    with the switch on again: the remove counts the month, and only later gaps are plan
    time."""
    month = 3
    opened = state(month)
    record = apply(None, None, opened, T0)
    chose = apply(record, _same(opened, month), _same(opened, month), T0 + timedelta(minutes=1))
    # The place (`plan_version` 0 to 1) is never recorded.
    removed = apply(
        chose, _same(opened, month, 1), _same(opened, month, 2), T0 + timedelta(minutes=3)
    )
    entry = removed.playthroughs[0]
    assert (entry.plan_seconds, entry.months_planned, entry.planned_month) == (0, 1, month)
    continued = apply(
        removed, _same(opened, month, 2), _same(opened, month + 1), T0 + timedelta(minutes=4)
    )
    entry = continued.playthroughs[0]
    assert (entry.plan_seconds, entry.months_planned) == (60, 1)
    # The next month's first change counts it too.
    placed = apply(
        continued,
        _same(opened, month + 1),
        _same(opened, month + 1, 1),
        T0 + timedelta(minutes=5),
    )
    entry = placed.playthroughs[0]
    assert (entry.plan_seconds, entry.months_planned, entry.planned_month) == (60, 2, month + 1)


def test_a_new_life_starts_its_counts_at_zero_and_the_old_entry_keeps_its_own() -> None:
    month = 3
    opened = _lived(state(month), (1, "A-001"))
    record = apply(None, None, opened, T0)
    placed = apply(record, _same(opened, month), _same(opened, month, 1), T0)
    planned = apply(
        placed, _same(opened, month, 1), _same(opened, month, 2), T0 + timedelta(minutes=1)
    )
    ended = state(month, "ended", playthrough_id=section(opened, GameCore).playthrough_id)
    again = apply(planned, ended, state(1), T0 + timedelta(minutes=2))
    old, new = again.playthroughs
    assert (old.months_with_activities, old.plan_seconds, old.months_planned) == (1, 60, 1)
    assert (
        new.months_with_activities,
        new.months_activities_changed,
        new.invitations_received,
        new.invitations_applied,
        new.plan_seconds,
        new.months_planned,
    ) == (0, 0, 0, 0, 0, 0)
