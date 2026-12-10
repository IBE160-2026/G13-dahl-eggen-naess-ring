"""Everyday costs that options started (Story 3.3, rule 14): the `stop_cost` action, the
`everyday_costs` and `fixed_costs` facts, and the event's fixed-cost fact."""

import uuid
from typing import Any

import pytest
from pydantic import ValidationError

from app.features.life import contrib
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.costs import StopCostAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.life.engine.section import LifeSection, RecurringCost
from app.shared.engine.actions import StartAction
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.costs import EverydayCost
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set, with_event

SEED = 12345


def _kernel(own_bills: int | None = None) -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("life")
    contrib.contribute(builder)
    if own_bills is not None:
        builder.add_slice("stub")
        builder.add_fact("own_bills", 10, lambda state: own_bills)
    return builder.build()


def _started(kernel: Kernel, *, gift_done: bool = True) -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 30000}))
    actions: list[Any] = [
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        AvatarChoiceAction(type="avatar_choice", look="look-2"),
    ]
    if gift_done:
        actions.append(GiftChoiceAction(type="gift_choice", option=0))
    for action in actions:
        state = apply(state, action, content_set(), SEED, kernel)
    return state


def _with_costs(state: Any, month: int, *costs: RecurringCost) -> Any:
    life = section(state, LifeSection)
    state = with_section(state, life.model_copy(update={"costs": list(costs)}))
    core = section(state, GameCore)
    return with_section(state, core.model_copy(update={"current_month": month}))


def _cost(
    cause: str = "choice:2", binding: int = 0, from_month: int = 6, stopped: int | None = None
) -> RecurringCost:
    return RecurringCost(
        amount=139,
        card_payable=False,
        binding_months=binding,
        cause=cause,
        from_month=from_month,
        stopped_month=stopped,
    )


def _stop(kernel: Kernel, state: Any, cost: str = "choice:2") -> Any:
    return apply(state, StopCostAction(type="stop_cost", cost=cost), content_set(), SEED, kernel)


def _refusal(kernel: Kernel, state: Any, cost: str = "choice:2") -> str:
    with pytest.raises(ActionRefused) as refused:
        _stop(kernel, state, cost)
    return refused.value.code


def test_a_free_cost_stops_in_the_open_month() -> None:
    kernel = _kernel()
    state = _with_costs(_started(kernel), 8, _cost())
    after = _stop(kernel, state)
    assert section(after, LifeSection).costs == [_cost(stopped=8)]
    # A stop is no choice: nothing is recorded.
    assert section(after, ChoicesSection) == section(state, ChoicesSection)


@pytest.mark.parametrize(("month", "stopped"), [(16, False), (17, True)])
def test_a_bound_cost_stops_only_in_the_last_month_of_its_binding(
    month: int, stopped: bool
) -> None:
    kernel = _kernel()
    state = _with_costs(_started(kernel), month, _cost(binding=12))
    if stopped:
        assert section(_stop(kernel, state), LifeSection).costs[0].stopped_month == month
    else:
        assert _refusal(kernel, state) == "cost_bound"


@pytest.mark.parametrize("cost", ["choice:9", "system:mobile", ""])
def test_a_cost_that_isnt_running_is_refused(cost: str) -> None:
    kernel = _kernel()
    state = _with_costs(_started(kernel), 8, _cost())
    assert _refusal(kernel, state, cost) == "cost_not_running"


def test_a_cost_cant_be_stopped_in_the_month_it_was_picked() -> None:
    # Picked in month 8, so charged from 9; with no binding its first stop month is 8, but
    # it isn't running yet, so it can't be stopped before it is charged once.
    kernel = _kernel()
    state = _with_costs(_started(kernel), 8, _cost(from_month=9))
    assert _refusal(kernel, state) == "cost_not_running"
    next_month = _with_costs(state, 9, _cost(from_month=9))
    assert section(_stop(kernel, next_month), LifeSection).costs[0].stopped_month == 9


def test_a_cost_stopped_once_cant_be_stopped_again() -> None:
    kernel = _kernel()
    state = _stop(kernel, _with_costs(_started(kernel), 8, _cost()))
    assert _refusal(kernel, state) == "cost_not_running"


def test_the_stop_is_the_wrong_step_during_setup() -> None:
    kernel = _kernel()
    state = _with_costs(_started(kernel, gift_done=False), 1, _cost(from_month=1))
    # `wrong_step` comes before the cost is even looked at.
    assert _refusal(kernel, state, "choice:9") == "wrong_step"


@pytest.mark.parametrize("body", [{"type": "stop_cost"}, {"type": "stop_cost", "cost": None}])
def test_a_stop_needs_a_cost(body: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        StopCostAction.model_validate(body)


def test_the_stop_starts_next_month() -> None:
    assert "stop_cost" in _kernel().next_month_actions


def test_the_facts_list_every_cost_and_sum_the_running_ones() -> None:
    kernel = _kernel()
    state = _with_costs(
        _started(kernel), 10, _cost(), _cost(cause="choice:3", from_month=4, stopped=8)
    )
    facts = merged_facts(state, kernel)
    assert facts["everyday_costs"] == (
        EverydayCost(id="choice:2", amount=139, card_payable=False, binding_months=0, from_month=6),
        EverydayCost(
            id="choice:3",
            amount=139,
            card_payable=False,
            binding_months=0,
            from_month=4,
            stopped_month=8,
        ),
    )
    assert facts["fixed_costs"] == 139


def test_a_cost_from_before_3_3_loads_as_running() -> None:
    stored = {
        "amount": 139,
        "card_payable": False,
        "binding_months": 0,
        "cause": "choice:2",
        "from_month": 3,
    }
    assert RecurringCost.model_validate(stored).stopped_month is None


def test_an_option_cost_becomes_an_everyday_cost_from_next_month() -> None:
    kernel = _kernel()
    state = with_event(_started(kernel), "E-001")
    state = apply(
        state, EventChoiceAction(type="event_choice", option=0), content_set(), SEED, kernel
    )
    (cost,) = merged_facts(state, kernel)["everyday_costs"]  # type: ignore[misc]
    month = section(state, GameCore).current_month
    assert (cost.id, cost.amount, cost.from_month) == ("choice:2", 139, month + 1)


def test_the_events_fixed_fact_adds_the_bills_from_18() -> None:
    kernel = _kernel(own_bills=537)
    state = _with_costs(_started(kernel), 40, _cost())
    result = view(
        with_event(state, "E-004"),
        content_set(),
        kernel,
        nickname="Ola",
        start_versions=("v1", "v1"),
    )
    assert result.event is not None
    fixed = result.event.facts[3]
    assert (fixed.key, fixed.amount) == ("fixed", -(139 + 537))
