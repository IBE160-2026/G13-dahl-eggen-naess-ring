"""The seed-state check (Story 2.9, AD-14, AD-20): `cli seed` and `cli dump-view-fixtures`.

The seed users are made by scripted play from month 1 through the one pipeline, in a
database made just for this module, where a player signs up first, as one may while the
local entrypoint's background seed loads (Story 10.5): `--if-empty` must still make every
seed user. A seed user holds `SEED_UNFINISHED_HASH` until its life is played to its end,
so a seed stopped midway is finished by the next run. AD-7 lets the seed-state check load
the real content: the CI users play `library/test-v1`, the examiner users the newest play
library.

The committed view fixtures (`frontend/src/shared/test/fixtures/views/`) must equal a
fresh dump: an engine or view change that moves a CI user's view fails here until the
fixtures are regenerated (README «Testspillere»).
"""

import asyncio
import dataclasses
import os
import re
import uuid
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app import cli
from app.cli import (
    FIXTURES_DIR,
    SEED_PASSWORD,
    SEED_UNFINISHED_HASH,
    _clear_game_data,
    _seed_request,
    dump_view_fixtures,
    main,
    read_seed_facts,
    seed_email,
    seed_playthrough_id,
    seed_users,
    target_misses,
    view_fixtures,
)
from app.features.life.seeds import EXAMINER_SCENARIOS, first_free_option
from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings, get_settings
from app.shared.api.auth import hash_password, verify_password
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import ContentSet
from app.shared.engine.kernel import Kernel, SeedScenario
from app.shared.persistence.db import create_null_pool_engine, create_sessionmaker
from migrations.config import make_alembic_config
from tests.conftest import TEST_BASE_URL, _recreate_database
from tests.helpers import sign_up

# README «Testspillere»: the lives are played again with the new engine, then dumped.
REGEN = (
    "cd backend && uv run python -m app.cli clear-game-data && uv run python -m app.cli seed "
    "&& uv run python -m app.cli dump-view-fixtures"
)


@pytest.fixture(scope="module")
def kernel() -> Kernel:
    return build_kernel()


@pytest.fixture(scope="module")
def real_content(kernel: Kernel) -> ContentSet:
    return load_content(CONTENT_ROOT, kernel.effect_table)


def _settings(database_url: str) -> Settings:
    return Settings(  # type: ignore[call-arg]
        app_env="ci",
        database_url=database_url,
        public_base_url=TEST_BASE_URL,
        sign_up_limit_per_hour=1_000_000,
        login_failure_limit=1_000_000,
        jobs_enabled=False,
    )


@pytest.fixture(scope="module")
def seed_settings() -> Settings:
    """A migrated database `<db>_test_seed`, made for this module and empty; under
    pytest-xdist one per worker process (`<db>_test_seed_gw0`, ...)."""
    url = make_url(get_settings().database_url)
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    name = f"{url.database}_test_seed_{worker}" if worker else f"{url.database}_test_seed"
    admin = url.render_as_string(hide_password=False)
    asyncio.run(_recreate_database(admin, name))
    seed_url = url.set(database=name).render_as_string(hide_password=False)
    command.upgrade(make_alembic_config(seed_url), "head")
    return _settings(seed_url)


@pytest.fixture(scope="module")
def player(seed_settings: Settings, kernel: Kernel) -> tuple[str, Any]:
    """A player who signed up through the API before the seed read `users`: the address
    and the row."""
    with TestClient(create_app(kernel, seed_settings)) as client:
        email = sign_up(client)["email"]
    return email, _user(seed_settings, email)


@pytest.fixture(scope="module")
def first_seed(
    seed_settings: Settings, real_content: ContentSet, kernel: Kernel, player: tuple[str, Any]
) -> list[str]:
    """`seed --if-empty` on a database with one player and no seed user: its lines."""
    outcome = asyncio.run(seed_users(seed_settings, real_content, kernel, if_empty=True))
    assert not outcome.failed, "\n".join(outcome.lines)
    return outcome.lines


def _rows(settings: Settings, statement: str, **params: Any) -> list[Any]:
    async def run() -> list[Any]:
        engine = create_null_pool_engine(settings.database_url)
        try:
            async with engine.begin() as connection:
                result = await connection.execute(text(statement), params)
                return list(result.all()) if result.returns_rows else []
        finally:
            await engine.dispose()

    return asyncio.run(run())


def _facts(
    settings: Settings, content: ContentSet, kernel: Kernel, scenario: SeedScenario
) -> dict[str, Any]:
    async def run() -> dict[str, Any]:
        engine = create_null_pool_engine(settings.database_url)
        try:
            async with create_sessionmaker(engine)() as db:
                (user_id,) = (
                    await db.execute(
                        text("SELECT id FROM users WHERE email = :e"),
                        {"e": seed_email(scenario.name)},
                    )
                ).one()
                return await read_seed_facts(
                    db, user_id, scenario.nickname, settings, content, kernel
                )
        finally:
            await engine.dispose()

    return asyncio.run(run())


def _user(settings: Settings, email: str) -> Any:
    (row,) = _rows(settings, "SELECT * FROM users WHERE email = :e", e=email)
    return row


