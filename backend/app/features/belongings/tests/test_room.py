"""The room in the mirror (FR-34, AD-13, AD-16, Story 8.1): the `room` view part, row by
row of the spec's I/O matrix, through a test kernel with stub fact providers.

The room reads facts and kernel sections only, so the tests stub the facts it reads
(`content_flags`) and the effect kinds a result line needs (`flag_set` and `flag_clear`,
whose `changed_flag()` names the flag). From Story 8.2 `belongings` provides
`has_moped_licence` itself, from Story 8.3 `owns_moped` and from Story 8.5
`has_car_licence`, so a stub can't (a fact has one provider): their tests set the slice's
section instead. The
library is the engine fixtures', whose room mirrors v1's `room/`. A choice through the real
`life` slice is in `backend/tests/test_room.py`.
"""

import uuid
from collections.abc import Mapping
from typing import Any

import pytest
from pydantic import BaseModel

from app.features.belongings import contrib
from app.features.belongings.engine.section import BelongingsSection, OwnedMoped
from app.features.belongings.engine.view import RoomPart, build_room, layer_flags
from app.shared.engine.content_model import ContentSet, EffectParams, Name, Text
from app.shared.engine.context import ViewContext
from app.shared.engine.facts import default_facts, event_flags_set, merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.results import ResultLine, append_result, reset_results
from app.shared.engine.state import new_state, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import (
    config,
    content_set,
    flag_set,
    library,
    regular_event,
    regular_option,
)

SAME = "Rommet er likt."
DEFAULT_ALT = "Det står ingen moped utenfor vinduet. Ingen lapp henger på speilet. Mobilen er hel."


class StubFlagParams(EffectParams):
    """`flag_set` as `life` types it: the flag it changes and its text."""

    flag: Name
    text: Text

    def changed_flag(self) -> str | None:
        return self.flag


def _unchanged[S: BaseModel](state: S, params: Any, cause: str, ctx: Any) -> S:
    return state


def _kernel(**facts: object) -> Kernel:
    """`belongings` and a stub slice that provides `facts` (never `has_moped_licence`,
    `owns_moped` or `has_car_licence`, which `belongings` provides) and types `flag_set`."""
    assert not {"has_moped_licence", "owns_moped", "has_car_licence"} & set(facts)
    builder = KernelBuilder()
    builder.add_slice("belongings")
    contrib.contribute(builder)
    builder.add_slice("stub")
    for order, (name, value) in enumerate(sorted(facts.items()), start=1):
        builder.add_fact(name, order, lambda state, value=value: value)
    builder.add_effect_handler("flag_set", StubFlagParams, lambda *a: True, _unchanged)
    builder.add_effect_handler("flag_clear", StubFlagParams, lambda *a: True, _unchanged)
    return builder.build()


def _state(kernel: Kernel, *, moped: bool = False, car_licence: bool = False) -> Any:
    """A playthrough in month 1, as the start leaves it (an empty result list), with a used
    moped in `belongings`' section when `moped` (so `owns_moped` is true), and the car
    licence when `car_licence` (Story 8.5: so `has_car_licence` is true)."""
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    owned = (
        OwnedMoped(model="used", start_value=11645, got_month=1, choice_seq=1) if moped else None
    )
    state = with_section(
        state, BelongingsSection(moped=owned, car_licence_month=37 if car_licence else None)
    )
    return reset_results(state, 1)


# Story 8.6: an event whose option 0 swaps to the used, grey phone (`flag_set phone_used`),
# beside the fixtures' E-008 (option 0 `flag_set phone_cracked`).
SWAP_PHONE = {
    "E-012": regular_event(
        "E-012",
        regular_option("Ta mammas gamle", flag_set("phone_used", "Du har mammas gamle mobil.")),
        regular_option("Beholde den", stress=1),
    )
}


def _content() -> ContentSet:
    return ContentSet(configs={"v1": config()}, libraries={"v1": library(extra_events=SWAP_PHONE)})


def _room(kernel: Kernel, state: Any) -> RoomPart:
    room = view(state, _content(), kernel, nickname="Ola", start_versions=None).room  # type: ignore[attr-defined]
    assert isinstance(room, RoomPart)
    return room


def _layers(room: RoomPart) -> dict[str, tuple[str, str]]:
    return {layer.layer: (layer.state, layer.picture) for layer in room.layers}


