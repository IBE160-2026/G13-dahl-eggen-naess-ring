"""The FR-18 age unlock table and the teaser's precedence (FR-15, FR-18; Story 4.1), and
when an option is open and its offer is due (FR-18, NFR-7; Story 5.3), and the row an open
option reads and its last month (Story 5.4). Story 5.5 adds the boomerang hint between the
unlock and the ending."""

import uuid
from typing import Any

import pytest

from app.shared.engine.content_model import UnlockRow
from app.shared.engine.follow_ups import FollowUpsSection, ScheduledFollowUp
from app.shared.engine.kernel import KernelBuilder
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import new_state, with_section
from app.shared.engine.unlocks import (
    has_closed,
    has_opened,
    is_open,
    lapsed_offer,
    last_month,
    next_opening,
    next_unlock,
    offers_due,
    opens_at,
    require_open,
    row_for,
    unlock_rows,
)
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
        # The full-time job is offered in 54, so it opens then (Story 5.3).
        (53, "debt_free", "full_time_job"),
        (54, "debt_free", None),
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


def test_the_teaser_table_is_unlock_then_the_boomerang_hint_then_the_ending() -> None:
    assert [kind for kind, _ in TEASER_PRECEDENCE] == ["unlock", "boomerang", "ending"]


def _with_follow_up(status: str = "waiting") -> Any:
    state = new_state(
        KernelBuilder().build(),
        playthrough_id=uuid.uuid4(),
        config_version="v1",
        library_version="v1",
    )
    item = ScheduledFollowUp(id="E-011", version=1, opener="E-010", opened=50, due=56)
    return with_section(state, FollowUpsSection(items=[item.model_copy(update={"status": status})]))


@pytest.mark.parametrize("month", [54, 55, 56, 58])
def test_a_waiting_follow_up_gives_the_boomerang_hint_once_nothing_is_left_to_unlock(
    month: int,
) -> None:
    teaser = teaser_for(library(), config(), month, "save_big", _with_follow_up())
    assert teaser is not None and teaser.kind == "boomerang"
    assert teaser.sentence == "Noe kommer tilbake."
    # No name, age or price: nothing that hasn't arrived, and no locked post-it.
    assert (teaser.option, teaser.name, teaser.age, teaser.price) == (None, None, None, None)


def test_the_unlock_wins_over_the_boomerang_hint() -> None:
    teaser = teaser_for(library(), config(), 53, "save_big", _with_follow_up())
    assert teaser is not None and teaser.kind == "unlock"


@pytest.mark.parametrize("status", ["arrived", "dropped"])
def test_with_none_waiting_the_ending_wins(status: str) -> None:
    teaser = teaser_for(library(), config(), 56, "save_big", _with_follow_up(status))
    assert teaser is not None and teaser.kind == "ending"
    assert teaser_for(library(), config(), 54, "save_big", _with_follow_up(status)) is None


@pytest.mark.parametrize(
    ("month", "kind"),
    [(12, "unlock"), (48, "unlock"), (53, "unlock"), (55, "ending"), (60, "ending")],
)
def test_the_teaser_points_to_the_ending_from_55_when_nothing_is_left(
    month: int, kind: str
) -> None:
    teaser = teaser_for(library(), config(), month, "save_big")
    assert teaser is not None and teaser.kind == kind


def test_month_54_has_no_teaser_once_the_full_time_job_is_open() -> None:
    """Story 5.3: the full-time job opens with its offer in 54, so nothing is left to
    unlock, and the ending teaser starts in 55."""
    assert teaser_for(library(), config(), 54, "save_big") is None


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


# --- open options and offers (Story 5.3) --------------------------------------------------


def _rows() -> dict[str, UnlockRow]:
    return {row.option: row for row in config().figures.unlock_table.value}


@pytest.mark.parametrize(
    ("option", "month"),
    [
        ("savings_bsu", 1),
        ("part_time_job", 3),
        ("summer_job", 18),
        ("credit_card", 37),
        ("experience", 44),
        # Offered in 54, starts in 55: open from the offer.
        ("full_time_job", 54),
    ],
)
def test_an_option_opens_at_its_month_or_its_earlier_offer(option: str, month: int) -> None:
    assert opens_at(_rows()[option]) == month


