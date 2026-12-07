"""Typed facts (AD-16, AD-21). Pure.

Each fact is declared here by name and default, and provided by one registered
provider in the slice that owns the field. `merged_facts` merges them; a declared
fact with no provider takes its default. Other slices read the facts, never the field.

Content sees a fact only as a derived flag of the same name (AD-16), and its own flags
as the fact `content_flags`. `playthrough_flags` is the one function that turns the facts
into the set of flags that are true, for the room (Story 8.1) and the selection step.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING

from pydantic import BaseModel

from app.shared.engine.content_model import LibraryVersion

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
        # The content flags options set and clear, provided by `life` (Story 2.5, 8.1).
        "content_flags": FactDeclaration("content_flags", "frozenset[str]", frozenset()),
        # The belongings and licences (FR-28 to FR-30), seen by content as derived flags.
        # No provider until Stories 8.2-8.5, so each takes its default (Story 8.1).
        "owns_moped": FactDeclaration("owns_moped", "bool", False),
        "has_moped_licence": FactDeclaration("has_moped_licence", "bool", False),
        "has_car_licence": FactDeclaration("has_car_licence", "bool", False),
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


def playthrough_flags(facts: Mapping[str, object], library: LibraryVersion) -> frozenset[str]:
    """The flags that are true: each derived flag in `lists.yaml` whose fact of the same
    name is true, and the content flags (AD-16). A derived flag with no declared fact
    (its slice isn't built yet) is false."""
    derived = {name for name in library.lists.derived_flags if facts.get(name) is True}
    content = facts.get("content_flags", frozenset())
    assert isinstance(content, frozenset), "content_flags is a frozenset[str]"
    return frozenset(derived) | content
