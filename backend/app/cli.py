"""Composition root: command-line tools (AD-21).

- `python -m app.cli schema wait`: wait until the database answers.
- `python -m app.cli schema upgrade`: run the Alembic migrations to head (AD-3).
- `python -m app.cli schema check-head`: exit 1 if the database is behind the code's
  Alembic head (or never migrated). A database at a revision the code doesn't know is
  ahead of it, from a later deploy, and passes with a warning, since migrations only add.
  Read-only. The playtest entrypoint runs it before Uvicorn, so a skipped `preDeploy`
  can't start new code on an old schema, and an older deployment can still restart or be
  rolled back to after a newer one migrated (AD-14, Story 1.9).
- `python -m app.cli openapi --output <path>`: write the OpenAPI schema (AD-13).
- `python -m app.cli reset-link <email>`: print a one-time reset link for the user
  (FR-3, NFR-11). The team uses it in the playtest, where no email is sent. Neither the
  address nor the link is ever logged (NFR-3).
- `python -m app.cli content check [--root <path>] [--no-runs]`: the content check (FR-58,
  AD-7): the item check and the library gates on every version, then the seeded runs on
  each candidate library (`app.seeded_runs`, Story 8.11), built here with
  `build_kernel()` since they need every slice's registrations. `--no-runs` leaves the
  runs out. It prints one report and the time it took, and exits 1 iff a gate fails.
- `python -m app.cli content fingerprint [--root <path>]`: each version's fingerprint,
  for the manifest of a version being frozen (AD-7). Only a version whose files all
  loaded and checked gets one; any error exits 1 (Story 10.3).
- `python -m app.cli clear-game-data [--yes]`: delete every playthrough, action log row and
  seen disclosure (Story 9.3); accounts are kept (AD-7, #123). Outside `local`/`ci` it
  needs `--yes`.
- `python -m app.cli seed [--if-empty]`: make the seed users, one per seed scenario in
  the kernel, by scripted play from month 1 through the one pipeline (Story 2.9, AD-4,
  AD-20). Only in `local`/`ci`. A seed user gets its password only once its life has
  been played to its end; until then it holds `SEED_UNFINISHED_HASH`, which no password
  matches. Every run makes the users that are missing, and deletes and plays again from
  month 1 the life of a user still holding that hash (a seed stopped midway). Without
  `--if-empty` it also plays the life again for a finished user whose scenario starts one
  but who has none (after `clear-game-data`); it gets its old hash back, or `testspiller`
  if that replay is stopped and the next run finishes it. With `--if-empty` it does
  nothing when every seed user exists and is finished; the local entrypoint runs it so on
  every start. A finished user is never reset, whatever has been played on it since. Only
  seed users are read or written, and a run holds an advisory lock, so a second run waits.
  After each user it checks the user's targets: a CI user's miss exits 1; an examiner
  user's miss or error warns while the newest library is unfrozen and exits 1 once it is
  frozen (AD-7). A run stopped short of its targets by an error other than a refusal (a
  dropped connection, a timeout) leaves the user unfinished, so the next run plays it
  again. Every password is `testspiller`.
- `python -m app.cli dump-view-fixtures [--output <dir>]`: write each CI seed user's
  player view as JSON for the Vitest fixtures (default
  `frontend/src/shared/test/fixtures/views/`), then remove the folder's other `ci-*.json`
  files, so a mistyped `--output` never deletes another JSON file (AD-20).
  `tests/test_seed.py` fails when the committed files are stale.
- Every command a slice registers in the kernel (`add_cli_command`, AD-21), e.g.
  `python -m app.cli playtest ...` (Story 1.8).
"""

