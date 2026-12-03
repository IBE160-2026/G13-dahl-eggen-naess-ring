"""Password reset (FR-3, AD-10, AD-11).

- `POST /api/password-reset`: always `200 {reset_by}`, for any string, so the answer
  never tells whether the address has a user. A request that passes the per-address
  limits is counted, and if the address has a user a new link is made (not with the
  null sender, `reset_by: team`: the team's CLI link stays the only one). The email goes in
  a background task after the response, so Resend's delay never shows. Making the link
  still costs a known address a few database round trips before the answer; sign-up's
  `409 email_in_use` already tells whether an address has a user (Story 1.5 review, D1).
  Nothing here answers `429`.
- `POST /api/password-reset/complete`: uses a link once. A password outside the FR-1
  lengths is `422` before any database work. A token with no live row is `410` before the
  password is hashed, so random tokens cost no bcrypt. Then, in AD-4's order: lock the user, delete
  the link (`410 reset_link_invalid` when no live row matches), set the new hash, delete
  every session and the address's login failures on every network, and log this device
  in. No limit applies, the login pause included.

Nothing here logs the address, the password or the token (NFR-3): refusals log `code`.
"""

import logging
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.concurrency import run_in_threadpool

from app.features.account.email import RESET_TEMPLATE, SEND_FAILED, EmailSender
from app.features.account.models import ResetLink
from app.features.account.reset_links import (
    RESET_SENT,
    count_reset_request,
    create_reset_link,
    daily_cap_reached,
    token_hash,
)
from app.features.account.sessions_api import LOGIN_FAILED
from app.features.account.validation import (
    Limits,
    is_valid_email,
    normalize_email,
    password_error,
)
from app.settings import Settings
from app.shared.api.auth import (
    address_key,
    create_session,
    hash_password,
    network_key,
    set_session_cookie,
)
from app.shared.api.deps import AppSettings
from app.shared.api.errors import (
    AppError,
    ErrorCode,
    ErrorEnvelope,
    FieldError,
    ResetBy,
)
from app.shared.persistence.db import DbSession, Sessionmaker
from app.shared.persistence.models import AuthAttempt, User, UserSession

logger = logging.getLogger("app.account")


class ResetRequest(BaseModel):
    """Strict: a JSON `null` or another type is `wrong_type`."""

    model_config = ConfigDict(strict=True)

    email: str


class ResetRequested(BaseModel):
    """Who gives the player the link: an email, or the team in the playtest (AD-11)."""

    reset_by: ResetBy


class ResetComplete(BaseModel):
    """Both are required. Strict: a JSON `null` or another type is `wrong_type`."""

    model_config = ConfigDict(strict=True)

    token: str
    password: str


def get_email_sender(request: Request) -> EmailSender:
    """The sender `create_app` picked at startup (AD-11)."""
    sender: EmailSender = request.app.state.email_sender
    return sender


Sender = Annotated[EmailSender, Depends(get_email_sender)]


def _refuse(error: AppError) -> AppError:
    logger.info("reset refused", extra={"code": error.code.value})
    return error


async def send_reset_email(
    sender: EmailSender,
    sessionmaker: async_sessionmaker[AsyncSession],
    settings: Settings,
    *,
    user_id: uuid.UUID,
    email: str,
    link: str,
    address: str,
    network: str,
) -> None:
    """The background task: sends the email, and counts it toward the daily cap when a
    capped sender (Resend) accepted it, in its own short transaction."""
    context = {"link": link, "minutes": settings.reset_link_minutes}
    try:
        accepted = await sender.send(RESET_TEMPLATE, to=email, user_id=user_id, context=context)
        if accepted and sender.capped:
            async with sessionmaker() as attempts, attempts.begin():
                attempts.add(
                    AuthAttempt(
                        kind=RESET_SENT,
                        address_key=address,
                        network_key=network,
                        created_at=datetime.now(UTC),
                    )
                )
    except Exception:
        # After the response: log it here, with no address or link (NFR-3).
        logger.error("reset email failed", extra={"code": SEND_FAILED, "user_id": str(user_id)})


GONE = {
    "model": ErrorEnvelope,
    "description": (
        "`reset_link_invalid`: the link is unknown, used, expired or replaced. Carries `reset_by`."
    ),
}
INVALID = {
    "model": ErrorEnvelope,
    "description": "`invalid_input`: a field is missing or of the wrong type, or the "
    "password is outside the FR-1 lengths (`password`: `too_short`, `too_long`).",
}
INTERNAL = {
    "model": ErrorEnvelope,
    "description": "`internal_error`, also when the playtest lacks X-Client-IP.",
}


