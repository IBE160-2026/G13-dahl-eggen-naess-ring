"""The kernel's registration tables (AD-21). Pure: no I/O, no settings.

Slices register through `contribute(builder)` in their `contrib.py`, called by
`registry.build_kernel()`; nothing registers at module level. The extension
points (month-step slots, actions, view parts, hooks, ...) are added to the
builder and the `Kernel` by the stories that first need them.

Each registration records its owner: the slice the registry added last, whose
`contribute` is running. Shell hooks are typed with `Any` for the session and the
CLI's parser, args and settings, so the kernel imports no sqlalchemy, argparse
types or settings.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

# `guard(session, normalized_email)` -> an `AppError` refusal, or None to let it through.
SignUpGuard = Callable[[Any, str], Awaitable[Exception | None]]
# `configure(parser)` adds the command's arguments to its argparse subparser.
CliConfigure = Callable[[Any], None]
# `run(args, settings)` -> the process exit code.
CliRun = Callable[[Any, Any], int]


class KernelError(Exception):
    """A registration the kernel refuses (duplicate, unknown point, ...)."""


@dataclass(frozen=True, slots=True)
class SignUpGuardEntry:
    """A shell hook sign-up runs before the email-in-use check (AD-15, Story 1.8)."""

    order: int
    owner: str
    guard: SignUpGuard


@dataclass(frozen=True, slots=True)
class CliCommand:
    """A `python -m app.cli <name> ...` command a slice brings (AD-21 «CLI, jobs, seeds»)."""

    name: str
    help: str
    owner: str
    configure: CliConfigure
    run: CliRun


@dataclass(frozen=True, slots=True)
class Kernel:
    """Every registration, frozen. Built once per process by `registry.build_kernel()`."""

    slices: tuple[str, ...]
    # Sorted by `order`; sign-up runs them in this order while PLAYTEST_RECORDS is on.
    sign_up_guards: tuple[SignUpGuardEntry, ...] = ()
    cli_commands: tuple[CliCommand, ...] = ()


class KernelBuilder:
    def __init__(self) -> None:
        self._slices: list[str] = []
        self._sign_up_guards: list[SignUpGuardEntry] = []
        self._cli_commands: list[CliCommand] = []
        self._built = False

    def add_slice(self, name: str) -> None:
        """Record that a slice is wired in. Called by the registry before `contribute`."""
        self._check_open()
        if name in self._slices:
            raise KernelError(f"slice {name!r} registered twice")
        self._slices.append(name)

    def add_sign_up_guard(self, order: int, guard: SignUpGuard) -> None:
        """Register a sign-up guard (AD-15). A duplicate `order` is refused at `build()`."""
        self._check_open()
        self._sign_up_guards.append(SignUpGuardEntry(order=order, owner=self._owner(), guard=guard))

    def add_cli_command(self, name: str, help: str, configure: CliConfigure, run: CliRun) -> None:
        """Register a CLI command. A duplicate `name` is refused at `build()`."""
        self._check_open()
        self._cli_commands.append(
            CliCommand(name=name, help=help, owner=self._owner(), configure=configure, run=run)
        )

    def build(self) -> Kernel:
        self._check_open()
        orders = [entry.order for entry in self._sign_up_guards]
        if len(set(orders)) != len(orders):
            raise KernelError(f"sign_up_guard orders repeat: {sorted(orders)}")
        names = [command.name for command in self._cli_commands]
        if len(set(names)) != len(names):
            raise KernelError(f"cli command names repeat: {sorted(names)}")
        self._built = True
        return Kernel(
            slices=tuple(self._slices),
            sign_up_guards=tuple(sorted(self._sign_up_guards, key=lambda entry: entry.order)),
            cli_commands=tuple(self._cli_commands),
        )

    def _owner(self) -> str:
        if not self._slices:
            raise KernelError("register from a slice's contribute, after add_slice")
        return self._slices[-1]

    def _check_open(self) -> None:
        if self._built:
            raise KernelError("the kernel is already built")