def _log(settings: Settings, name: str) -> list[Any]:
    """The seed user's playthrough and action log, in order, without the timestamps."""
    return _rows(
        settings,
        "SELECT p.id, p.seed, p.status, p.current_month, p.state_version, a.request_id, "
        "a.month, a.action, a.result, a.state_version AS logged_version "
        "FROM users u JOIN playthroughs p ON p.user_id = u.id "
        "JOIN action_log a ON a.playthrough_id = p.id WHERE u.email = :e ORDER BY a.id",
        e=seed_email(name),
    )


def _login(settings: Settings, kernel: Kernel, email: str) -> int:
    with TestClient(create_app(kernel, settings)) as client:
        body = {"email": email, "password": SEED_PASSWORD, "stay_logged_in": False}
        return client.post("/api/session", json=body).status_code


def _without_plan(action: Any) -> dict[str, Any]:
    return {key: value for key, value in dict(action).items() if key != "plan_version"}


def _count(settings: Settings, table: str) -> int:
    count: int = _rows(settings, f"SELECT count(*) FROM {table}")[0][0]
    return count


# --- the first seed ------------------------------------------------------------------------


def test_if_empty_after_a_sign_up_makes_every_seed_user_at_its_targets(
    first_seed: list[str],
    seed_settings: Settings,
    real_content: ContentSet,
    kernel: Kernel,
    player: tuple[str, Any],
) -> None:
    # A player signed up first (Story 10.5's background seed): the seed users are still
    # made, and the player's row is untouched.
    email, row = player
    assert _user(seed_settings, email) == row
    assert kernel.seed_scenarios
    for scenario in kernel.seed_scenarios:
        assert any(line.startswith(f"{seed_email(scenario.name)} created") for line in first_seed)
        if scenario.is_ci:
            facts = _facts(seed_settings, real_content, kernel, scenario)
            assert target_misses(scenario, facts) == [], scenario.name
    assert not [line for line in first_seed if line.startswith("FAILED")]
    # An examiner user follows the newest library, so a content PR may move it: while that
    # library is unfrozen its misses only warn (AD-7).
    examiners = tuple(f"WARNING {s.name}:" for s in kernel.seed_scenarios if not s.is_ci)
    warnings = [line for line in first_seed if line.startswith("WARNING")]
    assert all(line.startswith(examiners) for line in warnings), warnings
    # Every run's session is deleted after its last action; the player's stays.
    assert _count(seed_settings, "sessions") == 1
    # Every seed user is finished: it has its password.
    hashes = _rows(seed_settings, "SELECT password_hash FROM users")
    assert SEED_UNFINISHED_HASH not in {h for (h,) in hashes}
    # The step limit (#496) stays far above the longest life: at least ten times its actions.
    longest = _rows(
        seed_settings,
        "SELECT count(*) FROM action_log GROUP BY playthrough_id ORDER BY 1 DESC LIMIT 1",
    )[0][0]
    assert longest * 10 <= cli.SEED_MAX_ACTIONS, longest


def test_the_ci_targets_are_exact(kernel: Kernel) -> None:
    for scenario in kernel.seed_scenarios:
        if scenario.is_ci:
            assert {"status", "pending"} <= set(scenario.targets), scenario.name
            assert not scenario.ranges, scenario.name
        else:
            assert {"age", "balance"} <= set(scenario.ranges), scenario.name


