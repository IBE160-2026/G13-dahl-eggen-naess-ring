"""The game pipeline's shell (AD-4, AD-5, AD-13): the one writer of game state.

- `start_versions(content, settings)`: the (library, config) a new playthrough pins.
  The `none` view and the start check both use it, so a player never starts on
  figures they weren't shown.
- `run_game_request(...)`: every `POST /api/game/actions`. It locks `users`, then the
  user's `sessions`, then the playthrough row (AD-4's order), then, while
  PLAYTEST_RECORDS is on, each slice's extra lock (AD-15), looks the `request_id`
  up in the current row's `action_log`, raises every refusal before its first write,
  and appends the `action_log` row last. A start inserts the row; on a `completed` or
  `ended` row that it names (play again or start over, Story 4.6) it replaces it: the
  on-action hooks run with the old state as `before`, then the old row is deleted (its
  `action_log` and slice rows cascade) and the new one inserted, all in the request's one
  transaction, so a failure rolls all three back. Every other action
  goes through `_apply_action`, which refuses a missing or other row (`game_changed`), a
  life that isn't active (`game_ended`) and a wrong month, in that order, then maps the
  engine's `ActionRefused` (continue's `plan_changed`, then its guards'
  `cannot_continue`) to its code and status, updates the row and logs the action with
  the `result_id` of the entry it appended (none for continue, whose new month starts an
  empty result list). While PLAYTEST_RECORDS is on, every applied action, a start
  included, runs the on-action hooks right after the engine step, in the same
  transaction; a failing hook fails the request (Story 10.1). It never commits: the
  request session does.
- `StartOverride`: what a start pins instead of a fresh seed, id and versions. Only the
  seed CLI passes one (Story 2.9, AD-4), so seeded lives are deterministic; no route
  does, and the request body can't carry one.
- `load_envelope(...)`: `GET /api/game`. It reads, never writes.
- `seen_disclosure_ids(...)`: the account's seen «Forenklet» disclosures (Story 9.3),
  read once per game request and passed to `view()`. The table is written only by the
  disclosure endpoint (`shared/api/disclosures.py`), never by the pipeline (AD-5).

Read paths and refusals read rows as data (Core selects), never ORM objects, because
the request session commits on a normal exit and on an `AppError`.
"""

import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy import Row, delete, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.settings import Settings
from app.shared.api.errors import AppError, ErrorCode
from app.shared.engine.actions import StartAction
from app.shared.engine.content_model import ContentSet
from app.shared.engine.kernel import GameUser, Kernel
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused, RefusalTag
from app.shared.engine.results import result_ids
from app.shared.engine.state import GameCore, load_state, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.persistence.models import (
    ActionLog,
    Playthrough,
    SeenDisclosure,
    User,
    UserSession,
)

logger = logging.getLogger("app.game")

PLAYTHROUGHS = Playthrough.__table__
ACTION_LOG = ActionLog.__table__
# An engine refusal's tag gives its status (AD-13).
REFUSAL_STATUS: dict[RefusalTag, int] = {"turn": 409, "input": 422}


def start_versions(content: ContentSet, settings: Settings) -> tuple[str, str] | None:
    """The newest frozen play library, or the newest one when none is frozen or in
    `local`/`ci`, with the config its manifest names (AD-7). None without a library."""
    candidates = content.candidate_libraries
    if not candidates:
        return None
    frozen = [library for library in candidates if library.manifest.frozen]
    if frozen and settings.app_env not in ("local", "ci"):
        library = frozen[-1]
    else:
        library = candidates[-1]
    return library.name, library.manifest.config


def indexed_columns(state: BaseModel) -> dict[str, Any]:
    """The one copy of the indexed columns from the state document (AD-5)."""
    core = section(state, GameCore)
    return {
        "id": core.playthrough_id,
        "status": core.status,
        "current_month": core.current_month,
        "state_version": core.state_version,
        "config_version": core.config_version,
        "library_version": core.library_version,
        "state_schema": core.state_schema,
    }


@dataclass(frozen=True, slots=True)
class StartOverride:
    """A start's seed, library and playthrough id, fixed by the seed CLI (AD-4).

    The config is the one the library's manifest names. Nothing random is used when it
    is given: no `secrets`, no `uuid4`.
    """

    seed: int
    library_version: str
    playthrough_id: uuid.UUID


