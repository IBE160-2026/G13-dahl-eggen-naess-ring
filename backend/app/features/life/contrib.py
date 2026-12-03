"""The `life` slice's registrations into the kernel (AD-21).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them.
"""

from app.features.life.engine.facts import provide_life_goal
from app.features.life.engine.section import LifeSection
from app.features.life.engine.start import on_start
from app.features.life.engine.view import LifePart, StartPart, build_life, build_start
from app.shared.engine.kernel import KernelBuilder

SECTION_ORDER = 20
START_HOOK_ORDER = 20
LIFE_GOAL_FACT_ORDER = 20


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("life", LifeSection, SECTION_ORDER)
    builder.add_start_hook(START_HOOK_ORDER, on_start)
    builder.add_fact("life_goal", LIFE_GOAL_FACT_ORDER, provide_life_goal)
    builder.add_view_part("life", LifePart, build_life)
    builder.add_view_part("start", StartPart, build_start)
