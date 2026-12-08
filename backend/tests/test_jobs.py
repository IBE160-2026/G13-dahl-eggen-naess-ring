"""The daily job runner and `account`'s cleanup jobs on Postgres (spec 1.7's I/O matrix, jobs).

The test database is shared by the whole session, so every test runs the jobs at the real
`now`, builds its own rows relative to it, and asserts only on those rows.
"""

import asyncio
import logging
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app import main as app_main
from app.features.account.deletion import delete_account
from app.features.account.jobs import INACTIVE_ACCOUNTS
from app.main import create_app
from app.registry import SLICES, build_kernel
from app.settings import Settings
from app.shared.engine.content_model import ContentSet
from app.shared.engine.kernel import DeletedUser, Kernel, KernelBuilder
from app.shared.jobs import runner
from app.shared.jobs.runner import JOB_LOCK_CLASS, job_loop, next_run, run_jobs_once
from app.shared.persistence.db import (
    create_app_engine,
    create_null_pool_engine,
    create_sessionmaker,
)
from tests.conftest import SqlRunner
from tests.helpers import sign_up_body, user_row

# `now - age` in SQL, for an age such as '12 months 1 day' (calendar months, as the job's).
AGO = "CAST(:now AS timestamptz) - CAST(CAST(:age AS text) AS interval)"


def run_jobs(database_url: str, kernel: Kernel, settings: Settings, now: datetime) -> None:
    """`run_jobs_once` on an engine of its own, as the lifespan's loop would call it."""

    async def go() -> None:
        engine = create_app_engine(database_url, settings.db_pool_size)
        try:
            await run_jobs_once(engine, create_sessionmaker(engine), kernel, settings, now)
        finally:
            await engine.dispose()

    asyncio.run(go())


def new_user(client: TestClient, sql: SqlRunner) -> tuple[str, uuid.UUID]:
    body = sign_up_body()
    client.cookies.clear()
    assert client.post("/api/account", json=body).status_code == 204
    client.cookies.clear()
    return body["email"], user_row(sql, body["email"]).id


def make_inactive(sql: SqlRunner, user_id: uuid.UUID, now: datetime, age: str) -> None:
    """Sets the user's `last_active_at` and every session's `last_seen_at` to `now - age`."""
    sql(
        f"UPDATE users SET last_active_at = {AGO} WHERE id = :id",
        now=now,
        age=age,
        id=user_id,
    )
    sql(
        f"UPDATE sessions SET last_seen_at = {AGO} WHERE user_id = :id",
        now=now,
        age=age,
        id=user_id,
    )


def exists(sql: SqlRunner, user_id: uuid.UUID) -> bool:
    return bool(sql("SELECT id FROM users WHERE id = :id", id=user_id))


def kernel_with(*hooks: Any, jobs: tuple[Any, ...] = ()) -> Kernel:
    builder = KernelBuilder()
    for name, contribute in SLICES:
        builder.add_slice(name)
        contribute(builder)
    for order, hook in hooks:
        builder.add_on_account_deleted(order, hook)
    for name, order, run in jobs:
        builder.add_daily_job(name, order, run)
    return builder.build()


