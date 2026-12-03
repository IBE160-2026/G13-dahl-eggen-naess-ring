"""The kernel's ordered registrations match the golden file (AD-21).

A new or moved registration changes the run order of a hook point, so it must be
seen in review: update `kernel_order.txt` in the same PR.
"""

import dataclasses
from pathlib import Path

from app.registry import build_kernel

GOLDEN = Path(__file__).with_name("kernel_order.txt")


def _golden() -> list[str]:
    lines = GOLDEN.read_text(encoding="utf-8").splitlines()
    return [line for line in lines if line.strip() and not line.startswith("#")]


def _built() -> list[str]:
    """Every entry with an `order` and an `owner`, from every tuple field of the kernel,
    as `<field> <order> <owner>` in run order, so a new ordered point is covered too."""
    kernel = build_kernel()
    lines = []
    for field in dataclasses.fields(kernel):
        value = getattr(kernel, field.name)
        if not isinstance(value, tuple):
            continue
        for entry in value:
            if hasattr(entry, "order") and hasattr(entry, "owner"):
                lines.append(f"{field.name} {entry.order} {entry.owner}")
    return lines


def test_ordered_registrations_match_the_golden_file() -> None:
    assert _built() == _golden()
