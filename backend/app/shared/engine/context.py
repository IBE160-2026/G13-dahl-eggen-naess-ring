"""What every engine-side callable gets (AD-21). Pure.

`KernelContext` is built by `apply()` once per step: the pinned library and config,
the merged facts of the current state, `ctx.draws`, the draw functions bound to
the playthrough's seed (AD-6), and `ctx.effects`, the kernel's effect handlers with
each section's owner, which `shared/engine/effects.py` runs an option's effects
through (AD-21). `ViewContext` is what a view part's `build` gets (AD-13), with
`pending` computed once by `view()`, the effect handlers, so a part can ask whether
an option is possible, the built rows of the view-row slots (Story 4.1), the
after-the-plan copy of the state (Story 6.2), the account's seen disclosures (Story
9.3), rule 8's check before continuing on that copy (Story 7.5), and next month's
known costs (Story 9.4). Story 7.7 adds `crisis_options` to both: the kernel's crisis-option
providers in order (`kernel.crisis_option_providers`), which `credit`'s crisis step and its
view run to list the options other slices own.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from typing import TYPE_CHECKING

from pydantic import BaseModel

from app.shared.engine.content_model import ConfigVersion, LibraryVersion
from app.shared.engine.crisis_options import CrisisOptions
from app.shared.engine.draws import Draws
from app.shared.engine.triggers import CrisisCheck
from app.shared.engine.upcoming import Upcoming

if TYPE_CHECKING:
    from app.shared.engine.kernel import EffectHandler


@dataclass(frozen=True, slots=True)
class EffectTable:
    """The kernel's effect handlers by kind, and each state section's owner (AD-21)."""

    handlers: Mapping[str, "EffectHandler"]
    section_owners: Mapping[str, str]


NO_EFFECTS = EffectTable(handlers=MappingProxyType({}), section_owners=MappingProxyType({}))


@dataclass(frozen=True, slots=True)
class KernelContext:
    content: LibraryVersion
    config: ConfigVersion
    facts: Mapping[str, object]
    draws: Draws
    effects: EffectTable = NO_EFFECTS
    # The owners of the effects `apply_effects` ran in this step (each already checked
    # against its own owner there); `apply()` lets only these slices' sections change
    # beside the action's own. A per-step record, never read by a handler.
    effect_owners_run: set[str] = field(default_factory=set)
    # The crisis-option providers in order (Story 7.7), filled by `pipeline._context`.
    crisis_options: tuple[CrisisOptions, ...] = ()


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
    # The derived `pending` of the state (`none` with no playthrough).
    pending: str
    effects: EffectTable = NO_EFFECTS
    # Each view-row slot's built rows, in order (AD-21, Story 4.1): `view()` builds them
    # before the parts and passes them on here; empty with no playthrough.
    rows: Mapping[str, list[BaseModel]] = field(default_factory=lambda: MappingProxyType({}))
    # The row's `last_played_at` (Story 4.3, AD-21); None with no row.
    last_action_at: datetime | None = None
    # The state after the open month's plan (Story 6.2, AD-4): `pipeline.apply_plan` run
    # by `view()` on a copy, the planned activities applied and rule 12's step with them;
    # never stored. None with no active life past the setup; readers then use `state`.
    after_plan: BaseModel | None = None
    # The «Forenklet» disclosures the account has seen (FR-40, FR-43, Story 9.3): the
    # kernel's `seen_disclosures` rows, read by the shell once per request. Kept per
    # account, never in the state, so a new life keeps them.
    seen_disclosure_ids: frozenset[str] = frozenset()
    # Rule 8's check before continuing (Story 7.5, FR-49): `triggers.crisis_check` run once
    # by `view()` on `after_plan` with its own facts. None when `after_plan` is None.
    crisis_check: CrisisCheck | None = None
    # Next month's known costs (FR-57, Story 9.4): `pipeline.upcoming_costs`, the kernel's
    # upcoming-cost providers run once by `view()`, in order, with an `UpcomingWage` when next
    # month pays a wage. Empty with no playthrough, a
    # life that isn't active, or in month 60 (FR-49).
    upcoming_costs: tuple[Upcoming, ...] = ()
    # The crisis-option providers in order (Story 7.7), filled by `view()`.
    crisis_options: tuple[CrisisOptions, ...] = ()
