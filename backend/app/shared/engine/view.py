"""The player view (AD-13): one function, assembled from the slices' view parts. Pure.

`view()` takes an optional state: with no playthrough it answers `status: none` and
the parts render from the versions a start would pin now. It never reads the seed
(which isn't in the state), the draw store, an unpicked option's wellbeing effects or
anything not yet revealed. `pending` is derived, not stored: the first row of
`PENDING_PRECEDENCE` whose condition holds wins, computed once before the parts.

The kernel's own fields are the calendar (from config `start_year`; content never
writes a year or a month name) and the open month's results, rendered here from the
pinned content: the option's result heading and marker, and the `result` texts. Every
kroner string comes from `format_kroner`.
"""

import uuid
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel

from app.shared.engine.content_model import (
    ConfigVersion,
    ContentIdMissing,
    ContentSet,
    GiftEvent,
    LibraryVersion,
)
from app.shared.engine.context import ViewContext
from app.shared.engine.facts import default_facts, merged_facts
from app.shared.engine.format import MONTH_LABELS, MONTH_NAMES, format_kroner, render
from app.shared.engine.results import ResultEntry, ResultsSection
from app.shared.engine.state import GameCore, section

if TYPE_CHECKING:
    from app.shared.engine.kernel import Kernel

ViewStatus = Literal["none", "active", "completed", "ended"]
Pending = Literal["none", "setup_avatar", "setup_gift", "event", "crisis_step"]

# The age the game starts at: month 1 is January of the year the player turns 15.
START_AGE = 15
RESULT_TEXTS = "result"


class Calendar(BaseModel):
    """The open month on the calendar (FR-46a): the timeline's heading and segments."""

    month: int
    calendar_month: int
    year: int
    age: int
    month_name: str
    # «15 år · 2026», shown beside the month name.
    meta: str
    # «Januar · 15 år · 2026».
    heading: str
    month_labels: list[str]


class SceneView(BaseModel):
    """The mirror's text alternative and its Kalam marker (UX-DR7)."""

    alt: str
    marker: str


ChipKind = Literal["saved", "spent"]
Direction = Literal["up", "down", "same"]


class ChipView(BaseModel):
    kind: ChipKind
    # Raw signed kroner, for comparisons only; the UI shows `text`.
    amount: int
    text: str


class OutcomeView(BaseModel):
    direction: Direction
    text: str


class ResultView(BaseModel):
    """One entry of the open month's results, rendered (surface 13)."""

    id: str
    heading: str
    scene: SceneView
    chips: list[ChipView]
    outcomes: list[OutcomeView]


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
    # Null with no row.
    calendar: Calendar | None
    # The open month's results, in engine order; empty with no row.
    results: list[ResultView]


# The single-winner `pending` (AD-21): the first true row wins, else `none`. The start
# order is goal, look, gift (FR-9a): `setup_avatar` holds until a look is stored, and
# `setup_gift` needs one. A playthrough from before Story 2.4 that is past the gift has
# no look and never goes back to the look step; it shows the default look.
PENDING_PRECEDENCE: tuple[tuple[Pending, Callable[[GameCore, Mapping[str, object]], bool]], ...] = (
    (
        "setup_avatar",
        lambda core, facts: (
            core.status == "active"
            and facts["life_goal"] is not None
            and not facts["avatar_done"]
            and not facts["gift_done"]
        ),
    ),
    (
        "setup_gift",
        lambda core, facts: (
            core.status == "active"
            and facts["life_goal"] is not None
            and bool(facts["avatar_done"])
            and not facts["gift_done"]
        ),
    ),
)


def pending_for(core: GameCore | None, facts: Mapping[str, object]) -> Pending:
    if core is None:
        return "none"
    for value, holds in PENDING_PRECEDENCE:
        if holds(core, facts):
            return value
    return "none"


def calendar_for(month: int, config: ConfigVersion) -> Calendar:
    """The calendar of game month `month` (1-60), from config `start_year`."""
    year_index, month_index = divmod(month - 1, 12)
    year = config.figures.start_year.value + year_index
    age = START_AGE + year_index
    month_name = MONTH_NAMES[month_index]
    meta = f"{age} år · {year}"
    return Calendar(
        month=month,
        calendar_month=month_index + 1,
        year=year,
        age=age,
        month_name=month_name,
        meta=meta,
        heading=f"{month_name} · {meta}",
        month_labels=list(MONTH_LABELS),
    )


def _result_text(library: LibraryVersion, key: str, params: Mapping[str, str]) -> str:
    return render(library.text(RESULT_TEXTS, key).text, params)


def _balance_line(library: LibraryVersion, key: str, before: int, after: int) -> OutcomeView | None:
    if before == after:
        return None
    text = _result_text(
        library, key, {"before": format_kroner(before), "after": format_kroner(after)}
    )
    return OutcomeView(direction="up" if after > before else "down", text=text)


def render_result(entry: ResultEntry, library: LibraryVersion) -> ResultView:
    """One result entry with its texts from the pinned library.

    Only the pengegave's choices make results so far; Story 2.5 adds regular events.
    """
    event = library.event(entry.event_id)
    if not isinstance(event, GiftEvent):
        raise TypeError(f"no result texts for the event type of {entry.event_id}")
    option = event.options[entry.option]
    chips: list[ChipView] = []
    if entry.saved:
        text = _result_text(library, "chip.saved", {"amount": format_kroner(entry.saved)})
        chips.append(ChipView(kind="saved", amount=entry.saved, text=text))
    if entry.spent:
        text = _result_text(library, "chip.spent", {"amount": format_kroner(-entry.spent)})
        chips.append(ChipView(kind="spent", amount=-entry.spent, text=text))
    lines = [
        _balance_line(library, "outcome.savings", entry.savings_before, entry.savings_after),
        _balance_line(library, "outcome.current", entry.current_before, entry.current_after),
    ]
    outcomes = [line for line in lines if line is not None]
    room = _result_text(library, "outcome.room_same", {})
    outcomes.append(OutcomeView(direction="same", text=room))
    return ResultView(
        id=entry.id,
        heading=option.result,
        scene=SceneView(
            alt=_result_text(library, "scene_alt", {"marker": option.marker}),
            marker=option.marker,
        ),
        chips=chips,
        outcomes=outcomes,
    )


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
    pending = pending_for(core, facts)
    vctx = ViewContext(
        state=state,
        content=library,
        config=config,
        facts=facts,
        nickname=nickname,
        start_content=start_content,
        start_config=start_config,
        pending=pending,
    )
    parts = {part.name: part.build(vctx) for part in kernel.view_parts}
    calendar = None
    results: list[ResultView] = []
    if core is not None and library is not None and config is not None and state is not None:
        calendar = calendar_for(core.current_month, config)
        results = [render_result(e, library) for e in section(state, ResultsSection).entries]
    return kernel.player_view_type.model_validate(
        {
            "status": core.status if core is not None else "none",
            "playthrough_id": core.playthrough_id if core is not None else None,
            "state_version": core.state_version if core is not None else 0,
            "plan_version": core.plan_version if core is not None else 0,
            "pending": pending,
            "nickname": nickname,
            "calendar": calendar,
            "results": results,
            **parts,
        }
    )
