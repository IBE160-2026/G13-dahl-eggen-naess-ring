"""The Epic 2 seed scenarios (Story 2.9, AD-20, AD-21 «CLI, jobs, seeds»). Pure.

`python -m app.cli seed` makes one user per scenario by scripted play from month 1
through the one pipeline (AD-4), never by writing state. There are two sets:

- **CI users** (`ci-*`) replay stored choices on `config/test-v1` + `library/test-v1`,
  so their states are exact: every target must equal. `dump-view-fixtures` writes their
  player views for the Vitest fixtures, so a content PR on a play library never moves
  one.
- **Examiner users** play a rule, `careful_option` (D5 in the Epic 4 retro, #368), on the
  newest library, so they follow content PRs; their targets are ranges, and a miss warns
  while that library is unfrozen and fails once it is frozen (AD-7).

A rule is a pure function of the player view, so later stories add their users the
same way: 7.1 one that keeps a wage until 18, 7.7 one that lets the money run out, 10.5
one per ending. `seed_facts` reads the facts every target names from a user's state and
view.
"""

from typing import Any

from pydantic import BaseModel

from app.shared.engine.content_model import FULL_TIME_JOB, JOB_OPTIONS, LifeGoal
from app.shared.engine.kernel import SeedRule, SeedScenario
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.state import GameCore, section

# The CI users' starter set (AD-14): pinned by the start override.
CI_LIBRARY = "test-v1"
CI_GOAL: LifeGoal = "save_big"
# «Lilla genser», as the hand-written fixtures had it.
CI_LOOK = "look-4"
# «Spar halvparten, bruk resten»: it leaves the current account at 0 and 9 500 kr in
# savings. Since Story 3.4 savings pay for an option the current account can't (FR-45), so
# April's repair is pickable from savings, not locked.
CI_GIFT_OPTION = 1
# The CI users' seed, picked so that April draws an event with a paid option (locked
# before Story 3.4, pickable from savings since).
CI_SEED = 28
# The examiner users' seed.
EXAMINER_SEED = 20_261_207


def start(library_version: str = CI_LIBRARY, life_goal: LifeGoal = CI_GOAL) -> dict[str, Any]:
    return {"type": "start", "life_goal": life_goal, "library_version": library_version}


def look(look_id: str = CI_LOOK) -> dict[str, Any]:
    return {"type": "avatar_choice", "look": look_id}


def gift(option: int = CI_GIFT_OPTION) -> dict[str, Any]:
    return {"type": "gift_choice", "option": option}


def choose(option: int) -> dict[str, Any]:
    """An event choice: the option's index in the month's event."""
    return {"type": "event_choice", "option": option}


def continues(n: int) -> tuple[dict[str, Any], ...]:
    """`n` continues; the seed CLI fills in each one's `plan_version` from the view."""
    return tuple({"type": "continue", "plan_version": 0} for _ in range(n))


# Story 7.7: a crisis step answered by ignoring the crisis (no money moves).
IGNORE_CRISIS: dict[str, Any] = {"type": "crisis_choice", "option": "ignore"}


def ignoring_crises(
    actions: tuple[dict[str, Any], ...], month: int, crisis_months: tuple[int, ...]
) -> tuple[dict[str, Any], ...]:
    """`actions` from open month `month`, with the crisis ignored after each continue that
    opens one of `crisis_months` (Story 7.7: continue is refused while a crisis is open)."""
    out: list[dict[str, Any]] = []
    for action in actions:
        out.append(action)
        if action["type"] == "continue":
            month += 1
            if month in crisis_months:
                out.append(IGNORE_CRISIS)
    return tuple(out)


def first_free_option(goal: LifeGoal, until_month: int) -> SeedRule:
    """The examiner rule: from the view alone, the first thing a player could do.

    Before the start, a start with the library the view shows; then the first look, the
    first gift option shown, the first option of the month's event that isn't locked,
    a crisis ignored (Story 7.7), and `continue`. It stops (None) once the open month is
    `until_month` with nothing pending, or the life isn't active. An event with every
    option locked is an error.
    """

    def rule(view: BaseModel) -> dict[str, Any] | None:
        shown: Any = view
        if shown.status == "none":
            return start(shown.start.library_version, goal)
        # A crisis open in the last month is ignored first, so the life stops with nothing
        # pending (Story 7.7).
        if shown.status == "active" and shown.pending == "crisis_step":
            return IGNORE_CRISIS
        if shown.status != "active" or shown.calendar.month == until_month:
            return None
        if shown.pending == "setup_avatar":
            return look(shown.avatar.looks[0].id)
        if shown.pending == "setup_gift":
            return gift(shown.gift.options[0].option)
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
            return choose(free[0])
        return {"type": "continue", "plan_version": shown.plan_version}

    return rule