@pytest.fixture
def stale(client: TestClient, sql: SqlRunner) -> Iterator[dict[str, Any]]:
    """One row of each kind the jobs delete, one of each they keep, as of `now`."""
    now = datetime.now(UTC)
    rows: dict[str, Any] = {"now": now}

    _, expired_owner = new_user(client, sql)
    sql(
        "UPDATE sessions SET expires_at = CAST(:now AS timestamptz) - interval '1 minute'"
        " WHERE user_id = :id",
        now=now,
        id=expired_owner,
    )
    rows["expired_owner"] = expired_owner

    email, link_owner = new_user(client, sql)
    assert client.post("/api/password-reset", json={"email": email}).status_code == 200
    sql(
        "UPDATE reset_links SET expires_at = CAST(:now AS timestamptz) - interval '1 minute'"
        " WHERE user_id = :id",
        now=now,
        id=link_owner,
    )
    rows["link_owner"] = link_owner

    old, recent = f"old-{uuid.uuid4().hex}", f"recent-{uuid.uuid4().hex}"
    for key, age in ((old, "25 hours"), (recent, "23 hours")):
        sql(
            "INSERT INTO auth_attempts (kind, address_key, network_key, created_at) VALUES"
            f" ('login_failed', NULL, :key, {AGO})",
            key=key,
            now=now,
            age=age,
        )
    rows["old_attempt"], rows["recent_attempt"] = old, recent

    _, inactive = new_user(client, sql)
    make_inactive(sql, inactive, now, "12 months 1 day")
    _, almost = new_user(client, sql)
    make_inactive(sql, almost, now, "12 months -1 day")
    rows["inactive"], rows["almost"] = inactive, almost
    yield rows


def attempt_exists(sql: SqlRunner, key: str) -> bool:
    return bool(sql("SELECT id FROM auth_attempts WHERE network_key = :key", key=key))


# --- the four jobs -----------------------------------------------------------------


def test_the_jobs_delete_what_is_stale_and_keep_the_rest(
    database_url: str, settings: Settings, sql: SqlRunner, stale: dict[str, Any]
) -> None:
    now = stale["now"]
    run_jobs(database_url, build_kernel(), settings, now)

    assert sql("SELECT id FROM sessions WHERE user_id = :id", id=stale["expired_owner"]) == []
    assert exists(sql, stale["expired_owner"])  # only the session goes
    assert sql("SELECT id FROM reset_links WHERE user_id = :id", id=stale["link_owner"]) == []
    assert not attempt_exists(sql, stale["old_attempt"])
    assert attempt_exists(sql, stale["recent_attempt"])
    assert not exists(sql, stale["inactive"])
    assert sql("SELECT id FROM sessions WHERE user_id = :id", id=stale["inactive"]) == []
    assert exists(sql, stale["almost"])
    assert len(sql("SELECT id FROM sessions WHERE user_id = :id", id=stale["almost"])) == 1


