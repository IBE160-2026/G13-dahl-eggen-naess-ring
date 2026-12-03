"""The state document (AD-5, AD-21): the kernel's section and the section helpers. Pure.

The document has the kernel's section `core` and one section per slice, each a model
the slice defines in its own `engine/` with a default for every field;
`build_kernel()` composes them into `GameState`. A handler reads and writes its own
section only through `section()` and `with_section()`. The state models are lax, so
a document read back from JSONB validates (AD-4, AD-5).

`STATE_SCHEMA` versions the composed shape. An older document is upgraded in memory
by one function per step in `UPGRADES` (none yet); a read never writes it back.
"""

import uuid
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
    from app.shared.engine.kernel import Kernel

STATE_SCHEMA = 1

# The section name of the kernel's own section.
CORE = "core"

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


# The upgrade from schema n to n + 1 is UPGRADES[n - 1]. None yet: schema 1 is the first.
UPGRADES: tuple[Callable[[dict[str, Any]], dict[str, Any]], ...] = ()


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