def test_each_action_is_one_log_row_through_the_pipeline(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    newest = real_content.candidate_libraries[-1].name
    for scenario in kernel.seed_scenarios:
        rows = _rows(
            seed_settings,
            "SELECT p.id, p.seed, p.library_version, p.config_version, a.action, a.request_id "
            "FROM users u JOIN playthroughs p ON p.user_id = u.id "
            "JOIN action_log a ON a.playthrough_id = p.id WHERE u.email = :e ORDER BY a.id",
            e=seed_email(scenario.name),
        )
        if not scenario.starts_a_life:
            assert rows == [], scenario.name
            continue
        assert {row.id for row in rows} == {seed_playthrough_id(scenario.name)}
        assert {row.seed for row in rows} == {scenario.seed}
        if scenario.is_ci:
            # The stored choices, as logged; `plan_version` is the view's, filled by the CLI.
            assert [_without_plan(row.action) for row in rows] == [
                _without_plan(a) for a in scenario.actions
            ]
            assert {(row.library_version, row.config_version) for row in rows} == {
                ("test-v1", "test-v1")
            }
        else:
            assert rows[0].action["type"] == "start"
            assert {row.library_version for row in rows} == {newest}
        assert len({row.request_id for row in rows}) == len(rows)


def test_a_seeded_user_logs_in_with_the_shared_password_and_sees_its_month(
    first_seed: list[str], seed_settings: Settings, kernel: Kernel
) -> None:
    # A CI user, whose state is exact. No `content`: create_app loads the real content, so
    # test-v1 is there (the `client` fixture's tree has none).
    with TestClient(create_app(kernel, seed_settings)) as client:
        response = client.post(
            "/api/session",
            json={
                "email": "ci-siste@lifemode.test",
                "password": SEED_PASSWORD,
                "stay_logged_in": False,
            },
        )
        assert response.status_code == 204, response.text
        state = client.get("/api/game").json()["state"]
    assert state["status"] == "active"
    assert state["calendar"]["month"] == 60
    assert state["hub"]["heading"] == "Hjem, desember"


def test_the_committed_view_fixtures_equal_a_fresh_dump(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    files = asyncio.run(view_fixtures(seed_settings, real_content, kernel))
    assert isinstance(files, dict)
    assert set(files) == {f"{s.name}.json" for s in kernel.seed_scenarios if s.is_ci}
    committed = {path.name for path in FIXTURES_DIR.glob("*.json")}
    assert committed == set(files), f"the view fixtures' files differ; regenerate: {REGEN}"
    for name, rendered in sorted(files.items()):
        on_disk = (FIXTURES_DIR / name).read_text(encoding="utf-8")
        assert on_disk == rendered, f"{name} is stale; regenerate: {REGEN}"


def test_the_dump_writes_the_files_and_removes_others(
    first_seed: list[str],
    seed_settings: Settings,
    real_content: ContentSet,
    kernel: Kernel,
    tmp_path: Any,
) -> None:
    (tmp_path / "ci-gone.json").write_text("{}\n", encoding="utf-8")
    # Only stale `ci-*.json` files go: a mistyped `--output` keeps every other file.
    (tmp_path / "package.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "keep.txt").write_text("not a fixture\n", encoding="utf-8")
    assert asyncio.run(dump_view_fixtures(seed_settings, real_content, kernel, tmp_path)) == 0
    names = sorted(path.name for path in tmp_path.iterdir())
    expected = sorted(f"{s.name}.json" for s in kernel.seed_scenarios if s.is_ci)
    assert names == sorted([*expected, "keep.txt", "package.json"])
    raw = (tmp_path / "ci-hendelse.json").read_bytes()
    assert b"\r" not in raw, "LF line ends on every OS"
    text_ = raw.decode("utf-8")
    assert text_.endswith("}\n")
    assert " " in text_, "non-ASCII is kept as written"


def test_the_dump_uses_the_scenarios_nickname_not_the_stored_one(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    # A nickname changed in a local database («Kallenavn» in the menu) never reaches a fixture.
    email = seed_email("ci-resultat")
    _rows(seed_settings, "UPDATE users SET nickname = 'Annet' WHERE email = :e", e=email)
    try:
        files = asyncio.run(view_fixtures(seed_settings, real_content, kernel))
    finally:
        _rows(seed_settings, "UPDATE users SET nickname = 'Mak' WHERE email = :e", e=email)
    assert isinstance(files, dict)
    assert "Annet" not in files["ci-resultat.json"]
    on_disk = (FIXTURES_DIR / "ci-resultat.json").read_text(encoding="utf-8")
    assert files["ci-resultat.json"] == on_disk


def test_the_dump_refuses_a_ci_user_not_named_ci(
    seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    odd = SeedScenario(name="odd", seed=1, library_version="test-v1", targets={"status": "none"})
    refused = asyncio.run(view_fixtures(seed_settings, real_content, _only(kernel, odd)))
    assert refused == "a CI seed user's name must start with 'ci-': odd"


# --- runs on a seeded database ---------------------------------------------------------------


def test_if_empty_does_nothing_when_every_seed_user_is_finished(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    before = (_count(seed_settings, "users"), _count(seed_settings, "action_log"))
    outcome = asyncio.run(seed_users(seed_settings, real_content, kernel, if_empty=True))
    assert not outcome.failed
    assert len(outcome.lines) == 1
    assert "--if-empty seeds nothing" in outcome.lines[0]
    assert (_count(seed_settings, "users"), _count(seed_settings, "action_log")) == before


def test_a_rerun_makes_only_the_missing_user(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    gone = seed_email("ci-resultat")
    _rows(seed_settings, "DELETE FROM users WHERE email = :e", e=gone)
    outcome = asyncio.run(seed_users(seed_settings, real_content, kernel))
    assert not outcome.failed, "\n".join(outcome.lines)
    created = [line for line in outcome.lines if " created" in line]
    assert len(created) == 1 and created[0].startswith(f"{gone} created")
    existing = [line for line in outcome.lines if line.endswith(" exists")]
    assert len(existing) == len(kernel.seed_scenarios) - 1


def test_seed_after_clear_game_data_plays_the_lives_again(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    users = sorted(_rows(seed_settings, "SELECT id, email, password_hash FROM users"))
    asyncio.run(_clear_game_data(seed_settings.database_url))
    # `--if-empty` leaves a finished user without a life: only `seed` plays it again.
    left = asyncio.run(seed_users(seed_settings, real_content, kernel, if_empty=True))
    assert len(left.lines) == 1 and "--if-empty seeds nothing" in left.lines[0]
    assert _count(seed_settings, "playthroughs") == 0
    outcome = asyncio.run(seed_users(seed_settings, real_content, kernel))
    assert not outcome.failed, "\n".join(outcome.lines)
    # The accounts are kept with their own hashes; every life is played again, and ci-ny
    # has none to play.
    assert sorted(_rows(seed_settings, "SELECT id, email, password_hash FROM users")) == users
    for scenario in kernel.seed_scenarios:
        email = seed_email(scenario.name)
        expected = f"{email} played again" if scenario.starts_a_life else f"{email} exists"
        assert any(line.startswith(expected) for line in outcome.lines), scenario.name
        if scenario.is_ci:
            facts = _facts(seed_settings, real_content, kernel, scenario)
            assert target_misses(scenario, facts) == [], scenario.name
    # The same states, so the same views.
    files = asyncio.run(view_fixtures(seed_settings, real_content, kernel))
    assert isinstance(files, dict)
    for name, rendered in files.items():
        assert (FIXTURES_DIR / name).read_text(encoding="utf-8") == rendered, name


class _Stopped(BaseException):
    """The seed process stopped midway: the stack taken down during the seed. Not an
    `Exception`, so the run doesn't count it as a miss and go on to the next user."""


def _stops_in_month(rule: Any, month: int) -> Any:
    def stopping(view: Any) -> dict[str, Any] | None:
        if view.status == "active" and view.calendar.month == month:
            raise _Stopped
        return rule(view)

    return stopping


def test_a_seed_stopped_midway_is_played_again_from_month_1(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    # Frozen, so a miss of the test-only user fails instead of warning.
    frozen = _newest(real_content, frozen=True)
    scenario = SeedScenario(
        name="stoppet",
        seed=1,
        library_version="test-v1",
        rule=first_free_option("save_big", 6),
        targets={"month": 6, "status": "active"},
    )
    email = seed_email(scenario.name)
    clean = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, scenario)))
    assert not clean.failed, clean.lines
    expected = _log(seed_settings, scenario.name)
    assert len(expected) > 6
    _rows(seed_settings, "DELETE FROM users WHERE email = :e", e=email)

    stopped = dataclasses.replace(scenario, rule=_stops_in_month(scenario.rule, 3))
    with pytest.raises(_Stopped):
        asyncio.run(seed_users(seed_settings, frozen, _only(kernel, stopped)))
    (month,) = _rows(
        seed_settings,
        "SELECT p.current_month FROM users u JOIN playthroughs p ON p.user_id = u.id "
        "WHERE u.email = :e",
        e=email,
    )[0]
    assert month == 3
    assert _user(seed_settings, email).password_hash == SEED_UNFINISHED_HASH
    # Nobody can log in to the stopped user, so nobody can have played on its life.
    assert _login(seed_settings, kernel, email) == 401
    # A hard stop (a kill) skips the run's `finally`, leaving its session behind.
    _rows(
        seed_settings,
        "INSERT INTO sessions (id, user_id, created_at, last_seen_at, stay_logged_in, "
        "expires_at) SELECT :id, id, now(), now(), true, now() + interval '30 days' "
        "FROM users WHERE email = :e",
        id=uuid.uuid4(),
        e=email,
    )

    outcome = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, scenario), if_empty=True))
    assert not outcome.failed, outcome.lines
    assert any(line.startswith(f"{email} seeded again: ") for line in outcome.lines)
    assert _log(seed_settings, scenario.name) == expected
    sessions = _rows(
        seed_settings,
        "SELECT s.id FROM sessions s JOIN users u ON u.id = s.user_id WHERE u.email = :e",
        e=email,
    )
    assert sessions == []
    assert _login(seed_settings, kernel, email) == 204
    # Finished now: the next start seeds nothing.
    again = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, scenario), if_empty=True))
    assert len(again.lines) == 1 and "--if-empty seeds nothing" in again.lines[0]


