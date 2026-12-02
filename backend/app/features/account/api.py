"""`POST /api/account`: sign-up (FR-1, AD-10).

limit -> validate -> hash -> sign-up guards -> insert the user -> session -> cookie.
Every request that reaches the handler is counted first, so refused ones use the
budget too. The count runs in its own short transaction, committed before validation
and bcrypt, so the row survives any refusal and the per-network lock isn't held while
hashing (FR-1). While PLAYTEST_RECORDS is on, the kernel's sign-up guards run just
before the insert, so an unlisted address gets `403 sign_up_closed` and never learns
whether it has a user (FR-50, AD-15). Nothing here logs the email, password or
nickname (NFR-3): refusals log `code`.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.concurrency import run_in_threadpool

from app.features.account.validation import Limits, validate_sign_up
from app.shared.api.auth import create_session, hash_password, network_key, set_session_cookie
from app.shared.api.deps import AppSettings
from app.shared.api.errors import AppError, ErrorCode, ErrorEnvelope, FieldCode, FieldError
from app.shared.engine.kernel import Kernel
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


def _refuse(error: AppError) -> AppError:
    logger.info("sign-up refused", extra={"code": error.code.value})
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


async def _run_sign_up_guards(kernel: Kernel, db: AsyncSession, normalized_email: str) -> None:
    """Runs every guard in order and raises the first refusal (AD-15, AD-21)."""
    for entry in kernel.sign_up_guards:
        refusal = await entry.guard(db, normalized_email)
        if refusal is None:
            continue
        if not isinstance(refusal, AppError):
            # A programming error in the guard, so a 500, not a refusal.
            raise TypeError(f"sign-up guard from {entry.owner!r} returned a non-AppError")
        raise _refuse(refusal)


def build_account_router(kernel: Kernel) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["account"])

    @router.post(
        "/account",
        status_code=204,
        responses={
            403: {
                "model": ErrorEnvelope,
                "description": "`sign_up_closed`: the playtest is on, the address isn't listed.",
            },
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

        limits = Limits(
            password_min=settings.password_min_length,
            password_max=settings.password_max_length,
            nickname_min=settings.nickname_min_length,
            nickname_max=settings.nickname_max_length,
        )
        try:
            valid = validate_sign_up(body.email, body.password, body.nickname, limits)
        except AppError as error:
            raise _refuse(error) from None

        password_hash = await run_in_threadpool(hash_password, valid.password)
        # After bcrypt, so the request session touches the database only now, and an
        # unlisted address costs the same whether or not it has a user (FR-50, NFR-3).
        if settings.playtest_records:
            await _run_sign_up_guards(kernel, db, valid.email)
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

    return router
