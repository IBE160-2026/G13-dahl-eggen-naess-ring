"""The daily job runner (AD-21 «CLI, jobs, seeds», Story 1.7).

`main.py`'s lifespan starts `job_loop` when `JOBS_ENABLED`, in the one Uvicorn worker.
It sleeps until the next `JOBS_HOUR_UTC` and calls `run_jobs_once`, which runs every
registered daily job in `order`:

- Each job holds a session-level advisory lock, `(JOB_LOCK_CLASS, hashtext(name))`, on
  its own connection from the app pool for the whole run, so only one instance runs it;
  if the lock is taken, the job is skipped. A running job uses two of the pool's
  connections: the lock's and its session's.
- The job gets a session of its own, and the runner commits it when the job returns. A
  job may commit its own transactions (the inactivity job commits per account).
- A failing job is logged with its name and error type, and the others still run.
"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.settings import Settings
from app.shared.engine.kernel import DailyJob, Kernel

logger = logging.getLogger("app.jobs")

# The first key of the jobs' two-int advisory locks: a key space of their own, apart from
# the one-int `hashtext` locks of the attempt counters.
JOB_LOCK_CLASS = 7001
_LOCK = text("SELECT pg_try_advisory_lock(:lock_class, hashtext(:name))")
_UNLOCK = text("SELECT pg_advisory_unlock(:lock_class, hashtext(:name))")


def next_run(now: datetime, hour_utc: int) -> datetime:
    """The next `hour_utc`:00 UTC strictly after `now`."""
    at = now.astimezone(UTC).replace(hour=hour_utc, minute=0, second=0, microsecond=0)
    return at if at > now else at + timedelta(days=1)


async def run_jobs_once(
    engine: AsyncEngine,
    sessionmaker: async_sessionmaker[AsyncSession],
    kernel: Kernel,
    settings: Settings,
    now: datetime,
) -> None:
    """Runs every daily job once, in `order`, as of `now`. Never raises for a failed job."""
    for job in kernel.daily_jobs:
        try:
            await _run_job(engine, sessionmaker, kernel, settings, now, job)
        except Exception as error:
            logger.error("job failed", extra={"job": job.name, "error": type(error).__name__})


async def _run_job(
    engine: AsyncEngine,
    sessionmaker: async_sessionmaker[AsyncSession],
    kernel: Kernel,
    settings: Settings,
    now: datetime,
    job: DailyJob,
) -> None:
    key = {"lock_class": JOB_LOCK_CLASS, "name": job.name}
    async with engine.connect() as lock:
        try:
            got = await lock.scalar(_LOCK, key)
            # End the implicit transaction: the lock is session-level and outlives it, and the
            # connection must not sit idle in a transaction for the whole run.
            await lock.commit()
        except BaseException:
            # The lock may have been taken before the failure: never pool this connection.
            await lock.invalidate()
            raise
        if not got:
            logger.info("job skipped", extra={"job": job.name})
            return
        try:
            async with sessionmaker() as session:
                await job.run(session, now, kernel, settings)
                await session.commit()
            logger.info("job done", extra={"job": job.name})
        finally:
            try:
                await lock.execute(_UNLOCK, key)
                await lock.commit()
            except BaseException:
                # A connection whose unlock failed may still hold the lock: never pool it.
                await lock.invalidate()
                raise


async def job_loop(
    engine: AsyncEngine,
    sessionmaker: async_sessionmaker[AsyncSession],
    kernel: Kernel,
    settings: Settings,
) -> None:
    """Sleeps until the next `JOBS_HOUR_UTC`, runs the jobs, and repeats until cancelled."""
    while True:
        now = datetime.now(UTC)
        await asyncio.sleep((next_run(now, settings.jobs_hour_utc) - now).total_seconds())
        try:
            await run_jobs_once(engine, sessionmaker, kernel, settings, datetime.now(UTC))
        except Exception as error:
            logger.error("jobs failed", extra={"error": type(error).__name__})
