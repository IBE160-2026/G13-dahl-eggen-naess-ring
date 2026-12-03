"""What every engine-side callable gets (AD-21). Pure.

`KernelContext` is built by `apply()` once per step: the pinned library and config,
and the merged facts of the current state. `ctx.draws` comes with Story 2.3.
`ViewContext` is what a view part's `build` gets (AD-13).
"""

from collections.abc import Mapping
from dataclasses import dataclass

from pydantic import BaseModel

from app.shared.engine.content_model import ConfigVersion, LibraryVersion


@dataclass(frozen=True, slots=True)
class KernelContext:
    content: LibraryVersion
    config: ConfigVersion
    facts: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class ViewContext:
    """A view part's input. With no playthrough, `state`, `content` and `config` are None.

    `start_content` and `start_config` are the versions a start would pin now (AD-13),
    set while there is no active life, else None.
    """

    state: BaseModel | None
    content: LibraryVersion | None
    config: ConfigVersion | None
    facts: Mapping[str, object]
    nickname: str
    start_content: LibraryVersion | None
    start_config: ConfigVersion | None
