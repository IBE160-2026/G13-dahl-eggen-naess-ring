"""The playtest records (FR-50, AD-15, Story 10.1): one row per account, for the success
metrics in PRD §7.1, and the `testers_left` counter.

The pipeline runs these hooks only while PLAYTEST_RECORDS is on:

- `lock(session, user_id)`: the record's row lock, right after the playthrough lock
  (AD-4's order: users, sessions, playthrough, record).
- `on_action(session, user, before, after, action, now, kernel)`: after the engine step
  of every applied action, in the action's transaction. It updates the record from the
  states around the action and the server's `now`; it never reads `action_log`. A test
  account (`users.is_test`) is never recorded.

`delete_account` always runs `on_account_deleted(session, deleted)`: it deletes the
record, and adds one to `testers_left` only when that `DELETE … RETURNING` removed a row,
the switch is on, the account isn't a test account and its address is in
`tester_codes`.

What a record holds, and the metric each serves (PRD §7.1):

- `first_choice_s`: seconds from `users.created_at` to the first confirmed real choice,
  an action that adds an entry to the kernel's `results` (SM-10).
- `play_days`: the Europe/Oslo dates played on (SM-6).
- Per playthrough (`PlaythroughEntry`): how it started (`first`, `play_again` after a
  completed life, `start_over` after one ended early; SM-6, SM-8), the highest month and
  whether it was completed (SM-5, SM-3), the goal, the ending and net savings at 20
  (SM-3), and the seconds played per in-game year (SM-11, CM-5): the gap since the
  previous action counts when it is at most `SESSION_GAP` and both actions are in the
  same playthrough and game year.

Net savings at 20 (rule 13's `goals.net_savings`, Story 3.6) and the ending (the fact
`ending`, the kind `year` stores after month 60, Story 4.4) are set by the action that
completes the playthrough and kept after; earlier entries without them stay null. The month
plan, activity and invitation counts (CM-4) come with Stories 5.2, 6.1 and 6.2. Nothing
here stores a choice, game content, an email address, the nickname or a tester code
(NFR-3).
"""

import uuid
from datetime import date, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy import Date, DateTime, cast, delete, func, literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.playtest.models import PlaytestCounter, PlaytestRecord, TesterCode
from app.shared.engine.facts import merged_facts
from app.shared.engine.goals import net_savings
from app.shared.engine.kernel import DeletedUser, GameUser, Kernel
from app.shared.engine.results import result_ids
from app.shared.engine.state import GameCore, section

RECORDS = PlaytestRecord.__table__
COUNTERS = PlaytestCounter.__table__
COUNTER_ID = 1

# A longer gap between two actions is a break, not play (FR-50). A constant, not a
# setting: the hook gets no settings.
SESSION_GAP = timedelta(minutes=10)
OSLO = "Europe/Oslo"
MONTHS_PER_YEAR = 12
GAME_YEARS = 5

StartKind = Literal["first", "play_again", "start_over"]


class PlaythroughEntry(BaseModel):
    """One playthrough in a record, in the order they were started."""

    model_config = ConfigDict(frozen=True)

    # None when the record first saw the playthrough in the middle (the switch was
    # turned on after it started).
    started: StartKind | None
    highest_month: int
    completed: bool = False
    goal: str | None = None
    # Story 4.4's ending, and the net savings at 20 (Story 3.6), set when the playthrough
    # is completed.
    ending: str | None = None
    net_savings_at_20: int | None = None
    # Seconds played in each in-game year, year 1 first.
    year_seconds: tuple[int, ...] = (0,) * GAME_YEARS


class Record(BaseModel):
    """A `playtest_records` row, without its key."""

    model_config = ConfigDict(frozen=True)

    first_choice_s: int | None = None
    play_days: tuple[str, ...] = ()
    last_action_at: datetime | None = None
    last_month: int | None = None
    playthroughs: tuple[PlaythroughEntry, ...] = ()


def game_year(month: int) -> int:
    """The in-game year of `month`, 1 to 5."""
    return (month - 1) // MONTHS_PER_YEAR + 1


def _start_kind(before: BaseModel | None) -> StartKind:
    """How a new playthrough started: the account's first, again after an ending (the
    old life `completed`), or over before 20 (PRD §7.1 counts the last two apart). Story
    4.6's start replaces a `completed` or an `ended` life; an ended one was ended early, so
    it is `start_over` (an `active` one only defensively: the shell refuses that start)."""
    if before is None:
        return "first"
    if section(before, GameCore).status == "completed":
        return "play_again"
    return "start_over"