def _with_result(
    state: Any, event_id: str, option: int, *effects: int, before: set[str] | None = None
) -> Any:
    """The state with one more result entry, its lines from the option's `effects`, and
    the flags before the choice (`flags_before`) when `before` is given; without it the
    entry records none, as one stored before schema 3 (Story 8.6)."""
    lines = [
        ResultLine(kind="flag_set", amount=0, cause="choice:2", effect=index) for index in effects
    ]
    state, _ = append_result(
        state,
        choice=2,
        event_id=event_id,
        option=option,
        lines=lines,
        current_before=0,
        current_after=0,
        savings_before=0,
        savings_after=0,
        flags_before=before,
    )
    return state


# --- the matrix -----------------------------------------------------------------------------


def test_a_new_life_with_no_flags_has_each_layers_default_state() -> None:
    kernel = _kernel()
    room = _room(kernel, _state(kernel))
    assert _layers(room) == {
        "moped": ("none", "none"),
        "licence": ("none", "none"),
        "phone": ("whole", "phone"),
    }
    # The alt names every layer, in `room_layers` order.
    assert room.alt == DEFAULT_ALT
    assert room.results == []


def test_prepared_facts_show_the_moped_and_the_car_licence() -> None:
    kernel = _kernel()
    room = _room(kernel, _state(kernel, moped=True, car_licence=True))
    assert _layers(room) == {
        "moped": ("owned", "moped"),
        "licence": ("car", "card"),
        "phone": ("whole", "phone"),
    }
    assert room.alt == (
        "Mopeden står utenfor vinduet, og hjelmen ligger på esken. "
        "Førerkortet henger på speilet. Mobilen er hel."
    )


@pytest.mark.parametrize(
    ("facts", "licence"),
    [
        ({}, "none"),
        ({"has_moped_licence": True}, "moped"),
        ({"has_car_licence": True}, "car"),
        # The car licence wins.
        ({"has_moped_licence": True, "has_car_licence": True}, "car"),
    ],
)
def test_the_licence_layer_follows_its_facts(facts: dict[str, bool], licence: str) -> None:
    kernel = _kernel()
    # Stories 8.2 and 8.5: the licences are `belongings`' own fields, and the facts follow.
    owned = BelongingsSection(
        moped_licence_month=13 if facts.get("has_moped_licence") else None,
        car_licence_month=37 if facts.get("has_car_licence") else None,
    )
    state = with_section(_state(kernel), owned)
    assert _layers(_room(kernel, state))["licence"][0] == licence


@pytest.mark.parametrize(
    ("flags", "phone"),
    [
        (frozenset(), ("whole", "phone")),
        (frozenset({"phone_cracked"}), ("cracked", "phone_cracked")),
        (frozenset({"phone_used"}), ("used", "phone_used")),
        # Both: the used, grey phone wins, with no crack.
        (frozenset({"phone_cracked", "phone_used"}), ("used", "phone_used")),
    ],
)
def test_the_phone_layer_follows_the_content_flags(
    flags: frozenset[str], phone: tuple[str, str]
) -> None:
    kernel = _kernel(content_flags=flags)
    assert _layers(_room(kernel, _state(kernel)))["phone"] == phone


def test_a_result_that_cracks_the_phone_says_so_first_and_shows_the_crack() -> None:
    """The fixtures' E-008 option 0 is `flag_set phone_cracked`; the stub provides the flag
    as `life` would once the effect has applied, in the same response."""
    kernel = _kernel(content_flags=frozenset({"phone_cracked"}))
    state = _with_result(_state(kernel), "E-008", 0, 0)
    room = _room(kernel, state)
    assert _layers(room)["phone"] == ("cracked", "phone_cracked")
    (result,) = room.results
    assert result.result_id == "1-1"
    assert [o.model_dump() for o in result.outcomes] == [
        {"direction": "same", "text": "Mobilen er sprukket nå."}
    ]
    assert result.alt == (
        "Mobilen er sprukket nå. Det står ingen moped utenfor vinduet. "
        "Ingen lapp henger på speilet. Mobilen er sprukket."
    )


