"""The playtest records and `testers_left` through the real app on Postgres (FR-50,
AD-15; spec 10.1's I/O matrix).

The clock is injected through the pipeline's `now`: `clock` replaces the game route's
`datetime`, so every action's `now` is `clock.at`. Sign-ups pick «Forbli innlogget», so
moving the clock never ends the session.

`tester_codes` and `playtest_counters` are shared by the whole test session: every test
here starts and ends with an empty tester list, and compares `testers_left` before and
after, never with a fixed number.
"""

import asyncio
import json
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.features.playtest import records
from app.main import create_app
from app.registry import SLICES, build_kernel
from app.settings import Settings
from app.shared.api import game as game_api
from app.shared.api.email import normalize_email
from app.shared.api.errors import AppError, ErrorCode
from app.shared.engine.content_model import ContentSet
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.jobs.runner import run_jobs_once
from app.shared.persistence.db import create_app_engine, create_sessionmaker
from tests.conftest import SqlRunner
from tests.helpers import (
    PASSWORD,
    avatar_body,
    complete,
    continue_body,
    end_early_body,
    event_body,
    gift_body,
    plan_body,
    prepare_event,
    sign_up_body,
    start_body,
    unique_ip,
    user_row,
)

ACTIONS = "/api/game/actions"
NOON = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
OSLO_MIDNIGHT = datetime(2026, 12, 7, 23, 0, tzinfo=UTC)  # 8 Dec 00:00 in Oslo (CET)


class Clock:
    """The pipeline's `now`: `datetime.now(UTC)` in the game route returns `at`."""

    def __init__(self) -> None:
        self.at = datetime.now(UTC).replace(microsecond=0)

    def now(self, tz: Any = None) -> datetime:
        return self.at

    def move(self, **delta: float) -> None:
        self.at += timedelta(**delta)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    fake = Clock()
    monkeypatch.setattr(game_api, "datetime", fake)
    return fake


@pytest.fixture
def tester_codes(sql: SqlRunner) -> Iterator[None]:
    sql("DELETE FROM tester_codes")
    yield
    sql("DELETE FROM tester_codes")


@pytest.fixture
def playtest_settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"playtest_records": True})


def client_for(settings: Settings, content: ContentSet, kernel: Kernel | None = None) -> TestClient:
    app = create_app(kernel or build_kernel(), settings, content)
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def on_client(
    playtest_settings: Settings, content: ContentSet, tester_codes: None
) -> Iterator[TestClient]:
    """The app with PLAYTEST_RECORDS on."""
    with client_for(playtest_settings, content) as client:
        yield client


@pytest.fixture
def off_client(settings: Settings, content: ContentSet, tester_codes: None) -> Iterator[TestClient]:
    """The app with PLAYTEST_RECORDS off."""
    with client_for(settings, content) as client:
        yield client


# --- helpers -------------------------------------------------------------------------


def invite(sql: SqlRunner, email: str) -> None:
    sql(
        "INSERT INTO tester_codes (normalized_address, code) VALUES (:a, :c)",
        a=normalize_email(email),
        c=uuid.uuid4().hex,
    )


def join(client: TestClient, sql: SqlRunner, email: str | None = None) -> tuple[str, uuid.UUID]:
    """An invited tester signs up on `client` (its cookie stays there)."""
    body = sign_up_body(stay_logged_in=True)
    if email is not None:
        body["email"] = email
    if not sql("SELECT 1 FROM tester_codes WHERE normalized_address = :a", a=body["email"]):
        invite(sql, body["email"])
    client.cookies.clear()
    response = client.post("/api/account", json=body)
    assert response.status_code == 204, response.text
    return body["email"], user_row(sql, body["email"]).id


