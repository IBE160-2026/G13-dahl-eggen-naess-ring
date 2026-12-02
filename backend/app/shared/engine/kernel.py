"""The kernel's registration tables (AD-21). Pure: no I/O, no settings.

Slices register through `contribute(builder)` in their `contrib.py`, called by
`registry.build_kernel()`; nothing registers at module level. The builder records
which slice made each registration, and `build()` freezes them into one `Kernel`
and composes the three models the shell needs: `GameState` from the state sections,
`GameRequest` (`game_request_type`) with the one action union, and `PlayerView`
from the view parts. Every registration in an order carries a unique explicit
`order`, so the import order in `registry.py` never matters; a duplicate order or
key raises `KernelError`. `backend/tests/kernel_order.txt` is the golden listing.

This story adds the extension points the start needs: state sections, actions
(kernel members only so far), start hooks, facts and view parts. The others come
with the stories that first need them.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, Union, get_args
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, create_model

from app.shared.engine.actions import StartAction
from app.shared.engine.facts import FACTS
from app.shared.engine.state import CORE, GameCore
from app.shared.engine.view import ViewBase

# The owner of the kernel's own registrations.
KERNEL = "kernel"
CORE_SECTION_ORDER = 0


class KernelError(Exception):
    """A registration the kernel refuses (duplicate, unknown point, ...)."""


@dataclass(frozen=True, slots=True)
class SectionRegistration:
    name: str
    model: type[BaseModel]
    order: int
    owner: str


@dataclass(frozen=True, slots=True)
class ActionRegistration:
    type: str
    model: type[BaseModel]
    owner: str


@dataclass(frozen=True, slots=True)
class StartHook:
    order: int
    on_start: Callable[..., BaseModel]
    owner: str


@dataclass(frozen=True, slots=True)
class FactProvider:
    name: str
    order: int
    provide: Callable[[BaseModel], object]
    owner: str


@dataclass(frozen=True, slots=True)
class ViewPart:
    name: str
    model: type[BaseModel]
    build: Callable[..., BaseModel | None]
    owner: str


@dataclass(frozen=True, slots=True)
class Kernel:
    """Every registration, frozen. Built once per process by `registry.build_kernel()`."""

    slices: tuple[str, ...]
    sections: tuple[SectionRegistration, ...]
    actions: tuple[ActionRegistration, ...]
    start_hooks: tuple[StartHook, ...]
    facts: tuple[FactProvider, ...]
    view_parts: tuple[ViewPart, ...]
    state_type: type[BaseModel]
    # The one action union (AD-4), members sorted by `type`.
    action_type: Any
    game_request_type: type[BaseModel]
    player_view_type: type[BaseModel]

    @property
    def action_tags(self) -> frozenset[str]:
        return frozenset(action.type for action in self.actions)

    def section_owner(self, name: str) -> str:
        return next(s.owner for s in self.sections if s.name == name)

    def order_lines(self) -> list[str]:
        """The golden listing: every registration with its order and owner."""
        lines = [f"slice {name}" for name in self.slices]
        lines += [f"section {s.name} order={s.order} owner={s.owner}" for s in self.sections]
        lines += [f"action {a.type} owner={a.owner}" for a in self.actions]
        lines += [
            f"start_hook order={h.order} owner={h.owner} {_qualname(h.on_start)}"
            for h in self.start_hooks
        ]
        lines += [f"fact {f.name} order={f.order} owner={f.owner}" for f in self.facts]
        lines += [f"view_part {p.name} owner={p.owner} {p.model.__name__}" for p in self.view_parts]
        return lines


def _qualname(fn: Callable[..., Any]) -> str:
    return f"{fn.__module__}.{fn.__qualname__}"


def _unique_orders(point: str, orders: list[int]) -> None:
    seen: set[int] = set()
    for order in orders:
        if order in seen:
            raise KernelError(f"two {point} registrations have order {order}")
        seen.add(order)


class KernelBuilder:
    def __init__(self) -> None:
        self._slices: list[str] = []
        self._owner = KERNEL
        self._built = False
        self._sections: list[SectionRegistration] = []
        self._actions: list[ActionRegistration] = []
        self._start_hooks: list[StartHook] = []
        self._facts: list[FactProvider] = []
        self._view_parts: list[ViewPart] = []
        # The kernel's own registrations.
        self.add_state_section(CORE, GameCore, CORE_SECTION_ORDER)
        self.add_action(StartAction)

    def add_slice(self, name: str) -> None:
        """Record that a slice is wired in. Called by the registry before `contribute`;
        the registrations that follow are owned by it."""
        self._check_open()
        if name in self._slices:
            raise KernelError(f"slice {name!r} registered twice")
        self._slices.append(name)
        self._owner = name

    def add_state_section(self, name: str, model: type[BaseModel], order: int) -> None:
        """A section of the state document. Every field of a slice's model has a default."""
        self._check_open()
        if any(s.name == name for s in self._sections):
            raise KernelError(f"state section {name!r} registered twice")
        if self._owner != KERNEL:
            for field_name, info in model.model_fields.items():
                if info.is_required():
                    raise KernelError(f"section {name!r}: field {field_name!r} has no default")
        self._sections.append(SectionRegistration(name, model, order, self._owner))

    def add_action(self, model: type[BaseModel]) -> None:
        """An action member of the one union (AD-4); its `type` is a one-value Literal."""
        self._check_open()
        annotation = model.model_fields["type"].annotation
        (tag,) = get_args(annotation)
        if any(a.type == tag for a in self._actions):
            raise KernelError(f"action type {tag!r} registered twice")
        self._actions.append(ActionRegistration(tag, model, self._owner))

    def add_start_hook(self, order: int, on_start: Callable[..., BaseModel]) -> None:
        """`on_start(state, start_action, ctx) -> state`, writing only its own section."""
        self._check_open()
        self._start_hooks.append(StartHook(order, on_start, self._owner))

    def add_fact(self, name: str, order: int, provide: Callable[[BaseModel], object]) -> None:
        """The one provider of a fact declared in `shared/engine/facts.py` (AD-16)."""
        self._check_open()
        if name not in FACTS:
            raise KernelError(f"fact {name!r} isn't declared in shared/engine/facts.py")
        if any(f.name == name for f in self._facts):
            raise KernelError(f"fact {name!r} has two providers")
        self._facts.append(FactProvider(name, order, provide, self._owner))

    def add_view_part(
        self, name: str, model: type[BaseModel], build: Callable[..., BaseModel | None]
    ) -> None:
        """`build(vctx) -> model | None`, one field of `PlayerView` (AD-13)."""
        self._check_open()
        if name in ViewBase.model_fields or any(p.name == name for p in self._view_parts):
            raise KernelError(f"view part {name!r} registered twice")
        self._view_parts.append(ViewPart(name, model, build, self._owner))

    def build(self) -> Kernel:
        self._check_open()
        _unique_orders("state section", [s.order for s in self._sections])
        _unique_orders("start hook", [h.order for h in self._start_hooks])
        _unique_orders("fact", [f.order for f in self._facts])
        self._built = True
        sections = tuple(sorted(self._sections, key=lambda s: s.order))
        actions = tuple(sorted(self._actions, key=lambda a: a.type))
        view_parts = tuple(sorted(self._view_parts, key=lambda p: p.name))
        action_type = _action_union(actions)
        return Kernel(
            slices=tuple(self._slices),
            sections=sections,
            actions=actions,
            start_hooks=tuple(sorted(self._start_hooks, key=lambda h: h.order)),
            facts=tuple(sorted(self._facts, key=lambda f: f.order)),
            view_parts=view_parts,
            state_type=_state_model(sections),
            action_type=action_type,
            game_request_type=_request_model(action_type),
            player_view_type=_view_model(view_parts),
        )

    def _check_open(self) -> None:
        if self._built:
            raise KernelError("the kernel is already built")


def _state_model(sections: tuple[SectionRegistration, ...]) -> type[BaseModel]:
    fields: dict[str, Any] = {}
    for s in sections:
        if s.owner == KERNEL:
            fields[s.name] = (s.model, ...)
        else:
            fields[s.name] = (s.model, Field(default_factory=s.model))
    return create_model("GameState", __config__=ConfigDict(frozen=True), **fields)


def _action_union(actions: tuple[ActionRegistration, ...]) -> Any:
    members = tuple(a.model for a in actions)
    return Annotated[Union[members], Field(discriminator="type")]  # noqa: UP007


def _request_model(action_type: Any) -> type[BaseModel]:
    """`{request_id, playthrough_id, month, action}`, strict, unknown fields ignored."""
    return create_model(
        "GameRequest",
        __config__=ConfigDict(strict=True, frozen=True, extra="ignore"),
        request_id=(UUID, ...),
        playthrough_id=(UUID | None, ...),
        month=(int, ...),
        action=(action_type, ...),
    )


def _view_model(parts: tuple[ViewPart, ...]) -> type[BaseModel]:
    fields: dict[str, Any] = {p.name: (p.model | None, ...) for p in parts}
    return create_model("PlayerView", __base__=ViewBase, **fields)