def test_a_result_that_mends_the_phone_says_so_first_and_shows_it_whole() -> None:
    """Back to a layer's default state: the fixtures' E-008 option 2 is `flag_clear
    phone_cracked`, so the flag is gone once the effect has applied."""
    kernel = _kernel(content_flags=frozenset())
    state = _with_result(_state(kernel), "E-008", 2, 0)
    room = _room(kernel, state)
    assert _layers(room)["phone"] == ("whole", "phone")
    (result,) = room.results
    assert [o.model_dump() for o in result.outcomes] == [
        {"direction": "same", "text": "Mobilen er hel nå."}
    ]
    assert result.alt == f"Mobilen er hel nå. {DEFAULT_ALT}"


def test_a_result_with_no_room_flag_says_the_room_is_as_before() -> None:
    kernel = _kernel()
    # E-008 option 1 is money only; the gift event's lines have no effect at all.
    state = _with_result(_state(kernel), "E-008", 1)
    state = _with_result(state, "E-000", 0)
    room = _room(kernel, state)
    assert [r.result_id for r in room.results] == ["1-1", "1-2"]
    for result in room.results:
        assert [o.model_dump() for o in result.outcomes] == [{"direction": "same", "text": SAME}]
        assert result.alt == DEFAULT_ALT


def test_a_flag_outside_every_layer_leaves_the_room_as_before() -> None:
    kernel = _kernel(content_flags=frozenset({"lent_money"}))
    state = _with_result(_state(kernel), "E-006", 0, 2)  # flag_set lent_money
    (result,) = _room(kernel, state).results
    assert [o.text for o in result.outcomes] == [SAME]


# --- before and after (Story 8.6) ---------------------------------------------------------------


def _outcomes(room: RoomPart) -> list[list[str]]:
    return [[o.text for o in result.outcomes] for result in room.results]


def test_a_recorded_result_that_cracks_a_whole_phone_says_so() -> None:
    """Matrix «Crack»: whole before, cracked after."""
    kernel = _kernel(content_flags=frozenset({"phone_cracked"}))
    state = _with_result(_state(kernel), "E-008", 0, 0, before=set())
    room = _room(kernel, state)
    assert _layers(room)["phone"] == ("cracked", "phone_cracked")
    assert _outcomes(room) == [["Mobilen er sprukket nå."]]
    assert room.results[0].alt.startswith("Mobilen er sprukket nå. ")


def test_cracking_a_used_phone_changes_nothing_and_says_the_room_is_as_before() -> None:
    """Matrix «No-op»: the used phone wins over the crack, so the state stays `used`."""
    kernel = _kernel(content_flags=frozenset({"phone_used", "phone_cracked"}))
    state = _with_result(_state(kernel), "E-008", 0, 0, before={"phone_used"})
    room = _room(kernel, state)
    assert _layers(room)["phone"] == ("used", "phone_used")
    assert _outcomes(room) == [[SAME]]
    assert room.results[0].alt == room.alt


def test_setting_a_flag_already_set_says_the_room_is_as_before() -> None:
    kernel = _kernel(content_flags=frozenset({"phone_cracked"}))
    state = _with_result(_state(kernel), "E-008", 0, 0, before={"phone_cracked"})
    assert _outcomes(_room(kernel, state)) == [[SAME]]


def test_two_changes_to_the_phone_in_a_month_each_show_their_own_state() -> None:
    """Matrix «Two changes in a month»: result 1's «after» is result 2's «before»."""
    kernel = _kernel(content_flags=frozenset({"phone_cracked", "phone_used"}))
    state = _with_result(_state(kernel), "E-008", 0, 0, before=set())
    state = _with_result(state, "E-012", 0, 0, before={"phone_cracked"})
    room = _room(kernel, state)
    assert _layers(room)["phone"] == ("used", "phone_used")
    assert _outcomes(room) == [["Mobilen er sprukket nå."], ["Nå har du en brukt, grå mobil."]]
    first, second = room.results
    assert first.alt.startswith("Mobilen er sprukket nå. ")
    assert second.alt.startswith("Nå har du en brukt, grå mobil. ")
    # Both end with the room as it is now.
    assert first.alt.endswith(room.alt) and second.alt.endswith(room.alt)


def test_after_skips_a_later_entry_that_recorded_no_flags() -> None:
    """A family-help entry (`flags_before: null`, naming no layer) between two recorded
    results: the first result's «after» is the third entry's `flags_before`, not the flags
    now (which have moved on to the used phone)."""
    kernel = _kernel(content_flags=frozenset({"phone_cracked", "phone_used"}))
    state = _with_result(_state(kernel), "E-008", 0, 0, before=set())
    state = _with_result(state, "E-008", 1)  # no lines, no flags recorded
    state = _with_result(state, "E-012", 0, 0, before={"phone_cracked"})
    room = _room(kernel, state)
    assert _outcomes(room) == [
        ["Mobilen er sprukket nå."],
        [SAME],
        ["Nå har du en brukt, grå mobil."],
    ]


