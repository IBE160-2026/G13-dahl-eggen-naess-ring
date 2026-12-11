"""The `belongings` slice's registrations into the kernel (AD-21).

Story 8.1 registers the `room` view part, which follows the playthrough's flags. Story
8.2 adds the slice's state section (order 70), the effect kind `licence` (the moped
licence item's effect, applied by `phone`'s `take_option`) and the fact
`has_moped_licence` (order 90). Section order 50 and fact orders 75-89 are left to the
`credit` slice. Orders are unique within each point; `backend/tests/kernel_order.txt`
lists them.
"""

from app.features.belongings.engine.licences import (
    HAS_MOPED_LICENCE,
    LICENCE,
    LicenceParams,
    apply_licence,
    licence_possible,
    provide_has_moped_licence,
)
from app.features.belongings.engine.section import BelongingsSection
from app.features.belongings.engine.view import RoomPart, build_room
from app.shared.engine.kernel import KernelBuilder

SECTION_ORDER = 70
HAS_MOPED_LICENCE_FACT_ORDER = 90


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("belongings", BelongingsSection, SECTION_ORDER)
    builder.add_effect_handler(LICENCE, LicenceParams, licence_possible, apply_licence)
    builder.add_fact(HAS_MOPED_LICENCE, HAS_MOPED_LICENCE_FACT_ORDER, provide_has_moped_licence)
    builder.add_view_part("room", RoomPart, build_room)
