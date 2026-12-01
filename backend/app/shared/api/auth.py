"""Passwords, attempt keys and sessions: the kernel's one auth module (AD-10).

- Passwords are stored as `bcrypt(base64(sha256(password)))`, so bcrypt's 72-byte
  input limit never cuts a password.
- Attempt keys are HMAC-SHA256 under `HASH_SECRET`; every writer and reader of
  `auth_attempts` gets its keys from `hmac_key` here. The network is the client's
  IPv4 address or IPv6 /64, read only from `X-Client-IP`, which Caddy overwrites
  with the peer address (forged forwarding headers are never read).
- A session is a `sessions` row plus the `lm_session` cookie: an HS256 JWT holding
  only `sid` and `exp`. `current_session` checks both, and the row is the authority.
  Story 1.4 adds sliding expiry and the `last_active_at` write to it.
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
from sqlalchemy.ext.asyncio import AsyncSession

from app.settings import Settings
from app.shared.api.deps import AppSettings
from app.shared.api.errors import AppError, ErrorCode
from app.shared.persistence.db import DbSession
from app.shared.persistence.models import UserSession

logger = logging.getLogger("app.auth")

SESSION_COOKIE = "lm_session"
CLIENT_IP_HEADER = "X-Client-IP"
JWT_ALGORITHM = "HS256"
# Without X-Client-IP, local and ci count every request as this one network.
PLACEHOLDER_NETWORK = "net:placeholder"
IPV6_PREFIX = 64


# --- passwords -------------------------------------------------------------


def _prehash(password: str) -> bytes:
    # surrogatepass: a lone surrogate from JSON hashes instead of failing.
    digest = hashlib.sha256(password.encode("utf-8", "surrogatepass")).digest()
    return base64.b64encode(digest)


def hash_password(password: str) -> str:
    """CPU-bound (bcrypt): call it from a worker thread in a request."""
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(_prehash(password), password_hash.encode("ascii"))


# --- attempt keys ----------------------------------------------------------


def hmac_key(settings: Settings, value: str) -> str:
    """The one key function for `auth_attempts` (hex HMAC-SHA256 under HASH_SECRET)."""
    return hmac.new(
        settings.hash_secret.encode("utf-8"), value.encode("utf-8"), hashlib.sha256
    ).hexdigest()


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


async def create_session(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    stay_logged_in: bool,
    now: datetime,
    settings: Settings,
) -> tuple[UserSession, str]:
    """Adds a session row and returns it with its JWT (`sid`, `exp`)."""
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
    token = jwt.encode(
        {"sid": str(row.id), "exp": row.expires_at}, settings.jwt_secret, algorithm=JWT_ALGORITHM
    )
    return row, token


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
        secure=settings.app_env not in ("local", "ci"),
        httponly=True,
        samesite="lax",
    )


def _not_logged_in() -> AppError:
    logger.info("refused", extra={"code": ErrorCode.not_logged_in.value})
    return AppError(ErrorCode.not_logged_in, 401)


async def current_session(request: Request, db: DbSession, settings: AppSettings) -> UserSession:
    """The caller's session: a valid JWT whose row exists and has not expired.

    Anything else is `401 not_logged_in`.
    """
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise _not_logged_in()
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sid", "exp"]},
        )
        session_id = uuid.UUID(str(claims["sid"]))
    except (jwt.InvalidTokenError, ValueError):
        raise _not_logged_in() from None
    row = await db.get(UserSession, session_id)
    if row is None or row.expires_at <= datetime.now(UTC):
        raise _not_logged_in()
    return row


CurrentSession = Annotated[UserSession, Depends(current_session)]