import argparse
import asyncio
import contextlib
import json
import logging
import sys
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from alembic import command
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from pydantic import BaseModel, TypeAdapter
from sqlalchemy import delete, exists, insert, select, text, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.features.account.reset_links import create_reset_link
from app.features.account.validation import is_valid_email, normalize_email
from app.features.life.seeds import seed_facts
from app.main import create_app
from app.registry import build_kernel
from app.seeded_runs import library_runs
from app.settings import Settings, get_settings
from app.shared.api.auth import create_session, hash_password
from app.shared.api.errors import AppError
from app.shared.api.logging import configure_logging
from app.shared.api.schema import render_openapi
from app.shared.content.check_runner import run_content_check
from app.shared.content.loader import collect_content, load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import ContentSet
from app.shared.engine.kernel import Kernel, SeedScenario
from app.shared.engine.state import load_state
from app.shared.engine.view import view
from app.shared.persistence.db import create_null_pool_engine, create_sessionmaker
from app.shared.persistence.game import StartOverride, run_game_request, start_versions
from app.shared.persistence.models import Playthrough, User, UserSession
from migrations.config import make_alembic_config

logger = logging.getLogger("app.cli")

WAIT_ATTEMPTS = 60
WAIT_INTERVAL_S = 1.0
NO_SUCH_USER = "Ingen bruker med den e-posten."
NO_BASE_URL = "PUBLIC_BASE_URL må være satt for å lage en lenke."

# --- seed users (Story 2.9) -----------------------------------------------------------------

# The namespace of the seed users' playthrough and request ids: uuid5 under it, so seeded
# states and dumped views are the same on every run. Never change it: the fixtures hold it.
SEED_NAMESPACE = uuid.UUID("5eed2009-0000-4000-8000-000000000209")
SEED_PASSWORD = "testspiller"
# A seed user's `password_hash` until its life has been played to its end: bcrypt-shaped,
# so a login checks it and answers 401 (a malformed hash would raise), and no password
# matches it. It marks the user unfinished and locks it in one: nobody can have played on
# a life the next run deletes and plays again. Any other hash marks the user finished.
# Both base64 parts end in `.`, so their unused low bits are zero (canonical bcrypt).
SEED_UNFINISHED_HASH = "$2b$12$SeedUnfinishedNoLogin.SeedUnfinishedNoPasswordMatche."
# The Postgres advisory lock a seed run holds from start to end, so a second run (`seed`
# while the background `seed --if-empty` loads) waits instead of deleting a life the first
# is playing; it then finds those users finished. Derived from SEED_NAMESPACE.
SEED_LOCK_KEY = SEED_NAMESPACE.int >> 64  # 0x5eed200900004000, a positive bigint
SEED_EMAIL_DOMAIN = "lifemode.test"
SEED_ENVIRONMENTS = ("local", "ci")
SEED_REFUSED = "Testspillere lages bare i local og ci, ikke i {env}. Ingenting ble endret."
SEED_COMMAND = "python -m app.cli seed"
# The most actions a seed user's life may take before `_play_seed` stops it (#496): a rule
# that never returns None would otherwise hang `seed`, and the entrypoint's background
# seed, for ever (the CLI has no timeout). The longest life is 180 actions today
# (`slutt-ekte-seier`: 60 months with events, crises and a job); 2 000 is over ten times
# that, about 33 a month, so content growth won't reach it, while a stuck rule still stops
# within a minute or two.
SEED_MAX_ACTIONS = 2_000
# The versions every dumped view renders its start screen from, so the fixtures depend
# only on test content and the engine (AD-20).
FIXTURE_VERSIONS = ("test-v1", "test-v1")
REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = REPO_ROOT / "frontend" / "src" / "shared" / "test" / "fixtures" / "views"
# Every CI seed user's name starts with it, and the dump removes only stale files named so.
CI_FIXTURE_PREFIX = "ci-"


async def _database_error(database_url: str) -> str | None:
    """None when the database answers, else the error's type name."""
    engine = create_null_pool_engine(database_url)
    try:
        async with asyncio.timeout(5):
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        return None
    except Exception as exc:
        return type(exc).__name__
    finally:
        await engine.dispose()


def schema_wait() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    for attempt in range(1, WAIT_ATTEMPTS + 1):
        error = asyncio.run(_database_error(settings.database_url))
        if error is None:
            logger.info("database answers")
            return 0
        logger.info(
            "waiting for the database (attempt %d of %d)",
            attempt,
            WAIT_ATTEMPTS,
            extra={"error": error},
        )
        time.sleep(WAIT_INTERVAL_S)
    logger.error("database did not answer")
    return 1


