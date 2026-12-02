"""The kernel builder (AD-21)."""

import dataclasses

import pytest

from app.shared.engine.kernel import KernelBuilder, KernelError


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


def test_registrations_need_a_slice() -> None:
    builder = KernelBuilder()
    with pytest.raises(KernelError):
        builder.add_sign_up_guard(10, _let_through)
    with pytest.raises(KernelError):
        builder.add_cli_command("tools", "one", _configure, _run)


def test_no_registrations_after_build() -> None:
    builder = KernelBuilder()
    builder.add_slice("playtest")
    builder.build()
    with pytest.raises(KernelError):
        builder.add_sign_up_guard(10, _let_through)
    with pytest.raises(KernelError):
        builder.add_cli_command("tools", "one", _configure, _run)
