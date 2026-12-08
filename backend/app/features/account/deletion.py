"""`delete_account`: the one way a user is deleted (FR-44, NFR-3, AD-15).

The player's `DELETE /api/account` and the daily inactivity job both call it. It
deletes the `users` row; sessions, reset links and every later user-keyed table go by
cascade. `auth_attempts` has no link to `users` and is not touched. Then it runs the
kernel's on-account-deleted hooks in the same transaction, so a failing hook rolls the
deletion back.

Nothing here logs the email (NFR-3).
"""

import uuid
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.engine.kernel import DeletedUser, Kernel
from app.shared.persistence.models import User, UserSession


async def delete_account(
    session: AsyncSession,
    user_id: uuid.UUID,
    kernel: Kernel,
    *,
    playtest_records: bool,
    inactive_before: datetime | None = None,
) -> DeletedUser | None:
    """Deletes the user and runs the on-account-deleted hooks; `None` if nothing was deleted.

    `playtest_records` is the PLAYTEST_RECORDS switch, passed on to the hooks in
    `DeletedUser` (Story 10.1): the kernel is built without settings.

    AD-4's lock order: `users … FOR UPDATE`, then the user's `sessions … FOR UPDATE`
    (Story 2.2 adds the playthrough after them). `None`, with nothing deleted and no hook
    run, when the user is gone, or when `inactive_before` is given (the inactivity job)
    and the user was active since: `last_active_at`, or a session's `last_seen_at`, at or
    after it, read after the lock. The caller's transaction commits it.

    A hook that raises, an `AppError` included, is re-raised as a `RuntimeError`, so the
    request session rolls back instead of committing a refusal (AD-4).
    """
    user = (
        await session.execute(
            select(User.email, User.last_active_at, User.is_test)
            .where(User.id == user_id)
            .with_for_update()
        )
    ).one_or_none()
    if user is None:
        return None
    seen = list(
        await session.scalars(
            select(UserSession.last_seen_at).where(UserSession.user_id == user_id).with_for_update()
        )
    )
    if inactive_before is not None and (
        user.last_active_at >= inactive_before or any(at >= inactive_before for at in seen)
    ):
        return None

    deleted_id = await session.scalar(
        delete(User)
        .where(User.id == user_id)
        .returning(User.id)
        .execution_options(synchronize_session=False)
    )
    if deleted_id is None:
        return None
    # `is_test` is Story 1.8's `users.is_test`, set by `playtest mark-test`; the switch
    # comes from settings. Both are only passed on.
    deleted = DeletedUser(
        user_id=deleted_id,
        normalized_email=user.email,
        is_test=user.is_test,
        playtest_records=playtest_records,
    )
    for entry in kernel.on_account_deleted:
        try:
            await entry.hook(session, deleted)
        except Exception as error:
            raise RuntimeError(
                f"on_account_deleted hook {entry.owner}#{entry.order} failed:"
                f" {type(error).__name__}"
            ) from error
    return deleted