def careful_option(goal: LifeGoal, until_month: int) -> SeedRule:
    """The examiner users' rule (D5 in the Epic 4 retro, #368): `first_free_option`, but
    played as a careful player would, so the lives a sensor opens don't run out of money.

    In an event it picks the first option that isn't locked whose cost the current account
    alone can pay, else the first that costs nothing (FR-17 guarantees one), else the first
    that isn't locked. A monthly cost is compared by one month's amount, the figure the
    option shows, so the rule takes a subscription that fits this month; the replay's
    ranges catch a content change that would tip a life below 0. Savings still cover a
    bill the current account can't (FR-45). Holding no job, it takes the first part-time
    job offered (never the full-time job) before it continues. Everything else is
    `first_free_option`'s.
    """
    first = first_free_option(goal, until_month)

    def rule(view: BaseModel) -> dict[str, Any] | None:
        action = first(view)
        if action is None:
            return None
        shown: Any = view
        if action["type"] == "event_choice":
            options = [o for o in shown.event.options if not o.locked and o.action is None]
            current = next(f.amount for f in shown.event.facts if f.key == "current")
            paid = [o for o in options if -o.amount <= max(current, 0)]
            free = [o for o in options if o.amount >= 0]
            return choose((paid or free or options)[0].option)
        if action["type"] == "continue" and shown.job is not None and shown.job.current is None:
            for offer in shown.job.offers:
                part_time = offer.option in JOB_OPTIONS and offer.option != FULL_TIME_JOB
                if part_time and offer.locked_reason is None:
                    return {"type": "take_job", "option": offer.option}
        return action

    return rule


def seed_facts(state: BaseModel | None, view: BaseModel) -> dict[str, Any]:
    """The facts a target names: `month`, `age`, `status`, `pending`, `balance` (the
    current account in kroner) and `savings` (the savings account in kroner, Story 3.1).
    With no playthrough only `status` and `pending` have a value."""
    shown: Any = view
    if state is None:
        return {
            "month": None,
            "age": None,
            "status": "none",
            "pending": "none",
            "balance": None,
            "savings": None,
        }
    core = section(state, GameCore)
    book = section(state, LedgerSection)
    return {
        "month": core.current_month,
        "age": shown.calendar.age if shown.calendar is not None else None,
        "status": core.status,
        "pending": shown.pending,
        "balance": book.current.amount,
        "savings": book.savings.amount,
    }


# --- the CI set: stored choices on test-v1 -------------------------------------------------

