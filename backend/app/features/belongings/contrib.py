"""The `belongings` slice's registrations into the kernel (AD-21).

Story 8.1 registers the `room` view part only. The slice has no state section: the room
follows the playthrough's flags. Orders are unique within each point;
`backend/tests/kernel_order.txt` lists them.
"""

from app.features.belongings.engine.view import RoomPart, build_room
from app.shared.engine.kernel import KernelBuilder


def contribute(builder: KernelBuilder) -> None:
    builder.add_view_part("room", RoomPart, build_room)
