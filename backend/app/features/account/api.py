"""The account: sign-up and the nickname change (FR-1, AD-10).

- `POST /api/account`: limit -> validate -> hash -> sign-up guards -> insert the user
  -> session -> cookie. While PLAYTEST_RECORDS is on, the kernel's sign-up guards run
  just before the insert, so an unlisted address gets `403 sign_up_closed` and never
  learns whether it has a user (FR-50, AD-15, Story 1.8).
  Every request that reaches the handler is counted first, so refused ones use the
  budget too. The count runs in its own short transaction, committed before
  validation and bcrypt, so the row survives any refusal and the per-network lock
  isn't held while hashing (FR-1).
- `PATCH /api/account`: the session's user gets a new nickname, checked by the same
  FR-1 functions as sign-up (Story 1.6). It writes nothing else.
- `DELETE /api/account`: the player deletes their user with the current password
  (FR-44, Story 1.7). A wrong password counts as a failed login for (address, network),
  and at the login limit the request ends this session instead. It holds one pool
  connection at a time (AD-4): a short read of the session and user, then the count,
  then bcrypt, and only then the request session.
- `PUT /api/account/password`: the player changes their password with the current one
  (FR-4, Story 1.10). The same order and counting as the deletion; on success this
  device stays logged in, every other session and every unused reset link goes.

Nothing here logs the email, password or nickname (NFR-3): refusals log `code`, and the
deletion's and the password change's refusals `code` and `user_id`.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.concurrency import run_in_threadpool

from app.features.account.deletion import delete_account
from app.features.account.models import ResetLink
from app.features.account.sessions_api import LOGIN_FAILED, count_login_failure
from app.features.account.validation import (
    Limits,
    nickname_error,
    normalize_nickname,
    password_error,
    validate_sign_up,
)
from app.settings import Settings
from app.shared.api.auth import (
    CurrentSession,
    address_key,
    clear_session_cookie,
    cookie_session_id,
    create_session,
    hash_password,
    network_key,
    not_logged_in,
    set_session_cookie,
    verify_password,
)
from app.shared.api.deps import AppSettings
from app.shared.api.errors import AppError, ErrorCode, ErrorEnvelope, FieldCode, FieldError
from app.shared.engine.kernel import Kernel
from app.shared.persistence.db import DbSession, Sessionmaker
from app.shared.persistence.models import AuthAttempt, User, UserSession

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


class DeleteAccountRequest(BaseModel):
    """Required. Strict: a JSON `null` or another type is `wrong_type`."""

    model_config = ConfigDict(strict=True)

    password: str


class ChangePasswordRequest(BaseModel):
    """Both required. Strict: a JSON `null` or another type is `wrong_type`."""

    model_config = ConfigDict(strict=True)

    current_password: str
    new_password: str


DELETION_REFUSED = "account deletion refused"
PASSWORD_CHANGE_REFUSED = "password change refused"


@dataclass(frozen=True, slots=True)
class _Caller:
    """The session and user a deletion or a password change is for, read before anything
    is counted."""

    session_id: uuid.UUID
    user_id: uuid.UUID
    email: str
    password_hash: str
    stay_logged_in: bool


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


def _refuse_for(message: str, error: AppError, user_id: uuid.UUID) -> AppError:
    """Logs a refusal of the deletion or the password change: `code` and `user_id` only."""
    logger.info(message, extra={"code": error.code.value, "user_id": str(user_id)})
    return error


def _refuse_deletion(error: AppError, user_id: uuid.UUID) -> AppError:
    return _refuse_for(DELETION_REFUSED, error, user_id)


def _refuse_password_change(error: AppError, user_id: uuid.UUID) -> AppError:
    return _refuse_for(PASSWORD_CHANGE_REFUSED, error, user_id)


async def _read_caller(
    request: Request, sessionmaker: async_sessionmaker[AsyncSession], settings: Settings
) -> _Caller:
    """Step 1 of a deletion or a password change: the cookie's session (a valid JWT, its
    row present and not expired) and its user's email and hash, in a short transaction of
    their own, closed before the count opens its own (AD-4). Anything missing is
    `401 not_logged_in`."""
    session_id = cookie_session_id(request, settings)
    async with sessionmaker() as read, read.begin():
        row = (
            await read.execute(
                select(
                    UserSession.user_id,
                    User.email,
                    User.password_hash,
                    UserSession.stay_logged_in,
                )
                .join(User, User.id == UserSession.user_id)
                .where(UserSession.id == session_id, UserSession.expires_at > datetime.now(UTC))
            )
        ).one_or_none()
    if row is None:
        raise not_logged_in()
    return _Caller(session_id, row.user_id, row.email, row.password_hash, row.stay_logged_in)


async def _end_this_session(db: AsyncSession, caller: _Caller, message: str) -> AppError:
    """At the login limit: lock the user (AD-4), delete this session row, and return the
    `401 not_logged_in` to raise, logged with `message`. The request session commits on
    the refusal."""
    await db.execute(select(User.id).where(User.id == caller.user_id).with_for_update())
    await db.execute(delete(UserSession).where(UserSession.id == caller.session_id))
    return _refuse_for(message, AppError(ErrorCode.not_logged_in, 401), caller.user_id)


async def _lock_and_reread(db: AsyncSession, caller: _Caller) -> bool:
    """AD-4: lock the user, then re-read this session; a logout everywhere, a password
    change or a deletion that held the lock may have ended it. False when it is gone."""
    await db.execute(select(User.id).where(User.id == caller.user_id).with_for_update())
    still = await db.scalar(
        select(UserSession.id).where(
            UserSession.id == caller.session_id, UserSession.expires_at > datetime.now(UTC)
        )
    )
    return still is not None


async def _clear_failures(db: AsyncSession, address: str, network: str) -> None:
    """A right current password clears the pair's count, as a successful login does."""
    await db.execute(
        delete(AuthAttempt).where(
            AuthAttempt.kind == LOGIN_FAILED,
            AuthAttempt.address_key == address,
            AuthAttempt.network_key == network,
        )
    )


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

        try:
            valid = validate_sign_up(body.email, body.password, body.nickname, _limits(settings))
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

    @router.delete(
        "/account",
        status_code=204,
        responses={
            401: {
                "model": ErrorEnvelope,
                "description": (
                    "`not_logged_in`: no valid session, or too many wrong passwords here, "
                    "which also ends this session."
                ),
            },
            403: {
                "model": ErrorEnvelope,
                "description": "`wrong_password`, with the password's field code in `fields`.",
            },
            422: {
                "model": ErrorEnvelope,
                "description": "`invalid_input`: the password is missing or not a string.",
            },
            500: {
                "model": ErrorEnvelope,
                "description": "`internal_error`, also when the playtest lacks X-Client-IP.",
            },
        },
    )
    async def delete_my_account(
        body: DeleteAccountRequest,
        request: Request,
        response: Response,
        db: DbSession,
        sessionmaker: Sessionmaker,
        settings: AppSettings,
    ) -> None:
        """Delete the player's user, every session and the game (FR-44). Can't be undone.

        Never `429`: at the login limit the answer is `401` and this session ends, so a
        shared PC left logged in can't be used to guess the password.
        """
        kernel: Kernel = request.app.state.kernel
        caller = await _read_caller(request, sessionmaker, settings)
        address = address_key(settings, caller.email)
        network = network_key(request, settings)
        count = await count_login_failure(
            sessionmaker, settings, address=address, network=network, now=datetime.now(UTC)
        )
        if count == "paused":
            # The answer is the same whatever the password is, so bcrypt is skipped.
            raise await _end_this_session(db, caller, DELETION_REFUSED)

        matches = await run_in_threadpool(verify_password, body.password, caller.password_hash)
        if not matches:
            if count == "at_limit":
                raise await _end_this_session(db, caller, DELETION_REFUSED)
            field = FieldError(field="password", code=FieldCode.wrong_password)
            raise _refuse_deletion(AppError(ErrorCode.wrong_password, 403, [field]), caller.user_id)

        if not await _lock_and_reread(db, caller):
            raise _refuse_deletion(AppError(ErrorCode.not_logged_in, 401), caller.user_id)
        deleted = await delete_account(
            db, caller.user_id, kernel, playtest_records=settings.playtest_records
        )
        if deleted is None:
            raise _refuse_deletion(AppError(ErrorCode.not_logged_in, 401), caller.user_id)
        await _clear_failures(db, address, network)
        clear_session_cookie(response, settings)
        logger.info("account deleted", extra={"user_id": str(caller.user_id)})

    @router.put(
        "/account/password",
        status_code=204,
        responses={
            401: {
                "model": ErrorEnvelope,
                "description": (
                    "`not_logged_in`: no valid session, or too many wrong passwords here, "
                    "which also ends this session."
                ),
            },
            403: {
                "model": ErrorEnvelope,
                "description": (
                    "`wrong_password`, with the current password's field code in `fields`."
                ),
            },
            422: {
                "model": ErrorEnvelope,
                "description": (
                    "`invalid_input`: the new password is too short or too long, or a field "
                    "is missing or not a string."
                ),
            },
            500: {
                "model": ErrorEnvelope,
                "description": "`internal_error`, also when the playtest lacks X-Client-IP.",
            },
        },
    )
    async def change_password(
        body: ChangePasswordRequest,
        request: Request,
        response: Response,
        db: DbSession,
        sessionmaker: Sessionmaker,
        settings: AppSettings,
    ) -> None:
        """Change the player's password with the current one (FR-4). This device stays
        logged in on a new session and cookie; every old session, this one included, and
        every unused reset link goes, so a copied cookie stops working too.

        Never `429`: at the login limit the answer is `401` and this session ends, as on
        deletion.
        """
        caller = await _read_caller(request, sessionmaker, settings)
        # The new password is checked first, so a too-short one costs neither a count nor
        # bcrypt; the current password isn't checked, so nothing is counted.
        code = password_error(body.new_password, _limits(settings))
        if code is not None:
            field = FieldError(field="new_password", code=code)
            raise _refuse_password_change(
                AppError(ErrorCode.invalid_input, 422, [field]), caller.user_id
            )

        address = address_key(settings, caller.email)
        network = network_key(request, settings)
        count = await count_login_failure(
            sessionmaker, settings, address=address, network=network, now=datetime.now(UTC)
        )
        if count == "paused":
            raise await _end_this_session(db, caller, PASSWORD_CHANGE_REFUSED)

        matches = await run_in_threadpool(
            verify_password, body.current_password, caller.password_hash
        )
        if not matches:
            if count == "at_limit":
                raise await _end_this_session(db, caller, PASSWORD_CHANGE_REFUSED)
            field = FieldError(field="current_password", code=FieldCode.wrong_password)
            raise _refuse_password_change(
                AppError(ErrorCode.wrong_password, 403, [field]), caller.user_id
            )

        password_hash = await run_in_threadpool(hash_password, body.new_password)
        if not await _lock_and_reread(db, caller):
            raise _refuse_password_change(AppError(ErrorCode.not_logged_in, 401), caller.user_id)
        # Under the lock, the hash bcrypt checked must still be the user's: the current
        # password it matched may no longer be current (#185).
        locked_hash = await db.scalar(select(User.password_hash).where(User.id == caller.user_id))
        if locked_hash != caller.password_hash:
            raise _refuse_password_change(AppError(ErrorCode.not_logged_in, 401), caller.user_id)
        await db.execute(
            update(User)
            .where(User.id == caller.user_id)
            .values(password_hash=password_hash)
            .execution_options(synchronize_session=False)
        )
        await db.execute(delete(UserSession).where(UserSession.user_id == caller.user_id))
        session, token = await create_session(
            db,
            user_id=caller.user_id,
            stay_logged_in=caller.stay_logged_in,
            now=datetime.now(UTC),
            settings=settings,
        )
        await db.execute(delete(ResetLink).where(ResetLink.user_id == caller.user_id))
        await _clear_failures(db, address, network)
        set_session_cookie(response, token, session, settings)
        logger.info("password changed", extra={"user_id": str(caller.user_id)})

    return router
