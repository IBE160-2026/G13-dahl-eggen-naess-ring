"""The account: sign-up and the nickname change (FR-1, AD-10).

- `POST /api/account`: limit -> validate -> insert the user -> session -> cookie.
  Every request that reaches the handler is counted first, so refused ones use the
  budget too. The count runs in its own short transaction, committed before
  validation and bcrypt, so the row survives any refusal and the per-network lock
  isn't held while hashing (FR-1).
- `PATCH /api/account`: the session's user gets a new nickname, checked by the same
  FR-1 functions as sign-up (Story 1.6). It writes nothing else.

Nothing here logs the email, password or nickname (NFR-3): refusals log `code`.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.concurrency import run_in_threadpool

from app.features.account.validation import (
    Limits,
    nickname_error,
    normalize_nickname,
    validate_sign_up,
)
from app.settings import Settings
from app.shared.api.auth import (
    CurrentSession,
    create_session,
    hash_password,
    network_key,
    not_logged_in,
    set_session_cookie,
)
from app.shared.api.deps import AppSettings
from app.shared.api.errors import AppError, ErrorCode, ErrorEnvelope, FieldCode, FieldError
from app.shared.persistence.db import DbSession, Sessionmaker
from app.shared.persistence.models import AuthAttempt, User

logger = logging.getLogger("app.account")

SIGN_UP = "sign_up"
LIMIT_WINDOW = timedelta(hours=1)


class SignUpRequest(BaseModel):
    """All four are required. Strict: a JSON `null` or another type is `wrong_type`."""

    model_config = ConfigDict(strict=True)

    email: str
    password: str
    nickname: str
    stay_logged_in: bool


class NicknameRequest(BaseModel):
    """Required. Strict: a JSON `null` or another type is `wrong_type`."""

    model_config = ConfigDict(strict=True)

    nickname: str


def _limits(settings: Settings) -> Limits:
    return Limits(
        password_min=settings.password_min_length,
        password_max=settings.password_max_length,
        nickname_min=settings.nickname_min_length,
        nickname_max=settings.nickname_max_length,
    )


def _refuse(error: AppError) -> AppError:
    logger.info("sign-up refused", extra={"code": error.code.value})
    return error


def _refuse_nickname(error: AppError) -> AppError:
    logger.info("nickname change refused", extra={"code": error.code.value})
    return error


async def _count_attempt(
    sessionmaker: async_sessionmaker[AsyncSession], key: str, now: datetime, limit: int
) -> None:
    """Counts this request for its network and refuses it above the hourly limit.

    Its own transaction, committed before the caller validates or hashes: the
    advisory lock on the key keeps count-then-insert exact when requests from one
    network arrive at once, and is held only for the count and the insert, so a
    school class signing up together doesn't queue behind bcrypt and fill the pool
    (FR-1, AD-14). It runs before the request session touches the database, so a
    request holds one pool connection at a time.
    """
    async with sessionmaker() as attempts, attempts.begin():
        await attempts.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": key})
        earlier = await attempts.scalar(
            select(func.count())
            .select_from(AuthAttempt)
            .where(
                AuthAttempt.kind == SIGN_UP,
                AuthAttempt.network_key == key,
                AuthAttempt.created_at > now - LIMIT_WINDOW,
            )
        )
        attempts.add(AuthAttempt(kind=SIGN_UP, address_key=None, network_key=key, created_at=now))
    if (earlier or 0) >= limit:
        raise _refuse(AppError(ErrorCode.rate_limited, 429, []))


def build_account_router() -> APIRouter:
    router = APIRouter(prefix="/api", tags=["account"])

    @router.post(
        "/account",
        status_code=204,
        responses={
            409: {"model": ErrorEnvelope, "description": "`email_in_use`: the address has a user."},
            422: {
                "model": ErrorEnvelope,
                "description": "`invalid_input`, with every failing field in `fields`.",
            },
            429: {
                "model": ErrorEnvelope,
                "description": "`rate_limited`: too many sign-ups from this network.",
            },
            500: {
                "model": ErrorEnvelope,
                "description": "`internal_error`, also when the playtest lacks X-Client-IP.",
            },
        },
    )
    async def sign_up(
        body: SignUpRequest,
        request: Request,
        response: Response,
        db: DbSession,
        sessionmaker: Sessionmaker,
        settings: AppSettings,
    ) -> None:
        """Create a user and log this device in. No email is sent (FR-1)."""
        now = datetime.now(UTC)
        key = network_key(request, settings)
        await _count_attempt(sessionmaker, key, now, settings.sign_up_limit_per_hour)

        try:
            valid = validate_sign_up(body.email, body.password, body.nickname, _limits(settings))
        except AppError as error:
            raise _refuse(error) from None

        password_hash = await run_in_threadpool(hash_password, valid.password)
        user_id = await db.scalar(
            insert(User)
            .values(
                id=uuid.uuid4(),
                email=valid.email,
                password_hash=password_hash,
                nickname=valid.nickname,
                created_at=now,
                last_active_at=now,
            )
            .on_conflict_do_nothing(index_elements=[User.email])
            .returning(User.id)
        )
        if user_id is None:
            field = FieldError(field="email", code=FieldCode.email_in_use)
            raise _refuse(AppError(ErrorCode.email_in_use, 409, [field]))

        session, token = await create_session(
            db, user_id=user_id, stay_logged_in=body.stay_logged_in, now=now, settings=settings
        )
        set_session_cookie(response, token, session, settings)
        logger.info("user created", extra={"user_id": str(user_id)})

    @router.patch(
        "/account",
        status_code=204,
        responses={
            401: {"model": ErrorEnvelope, "description": "`not_logged_in`: no valid session."},
            422: {
                "model": ErrorEnvelope,
                "description": "`invalid_input`, with the nickname's field code in `fields`.",
            },
            500: {"model": ErrorEnvelope, "description": "`internal_error`."},
        },
    )
    async def change_nickname(
        body: NicknameRequest, session: CurrentSession, db: DbSession, settings: AppSettings
    ) -> None:
        """Change the player's nickname (FR-1). Nothing else changes."""
        # Returns None, never a Response, so a cookie the session check re-issued still
        # reaches the client (AD-10).
        nickname = normalize_nickname(body.nickname)
        code = nickname_error(nickname, _limits(settings))
        if code is not None:
            field = FieldError(field="nickname", code=code)
            raise _refuse_nickname(AppError(ErrorCode.invalid_input, 422, [field]))

        changed = await db.scalar(
            update(User)
            .where(User.id == session.user_id)
            .values(nickname=nickname)
            .returning(User.id)
            .execution_options(synchronize_session=False)
        )
        if changed is None:
            # The user was deleted after the session check (Story 1.7's cascade).
            raise not_logged_in()
        logger.info("nickname changed", extra={"user_id": str(session.user_id)})

    return router