def _override_versions(content: ContentSet, override: StartOverride) -> tuple[str, str]:
    library = content.libraries.get(override.library_version)
    if library is None:
        raise ValueError(
            f"the start override names an unknown library {override.library_version!r}"
        )
    return library.name, library.manifest.config


@dataclass(frozen=True, slots=True)
class GameAnswer:
    """A game response's parts: the player view and, for an action, the result reference."""

    view: BaseModel
    result: dict[str, Any] | None = None


def _require_versions(content: ContentSet, settings: Settings) -> tuple[str, str]:
    versions = start_versions(content, settings)
    if versions is None:
        logger.error("no play library loaded", extra={"code": ErrorCode.internal_error.value})
        raise AppError(ErrorCode.internal_error, 500)
    return versions


def _not_logged_in(user_id: uuid.UUID) -> AppError:
    logger.info("refused", extra={"user_id": str(user_id), "code": ErrorCode.not_logged_in.value})
    return AppError(ErrorCode.not_logged_in, 401)


async def seen_disclosure_ids(db: AsyncSession, user_id: uuid.UUID) -> frozenset[str]:
    """The disclosures the account has seen (FR-40, FR-43): kept per account, so a new
    life and every device see the same record."""
    rows = await db.scalars(
        select(SeenDisclosure.disclosure_id).where(SeenDisclosure.user_id == user_id)
    )
    return frozenset(rows)


def _view(
    row: Row[Any] | None,
    content: ContentSet,
    kernel: Kernel,
    nickname: str,
    versions: tuple[str, str],
    seen: frozenset[str],
) -> BaseModel:
    state = load_state(kernel, row.state) if row is not None else None
    return view(
        state,
        content,
        kernel,
        nickname=nickname,
        start_versions=versions,
        last_action_at=row.last_played_at if row is not None else None,
        seen_disclosure_ids=seen,
    )


def _bumped(state: BaseModel) -> BaseModel:
    """The state with `state_version` raised, as every applied action does."""
    core = section(state, GameCore)
    return with_section(state, core.model_copy(update={"state_version": core.state_version + 1}))


def _replayed_result(logged: Any, row: Row[Any], kernel: Kernel) -> dict[str, Any]:
    """A replay's result: the stored `result_id` while that entry is still in the open
    month's results, else null (AD-13). A start's log result is NULL."""
    stored = logged.result.get("result_id") if logged.result else None
    if stored is not None and stored not in result_ids(load_state(kernel, row.state)):
        stored = None
    return {"result_id": stored, "replayed": True}


async def _run_on_action(
    db: AsyncSession,
    kernel: Kernel,
    user: GameUser,
    before: BaseModel | None,
    after: BaseModel,
    action: BaseModel,
    now: datetime,
) -> None:
    """The on-action hooks, in order (AD-15). A hook that raises, an `AppError` included,
    is re-raised as a `RuntimeError`, so the request session rolls the action back
    instead of committing a refusal (AD-4)."""
    for entry in kernel.on_action:
        try:
            await entry.hook(db, user, before, after, action, now, kernel)
        except Exception as error:
            raise RuntimeError(
                f"on_action hook {entry.owner}#{entry.order} failed: {type(error).__name__}"
            ) from error


def _refuse(
    code: ErrorCode,
    status: int,
    current: BaseModel,
    user_id: uuid.UUID,
    reason: str | None = None,
) -> AppError:
    extra = {"user_id": str(user_id), "code": code.value}
    if reason is not None:
        extra["reason"] = reason
    logger.info("game request refused", extra=extra)
    return AppError(code, status, state=current.model_dump(mode="json"))


async def load_envelope(
    db: AsyncSession,
    user_id: uuid.UUID,
    content: ContentSet,
    kernel: Kernel,
    settings: Settings,
) -> GameAnswer:
    """The caller's view for `GET /api/game`. It writes nothing."""
    versions = _require_versions(content, settings)
    nickname = await db.scalar(select(User.nickname).where(User.id == user_id))
    if nickname is None:
        raise _not_logged_in(user_id)
    row = (await db.execute(select(PLAYTHROUGHS).where(PLAYTHROUGHS.c.user_id == user_id))).first()
    seen = await seen_disclosure_ids(db, user_id)
    return GameAnswer(view=_view(row, content, kernel, nickname, versions, seen))