def build_reset_router() -> APIRouter:
    router = APIRouter(prefix="/api", tags=["account"])

    @router.post(
        "/password-reset",
        responses={
            422: {
                "model": ErrorEnvelope,
                "description": "`invalid_input`: `email` is missing or not a string.",
            },
            500: INTERNAL,
        },
    )
    async def request_reset(
        body: ResetRequest,
        request: Request,
        background: BackgroundTasks,
        db: DbSession,
        sessionmaker: Sessionmaker,
        settings: AppSettings,
        sender: Sender,
    ) -> ResetRequested:
        """Ask for a reset link (FR-3). The same answer for every address."""
        now = datetime.now(UTC)
        email = normalize_email(body.email)
        address = address_key(settings, email)
        network = network_key(request, settings)
        held_back = await count_reset_request(
            sessionmaker, settings, address=address, network=network, now=now
        )
        if held_back:
            logger.info("reset held back", extra={"code": "reset_held_back"})
            return ResetRequested(reset_by=sender.reset_by)
        if sender.reset_by == "team":
            # No email reaches the player, and a new link would cancel the one the team
            # printed with the CLI: the request is counted and changes nothing.
            logger.info("reset by team", extra={"code": "reset_by_team"})
            return ResetRequested(reset_by=sender.reset_by)

        user_id = None
        if is_valid_email(email):
            # A malformed address (NUL, a lone surrogate) never reaches Postgres.
            user_id = await db.scalar(select(User.id).where(User.email == email))
        if user_id is None:
            return ResetRequested(reset_by=sender.reset_by)
        if sender.capped and await daily_cap_reached(db, settings, now):
            logger.warning(
                "reset daily cap reached",
                extra={"code": "reset_cap_reached", "user_id": str(user_id)},
            )
            return ResetRequested(reset_by=sender.reset_by)

        link = await create_reset_link(db, user_id, now, settings)
        background.add_task(
            send_reset_email,
            sender,
            sessionmaker,
            settings,
            user_id=user_id,
            email=email,
            link=link,
            address=address,
            network=network,
        )
        logger.info("reset link created", extra={"user_id": str(user_id)})
        return ResetRequested(reset_by=sender.reset_by)

    @router.post(
        "/password-reset/complete",
        status_code=204,
        responses={
            410: GONE,
            422: INVALID,
            500: {"model": ErrorEnvelope, "description": "`internal_error`."},
        },
    )
    async def complete_reset(
        body: ResetComplete,
        response: Response,
        db: DbSession,
        settings: AppSettings,
        sender: Sender,
    ) -> None:
        """Set a new password with a reset link, and log this device in (FR-3).

        Every other device is logged out.
        """
        limits = Limits(
            password_min=settings.password_min_length,
            password_max=settings.password_max_length,
            nickname_min=settings.nickname_min_length,
            nickname_max=settings.nickname_max_length,
        )
        if (code := password_error(body.password, limits)) is not None:
            field = FieldError(field="password", code=code)
            raise _refuse(AppError(ErrorCode.invalid_input, 422, [field]))

        now = datetime.now(UTC)
        digest = token_hash(body.token)

        def gone() -> AppError:
            return _refuse(AppError(ErrorCode.reset_link_invalid, 410, reset_by=sender.reset_by))

        # A cheap, unlocked look first, so an unknown or expired token costs no bcrypt.
        owner = await db.scalar(
            select(ResetLink.user_id).where(
                ResetLink.token_hash == digest, ResetLink.expires_at > now
            )
        )
        if owner is None:
            raise gone()
        # The hash before any lock, so no row is held during bcrypt.
        new_hash = await run_in_threadpool(hash_password, body.password)
        # AD-4: the user first. A second use of the same link waits here, then finds the
        # row gone below.
        user = (
            await db.execute(select(User.id, User.email).where(User.id == owner).with_for_update())
        ).one_or_none()
        if user is None:
            raise gone()
        used = await db.scalar(
            delete(ResetLink)
            .where(ResetLink.token_hash == digest, ResetLink.expires_at > now)
            .returning(ResetLink.user_id)
        )
        if used is None:
            raise gone()

        await db.execute(
            update(User)
            .where(User.id == user.id)
            .values(password_hash=new_hash)
            .execution_options(synchronize_session=False)
        )
        await db.execute(delete(UserSession).where(UserSession.user_id == user.id))
        await db.execute(
            delete(AuthAttempt).where(
                AuthAttempt.kind == LOGIN_FAILED,
                AuthAttempt.address_key == address_key(settings, user.email),
            )
        )
        session, token = await create_session(
            db, user_id=user.id, stay_logged_in=False, now=now, settings=settings
        )
        set_session_cookie(response, token, session, settings)
        logger.info("password reset", extra={"user_id": str(user.id)})

    return router
