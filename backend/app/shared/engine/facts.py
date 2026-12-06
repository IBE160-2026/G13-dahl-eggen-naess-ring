"""Typed facts (AD-16, AD-21). Pure.

Each fact is declared here by name and default, and provided by one registered
provider in the slice that owns the field. `merged_facts` merges them; a declared
fact with no provider takes its default. Other slices read the facts, never the field.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING

from pydantic import BaseModel

if TYPE_CHECKING:
    from app.shared.engine.kernel import Kernel


@dataclass(frozen=True, slots=True)
class FactDeclaration:
    name: str
    # What the fact holds, for readers; the provider returns a value of this type.
    type_name: str
    default: object


FACTS: Mapping[str, FactDeclaration] = MappingProxyType(
    {
        # The player's life goal, provided by `life` (FR-9).
        "life_goal": FactDeclaration("life_goal", "LifeGoal | None", None),
        # An avatar look is stored, provided by `life` (FR-10).
        "avatar_done": FactDeclaration("avatar_done", "bool", False),
        # The pengegave choice is made, provided by `life` (FR-11).
        "gift_done": FactDeclaration("gift_done", "bool", False),
        # The monthly costs started by choices, in whole kroner, provided by `life`
        # (Story 2.5; charged by Story 3.3's fixed-cost step).
        "fixed_costs": FactDeclaration("fixed_costs", "int", 0),
    }
)


def merged_facts(state: BaseModel, kernel: "Kernel") -> Mapping[str, object]:
    """Every declared fact for `state`: its provider's value, or its default."""
    values = {name: declaration.default for name, declaration in FACTS.items()}
    for provider in kernel.facts:
        values[provider.name] = provider.provide(state)
    return MappingProxyType(values)


def default_facts() -> Mapping[str, object]:
    """The facts with no state (no playthrough): every default."""
    return MappingProxyType({name: d.default for name, d in FACTS.items()})
