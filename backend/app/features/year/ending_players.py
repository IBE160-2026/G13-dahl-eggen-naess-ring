"""The month-59 seed users, one per ending (Story 10.5, FR-41, NFR-6, AD-20, AD-21).

Eight users wait in month 59 with nothing pending, one per ending in each of Story 2.9's
two seed sets, so an examiner sees every ending without playing a whole life: one
`continue` (and month 60's crisis or event) ends the life. Each is made by scripted play
from month 1 through the one pipeline (`python -m app.cli seed`), never by writing state.

- **The rule**, `toward(ending, until_month)`, is a pure function of the player view. It
  plays as 2.9's careful player (`careful_option`: the part-time job, the event option the
  current account can pay), steered toward one ending:
  - `real_win`: goal `debt_free`, plus every one-off shift on a free evening;
  - `hollow_win`: goal `save_big`, plus low spending, every one-off shift, «yes» to every
    employer offer and «more hours» whenever it can be asked, so the money is there and
    wellbeing isn't;
  - `not_reached`: goal `save_big`, the careful player and nothing more;
  - `loss`: goal `save_big`, the first free option and no job, so the current account is
    below 0 at the end of months 59 and 60.
  Every rule ignores a crisis, answers month 59's event, and stops in month 59 with
  nothing pending.
- **The last months** are played by one documented policy, `play_out`: a crisis ignored,
  an event's first open option, else `continue`, until the life is completed. Pytest
  (`tests/test_ending_players.py`) and Playwright (`frontend/e2e/endings.spec.ts`) use it.
- **CI users** (`ci-slutt-*`) replay stored actions, `seed_actions/<name>.json`, on
  `test-v1` with seed 28, so their targets are exact. The JSON is recorded from the rule,
  never written by hand: `uv run python -m tests.test_ending_players` rewrites it, and the
  test fails when it differs from a fresh recording.
- **Examiner users** play the rule on the newest library with seed 20 261 207; their
  ranges point to the ending (a balance of 0 or more, or below 0 for the loss), never to
  exact kroner, since content PRs move them.

The rules are the slice's own (AD-21: no slice imports another): `careful_option` and
`first_free_option` are copied from `life/seeds.py`, not imported.
"""

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from app.shared.engine.content_model import FULL_TIME_JOB, JOB_OPTIONS, LifeGoal
from app.shared.engine.kernel import SeedRule, SeedScenario

EndingGoal = Literal["real_win", "hollow_win", "not_reached", "loss"]

# Story 2.9's seeds and CI library, so these lives are comparable with the others.
CI_LIBRARY = "test-v1"
CI_SEED = 28
EXAMINER_SEED = 20_261_207
# The month every user stops in, with nothing pending: one continue from month 60.
STOP_MONTH = 59
# Where the CI users' recorded actions live, one JSON file per user.
SEED_ACTIONS = Path(__file__).parent / "seed_actions"
RECORD_COMMAND = "cd backend && uv run python -m tests.test_ending_players"

GOALS: dict[EndingGoal, LifeGoal] = {
    "real_win": "debt_free",
    "hollow_win": "save_big",
    "not_reached": "save_big",
    "loss": "save_big",
}

IGNORE_CRISIS: dict[str, Any] = {"type": "crisis_choice", "option": "ignore"}


def _open_options(shown: Any) -> list[Any]:
    """The month's event options a player can send as `event_choice`: not locked, and with
    no action of their own (Story 7.4's asking family)."""
    return [o for o in shown.event.options if not o.locked and o.action is None]


def _first_open(shown: Any) -> dict[str, Any]:
    options = _open_options(shown)
    if not options:
        raise ValueError(f"every option of event {shown.event.event_id} is locked")
    return {"type": "event_choice", "option": options[0].option}


def _careful_choice(shown: Any) -> dict[str, Any]:
    """`careful_option`'s event choice: the first open option whose cost the current
    account alone can pay, else the first that costs nothing, else the first open one."""
    options = _open_options(shown)
    if not options:
        raise ValueError(f"every option of event {shown.event.event_id} is locked")
    current = next(f.amount for f in shown.event.facts if f.key == "current")
    paid = [o for o in options if -o.amount <= max(current, 0)]
    free = [o for o in options if o.amount >= 0]
    return {"type": "event_choice", "option": (paid or free or options)[0].option}


def _part_time_job(shown: Any) -> dict[str, Any] | None:
    """The first part-time job offered unlocked (never the full-time job), with none held."""
    job = shown.job
    if job is None or job.current is not None:
        return None
    for offer in job.offers:
        part_time = offer.option in JOB_OPTIONS and offer.option != FULL_TIME_JOB
        if part_time and offer.locked_reason is None:
            return {"type": "take_job", "option": offer.option}
    return None


def _one_off_shift(shown: Any) -> dict[str, Any] | None:
    """This month's first one-off shift that can still go on a free evening (Story 6.7). The
    `slot` is spelled out (null: the first free evening), so the stored action equals the
    action log's row."""
    plan = shown.plan
    if plan is None:
        return None
    for shift in plan.shifts:
        if not shift.placed and shift.locked_reason is None:
            return {
                "type": "place_shift",
                "shift": shift.id,
                "slot": None,
                "plan_version": shown.plan_version,
            }
    return None


def _low_spending(shown: Any) -> dict[str, Any] | None:
    """Spending set to low, unless it is low already, picked for next month, or locked."""
    spending = shown.bank.spending if shown.bank is not None else None
    if spending is None or spending.locked_reason is not None:
        return None
    if any(level.level == "low" and (level.current or level.chosen) for level in spending.levels):
        return None
    if any(level.chosen for level in spending.levels):
        return None
    return {"type": "set_spending_level", "level": "low"}