CI_START = (start(),)
CI_GAVE = (*CI_START, look())
CI_RESULTAT = (*CI_GAVE, gift())
# Month 1 continued: a quiet February. The gift's 9 500 kr in savings earned February's
# interest when the month opened: 9 500 × 2,87 % ÷ 12 ≈ 23 kr (rule 2, Story 3.1).
CI_STILLE = (*CI_RESULTAT, *continues(1))
# February and March continued: April's drawn event waits.
CI_HENDELSE = (*CI_STILLE, *continues(2))
CI_HENDELSE_VALGT = (*CI_HENDELSE, choose(1))
# The rest of the life up to month 60's hub: three months to each active month, whose
# drawn event is answered with an option the view doesn't lock (the current account
# stays at 0), until test-v1's events run out after month 28. The draws come from
# `CI_SEED` on test-v1: a draw that moves makes the seed's targets fail.
CI_EVENT_OPTIONS = (1, 1, 0, 2, 0, 0, 2, 0)
# July's and October's events answered, then November and December: the first year end
# (Story 4.1).
CI_AARSSLUTT = (
    *CI_HENDELSE_VALGT,
    *(action for option in CI_EVENT_OPTIONS[:2] for action in (*continues(3), choose(option))),
    *continues(2),
)
# Story 7.7: once savings are empty (month 26) the current account stays below 0, so a
# crisis opens every third month from 27 (the cooldown is 2 months) and in month 60
# (FR-41); the life ignores each one, which moves no money, so the balance is unchanged.
CI_CRISIS_MONTHS = (27, 30, 33, 36, 39, 42, 45, 48, 51, 54, 57, 60)
CI_SISTE = ignoring_crises(
    (
        *CI_HENDELSE_VALGT,
        *(action for option in CI_EVENT_OPTIONS for action in (*continues(3), choose(option))),
        *continues(32),
    ),
    1,
    CI_CRISIS_MONTHS,
)
CI_FERDIG = (*CI_SISTE, *continues(1))
# Issue #579: the crisis e2e's year end in December, fixed by a seed. `ci-siste`'s life to
# month 35 (November at 17), the crises of months 27, 30 and 33 ignored: the band says a
# crisis starts next month, so it opens in December, and the year end follows the crisis
# end's «Fortsett».
CI_KRISE_I_DESEMBER = ignoring_crises(
    (
        *CI_HENDELSE_VALGT,
        *(action for option in CI_EVENT_OPTIONS for action in (*continues(3), choose(option))),
        *continues(7),
    ),
    1,
    CI_CRISIS_MONTHS,
)
# Issue #579: the crisis e2e's year end before the CTA, fixed by a seed. The whole gift
# saved, so savings last longer and the first crisis comes later: at month 36 (December at
# 17) nothing is pending and the band says a crisis starts next month, so Hjem shows the
# year end before the hub, and the crisis opens in January. The options are
# `CI_EVENT_OPTIONS` with the fifth event answered with 1, not 0, found in a replay: with 0 a
# crisis opens before month 36. No crisis opens before month 37, so none is ignored.
CI_KRISE_I_JANUAR = (
    *CI_GAVE,
    gift(0),
    *continues(3),
    choose(1),
    *(action for option in (1, 1, 0, 2, 1, 0, 2, 0) for action in (*continues(3), choose(option))),
    *continues(8),
)
# Issue #427: a boomerang follow-up (Story 5.5) that waits, for the e2e of «Tidligere valg»
# (Story 9.2). After April's event, May to July continued: July draws E-006 «Jonas mangler
# penger», answered by lending him the money (savings pay the 750 kr, FR-45). Then August to
# October continued: E-007 «Jonas gjør opp» arrives as its follow-up in October and waits,
# so the event gate, the result and the +750 kr bank row each name the July choice.
CI_OPPFOLGER = (*CI_HENDELSE_VALGT, *continues(3), choose(0), *continues(3))
# Issue #413: January at 18, when the card's row opens (FR-18, rule 6), for the e2e of the
# card warning (Story 7.6). To month 36 the actions are written out from what
# `ci-slutt-ikke-naadd` (Story 10.5's careful player) recorded on 2026-12-13; they are this
# user's own, so a new recording there doesn't move it, and the targets below pin it: the
# whole gift saved, the part-time job from March, so the card's steady wage holds, and each
# event answered with what the current account can pay. In December all of the savings
# (20 657 kr) move to the current account and 27 500 kr of it, the year's cap, to the BSU
# (rule 9), so the e2e can put the rest in next year's BSU and leave the accounts too little
# for a whole bill (the warning's `couldnt`). No card is taken: each test picks its payment.
CI_KORT = (
    start(),
    look("look-1"),
    gift(0),
    *continues(2),
    {"type": "take_job", "option": "part_time_job"},
    *continues(1),
    choose(1),
    *(action for _ in range(9) for action in (*continues(3), choose(0))),
    *continues(5),
    {"type": "transfer", "source": "savings", "amount": 20_657},
    {"type": "bsu_deposit", "amount": 27_500},
    *continues(1),
)
# Story 3.3: from month 37 the mobile and the ticket are charged, and the monthly costs
# the event options started are charged from the month after each pick, all by FR-45's
# row `always`. Story 3.4: savings cover them as far as they reach, so the current account
# stays at 0 until savings are empty, and only then goes below 0; at month 60 savings are
# 0 (`backend/tests/test_savings_cover.py` replays the run and checks it after every step).
CI_LAST_BALANCE = -55_668

