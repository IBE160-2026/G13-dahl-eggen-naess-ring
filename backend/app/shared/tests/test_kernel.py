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