def schema_upgrade() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    command.upgrade(make_alembic_config(settings.database_url), "head")
    logger.info("schema at head")
    return 0


async def _database_heads(database_url: str) -> set[str]:
    """The revisions in the database's alembic_version table; empty when there is none."""
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.connect() as connection:
            heads = await connection.run_sync(
                lambda sync: MigrationContext.configure(sync).get_current_heads()
            )
            return set(heads)
    finally:
        await engine.dispose()


def _code_heads() -> set[str]:
    return set(ScriptDirectory.from_config(make_alembic_config()).get_heads())


def _code_revisions() -> set[str]:
    """Every revision the code's migrations know, heads included."""
    script = ScriptDirectory.from_config(make_alembic_config())
    return {revision.revision for revision in script.walk_revisions()}


def schema_check_head() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    database = asyncio.run(_database_heads(settings.database_url))
    code = _code_heads()
    if database - _code_revisions():
        # A revision this code doesn't know was written by newer code: a later deploy's
        # preDeploy migrated, and this is the older deployment Railway kept or rolled
        # back to. Migrations only add (AD-14), so older code runs on the newer schema.
        logger.warning(
            "schema ahead of the code: database %s, code %s",
            ", ".join(sorted(database)),
            ", ".join(sorted(code)),
        )
        return 0
    if database != code:
        # Revision ids only: no data, nothing personal. In the message, since the log
        # writes only the fields it allows (FIELDS in app.shared.api.logging).
        logger.error(
            "schema not at head: database %s, code %s",
            ", ".join(sorted(database)) or "none",
            ", ".join(sorted(code)),
        )
        return 1
    logger.info("schema at head")
    return 0


def openapi(output: Path) -> int:
    # The schema doesn't depend on content, so it is written without loading any.
    app = create_app(build_kernel(), content=ContentSet(configs={}, libraries={}))
    output.write_text(render_openapi(app), encoding="utf-8")
    return 0


async def _reset_link(settings: Settings, email: str) -> str | None:
    """A new link for the user with this normalized address, or None when there is none."""
    engine = create_null_pool_engine(settings.database_url)
    try:
        async with create_sessionmaker(engine)() as db, db.begin():
            user_id = await db.scalar(select(User.id).where(User.email == email))
            if user_id is None:
                return None
            return await create_reset_link(db, user_id, datetime.now(UTC), settings)
    finally:
        await engine.dispose()


def reset_link(raw_email: str) -> int:
    """Prints the link to stdout, or a refusal to stderr. Logs nothing about either."""
    settings = get_settings()
    if not settings.public_base_url:
        print(NO_BASE_URL, file=sys.stderr)
        return 1
    email = normalize_email(raw_email)
    # A malformed address (NUL, a lone surrogate) never reaches Postgres.
    link = asyncio.run(_reset_link(settings, email)) if is_valid_email(email) else None
    if link is None:
        print(NO_SUCH_USER, file=sys.stderr)
        return 1
    print(link)
    return 0


def content_check(root: Path, *, runs: bool = True) -> int:
    """The item check and the library gates on every version, then, unless `runs` is
    false, the seeded runs on each candidate library with every slice's registrations
    (Story 8.11, AD-21); one report, exit 1 iff it isn't ok."""
    started = time.perf_counter()
    kernel = build_kernel()
    played = library_runs(kernel) if runs else None
    report = run_content_check(root, kernel.effect_table, played)
    for line in report.lines():
        print(line)
    print(f"content check took {time.perf_counter() - started:.1f} s")
    return 0 if report.ok else 1


def content_fingerprint(root: Path) -> int:
    """Each version's fingerprint, only for a version every file of which loaded and
    checked; its only errors left may be the freeze's own (the fingerprint mismatch, a
    frozen library naming an unfrozen config), so the freeze workflow prints the values to
    write. Every error goes to stderr, and any error exits 1 (AD-7, Story 10.3)."""
    result = collect_content(root, build_kernel().effect_table)
    for version, value in result.fingerprints.items():
        print(f"{version} {value}")
    for error in result.errors:
        print(f"ERROR {error}", file=sys.stderr)
    return 1 if result.errors else 0


