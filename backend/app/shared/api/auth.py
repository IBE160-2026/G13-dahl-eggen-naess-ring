"""Passwords, attempt keys and sessions: the kernel's one auth module (AD-10).

- Passwords are stored as `bcrypt(base64(sha256(password)))`, so bcrypt's 72-byte
  input limit never cuts a password.
- Attempt keys are HMAC-SHA256 under `HASH_SECRET`; every writer and reader of
  `auth_attempts` gets its keys from `hmac_key` here. The network is the client's
  IPv4 address or IPv6 /64, read only from `X-Client-IP`, which Caddy overwrites
  with the peer address (forged forwarding headers are never read).
- A session is a `sessions` row plus the `lm_session` cookie: an HS256 JWT holding
  only `sid` and `exp`. `current_session` checks both, and the row is the authority.
  It slides the expiry at most once a minute, re-issues the cookie when it does, and
  writes `users.last_active_at` (Story 1.4). `create_session` writes it too, so a login
  counts as activity even if the player leaves within the minute (Story 1.7). A slide
  locks the user first and re-reads the session, as the logouts do (AD-4). The logouts use the
  non-sliding `existing_session`, so their response carries only the cookie's clear.
"""

import base64
import hashlib
import hmac
import ipaddress
import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

import bcrypt
import jwt
from fastapi import Depends, Request, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import set_committed_value

from app.settings import Settings
from app.shared.api.deps import AppSettings
from app.shared.api.errors import AppError, ErrorCode, keep_cookie_on_refusal
from app.shared.persistence.db import DbSession
from app.shared.persistence.models import User, UserSession

logger = logging.getLogger("app.auth")

SESSION_COOKIE = "lm_session"
CLIENT_IP_HEADER = "X-Client-IP"
JWT_ALGORITHM = "HS256"
# Without X-Client-IP, local and ci count every request as this one network.
PLACEHOLDER_NETWORK = "net:placeholder"
IPV6_PREFIX = 64
# The session check writes at most this often per session (AD-10).
SLIDE_INTERVAL = timedelta(seconds=60)


# --- passwords -------------------------------------------------------------


def _prehash(password: str) -> bytes:
    # surrogatepass: a lone surrogate from JSON hashes instead of failing.
    digest = hashlib.sha256(password.encode("utf-8", "surrogatepass")).digest()
    return base64.b64encode(digest)


# bcrypt's cost (2^12 rounds, bcrypt's own default). Only the test suite lowers it, for
# the hashes its own tests make (tests/conftest.py); the app never changes it.
BCRYPT_ROUNDS = 12


def hash_password(password: str) -> str:
    """CPU-bound (bcrypt): call it from a worker thread in a request."""
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt(BCRYPT_ROUNDS)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    """CPU-bound (bcrypt): call it from a worker thread in a request."""
    return bcrypt.checkpw(_prehash(password), password_hash.encode("ascii"))


# Checked when a login names no user, so an unknown address does the same bcrypt work
# as a known one (FR-2). Computed once, at import, with the same cost as a real hash.
DUMMY_HASH = hash_password("lifemode-dummy-password-never-matches")


# --- attempt keys ----------------------------------------------------------


def hmac_key(settings: Settings, value: str) -> str:
    """The one key function for `auth_attempts` (hex HMAC-SHA256 under HASH_SECRET)."""
    # surrogatepass: a lone surrogate from JSON (a malformed address) keys instead of failing.
    return hmac.new(
        settings.hash_secret.encode("utf-8"),
        value.encode("utf-8", "surrogatepass"),
        hashlib.sha256,
    ).hexdigest()


def address_key(settings: Settings, email: str) -> str:
    """The key of a normalized address in `auth_attempts` (login, and later reset)."""
    return hmac_key(settings, f"addr:{email}")


def client_network(request: Request, settings: Settings) -> str:
    """`net:<IPv4>` or `net:<IPv6 /64>` from X-Client-IP.

    Without a usable header, `local` and `ci` use one placeholder network, and
    `playtest` refuses with `500` (Caddy must always set it).
    """
    raw = request.headers.get(CLIENT_IP_HEADER, "").strip()
    try:
        address = ipaddress.ip_address(raw) if raw else None
    except ValueError:
        address = None
    if address is None:
        if settings.app_env in ("local", "ci"):
            return PLACEHOLDER_NETWORK
        logger.error("client address missing", extra={"code": ErrorCode.internal_error.value})
        raise AppError(ErrorCode.internal_error, 500)
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped is None:
            network = ipaddress.IPv6Network((int(address), IPV6_PREFIX), strict=False)
            return f"net:{network}"
        address = address.ipv4_mapped
    return f"net:{address}"


def network_key(request: Request, settings: Settings) -> str:
    return hmac_key(settings, client_network(request, settings))


# --- sessions --------------------------------------------------------------


def session_lifetime(settings: Settings, stay_logged_in: bool) -> timedelta:
    if stay_logged_in:
        return timedelta(days=settings.session_stay_days)
    return timedelta(minutes=settings.session_idle_minutes)


def _token(session_id: uuid.UUID, expires_at: datetime, settings: Settings) -> str:
    return jwt.encode(
        {"sid": str(session_id), "exp": expires_at}, settings.jwt_secret, algorithm=JWT_ALGORITHM
    )