def _fails_in_month(rule: Any, month: int) -> Any:
    """A rule whose run meets an error that may be gone next time (a dropped connection)."""

    def failing(view: Any) -> dict[str, Any] | None:
        if view.status == "active" and view.calendar.month == month:
            raise ConnectionResetError("the database connection dropped")
        return rule(view)

    return failing


def test_a_run_cut_short_by_an_error_other_than_a_refusal_stays_unfinished(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    # Not an `AppError`: the next run may get through, so the user gets no password and
    # isn't finished with a half-played life (a refusal finishes it, see the examiner
    # refused test above).
    frozen = _newest(real_content, frozen=True)
    scenario = SeedScenario(
        name="kort-feil",
        seed=1,
        library_version="test-v1",
        rule=first_free_option("save_big", 5),
        targets={"month": 5, "status": "active"},
    )
    email = seed_email(scenario.name)
    failing = dataclasses.replace(scenario, rule=_fails_in_month(scenario.rule, 3))
    cut = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, failing), if_empty=True))
    assert cut.failed
    assert any("the run stopped: ConnectionResetError" in line for line in cut.lines)
    assert f"{email} stays unfinished: the next run plays its life again" in cut.lines
    assert _user(seed_settings, email).password_hash == SEED_UNFINISHED_HASH
    assert _login(seed_settings, kernel, email) == 401

    outcome = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, scenario), if_empty=True))
    assert not outcome.failed, outcome.lines
    assert any(line.startswith(f"{email} seeded again: ") for line in outcome.lines)
    assert target_misses(scenario, _facts(seed_settings, real_content, kernel, scenario)) == []
    assert _login(seed_settings, kernel, email) == 204


