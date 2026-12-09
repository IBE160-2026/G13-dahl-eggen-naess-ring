"""The `account` slice's daily cleanup jobs (FR-44, NFR-3, AD-21). `contrib.py` registers them.

Every job is an idempotent delete as of the runner's `now`, so a second run deletes
nothing more. The first three are one statement each, committed by the runner. The
inactivity job deletes each account through `delete_account`, in a transaction of its
own, so one failing account is rolled back, logged and skipped.

Nothing here logs an email (NFR-3): only the job, the error type and `user_id`.
"""

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import delete, exists, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.account.deletion import delete_account
from app.features.account.models import ResetLink
from app.settings import Settings
from app.shared.engine.kernel import Kernel
from app.shared.persistence.models import AuthAttempt, User, UserSession

logger = logging.getLogger("app.jobs")

EXPIRED_SESSIONS = "account.expired_sessions"
EXPIRED_RESET_LINKS = "account.expired_reset_links"
OLD_ATTEMPTS = "account.old_attempts"
INACTIVE_ACCOUNTS = "account.inactive_accounts"

# Every limit counts at most a rolling 24 hours back (FR-1, FR-2, FR-3).
ATTEMPT_AGE = timedelta(hours=24)


async def delete_expired_sessions(
    session: AsyncSession, now: datetime, kernel: Kernel, settings: Settings
) -> None:
    await session.execute(delete(UserSession).where(UserSession.expires_at <= now))


async def delete_expired_reset_links(
    session: AsyncSession, now: datetime, kernel: Kernel, settings: Settings
) -> None:
    await session.execute(delete(ResetLink).where(ResetLink.expires_at <= now))


async def delete_old_attempts(
    session: AsyncSession, now: datetime, kernel: Kernel, settings: Settings
) -> None:
    await session.execute(delete(AuthAttempt).where(AuthAttempt.created_at < now - ATTEMPT_AGE))


async def delete_inactive_accounts(
    session: AsyncSession, now: datetime, kernel: Kernel, settings: Settings
) -> None:
    """Accounts with no activity for `ACCOUNT_INACTIVE_MONTHS` (NFR-3 item 5).

    Activity is `last_active_at` (a login, or an authenticated request that slides its
    session) or a session's `last_seen_at`. `delete_account` checks both again after the
    user's lock, so an account active since the candidates were read stays.
    """
    # Calendar months in Postgres, not by hand.
    cutoff: datetime = await session.scalar(
        text("SELECT CAST(:now AS timestamptz) - make_interval(months => :months)"),
        {"now": now, "months": settings.account_inactive_months},
    )
    fresh_session = exists().where(
        UserSession.user_id == User.id, UserSession.last_seen_at >= cutoff
    )
    candidates: list[uuid.UUID] = list(
        await session.scalars(select(User.id).where(User.last_active_at < cutoff, ~fresh_session))
    )
    await session.commit()
    for user_id in candidates:
        try:
            await delete_account(
                session,
                user_id,
                kernel,
                playtest_records=settings.playtest_records,
                inactive_before=cutoff,
            )
            await session.commit()
        except Exception as error:
            await session.rollback()
            logger.error(
                "job account failed",
                extra={
                    "job": INACTIVE_ACCOUNTS,
                    "error": type(error).__name__,
                    "user_id": str(user_id),
                },
            )
