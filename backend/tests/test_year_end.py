"""The year end (FR-15, UX-DR35, Story 4.1), row by row of the spec's I/O matrix, on the
real kernel (`year` needs `life`'s goal, look, gift and events, and a slice's own tests
can't import another slice) and the engine fixtures' content.

The fixtures' config is v1's: start year 2026, the FR-18 table with the moped licence at
NOK 12,000 and the car licence at NOK 32,500, the trivselsmål 50 with band offset 10.
"""

import uuid
from typing import Any

import pytest

from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.year.engine.view import YearEnd
from app.registry import build_kernel
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.kernel import Kernel
from app.shared.engine.ledger import ClosedMonth, LedgerSection, year_totals
from app.shared.engine.pipeline import apply
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.engine.wellbeing import MonthWellbeing, WellbeingSection, year_average
from app.shared.tests.engine_fixtures import content_set, with_event

SEED = 424242


@pytest.fixture
def kernel() -> Kernel:
    return build_kernel()


def _past_gift(kernel: Kernel, goal: str = "save_big") -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 20000}))
    start = StartAction(type="start", life_goal=goal, library_version="v1")  # type: ignore[arg-type]
    state = apply(state, start, content_set(), SEED, kernel)
    for action in (
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        # «Spar alt»: the whole gift moves to savings.
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = apply(state, action, content_set(), SEED, kernel)
    return state


def _view(kernel: Kernel, state: Any) -> Any:
    return view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))


def _answer_or_continue(kernel: Kernel, state: Any) -> Any:
    """Answers the month's event with a free option, the second where it is free (as in
    every fixture event but E-008, Story 8.1, whose second costs 100 kr), or continues."""
    shown = _view(kernel, state)
    if shown.pending == "event":
        free = [o.option for o in shown.event.options if o.amount == 0 and not o.locked]
        action: Any = EventChoiceAction(type="event_choice", option=1 if 1 in free else free[0])
    else:
        version = section(state, GameCore).plan_version
        action = ContinueAction(type="continue", plan_version=version)
    return apply(state, action, content_set(), SEED, kernel)


def _play_to(kernel: Kernel, state: Any, month: int) -> Any:
    """Plays until `month` is open; its event, if any, still waits."""
    while section(state, GameCore).current_month < month:
        state = _answer_or_continue(kernel, state)
    return state


def _at(state: Any, month: int, status: str = "active") -> Any:
    core = section(state, GameCore)
    return with_section(state, core.model_copy(update={"current_month": month, "status": status}))


def _end(kernel: Kernel, state: Any) -> YearEnd | None:
    return _view(kernel, state).year.end  # type: ignore[no-any-return]


def test_a_quiet_december_shows_the_year_end_with_the_moped_licence_teaser(
    kernel: Kernel,
) -> None:
    state = _play_to(kernel, _past_gift(kernel), 12)
    shown = _view(kernel, state)
    assert shown.pending == "none"
    assert shown.year_end is True
    end = shown.year.end
    assert end.year == 2026
    assert end.heading == "2026 er over"
    assert (end.scene.alt, end.scene.marker) == ("Glad: Ola", "Godt nytt år")
    assert end.teaser.model_dump() == {
        "kind": "unlock",
        "option": "moped_licence",
        "name": "name moped_licence",
        "age": 16,
        "age_text": "fra 16 år",
        "sentence": "sentence moped_licence",
        "price": 12000,
        "price_text": "12 000 kr",
    }
    # The money is the ledger's year sum: January-November closed, December open.
    totals = year_totals(state, 12)
    money_in = sum(totals.get("in", {}).values())
    # Out is `out` and `tax` (review after merge, 2026-12-10).
    money_out = sum(totals.get("out", {}).values()) + sum(totals.get("tax", {}).values())
    # The saved gift earns interest on savings (Story 3.1), so the interest chip shows.
    earned = totals["interest"]["earned"]
    assert earned > 0
    assert [(c.kind, c.amount) for c in end.chips] == [
        ("in", money_in),
        ("out", -money_out),
        ("interest", earned),
    ]
    assert end.chips[0].text.endswith(" inn")
    # No wage, so the tax line says there is no tax (Story 6.5), and no BSU, so no expected
    # deduction under the chips (Story 3.2).
    assert [(row.id, row.text) for row in end.money_rows] == [
        ("work.tax", "Ingen skatt: ingen lønn.")
    ]
    # The wellbeing row: January-November's average against the trivselsmål.
    average = year_average(state, 12)
    assert average is not None
    (row,) = end.changed
    assert row.id == "year.wellbeing"
    assert row.text == f"Snitt {average}, mål 50."
    assert row.band == ("good" if average >= 60 else "warn" if average >= 50 else "bad")


def test_the_year_average_leaves_out_the_open_december(kernel: Kernel) -> None:
    state = _play_to(kernel, _past_gift(kernel), 12)
    months = section(state, WellbeingSection).months
    assert [m.month for m in months] == list(range(1, 12))
    assert months[-1].month == 11


@pytest.mark.parametrize("month", [11, 13])
def test_not_december_has_no_year_end(kernel: Kernel, month: int) -> None:
    state = _play_to(kernel, _past_gift(kernel), month)
    shown = _view(kernel, state)
    assert shown.year_end is False
    assert shown.year.end is None