def test_a_second_run_deletes_nothing_more(
    database_url: str,
    settings: Settings,
    sql: SqlRunner,
    stale: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    now = stale["now"]
    run_jobs(database_url, build_kernel(), settings, now)
    caplog.clear()
    caplog.set_level(logging.INFO, logger="app.jobs")
    run_jobs(database_url, build_kernel(), settings, now)

    assert exists(sql, stale["almost"])
    assert attempt_exists(sql, stale["recent_attempt"])
    done = [r.__dict__["job"] for r in caplog.records if r.getMessage() == "job done"]
    assert done == [
        "account.expired_sessions",
        "account.expired_reset_links",
        "account.old_attempts",
        "account.inactive_accounts",
    ]
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


def test_the_inactivity_limit_comes_from_settings(
    database_url: str, settings: Settings, client: TestClient, sql: SqlRunner
) -> None:
    now = datetime.now(UTC)
    _, user_id = new_user(client, sql)
    make_inactive(sql, user_id, now, "2 months 1 day")
    run_jobs(database_url, build_kernel(), settings, now)
    assert exists(sql, user_id)
    custom = settings.model_copy(update={"account_inactive_months": 2})
    run_jobs(database_url, build_kernel(), custom, now)
    assert not exists(sql, user_id)


def test_a_fresh_session_counts_as_activity(
    database_url: str, settings: Settings, client: TestClient, sql: SqlRunner
) -> None:
    """A session's `last_seen_at` keeps the account even with an old `last_active_at`."""
    now = datetime.now(UTC)
    _, user_id = new_user(client, sql)
    make_inactive(sql, user_id, now, "13 months")
    sql("UPDATE sessions SET last_seen_at = :now WHERE user_id = :id", now=now, id=user_id)
    run_jobs(database_url, build_kernel(), settings, now)
    assert exists(sql, user_id)


def test_a_short_login_keeps_the_account_after_its_session_is_gone(
    database_url: str, settings: Settings, client: TestClient, sql: SqlRunner
) -> None:
    """A login after 13 months, left within the slide's minute: the session expires and the
    first job deletes it, but the login wrote `last_active_at`, so the account stays."""
    now = datetime.now(UTC)
    body = sign_up_body()
    client.cookies.clear()
    assert client.post("/api/account", json=body).status_code == 204
    user_id = user_row(sql, body["email"]).id
    make_inactive(sql, user_id, now, "13 months")
    client.cookies.clear()
    login = {"email": body["email"], "password": body["password"], "stay_logged_in": False}
    assert client.post("/api/session", json=login).status_code == 204
    client.cookies.clear()
    sql(
        "UPDATE sessions SET expires_at = CAST(:now AS timestamptz) - interval '1 minute'"
        " WHERE user_id = :id",
        now=now,
        id=user_id,
    )

    run_jobs(database_url, build_kernel(), settings, now)

    assert sql("SELECT id FROM sessions WHERE user_id = :id", id=user_id) == []
    assert exists(sql, user_id)


# --- active again after the candidates were read ---------------------------------------


async def _delete_inactive(database_url: str, user_id: uuid.UUID, cutoff: datetime) -> Any:
    engine = create_null_pool_engine(database_url)
    try:
        async with create_sessionmaker(engine)() as session, session.begin():
            return await delete_account(
                session, user_id, build_kernel(), playtest_records=False, inactive_before=cutoff
            )
    finally:
        await engine.dispose()


@pytest.mark.parametrize("fresh", ["last_active_at", "session"])
def test_an_account_active_again_after_the_lock_is_kept(
    database_url: str, client: TestClient, sql: SqlRunner, fresh: str
) -> None:
    """`delete_account` reads both activity marks again after the `users` lock."""
    now = datetime.now(UTC)
    _, user_id = new_user(client, sql)
    make_inactive(sql, user_id, now, "13 months")
    cutoff = sql("SELECT CAST(:now AS timestamptz) - interval '12 months'", now=now)[0][0]
    if fresh == "last_active_at":
        sql("UPDATE users SET last_active_at = :at WHERE id = :id", at=cutoff, id=user_id)
    else:
        sql("UPDATE sessions SET last_seen_at = :at WHERE user_id = :id", at=cutoff, id=user_id)

    assert asyncio.run(_delete_inactive(database_url, user_id, cutoff)) is None
    assert exists(sql, user_id)


# --- the runner --------------------------------------------------------------------


def test_a_job_whose_lock_is_held_elsewhere_is_skipped(
    database_url: str,
    settings: Settings,
    sql: SqlRunner,
    stale: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="app.jobs")

    async def held() -> None:
        holder = create_null_pool_engine(database_url)
        try:
            async with holder.connect() as connection:
                locked = await connection.scalar(
                    text("SELECT pg_try_advisory_lock(:c, hashtext(:n))"),
                    {"c": JOB_LOCK_CLASS, "n": "account.expired_sessions"},
                )
                assert locked
                await connection.commit()
                engine = create_app_engine(database_url, settings.db_pool_size)
                try:
                    await run_jobs_once(
                        engine, create_sessionmaker(engine), build_kernel(), settings, stale["now"]
                    )
                finally:
                    await engine.dispose()
        finally:
            await holder.dispose()

    asyncio.run(held())

    assert len(sql("SELECT id FROM sessions WHERE user_id = :id", id=stale["expired_owner"])) == 1
    assert sql("SELECT id FROM reset_links WHERE user_id = :id", id=stale["link_owner"]) == []
    skipped = [r.__dict__["job"] for r in caplog.records if r.getMessage() == "job skipped"]
    assert skipped == ["account.expired_sessions"]
    # The holder's connection is closed, so the lock is free again: the next run takes it.
    run_jobs(database_url, build_kernel(), settings, stale["now"])
    assert sql("SELECT id FROM sessions WHERE user_id = :id", id=stale["expired_owner"]) == []


def test_the_runner_releases_every_lock(
    database_url: str, settings: Settings, stale: dict[str, Any]
) -> None:
    """Counted while the engine and its pooled connections still live: closing a connection
    drops its session-level locks by itself, so a count after `dispose()` proves nothing."""

    async def held_after_run() -> int:
        engine = create_app_engine(database_url, settings.db_pool_size)
        try:
            await run_jobs_once(
                engine, create_sessionmaker(engine), build_kernel(), settings, stale["now"]
            )
            async with engine.connect() as connection:
                count = await connection.scalar(
                    text(
                        "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND classid = :c"
                    ),
                    {"c": JOB_LOCK_CLASS},
                )
            return int(count or 0)
        finally:
            await engine.dispose()

    assert asyncio.run(held_after_run()) == 0


def test_a_failing_unlock_invalidates_the_connection_and_frees_the_lock(
    database_url: str,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """When the unlock itself fails, the connection that may still hold the lock must never
    go back to the pool, or later runs in this process would skip the job (#198)."""
    name = f"test.unlock_{uuid.uuid4().hex[:8]}"

    async def ok(session: Any, now: datetime, kernel: Kernel, settings: Any) -> None:
        return None

    builder = KernelBuilder()
    builder.add_slice("test")
    builder.add_daily_job(name, 5, ok)
    kernel = builder.build()
    # A real statement on the real connection that fails: an unknown function.
    monkeypatch.setattr(
        runner, "_UNLOCK", text("SELECT no_such_unlock(:lock_class, hashtext(:name))")
    )
    held = text(
        "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory'"
        " AND classid = :c AND objid = hashtext(:n)::oid"
    )
    caplog.set_level(logging.INFO, logger="app.jobs")

    async def held_after_run() -> int:
        engine = create_app_engine(database_url, settings.db_pool_size)
        try:
            await run_jobs_once(
                engine, create_sessionmaker(engine), kernel, settings, datetime.now(UTC)
            )
            # The pool is still alive, so a pooled connection would still hold the lock. A
            # closed one's backend may take a moment to exit and drop it.
            count = 1
            for _ in range(50):
                async with engine.connect() as connection:
                    count = int(
                        await connection.scalar(held, {"c": JOB_LOCK_CLASS, "n": name}) or 0
                    )
                if count == 0:
                    break
                await asyncio.sleep(0.1)
            return count
        finally:
            await engine.dispose()

    assert asyncio.run(held_after_run()) == 0
    failed = [r for r in caplog.records if r.getMessage() == "job failed"]
    assert [r.__dict__["job"] for r in failed] == [name]
    assert [r.getMessage() for r in caplog.records if r.__dict__.get("job") == name] == [
        "job done",
        "job failed",
    ]


def test_a_failing_job_is_logged_and_the_others_still_run(
    database_url: str,
    settings: Settings,
    sql: SqlRunner,
    stale: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def broken(session: Any, now: datetime, kernel: Kernel, settings: Any) -> None:
        await session.execute(text("DELETE FROM sessions"))  # rolled back with the failure
        raise ValueError("broken job")

    kernel = kernel_with(jobs=(("test.broken", 5, broken),))
    caplog.set_level(logging.INFO, logger="app.jobs")
    run_jobs(database_url, kernel, settings, stale["now"])

    failed = [r for r in caplog.records if r.getMessage() == "job failed"]
    assert [(r.__dict__["job"], r.__dict__["error"]) for r in failed] == [
        ("test.broken", "ValueError")
    ]
    assert len(sql("SELECT id FROM sessions WHERE user_id = :id", id=stale["almost"])) == 1
    assert not exists(sql, stale["inactive"])


def test_one_failing_account_is_skipped_and_the_others_deleted(
    database_url: str,
    settings: Settings,
    client: TestClient,
    sql: SqlRunner,
    caplog: pytest.LogCaptureFixture,
) -> None:
    now = datetime.now(UTC)
    _, failing = new_user(client, sql)
    _, other = new_user(client, sql)
    for user_id in (failing, other):
        make_inactive(sql, user_id, now, "13 months")

    async def refuse_one(session: Any, deleted: DeletedUser) -> None:
        if deleted.user_id == failing:
            raise RuntimeError("hook failed")

    caplog.set_level(logging.INFO, logger="app.jobs")
    run_jobs(database_url, kernel_with((110, refuse_one)), settings, now)

    assert exists(sql, failing)
    assert len(sql("SELECT id FROM sessions WHERE user_id = :id", id=failing)) == 1
    assert not exists(sql, other)
    failed = [r for r in caplog.records if r.getMessage() == "job account failed"]
    assert [(r.__dict__["job"], r.__dict__["error"], r.__dict__["user_id"]) for r in failed] == [
        (INACTIVE_ACCOUNTS, "RuntimeError", str(failing))
    ]
    done = [r.__dict__["job"] for r in caplog.records if r.getMessage() == "job done"]
    assert INACTIVE_ACCOUNTS in done


# --- the loop ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (datetime(2026, 12, 3, 2, 59, tzinfo=UTC), datetime(2026, 12, 3, 3, 0, tzinfo=UTC)),
        (datetime(2026, 12, 3, 3, 0, tzinfo=UTC), datetime(2026, 12, 4, 3, 0, tzinfo=UTC)),
        (datetime(2026, 12, 31, 3, 0, 1, tzinfo=UTC), datetime(2027, 1, 1, 3, 0, tzinfo=UTC)),
    ],
)
def test_the_loop_waits_for_the_next_job_hour(now: datetime, expected: datetime) -> None:
    assert next_run(now, 3) == expected


def test_the_loop_sleeps_until_the_job_hour_and_survives_a_failed_run(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_sleep = asyncio.sleep
    sleeps: list[tuple[datetime, float]] = []
    runs: list[datetime] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append((datetime.now(UTC), seconds))
        await real_sleep(0)  # a real await, so a cancel is delivered here

    async def fake_run(*args: Any) -> None:
        runs.append(args[4])
        if len(runs) == 1:
            raise RuntimeError("first run fails")
        task = asyncio.current_task()
        assert task is not None
        task.cancel()

    monkeypatch.setattr(runner.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(runner, "run_jobs_once", fake_run)

    async def go() -> None:
        with pytest.raises(asyncio.CancelledError):
            await job_loop(None, None, build_kernel(), settings)  # type: ignore[arg-type]

    asyncio.run(go())

    assert len(runs) == 2  # the failed first run did not end the loop
    for at, seconds in sleeps[:2]:
        expected = (next_run(at, settings.jobs_hour_utc) - at).total_seconds()
        assert abs(seconds - expected) < 1


def test_the_lifespan_starts_the_loop_only_when_enabled_and_cancels_it_before_dispose(
    database_url: str, settings: Settings, content: ContentSet, monkeypatch: pytest.MonkeyPatch
) -> None:
    events: list[str] = []

    async def fake_loop(*_: Any) -> None:
        events.append("started")
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            events.append("cancelled")
            raise

    monkeypatch.setattr(app_main, "job_loop", fake_loop)

    with TestClient(create_app(build_kernel(), settings, content)):
        pass
    assert events == []

    enabled = settings.model_copy(update={"jobs_enabled": True})
    app: FastAPI = create_app(build_kernel(), enabled, content)
    real_dispose = AsyncEngine.dispose

    async def dispose(self: AsyncEngine, *args: Any, **kwargs: Any) -> None:
        events.append("disposed")
        await real_dispose(self, *args, **kwargs)

    monkeypatch.setattr(AsyncEngine, "dispose", dispose)
    with TestClient(app):
        assert events == ["started"]
    assert events == ["started", "cancelled", "disposed"]
