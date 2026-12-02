"""Reset links and the reset request count (FR-3, AD-10).

- `create_reset_link` is the one way to make a link: the endpoint and the CLI both use
  it. A new link deletes the user's older ones, so only the newest works.
- The token is `secrets.token_urlsafe(32)`, and only its SHA-256 hex is stored. The link
  carries the token in the fragment, `{PUBLIC_BASE_URL}/nytt-passord#token=…`, so it never
  reaches a server log or a `Referer` (AD-12).
- `count_reset_request` holds a request back at the per-address limits. It runs in its own
  short transaction under a per-address advisory lock, as login's count does (AD-4's
  exception). Only requests that pass are counted, so held-back requests can't keep an
  address blocked.

Nothing here logs the address or the token (NFR-3).
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.features.account.models import ResetLink
from app.settings import Settings
from app.shared.persistence.models import AuthAttempt, User

RESET_REQUESTED = "reset_requested"
RESET_SENT = "reset_sent"
TOKEN_BYTES = 32
LINK_PATH = "/nytt-passord#token="


def token_hash(token: str) -> str:
    """The stored form of a token: SHA-256 hex. Any string hashes, a malformed one too."""
    # surrogatepass: a lone surrogate from JSON hashes instead of failing.
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def reset_link_url(settings: Settings, token: str) -> str:
    if not settings.public_base_url:
        raise RuntimeError("PUBLIC_BASE_URL is needed to make a reset link")
    return f"{settings.public_base_url.rstrip('/')}{LINK_PATH}{token}"


async def create_reset_link(
    db: AsyncSession, user_id: uuid.UUID, now: datetime, settings: Settings
) -> str:
    """Deletes the user's older links, adds a new one and returns its URL.

    Locks `users … FOR UPDATE` first (AD-4), so two links made at once for one user (the
    endpoint and the CLI) can't both survive. The caller's transaction commits it.
    """
    await db.execute(select(User.id).where(User.id == user_id).with_for_update())
    await db.execute(delete(ResetLink).where(ResetLink.user_id == user_id))
    token = secrets.token_urlsafe(TOKEN_BYTES)
    db.add(
        ResetLink(
            id=uuid.uuid4(),
            user_id=user_id,
            token_hash=token_hash(token),
            created_at=now,
            expires_at=now + timedelta(minutes=settings.reset_link_minutes),
        )
    )
    await db.flush()
    return reset_link_url(settings, token)


async def count_reset_request(
    sessionmaker: async_sessionmaker[AsyncSession],
    settings: Settings,
    *,
    address: str,
    network: str,
    now: datetime,
) -> bool:
    """True when the request is held back; otherwise counts it and returns False.

    Held back: `reset_per_address_per_minute` requests counted for the address in the
    last minute, or `reset_per_address_per_day` in the last rolling 24 hours. A held-back
    request writes nothing. Keyed by address only (FR-3); the row carries the network key
    because the column is NOT NULL.
    """
    async with sessionmaker() as attempts, attempts.begin():
        await attempts.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": f"reset:{address}"}
        )
        minute = now - timedelta(minutes=1)
        counts = (
            await attempts.execute(
                select(
                    func.count().filter(AuthAttempt.created_at > minute),
                    func.count(),
                ).where(
                    and_(
                        AuthAttempt.kind == RESET_REQUESTED,
                        AuthAttempt.address_key == address,
                        AuthAttempt.created_at > now - timedelta(hours=24),
                    )
                )
            )
        ).one()
        held_back = (
            counts[0] >= settings.reset_per_address_per_minute
            or counts[1] >= settings.reset_per_address_per_day
        )
        if not held_back:
            attempts.add(
                AuthAttempt(
                    kind=RESET_REQUESTED, address_key=address, network_key=network, created_at=now
                )
            )
    return held_back


def utc_day_start(now: datetime) -> datetime:
    return now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)


async def daily_cap_reached(db: AsyncSession, settings: Settings, now: datetime) -> bool:
    """Whether Resend has accepted `reset_daily_cap` reset emails this UTC day (AD-10)."""
    sent = await db.scalar(
        select(func.count())
        .select_from(AuthAttempt)
        .where(AuthAttempt.kind == RESET_SENT, AuthAttempt.created_at >= utc_day_start(now))
    )
    return (sent or 0) >= settings.reset_daily_cap
