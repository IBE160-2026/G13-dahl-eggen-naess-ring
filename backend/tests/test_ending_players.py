"""The month-59 seed users, one per ending (Story 10.5, FR-41, NFR-6, AD-20).

Each user's life is replayed purely, as `python -m app.cli seed` plays it (`cli._play_seed`)
and as `test_savings_cover.py:_replay` does, with no database: the start pins the user's
seed, library and playthrough id, every action is validated as a game request and applied
on the state stored as JSON, and `plan_version` is the view's. In month 59 the user's
targets and ranges must hold; then `play_out` (`year.ending_players`) plays the last
months, and the stored ending must be the user's. The examiner users are checked on the
newest library, and their rules on `library/test-v1` too, which content PRs never touch.
Only the ending and the goal bands are asserted outside the CI targets: content PRs on
`v1` move the kroner.

The CI users' actions are recorded from the rule (`seed_actions/<name>.json`), and a test
fails when they differ from a fresh recording. To record them again:

    cd backend && uv run python -m tests.test_ending_players
"""

import dataclasses
import json
import uuid
from functools import cache
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import BaseModel, TypeAdapter

from app.cli import seed_library, seed_playthrough_id, target_misses
from app.features.life.seeds import seed_facts
from app.features.year.ending_players import (
    CI_LIBRARY,
    CI_SCENARIOS,
    CI_SEED,
    ENDINGS,
    EXAMINER_SCENARIOS,
    RECORD_COMMAND,
    SEED_ACTIONS,
    STOP_MONTH,
    USERS,
    EndingGoal,
    play_out,
    stored_actions,
    toward,
)
from app.features.year.engine.ending import stored_ending
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import StartAction
from app.shared.engine.content_model import ContentSet
from app.shared.engine.kernel import SeedRule, SeedScenario
from app.shared.engine.pipeline import apply
from app.shared.engine.state import GameCore, load_state, new_state, section
from app.shared.engine.view import view

KERNEL = build_kernel()
# A life is about 180 actions to month 59; more means a rule that never stops.
MAX_ACTIONS = 1_000


@cache
def _content() -> ContentSet:
    return load_content(CONTENT_ROOT, KERNEL.effect_table)


@dataclasses.dataclass
class Life:
    """A replayed life: its last state and view, and the actions as the rule gave them."""

    scenario: SeedScenario
    versions: tuple[str, str]
    state: BaseModel | None = None
    shown: Any = None
    actions: list[dict[str, Any]] = dataclasses.field(default_factory=list)

    def look(self) -> Any:
        return view(
            self.state,
            _content(),
            KERNEL,
            nickname=self.scenario.nickname,
            start_versions=self.versions,
        )

    def act(self, action: dict[str, Any]) -> None:
        """`action` validated as a game request from the view, applied, stored and loaded."""
        filled = dict(action)
        if "plan_version" in filled:
            filled["plan_version"] = self.shown.plan_version
        adapter: TypeAdapter[Any] = TypeAdapter(KERNEL.game_request_type)
        shown = self.shown
        body = adapter.validate_json(
            json.dumps(
                {
                    "request_id": str(uuid.uuid4()),
                    "playthrough_id": str(shown.playthrough_id) if shown.playthrough_id else None,
                    "month": shown.calendar.month if shown.calendar is not None else 1,
                    "action": filled,
                }
            )
        )
        if isinstance(body.action, StartAction):
            self.state = new_state(
                KERNEL,
                playthrough_id=seed_playthrough_id(self.scenario.name),
                config_version=self.versions[1],
                library_version=self.versions[0],
            )
        assert self.state is not None
        state = apply(self.state, body.action, _content(), self.scenario.seed, KERNEL)
        # Stored and loaded as the pipeline does.
        self.state = load_state(KERNEL, state.model_dump(mode="json"))
        self.shown = self.look()
        self.actions.append(action)

    def play(self, rule: SeedRule) -> None:
        """`rule` from the current view until it stops."""
        while (action := rule(self.shown)) is not None:
            assert len(self.actions) < MAX_ACTIONS, f"{self.scenario.name}: the rule never stops"
            self.act(action)


def _life(scenario: SeedScenario) -> Life:
    """The scenario's life to its stop: its rule, or its stored actions."""
    content = _content()
    library = seed_library(scenario, content)
    life = Life(scenario, (library, content.libraries[library].manifest.config))
    life.shown = life.look()
    if scenario.rule is not None:
        life.play(scenario.rule)
    else:
        for action in scenario.actions:
            life.act(action)
    return life


def _ending_of(name: str) -> EndingGoal:
    return next(ending for ending, users in USERS.items() if name in users[:2])


def _played_out(life: Life) -> str | None:
    """`play_out` from the user's stop to the end: the stored ending's kind."""
    life.play(play_out)
    assert life.state is not None
    assert section(life.state, GameCore).status == "completed", life.scenario.name
    ending = stored_ending(life.state)
    return None if ending is None else ending.kind