def test_a_life_cut_by_the_step_limit_is_reported_and_finished_like_a_refusal(
    first_seed: list[str],
    seed_settings: Settings,
    real_content: ContentSet,
    kernel: Kernel,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # #496: a rule that never stops would hang `seed`; `SEED_MAX_ACTIONS` stops it with a
    # line naming the user, the count and the month. It stops the same place every run, so
    # it is a refusal: reported, the user finished (its own hash kept), never replayed.
    frozen = _newest(real_content, frozen=True)
    scenario = SeedScenario(
        name="trinngrense",
        seed=1,
        library_version="test-v1",
        rule=first_free_option("save_big", 12),
        targets={"status": "active"},
    )
    email = seed_email(scenario.name)
    # Past the start, the look and the gift, so the cut lands in a later month.
    monkeypatch.setattr(cli, "SEED_MAX_ACTIONS", 8)
    only = _only(kernel, scenario)
    cut = asyncio.run(seed_users(seed_settings, frozen, only, if_empty=True))

    assert cut.failed
    stopped = [line for line in cut.lines if "the run stopped: " in line]
    assert len(stopped) == 1, cut.lines
    match = re.fullmatch(
        rf"FAILED trinngrense: the run stopped: SeedStepLimitError {re.escape(email)} took 8 "
        r"actions without its life stopping \(month (\d+)\): its scenario never ends the run",
        stopped[0],
    )
    assert match, stopped[0]
    # The month named is the one the life stopped in, read back from the user's state.
    facts = _facts(seed_settings, real_content, kernel, scenario)
    assert int(match[1]) == facts["month"] > 1, (match[1], facts)
    # The step limit is the only miss: the targets hold at the cut.
    assert [line for line in cut.lines if line.startswith("FAILED ")] == stopped
    assert not any("stays unfinished" in line for line in cut.lines), cut.lines
    user = _user(seed_settings, email)
    assert user.password_hash != SEED_UNFINISHED_HASH
    assert _rows(seed_settings, "SELECT id FROM sessions WHERE user_id = :u", u=user.id) == []
    assert _login(seed_settings, kernel, email) == 204
    # Finished, so the next start's `--if-empty` doesn't play it again.
    again = asyncio.run(seed_users(seed_settings, frozen, only, if_empty=True))
    assert len(again.lines) == 1 and "--if-empty seeds nothing" in again.lines[0], again.lines

    # Played again after `clear-game-data` and cut again: the user keeps its own hash.
    own = hash_password("eget-passord")
    _rows(seed_settings, "UPDATE users SET password_hash = :h WHERE id = :u", h=own, u=user.id)
    _rows(seed_settings, "DELETE FROM playthroughs WHERE user_id = :u", u=user.id)
    replay = asyncio.run(seed_users(seed_settings, frozen, only))
    assert any(line.startswith(f"{email} played again: ") for line in replay.lines)
    assert any("SeedStepLimitError" in line for line in replay.lines), replay.lines
    assert _user(seed_settings, email).password_hash == own


def test_a_life_whose_connection_breaks_reports_that_error_and_deletes_its_session(
    first_seed: list[str],
    seed_settings: Settings,
    real_content: ContentSet,
    kernel: Kernel,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A life's actions share one connection (#477). When Postgres ends it mid-life, the
    # run's session is deleted on a connection of its own, and the line names the real
    # error, not the delete's "connection is closed".
    frozen = _newest(real_content, frozen=True)
    scenario = SeedScenario(
        name="brutt-tilkobling",
        seed=1,
        library_version="test-v1",
        rule=first_free_option("save_big", 5),
        targets={"month": 5, "status": "active"},
    )
    email = seed_email(scenario.name)
    real = cli.run_game_request
    calls = 0

    async def ends_its_connection_on_the_third_action(db: Any, **kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        if calls == 3:
            await db.execute(text("SELECT pg_terminate_backend(pg_backend_pid())"))
        return await real(db, **kwargs)

    monkeypatch.setattr(cli, "run_game_request", ends_its_connection_on_the_third_action)
    cut = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, scenario), if_empty=True))
    monkeypatch.undo()

    stopped = [line for line in cut.lines if "the run stopped: " in line]
    assert len(stopped) == 1, cut.lines
    assert "terminating connection" in stopped[0]
    assert "connection is closed" not in stopped[0]
    assert f"{email} stays unfinished: the next run plays its life again" in cut.lines
    user = _user(seed_settings, email)
    assert user.password_hash == SEED_UNFINISHED_HASH
    assert _rows(seed_settings, "SELECT id FROM sessions WHERE user_id = :u", u=user.id) == []

    outcome = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, scenario), if_empty=True))
    assert not outcome.failed, outcome.lines
    assert _login(seed_settings, kernel, email) == 204