async def create_session(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    stay_logged_in: bool,
    now: datetime,
    settings: Settings,
) -> tuple[UserSession, str]:
    """Adds a session row and returns it with its JWT (`sid`, `exp`).

    It marks the user active first (`users.last_active_at`), so a login counts for the
    inactivity job even after its session has expired and been deleted (Story 1.7). The
    `users` row before `sessions`, as AD-4's lock order asks.
    """
    await db.execute(
        update(User)
        .where(User.id == user_id)
        .values(last_active_at=now)
        .execution_options(synchronize_session=False)
    )
    row = UserSession(
        id=uuid.uuid4(),
        user_id=user_id,
        created_at=now,
        last_seen_at=now,
        stay_logged_in=stay_logged_in,
        expires_at=now + session_lifetime(settings, stay_logged_in),
    )
    db.add(row)
    await db.flush()
    return row, _token(row.id, row.expires_at, settings)


def _cookie_secure(settings: Settings) -> bool:
    return settings.app_env not in ("local", "ci")


def set_session_cookie(
    response: Response, token: str, session: UserSession, settings: Settings
) -> None:
    """httpOnly, SameSite=Lax, Path=/, Secure outside local/ci.

    Unticked, the cookie has no Max-Age, so it ends with the browser session.
    """
    max_age = None
    if session.stay_logged_in:
        max_age = int(session_lifetime(settings, True).total_seconds())
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=max_age,
        path="/",
        secure=_cookie_secure(settings),
        httponly=True,
        samesite="lax",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    """The logout's clear: `Max-Age=0` with the attributes the cookie was set with."""
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        secure=_cookie_secure(settings),
        httponly=True,
        samesite="lax",
    )


def not_logged_in() -> AppError:
    """`401 not_logged_in`, logged with its code only."""
    logger.info("refused", extra={"code": ErrorCode.not_logged_in.value})
    return AppError(ErrorCode.not_logged_in, 401)


def cookie_session_id(request: Request, settings: Settings) -> uuid.UUID:
    """The `sid` of the request's cookie, if it holds a valid JWT; else `401 not_logged_in`.

    Only the JWT is checked: the caller must still read the row, which is the authority.
    """
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise not_logged_in()
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sid", "exp"]},
        )
        return uuid.UUID(str(claims["sid"]))
    except (jwt.InvalidTokenError, ValueError):
        raise not_logged_in() from None


async def existing_session(request: Request, db: DbSession, settings: AppSettings) -> UserSession:
    """The caller's session: a valid JWT whose row exists and has not expired.

    Anything else is `401 not_logged_in`. It never writes: the logouts use it.
    """
    session_id = cookie_session_id(request, settings)
    row = await db.get(UserSession, session_id)
    if row is None or row.expires_at <= datetime.now(UTC):
        raise not_logged_in()
    return row


async def current_session(
    request: Request, response: Response, db: DbSession, settings: AppSettings
) -> UserSession:
    """`existing_session`, plus the slide (FR-5, AD-10).

    At most once a minute per session it marks the user active, moves the session's
    expiry to now + its lifetime, and re-issues the cookie with that `exp`. AD-4's
    order: it locks `users … FOR UPDATE` first, then re-reads this session, so a
    logout (everywhere) that held the lock and ended the session leaves it
    `401 not_logged_in` with nothing written. Only then does it write the user row and
    the session row. Without a slide it writes nothing and sets no cookie. Handlers
    that use it return a model or `None`, never a `Response`, so the re-issued cookie
    reaches the client on success. An `AppError` refusal after the slide (a `409`, a
    `422` the handler raises) is committed too, so the refusal carries the same cookie
    (`keep_cookie_on_refusal`, #184); a `401 not_logged_in` and a request validation
    error, which rolls the slide back, carry none.
    """
    row = await existing_session(request, db, settings)
    now = datetime.now(UTC)
    if now - row.last_seen_at < SLIDE_INTERVAL:
        return row

    await db.execute(select(User.id).where(User.id == row.user_id).with_for_update())
    # Re-read after the lock: READ COMMITTED sees a logout committed while it waited.
    live = await db.scalar(
        select(UserSession.id).where(UserSession.id == row.id, UserSession.expires_at > now)
    )
    if live is None:
        raise not_logged_in()
    await db.execute(
        update(User)
        .where(User.id == row.user_id)
        .values(last_active_at=now)
        .execution_options(synchronize_session=False)
    )
    expires_at = now + session_lifetime(settings, row.stay_logged_in)
    slid = await db.scalar(
        update(UserSession)
        .where(UserSession.id == row.id, UserSession.expires_at > now)
        .values(last_seen_at=now, expires_at=expires_at)
        .returning(UserSession.id)
        .execution_options(synchronize_session=False)
    )
    if slid is None:
        raise not_logged_in()
    set_committed_value(row, "last_seen_at", now)
    set_committed_value(row, "expires_at", expires_at)
    set_session_cookie(response, _token(row.id, expires_at, settings), row, settings)
    keep_cookie_on_refusal(request, response.headers.getlist("set-cookie")[-1])
    return row


CurrentSession = Annotated[UserSession, Depends(current_session)]
ExistingSession = Annotated[UserSession, Depends(existing_session)]
