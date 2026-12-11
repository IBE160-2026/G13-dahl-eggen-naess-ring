"""The seed scenarios' pure parts (Story 2.9): the examiner rules and the stored lists.

The rule reads the player view only, so these tests hand it view-shaped namespaces; the
seed-state check (`backend/tests/test_seed.py`) plays every scenario through the pipeline.
"""

from types import SimpleNamespace
from typing import Any

import pytest

from app.features.life.seeds import (
    CI_FERDIG,
    CI_SCENARIOS,
    CI_SISTE,
    EXAMINER_SCENARIOS,
    careful_option,
    continues,
    first_free_option,
)


def _view(**fields: Any) -> Any:
    base: dict[str, Any] = {
        "status": "active",
        "pending": "none",
        "plan_version": 3,
        "calendar": SimpleNamespace(month=2),
        "start": None,
        "avatar": None,
        "gift": None,
        "event": None,
        "job": None,
    }
    return SimpleNamespace(**(base | fields))


def _option(option: int, locked: bool) -> Any:
    return SimpleNamespace(option=option, locked=locked, action=None)


RULE = first_free_option("debt_free", 4)


def test_the_rule_starts_with_the_library_the_view_shows() -> None:
    shown = _view(status="none", calendar=None, start=SimpleNamespace(library_version="v7"))
    assert RULE(shown) == {"type": "start", "life_goal": "debt_free", "library_version": "v7"}


def test_the_rule_takes_the_first_look_and_the_first_gift_option() -> None:
    looks = SimpleNamespace(looks=[SimpleNamespace(id="look-2"), SimpleNamespace(id="look-5")])
    assert RULE(_view(pending="setup_avatar", avatar=looks)) == {
        "type": "avatar_choice",
        "look": "look-2",
    }
    gift = SimpleNamespace(options=[_option(3, False), _option(0, False)])
    assert RULE(_view(pending="setup_gift", gift=gift)) == {"type": "gift_choice", "option": 3}


def test_the_rule_takes_the_first_option_that_isnt_locked() -> None:
    event = SimpleNamespace(event_id="E-1", options=[_option(0, True), _option(1, False)])
    assert RULE(_view(pending="event", event=event)) == {"type": "event_choice", "option": 1}


def test_an_event_with_every_option_locked_is_an_error() -> None:
    event = SimpleNamespace(event_id="E-1", options=[_option(0, True)])
    with pytest.raises(ValueError, match="E-1"):
        RULE(_view(pending="event", event=event))


def test_the_rule_continues_with_the_views_plan_version() -> None:
    assert RULE(_view()) == {"type": "continue", "plan_version": 3}


def test_the_rule_stops_at_its_month_and_when_the_life_isnt_active() -> None:
    event = SimpleNamespace(event_id="E-1", options=[_option(0, False)])
    assert RULE(_view(pending="event", event=event, calendar=SimpleNamespace(month=4))) is None
    assert RULE(_view(status="completed")) is None


def test_the_stored_lists_reach_month_60_and_its_end() -> None:
    assert continues(2) == ({"type": "continue", "plan_version": 0},) * 2
    # The start opens month 1, and each continue opens the next month.
    assert sum(1 for action in CI_SISTE if action["type"] == "continue") == 59
    assert CI_FERDIG == (*CI_SISTE, {"type": "continue", "plan_version": 0})


def test_the_ci_users_play_test_v1_and_the_examiner_users_a_rule() -> None:
    for scenario in CI_SCENARIOS:
        assert scenario.library_version == "test-v1" and scenario.is_ci
        assert scenario.nickname == "Mak"
        if scenario.actions:
            assert scenario.actions[0]["library_version"] == "test-v1"
    for scenario in EXAMINER_SCENARIOS:
        assert scenario.library_version is None and not scenario.is_ci


# --- the examiner users' rule (D5 in the Epic 4 retro, #368) -------------------------------

CAREFUL = careful_option("save_big", 30)


def _paid(option: int, amount: int, locked: bool = False, action: str | None = None) -> Any:
    return SimpleNamespace(option=option, amount=amount, locked=locked, action=action)


def _event(current: int, *options: Any) -> Any:
    facts = [
        SimpleNamespace(key="current", amount=current),
        SimpleNamespace(key="savings", amount=9),
    ]
    return SimpleNamespace(event_id="E-1", options=list(options), facts=facts)


def test_careful_picks_the_first_option_the_current_account_can_pay() -> None:
    event = _event(1000, _paid(0, -3584), _paid(1, -1000), _paid(2, 0))
    assert CAREFUL(_view(pending="event", event=event)) == {"type": "event_choice", "option": 1}


def test_careful_skips_locked_options_and_options_with_their_own_action() -> None:
    event = _event(
        5000, _paid(0, -100, locked=True), _paid(1, 0, action="ask_family"), _paid(2, 50)
    )
    assert CAREFUL(_view(pending="event", event=event)) == {"type": "event_choice", "option": 2}


def test_careful_falls_back_to_the_first_free_option_then_the_first_open_one() -> None:
    # Savings never count: with the current account at 0 only a free option is paid.
    free = _event(0, _paid(0, -2500), _paid(1, 0))
    assert CAREFUL(_view(pending="event", event=free)) == {"type": "event_choice", "option": 1}
    # Below 0, nothing costs too little; with no free option, the first that isn't locked.
    none = _event(-200, _paid(0, -2500), _paid(1, -100))
    assert CAREFUL(_view(pending="event", event=none)) == {"type": "event_choice", "option": 0}


def _offer(option: str, locked_reason: str | None = None) -> Any:
    return SimpleNamespace(option=option, locked_reason=locked_reason)


def test_careful_takes_the_first_part_time_job_when_it_holds_none() -> None:
    offers = [_offer("full_time_job"), _offer("summer_job"), _offer("part_time_job_after_school")]
    job = SimpleNamespace(current=None, offers=offers)
    assert CAREFUL(_view(job=job)) == {"type": "take_job", "option": "part_time_job_after_school"}


def test_careful_continues_with_a_job_or_no_part_time_job_to_take() -> None:
    # A job held: an open part-time offer is never taken again.
    held = SimpleNamespace(
        current=SimpleNamespace(option="part_time_job"), offers=[_offer("part_time_job")]
    )
    assert CAREFUL(_view(job=held)) == {"type": "continue", "plan_version": 3}
    locked = SimpleNamespace(current=None, offers=[_offer("part_time_job", "Ikke ennå")])
    assert CAREFUL(_view(job=locked)) == {"type": "continue", "plan_version": 3}


def test_careful_starts_and_stops_as_the_first_free_option_rule() -> None:
    shown = _view(status="none", calendar=None, start=SimpleNamespace(library_version="v7"))
    assert CAREFUL(shown) == {"type": "start", "life_goal": "save_big", "library_version": "v7"}
    assert CAREFUL(_view(calendar=SimpleNamespace(month=30))) is None


def test_the_examiner_users_play_the_careful_rule_and_never_end_below_0() -> None:
    for scenario in EXAMINER_SCENARIOS:
        assert scenario.ranges["balance"] == (0, None), scenario.name