def test_a_failed_session_delete_does_not_hide_the_error_that_stopped_the_life(
    first_seed: list[str],
    seed_settings: Settings,
    real_content: ContentSet,
    kernel: Kernel,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # If even the delete fails (the database gone), the line still names the error that
    # stopped the life, and the user stays unfinished for the next run.
    frozen = _newest(real_content, frozen=True)
    scenario = SeedScenario(
        name="sletting-feiler",
        seed=1,
        library_version="test-v1",
        rule=_fails_in_month(first_free_option("save_big", 5), 3),
        targets={"month": 5, "status": "active"},
    )

    async def delete_fails(*args: Any) -> None:
        raise OSError("the delete failed too")

    monkeypatch.setattr(cli, "_delete_run_session", delete_fails)
    cut = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, scenario), if_empty=True))

    assert any("the run stopped: ConnectionResetError" in line for line in cut.lines), cut.lines
    assert not any("the delete failed too" in line for line in cut.lines)
    email = seed_email(scenario.name)
    assert f"{email} stays unfinished: the next run plays its life again" in cut.lines


def test_a_missing_and_an_unfinished_user_are_seeded_under_if_empty(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    # A user with no life to start, left unfinished, is finished without a run.
    gone, unfinished = seed_email("ci-resultat"), seed_email("ci-ny")
    _rows(seed_settings, "DELETE FROM users WHERE email = :e", e=gone)
    _rows(
        seed_settings,
        "UPDATE users SET password_hash = :h WHERE email = :e",
        h=SEED_UNFINISHED_HASH,
        e=unfinished,
    )
    outcome = asyncio.run(seed_users(seed_settings, real_content, kernel, if_empty=True))
    assert not outcome.failed, "\n".join(outcome.lines)
    assert any(line.startswith(f"{gone} created: ") for line in outcome.lines)
    assert any(line.startswith(f"{unfinished} seeded again: ") for line in outcome.lines)
    existing = [line for line in outcome.lines if line.endswith(" exists")]
    assert len(existing) == len(kernel.seed_scenarios) - 2
    assert _login(seed_settings, kernel, unfinished) == 204


def test_a_finished_seed_user_played_on_is_never_reset(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    # An examiner who played a seeded life on keeps it over restarts.
    frozen = _newest(real_content, frozen=True)
    scenario = SeedScenario(
        name="spilt-videre",
        seed=1,
        library_version="test-v1",
        rule=first_free_option("save_big", 3),
        targets={"month": 3, "status": "active"},
    )
    email = seed_email(scenario.name)
    seeded = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, scenario)))
    assert not seeded.failed, seeded.lines
    seeded_log = _log(seed_settings, scenario.name)
    with TestClient(create_app(kernel, seed_settings)) as client:
        body = {"email": email, "password": SEED_PASSWORD, "stay_logged_in": False}
        assert client.post("/api/session", json=body).status_code == 204
        state = client.get("/api/game").json()["state"]
        shown: Any = kernel.player_view_type.model_validate(state)
        action = first_free_option("save_big", 4)(shown)
        assert action is not None
        request = {
            "request_id": str(uuid.uuid4()),
            "playthrough_id": str(shown.playthrough_id),
            "month": shown.calendar.month,
            "action": action,
        }
        response = client.post("/api/game/actions", json=request)
        assert response.status_code == 200, response.text
    played_on = _log(seed_settings, scenario.name)
    assert len(played_on) == len(seeded_log) + 1

    plain = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, scenario)))
    assert plain.lines == [f"{email} exists"]
    quiet = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, scenario), if_empty=True))
    assert len(quiet.lines) == 1 and "--if-empty seeds nothing" in quiet.lines[0]
    assert _log(seed_settings, scenario.name) == played_on


def test_a_replay_after_clear_game_data_stopped_midway_is_finished_by_if_empty(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    # `seed` after `clear-game-data` locks the user while its life is played again, so a
    # stop then leaves it unfinished too, and the next start finishes it.
    frozen = _newest(real_content, frozen=True)
    scenario = SeedScenario(
        name="gjenspilt",
        seed=1,
        library_version="test-v1",
        rule=first_free_option("save_big", 4),
        targets={"month": 4, "status": "active"},
    )
    email = seed_email(scenario.name)
    clean = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, scenario)))
    assert not clean.failed, clean.lines
    expected = _log(seed_settings, scenario.name)
    # This user's part of `clear-game-data`, so no other test's life goes.
    _rows(
        seed_settings,
        "DELETE FROM playthroughs WHERE user_id = (SELECT id FROM users WHERE email = :e)",
        e=email,
    )
    stopped = dataclasses.replace(scenario, rule=_stops_in_month(scenario.rule, 2))
    with pytest.raises(_Stopped):
        asyncio.run(seed_users(seed_settings, frozen, _only(kernel, stopped)))
    assert _user(seed_settings, email).password_hash == SEED_UNFINISHED_HASH
    assert _login(seed_settings, kernel, email) == 401

    outcome = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, scenario), if_empty=True))
    assert not outcome.failed, outcome.lines
    assert any(line.startswith(f"{email} seeded again: ") for line in outcome.lines)
    assert _log(seed_settings, scenario.name) == expected
    assert _login(seed_settings, kernel, email) == 204


# --- targets ---------------------------------------------------------------------------------


def _only(kernel: Kernel, *scenarios: SeedScenario) -> Kernel:
    return dataclasses.replace(kernel, seed_scenarios=scenarios)


