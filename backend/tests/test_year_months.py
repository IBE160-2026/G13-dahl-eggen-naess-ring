"""`/aaret`'s view (surface 19, Story 4.2), row by row of the spec's I/O matrix, on the real
kernel played through the pipeline (`year` needs `life`'s goal, look, gift and events, and
a slice's own tests can't import another slice). The full-screen gate row is the
frontend's (`frontend/src/app/(start)/aaret/YearStatus.test.tsx`); here the part is
built during setup too.

The fixtures' config is v1's: start year 2026 and the FR-18 table, whose experience row
is only for the goal `experience`.
"""

import uuid
from typing import Any

import pytest

from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.year.engine.view import YearPart
from app.registry import build_kernel
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.kernel import Kernel
from app.shared.engine.ledger import LedgerSection, flow_total, year_totals
from app.shared.engine.pipeline import apply
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set

SEED = 424242


@pytest.fixture(scope="module")
def kernel() -> Kernel:
    return build_kernel()


def _started(kernel: Kernel, goal: str = "save_big") -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 20000}))
    start = StartAction(type="start", life_goal=goal, library_version="v1")  # type: ignore[arg-type]
    return apply(state, start, content_set(), SEED, kernel)


def _past_gift(kernel: Kernel, goal: str = "save_big") -> Any:
    state = _started(kernel, goal)
    for action in (
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        # «Spar alt»: the whole gift moves to savings, so it earns interest.
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = apply(state, action, content_set(), SEED, kernel)
    return state


def _view(kernel: Kernel, state: Any) -> Any:
    return view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))


def _year(kernel: Kernel, state: Any) -> YearPart:
    return _view(kernel, state).year  # type: ignore[no-any-return]


def _step(kernel: Kernel, state: Any) -> Any:
    """Answers the month's event with a free option, or continues."""
    shown = _view(kernel, state)
    if shown.pending == "event":
        free = [o.option for o in shown.event.options if o.amount == 0 and not o.locked]
        action: Any = EventChoiceAction(type="event_choice", option=1 if 1 in free else free[0])
    else:
        version = section(state, GameCore).plan_version
        action = ContinueAction(type="continue", plan_version=version)
    return apply(state, action, content_set(), SEED, kernel)


def _play_to(kernel: Kernel, state: Any, month: int) -> Any:
    while section(state, GameCore).current_month < month:
        state = _step(kernel, state)
    return state


def _kinds(part: YearPart) -> list[str | None]:
    return [
        None
        if entry is None
        else "open"
        if entry.open
        else "unknown"
        if entry.unknown
        else "closed"
        for entry in part.months
    ]


def _sums(totals: dict[str, dict[str, int]]) -> tuple[int, int, int]:
    return (
        flow_total(totals, "in"),
        -flow_total(totals, "out"),
        totals.get("interest", {}).get("earned", 0),
    )


def test_december_has_eleven_closed_months_and_december_open(kernel: Kernel) -> None:
    state = _play_to(kernel, _past_gift(kernel), 12)
    shown = _view(kernel, state)
    part = shown.year
    assert _kinds(part) == [*["closed"] * 11, "open"]
    assert [entry.month for entry in part.months] == list(range(1, 13))
    assert [entry.name for entry in part.months][:2] == ["Januar", "Februar"]
    # Each closed month is the ledger's row for it.
    closed = {row.month: row.totals for row in section(state, LedgerSection).closed}
    for entry in part.months[:11]:
        figures = entry.figures
        expected = _sums(closed[entry.month])
        got = (figures.money_in.amount, figures.money_out.amount, figures.interest_earned.amount)
        assert got == expected, entry.month
    # The saved gift earned interest each month after January (Story 3.1).
    assert part.months[1].figures.interest_earned.text.startswith("+")
    # The year so far is the year end's chips.
    so_far = part.so_far
    assert so_far.from_month_name is None
    chips = {chip.kind: chip.amount for chip in shown.year.end.chips}
    assert so_far.figures.money_in.amount == chips["in"]
    assert so_far.figures.money_out.amount == chips["out"]
    assert so_far.figures.interest_earned.amount == chips["interest"]
    assert _sums(year_totals(state, 12)) == (
        so_far.figures.money_in.amount,
        so_far.figures.money_out.amount,
        so_far.figures.interest_earned.amount,
    )
    assert [age.months for age in part.life] == [12, 0, 0, 0, 0]