@pytest.mark.parametrize(
    ("option", "month", "goal", "expected"),
    [
        # Before its month: the credit card opens in 37, its offer comes in 39.
        ("credit_card", 36, "save_big", False),
        ("credit_card", 37, "save_big", True),
        ("credit_card", 60, "save_big", True),
        # The full-time job: open in 54 (its offer), not in 53.
        ("full_time_job", 53, "debt_free", False),
        ("full_time_job", 54, "debt_free", True),
        # The experience: goal 3 only, 44 to the end of 56.
        ("experience", 43, "experience", False),
        ("experience", 44, "experience", True),
        ("experience", 56, "experience", True),
        ("experience", 57, "experience", False),
        ("experience", 44, "save_big", False),
        ("experience", 50, "debt_free", False),
        ("experience", 50, None, False),
        ("savings_bsu", 1, None, True),
    ],
)
def test_is_open_by_month_goal_and_last_month(
    option: str, month: int, goal: str | None, expected: bool
) -> None:
    assert is_open(config(), option, month, goal) is expected  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("option", "month", "goal"),
    [
        ("credit_card", 36, "save_big"),
        ("full_time_job", 53, "save_big"),
        ("experience", 57, "experience"),
        ("experience", 44, "save_big"),
    ],
)
def test_require_open_refuses_with_invalid_option(option: str, month: int, goal: str) -> None:
    with pytest.raises(ActionRefused) as refused:
        require_open(config(), option, month, goal)  # type: ignore[arg-type]
    assert (refused.value.code, refused.value.tag) == ("invalid_option", "input")


def test_require_open_lets_an_open_option_through() -> None:
    require_open(config(), "experience", 56, "experience")
    require_open(config(), "full_time_job", 54, "save_big")


def test_an_option_with_no_row_is_never_open() -> None:
    rows = [{"option": "savings_bsu", "month": 1, "age": 15}]
    assert not is_open(config(unlock_table=rows), "credit_card", 50, "save_big")


@pytest.mark.parametrize(
    ("month", "goal", "options"),
    [
        (3, "save_big", ["part_time_job"]),
        (13, "save_big", ["moped_licence"]),
        # The summer job is offered again each year.
        (18, "save_big", ["summer_job"]),
        (30, "save_big", ["summer_job"]),
        (42, "save_big", ["summer_job"]),
        (37, "save_big", ["car_licence"]),
        (38, "save_big", []),
        (39, "save_big", ["credit_card"]),
        (40, "save_big", []),
        (49, "debt_free", ["consumer_loan"]),
        (54, "debt_free", ["full_time_job"]),
        (55, "debt_free", []),
        # The experience's offer is for goal 3 only.
        (44, "experience", ["experience"]),
        (44, "save_big", []),
        (1, "save_big", []),
    ],
)
def test_offers_due_are_the_rows_offered_this_month(
    month: int, goal: str, options: list[str]
) -> None:
    due = offers_due(config(), month, goal)  # type: ignore[arg-type]
    assert [row.option for row in due] == options


# --- Story 6.3: when the next job opens ----------------------------------------------------


@pytest.mark.parametrize(
    ("month", "options", "expected"),
    [
        (2, ("part_time_job", "part_time_job_after_school", "full_time_job"), "part_time_job"),
        (3, ("part_time_job_after_school", "full_time_job"), "part_time_job_after_school"),
        (19, ("part_time_job_after_school", "full_time_job"), "full_time_job"),
        (53, ("full_time_job",), "full_time_job"),
        (54, ("full_time_job",), None),
        (10, (), None),
    ],
)
def test_next_opening_is_the_first_of_the_options_after_the_month(
    month: int, options: tuple[str, ...], expected: str | None
) -> None:
    row = next_opening(config(), month, "save_big", options)  # type: ignore[arg-type]
    assert (row.option if row is not None else None) == expected


# --- Story 5.4: the row an open option reads ------------------------------------------------


def test_row_for_is_the_options_row_for_the_goal() -> None:
    row = row_for(config(), "experience", "experience")
    assert row is not None and (row.option, row.age) == ("experience", 18)
    assert row_for(config(), "experience", "save_big") is None
    assert row_for(config(), "experience", None) is None
    card = row_for(config(), "credit_card", "debt_free")
    assert card is not None and card.option == "credit_card"


@pytest.mark.parametrize(
    ("month", "opened", "closed"),
    [(43, False, False), (44, True, False), (56, True, False), (57, True, True)],
)
def test_the_experience_opens_in_44_and_closes_after_56(
    month: int, opened: bool, closed: bool
) -> None:
    row = row_for(config(), "experience", "experience")
    assert row is not None
    assert (has_opened(row, month), has_closed(row, month)) == (opened, closed)
    assert last_month(row) == 56


def test_a_row_with_no_last_month_never_closes() -> None:
    row = row_for(config(), "credit_card", "save_big")
    assert row is not None
    assert last_month(row) is None
    assert not has_closed(row, 60)


@pytest.mark.parametrize(
    ("month", "lapsed"),
    [(17, None), (18, None), (19, 18), (29, 18), (30, None), (41, 30), (42, None), (60, 42)],
)
def test_the_summer_jobs_offer_lapses_between_its_offer_months(
    month: int, lapsed: int | None
) -> None:
    """#378: the summer job is taken only in an offer month (`offered_now`), so between
    them its offer has lapsed, naming the last offer month."""
    row = row_for(config(), "summer_job", "save_big")
    assert row is not None
    assert lapsed_offer(row, month) == lapsed


def test_only_the_summer_jobs_offer_lapses() -> None:
    # The part-time job is offered in 3 and stays open after it.
    row = row_for(config(), "part_time_job", "save_big")
    assert row is not None
    assert lapsed_offer(row, 10) is None