def test_a_legacy_entry_counts_as_changed_when_an_effect_names_the_layer() -> None:
    """Matrix «Legacy entry»: no `flags_before`, so nothing to compare; as before Story
    8.6 the named layer counts as changed even though the phone was already cracked."""
    kernel = _kernel(content_flags=frozenset({"phone_cracked"}))
    state = _with_result(_state(kernel), "E-008", 0, 0)
    assert _outcomes(_room(kernel, state)) == [["Mobilen er sprukket nå."]]


def test_a_legacy_entry_shows_its_state_after_from_the_next_recorded_entry() -> None:
    """A legacy crack (no `flags_before`), then a recorded mend: the crack shows the state
    the mend started from, not the whole phone now."""
    kernel = _kernel(content_flags=frozenset())
    state = _with_result(_state(kernel), "E-008", 0, 0)
    state = _with_result(state, "E-008", 2, 0, before={"phone_cracked"})
    room = _room(kernel, state)
    assert _layers(room)["phone"] == ("whole", "phone")
    assert _outcomes(room) == [["Mobilen er sprukket nå."], ["Mobilen er hel nå."]]


def test_a_layer_no_effect_names_never_counts_even_if_its_state_differs() -> None:
    """A moped got after the result with no result of its own (`take_option`) is never
    credited to the event: the result names the phone, and the moped layer differs between
    before and after, but only the phone's change is reported."""
    kernel = _kernel(content_flags=frozenset({"phone_cracked"}))
    state = _with_result(_state(kernel, moped=True), "E-008", 0, 0, before=set())
    room = _room(kernel, state)
    assert _layers(room)["moped"] == ("owned", "moped")
    assert _outcomes(room) == [["Mobilen er sprukket nå."]]
    assert "Mopeden står nå utenfor vinduet." not in room.results[0].alt


def test_no_playthrough_has_the_default_states_from_the_start_library() -> None:
    kernel = _kernel()
    room = view(None, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1")).room  # type: ignore[attr-defined]
    assert isinstance(room, RoomPart)
    assert room.alt == DEFAULT_ALT
    assert room.results == []


def test_no_library_at_all_has_no_room() -> None:
    vctx = ViewContext(
        state=None,
        content=None,
        config=None,
        facts=default_facts(),
        nickname="Ola",
        start_content=None,
        start_config=None,
        pending="none",
    )
    assert build_room(vctx) is None


def test_the_same_state_gives_the_same_room() -> None:
    """The room follows the stored state's facts, never the device: a reload or another
    device builds the same part."""
    kernel = _kernel(content_flags=frozenset({"phone_cracked"}))
    state = _with_result(_state(kernel, moped=True), "E-008", 0, 0)
    assert _room(kernel, state) == _room(kernel, state.model_copy(deep=True))


# --- flags --------------------------------------------------------------------------------------


def test_the_rooms_flags_are_the_true_derived_facts_and_the_content_flags() -> None:
    facts: Mapping[str, object] = {
        **default_facts(),
        "owns_moped": True,
        "has_car_licence": False,
        "content_flags": frozenset({"phone_used", "lent_money"}),
    }
    assert event_flags_set(facts) == {"owns_moped", "phone_used", "lent_money"}


def test_with_no_provider_every_derived_flag_is_false() -> None:
    # A derived fact with no provider takes its default.
    assert event_flags_set(default_facts()) == frozenset()


def test_the_slices_facts_reach_the_view_through_the_merged_facts() -> None:
    kernel = _kernel()
    facts = merged_facts(_state(kernel, moped=True, car_licence=True), kernel)
    assert (facts["has_car_licence"], facts["owns_moped"]) == (True, True)


def test_each_layers_flags_are_the_ones_its_states_name() -> None:
    lib = library()
    assert layer_flags(lib, "moped") == {"owns_moped"}
    assert layer_flags(lib, "licence") == {"has_moped_licence", "has_car_licence"}
    assert layer_flags(lib, "phone") == {"phone_cracked", "phone_used"}
