"""The `year` slice's registrations into the kernel (AD-21, Story 4.1).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them. The
wellbeing row comes last in «Hva endret seg i år»: the rows later slices add (Epics 5, 6
and 8) take lower orders.
"""

from app.features.year.engine.view import YearPart, build_wellbeing_row, build_year
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.view import YEAR_END_CHANGED

WELLBEING_ROW_ORDER = 90


def contribute(builder: KernelBuilder) -> None:
    builder.add_view_part("year", YearPart, build_year)
    builder.add_row(YEAR_END_CHANGED, WELLBEING_ROW_ORDER, build_wellbeing_row)
