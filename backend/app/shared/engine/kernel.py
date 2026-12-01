"""The kernel's registration tables (AD-21). Pure: no I/O, no settings.

Slices register through `contribute(builder)` in their `contrib.py`, called by
`registry.build_kernel()`; nothing registers at module level. The extension
points (month-step slots, actions, view parts, hooks, ...) are added to the
builder and the `Kernel` by the stories that first need them.
"""

from dataclasses import dataclass


class KernelError(Exception):
    """A registration the kernel refuses (duplicate, unknown point, ...)."""


@dataclass(frozen=True, slots=True)
class Kernel:
    """Every registration, frozen. Built once per process by `registry.build_kernel()`."""

    slices: tuple[str, ...]


class KernelBuilder:
    def __init__(self) -> None:
        self._slices: list[str] = []
        self._built = False

    def add_slice(self, name: str) -> None:
        """Record that a slice is wired in. Called by the registry before `contribute`."""
        self._check_open()
        if name in self._slices:
            raise KernelError(f"slice {name!r} registered twice")
        self._slices.append(name)

    def build(self) -> Kernel:
        self._check_open()
        self._built = True
        return Kernel(slices=tuple(self._slices))

    def _check_open(self) -> None:
        if self._built:
            raise KernelError("the kernel is already built")
