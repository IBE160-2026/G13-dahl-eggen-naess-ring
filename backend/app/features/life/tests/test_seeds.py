"""The seed scenarios' pure parts (Story 2.9): the examiner rule and the stored lists.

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
