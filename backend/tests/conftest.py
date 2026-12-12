"""Shared fixtures for the real-app and database tests.

The database tests run against Postgres 17 with the migrated schema, in a
dedicated database `<db>_test` next to the one `DATABASE_URL` names. It is
dropped, created and migrated once per test session. Under pytest-xdist (`-n auto`)
each worker process has its own, `<db>_test_gw0` and so on.

The app gets its content from the `content` fixture: a small tree written once per
session by `tests.content_fixtures.Tree`, so no test reads the play library (AD-7).
The exceptions are AD-7's four CI steps that may load a play library: the content check,
the seed-state check, the replay check (`test_replay.py`) and the month timing gate
(`test_month_p90.py`). The timing gate builds its own app on the play library, because
the month must be timed over the real library; it asserts timing only, never content.
"""

import asyncio
import os
import threading
from collections.abc import Callable, Iterator, Sequence
from typing import Any

import pytest
from alembic import command
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Row, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine

from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings, get_settings
from app.shared.api import auth
from app.shared.content.loader import load_content
from app.shared.engine.content_model import ContentSet
from app.shared.persistence.db import create_app_engine, create_null_pool_engine
from app.shared.tests.engine_fixtures import crisis_event
from migrations.config import make_alembic_config
from tests.content_fixtures import (
    EFFECTS,
    FAMILY_HELP_KIND,
    Tree,
    family_event,
    message,
    open_options,
)

SETTINGS_ENV = (
    "APP_ENV",
    "DATABASE_URL",
    "PUBLIC_BASE_URL",
    "JWT_SECRET",
    "HASH_SECRET",
    "DB_POOL_SIZE",
    "LOG_LEVEL",
    "SIGN_UP_LIMIT_PER_HOUR",
    "PASSWORD_MIN_LENGTH",
    "PASSWORD_MAX_LENGTH",
    "NICKNAME_MIN_LENGTH",
    "NICKNAME_MAX_LENGTH",
    "SESSION_IDLE_MINUTES",
    "SESSION_STAY_DAYS",
    "LOGIN_FAILURE_LIMIT",
    "LOGIN_FAILURE_WINDOW_MINUTES",
    "LOGIN_PAUSE_MINUTES",
    "RECAP_THRESHOLD_S",
    "SAVING_NOTICE_S",
    "IDLE_REFETCH_S",
    "RESET_LINK_MINUTES",
    "RESET_PER_ADDRESS_PER_MINUTE",
    "RESET_PER_ADDRESS_PER_DAY",
    "RESET_DAILY_CAP",
    "RESEND_API_KEY",
    "EMAIL_FROM",
    "JOBS_ENABLED",
    "JOBS_HOUR_UTC",
    "ACCOUNT_INACTIVE_MONTHS",
    "PLAYTEST_RECORDS",
    "MONTH_P90_BOUND_MS",
)


def _test_database_url(database_url: str) -> str:
    """`<db>_test`, or `<db>_test_gw0`, `<db>_test_gw1`, ... when pytest-xdist runs the
    suite in several processes: each process gets its own database."""
    url = make_url(database_url)
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    name = f"{url.database}_test_{worker}" if worker else f"{url.database}_test"
    return url.set(database=name).render_as_string(hide_password=False)


