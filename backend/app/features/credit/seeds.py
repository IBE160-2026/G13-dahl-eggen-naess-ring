"""The `credit` slice's seed user (Story 7.1, NFR-6, AD-21 «CLI, jobs, seeds»). Pure.

«nesten-18» is an examiner user: it plays a rule on the newest library, as Story 2.9's
examiner users do (the first thing a player could do: the first look, the first gift
option, the first event option that isn't locked, then continue), but takes the
part-time job as soon as the job view offers it and keeps it, so every month from 4 pays
a wage. It stops at month 36, December of the year it turns 17: one continue from 18
with a steady wage (rule 8), the card's row open (month 37) and no card yet.
`tests/test_seed.py` asserts its targets in CI, and the pure replay
(`tests/test_savings_cover.py`) checks them with no database; `credit`'s tests play it on
and take the card in month 37. The rule is the slice's own (AD-21: no slice imports
another), and it reads only the player view.

«i-gjeld» (Story 7.7, nickname «Jonas») is an examiner user who plays into a crisis: the
first thing a player could do, but the pengegave is spent (the last gift option) and no job
is taken, so the costs from 18 push the current account below 0. It stops at the first open
month whose band says a crisis starts next month (`crisis.check.status == "now"`) with
nothing pending: one continue from rule 8's crisis month (FR-32b). Should a crisis open
before that (a due month the rule continues into), it is ignored, as a player who looks
away would.
"""

from typing import Any

from pydantic import BaseModel

from app.shared.engine.content_model import LifeGoal
from app.shared.engine.kernel import SeedRule, SeedScenario

# The examiner users' seed (Story 2.9's, so the lives are comparable).
EXAMINER_SEED = 20_261_207
# The month the user stops in: December, 17 years old.
STOP_MONTH = 36
PART_TIME_JOB = "part_time_job"


def into_debt(goal: LifeGoal) -> SeedRule:
    """«i-gjeld»'s rule (Story 7.7): the first thing a player could do, the last gift option
    (the pengegave spent), no job; it stops (None) at the first open month whose band says
    `now` with nothing pending, or once the life isn't active."""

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
        if shown.pending == "setup_avatar":
            return {"type": "avatar_choice", "look": shown.avatar.looks[0].id}
        if shown.pending == "setup_gift":
            return {"type": "gift_choice", "option": shown.gift.options[-1].option}
        if shown.pending == "crisis_step":
            return {"type": "crisis_choice", "option": "ignore"}
        if shown.pending == "event":
            free = [
                option.option
                for option in shown.event.options
                if not option.locked and option.action is None
            ]
            if not free:
                raise ValueError(f"every option of event {shown.event.event_id} is locked")
            return {"type": "event_choice", "option": free[0]}
        check = shown.crisis.check if shown.crisis is not None else None
        if shown.pending == "none" and check is not None and check.status == "now":
            return None
        return {"type": "continue", "plan_version": shown.plan_version}

    return rule


def keeps_a_job(goal: LifeGoal, until_month: int) -> SeedRule:
    """The first thing a player could do, but the part-time job is taken when the job view
    offers it unlocked and no job is held (FR-47), and a crisis is ignored (Story 7.7). It
    stops (None) once the open month is `until_month` with nothing pending, or the life isn't
    active."""

    def rule(view: BaseModel) -> dict[str, Any] | None:
        shown: Any = view
        if shown.status == "none":
            return {
                "type": "start",
                "life_goal": goal,
                "library_version": shown.start.library_version,
            }
        # A crisis (Story 7.7) is ignored, also one open in the last month, so the life
        # stops with nothing pending (as `life`'s examiner rule).
        if shown.status == "active" and shown.pending == "crisis_step":
            return {"type": "crisis_choice", "option": "ignore"}
        if shown.status != "active" or shown.calendar.month == until_month:
            return None
        if shown.pending == "setup_avatar":
            return {"type": "avatar_choice", "look": shown.avatar.looks[0].id}
        if shown.pending == "setup_gift":
            return {"type": "gift_choice", "option": shown.gift.options[0].option}
        if shown.pending == "event":
            free = [
                option.option
                for option in shown.event.options
                # Story 7.4: an option with its own action (asking family) is never
                # sent as `event_choice`.
                if not option.locked and option.action is None
            ]
            if not free:
                raise ValueError(f"every option of event {shown.event.event_id} is locked")
            return {"type": "event_choice", "option": free[0]}
        job = shown.job
        if (
            job is not None
            and job.current is None
            and any(
                offer.option == PART_TIME_JOB and offer.locked_reason is None
                for offer in job.offers
            )
        ):
            return {"type": "take_job", "option": PART_TIME_JOB}
        return {"type": "continue", "plan_version": shown.plan_version}

    return rule


SCENARIOS: tuple[SeedScenario, ...] = (
    SeedScenario(
        name="nesten-18",
        seed=EXAMINER_SEED,
        rule=keeps_a_job("save_big", STOP_MONTH),
        targets={"month": STOP_MONTH, "status": "active", "pending": "none"},
        ranges={"age": (17, 17), "balance": (None, None), "savings": (0, None)},
        nickname="Emil",
    ),
    # Story 7.7: one continue from a crisis month, below 0.
    SeedScenario(
        name="i-gjeld",
        seed=EXAMINER_SEED,
        rule=into_debt("save_big"),
        targets={"status": "active", "pending": "none"},
        ranges={"age": (15, 19), "balance": (None, -1)},
        nickname="Jonas",
    ),
)