CI_SCENARIOS: tuple[SeedScenario, ...] = (
    SeedScenario(
        name="ci-ny",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        targets={"status": "none", "pending": "none"},
    ),
    SeedScenario(
        name="ci-start",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=CI_START,
        targets={"month": 1, "status": "active", "pending": "setup_avatar", "balance": 19_000},
    ),
    SeedScenario(
        name="ci-gave",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=CI_GAVE,
        targets={"month": 1, "status": "active", "pending": "setup_gift", "balance": 19_000},
    ),
    SeedScenario(
        name="ci-resultat",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=CI_RESULTAT,
        targets={"month": 1, "status": "active", "pending": "none", "balance": 0},
    ),
    SeedScenario(
        name="ci-stille",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=CI_STILLE,
        targets={
            "month": 2,
            "status": "active",
            "pending": "none",
            "balance": 0,
            "savings": 9_523,
        },
    ),
    SeedScenario(
        name="ci-hendelse",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=CI_HENDELSE,
        targets={"month": 4, "status": "active", "pending": "event", "balance": 0},
    ),
    SeedScenario(
        name="ci-hendelse-valgt",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=CI_HENDELSE_VALGT,
        targets={"month": 4, "status": "active", "pending": "none", "balance": 0},
    ),
    SeedScenario(
        name="ci-oppfolger",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=CI_OPPFOLGER,
        targets={
            "month": 10,
            "age": 15,
            "status": "active",
            "pending": "event",
            "balance": 0,
            "savings": 8_951,
        },
    ),
    SeedScenario(
        name="ci-kort",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=CI_KORT,
        targets={
            "month": 37,
            "age": 18,
            "status": "active",
            "pending": "none",
            "balance": 18_181,
            "savings": 0,
        },
    ),
    SeedScenario(
        name="ci-aarsslutt",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=CI_AARSSLUTT,
        targets={"month": 12, "age": 15, "status": "active", "pending": "none", "balance": 0},
    ),
    SeedScenario(
        name="ci-krise-i-desember",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=CI_KRISE_I_DESEMBER,
        targets={
            "month": 35,
            "age": 17,
            "status": "active",
            "pending": "none",
            "balance": -11_680,
            "savings": 0,
        },
    ),
    SeedScenario(
        name="ci-krise-i-januar",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=CI_KRISE_I_JANUAR,
        targets={
            "month": 36,
            "age": 17,
            "status": "active",
            "pending": "none",
            "balance": -358,
            "savings": 0,
        },
    ),
    SeedScenario(
        name="ci-siste",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=CI_SISTE,
        targets={
            "month": 60,
            "age": 19,
            "status": "active",
            "pending": "none",
            "balance": CI_LAST_BALANCE,
        },
    ),
    SeedScenario(
        name="ci-ferdig",
        seed=CI_SEED,
        library_version=CI_LIBRARY,
        actions=CI_FERDIG,
        targets={
            "month": 60,
            "age": 19,
            "status": "completed",
            "pending": "none",
            "balance": CI_LAST_BALANCE,
        },
    ),
)

# --- the examiner set: a rule on the newest library -----------------------------------------

# D5 in the Epic 4 retro (#368): the users play `careful_option`. With `first_free_option`
# (Stories 3.3-3.5) they took every paid option, emptied savings before month 30 and ended
# below 0 (−5 849 kr in month 30 and −63 557 kr in month 60 on 2026-12-11), so a sensor
# opened lives that had run out of money. Now they take the part-time job and pick what the
# current account can pay, so every balance range is 0 or more; FR-45's invariant (below 0
# only with savings at 0) is still checked after every step of the replay
# (`backend/tests/test_savings_cover.py`).

EXAMINER_SCENARIOS: tuple[SeedScenario, ...] = (
    SeedScenario(
        name="midt-i-livet",
        seed=EXAMINER_SEED,
        rule=careful_option("save_big", 30),
        targets={"month": 30, "status": "active", "pending": "none"},
        ranges={"age": (17, 17), "balance": (0, None), "savings": (0, None)},
        nickname="Ola",
    ),
    SeedScenario(
        name="hendelse-venter",
        seed=EXAMINER_SEED,
        rule=careful_option("debt_free", 4),
        targets={"month": 4, "status": "active", "pending": "event"},
        ranges={"age": (15, 15), "balance": (0, None)},
        nickname="Kari",
    ),
    SeedScenario(
        name="siste-maned",
        seed=EXAMINER_SEED,
        rule=careful_option("experience", 60),
        targets={"month": 60, "status": "active", "pending": "none"},
        ranges={"age": (19, 19), "balance": (0, None), "savings": (0, None)},
        nickname="Nora",
    ),
)

SCENARIOS = CI_SCENARIOS + EXAMINER_SCENARIOS
