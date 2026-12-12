"""The `sql` fixture itself (#477): one loop and one pooled connection per process,
shared by every call, and still one transaction per call."""

import threading
from typing import Any

import pytest
from sqlalchemy.exc import DBAPIError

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
