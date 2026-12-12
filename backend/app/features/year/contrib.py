"""The `year` slice's registrations into the kernel (AD-21, Story 4.1).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them. The
wellbeing row comes last in «Hva endret seg i år»: the rows later slices add (Epics 5, 6
and 8) take lower orders. The recap's facts (Story 4.3) start with where the player is
and the current account; Stories 5.2 and 6.1 add the new messages (30) and the plan (40).
Story 4.4 adds the section `year`, which keeps the ending, the `ending` slot's handler
that stores it after month 60, and the fact `ending`. Story 10.5 adds the eight month-59
seed users, one per ending in each seed set (`ending_players.py`).
"""

from app.features.year.ending_players import SCENARIOS
from app.features.year.engine.ending import YearSection, provide_ending, store_ending
from app.features.year.engine.view import (
    YearPart,
    build_current_row,
    build_wellbeing_row,
    build_where_row,
    build_year,
)
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.view import RECAP_FACTS, YEAR_END_CHANGED

WELLBEING_ROW_ORDER = 90
WHERE_ROW_ORDER = 10
CURRENT_ROW_ORDER = 20
SECTION_ORDER = 60
ENDING_ORDER = 10
ENDING_FACT_ORDER = 80


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("year", YearSection, SECTION_ORDER)
    builder.add_month_step("ending", ENDING_ORDER, store_ending)
    builder.add_fact("ending", ENDING_FACT_ORDER, provide_ending)
    builder.add_view_part("year", YearPart, build_year)
    builder.add_row(YEAR_END_CHANGED, WELLBEING_ROW_ORDER, build_wellbeing_row)
    builder.add_row(RECAP_FACTS, WHERE_ROW_ORDER, build_where_row)
    builder.add_row(RECAP_FACTS, CURRENT_ROW_ORDER, build_current_row)
    for scenario in SCENARIOS:
        builder.add_seed_scenario(scenario)