def post(client: TestClient, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 200, response.text
    state: dict[str, Any] = response.json()["state"]
    return state


def start(client: TestClient) -> dict[str, Any]:
    shown = client.get("/api/game").json()["state"]["start"]["library_version"]
    return post(client, start_body(shown))


def to_hub(client: TestClient) -> dict[str, Any]:
    """Start, a look and the pengegave saved in full: month 1's hub."""
    state = start(client)
    state = post(client, avatar_body(state["playthrough_id"]))
    return post(client, gift_body(state["playthrough_id"], 0))


def step(client: TestClient, state: dict[str, Any]) -> dict[str, Any]:
    """One action: the drawn event's first open option, a crisis step ignored, else
    continue."""
    month = state["calendar"]["month"]
    if state["pending"] == "event":
        option = next(o["option"] for o in state["event"]["options"] if not o["locked"])
        return post(client, event_body(state["playthrough_id"], option, month=month))
    if state["pending"] == "crisis_step":
        # Story 7.7: a crisis month waits for a step before continue; ignoring ends it.
        action = {"type": "crisis_choice", "option": "ignore"}
        return post(client, plan_body(state["playthrough_id"], action, month))
    return post(client, continue_body(state["playthrough_id"], month, state["plan_version"]))


def play_to(client: TestClient, state: dict[str, Any], month: int) -> dict[str, Any]:
    while state["calendar"]["month"] < month:
        state = step(client, state)
    return state


def settle(client: TestClient, state: dict[str, Any]) -> dict[str, Any]:
    """The open month's event and crisis step answered, so continue can go on."""
    while state["pending"] in ("event", "crisis_step"):
        state = step(client, state)
    return state


def record(sql: SqlRunner, user_id: uuid.UUID) -> Any:
    rows = sql("SELECT * FROM playtest_records WHERE account_id = :id", id=user_id)
    return rows[0] if rows else None


def left_count(sql: SqlRunner) -> int:
    return int(sql("SELECT testers_left FROM playtest_counters WHERE id = 1")[0][0])


def delete_me(client: TestClient) -> None:
    response = client.request(
        "DELETE", "/api/account", json={"password": PASSWORD}, headers={"X-Client-IP": unique_ip()}
    )
    assert response.status_code == 204, response.text


# --- the switch ------------------------------------------------------------------------


def test_the_switch_off_records_nothing_and_counts_no_deletion(
    off_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    left = left_count(sql)
    _, user_id = join(off_client, sql)
    to_hub(off_client)
    assert record(sql, user_id) is None
    delete_me(off_client)
    assert record(sql, user_id) is None
    assert left_count(sql) == left


def test_the_switch_off_records_and_counts_no_test_account(
    off_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    left = left_count(sql)
    _, user_id = join(off_client, sql)
    sql("UPDATE users SET is_test = true WHERE id = :id", id=user_id)
    to_hub(off_client)
    assert record(sql, user_id) is None
    delete_me(off_client)
    assert record(sql, user_id) is None
    assert left_count(sql) == left


def test_the_switch_off_takes_no_lock_and_runs_no_hook(
    settings: Settings, content: ContentSet, sql: SqlRunner, tester_codes: None
) -> None:
    """A lock and a hook that would fail the action: with the switch off, neither runs."""

    async def fail(*args: object) -> None:
        raise RuntimeError("must not run")

    builder = KernelBuilder()
    for name, contribute in SLICES:
        builder.add_slice(name)
        contribute(builder)
    builder.add_slice("test")
    builder.add_on_action(99, fail)
    builder.add_lock(99, fail)
    with client_for(settings, content, builder.build()) as client:
        _, user_id = join(client, sql)
        to_hub(client)
    assert record(sql, user_id) is None


# --- what is recorded ---------------------------------------------------------------------


def test_start_and_look_make_a_row_with_no_first_choice(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    _, user_id = join(on_client, sql)
    clock.at = NOON
    state = start(on_client)
    post(on_client, avatar_body(state["playthrough_id"]))

    row = record(sql, user_id)
    assert row.first_choice_s is None
    assert row.play_days == ["2026-12-07"]
    assert row.last_month == 1
    assert row.playthroughs == [
        {
            "started": "first",
            "highest_month": 1,
            "completed": False,
            "goal": "save_big",
            "ending": None,
            "net_savings_at_20": None,
            "year_seconds": [0, 0, 0, 0, 0],
            # CM-4 and the plan time (#299): nothing lived, planned or invited yet.
            "months_with_activities": 0,
            "months_activities_changed": 0,
            "invitations_received": 0,
            "invitations_applied": 0,
            "plan_seconds": 0,
            "months_planned": 0,
            "planned_month": None,
        }
    ]


def test_the_first_real_choice_is_timed_from_sign_up_and_kept(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    email, user_id = join(on_client, sql)
    clock.at = user_row(sql, email).created_at + timedelta(seconds=90)
    state = start(on_client)
    state = post(on_client, avatar_body(state["playthrough_id"]))
    assert record(sql, user_id).first_choice_s is None

    clock.move(seconds=5)
    state = post(on_client, gift_body(state["playthrough_id"], 0))
    assert record(sql, user_id).first_choice_s == 95

    prepare_event(sql, state["playthrough_id"], "E-001")
    clock.move(seconds=60)
    post(on_client, event_body(state["playthrough_id"], 1))  # E-001: free
    assert record(sql, user_id).first_choice_s == 95


def test_a_gap_of_at_most_ten_minutes_counts(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    _, user_id = join(on_client, sql)
    state = start(on_client)
    clock.move(minutes=4)
    state = post(on_client, avatar_body(state["playthrough_id"]))
    clock.move(minutes=10)
    post(on_client, gift_body(state["playthrough_id"], 0))
    assert record(sql, user_id).playthroughs[0]["year_seconds"] == [840, 0, 0, 0, 0]


def test_a_gap_above_ten_minutes_does_not_count(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    _, user_id = join(on_client, sql)
    state = start(on_client)
    clock.move(minutes=11)
    post(on_client, avatar_body(state["playthrough_id"]))
    assert record(sql, user_id).playthroughs[0]["year_seconds"] == [0, 0, 0, 0, 0]


def test_a_gap_into_a_new_game_year_does_not_count(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    _, user_id = join(on_client, sql)
    state = play_to(on_client, to_hub(on_client), 12)
    clock.move(minutes=4)
    state = play_to(on_client, state, 13)  # the actions in month 12: year 1
    assert record(sql, user_id).playthroughs[0]["year_seconds"] == [240, 0, 0, 0, 0]

    clock.move(minutes=4)
    state = step(on_client, state)  # month 13 after month 12: not counted
    clock.move(minutes=4)
    step(on_client, state)  # in month 13 or 14 after month 13: year 2
    row = record(sql, user_id)
    assert row.playthroughs[0]["year_seconds"] == [240, 240, 0, 0, 0]
    assert row.playthroughs[0]["highest_month"] >= 13


def test_play_days_are_oslo_dates(on_client: TestClient, sql: SqlRunner, clock: Clock) -> None:
    _, user_id = join(on_client, sql)
    clock.at = OSLO_MIDNIGHT - timedelta(minutes=1)  # 7 Dec 23:59 in Oslo
    state = start(on_client)
    clock.at = OSLO_MIDNIGHT  # 8 Dec 00:00 in Oslo, still 7 Dec in UTC
    post(on_client, avatar_body(state["playthrough_id"]))
    assert record(sql, user_id).play_days == ["2026-12-07", "2026-12-08"]


def test_a_completed_life_is_recorded_with_its_goal(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    _, user_id = join(on_client, sql)
    state = settle(on_client, play_to(on_client, to_hub(on_client), 60))
    assert record(sql, user_id).playthroughs[0]["completed"] is False
    state = post(on_client, continue_body(state["playthrough_id"], 60, state["plan_version"]))
    assert state["status"] == "completed"

    (entry,) = record(sql, user_id).playthroughs
    assert (entry["completed"], entry["highest_month"], entry["goal"]) == (True, 60, "save_big")
    # Net savings at 20 (#299, Story 3.6): rule 13's current + savings + BSU, with no debt
    # until Epic 7. The ending (#299, Story 4.4): the kind the view shows.
    net = sum(account["amount"] for account in state["bank"]["accounts"])
    assert (entry["ending"], entry["net_savings_at_20"]) == (state["year"]["ending"]["kind"], net)
    assert entry["ending"] in ("loss", "real_win", "hollow_win", "not_reached")


def test_the_month_plan_and_its_time_are_recorded(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    """#299 (CM-4, §7.1 «Planning time»): an activity placed and lived at continue, and the
    seconds from the first plan change to the continue. No activity or message id is kept."""
    _, user_id = join(on_client, sql)
    state = settle(on_client, to_hub(on_client))
    month = state["calendar"]["month"]
    clock.move(minutes=1)
    place = {"type": "place_activity", "activity": "A-001", "plan_version": state["plan_version"]}
    state = post(on_client, plan_body(state["playthrough_id"], place, month))
    clock.move(minutes=3)
    post(on_client, continue_body(state["playthrough_id"], month, state["plan_version"]))

    row = record(sql, user_id)
    (entry,) = row.playthroughs
    assert (
        entry["months_with_activities"],
        entry["months_activities_changed"],
        entry["months_planned"],
        entry["plan_seconds"],
    ) == (1, 1, 1, 180)
    # The test library has no invitations.
    assert (entry["invitations_received"], entry["invitations_applied"]) == (0, 0)
    assert "A-001" not in str(tuple(row))


def test_the_hook_records_works_invitation_counts_in_their_places(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    """#299 (CM-4): the record takes `work`'s facts `invitations_received` and
    `invitations_applied` from the state after the action. The test library has no
    invitations, so the stored state is given two lived months' counts (3 and 1)."""
    _, user_id = join(on_client, sql)
    state = settle(on_client, to_hub(on_client))
    counts = [
        {"month": 1, "received": 2, "applied": 1},
        {"month": 2, "received": 1, "applied": 0},
    ]
    sql(
        "UPDATE playthroughs SET state = jsonb_set(state, '{work,invitations}',"
        " CAST(:counts AS jsonb)) WHERE id = :id",
        counts=json.dumps(counts),
        id=uuid.UUID(state["playthrough_id"]),
    )
    month = state["calendar"]["month"]
    post(on_client, continue_body(state["playthrough_id"], month, state["plan_version"]))
    (entry,) = record(sql, user_id).playthroughs
    assert (entry["invitations_received"], entry["invitations_applied"]) == (3, 1)


def start_again(client: TestClient, old: str) -> dict[str, Any]:
    """Play again or start over (Story 4.6): the start, naming the finished life."""
    shown = client.get("/api/game").json()["state"]["start"]["library_version"]
    return post(client, start_body(shown, playthrough_id=old))


def test_a_new_life_is_play_again_after_an_ending_and_start_over_after_ending_early(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    _, user_id = join(on_client, sql)
    first = to_hub(on_client)["playthrough_id"]
    complete(sql, first)
    second = start_again(on_client, first)
    post(on_client, avatar_body(second["playthrough_id"]))
    hub = post(on_client, gift_body(second["playthrough_id"], 0))
    post(on_client, end_early_body(hub["playthrough_id"]))
    start_again(on_client, hub["playthrough_id"])

    row = record(sql, user_id)
    assert [entry["started"] for entry in row.playthroughs] == ["first", "play_again", "start_over"]
    # The replaced lives stay in the record; their rows are gone.
    assert row.playthroughs[0]["highest_month"] == 1
    assert len(sql("SELECT 1 FROM playthroughs WHERE user_id = :id", id=user_id)) == 1


def test_a_test_account_is_never_recorded(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    _, user_id = join(on_client, sql)
    sql("UPDATE users SET is_test = true WHERE id = :id", id=user_id)
    to_hub(on_client)
    assert record(sql, user_id) is None


def test_a_record_holds_no_email_code_nickname_or_choice(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    email, user_id = join(on_client, sql)
    to_hub(on_client)
    (code,) = sql(
        "SELECT code FROM tester_codes WHERE normalized_address = :a", a=normalize_email(email)
    )
    stored = str(tuple(record(sql, user_id)))
    for secret in (email, code.code, "Mak", "gift", "look", "option"):
        assert secret not in stored, secret


# --- a failing hook -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "error",
    [RuntimeError("hook failed"), AppError(ErrorCode.not_logged_in, 401)],
    ids=["RuntimeError", "AppError"],
)
def test_a_failing_hook_rolls_the_whole_action_back(
    playtest_settings: Settings,
    content: ContentSet,
    sql: SqlRunner,
    tester_codes: None,
    error: Exception,
) -> None:
    """After the records hook has written: the record, the playthrough and the log all
    roll back. An `AppError` too, which the request session would otherwise commit."""
    fail_now = False

    async def fail(*args: object) -> None:
        if fail_now:
            raise error

    builder = KernelBuilder()
    for name, contribute in SLICES:
        builder.add_slice(name)
        contribute(builder)
    builder.add_slice("test")
    builder.add_on_action(99, fail)
    with client_for(playtest_settings, content, builder.build()) as client:
        _, user_id = join(client, sql)
        state = start(client)
        before = (
            record(sql, user_id),
            sql("SELECT * FROM playthroughs WHERE user_id = :id", id=user_id),
            sql(
                "SELECT count(*) FROM action_log WHERE playthrough_id = :id",
                id=uuid.UUID(state["playthrough_id"]),
            ),
        )
        fail_now = True
        response = client.post(ACTIONS, json=avatar_body(state["playthrough_id"]))
        assert response.status_code == 500
        assert response.json()["code"] == "internal_error"
    after = (
        record(sql, user_id),
        sql("SELECT * FROM playthroughs WHERE user_id = :id", id=user_id),
        sql(
            "SELECT count(*) FROM action_log WHERE playthrough_id = :id",
            id=uuid.UUID(state["playthrough_id"]),
        ),
    )
    assert after == before


def test_a_failing_hook_rolls_a_replacing_start_back(
    playtest_settings: Settings, content: ContentSet, sql: SqlRunner, tester_codes: None
) -> None:
    """Story 4.6: the hooks run before the old row is deleted and the new one inserted, in
    one transaction; a failing hook leaves the old row, its log and the record as they
    were."""
    fail_now = False

    async def fail(*args: object) -> None:
        if fail_now:
            raise RuntimeError("hook failed")

    builder = KernelBuilder()
    for name, contribute in SLICES:
        builder.add_slice(name)
        contribute(builder)
    builder.add_slice("test")
    builder.add_on_action(99, fail)
    with client_for(playtest_settings, content, builder.build()) as client:
        _, user_id = join(client, sql)
        old = to_hub(client)["playthrough_id"]
        complete(sql, old)
        before = snapshot(sql, user_id, old)
        fail_now = True
        shown = client.get("/api/game").json()["state"]["start"]["library_version"]
        response = client.post(ACTIONS, json=start_body(shown, playthrough_id=old))
        assert response.status_code == 500
        assert response.json()["code"] == "internal_error"
    assert snapshot(sql, user_id, old) == before


def snapshot(sql: SqlRunner, user_id: uuid.UUID, playthrough_id: str) -> tuple[Any, ...]:
    """The user's record, playthrough row and action log."""
    return (
        record(sql, user_id),
        list(sql("SELECT * FROM playthroughs WHERE user_id = :id", id=user_id)),
        list(
            sql(
                "SELECT * FROM action_log WHERE playthrough_id = :id ORDER BY id",
                id=uuid.UUID(playthrough_id),
            )
        ),
    )


def test_the_extra_locks_run_with_the_switch_on(
    playtest_settings: Settings, content: ContentSet, sql: SqlRunner, tester_codes: None
) -> None:
    """A failing extra lock fails the action, with nothing written."""
    fail_now = False

    async def fail(session: object, user_id: uuid.UUID) -> None:
        if fail_now:
            raise RuntimeError("lock failed")

    builder = KernelBuilder()
    for name, contribute in SLICES:
        builder.add_slice(name)
        contribute(builder)
    builder.add_slice("test")
    builder.add_lock(99, fail)
    with client_for(playtest_settings, content, builder.build()) as client:
        _, user_id = join(client, sql)
        state = start(client)
        before = snapshot(sql, user_id, state["playthrough_id"])
        assert before[0] is not None
        fail_now = True
        response = client.post(ACTIONS, json=avatar_body(state["playthrough_id"]))
        assert response.status_code == 500
        assert response.json()["code"] == "internal_error"
    assert snapshot(sql, user_id, state["playthrough_id"]) == before


def test_a_replay_or_a_refused_action_leaves_the_record_alone(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    _, user_id = join(on_client, sql)
    state = start(on_client)
    body = avatar_body(state["playthrough_id"])
    post(on_client, body)
    before = record(sql, user_id)

    clock.move(minutes=4)
    replay = on_client.post(ACTIONS, json=body)
    assert replay.status_code == 200, replay.text
    assert replay.json()["result"]["replayed"] is True
    wrong = on_client.post(ACTIONS, json=gift_body(state["playthrough_id"], 0, month=2))
    assert wrong.status_code == 409, wrong.text
    assert wrong.json()["code"] == "wrong_month"
    assert record(sql, user_id) == before


# --- deletion ------------------------------------------------------------------------------


def test_a_recorded_tester_deleting_the_account_counts_once(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    left = left_count(sql)
    _, user_id = join(on_client, sql)
    to_hub(on_client)
    assert record(sql, user_id) is not None
    delete_me(on_client)
    assert record(sql, user_id) is None
    assert left_count(sql) == left + 1


def run_inactivity_job(
    database_url: str, sql: SqlRunner, user_id: uuid.UUID, settings: Settings
) -> None:
    """Makes `user_id` 13 months inactive, then runs the daily jobs with `settings`."""
    now = datetime.now(UTC)
    for table, column, key in (
        ("users", "last_active_at", "id"),
        ("sessions", "last_seen_at", "user_id"),
    ):
        sql(
            f"UPDATE {table} SET {column} = CAST(:now AS timestamptz) - interval '13 months'"
            f" WHERE {key} = :id",
            now=now,
            id=user_id,
        )

    async def run() -> None:
        engine = create_app_engine(database_url, settings.db_pool_size)
        try:
            await run_jobs_once(engine, create_sessionmaker(engine), build_kernel(), settings, now)
        finally:
            await engine.dispose()

    asyncio.run(run())
    assert not sql("SELECT id FROM users WHERE id = :id", id=user_id)


def test_the_inactivity_job_deletes_the_record_and_counts(
    database_url: str,
    on_client: TestClient,
    playtest_settings: Settings,
    sql: SqlRunner,
    clock: Clock,
) -> None:
    left = left_count(sql)
    _, user_id = join(on_client, sql)
    to_hub(on_client)
    run_inactivity_job(database_url, sql, user_id, playtest_settings)
    assert record(sql, user_id) is None
    assert left_count(sql) == left + 1


def test_the_inactivity_job_with_the_switch_off_deletes_the_record_but_does_not_count(
    database_url: str,
    on_client: TestClient,
    settings: Settings,
    sql: SqlRunner,
    clock: Clock,
) -> None:
    # A listed tester recorded during the playtest, deleted by the job after the switch
    # is turned off: the record goes, and the deletion isn't counted (AD-15).
    left = left_count(sql)
    _, user_id = join(on_client, sql)
    to_hub(on_client)
    assert record(sql, user_id) is not None
    run_inactivity_job(database_url, sql, user_id, settings)
    assert record(sql, user_id) is None
    assert left_count(sql) == left


def test_a_deletion_without_a_record_is_not_counted(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    left = left_count(sql)
    join(on_client, sql)
    delete_me(on_client)
    assert left_count(sql) == left


def test_a_deletion_with_the_switch_off_removes_the_record_but_is_not_counted(
    on_client: TestClient, off_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    left = left_count(sql)
    email, user_id = join(on_client, sql)
    to_hub(on_client)
    assert record(sql, user_id) is not None
    off_client.cookies.clear()
    login = {"email": email, "password": PASSWORD, "stay_logged_in": False}
    assert off_client.post("/api/session", json=login).status_code == 204
    delete_me(off_client)
    assert record(sql, user_id) is None
    assert left_count(sql) == left


def test_a_test_account_deletion_is_not_counted(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    """Marked after it played, so the record exists and only `is_test` stops the count."""
    left = left_count(sql)
    _, user_id = join(on_client, sql)
    to_hub(on_client)
    sql("UPDATE users SET is_test = true WHERE id = :id", id=user_id)
    delete_me(on_client)
    assert record(sql, user_id) is None
    assert left_count(sql) == left


def test_a_deletion_with_no_tester_code_is_not_counted(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    left = left_count(sql)
    email, user_id = join(on_client, sql)
    to_hub(on_client)
    sql("DELETE FROM tester_codes WHERE normalized_address = :a", a=email)
    delete_me(on_client)
    assert record(sql, user_id) is None
    assert left_count(sql) == left


def test_a_returning_tester_gets_a_new_record_and_stays_counted(
    on_client: TestClient, sql: SqlRunner, clock: Clock
) -> None:
    left = left_count(sql)
    email, first_id = join(on_client, sql)
    to_hub(on_client)
    delete_me(on_client)
    assert left_count(sql) == left + 1

    _, second_id = join(on_client, sql, email)
    assert second_id != first_id
    to_hub(on_client)
    row = record(sql, second_id)
    assert row is not None
    assert [entry["started"] for entry in row.playthroughs] == ["first"]
    assert record(sql, first_id) is None
    assert left_count(sql) == left + 1


def test_the_kernel_registers_the_records_hooks() -> None:
    kernel = build_kernel()
    assert [(e.order, e.owner, e.hook) for e in kernel.on_action] == [
        (10, "playtest", records.on_action)
    ]
    assert [(e.order, e.owner, e.lock) for e in kernel.extra_locks] == [
        (10, "playtest", records.lock)
    ]
    assert (10, "playtest", records.on_account_deleted) in [
        (e.order, e.owner, e.hook) for e in kernel.on_account_deleted
    ]