def _more_work(shown: Any) -> dict[str, Any] | None:
    """«Ja takk» to an open employer offer, else «Spør om flere timer» when it can be asked
    (Story 6.6)."""
    job = shown.job
    if job is None or job.current is None:
        return None
    for offer in job.employer_offers:
        if offer.status == "open" and offer.locked_reason is None:
            return {"type": "answer_work_offer", "offer": offer.kind, "answer": "yes"}
    hours = job.hours
    if hours is not None and hours.locked_reason is None and hours.pending_text is None:
        return {"type": "ask_hours", "direction": "more"}
    return None


def toward(ending: EndingGoal, until_month: int = STOP_MONTH) -> SeedRule:
    """The rule that steers a life toward `ending` (see the module docstring), from the view
    alone. Before the start, a start with the library the view shows and the ending's goal;
    then the first look and the first gift option; a crisis ignored; the month's event
    answered (the first open option for the loss, the careful choice otherwise); and in a
    month with nothing pending, the ending's extra steps before `continue`. It stops (None)
    once the open month is `until_month` with nothing pending, or the life isn't active.
    """
    goal = GOALS[ending]

    def rule(view: BaseModel) -> dict[str, Any] | None:
        shown: Any = view
        if shown.status == "none":
            return {
                "type": "start",
                "life_goal": goal,
                "library_version": shown.start.library_version,
            }
        if shown.status != "active":
            return None
        if shown.pending == "crisis_step":
            return IGNORE_CRISIS
        if shown.pending == "setup_avatar":
            return {"type": "avatar_choice", "look": shown.avatar.looks[0].id}
        if shown.pending == "setup_gift":
            return {"type": "gift_choice", "option": shown.gift.options[0].option}
        if shown.pending == "event":
            return _first_open(shown) if ending == "loss" else _careful_choice(shown)
        if shown.calendar.month >= until_month:
            return None
        if ending != "loss":
            steps = [_part_time_job]
            if ending in ("real_win", "hollow_win"):
                steps.append(_one_off_shift)
            if ending == "hollow_win":
                steps += [_low_spending, _more_work]
            for step in steps:
                action = step(shown)
                if action is not None:
                    return action
        return {"type": "continue", "plan_version": shown.plan_version}

    return rule


def play_out(view: BaseModel) -> dict[str, Any] | None:
    """The last months' policy, the same in pytest and Playwright: a crisis ignored, the
    event's first open option, else `continue`; None once the life is completed."""
    shown: Any = view
    if shown.status != "active":
        return None
    if shown.pending == "crisis_step":
        return IGNORE_CRISIS
    if shown.pending == "event":
        return _first_open(shown)
    return {"type": "continue", "plan_version": shown.plan_version}


def stored_actions(name: str) -> tuple[dict[str, Any], ...]:
    """A CI user's recorded actions, `seed_actions/<name>.json`; empty while unrecorded
    (the user then has no life, and `tests/test_ending_players.py` names the command)."""
    path = SEED_ACTIONS / f"{name}.json"
    if not path.exists():
        return ()
    return tuple(json.loads(path.read_text(encoding="utf-8")))


# --- the users -------------------------------------------------------------------------------

# Each ending's user names: (CI user, examiner user, examiner nickname).
USERS: dict[EndingGoal, tuple[str, str, str]] = {
    "real_win": ("ci-slutt-ekte-seier", "slutt-ekte-seier", "Sofie"),
    "hollow_win": ("ci-slutt-hul-seier", "slutt-hul-seier", "Henrik"),
    "not_reached": ("ci-slutt-ikke-naadd", "slutt-ikke-naadd", "Ida"),
    "loss": ("ci-slutt-tap", "slutt-tap", "Lars"),
}

# The CI users' state in month 59 on test-v1 (current account, savings), as the recorded
# actions leave it. A change to the engine or test-v1 that moves one fails the seed.
CI_TARGETS: dict[EndingGoal, tuple[int, int]] = {
    "real_win": (48_720, 21_824),
    "hollow_win": (355_102, 21_824),
    "not_reached": (32_217, 21_824),
    "loss": (-48_195, 0),
}

STOP_TARGETS = {"month": STOP_MONTH, "status": "active", "pending": "none"}


def _ci_scenario(ending: EndingGoal) -> SeedScenario:
    name = USERS[ending][0]
    balance, savings = CI_TARGETS[ending]
    return SeedScenario(
        name=name,
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=stored_actions(name),
        targets={**STOP_TARGETS, "age": 19, "balance": balance, "savings": savings},
    )


def _examiner_scenario(ending: EndingGoal) -> SeedScenario:
    _, name, nickname = USERS[ending]
    money: dict[str, tuple[int | None, int | None]] = (
        {"balance": (None, -1)}
        if ending == "loss"
        else {"balance": (0, None), "savings": (0, None)}
    )
    return SeedScenario(
        name=name,
        seed=EXAMINER_SEED,
        rule=toward(ending),
        targets={**STOP_TARGETS},
        ranges={"age": (19, 19), **money},
        nickname=nickname,
    )


ENDINGS: tuple[EndingGoal, ...] = ("real_win", "hollow_win", "not_reached", "loss")
CI_SCENARIOS = tuple(_ci_scenario(ending) for ending in ENDINGS)
EXAMINER_SCENARIOS = tuple(_examiner_scenario(ending) for ending in ENDINGS)
SCENARIOS: tuple[SeedScenario, ...] = CI_SCENARIOS + EXAMINER_SCENARIOS
