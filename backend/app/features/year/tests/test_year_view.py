"""The `year` slice's view part and wellbeing row on a stub goal slice (Story 4.1). The
matrix over the real kernel, played through the pipeline, is `backend/tests/test_year_end.py`;
a slice's tests never import another slice (AD-21)."""

import uuid
from typing import Any

from app.features.year import contrib
from app.features.year.engine.view import YearPart
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import YEAR_END_MONEY, YearMoneyRow, view
from app.shared.engine.wellbeing import MonthWellbeing, WellbeingSection
from app.shared.tests.engine_fixtures import content_set


def _money_row(vctx: Any) -> YearMoneyRow | None:
    return YearMoneyRow(id="goal.money", text="En linje om pengene.")


def _kernel(*, money_row: bool = False) -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("goal")
    # Past the setup steps, so nothing is pending.
    builder.add_fact("life_goal", 10, lambda state: "save_big")
    builder.add_fact("avatar_done", 11, lambda state: True)
    builder.add_fact("gift_done", 12, lambda state: True)
    if money_row:
        builder.add_row(YEAR_END_MONEY, 10, _money_row)
    builder.add_slice("year")
    contrib.contribute(builder)
    return builder.build()


def _state(kernel: Kernel, month: int, status: str = "active") -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    core = section(state, GameCore).model_copy(update={"current_month": month, "status": status})
    parts = {"stress": 20, "free_time": 100, "social": 60}
    months = [MonthWellbeing(month=m, score=70, **parts) for m in range(1, month)]
    return with_section(with_section(state, core), WellbeingSection(months=months))


def _year(kernel: Kernel, state: Any) -> YearPart | None:
    shown = view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))
    return shown.year  # type: ignore[attr-defined, no-any-return]


def test_no_row_no_part() -> None:
    kernel = _kernel()
    shown = view(None, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))
    assert shown.year is None  # type: ignore[attr-defined]
    assert shown.year_end is False


def test_the_part_is_built_in_december_only() -> None:
    kernel = _kernel()
    for month in (1, 11, 13, 59):
        part = _year(kernel, _state(kernel, month))
        assert part is not None and part.end is None
    for month in (12, 24, 36, 48, 60):
        part = _year(kernel, _state(kernel, month))
        assert part is not None and part.end is not None, month
    part = _year(kernel, _state(kernel, 60, "completed"))
    assert part is not None and part.end is None


def test_the_wellbeing_row_is_the_slots_row_and_bands_the_average() -> None:
    kernel = _kernel()
    part = _year(kernel, _state(kernel, 12))
    assert part is not None and part.end is not None
    assert [row.model_dump() for row in part.end.changed] == [
        {"id": "year.wellbeing", "direction": "up", "text": "Snitt 70, mål 50.", "band": "good"}
    ]
    assert part.end.heading == "2026 er over"
    assert part.end.teaser is not None and part.end.teaser.option == "moped_licence"


def test_the_money_rows_are_the_slots_rows_in_order() -> None:
    """Story 3.2: the lines under the chips come from the `year_end.money` slot, so the
    `money` slice's expected BSU deduction shows without `year` importing it."""
    part = _year(_kernel(), _state(_kernel(), 12))
    assert part is not None and part.end is not None and part.end.money_rows == []
    kernel = _kernel(money_row=True)
    part = _year(kernel, _state(kernel, 12))
    assert part is not None and part.end is not None
    assert [row.model_dump() for row in part.end.money_rows] == [
        {"id": "goal.money", "text": "En linje om pengene."}
    ]
