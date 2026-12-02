"""The player view (AD-13): one function, assembled from the slices' view parts. Pure.

`view()` takes an optional state: with no playthrough it answers `status: none` and
the parts render from the versions a start would pin now. It never reads the seed
(which isn't in the state) or anything not yet revealed. `pending` is derived, not
stored: the first row of `PENDING_PRECEDENCE` whose condition holds wins.
"""

import uuid
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel

from app.shared.engine.content_model import ContentIdMissing, ContentSet
from app.shared.engine.context import ViewContext
from app.shared.engine.facts import default_facts, merged_facts
from app.shared.engine.state import GameCore, section

if TYPE_CHECKING:
    from app.shared.engine.kernel import Kernel

ViewStatus = Literal["none", "active", "completed", "ended"]
Pending = Literal["none", "setup_avatar", "setup_gift", "event", "crisis_step"]


class ViewBase(BaseModel):
    """The kernel's fields of `PlayerView`; `build_kernel()` adds one field per part."""

    status: ViewStatus
    # The current row's id; null only with no row.
    playthrough_id: uuid.UUID | None
    state_version: int
    plan_version: int
    pending: Pending
    # Shown on its own (settings, the hub marker), never inside a sentence (AD-13).
    nickname: str


# The single-winner `pending` (AD-21): the first true row wins, else `none`. Story 2.3
# adds the gift-done condition, and 2.4 puts `setup_avatar` ahead of `setup_gift`.
PENDING_PRECEDENCE: tuple[tuple[Pending, Callable[[GameCore, Mapping[str, object]], bool]], ...] = (
    ("setup_gift", lambda core, facts: core.status == "active" and facts["life_goal"] is not None),
)


def pending_for(core: GameCore | None, facts: Mapping[str, object]) -> Pending:
    if core is None:
        return "none"
    for value, holds in PENDING_PRECEDENCE:
        if holds(core, facts):
            return value
    return "none"


def view(
    state: BaseModel | None,
    content: ContentSet,
    kernel: "Kernel",
    *,
    nickname: str,
    start_versions: tuple[str, str] | None,
) -> BaseModel:
    """The `PlayerView` for `state` (or for no playthrough).

    `start_versions` is the (library, config) a start would pin now, from the shell's
    one `start_versions` function; the start parts use it while no life is active.
    """
    core = section(state, GameCore) if state is not None else None
    facts = merged_facts(state, kernel) if state is not None else default_facts()
    library = config = None
    if core is not None:
        library = content.libraries.get(core.library_version)
        config = content.configs.get(core.config_version)
        if library is None:
            raise ContentIdMissing("library", core.library_version, core.library_version)
        if config is None:
            raise ContentIdMissing("config", core.config_version, core.library_version)
    start_content = start_config = None
    if start_versions is not None and (core is None or core.status != "active"):
        start_content = content.libraries[start_versions[0]]
        start_config = content.configs[start_versions[1]]
    vctx = ViewContext(
        state=state,
        content=library,
        config=config,
        facts=facts,
        nickname=nickname,
        start_content=start_content,
        start_config=start_config,
    )
    parts = {part.name: part.build(vctx) for part in kernel.view_parts}
    return kernel.player_view_type.model_validate(
        {
            "status": core.status if core is not None else "none",
            "playthrough_id": core.playthrough_id if core is not None else None,
            "state_version": core.state_version if core is not None else 0,
            "plan_version": core.plan_version if core is not None else 0,
            "pending": pending_for(core, facts),
            "nickname": nickname,
            **parts,
        }
    )
