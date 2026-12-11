"""The state document (AD-5, AD-21): the kernel's section and the section helpers. Pure.

The document has the kernel's section `core` and one section per slice, each a model
the slice defines in its own `engine/` with a default for every field;
`build_kernel()` composes them into `GameState`. A handler reads and writes its own
section only through `section()` and `with_section()`. The state models are lax, so
a document read back from JSONB validates (AD-4, AD-5).

`STATE_SCHEMA` versions the composed shape. An older document is upgraded in memory
by one function per step in `UPGRADES`; a read never writes it back, and the next
applied action stores the upgraded document.

- 1 → 2 (Story 2.5): the kernel section `selection` (empty), and each result entry's
  `saved` and `spent` become the generic entry's `lines`, under the entry's choice.
- 2 → 3 (Story 8.6): each result entry's `flags_before` (the flags before the choice, for
  the room's before/after comparison) is `null`, «not recorded».
"""

import uuid
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
    from app.shared.engine.kernel import Kernel

STATE_SCHEMA = 3

# The section name of the kernel's own section.
CORE = "core"

# The months of a life (FR-49): January the year the player turns 15 to December the year
# they turn 19, the ages an event may name (15y0m-19y11m). After month 60 the life is
# `completed`.
LAST_MONTH = 60
# The age in months of game month 1 (January the year the player turns 15).
FIRST_MONTH_AGE = 15 * 12


def age_in_months(month: int) -> int:
    """The player's age in months during game month `month`."""
    return FIRST_MONTH_AGE + month - 1


PlaythroughStatus = Literal["active", "completed", "ended"]


class GameCore(BaseModel):
    """The kernel's section: identity, versions and the turn counters (AD-4, AD-13)."""

    model_config = ConfigDict(frozen=True)

    playthrough_id: uuid.UUID
    status: PlaythroughStatus
    current_month: int
    state_version: int
    config_version: str
    library_version: str
    state_schema: int
    # Raised only by month-plan changes, reset at month open (#123); 0 until Story 3.x.
    plan_version: int = 0


def _result_lines(entry: dict[str, Any]) -> list[dict[str, Any]]:
    """A schema-1 entry's money as the generic entry's lines (the pengegave's only)."""
    cause = f"choice:{entry['choice']}"
    lines = []
    if entry.get("saved"):
        lines.append({"kind": "saved", "amount": entry["saved"], "cause": cause, "effect": None})
    if entry.get("spent"):
        lines.append({"kind": "spent", "amount": -entry["spent"], "cause": cause, "effect": None})
    return lines


def _upgrade_1_to_2(document: dict[str, Any]) -> dict[str, Any]:
    """Story 2.5: the empty `selection` section, and the generic result entries."""
    upgraded = dict(document)
    upgraded.setdefault("selection", {"month": 0, "event": None})
    results = document.get("results")
    if isinstance(results, dict):
        entries = []
        for entry in results.get("entries", []):
            kept = {key: value for key, value in entry.items() if key not in ("saved", "spent")}
            entries.append({**kept, "lines": entry.get("lines", _result_lines(entry))})
        upgraded["results"] = {**results, "entries": entries}
    upgraded[CORE] = {**document[CORE], "state_schema": 2}
    return upgraded


def _upgrade_2_to_3(document: dict[str, Any]) -> dict[str, Any]:
    """Story 8.6: each result entry's `flags_before` is `null`: the flags before an older
    choice weren't recorded, so the room treats it as before (an effect naming a layer's
    flag counts as a change)."""
    upgraded = dict(document)
    results = document.get("results")
    if isinstance(results, dict):
        entries = [{**entry, "flags_before": None} for entry in results.get("entries", [])]
        upgraded["results"] = {**results, "entries": entries}
    upgraded[CORE] = {**document[CORE], "state_schema": 3}
    return upgraded


# The upgrade from schema n to n + 1 is UPGRADES[n - 1].
UPGRADES: tuple[Callable[[dict[str, Any]], dict[str, Any]], ...] = (
    _upgrade_1_to_2,
    _upgrade_2_to_3,
)


def _section_name(state: BaseModel, model: type[BaseModel]) -> str:
    for name, field in type(state).model_fields.items():
        if field.annotation is model:
            return name
    raise LookupError(f"the state has no section {model.__name__}")


def section[M: BaseModel](state: BaseModel, model: type[M]) -> M:
    """The section of type `model` in `state`."""
    value = getattr(state, _section_name(state, model))
    assert isinstance(value, model)
    return value


def with_section[S: BaseModel](state: S, value: BaseModel) -> S:
    """A copy of `state` with the section of `value`'s type replaced by `value`."""
    return state.model_copy(update={_section_name(state, type(value)): value})


def new_state(
    kernel: "Kernel",
    *,
    playthrough_id: uuid.UUID,
    config_version: str,
    library_version: str,
) -> BaseModel:
    """A playthrough before its start action: month 1, active, every slice at its defaults.

    `state_version` is 0; the pipeline raises it after `apply`.
    """
    core = GameCore(
        playthrough_id=playthrough_id,
        status="active",
        current_month=1,
        state_version=0,
        config_version=config_version,
        library_version=library_version,
        state_schema=STATE_SCHEMA,
    )
    return kernel.state_type.model_validate({CORE: core})


def upgrade(document: dict[str, Any]) -> dict[str, Any]:
    """The document brought up to `STATE_SCHEMA` in memory, one step at a time."""
    schema = int(document[CORE]["state_schema"])
    if schema > STATE_SCHEMA:
        raise ValueError(f"state schema {schema} is newer than this build's {STATE_SCHEMA}")
    for step in UPGRADES[schema - 1 :]:
        document = step(document)
    return document


def load_state(kernel: "Kernel", document: dict[str, Any]) -> BaseModel:
    """A stored document as the composed state model, upgraded first."""
    return kernel.state_type.model_validate(upgrade(document))
