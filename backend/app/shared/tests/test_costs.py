"""When an everyday cost is charged and when it may be stopped (Story 3.3, rule 14)."""

import pytest

from app.shared.engine.costs import (
    EverydayCost,
    charged_in,
    first_stop_month,
    running_in,
    stoppable_in,
)


def _cost(binding: int = 0, from_month: int = 6, stopped: int | None = None) -> EverydayCost:
    return EverydayCost(
        id="choice:1",
        amount=139,
        card_payable=False,
        binding_months=binding,
        from_month=from_month,
        stopped_month=stopped,
    )


@pytest.mark.parametrize(("month", "charged"), [(5, False), (6, True), (8, True), (9, False)])
def test_a_cost_is_charged_from_its_first_month_up_to_the_month_it_was_stopped(
    month: int, charged: bool
) -> None:
    assert charged_in(_cost(stopped=8), month) is charged


def test_a_running_cost_is_charged_every_month_from_its_first() -> None:
    assert [charged_in(_cost(), month) for month in (5, 6, 60)] == [False, True, True]


@pytest.mark.parametrize(("month", "stoppable"), [(16, False), (17, True), (30, True)])
def test_a_bound_cost_may_be_stopped_in_the_last_month_of_its_binding(
    month: int, stoppable: bool
) -> None:
    cost = _cost(binding=12, from_month=6)
    assert first_stop_month(cost) == 17
    assert stoppable_in(cost, month) is stoppable


def test_a_cost_with_no_binding_may_be_stopped_from_its_first_charge_and_only_once() -> None:
    assert stoppable_in(_cost(from_month=9), 9)
    assert not stoppable_in(_cost(stopped=8), 9)


@pytest.mark.parametrize(("month", "running"), [(5, False), (6, True), (60, True)])
def test_a_cost_runs_from_its_first_charge(month: int, running: bool) -> None:
    assert running_in(_cost(from_month=6), month) is running


def test_a_stopped_cost_is_not_running() -> None:
    assert not running_in(_cost(from_month=6, stopped=8), 8)


def test_a_cost_is_never_stoppable_before_its_first_charge() -> None:
    # Picked in month 8 with no binding: from_month 9, first_stop_month 8. Still not
    # stoppable in month 8, so the choice's cost is charged at least once.
    cost = _cost(binding=0, from_month=9)
    assert first_stop_month(cost) == 8
    assert not running_in(cost, 8)
    assert not stoppable_in(cost, 8)
    assert stoppable_in(cost, 9)
