"""The `belongings` slice's registrations into the kernel (AD-21).

Story 8.1 registers the `room` view part, which follows the playthrough's flags. Story
8.2 adds the slice's state section (order 70), the effect kind `licence` (the moped
licence item's effect, applied by `phone`'s `take_option`) and the fact
`has_moped_licence` (order 90). Section order 50 and fact orders 75-89 are left to the
`credit` slice. Orders are unique within each point; `backend/tests/kernel_order.txt`
lists them.

Story 8.3 adds the moped: the actions `buy_moped` and `sell_moped` (both take effect now),
the moped's insurance and fuel in the `fixed_costs` slot at order 20 (after `money`'s bills
at 10; 11-19 stay free), the fact `owns_moped` (order 91, after 8.2's 90) and the view part
`belongings` (the bank's moped rows and the moped owned).

Story 8.4 adds the action `take_gift_moped` (takes effect now) and the gift card in the view
part `belongings`. The offer itself is the selection step's drawn offer, which `phone`'s
drawn proposer proposes, so the slice registers no proposer.

Story 9.4 adds the moped's upcoming costs (FR-57) at order 30, after `money`'s bills (20)
and before its everyday costs (40), in the fixed-cost step's order.

Story 8.5 adds the car: the family's car licence draw in the `fixed_costs` slot at order 21
(before the open phase's selection step; it moves no money) and the car's fuel at order 25,
the message proposer of the family's gift at order 33 (after `work`'s 31 and 32), the action
`borrow_car` (from next month), the facts `has_car_licence` (92), `borrows_car` (93) and
`car_licence_gift_missed` (94, the paid licence's condition), and the car's fuel in the
upcoming costs at order 31, right after the moped's.
"""

from app.features.belongings.engine.car import (
    BORROWS_CAR,
    CAR_LICENCE_GIFT_MISSED,
    BorrowCarAction,
    apply_borrow_car,
    apply_car_fuel,
    apply_car_licence_draw,
    propose_car_licence_message,
    provide_borrows_car,
    provide_car_licence_gift_missed,
)
from app.features.belongings.engine.crisis import register_crisis_options
from app.features.belongings.engine.licences import (
    HAS_CAR_LICENCE,
    HAS_MOPED_LICENCE,
    LICENCE,
    LicenceParams,
    apply_licence,
    licence_possible,
    provide_has_car_licence,
    provide_has_moped_licence,
)
from app.features.belongings.engine.moped import (
    OWNS_MOPED,
    BuyMopedAction,
    SellMopedAction,
    TakeGiftMopedAction,
    apply_buy_moped,
    apply_moped_costs,
    apply_sell_moped,
    apply_take_gift_moped,
    provide_owns_moped,
)
from app.features.belongings.engine.moped_view import BelongingsPart, build_belongings
from app.features.belongings.engine.section import BelongingsSection
from app.features.belongings.engine.upcoming import upcoming_car_fuel, upcoming_moped_costs
from app.features.belongings.engine.view import RoomPart, build_room
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.selection import MESSAGE

SECTION_ORDER = 70
HAS_MOPED_LICENCE_FACT_ORDER = 90
# Story 8.3: the moped.
MOPED_COSTS_ORDER = 20
OWNS_MOPED_FACT_ORDER = 91
# Story 9.4: the moped's insurance and fuel next month.
UPCOMING_MOPED_ORDER = 30
# Story 8.5: the car licence and the car.
CAR_LICENCE_DRAW_ORDER = 21
CAR_FUEL_ORDER = 25
CAR_LICENCE_MESSAGE_PROPOSER_ORDER = 33
HAS_CAR_LICENCE_FACT_ORDER = 92
BORROWS_CAR_FACT_ORDER = 93
CAR_LICENCE_GIFT_MISSED_FACT_ORDER = 94
UPCOMING_CAR_ORDER = 31


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("belongings", BelongingsSection, SECTION_ORDER)
    builder.add_action(BuyMopedAction, apply_buy_moped, starts_next_month=False)
    builder.add_action(SellMopedAction, apply_sell_moped, starts_next_month=False)
    builder.add_action(TakeGiftMopedAction, apply_take_gift_moped, starts_next_month=False)
    builder.add_effect_handler(LICENCE, LicenceParams, licence_possible, apply_licence)
    builder.add_month_step("fixed_costs", MOPED_COSTS_ORDER, apply_moped_costs)
    builder.add_fact(HAS_MOPED_LICENCE, HAS_MOPED_LICENCE_FACT_ORDER, provide_has_moped_licence)
    builder.add_fact(OWNS_MOPED, OWNS_MOPED_FACT_ORDER, provide_owns_moped)
    builder.add_view_part("room", RoomPart, build_room)
    builder.add_view_part("belongings", BelongingsPart, build_belongings)
    builder.add_upcoming_costs(UPCOMING_MOPED_ORDER, upcoming_moped_costs)
    # Story 8.5: the car licence and the car.
    # The handler refuses a pick in month 60 (#458), so month 60 doesn't list it (#505).
    builder.add_action(
        BorrowCarAction, apply_borrow_car, starts_next_month=True, refused_in_last_month=True
    )
    builder.add_month_step("fixed_costs", CAR_LICENCE_DRAW_ORDER, apply_car_licence_draw)
    builder.add_month_step("fixed_costs", CAR_FUEL_ORDER, apply_car_fuel)
    builder.add_selection_proposer(
        MESSAGE, CAR_LICENCE_MESSAGE_PROPOSER_ORDER, propose_car_licence_message
    )
    builder.add_fact(HAS_CAR_LICENCE, HAS_CAR_LICENCE_FACT_ORDER, provide_has_car_licence)
    builder.add_fact(BORROWS_CAR, BORROWS_CAR_FACT_ORDER, provide_borrows_car)
    builder.add_fact(
        CAR_LICENCE_GIFT_MISSED, CAR_LICENCE_GIFT_MISSED_FACT_ORDER, provide_car_licence_gift_missed
    )
    builder.add_upcoming_costs(UPCOMING_CAR_ORDER, upcoming_car_fuel)
    register_crisis_options(builder)