def _newest(content: ContentSet, *, frozen: bool) -> ContentSet:
    """The content with the newest play library set frozen or not, whatever the real
    manifest says, so these tests hold before and after the content freeze (Story 10.3)."""
    newest = content.candidate_libraries[-1]
    manifest = newest.manifest.model_copy(update={"frozen": frozen})
    changed = newest.model_copy(update={"manifest": manifest})
    return content.model_copy(update={"libraries": {**content.libraries, newest.name: changed}})


def test_the_seed_fills_plan_version_on_every_action_that_carries_it() -> None:
    # AD-21: the CLI fills `plan_version` from the view, on continue and on the month-plan
    # members Epic 6 adds (AD-4); an action without the field gets none.
    shown = SimpleNamespace(plan_version=3, playthrough_id=uuid.uuid4(), calendar=None)
    plan = _seed_request("x", 0, shown, {"type": "place", "plan_version": 0})
    assert plan["action"]["plan_version"] == 3
    go_on = _seed_request("x", 1, shown, {"type": "continue", "plan_version": 0})
    assert go_on["action"]["plan_version"] == 3
    choice = _seed_request("x", 2, shown, {"type": "event_choice", "option": 1})
    assert "plan_version" not in choice["action"]


def test_target_misses_names_the_field_expected_and_got() -> None:
    scenario = SeedScenario(
        name="x", seed=1, targets={"month": 4}, ranges={"age": (15, 16), "balance": (0, None)}
    )
    assert target_misses(scenario, {"month": 4, "age": 15, "balance": 0}) == []
    assert target_misses(scenario, {"month": 3, "age": 17, "balance": -1}) == [
        "month: expected 4, got 3",
        "age: expected 15..16, got 17",
        "balance: expected 0.., got -1",
    ]
    assert target_misses(scenario, {"month": 4, "age": None, "balance": 0}) == [
        "age: expected 15..16, got None"
    ]