def updated(
    record: Record | None,
    *,
    created_at: datetime,
    before: BaseModel | None,
    after: BaseModel,
    goal: str | None,
    now: datetime,
    day: date,
    ending: str | None = None,
) -> Record:
    """The record after one confirmed action. Pure: `now` and its Oslo `day` come in.
    `ending` is the fact `ending` after the action, kept when the action completes the
    playthrough."""
    record = record or Record()
    after_core = section(after, GameCore)
    new_playthrough = (
        before is None or section(before, GameCore).playthrough_id != after_core.playthrough_id
    )
    # The month the action was taken in: a continue belongs to the month it closes.
    month = (
        after_core.current_month
        if before is None or new_playthrough
        else section(before, GameCore).current_month
    )

    entries = list(record.playthroughs)
    if new_playthrough:
        entries.append(PlaythroughEntry(started=_start_kind(before), highest_month=month))
    elif not entries:
        entries.append(PlaythroughEntry(started=None, highest_month=month))
    entry = entries[-1]

    year_seconds = list(entry.year_seconds)
    if (
        not new_playthrough
        and record.last_action_at is not None
        and record.last_month is not None
        and game_year(record.last_month) == game_year(month)
    ):
        gap = now - record.last_action_at
        if timedelta(0) <= gap <= SESSION_GAP:
            year_seconds[game_year(month) - 1] += round(gap.total_seconds())

    completes = not entry.completed and after_core.status == "completed"
    entries[-1] = entry.model_copy(
        update={
            "highest_month": max(entry.highest_month, after_core.current_month),
            "completed": entry.completed or completes,
            "net_savings_at_20": net_savings(after) if completes else entry.net_savings_at_20,
            "ending": ending if completes else entry.ending,
            "goal": goal if goal is not None else entry.goal,
            "year_seconds": tuple(year_seconds),
        }
    )

    # Timed only when the record saw the account's first start: a record first made later
    # (mid-life, or at a new life, with the switch turned on after) may follow unrecorded
    # choices, on its first action and every later one.
    first_choice_s = record.first_choice_s
    if first_choice_s is None and entries[0].started == "first":
        known = set() if before is None or new_playthrough else set(result_ids(before))
        if any(entry_id not in known for entry_id in result_ids(after)):
            first_choice_s = max(0, int((now - created_at).total_seconds()))

    return Record(
        first_choice_s=first_choice_s,
        play_days=tuple(sorted({*record.play_days, day.isoformat()})),
        last_action_at=now,
        last_month=month,
        playthroughs=tuple(entries),
    )


# --- the hooks -----------------------------------------------------------------------


async def lock(session: AsyncSession, user_id: uuid.UUID) -> None:
    """The account's record row, `FOR UPDATE`, after the playthrough lock (AD-4)."""
    await session.execute(
        select(RECORDS.c.account_id).where(RECORDS.c.account_id == user_id).with_for_update()
    )


async def _oslo_day(session: AsyncSession, now: datetime) -> date:
    """`now`'s date in Europe/Oslo, from Postgres's time zone data."""
    at = literal(now, DateTime(timezone=True))
    day: date = await session.scalar(select(cast(func.timezone(OSLO, at), Date)))
    return day


async def on_action(
    session: AsyncSession,
    user: GameUser,
    before: BaseModel | None,
    after: BaseModel,
    action: BaseModel,
    now: datetime,
    kernel: Kernel,
) -> None:
    """Updates the account's record after a confirmed action (AD-15). `action` itself is
    never stored."""
    if user.is_test:
        return
    row = (
        await session.execute(select(RECORDS).where(RECORDS.c.account_id == user.user_id))
    ).first()
    record = None
    if row is not None:
        record = Record(
            first_choice_s=row.first_choice_s,
            play_days=tuple(row.play_days),
            last_action_at=row.last_action_at,
            last_month=row.last_month,
            playthroughs=tuple(PlaythroughEntry.model_validate(e) for e in row.playthroughs),
        )
    facts = merged_facts(after, kernel)
    goal = facts["life_goal"]
    ending = facts["ending"]
    new = updated(
        record,
        created_at=user.created_at,
        before=before,
        after=after,
        goal=None if goal is None else str(goal),
        now=now,
        day=await _oslo_day(session, now),
        ending=None if ending is None else str(ending),
    )
    values = new.model_dump(mode="json")
    values["last_action_at"] = new.last_action_at
    upsert = insert(PlaytestRecord).values(account_id=user.user_id, **values)
    await session.execute(
        upsert.on_conflict_do_update(index_elements=[RECORDS.c.account_id], set_=values)
    )


async def on_account_deleted(session: AsyncSession, deleted: DeletedUser) -> None:
    """Deletes the record; counts the deletion in `testers_left` when the record was
    removed, the switch is on, the account isn't a test account and its address is on
    the tester list (AD-15). Nothing links the count to anyone."""
    removed = await session.scalar(
        delete(RECORDS)
        .where(RECORDS.c.account_id == deleted.user_id)
        .returning(RECORDS.c.account_id)
    )
    if removed is None or not deleted.playtest_records or deleted.is_test:
        return
    listed = await session.scalar(
        select(TesterCode.normalized_address).where(
            TesterCode.normalized_address == deleted.normalized_email
        )
    )
    if listed is None:
        return
    count = insert(PlaytestCounter).values(id=COUNTER_ID, testers_left=1)
    await session.execute(
        count.on_conflict_do_update(
            index_elements=[COUNTERS.c.id],
            set_={"testers_left": COUNTERS.c.testers_left + 1},
        )
    )