async def _clear_game_data(database_url: str) -> tuple[int, int, int]:
    engine = create_null_pool_engine(database_url)
    try:
        async with engine.begin() as connection:
            logged = await connection.execute(text("DELETE FROM action_log"))
            played = await connection.execute(text("DELETE FROM playthroughs"))
            # The seen «Forenklet» notes too (Story 9.3): after the freeze's clear, the
            # testers meet every disclosure for the first time again.
            seen = await connection.execute(text("DELETE FROM seen_disclosures"))
            return played.rowcount, logged.rowcount, seen.rowcount
    finally:
        await engine.dispose()


def clear_game_data(yes: bool) -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    if settings.app_env not in ("local", "ci") and not yes:
        print(
            f"clear-game-data deletes every playthrough in {settings.app_env}; "
            "run it again with --yes to go ahead",
            file=sys.stderr,
        )
        return 1
    played, logged, seen = asyncio.run(_clear_game_data(settings.database_url))
    logger.info(
        "game data cleared",
        extra={"playthroughs": played, "action_log": logged, "seen_disclosures": seen},
    )
    print(f"deleted {played} playthroughs, {logged} action log rows and {seen} seen disclosures")
    return 0


def seed_email(name: str) -> str:
    return f"{name}@{SEED_EMAIL_DOMAIN}"


def seed_playthrough_id(name: str) -> uuid.UUID:
    return uuid.uuid5(SEED_NAMESPACE, name)


def seed_library(scenario: SeedScenario, content: ContentSet) -> str:
    """The library a scenario's start pins: its own, or the newest play library."""
    if scenario.library_version is not None:
        return scenario.library_version
    return content.candidate_libraries[-1].name


def target_misses(scenario: SeedScenario, facts: Mapping[str, Any]) -> list[str]:
    """Each target or range the facts miss, as «<field>: expected <x>, got <y>»."""
    misses = [
        f"{name}: expected {expected!r}, got {facts.get(name)!r}"
        for name, expected in scenario.targets.items()
        if facts.get(name) != expected
    ]
    for name, (low, high) in scenario.ranges.items():
        got = facts.get(name)
        inside = isinstance(got, int) and (low is None or got >= low)
        inside = inside and (high is None or got <= high)
        if not inside:
            span = f"{'' if low is None else low}..{'' if high is None else high}"
            misses.append(f"{name}: expected {span}, got {got!r}")
    return misses


class SeedStepLimitError(RuntimeError):
    """A seed user's life took `SEED_MAX_ACTIONS` actions without stopping (#496). Never a
    full life, so the user always stays unfinished."""


@dataclass
class SeedOutcome:
    """What `seed` printed and whether it failed."""

    failed: bool = False
    lines: list[str] = field(default_factory=list)


def _seed_request(name: str, index: int, shown: Any, action: Mapping[str, Any]) -> dict[str, Any]:
    """The request for `action` on the view `shown`: the ids, month and (on every action
    that carries it) `plan_version` from the view, the `request_id` from the scenario and
    the index."""
    filled = dict(action)
    # Every action that carries `plan_version` (continue, and the month-plan members from
    # Epic 6, AD-4) gets the view's, as AD-21 says.
    if "plan_version" in filled:
        filled["plan_version"] = shown.plan_version
    return {
        "request_id": str(uuid.uuid5(SEED_NAMESPACE, f"{name}/{index}")),
        "playthrough_id": str(shown.playthrough_id) if shown.playthrough_id else None,
        "month": shown.calendar.month if shown.calendar is not None else 1,
        "action": filled,
    }


async def _delete_run_session(
    sessionmaker: async_sessionmaker[AsyncSession], session_id: uuid.UUID
) -> None:
    async with sessionmaker() as db, db.begin():
        await db.execute(delete(UserSession).where(UserSession.id == session_id))