def test_january_opens_a_new_year(kernel: Kernel) -> None:
    state = _play_to(kernel, _past_gift(kernel), 13)
    part = _year(kernel, state)
    assert _kinds(part) == ["open", *[None] * 11]
    assert part.months[0].month == 13
    assert [(age.age, age.months) for age in part.life] == [
        (15, 12),
        (16, 1),
        (17, 0),
        (18, 0),
        (19, 0),
    ]
    assert [age.current for age in part.life] == [False, True, False, False, False]
    # The moped licence opens in month 13; the car licence waits for 18.
    opened = {row.option: row.open for row in part.unlocks}
    assert (opened["moped_licence"], opened["car_licence"]) == (True, False)


def test_a_life_upgraded_mid_year_marks_the_months_with_no_totals_unknown(
    kernel: Kernel,
) -> None:
    state = _play_to(kernel, _past_gift(kernel), 7)
    ledger = section(state, LedgerSection)
    may = next(row for row in ledger.closed if row.month == 5)
    state = with_section(state, ledger.model_copy(update={"closed": [may]}))
    part = _year(kernel, state)
    assert _kinds(part) == [*["unknown"] * 4, "closed", "unknown", "open", *[None] * 5]
    assert all(part.months[i].figures is None for i in (0, 1, 2, 3, 5))
    # So far counts May and July, from May.
    assert part.so_far.from_month_name == "mai"
    expected = _sums(may.totals)
    july = _sums(ledger.totals)
    so_far = part.so_far.figures
    assert so_far.money_in.amount == expected[0] + july[0]
    assert so_far.money_out.amount == expected[1] + july[1]
    assert so_far.interest_earned.amount == expected[2] + july[2]


def test_a_completed_life_shows_game_year_5_with_month_60_closed(kernel: Kernel) -> None:
    state = _play_to(kernel, _past_gift(kernel), 60)
    while section(state, GameCore).status == "active":
        state = _step(kernel, state)
    assert section(state, GameCore).status == "completed"
    part = _year(kernel, state)
    assert _kinds(part) == ["closed"] * 12
    assert [entry.month for entry in part.months] == list(range(49, 61))
    assert [age.months for age in part.life] == [12] * 5
    assert [age.current for age in part.life] == [False] * 4 + [True]
    assert all(row.open for row in part.unlocks)
    assert part.so_far.figures.money_in.amount == flow_total(year_totals(state, 60), "in")


@pytest.mark.parametrize(("goal", "has_experience"), [("save_big", False), ("experience", True)])
def test_the_unlock_list_has_the_experience_row_only_for_its_goal(
    kernel: Kernel, goal: str, has_experience: bool
) -> None:
    part = _year(kernel, _past_gift(kernel, goal))
    options = [row.option for row in part.unlocks]
    assert ("experience" in options) is has_experience
    assert options[:3] == ["savings_bsu", "part_time_job", "moped_licence"]
    # Month 1: the BSU is open; the part-time job opens in March.
    assert [row.open for row in part.unlocks][:3] == [True, False, False]
    moped = part.unlocks[2]
    assert (moped.name, moped.age_text, moped.price, moped.price_text) == (
        "name moped_licence",
        "fra 16 år",
        12000,
        "12 000 kr",
    )
    assert part.unlocks[0].price is None and part.unlocks[0].price_text is None


def test_the_part_builds_during_setup_too(kernel: Kernel) -> None:
    shown = _view(kernel, _started(kernel))
    assert shown.pending == "setup_avatar"
    assert _kinds(shown.year) == ["open", *[None] * 11]