def test_a_december_event_comes_first_then_the_year_end(kernel: Kernel) -> None:
    state = _at(_past_gift(kernel), 24)
    waiting = with_event(state, "E-001")
    shown = _view(kernel, waiting)
    assert shown.pending == "event"
    assert shown.year_end is False and shown.year.end is None
    chosen = apply(
        waiting, EventChoiceAction(type="event_choice", option=1), content_set(), SEED, kernel
    )
    shown = _view(kernel, chosen)
    assert shown.pending == "none"
    assert shown.year_end is True
    assert shown.year.end.heading == "2027 er over"
    # Month 24: the summer job (18) and more hours (19) are behind; the car licence is next.
    assert (shown.year.end.teaser.option, shown.year.end.teaser.price) == ("car_licence", 32500)


def test_the_last_december_points_to_the_ending(kernel: Kernel) -> None:
    shown = _view(kernel, _at(_past_gift(kernel), 60))
    assert shown.year_end is True
    assert shown.year.end.heading == "2030 er over"
    assert shown.year.end.teaser.model_dump() == {
        "kind": "ending",
        "option": None,
        "name": None,
        "age": None,
        "age_text": None,
        "sentence": "Snart 20.",
        "price": None,
        "price_text": None,
    }
    assert shown.hub.continue_label == "Se hvordan det gikk"


@pytest.mark.parametrize("goal", ["save_big", "experience"])
def test_month_48_teases_the_full_time_job_with_no_price(kernel: Kernel, goal: str) -> None:
    teaser = _end(kernel, _at(_past_gift(kernel, goal), 48)).teaser  # type: ignore[union-attr]
    assert teaser is not None
    assert (teaser.option, teaser.age, teaser.price, teaser.price_text) == (
        "full_time_job",
        19,
        None,
        None,
    )


def test_month_36_teases_the_car_licence_for_every_goal(kernel: Kernel) -> None:
    for goal in ("save_big", "experience"):
        teaser = _end(kernel, _at(_past_gift(kernel, goal), 36)).teaser  # type: ignore[union-attr]
        assert teaser is not None and teaser.option == "car_licence"


def test_a_completed_life_has_no_year_end(kernel: Kernel) -> None:
    shown = _view(kernel, _at(_past_gift(kernel), 60, "completed"))
    assert shown.year_end is False
    assert shown.year.end is None


def test_an_old_life_with_no_closed_months_sums_only_what_is_known(kernel: Kernel) -> None:
    state = _at(_past_gift(kernel), 12)
    ledger = section(state, LedgerSection)
    state = with_section(state, ledger.model_copy(update={"month": 12, "closed": [], "totals": {}}))
    state = with_section(state, WellbeingSection())
    end = _end(kernel, state)
    assert end is not None
    assert [(c.kind, c.amount, c.text) for c in end.chips] == [
        # «0 kr», no «+0 kr» (D3 in the Epic 4 retro).
        ("in", 0, "0 kr inn"),
        ("out", 0, "0 kr ut"),
    ]
    # No closed month of the year: no wellbeing row.
    assert end.changed == []


def test_the_chips_sum_this_years_months_and_show_interest_only_above_0(kernel: Kernel) -> None:
    state = _at(_past_gift(kernel), 24)
    closed = [
        # Last year's December doesn't count.
        ClosedMonth(month=12, totals={"in": {"wage": 999}, "interest": {"earned": 99}}),
        ClosedMonth(
            month=13,
            totals={"in": {"wage": 1000}, "out": {"spending": 400}, "tax": {"tax": 25}},
        ),
        ClosedMonth(
            month=14, totals={"in": {"other": 500}, "interest": {"earned": 57, "charged": 9}}
        ),
    ]
    ledger = section(state, LedgerSection).model_copy(
        update={"month": 24, "closed": closed, "totals": {"out": {"costs": 93}}}
    )
    end = _end(kernel, with_section(state, ledger))
    assert end is not None
    assert [(c.kind, c.amount, c.text) for c in end.chips] == [
        ("in", 1500, "+1 500 kr inn"),
        # The tax on the wage is money out too (review after merge, 2026-12-10).
        ("out", -518, "−518 kr ut"),
        ("interest", 57, "+57 kr i rente"),
    ]


@pytest.mark.parametrize(
    ("scores", "band", "direction"),
    [((60, 61), "good", "up"), ((50, 51), "warn", "same"), ((49, 49), "bad", "down")],
)
def test_the_wellbeing_row_bands_the_years_average(
    kernel: Kernel, scores: tuple[int, int], band: str, direction: str
) -> None:
    state = _at(_past_gift(kernel), 24)
    parts = {"stress": 20, "free_time": 100, "social": 60}
    months = [
        MonthWellbeing(month=11, score=0, **parts),  # last year: not counted
        MonthWellbeing(month=13, score=scores[0], **parts),
        MonthWellbeing(month=14, score=scores[1], **parts),
    ]
    end = _end(kernel, with_section(state, WellbeingSection(months=months)))
    assert end is not None
    (row,) = end.changed
    assert (row.band, row.direction) == (band, direction)
    # Averages are rounded half up before banding (rule 2): 60.5 → 61, 50.5 → 51.
    expected = {"good": 61, "warn": 51, "bad": 49}[band]
    assert row.text == f"Snitt {expected}, mål 50."