def _recorded(ending: EndingGoal) -> list[dict[str, Any]]:
    """The CI user's actions as the rule plays them on test-v1 with seed 28, with
    `plan_version` 0 (the seed CLI fills it from the view)."""
    name = USERS[ending][0]
    scenario = SeedScenario(
        name=name, seed=CI_SEED, library_version=CI_LIBRARY, rule=toward(ending)
    )
    actions = _life(scenario).actions
    return [{**a, "plan_version": 0} if "plan_version" in a else a for a in actions]


def _render(actions: list[dict[str, Any]]) -> str:
    """One action per line, as the files are committed."""
    lines = ",\n".join(json.dumps(a, ensure_ascii=False, sort_keys=True) for a in actions)
    return f"[\n{lines}\n]\n"


def test_the_kernel_has_the_eight_users_in_both_sets() -> None:
    names = {s.name: s for s in KERNEL.seed_scenarios if s.owner == "year"}
    assert sorted(names) == sorted(name for users in USERS.values() for name in users[:2])
    for ending in ENDINGS:
        ci, examiner, nickname = USERS[ending]
        assert names[ci].is_ci and names[ci].library_version == CI_LIBRARY
        assert names[ci].actions, f"{ci} has no recorded actions: run {RECORD_COMMAND}"
        assert not names[examiner].is_ci and names[examiner].library_version is None
        assert names[examiner].nickname == nickname


@pytest.mark.parametrize("scenario", CI_SCENARIOS + EXAMINER_SCENARIOS, ids=lambda s: s.name)
def test_each_user_waits_in_month_59_and_plays_out_to_its_ending(scenario: SeedScenario) -> None:
    life = _life(scenario)
    facts = seed_facts(life.state, life.shown)
    misses = target_misses(scenario, facts)
    assert misses == [], f"{scenario.name}: {misses} (CI users: run {RECORD_COMMAND})"
    assert facts["month"] == STOP_MONTH and facts["pending"] == "none"
    expected = _ending_of(scenario.name)
    got = _played_out(life)
    assert got == expected, f"{scenario.name}: ended {got}, expected {expected}"


@pytest.mark.parametrize("scenario", EXAMINER_SCENARIOS, ids=lambda s: s.name)
def test_each_examiner_rule_reaches_its_ending_on_test_content(scenario: SeedScenario) -> None:
    """The examiner users follow the newest library, so a content PR may move them; the same
    rule on `library/test-v1`, which content PRs never touch, must still reach the range and
    the ending, so a broken rule (a view field renamed, a step it doesn't answer) fails."""
    pinned = dataclasses.replace(scenario, library_version=CI_LIBRARY)
    life = _life(pinned)
    assert target_misses(pinned, seed_facts(life.state, life.shown)) == [], scenario.name
    expected = _ending_of(scenario.name)
    got = _played_out(life)
    assert got == expected, f"{scenario.name} on test-v1: ended {got}, expected {expected}"


@pytest.mark.parametrize("ending", ENDINGS)
def test_the_ci_actions_equal_a_fresh_recording(ending: EndingGoal) -> None:
    name = USERS[ending][0]
    path = SEED_ACTIONS / f"{name}.json"
    assert path.exists(), f"{path.name} is missing: run {RECORD_COMMAND}"
    recorded = _recorded(ending)
    assert path.read_text(encoding="utf-8") == _render(recorded), (
        f"{path.name} differs from the rule's play on test-v1: run {RECORD_COMMAND}"
    )
    assert list(stored_actions(name)) == recorded


def test_play_out_ignores_a_crisis_answers_an_event_and_continues() -> None:
    def shown(**fields: Any) -> Any:
        return SimpleNamespace(
            **{"status": "active", "pending": "none", "plan_version": 3, **fields}
        )

    event = SimpleNamespace(
        event_id="E-1",
        options=[
            SimpleNamespace(option=0, locked=True, action=None),
            SimpleNamespace(option=1, locked=False, action="ask_family"),
            SimpleNamespace(option=2, locked=False, action=None),
        ],
    )
    assert play_out(shown(pending="crisis_step")) == {"type": "crisis_choice", "option": "ignore"}
    assert play_out(shown(pending="event", event=event)) == {"type": "event_choice", "option": 2}
    assert play_out(shown()) == {"type": "continue", "plan_version": 3}
    assert play_out(shown(status="completed")) is None


if __name__ == "__main__":
    SEED_ACTIONS.mkdir(exist_ok=True)
    for goal in ENDINGS:
        target = SEED_ACTIONS / f"{USERS[goal][0]}.json"
        recorded = _recorded(goal)
        target.write_text(_render(recorded), encoding="utf-8", newline="\n")
        # The month-59 state the recording leaves, for `CI_TARGETS` in ending_players.py.
        name = USERS[goal][0]
        ci = SeedScenario(
            name=name,
            seed=CI_SEED,
            library_version=CI_LIBRARY,
            actions=tuple(json.loads(target.read_text(encoding="utf-8"))),
        )
        life = _life(ci)
        facts = seed_facts(life.state, life.shown)
        print(
            f"wrote {target.name}: {len(recorded)} actions; CI_TARGETS[{goal!r}] = "
            f"({facts['balance']}, {facts['savings']})"
        )
