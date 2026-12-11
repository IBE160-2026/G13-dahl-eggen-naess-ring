"""The `belongings` slice's view part `room` (FR-34, AD-13, AD-19, Story 8.1). Pure.

The mirror is the room: one layer per belonging, in `lists.yaml`'s `room_layers` order,
each in the one state its flags select. The flags are the playthrough's
(`event_flags_set`: the derived flags of the facts and the content flags, the same
function the selection step reads), never device state, so a reload or another device
shows the same room. With no playthrough the facts are their defaults, so the room shows
each layer's default state from the library a start would pin now.

`alt` names every layer's state in layer order (NFR-2, UX-DR7); the frontend adds it
after the scene's own text alternative. For each of the open month's results, the room
says what the choice changed: a result changed a layer when one of its lines came from an
effect whose `changed_flag()` or `derived_flags_changed()` names one of the flags the
layer's states name. Each changed layer adds its current state's `changed` text to the
outcome list, and those texts come first in that result's `alt`; a result that changed no
layer gets «Rommet er som før.». The part names no effect kind. `changed_flag()` is a
content flag's hook, and the content check refuses a derived flag there (AD-16); a typed
belonging effect names the derived flags its handler changes in `derived_flags_changed()`
instead (Story 8.2), which the check wants to be derived flags. An effect applied by
`take_option` leaves no result, so its layer simply follows the facts on the next view.
Known limits until Story 8.6 makes the room compare states: the state before and after
isn't compared, so an effect on a flag that changes nothing (already set, or outranked by
another flag) still shows the `changed` text; and when one layer changes twice in a
month, both results show its latest state.
"""

from pydantic import BaseModel

from app.shared.engine.content_model import ContentIdMissing, LibraryVersion, RoomState
from app.shared.engine.context import EffectTable, ViewContext
from app.shared.engine.facts import event_flags_set
from app.shared.engine.format import render
from app.shared.engine.results import ResultEntry, ResultsSection
from app.shared.engine.state import section
from app.shared.engine.view import OutcomeView, line_params

RESULT_TEXTS = "result"
ROOM_SAME = "outcome.room_same"


class RoomLayerView(BaseModel):
    """One layer of the room and the state it is in."""

    # `moped`, `licence`, `phone`: from `lists.yaml`'s `room_layers`.
    layer: str
    # The state id within the layer (`none`, `owned`, `cracked`, ...).
    state: str
    # The key the frontend maps to its drawing; the car licence reuses the card.
    picture: str


class RoomResultView(BaseModel):
    """The room's part of one result (surface 13)."""

    # The `ResultView.id` it belongs to.
    result_id: str
    # Added to the end of the result's outcome list: each changed layer's `changed`
    # text, or «Rommet er som før.».
    outcomes: list[OutcomeView]
    # The room's text alternative on that result: what changed first, then every layer.
    alt: str


class RoomPart(BaseModel):
    """The room in the mirror: its layers, its text alternative and each result's line."""

    # In `room_layers` order.
    layers: list[RoomLayerView]
    # Every layer's `text`, in layer order; the frontend adds it after the scene's alt.
    alt: str
    # One per entry in the view's `results`, in the same order.
    results: list[RoomResultView]


def current_states(library: LibraryVersion, flags: frozenset[str]) -> list[RoomState]:
    """Each layer's one state for `flags`, in layer order. The content check makes sure
    there is exactly one; anything else is a content bug."""
    states = []
    for layer in library.lists.room_layers:
        matching = [state for state in library.room_states(layer) if state.matches(flags)]
        if len(matching) != 1:
            raise ContentIdMissing("room state", f"{layer}:{sorted(flags)}", library.name)
        states.append(matching[0])
    return states


def layer_flags(library: LibraryVersion, layer: str) -> frozenset[str]:
    """Every flag the layer's states require or block."""
    return frozenset(
        flag for state in library.room_states(layer) for flag in (*state.requires, *state.blocks)
    )


def changed_layers(entry: ResultEntry, library: LibraryVersion, effects: EffectTable) -> set[str]:
    """The layers a result changed: those with a flag one of its lines' effects changed,
    a content flag (`changed_flag()`) or a derived one (`derived_flags_changed()`)."""
    changed: set[str] = set()
    for line in entry.lines:
        params = line_params(entry, line, library, effects)
        if params is None:
            continue
        flag = params.changed_flag()
        if flag is not None:
            changed.add(flag)
        changed |= params.derived_flags_changed()
    return {layer for layer in library.lists.room_layers if layer_flags(library, layer) & changed}


def build_room(vctx: ViewContext) -> RoomPart | None:
    """The room from the pinned library, or with no playthrough from the library a start
    would pin; null only when there is neither."""
    library = vctx.content if vctx.content is not None else vctx.start_content
    if library is None:
        return None
    states = current_states(library, event_flags_set(vctx.facts))
    alt = " ".join(state.text for state in states)
    results = []
    if vctx.state is not None and vctx.content is not None:
        for entry in section(vctx.state, ResultsSection).entries:
            changed = changed_layers(entry, library, vctx.effects)
            entered = [state for state in states if state.layer in changed]
            if entered:
                outcomes = [OutcomeView(direction="same", text=state.changed) for state in entered]
            else:
                same = render(library.text(RESULT_TEXTS, ROOM_SAME).text, {})
                outcomes = [OutcomeView(direction="same", text=same)]
            result_alt = " ".join([*(state.changed for state in entered), alt])
            results.append(RoomResultView(result_id=entry.id, outcomes=outcomes, alt=result_alt))
    return RoomPart(
        layers=[
            RoomLayerView(layer=state.layer, state=state.state, picture=state.picture)
            for state in states
        ],
        alt=alt,
        results=results,
    )