async def _play_seed(
    engine: AsyncEngine,
    scenario: SeedScenario,
    user_id: uuid.UUID,
    settings: Settings,
    content: ContentSet,
    kernel: Kernel,
) -> None:
    """The scenario's life from month 1, each action through `run_game_request` in its own
    transaction under a session made for the run and deleted after it. Raises on a
    refusal (`AppError`), a rule's error, or `SeedStepLimitError` before action number
    `SEED_MAX_ACTIONS + 1` (#496).

    The actions share one connection, not one each: a life is hundreds of actions, and a
    connection per action ran Windows out of sockets in the tests (WinError 10055, #477).
    The session is made and deleted on connections of their own, so a broken life's
    connection can't stop the delete."""
    sessionmaker = create_sessionmaker(engine)
    library = seed_library(scenario, content)
    override = StartOverride(
        seed=scenario.seed,
        library_version=library,
        playthrough_id=seed_playthrough_id(scenario.name),
    )
    versions = (library, content.libraries[library].manifest.config)
    adapter: TypeAdapter[Any] = TypeAdapter(kernel.game_request_type)
    async with sessionmaker() as db, db.begin():
        session, _ = await create_session(
            db, user_id=user_id, stay_logged_in=True, now=datetime.now(UTC), settings=settings
        )
        session_id = session.id
    try:
        async with engine.connect() as connection:
            play = create_sessionmaker(connection)
            shown: Any = view(
                None, content, kernel, nickname=scenario.nickname, start_versions=versions
            )
            index = 0
            while True:
                if scenario.rule is not None:
                    action = scenario.rule(shown)
                else:
                    action = scenario.actions[index] if index < len(scenario.actions) else None
                if action is None:
                    break
                if index >= SEED_MAX_ACTIONS:
                    month = shown.calendar.month if shown.calendar is not None else 1
                    raise SeedStepLimitError(
                        f"{seed_email(scenario.name)} took {index} actions without its life "
                        f"stopping (month {month}): its scenario never ends the run"
                    )
                body = adapter.validate_json(
                    json.dumps(_seed_request(scenario.name, index, shown, action))
                )
                async with play() as db, db.begin():
                    answer = await run_game_request(
                        db,
                        user_id=user_id,
                        session_id=session_id,
                        body=body,
                        content=content,
                        kernel=kernel,
                        settings=settings,
                        now=datetime.now(UTC),
                        start_override=override,
                    )
                shown = answer.view
                index += 1
    except BaseException:
        # The run's own error says why it stopped, so a failed delete mustn't replace it.
        # The user then stays unfinished, and the next run deletes its sessions.
        with contextlib.suppress(Exception):
            await _delete_run_session(sessionmaker, session_id)
        raise
    await _delete_run_session(sessionmaker, session_id)


async def read_seed_facts(
    db: AsyncSession,
    user_id: uuid.UUID,
    nickname: str,
    settings: Settings,
    content: ContentSet,
    kernel: Kernel,
) -> dict[str, Any]:
    """The user's facts, read from its row (the only read the targets need)."""
    document = await db.scalar(select(Playthrough.state).where(Playthrough.user_id == user_id))
    state = load_state(kernel, document) if document is not None else None
    shown = view(
        state, content, kernel, nickname=nickname, start_versions=start_versions(content, settings)
    )
    return seed_facts(state, shown)