async def _recreate_database(admin_url: str, name: str) -> None:
    engine = create_null_pool_engine(admin_url).execution_options(isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as connection:
            await connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            await connection.execute(text(f'CREATE DATABASE "{name}"'))
    finally:
        await engine.dispose()


@pytest.fixture(scope="session")
def database_url() -> str:
    """The migrated test database. Needs APP_ENV and DATABASE_URL (README)."""
    admin_url = get_settings().database_url
    test_url = _test_database_url(admin_url)
    database = make_url(test_url).database
    assert database is not None
    asyncio.run(_recreate_database(admin_url, database))
    command.upgrade(make_alembic_config(test_url), "head")
    return test_url


# bcrypt's lowest cost for the hashes the tests make: a password check is then a few ms,
# not a quarter of a second. The app's own cost is untouched, and DUMMY_HASH, made at
# import, keeps it (test_login checks that).
TEST_BCRYPT_ROUNDS = 4


def pytest_configure(config: pytest.Config) -> None:
    auth.BCRYPT_ROUNDS = TEST_BCRYPT_ROUNDS


# Every TestClient request comes from one network, so the sign-up and login limits are
# raised here; the limit tests build their own settings with a small one (AD-14).
TEST_SIGN_UP_LIMIT = 1_000_000
TEST_LOGIN_FAILURE_LIMIT = 1_000_000
# Reset links are built on it (Story 1.5).
TEST_BASE_URL = "http://localhost:8080"


@pytest.fixture
def settings(database_url: str) -> Settings:
    return Settings(  # type: ignore[call-arg]
        app_env="ci",
        database_url=database_url,
        public_base_url=TEST_BASE_URL,
        sign_up_limit_per_hour=TEST_SIGN_UP_LIMIT,
        login_failure_limit=TEST_LOGIN_FAILURE_LIMIT,
        # The job tests run the jobs by hand (`run_jobs_once`).
        jobs_enabled=False,
    )


@pytest.fixture(scope="session")
def content(tmp_path_factory: pytest.TempPathFactory) -> ContentSet:
    tree = Tree(tmp_path_factory.mktemp("content"))
    # Open options (Story 5.4): the part-time job's item (taken with `take_job`, Story
    # 6.3), the moped licence, so the API has a valid `take_option` from month 13, and the
    # moped with no condition, bought with `buy_moped` (Story 8.3).
    tree.library["options"] = open_options("part_time_job", "moped_licence", "moped")
    # Story 7.4: the family event E-090 and its effect kind, for `ask_family`.
    tree.library["events"]["E-090"] = family_event()
    tree.library["lists"]["effect_kinds"].append(FAMILY_HELP_KIND)
    # Story 7.7: a below-zero crisis event, for `crisis_choice`.
    tree.library["events"]["E-130"] = crisis_event("E-130", "below_zero")
    # Story 8.4: the gift moped's drawn offer, with its chance set to 0 so it never arrives
    # in a played life; a test that needs it puts it among the arrivals (`add_arrived`).
    # Unlike v1's, it has no required flag and comes from Emma: this test content's lists
    # have neither `has_moped_licence` nor the sender `family`, and its moped item needs no
    # licence either.
    tree.configs["v1"]["figures"]["gift_moped_chance"]["value"] = "0"
    tree.library["messages"]["M-081"] = message(
        "M-081",
        "Du kan få en moped, {nickname}.",
        {
            "type": "drawn_offer",
            "offer": "gift_moped",
            "chance": "gift_moped_chance",
            "blocks_flags": ["owns_moped"],
        },
        sender="emma",
    ) | {"kind": "offer"}
    return load_content(tree.write(), EFFECTS)


@pytest.fixture
def app(settings: Settings, content: ContentSet) -> FastAPI:
    return create_app(build_kernel(), settings, content)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """No settings variable set, so each settings test states exactly what it uses."""
    for name in SETTINGS_ENV:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


SqlRunner = Callable[..., Sequence[Row[Any]]]


async def _run_sql(engine: AsyncEngine, sql: str, params: dict[str, Any]) -> Sequence[Row[Any]]:
    async with engine.begin() as connection:
        result = await connection.execute(text(sql), params)
        return result.all() if result.returns_rows else []


async def _run_sql_alone(database_url: str, sql: str, params: dict[str, Any]) -> Sequence[Row[Any]]:
    engine = create_null_pool_engine(database_url)
    try:
        return await _run_sql(engine, sql, params)
    finally:
        await engine.dispose()


class _SqlSession:
    """The loop and the one pooled connection every `sql` call of a process shares (#477).

    A loop and a connection per call left a loopback socket pair and a TCP connection in
    `TIME_WAIT` for each of thousands of calls, which on Windows ran out of socket buffers
    (WinError 10055). The runner never sets the global loop (`loop_factory`), so
    pytest-asyncio's own loops are untouched.

    A call that finds the shared connection busy runs on a loop and connection of its own,
    as every call did before, so calls never wait for each other: a patched function the
    app runs in its worker thread may call `sql` while the test's own `sql` call waits on a
    row lock that request holds.
    """

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.runner = asyncio.Runner(loop_factory=asyncio.new_event_loop)
        self.engine = create_app_engine(database_url, pool_size=1)
        self.lock = threading.Lock()

    def run(self, statement: str, params: dict[str, Any]) -> Sequence[Row[Any]]:
        if not self.lock.acquire(blocking=False):
            return asyncio.run(_run_sql_alone(self.database_url, statement, params))
        try:
            return self.runner.run(_run_sql(self.engine, statement, params))
        finally:
            self.lock.release()

    def close(self) -> None:
        with self.lock:
            try:
                self.runner.run(self.engine.dispose())
            finally:
                self.runner.close()


@pytest.fixture(scope="session")
def sql_session(database_url: str) -> Iterator[_SqlSession]:
    session = _SqlSession(database_url)
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def sql(sql_session: _SqlSession) -> SqlRunner:
    """Runs one statement on the test database in its own transaction: `sql("...", x=1)`.

    Calls share one connection per worker process, so use `SET LOCAL` and
    transaction-level locks, never session state (plain `SET`, session advisory locks,
    temp tables): the pool's reset on return only rolls back.
    """

    def run(statement: str, **params: Any) -> Sequence[Row[Any]]:
        return sql_session.run(statement, params)

    return run


# --- the playtest CLI (Stories 1.8 and 10.2) ----------------------------------------


@pytest.fixture
def tester_codes(sql: SqlRunner) -> Iterator[None]:
    """`tester_codes` is shared by the whole session: empty at the start and the end."""
    sql("DELETE FROM tester_codes")
    yield
    sql("DELETE FROM tester_codes")


@pytest.fixture
def cli_env(
    clean_env: pytest.MonkeyPatch, database_url: str, tester_codes: None
) -> pytest.MonkeyPatch:
    """`python -m app.cli playtest ...` on the test database, with the switch on."""
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", database_url)
    clean_env.setenv("PLAYTEST_RECORDS", "true")
    return clean_env
