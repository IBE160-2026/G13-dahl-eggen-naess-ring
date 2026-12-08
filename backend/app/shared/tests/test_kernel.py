"""The kernel builder (AD-21)."""

import dataclasses
import uuid
from datetime import datetime

import pytest

from app.shared.engine.kernel import DeletedUser, Kernel, KernelBuilder, KernelError, SeedScenario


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
    deleted = DeletedUser(uuid.uuid4(), "a@eksempel.no", is_test=False, playtest_records=False)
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


async def _let_through(session: object, normalized_email: str) -> Exception | None:
    return None


async def _refuse(session: object, normalized_email: str) -> Exception | None:
    return Exception("refused")


def _configure(parser: object) -> None:
    pass


def _run(args: object, settings: object) -> int:
    return 0


def test_sign_up_guards_are_sorted_by_order_and_record_their_owner() -> None:
    builder = KernelBuilder()
    builder.add_slice("account")
    builder.add_sign_up_guard(20, _refuse)
    builder.add_slice("playtest")
    builder.add_sign_up_guard(10, _let_through)
    kernel = builder.build()
    assert [(e.order, e.owner, e.guard) for e in kernel.sign_up_guards] == [
        (10, "playtest", _let_through),
        (20, "account", _refuse),
    ]


def test_builder_refuses_a_repeated_sign_up_guard_order() -> None:
    builder = KernelBuilder()
    builder.add_slice("account")
    builder.add_sign_up_guard(10, _refuse)
    builder.add_slice("playtest")
    builder.add_sign_up_guard(10, _let_through)
    with pytest.raises(KernelError):
        builder.build()


def test_cli_commands_record_their_owner() -> None:
    builder = KernelBuilder()
    builder.add_slice("playtest")
    builder.add_cli_command("playtest", "tester list", _configure, _run)
    (command,) = builder.build().cli_commands
    assert (command.name, command.help, command.owner) == ("playtest", "tester list", "playtest")
    assert command.configure is _configure and command.run is _run


def test_builder_refuses_a_repeated_cli_command_name() -> None:
    builder = KernelBuilder()
    builder.add_slice("account")
    builder.add_cli_command("tools", "one", _configure, _run)
    builder.add_slice("playtest")
    builder.add_cli_command("tools", "two", _configure, _run)
    with pytest.raises(KernelError):
        builder.build()


def test_sign_up_guards_and_cli_commands_need_a_slice() -> None:
    builder = KernelBuilder()
    with pytest.raises(KernelError):
        builder.add_sign_up_guard(10, _let_through)
    with pytest.raises(KernelError):
        builder.add_cli_command("tools", "one", _configure, _run)


def test_no_sign_up_guard_or_cli_command_after_build() -> None:
    builder = KernelBuilder()
    builder.add_slice("playtest")
    builder.build()
    with pytest.raises(KernelError):
        builder.add_sign_up_guard(10, _let_through)
    with pytest.raises(KernelError):
        builder.add_cli_command("tools", "one", _configure, _run)


# --- on-action hooks and extra locks (Story 10.1) ---------------------------------------------


async def _on_action_a(*args: object) -> None:
    return None


async def _on_action_b(*args: object) -> None:
    return None


async def _lock_a(session: object, user_id: uuid.UUID) -> None:
    return None


async def _lock_b(session: object, user_id: uuid.UUID) -> None:
    return None


def test_on_action_hooks_and_locks_are_sorted_by_order_and_record_their_owner() -> None:
    builder = KernelBuilder()
    builder.add_slice("account")
    builder.add_on_action(20, _on_action_a)
    builder.add_lock(20, _lock_a)
    builder.add_slice("playtest")
    builder.add_on_action(10, _on_action_b)
    builder.add_lock(10, _lock_b)
    kernel = builder.build()
    assert [(e.order, e.owner, e.hook) for e in kernel.on_action] == [
        (10, "playtest", _on_action_b),
        (20, "account", _on_action_a),
    ]
    assert [(e.order, e.owner, e.lock) for e in kernel.extra_locks] == [
        (10, "playtest", _lock_b),
        (20, "account", _lock_a),
    ]
    assert "on_action order=10 owner=playtest" in "\n".join(kernel.order_lines())
    assert "extra_lock order=20 owner=account" in "\n".join(kernel.order_lines())


def test_builder_refuses_a_repeated_on_action_or_lock_order() -> None:
    for register in (KernelBuilder.add_on_action, KernelBuilder.add_lock):
        builder = KernelBuilder()
        builder.add_slice("account")
        register(builder, 10, _lock_a)
        builder.add_slice("playtest")
        register(builder, 10, _lock_b)
        with pytest.raises(KernelError):
            builder.build()


def test_on_action_hooks_and_locks_need_a_slice_and_an_open_builder() -> None:
    builder = KernelBuilder()
    with pytest.raises(KernelError):
        builder.add_on_action(10, _on_action_a)
    with pytest.raises(KernelError):
        builder.add_lock(10, _lock_a)
    builder.add_slice("playtest")
    builder.build()
    with pytest.raises(KernelError):
        builder.add_on_action(10, _on_action_a)
    with pytest.raises(KernelError):
        builder.add_lock(10, _lock_a)


# --- seed scenarios (Story 2.9) -------------------------------------------------------------

START = {"type": "start", "life_goal": "save_big", "library_version": "test-v1"}


def _stop(view: object) -> None:
    return None


def test_seed_scenarios_keep_their_order_and_record_their_owner() -> None:
    builder = KernelBuilder()
    builder.add_slice("life")
    builder.add_seed_scenario(SeedScenario(name="b", seed=1, actions=(START,)))
    builder.add_seed_scenario(SeedScenario(name="a", seed=2, rule=_stop))
    builder.add_seed_scenario(SeedScenario(name="c", seed=3))
    kernel = builder.build()
    assert [(s.name, s.owner) for s in kernel.seed_scenarios] == [
        ("b", "life"),
        ("a", "life"),
        ("c", "life"),
    ]
    assert [(s.is_ci, s.starts_a_life) for s in kernel.seed_scenarios] == [
        (True, True),
        (False, True),
        (True, False),
    ]
    assert kernel.order_lines()[-3:] == [
        "seed_scenario b owner=life",
        "seed_scenario a owner=life",
        "seed_scenario c owner=life",
    ]


def test_builder_refuses_a_repeated_seed_scenario_name() -> None:
    builder = KernelBuilder()
    builder.add_slice("life")
    builder.add_seed_scenario(SeedScenario(name="ci-x", seed=1))
    builder.add_seed_scenario(SeedScenario(name="ci-x", seed=2))
    with pytest.raises(KernelError, match="seed scenario names repeat"):
        builder.build()


def test_a_seed_scenario_has_actions_or_a_rule_never_both_and_needs_a_slice() -> None:
    builder = KernelBuilder()
    with pytest.raises(KernelError):
        builder.add_seed_scenario(SeedScenario(name="x", seed=1))
    builder.add_slice("life")
    with pytest.raises(KernelError, match="both"):
        builder.add_seed_scenario(SeedScenario(name="x", seed=1, actions=(START,), rule=_stop))
