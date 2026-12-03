"""The kernel's registration tables (AD-21). Pure: no I/O, no settings.

Slices register through `contribute(builder)` in their `contrib.py`, called by
`registry.build_kernel()`; nothing registers at module level. The extension
points (month-step slots, actions, view parts, hooks, ...) are added to the
builder and the `Kernel` by the stories that first need them.

Each registration records its owner: the slice the registry added last, whose
`contribute` is running. Shell hooks are typed with `Any` for the session and the
settings, so the kernel imports no sqlalchemy or settings.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID


class KernelError(Exception):
    """A registration the kernel refuses (duplicate, unknown point, ...)."""


@dataclass(frozen=True, slots=True)
class DeletedUser:
    """What an on-account-deleted hook learns about the user just deleted (AD-15).

    `is_test` and `removed` are AD-15's contract fields: Story 1.7 only passes them on,
    and Story 10.1's playtest hook reads them.
    """

    user_id: UUID
    normalized_email: str
    is_test: bool
    removed: bool


# `hook(session, deleted)`, in `delete_account`'s transaction, after the user row is gone.
OnAccountDeleted = Callable[[Any, DeletedUser], Awaitable[None]]
# `run(session, now, kernel, settings)`: one daily job (AD-21 «CLI, jobs, seeds»).
DailyJobRun = Callable[[Any, datetime, "Kernel", Any], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class OnAccountDeletedEntry:
    """A shell hook `delete_account` runs after it deletes the user row (AD-15, Story 1.7)."""

    order: int
    owner: str
    hook: OnAccountDeleted


@dataclass(frozen=True, slots=True)
class DailyJob:
    """A job the daily runner runs once a day, in `order` (AD-21, Story 1.7)."""

    name: str
    order: int
    owner: str
    run: DailyJobRun


@dataclass(frozen=True, slots=True)
class Kernel:
    """Every registration, frozen. Built once per process by `registry.build_kernel()`."""

    slices: tuple[str, ...]
    # Sorted by `order`; `delete_account` runs them in this order.
    on_account_deleted: tuple[OnAccountDeletedEntry, ...] = ()
    # Sorted by `order`; the daily runner runs them in this order.
    daily_jobs: tuple[DailyJob, ...] = ()


class KernelBuilder:
    def __init__(self) -> None:
        self._slices: list[str] = []
        self._on_account_deleted: list[OnAccountDeletedEntry] = []
        self._daily_jobs: list[DailyJob] = []
        self._built = False

    def add_slice(self, name: str) -> None:
        """Record that a slice is wired in. Called by the registry before `contribute`."""
        self._check_open()
        if name in self._slices:
            raise KernelError(f"slice {name!r} registered twice")
        self._slices.append(name)

    def add_on_account_deleted(self, order: int, hook: OnAccountDeleted) -> None:
        """Register an on-account-deleted hook (AD-15). A duplicate `order` is refused at
        `build()`."""
        self._check_open()
        self._on_account_deleted.append(
            OnAccountDeletedEntry(order=order, owner=self._owner(), hook=hook)
        )

    def add_daily_job(self, name: str, order: int, run: DailyJobRun) -> None:
        """Register a daily job. A duplicate `name` or `order` is refused at `build()`."""
        self._check_open()
        self._daily_jobs.append(DailyJob(name=name, order=order, owner=self._owner(), run=run))

    def build(self) -> Kernel:
        self._check_open()
        hook_orders = [entry.order for entry in self._on_account_deleted]
        if len(set(hook_orders)) != len(hook_orders):
            raise KernelError(f"on_account_deleted orders repeat: {sorted(hook_orders)}")
        job_names = [job.name for job in self._daily_jobs]
        if len(set(job_names)) != len(job_names):
            raise KernelError(f"daily job names repeat: {sorted(job_names)}")
        job_orders = [job.order for job in self._daily_jobs]
        if len(set(job_orders)) != len(job_orders):
            raise KernelError(f"daily job orders repeat: {sorted(job_orders)}")
        self._built = True
        return Kernel(
            slices=tuple(self._slices),
            on_account_deleted=tuple(sorted(self._on_account_deleted, key=lambda e: e.order)),
            daily_jobs=tuple(sorted(self._daily_jobs, key=lambda job: job.order)),
        )

    def _owner(self) -> str:
        if not self._slices:
            raise KernelError("register from a slice's contribute, after add_slice")
        return self._slices[-1]

    def _check_open(self) -> None:
        if self._built:
            raise KernelError("the kernel is already built")