async def seed_users(
    settings: Settings, content: ContentSet, kernel: Kernel, *, if_empty: bool = False
) -> SeedOutcome:
    """`seed`'s core. Refuses outside `local`/`ci` before it opens the database.

    Per seed user: a missing one is made holding `SEED_UNFINISHED_HASH`; one still holding
    it has its playthrough (its action log goes with it) and its sessions deleted. Either is
    played from month 1 with the fixed playthrough and request ids, so its life equals a
    clean run's. A finished user is skipped when it has a life, has none to start, or under
    `if_empty`; otherwise (after `clear-game-data`) its sessions are deleted and it holds
    the hash while its life is played again. After the run and the target check the user
    gets its password, unless one was set meanwhile: `testspiller`, or its old hash back
    (a replay stopped midway is finished by the next run, with `testspiller`). The whole
    run holds an advisory lock, so two runs never play the same user at once. A run
    stopped short of its targets by an error other than a refusal (`AppError`) gets no
    password: the user stays unfinished, and the next run plays its life again. So does
    one stopped by `SEED_MAX_ACTIONS` (`SeedStepLimitError`), even with its targets met:
    that is never a full life (#496)."""
    outcome = SeedOutcome()
    if settings.app_env not in SEED_ENVIRONMENTS:
        outcome.failed = True
        print(SEED_REFUSED.format(env=settings.app_env), file=sys.stderr)
        return outcome

    def say(line: str) -> None:
        outcome.lines.append(line)
        print(f"seed: {line}")

    newest_frozen = content.candidate_libraries[-1].manifest.frozen
    engine = create_null_pool_engine(settings.database_url)
    sessionmaker = create_sessionmaker(engine)
    lock = None
    try:
        # Session-level: held until this connection closes (also when the process dies).
        lock = await engine.connect()
        await lock.execute(text("SELECT pg_advisory_lock(:key)"), {"key": SEED_LOCK_KEY})
        if if_empty:
            # Only the seed users count: a player who signed up while the seed loaded
            # (the entrypoint starts Uvicorn first) mustn't stop it.
            emails = {seed_email(scenario.name) for scenario in kernel.seed_scenarios}
            async with sessionmaker() as db:
                rows = await db.execute(
                    select(User.email, User.password_hash).where(User.email.in_(emails))
                )
                hashes = {email: password_hash for email, password_hash in rows}
            if len(hashes) == len(emails) and SEED_UNFINISHED_HASH not in hashes.values():
                say(
                    f"all {len(hashes)} seed users exist and are finished, "
                    "so --if-empty seeds nothing"
                )
                return outcome
        for scenario in kernel.seed_scenarios:
            email = seed_email(scenario.name)
            # The hash the user gets once its life is played: the seed password, or the
            # finished user's own hash back when its life is played again.
            final_hash: str | None = None
            async with sessionmaker() as db, db.begin():
                row = (
                    await db.execute(select(User.id, User.password_hash).where(User.email == email))
                ).first()
                if row is None:
                    label = "created"
                    now = datetime.now(UTC)
                    user_id = await db.scalar(
                        insert(User)
                        .values(
                            id=uuid.uuid4(),
                            email=email,
                            password_hash=SEED_UNFINISHED_HASH,
                            nickname=scenario.nickname,
                            created_at=now,
                            last_active_at=now,
                        )
                        .returning(User.id)
                    )
                elif row.password_hash == SEED_UNFINISHED_HASH:
                    # A seed stopped midway: nobody can have logged in, so its life, if
                    # any, is the seed's own, and is played again from month 1. A session
                    # a hard stop left behind (or one from before a replay) goes too.
                    label = "seeded again"
                    user_id = row.id
                    await db.execute(delete(Playthrough).where(Playthrough.user_id == user_id))
                    await db.execute(delete(UserSession).where(UserSession.user_id == user_id))
                else:
                    user_id = row.id
                    played = bool(
                        await db.scalar(select(exists().where(Playthrough.user_id == user_id)))
                    )
                    if played or if_empty or not scenario.starts_a_life:
                        label = "exists"
                    else:
                        # After `clear-game-data`: locked, and logged out everywhere, while
                        # its life is played again.
                        label = "played again"
                        final_hash = row.password_hash
                        await db.execute(
                            update(User)
                            .where(User.id == user_id)
                            .values(password_hash=SEED_UNFINISHED_HASH)
                        )
                        await db.execute(delete(UserSession).where(UserSession.user_id == user_id))
            assert user_id is not None
            if label == "exists":
                say(f"{email} exists")
                continue
            error = None
            # Only a refusal (`AppError`) is sure to stop the same place again; any other
            # error (a dropped connection, a timeout, a deadlock) may be gone next time. The
            # step limit stops the same place too, but the user stays unfinished all the
            # same: its life was cut short, not played to an end (#496).
            refused = True
            # A life cut short by the step limit is never a full one (#496).
            cut_short = False
            if scenario.starts_a_life:
                try:
                    await _play_seed(engine, scenario, user_id, settings, content, kernel)
                except Exception as exc:  # any error in the run is a miss (AD-7)
                    error = f"the run stopped: {type(exc).__name__} {_seed_error(exc)}"
                    refused = isinstance(exc, AppError)
                    cut_short = isinstance(exc, SeedStepLimitError)
            async with sessionmaker() as db:
                facts = await read_seed_facts(
                    db, user_id, scenario.nickname, settings, content, kernel
                )
            misses = [error] if error else []
            misses += target_misses(scenario, facts)
            shown = ", ".join(f"{name} {facts[name]}" for name in sorted(facts))
            say(f"{email} {label}: {shown}")
            for miss in misses:
                if scenario.is_ci or newest_frozen:
                    outcome.failed = True
                    say(f"FAILED {scenario.name}: {miss}")
                else:
                    say(f"WARNING {scenario.name}: {miss} (the newest library is unfrozen)")
            if cut_short or (error is not None and not refused and target_misses(scenario, facts)):
                # Stopped short by an error that may not come back, or by the step limit
                # (targets met or not): the user stays unfinished (no password), so the
                # next run plays its life again.
                say(f"{email} stays unfinished: the next run plays its life again")
                continue
            # The run is over (a miss or a refusal is reported, not retried): the user is
            # finished and can log in. A stop before this line leaves it unfinished. A
            # password set meanwhile (a reset link) is kept.
            if final_hash is None:
                final_hash = hash_password(SEED_PASSWORD)
            async with sessionmaker() as db, db.begin():
                await db.execute(
                    update(User)
                    .where(User.id == user_id, User.password_hash == SEED_UNFINISHED_HASH)
                    .values(password_hash=final_hash)
                )
    finally:
        if lock is not None:
            await lock.close()
        await engine.dispose()
    return outcome