async def run_game_request(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    body: Any,
    content: ContentSet,
    kernel: Kernel,
    settings: Settings,
    now: datetime,
    start_override: StartOverride | None = None,
) -> GameAnswer:
    """The one pipeline (AD-4). `body` is a validated `kernel.game_request_type`.

    `start_override` is the seed CLI's only (Story 2.9): a start then pins its seed,
    library (with the config its manifest names) and playthrough id instead of fresh
    ones. Every other action ignores it.
    """
    versions = _require_versions(content, settings)
    if start_override is not None and isinstance(body.action, StartAction):
        versions = _override_versions(content, start_override)

    # Locks: the user, then the user's sessions, then the playthrough (AD-4), then the
    # slices' extra locks while PLAYTEST_RECORDS is on (AD-15).
    user = (
        await db.execute(
            select(User.id, User.nickname, User.created_at, User.is_test)
            .where(User.id == user_id)
            .with_for_update()
        )
    ).first()
    sessions = (
        await db.execute(
            select(UserSession.id, UserSession.expires_at)
            .where(UserSession.user_id == user_id)
            .order_by(UserSession.id)
            .with_for_update()
        )
    ).all()
    if user is None or not any(s.id == session_id and s.expires_at > now for s in sessions):
        raise _not_logged_in(user_id)
    row = (
        await db.execute(
            select(PLAYTHROUGHS).where(PLAYTHROUGHS.c.user_id == user_id).with_for_update()
        )
    ).first()
    # Right after the playthrough lock, or after the sessions lock when there is no row.
    if settings.playtest_records:
        for entry in kernel.extra_locks:
            await entry.lock(db, user_id)
    game_user = GameUser(user_id=user.id, created_at=user.created_at, is_test=user.is_test)
    seen = await seen_disclosure_ids(db, user_id)
    current = _view(row, content, kernel, user.nickname, versions, seen)
    action = body.action
    action_json = action.model_dump(mode="json")

    # A repeat: looked up in the current row's log, whatever the request names.
    if row is not None:
        logged = (
            await db.execute(
                select(ACTION_LOG.c.action, ACTION_LOG.c.result).where(
                    ACTION_LOG.c.playthrough_id == row.id,
                    ACTION_LOG.c.request_id == body.request_id,
                )
            )
        ).first()
        if logged is not None:
            if logged.action != action_json:
                raise _refuse(ErrorCode.request_id_reused, 422, current, user_id)
            return GameAnswer(view=current, result=_replayed_result(logged, row, kernel))

    if not isinstance(action, StartAction):
        return await _apply_action(
            db,
            user_id=user_id,
            user=game_user,
            nickname=user.nickname,
            row=row,
            body=body,
            action_json=action_json,
            current=current,
            content=content,
            kernel=kernel,
            versions=versions,
            now=now,
            playtest_records=settings.playtest_records,
            seen=seen,
        )
    # A start: refused on an active row (one life in progress, FR-9), when the request
    # names another playthrough (a finished row must be named: play again, Story 4.6), or
    # when its versions aren't the ones shown.
    named_current = body.playthrough_id is None if row is None else body.playthrough_id == row.id
    finished = row is None or row.status in ("completed", "ended")
    if not finished or not named_current or action.library_version != versions[0]:
        raise _refuse(ErrorCode.game_changed, 409, current, user_id)
    if body.month != 1:
        raise _refuse(ErrorCode.wrong_month, 409, current, user_id)

    # Every refusal is above; the writes follow.
    if start_override is not None:
        seed = start_override.seed
        playthrough_id = start_override.playthrough_id
    else:
        seed = secrets.randbits(63)
        playthrough_id = uuid.uuid4()
    state = new_state(
        kernel,
        playthrough_id=playthrough_id,
        config_version=versions[1],
        library_version=versions[0],
    )
    before = load_state(kernel, row.state) if row is not None else None
    state = _bumped(apply(state, action, content, seed, kernel))
    if settings.playtest_records:
        await _run_on_action(db, kernel, game_user, before, state, action, now)
    if row is not None:
        # Before the insert, so `uq_playthroughs_user_id` holds; the old row's
        # `action_log` and slice rows cascade.
        await db.execute(delete(Playthrough).where(Playthrough.id == row.id))
    columns = indexed_columns(state)
    await db.execute(
        insert(Playthrough).values(
            **columns,
            user_id=user_id,
            seed=seed,
            last_played_at=now,
            state=state.model_dump(mode="json"),
        )
    )
    logged_id = await db.scalar(
        pg_insert(ActionLog)
        .values(
            playthrough_id=columns["id"],
            request_id=body.request_id,
            month=body.month,
            action=action_json,
            result=None,
            state_version=columns["state_version"],
            created_at=now,
        )
        .on_conflict_do_nothing(index_elements=["playthrough_id", "request_id"])
        .returning(ActionLog.id)
    )
    if logged_id is None:
        # A new playthrough has no log yet, so this can't happen; never commit if it does.
        raise RuntimeError("the action_log insert of a new playthrough conflicted")
    logger.info("game started", extra={"user_id": str(user_id)})
    return GameAnswer(
        view=view(
            state,
            content,
            kernel,
            nickname=user.nickname,
            start_versions=versions,
            last_action_at=now,
            seen_disclosure_ids=seen,
        ),
        result={"result_id": None, "replayed": False},
    )


