"""The game pipeline's shell (AD-4, AD-5, AD-13): the one writer of game state.

- `start_versions(content, settings)`: the (library, config) a new playthrough pins.
  The `none` view and the start check both use it, so a player never starts on
  figures they weren't shown.
- `run_game_request(...)`: every `POST /api/game/actions`. It locks `users`, then the
  user's `sessions`, then the playthrough row (AD-4's order), looks the `request_id`
  up in the current row's `action_log`, raises every refusal before its first write,
  and appends the `action_log` row last. It never commits: the request session does.
- `load_envelope(...)`: `GET /api/game`. It reads, never writes.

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
from sqlalchemy import Row, insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.settings import Settings
from app.shared.api.errors import AppError, ErrorCode
from app.shared.engine.actions import StartAction
from app.shared.engine.content_model import ContentSet
from app.shared.engine.kernel import Kernel
from app.shared.engine.pipeline import apply
from app.shared.engine.state import GameCore, load_state, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.persistence.models import ActionLog, Playthrough, User, UserSession

logger = logging.getLogger("app.game")

PLAYTHROUGHS = Playthrough.__table__
ACTION_LOG = ActionLog.__table__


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


def _view(
    row: Row[Any] | None,
    content: ContentSet,
    kernel: Kernel,
    nickname: str,
    versions: tuple[str, str],
) -> BaseModel:
    state = load_state(kernel, row.state) if row is not None else None
    return view(state, content, kernel, nickname=nickname, start_versions=versions)


def _refuse(code: ErrorCode, status: int, current: BaseModel, user_id: uuid.UUID) -> AppError:
    logger.info("game request refused", extra={"user_id": str(user_id), "code": code.value})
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
    return GameAnswer(view=_view(row, content, kernel, nickname, versions))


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
) -> GameAnswer:
    """The one pipeline (AD-4). `body` is a validated `kernel.game_request_type`."""
    versions = _require_versions(content, settings)

    # Locks: the user, then the user's sessions, then the playthrough (AD-4).
    user = (
        await db.execute(select(User.id, User.nickname).where(User.id == user_id).with_for_update())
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
    current = _view(row, content, kernel, user.nickname, versions)
    action = body.action
    action_json = action.model_dump(mode="json")

    # A repeat: looked up in the current row's log, whatever the request names.
    if row is not None:
        logged = (
            await db.execute(
                select(ACTION_LOG.c.action).where(
                    ACTION_LOG.c.playthrough_id == row.id,
                    ACTION_LOG.c.request_id == body.request_id,
                )
            )
        ).first()
        if logged is not None:
            if logged.action != action_json:
                raise _refuse(ErrorCode.request_id_reused, 422, current, user_id)
            return GameAnswer(view=current, result={"result_id": None, "replayed": True})

    if not isinstance(action, StartAction):
        raise TypeError(f"no pipeline step for {type(action).__name__}")
    # A start: refused when any row exists (replacing an ended life is Story 4.6), when
    # the request names another playthrough, or when its versions aren't the ones shown.
    named_current = body.playthrough_id is None if row is None else body.playthrough_id == row.id
    if row is not None or not named_current or action.library_version != versions[0]:
        raise _refuse(ErrorCode.game_changed, 409, current, user_id)
    if body.month != 1:
        raise _refuse(ErrorCode.wrong_month, 409, current, user_id)

    # Every refusal is above; the writes follow.
    seed = secrets.randbits(63)
    state = new_state(
        kernel,
        playthrough_id=uuid.uuid4(),
        config_version=versions[1],
        library_version=versions[0],
    )
    state = apply(state, action, content, seed, kernel)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"state_version": core.state_version + 1}))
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
        view=view(state, content, kernel, nickname=user.nickname, start_versions=versions),
        result={"result_id": None, "replayed": False},
    )