def _seed_error(exc: Exception) -> str:
    if isinstance(exc, AppError):
        return exc.code.value
    return str(exc)


def seed(if_empty: bool) -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    if settings.app_env not in SEED_ENVIRONMENTS:
        print(SEED_REFUSED.format(env=settings.app_env), file=sys.stderr)
        return 1
    kernel = build_kernel()
    content = load_content(CONTENT_ROOT, kernel.effect_table)
    outcome = asyncio.run(seed_users(settings, content, kernel, if_empty=if_empty))
    return 1 if outcome.failed else 0


def render_fixture(shown: BaseModel) -> str:
    """A dumped view: JSON with indent 2, sorted keys, non-ASCII kept, a final newline."""
    data = shown.model_dump(mode="json")
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


async def view_fixtures(
    settings: Settings, content: ContentSet, kernel: Kernel
) -> dict[str, str] | str:
    """Each CI seed user's view as `{<name>.json: text}`, rendered from
    `FIXTURE_VERSIONS` with the scenario's nickname, so a nickname changed in a local
    database never reaches a fixture; or the refusal naming the first user missing."""
    files: dict[str, str] = {}
    unnamed = [
        s.name
        for s in kernel.seed_scenarios
        if s.is_ci and not s.name.startswith(CI_FIXTURE_PREFIX)
    ]
    if unnamed:
        return f"a CI seed user's name must start with {CI_FIXTURE_PREFIX!r}: {', '.join(unnamed)}"
    engine = create_null_pool_engine(settings.database_url)
    try:
        async with create_sessionmaker(engine)() as db:
            for scenario in kernel.seed_scenarios:
                if not scenario.is_ci:
                    continue
                user = (
                    await db.execute(select(User.id).where(User.email == seed_email(scenario.name)))
                ).first()
                document = None
                if user is not None:
                    document = await db.scalar(
                        select(Playthrough.state).where(Playthrough.user_id == user.id)
                    )
                if user is None or (scenario.starts_a_life and document is None):
                    return (
                        f"{seed_email(scenario.name)} is missing or has no life: "
                        f"run {SEED_COMMAND} first"
                    )
                state = load_state(kernel, document) if document is not None else None
                shown = view(
                    state,
                    content,
                    kernel,
                    nickname=scenario.nickname,
                    start_versions=FIXTURE_VERSIONS,
                )
                files[f"{scenario.name}.json"] = render_fixture(shown)
    finally:
        await engine.dispose()
    return files