async def _apply_action(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    user: GameUser,
    nickname: str,
    row: Row[Any] | None,
    body: Any,
    action_json: dict[str, Any],
    current: BaseModel,
    content: ContentSet,
    kernel: Kernel,
    versions: tuple[str, str],
    now: datetime,
    playtest_records: bool,
    seen: frozenset[str],
) -> GameAnswer:
    """Every registered action other than the start, on the user's current row."""
    if row is None or body.playthrough_id != row.id:
        raise _refuse(ErrorCode.game_changed, 409, current, user_id)
    before = load_state(kernel, row.state)
    core = section(before, GameCore)
    if core.status != "active":
        raise _refuse(ErrorCode.game_ended, 409, current, user_id)
    if body.month != core.current_month:
        raise _refuse(ErrorCode.wrong_month, 409, current, user_id)
    try:
        state = apply(before, body.action, content, row.seed, kernel)
    except ActionRefused as refused:
        code = ErrorCode(refused.code)
        status = REFUSAL_STATUS[refused.tag]
        raise _refuse(code, status, current, user_id, refused.reason) from None

    # Every refusal is above; the writes follow, the log row last.
    state = _bumped(state)
    if playtest_records:
        await _run_on_action(db, kernel, user, before, state, body.action, now)
    known = set(result_ids(before))
    appended = [entry_id for entry_id in result_ids(state) if entry_id not in known]
    result_id = appended[-1] if appended else None
    columns = indexed_columns(state)
    del columns["id"]
    await db.execute(
        update(Playthrough)
        .where(Playthrough.id == row.id)
        .values(**columns, last_played_at=now, state=state.model_dump(mode="json"))
    )
    logged_id = await db.scalar(
        pg_insert(ActionLog)
        .values(
            playthrough_id=row.id,
            request_id=body.request_id,
            month=body.month,
            action=action_json,
            result={"result_id": result_id},
            state_version=columns["state_version"],
            created_at=now,
        )
        .on_conflict_do_nothing(index_elements=["playthrough_id", "request_id"])
        .returning(ActionLog.id)
    )
    if logged_id is None:
        # The row lock makes a second request with this id wait and then find the log
        # row above; never commit if it happens anyway.
        raise RuntimeError("the action_log insert conflicted under the playthrough lock")
    logger.info(
        "game action applied",
        extra={"user_id": str(user_id), "action": action_json.get("type")},
    )
    return GameAnswer(
        view=view(
            state,
            content,
            kernel,
            nickname=nickname,
            start_versions=versions,
            last_action_at=now,
            seen_disclosure_ids=seen,
        ),
        result={"result_id": result_id, "replayed": False},
    )
