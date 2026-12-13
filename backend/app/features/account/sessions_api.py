"""Login and logout (FR-2, FR-5, AD-10).

- `POST /api/session`: count -> look up -> bcrypt -> session -> cookie. Every
  attempt is counted as a failure up front, in its own short transaction committed
  before bcrypt (AD-4's exception), so the count stays exact under parallel guesses;
  a successful login deletes the pair's failures again. After bcrypt the user is locked
  and the hash re-read (AD-4): when it changed or the user is gone, the login is refused
  like a wrong password. A wrong password, an unknown address and a malformed one all
  get the same `401 login_failed` after the same bcrypt work, so a failed login never
  reveals whether an address has a user.
- `DELETE /api/session` ends this session; `DELETE /api/sessions` ends every session
  of the user and deletes the user's unused reset links (Story 1.5). Both use the
  non-sliding session check, so the response carries one `Set-Cookie`: the clear.

Nothing here logs the email or password (NFR-3): refusals log `code` only.
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.concurrency import run_in_threadpool

from app.features.account.models import ResetLink
from app.features.account.validation import is_valid_email, normalize_email
from app.settings import Settings
from app.shared.api.auth import (
    DUMMY_HASH,
    ExistingSession,
    address_key,
    clear_session_cookie,
    create_session,
    network_key,
    not_logged_in,
    set_session_cookie,
    verify_password,
)
from app.shared.api.deps import AppSettings
from app.shared.api.errors import AppError, ErrorCode, ErrorEnvelope
from app.shared.persistence.db import DbSession, Sessionmaker
from app.shared.persistence.models import AuthAttempt, User, UserSession

logger = logging.getLogger("app.account")

LOGIN_FAILED = "login_failed"


class LogInRequest(BaseModel):
    """All three are required. Strict: a JSON `null` or another type is `wrong_type`."""

    model_config = ConfigDict(strict=True)

    email: str
    password: str
    stay_logged_in: bool


def _refuse(error: AppError) -> AppError:
    logger.info("login refused", extra={"code": error.code.value})
    return error


# What counting one failure found (Story 1.7): the pair was already paused and nothing was
# inserted, or the row was inserted and the pair is now below or at the limit.
LoginCount = Literal["paused", "counted", "at_limit"]


async def count_login_failure(
    sessionmaker: async_sessionmaker[AsyncSession],
    settings: Settings,
    *,
    address: str,
    network: str,
    now: datetime,
) -> LoginCount:
    """Counts one login failure for (address, network), unless the pair is paused.

    `address` and `network` are `auth_attempts` keys (`address_key`, `network_key`).
    The pair is `paused` when its newest `login_failure_limit` failures all fall within
    `login_failure_window_minutes` of each other and the newest is less than
    `login_pause_minutes` old; then nothing is inserted. Otherwise one `login_failed`
    row is inserted, and the result is `at_limit` when the newest `limit` rows, the new
    one included, span at most the window (the next attempt is paused), else `counted`.
    Its own transaction, under a per-pair advisory lock, committed before the caller
    checks the password (AD-4, AD-10). It never raises a refusal: login, deletion (Story
    1.7) and the password change (Story 1.10) answer `paused` with `429`, and the latter
    two keep the session (#246); `at_limit` is an ordinary wrong password, and the next
    attempt is paused.
    """
    limit = settings.login_failure_limit
    window = timedelta(minutes=settings.login_failure_window_minutes)
    pause = timedelta(minutes=settings.login_pause_minutes)
    async with sessionmaker() as attempts, attempts.begin():
        await attempts.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
            {"key": f"login:{address}:{network}"},
        )
        newest = list(
            await attempts.scalars(
                select(AuthAttempt.created_at)
                .where(
                    AuthAttempt.kind == LOGIN_FAILED,
                    AuthAttempt.address_key == address,
                    AuthAttempt.network_key == network,
                )
                .order_by(AuthAttempt.created_at.desc())
                .limit(limit)
            )
        )
        if len(newest) == limit and newest[0] > now - pause and newest[0] - newest[-1] <= window:
            return "paused"
        attempts.add(
            AuthAttempt(kind=LOGIN_FAILED, address_key=address, network_key=network, created_at=now)
        )
    with_new = [now, *newest][:limit]
    if len(with_new) == limit and now - with_new[-1] <= window:
        return "at_limit"
    return "counted"


NOT_LOGGED_IN = {"model": ErrorEnvelope, "description": "`not_logged_in`: no valid session."}
INTERNAL = {"model": ErrorEnvelope, "description": "`internal_error`."}


def build_session_router() -> APIRouter:
    router = APIRouter(prefix="/api", tags=["account"])

    @router.post(
        "/session",
        status_code=204,
        responses={
            401: {
                "model": ErrorEnvelope,
                "description": "`login_failed`: wrong password, or no user with the address.",
            },
            422: {
                "model": ErrorEnvelope,
                "description": "`invalid_input`: a field is missing or of the wrong type.",
            },
            429: {
                "model": ErrorEnvelope,
                "description": "`rate_limited`: too many failures for this address here.",
            },
            500: {
                "model": ErrorEnvelope,
                "description": "`internal_error`, also when the playtest lacks X-Client-IP.",
            },
        },
    )
    async def log_in(
        body: LogInRequest,
        request: Request,
        response: Response,
        db: DbSession,
        sessionmaker: Sessionmaker,
        settings: AppSettings,
    ) -> None:
        """Log this device in (FR-2, FR-5)."""
        now = datetime.now(UTC)
        email = normalize_email(body.email)
        address = address_key(settings, email)
        network = network_key(request, settings)
        count = await count_login_failure(
            sessionmaker, settings, address=address, network=network, now=now
        )
        if count == "paused":
            raise _refuse(AppError(ErrorCode.rate_limited, 429, []))

        user = None
        if is_valid_email(email):
            # A malformed address (NUL, a lone surrogate) never reaches Postgres.
            user = (
                await db.execute(select(User.id, User.password_hash).where(User.email == email))
            ).one_or_none()
        password_hash = user.password_hash if user is not None else DUMMY_HASH
        matches = await run_in_threadpool(verify_password, body.password, password_hash)
        if user is None or not matches:
            raise _refuse(AppError(ErrorCode.login_failed, 401, []))

        # AD-4: lock the user, then re-read the hash bcrypt checked. A password change, a
        # completed reset or a deletion may have held the lock while bcrypt ran; the old
        # password must not outlive it. Same refusal, and the failure row stays.
        locked_hash = await db.scalar(
            select(User.password_hash).where(User.id == user.id).with_for_update()
        )
        if locked_hash != user.password_hash:
            raise _refuse(AppError(ErrorCode.login_failed, 401, []))

        await db.execute(
            delete(AuthAttempt).where(
                AuthAttempt.kind == LOGIN_FAILED,
                AuthAttempt.address_key == address,
                AuthAttempt.network_key == network,
            )
        )
        session, token = await create_session(
            db, user_id=user.id, stay_logged_in=body.stay_logged_in, now=now, settings=settings
        )
        set_session_cookie(response, token, session, settings)
        logger.info("logged in", extra={"user_id": str(user.id)})

    @router.delete(
        "/session",
        status_code=204,
        responses={401: NOT_LOGGED_IN, 500: INTERNAL},
    )
    async def log_out(
        session: ExistingSession, response: Response, db: DbSession, settings: AppSettings
    ) -> None:
        """Log this device out (FR-5).

        Locks the user first (AD-4), so a slide of this session can't run between the
        check and the delete and write `last_active_at` for a session that is ending.
        """
        await db.execute(select(User.id).where(User.id == session.user_id).with_for_update())
        await db.execute(delete(UserSession).where(UserSession.id == session.id))
        clear_session_cookie(response, settings)
        logger.info("logged out", extra={"user_id": str(session.user_id)})

    @router.delete(
        "/sessions",
        status_code=204,
        responses={401: NOT_LOGGED_IN, 500: INTERNAL},
    )
    async def log_out_everywhere(
        session: ExistingSession, response: Response, db: DbSession, settings: AppSettings
    ) -> None:
        """Log every device of this user out, this one included (FR-5).

        Unused reset links go too (FR-3). Locks the user first (AD-4), then re-reads
        this session: when two arrive at once, the second finds its session gone and is
        `401 not_logged_in`.
        """
        locked = await db.scalar(
            select(User.id).where(User.id == session.user_id).with_for_update()
        )
        still = await db.scalar(
            select(UserSession.id).where(
                UserSession.id == session.id, UserSession.expires_at > datetime.now(UTC)
            )
        )
        if locked is None or still is None:
            raise not_logged_in()
        await db.execute(delete(UserSession).where(UserSession.user_id == session.user_id))
        await db.execute(delete(ResetLink).where(ResetLink.user_id == session.user_id))
        clear_session_cookie(response, settings)
        logger.info("logged out everywhere", extra={"user_id": str(session.user_id)})

    return router
