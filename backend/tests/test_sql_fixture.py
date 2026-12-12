"""The `sql` fixture itself (#477): one loop and one pooled connection per process,
shared by every call, and still one transaction per call."""

import asyncio
import threading
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.shared.persistence.db import create_null_pool_engine
from tests.conftest import SqlRunner


def test_a_failing_statement_raises_and_the_next_call_works(sql: SqlRunner) -> None:
    with pytest.raises(DBAPIError):
        sql("SELECT 1/0")

    assert [tuple(row) for row in sql("SELECT CAST(:n AS integer)", n=7)] == [(7,)]


def test_calls_from_two_threads_at_once_each_get_their_own_result(sql: SqlRunner) -> None:
    """As when the app's worker thread runs a patched function that calls `sql`."""
    start = threading.Barrier(2)
    results: dict[int, Any] = {}
    errors: list[BaseException] = []

    def call(n: int) -> None:
        start.wait()
        try:
            rows = sql("SELECT pg_sleep(0.05), CAST(:n AS integer)", n=n)
            results[n] = rows[0][1]
        except BaseException as error:
            errors.append(error)

    threads = [threading.Thread(target=call, args=(n,), daemon=True) for n in (1, 2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    assert not any(thread.is_alive() for thread in threads)
    assert not errors
    assert results == {1: 1, 2: 2}


def test_calls_share_one_connection_but_each_has_its_own_transaction(sql: SqlRunner) -> None:
    """The #477 fix: one pooled connection per process, from any thread, not one per call."""
    query = "SELECT pg_backend_pid(), txid_current()"
    first = sql(query)[0]
    second = sql(query)[0]
    from_thread: list[Any] = []
    thread = threading.Thread(target=lambda: from_thread.append(sql(query)[0]), daemon=True)
    thread.start()
    thread.join(timeout=10)

    assert not thread.is_alive()
    assert first[0] == second[0] == from_thread[0][0]
    assert first[1] != second[1]


# Any key no other test takes.
LOCK_KEY = 477_477


def test_a_call_while_another_waits_on_a_lock_runs_at_once(
    sql: SqlRunner, database_url: str
) -> None:
    """The test's `sql` call waits on a lock another transaction holds, as on a row lock a
    request holds; a call from the app's worker thread must still run, or neither ends."""
    held, done = threading.Event(), threading.Event()
    released_by_timeout: list[bool] = []

    async def hold() -> None:
        engine = create_null_pool_engine(database_url)
        try:
            async with engine.begin() as connection:
                await connection.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": LOCK_KEY})
                held.set()
                released_by_timeout.append(not await asyncio.to_thread(done.wait, 10))
        finally:
            await engine.dispose()

    async def the_test_waits() -> bool:
        engine = create_null_pool_engine(database_url)
        try:
            for _ in range(250):
                async with engine.connect() as connection:
                    waiting = await connection.scalar(
                        text(
                            "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type ="
                            " 'Lock' AND query LIKE 'SELECT pg_advisory_xact_lock%'"
                        )
                    )
                if waiting:
                    return True
                await asyncio.sleep(0.02)
            return False
        finally:
            await engine.dispose()

    def worker() -> None:
        # The patched function in the request's worker thread: it calls `sql`, and only
        # then does the request (here `hold`) end and let the test's call through.
        try:
            if asyncio.run(the_test_waits()):
                sql("SELECT 1")
        finally:
            done.set()

    holder = threading.Thread(target=lambda: asyncio.run(hold()), daemon=True)
    holder.start()
    assert held.wait(10)
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    sql("SELECT pg_advisory_xact_lock(:k)", k=LOCK_KEY)
    thread.join(10)
    holder.join(10)

    assert not thread.is_alive() and not holder.is_alive()
    assert released_by_timeout == [False]