async def dump_view_fixtures(
    settings: Settings, content: ContentSet, kernel: Kernel, output: Path
) -> int:
    """`dump-view-fixtures`' core: writes every file, then removes the folder's other
    `ci-*.json` files, so a failed write never leaves the folder half emptied. Writes
    nothing when a CI user is missing. The files get LF line ends on every OS."""
    files = await view_fixtures(settings, content, kernel)
    if isinstance(files, str):
        print(files, file=sys.stderr)
        return 1
    output.mkdir(parents=True, exist_ok=True)
    for name, rendered in files.items():
        (output / name).write_text(rendered, encoding="utf-8", newline="\n")
        print(f"wrote {name}")
    for stale in sorted(output.glob(f"{CI_FIXTURE_PREFIX}*.json")):
        if stale.name not in files:
            stale.unlink()
            print(f"removed {stale.name}")
    return 0


def dump_view_fixtures_command(output: Path) -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    kernel = build_kernel()
    content = load_content(CONTENT_ROOT, kernel.effect_table)
    return asyncio.run(dump_view_fixtures(settings, content, kernel, output))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    schema = commands.add_parser("schema", help="database schema")
    schema_commands = schema.add_subparsers(dest="schema_command", required=True)
    schema_commands.add_parser("wait", help="wait until the database answers")
    schema_commands.add_parser("upgrade", help="run the migrations to head")
    schema_commands.add_parser(
        "check-head", help="exit 1 unless the database is at the code's head (read-only)"
    )

    openapi_parser = commands.add_parser("openapi", help="write the OpenAPI schema")
    openapi_parser.add_argument("--output", type=Path, required=True)

    reset_parser = commands.add_parser("reset-link", help="print a one-time reset link")
    reset_parser.add_argument("email")

    content = commands.add_parser("content", help="game content (AD-7)")
    content_commands = content.add_subparsers(dest="content_command", required=True)
    for name, summary in (
        ("check", "run the content check (FR-58)"),
        ("fingerprint", "print each version's fingerprint"),
    ):
        sub = content_commands.add_parser(name, help=summary)
        sub.add_argument("--root", type=Path, default=CONTENT_ROOT)
        if name == "check":
            sub.add_argument(
                "--no-runs",
                action="store_true",
                help="the item check and the library gates only, no seeded runs",
            )

    clear = commands.add_parser(
        "clear-game-data", help="delete every playthrough, action log row and seen disclosure"
    )
    clear.add_argument("--yes", action="store_true", help="required outside local and ci")

    seed_parser = commands.add_parser(
        "seed", help="make the seed users by scripted play (local and ci only)"
    )
    seed_parser.add_argument(
        "--if-empty",
        action="store_true",
        help="do nothing when every seed user exists and is finished; else make the "
        "missing ones and finish the unfinished ones",
    )
    dump = commands.add_parser(
        "dump-view-fixtures", help="write the CI seed users' views for the Vitest fixtures"
    )
    dump.add_argument("--output", type=Path, default=FIXTURES_DIR)

    # The slices' own commands, registered in the kernel (AD-21).
    registered = {entry.name: entry for entry in build_kernel().cli_commands}
    for entry in registered.values():
        entry.configure(commands.add_parser(entry.name, help=entry.help))

    args = parser.parse_args(argv)
    if args.command in registered:
        settings = get_settings()
        configure_logging(settings.log_level)
        return registered[args.command].run(args, settings)
    if args.command == "clear-game-data":
        return clear_game_data(args.yes)
    if args.command == "seed":
        return seed(args.if_empty)
    if args.command == "dump-view-fixtures":
        return dump_view_fixtures_command(args.output)
    if args.command == "schema":
        if args.schema_command == "wait":
            return schema_wait()
        if args.schema_command == "check-head":
            return schema_check_head()
        return schema_upgrade()
    if args.command == "reset-link":
        return reset_link(args.email)
    if args.command == "content":
        if args.content_command == "check":
            return content_check(args.root, runs=not args.no_runs)
        return content_fingerprint(args.root)
    return openapi(args.output)


if __name__ == "__main__":
    sys.exit(main())