def test_a_ci_target_missed_fails_naming_the_user_and_field(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    wrong = SeedScenario(
        name="ci-miss",
        seed=1,
        library_version="test-v1",
        actions=({"type": "start", "life_goal": "save_big", "library_version": "test-v1"},),
        targets={"month": 2},
    )
    outcome = asyncio.run(seed_users(seed_settings, real_content, _only(kernel, wrong)))
    assert outcome.failed
    assert "FAILED ci-miss: month: expected 2, got 1" in outcome.lines


def test_an_examiner_range_missed_warns_while_the_library_is_unfrozen(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    wrong = SeedScenario(
        name="examiner-miss",
        seed=1,
        rule=first_free_option("save_big", 2),
        ranges={"age": (30, 30)},
    )
    unfrozen = _newest(real_content, frozen=False)
    outcome = asyncio.run(seed_users(seed_settings, unfrozen, _only(kernel, wrong)))
    assert not outcome.failed
    assert any(
        line.startswith("WARNING examiner-miss: age: expected 30..30, got 15")
        for line in outcome.lines
    )
    # Once frozen, the same miss fails (AD-7).
    _rows(seed_settings, "DELETE FROM users WHERE email = :e", e=seed_email("examiner-miss"))
    frozen = asyncio.run(
        seed_users(seed_settings, _newest(real_content, frozen=True), _only(kernel, wrong))
    )
    assert frozen.failed
    assert "FAILED examiner-miss: age: expected 30..30, got 15" in frozen.lines


def test_an_examiner_run_refused_warns_while_the_library_is_unfrozen(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    rule = first_free_option("save_big", 60)

    def refused(view: Any) -> dict[str, Any] | None:
        if view.pending == "setup_gift":
            return {"type": "gift_choice", "option": 99}
        return rule(view)

    wrong = SeedScenario(name="examiner-refused", seed=1, rule=refused)
    unfrozen = _newest(real_content, frozen=False)
    outcome = asyncio.run(seed_users(seed_settings, unfrozen, _only(kernel, wrong)))
    assert not outcome.failed
    assert any(
        "WARNING examiner-refused: the run stopped: AppError invalid_option" in line
        for line in outcome.lines
    )
    # A run ending in a refusal is over, not stopped: the user is finished all the same.
    email = seed_email("examiner-refused")
    assert _user(seed_settings, email).password_hash != SEED_UNFINISHED_HASH
    assert _login(seed_settings, kernel, email) == 204
    again = asyncio.run(seed_users(seed_settings, unfrozen, _only(kernel, wrong), if_empty=True))
    assert len(again.lines) == 1 and "--if-empty seeds nothing" in again.lines[0]


def test_the_unfinished_hash_is_bcrypt_shaped_and_matches_no_password() -> None:
    # bcrypt-shaped, so a login on it answers 401, not 500.
    assert len(SEED_UNFINISHED_HASH) == 60
    assert verify_password(SEED_PASSWORD, SEED_UNFINISHED_HASH) is False
    assert verify_password("", SEED_UNFINISHED_HASH) is False


def test_the_examiner_rule_reaches_each_target_on_test_content(
    first_seed: list[str], seed_settings: Settings, real_content: ContentSet, kernel: Kernel
) -> None:
    # The examiner users play the newest library, so their misses only warn while it is
    # unfrozen. Here the same rule plays `library/test-v1`, which content PRs never touch,
    # with the newest library frozen: a broken rule (a view field renamed, a pending step it
    # doesn't answer) or a missed target fails, so `midt-i-livet` can't stop in January.
    pinned = tuple(
        dataclasses.replace(s, name=f"{s.name}-test-v1", library_version="test-v1")
        for s in EXAMINER_SCENARIOS
    )
    frozen = _newest(real_content, frozen=True)
    outcome = asyncio.run(seed_users(seed_settings, frozen, _only(kernel, *pinned)))
    assert not outcome.failed, outcome.lines
    for scenario in pinned:
        email = seed_email(scenario.name)
        assert any(line.startswith(f"{email} created:") for line in outcome.lines)
        facts = _facts(seed_settings, real_content, kernel, scenario)
        assert target_misses(scenario, facts) == [], scenario.name


# --- the command line ------------------------------------------------------------------------


@pytest.fixture
def ci_env(clean_env: pytest.MonkeyPatch, seed_settings: Settings) -> Iterator[None]:
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", seed_settings.database_url)
    yield


def test_the_seed_command_with_if_empty_exits_0_and_writes_nothing(
    first_seed: list[str], seed_settings: Settings, ci_env: None
) -> None:
    before = (_count(seed_settings, "users"), _count(seed_settings, "action_log"))
    assert main(["seed", "--if-empty"]) == 0
    assert (_count(seed_settings, "users"), _count(seed_settings, "action_log")) == before


def test_the_seed_command_exits_1_when_a_ci_target_is_missed(
    first_seed: list[str], ci_env: None, kernel: Kernel, monkeypatch: pytest.MonkeyPatch
) -> None:
    wrong = SeedScenario(
        name="ci-exit",
        seed=1,
        library_version="test-v1",
        actions=({"type": "start", "life_goal": "save_big", "library_version": "test-v1"},),
        targets={"month": 2},
    )
    monkeypatch.setattr("app.cli.build_kernel", lambda: _only(kernel, wrong))
    assert main(["seed"]) == 1


def test_the_dump_command_writes_the_ci_views_to_output(
    first_seed: list[str], ci_env: None, kernel: Kernel, tmp_path: Any
) -> None:
    assert main(["dump-view-fixtures", "--output", str(tmp_path)]) == 0
    names = sorted(path.name for path in tmp_path.iterdir())
    assert names == sorted(f"{s.name}.json" for s in kernel.seed_scenarios if s.is_ci)


# --- refusals --------------------------------------------------------------------------------


@pytest.fixture
def playtest_env(clean_env: pytest.MonkeyPatch, seed_settings: Settings) -> Iterator[None]:
    clean_env.setenv("APP_ENV", "playtest")
    clean_env.setenv("DATABASE_URL", seed_settings.database_url)
    clean_env.setenv("PUBLIC_BASE_URL", "https://lifemode.example")
    clean_env.setenv("JWT_SECRET", "x" * 40)
    clean_env.setenv("HASH_SECRET", "y" * 40)
    yield


def test_seed_refuses_in_the_playtest_and_writes_nothing(
    first_seed: list[str],
    seed_settings: Settings,
    playtest_env: None,
    capsys: pytest.CaptureFixture[str],
) -> None:
    before = (_count(seed_settings, "users"), _count(seed_settings, "action_log"))
    assert main(["seed"]) == 1
    assert main(["seed", "--if-empty"]) == 1
    err = capsys.readouterr().err
    assert "Testspillere lages bare i local og ci, ikke i playtest." in err
    assert (_count(seed_settings, "users"), _count(seed_settings, "action_log")) == before


def test_the_seed_core_refuses_outside_local_and_ci(
    seed_settings: Settings,
    real_content: ContentSet,
    kernel: Kernel,
    capsys: pytest.CaptureFixture[str],
) -> None:
    playtest = Settings(  # type: ignore[call-arg]
        app_env="playtest",
        database_url=seed_settings.database_url,
        public_base_url="https://lifemode.example",
        jwt_secret="x" * 40,
        hash_secret="y" * 40,
    )
    outcome = asyncio.run(seed_users(playtest, real_content, kernel))
    assert outcome.failed and outcome.lines == []
    assert "ikke i playtest" in capsys.readouterr().err


def test_a_dump_before_the_seed_names_the_missing_user_and_writes_nothing(
    settings: Settings,
    real_content: ContentSet,
    kernel: Kernel,
    tmp_path: Any,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The session test database: no test makes a seed user there.
    assert asyncio.run(dump_view_fixtures(settings, real_content, kernel, tmp_path)) == 1
    err = capsys.readouterr().err
    assert "ci-ny@lifemode.test is missing" in err
    assert "python -m app.cli seed" in err
    assert list(tmp_path.iterdir()) == []


def test_the_seed_ids_are_fixed() -> None:
    assert seed_playthrough_id("ci-start") == seed_playthrough_id("ci-start")
    assert seed_playthrough_id("ci-start") != seed_playthrough_id("ci-gave")
    assert seed_playthrough_id("ci-start").version == 5
    assert isinstance(seed_playthrough_id("x"), uuid.UUID)
