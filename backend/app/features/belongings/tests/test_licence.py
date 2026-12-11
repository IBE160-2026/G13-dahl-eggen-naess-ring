"""The moped licence in `belongings` (FR-28, AD-16, AD-21, Story 8.2): the effect kind
`licence`, the fact `has_moped_licence`, the hook `derived_flags_changed()` and the room
change a typed effect's result line makes. Engine only, through a test kernel with the
slice's own registrations; the whole flow through `take_option` and the real v1 content is
in `backend/tests/test_moped_licence.py`.
"""

import uuid
from typing import Any

import pytest
from pydantic import ValidationError

from app.features.belongings import contrib
from app.features.belongings.engine.licences import (
    HAS_MOPED_LICENCE,
    LICENCE,
    LicenceParams,
    apply_licence,
    licence_possible,
    provide_has_moped_licence,
)
from app.features.belongings.engine.section import BelongingsSection
from app.features.belongings.engine.view import RoomPart
from app.shared.engine.content_model import ContentSet, EffectParams
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws
from app.shared.engine.effects import apply_effects
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.results import append_result, reset_results
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import (
    config,
    library,
    regular_event,
    regular_option,
)

# A test event whose only option gives the moped licence, as a gift (8.4, 8.5) or a crisis
# option (8.3) would: an effect applied by a choice leaves a result line, which the room
# reads; `take_option` leaves none.
LICENCE_EVENT = {
    "E-090": regular_event(
        "E-090",
        regular_option("Ta lappen", {"kind": LICENCE, "licence": "moped"}),
        regular_option("Vente"),
    )
}


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("belongings")
    contrib.contribute(builder)
    return builder.build()


def _state(kernel: Kernel, month: int = 13) -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    core = section(state, GameCore).model_copy(update={"current_month": month})
    return reset_results(with_section(state, core), month)


def _params() -> LicenceParams:
    return LicenceParams.model_validate({"licence": "moped"})


# --- the params ---------------------------------------------------------------------------


def test_the_licence_params_name_the_derived_flag_the_handler_changes() -> None:
    params = _params()
    assert params.derived_flags_changed() == frozenset({HAS_MOPED_LICENCE})
    # Never a content flag (AD-16), never money: the price is the FR-18 row's.
    assert params.changed_flag() is None
    assert params.flags_set() == frozenset()
    assert (params.money(), params.cost(), params.amounts()) == (0, 0, [])
    # A line with no money, so the room sees a choice that gives the licence.
    assert params.result_line() == (LICENCE, 0)
    assert params.exclusive_key() == "the licence moped"


@pytest.mark.parametrize("raw", [{"licence": "boat"}, {}, {"licence": "moped", "flag": "x"}])
def test_the_licence_params_refuse_anything_but_the_two_licences(raw: dict[str, Any]) -> None:
    """Story 8.5 adds the car licence; any other licence, or an extra field, is refused."""
    with pytest.raises(ValidationError):
        LicenceParams.model_validate(raw)


def test_the_base_hook_names_no_derived_flag() -> None:
    assert EffectParams().derived_flags_changed() == frozenset()


# --- possible, apply, the fact -------------------------------------------------------------


def test_the_licence_is_possible_until_it_is_held() -> None:
    kernel = _kernel()
    state = _state(kernel)
    assert licence_possible(state, _params(), None)
    held = with_section(state, BelongingsSection(moped_licence_month=13))
    assert not licence_possible(held, _params(), None)


def test_applying_the_licence_stores_the_month_and_writes_nothing_else() -> None:
    kernel = _kernel()
    before = _state(kernel, month=14)
    after = apply_licence(before, _params(), "choice:3", None)
    assert section(after, BelongingsSection).moped_licence_month == 14
    assert after.model_copy(update={"belongings": BelongingsSection()}) == before


def test_has_moped_licence_follows_the_section() -> None:
    kernel = _kernel()
    state = _state(kernel)
    assert provide_has_moped_licence(state) is False
    assert merged_facts(state, kernel)[HAS_MOPED_LICENCE] is False
    held = with_section(state, BelongingsSection(moped_licence_month=13))
    assert provide_has_moped_licence(held) is True
    assert merged_facts(held, kernel)[HAS_MOPED_LICENCE] is True


def test_the_slice_registers_the_section_the_kind_and_the_fact() -> None:
    kernel = _kernel()
    assert kernel.effect_table[LICENCE].owner == "belongings"
    assert kernel.effect_table[LICENCE].param_model is LicenceParams
    assert kernel.section_owner("belongings") == "belongings"
    assert [f.name for f in kernel.facts if f.owner == "belongings"] == [
        HAS_MOPED_LICENCE,
        "owns_moped",
        # Story 8.5.
        "has_car_licence",
        "borrows_car",
        "car_licence_gift_missed",
    ]


# --- the room -----------------------------------------------------------------------------


CONTENT = ContentSet(
    configs={"v1": config()}, libraries={"v1": library(extra_events=LICENCE_EVENT)}
)


def _room(kernel: Kernel, state: Any) -> RoomPart:
    room = view(state, CONTENT, kernel, nickname="Ola", start_versions=None).room  # type: ignore[attr-defined]
    assert isinstance(room, RoomPart)
    return room


def test_a_result_line_from_the_licence_effect_changes_the_licence_layer() -> None:
    """The matrix row «Result with a typed effect»: E-090 option 0's effects applied as a
    choice applies them leave the licence's result line, and the room reads
    `derived_flags_changed()` next to `changed_flag()`, so the licence layer lists its
    `changed` text first, though content never named the flag."""
    kernel = _kernel()
    state = _state(kernel)
    lib = CONTENT.libraries["v1"]
    ctx = KernelContext(
        content=lib,
        config=CONTENT.configs["v1"],
        facts=merged_facts(state, kernel),
        draws=Draws(1),
        effects=kernel.effects,
    )
    state, lines = apply_effects(state, lib.event("E-090").options[0].effects, "choice:2", ctx)
    assert [(line.kind, line.amount, line.effect) for line in lines] == [(LICENCE, 0, 0)]
    state, _ = append_result(
        state,
        choice=2,
        event_id="E-090",
        option=0,
        lines=lines,
        current_before=0,
        current_after=0,
        savings_before=0,
        savings_after=0,
    )
    room = _room(kernel, state)
    assert {layer.layer: layer.state for layer in room.layers}["licence"] == "moped"
    (result,) = room.results
    assert [o.text for o in result.outcomes] == ["Mopedlappen henger nå på speilet."]
    assert result.alt.startswith("Mopedlappen henger nå på speilet. ")


def test_without_the_licence_the_room_shows_no_card() -> None:
    kernel = _kernel()
    room = _room(kernel, _state(kernel))
    assert {layer.layer: layer.state for layer in room.layers}["licence"] == "none"
