"""The FR-18 age unlock table and the teaser's precedence (FR-15, FR-18; Story 4.1)."""

import pytest

from app.shared.engine.unlocks import next_unlock, unlock_rows
from app.shared.engine.view import TEASER_PRECEDENCE, teaser_for
from app.shared.tests.engine_fixtures import config, library


@pytest.mark.parametrize(
    ("month", "goal", "option"),
    [
        (0, "save_big", "savings_bsu"),
        # Moped licence and owning a moped both open in month 13: the first row wins.
        (12, "save_big", "moped_licence"),
        (13, "save_big", "summer_job"),
        (24, "save_big", "car_licence"),
        (36, "experience", "car_licence"),
        # The big experience is for goal-3 players only.
        (40, "experience", "experience"),
        (40, "save_big", "full_time_job"),
        (48, "experience", "full_time_job"),
        (54, "debt_free", "full_time_job"),
        (55, "save_big", None),
        (60, "experience", None),
    ],
)
def test_next_unlock_is_the_first_row_after_the_month(
    month: int, goal: str, option: str | None
) -> None:
    row = next_unlock(config(), month, goal)  # type: ignore[arg-type]
    assert (row.option if row is not None else None) == option


def test_rows_for_another_goal_are_left_out() -> None:
    options = [row.option for row in unlock_rows(config(), "debt_free")]
    assert "experience" not in options and len(options) == 10
    assert len(unlock_rows(config(), "experience")) == 11


def test_the_teaser_table_is_unlock_then_the_ending() -> None:
    assert [kind for kind, _ in TEASER_PRECEDENCE] == ["unlock", "ending"]


@pytest.mark.parametrize(
    ("month", "kind"),
    [(12, "unlock"), (48, "unlock"), (54, "unlock"), (55, "ending"), (60, "ending")],
)
def test_the_teaser_points_to_the_ending_from_55_when_nothing_is_left(
    month: int, kind: str
) -> None:
    teaser = teaser_for(library(), config(), month, "save_big")
    assert teaser is not None and teaser.kind == kind


def test_no_teaser_before_55_when_nothing_is_left_to_unlock() -> None:
    # A table whose last row opens in month 20: from month 20 to 54 there is no teaser.
    rows = [
        {"option": "savings_bsu", "month": 1, "age": 15},
        {"option": "moped", "month": 20, "age": 16},
    ]
    short = config(unlock_table=rows)
    assert teaser_for(library(), short, 20, "save_big") is None
    assert teaser_for(library(), short, 54, "save_big") is None
    ending = teaser_for(library(), short, 55, "save_big")
    assert ending is not None and ending.kind == "ending"


def test_a_teaser_shows_the_price_of_the_figure_its_row_names() -> None:
    teaser = teaser_for(library(), config(experience_price=55000), 36, "experience")
    assert teaser is not None and teaser.option == "car_licence" and teaser.price == 32500
    teaser = teaser_for(library(), config(experience_price=55000), 40, "experience")
    assert teaser is not None
    assert (teaser.price, teaser.price_text, teaser.age_text) == (55000, "55 000 kr", "fra 18 år")
