"""The `account` slice's registrations into the kernel (AD-21)."""

from app.features.account import jobs
from app.shared.engine.kernel import KernelBuilder


def contribute(builder: KernelBuilder) -> None:
    """The daily cleanup jobs (Story 1.7). Every registration is listed in
    `backend/tests/kernel_order.txt`."""
    builder.add_daily_job(jobs.EXPIRED_SESSIONS, 10, jobs.delete_expired_sessions)
    builder.add_daily_job(jobs.EXPIRED_RESET_LINKS, 20, jobs.delete_expired_reset_links)
    builder.add_daily_job(jobs.OLD_ATTEMPTS, 30, jobs.delete_old_attempts)
    builder.add_daily_job(jobs.INACTIVE_ACCOUNTS, 40, jobs.delete_inactive_accounts)
