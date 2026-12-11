"""The licences (FR-28, FR-48, AD-16, AD-21, Story 8.2): the effect kind `licence` and the
fact `has_moped_licence`. Pure.

`{kind: licence, licence: moped}` is the moped licence item's only effect. `phone`'s
`take_option` pays the FR-18 row's price under the choice's cause and then applies it, so
the effect itself costs nothing. It is possible only while the licence isn't held, and
`apply` stores the month it was got in `belongings`' own section, nothing else. Its
result line (`licence`, 0 kr) lets the room see the change when a choice applies it (an
event, gift or crisis option); `take_option` appends no result. Each licence's field and
derived flag come from one map (`LICENCES`), so the car licence (8.5) is one more row.

`has_moped_licence` follows from that field, so the room's licence layer, the item's
status (its `held_flag`) and the offer message all read the one fact. Content never sets
the flag (AD-16): the effect names a licence, and its `derived_flags_changed()` tells the
room which derived flag the handler changes.

Story 8.5 adds the car licence: `{kind: licence, licence: car}` (the item `car_licence`,
paid on its FR-18 row by `take_option`), the field `car_licence_month` and the fact
`has_car_licence`. The family may give it when the row opens (`car.py` draws it once and
stores the result), so the paid licence is possible only after a stored miss: never before
the draw, and never after the gift.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Literal

from pydantic import BaseModel

from app.features.belongings.engine.section import BelongingsSection
from app.shared.engine.content_model import EffectParams
from app.shared.engine.state import GameCore, section, with_section

LICENCE = "licence"
HAS_MOPED_LICENCE = "has_moped_licence"
HAS_CAR_LICENCE = "has_car_licence"

# The licences an effect can give: the moped's (Story 8.2) and the car's (Story 8.5).
Licence = Literal["moped", "car"]


@dataclass(frozen=True, slots=True)
class LicenceSpec:
    """Where a licence lives: its `BelongingsSection` field (the month it was got) and the
    derived flag that follows it."""

    field: str
    flag: str


LICENCES: Mapping[str, LicenceSpec] = MappingProxyType(
    {
        "moped": LicenceSpec(field="moped_licence_month", flag=HAS_MOPED_LICENCE),
        "car": LicenceSpec(field="car_licence_month", flag=HAS_CAR_LICENCE),
    }
)


class LicenceParams(EffectParams):
    """`{kind: licence, licence: moped|car}`: the player gets the licence now."""

    licence: Licence

    def derived_flags_changed(self) -> frozenset[str]:
        return frozenset({LICENCES[self.licence].flag})

    def exclusive_key(self) -> str | None:
        return f"the licence {self.licence}"

    def result_line(self) -> tuple[str, int] | None:
        # A line with no money, so a choice that gives a licence tells the room (8.4, 8.5).
        return (LICENCE, 0)


def belongings_section(state: BaseModel) -> BelongingsSection:
    return section(state, BelongingsSection)


def holds(state: BaseModel, licence: Licence) -> bool:
    """Whether the player holds `licence`."""
    return getattr(belongings_section(state), LICENCES[licence].field) is not None


def provide_has_moped_licence(state: BaseModel) -> bool:
    """`has_moped_licence`: the moped licence is held."""
    return holds(state, "moped")


def provide_has_car_licence(state: BaseModel) -> bool:
    """`has_car_licence`: the car licence is held (Story 8.5)."""
    return holds(state, "car")


def licence_possible(state: BaseModel, params: LicenceParams, ctx: Any) -> bool:
    """Possible while the licence isn't held: a licence is got once. The car licence also
    needs the family's gift draw to be stored as a miss (Story 8.5), so it is never paid
    before the draw or after the gift."""
    if holds(state, params.licence):
        return False
    return params.licence != "car" or belongings_section(state).car_licence_gift is False


def apply_licence[S: BaseModel](state: S, params: LicenceParams, cause: str, ctx: Any) -> S:
    """Stores the open month as the month the licence was got. The price is paid by the
    action that applies the effect, under the same cause."""
    month = section(state, GameCore).current_month
    field = LICENCES[params.licence].field
    updated = belongings_section(state).model_copy(update={field: month})
    return with_section(state, updated)
