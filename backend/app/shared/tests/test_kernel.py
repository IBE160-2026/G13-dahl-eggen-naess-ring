"""The kernel builder (AD-21)."""

import dataclasses
import uuid
from datetime import datetime

import pytest

from app.shared.engine.kernel import DeletedUser, Kernel, KernelBuilder, KernelError


def test_builder_returns_a_frozen_kernel() -> None:
    builder = KernelBuilder()
    builder.add_slice("account")
    kernel = builder.build()
    assert kernel.slices == ("account",)
    with pytest.raises(dataclasses.FrozenInstanceError):
        kernel.slices = ()  # type: ignore[misc]


def test_builder_refuses_a_slice_twice() -> None:
    builder = KernelBuilder()
    builder.add_slice("account")
    with pytest.raises(KernelError):
        builder.add_slice("account")


def test_builder_refuses_registrations_after_build() -> None:
    builder = KernelBuilder()
    builder.build()
    with pytest.raises(KernelError):
        builder.add_slice("life")


async def _hook_a(session: object, deleted: DeletedUser) -> None:
    return None


async def _hook_b(session: object, deleted: DeletedUser) -> None:
    return None


async def _job_a(session: object, now: datetime, kernel: Kernel, settings: object) -> None:
    return None


async def _job_b(session: object, now: datetime, kernel: Kernel, settings: object) -> None:
    return None


def test_deleted_user_is_frozen() -> None:
    deleted = DeletedUser(uuid.uuid4(), "a@eksempel.no", is_test=False, removed=False)
    with pytest.raises(dataclasses.FrozenInstanceError):
        deleted.is_test = True  # type: ignore[misc]


def test_on_account_deleted_hooks_are_sorted_by_order_and_record_their_owner() -> None:
    builder = KernelBuilder()
    builder.add_slice("account")
    builder.add_on_account_deleted(20, _hook_a)
    builder.add_slice("playtest")
    builder.add_on_account_deleted(10, _hook_b)
    kernel = builder.build()
    assert [(e.order, e.owner, e.hook) for e in kernel.on_account_deleted] == [
        (10, "playtest", _hook_b),
        (20, "account", _hook_a),
    ]


def test_builder_refuses_a_repeated_on_account_deleted_order() -> None:
    builder = KernelBuilder()
    builder.add_slice("account")
    builder.add_on_account_deleted(10, _hook_a)
    builder.add_slice("playtest")
    builder.add_on_account_deleted(10, _hook_b)
    with pytest.raises(KernelError):
        builder.build()


def test_daily_jobs_are_sorted_by_order_and_record_their_owner() -> None:
    builder = KernelBuilder()
    builder.add_slice("account")
    builder.add_daily_job("account.b", 20, _job_b)
    builder.add_daily_job("account.a", 10, _job_a)
    kernel = builder.build()
    assert [(j.name, j.order, j.owner, j.run) for j in kernel.daily_jobs] == [
        ("account.a", 10, "account", _job_a),
        ("account.b", 20, "account", _job_b),
    ]


@pytest.mark.parametrize(
    ("first", "second"),
    [(("account.a", 10), ("account.a", 20)), (("account.a", 10), ("account.b", 10))],
)
def test_builder_refuses_a_repeated_daily_job_name_or_order(
    first: tuple[str, int], second: tuple[str, int]
) -> None:
    builder = KernelBuilder()
    builder.add_slice("account")
    builder.add_daily_job(*first, _job_a)
    builder.add_daily_job(*second, _job_b)
    with pytest.raises(KernelError):
        builder.build()


def test_a_registration_needs_a_slice() -> None:
    builder = KernelBuilder()
    with pytest.raises(KernelError):
        builder.add_on_account_deleted(10, _hook_a)
    with pytest.raises(KernelError):
        builder.add_daily_job("x", 10, _job_a)
