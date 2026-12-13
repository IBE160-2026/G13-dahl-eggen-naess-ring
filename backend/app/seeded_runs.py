"""The content check's seeded runs (FR-58, FR-9b, Story 8.11, AD-7, AD-21).

Each run plays a whole life on a candidate (play) library, purely and in memory: a new
state, then `pipeline.apply` and `view` after every action, as `persistence/game.py`
does, with no database. A policy (`Policy`) reads only the player view, the way the seed
rules do (`life/seeds.py`), so this module imports `shared` and no slice; the kernel comes
from `cli.py`'s `registry.build_kernel()`, the composition root (AD-21). It isn't in
`shared/content`: only the item check lives there, and the runs need every slice's
registrations.

The runs are deterministic: fixed seeds, and each random choice from
`random.Random(f"{seed}:{run}")` here in the shell, never in an engine. Each run of the
catalogue but the random and same-seed pairs (which keep their fixed seeds) has its own
seed (#455): the first seed, searched from a start derived from the run's name
(`run_seed_from`, SHA-256), whose pengegave is `pengegave_min`, so example 20's NOK 10,000
gift holds in every run while the month draws (`draw_index(seed, month, key)`) differ from
run to run. One shared seed put every run on the same draw index month after month, so
some events were met in most runs and others almost never. Goal 1 and goal 3 of a run
share the seed (the same name). A run whose seed search fails is stopped with the reason;
the others still play. A run that raises
(a policy action refused, or a `pending` no policy answers) is caught: the gates that read it
report «the run stopped» and the check goes on. Story 7.7: a crisis step is answered by the
policy's `crisis` (careful: the first offered of asking family (until asked), the payment
plan, turning the card off, lowering the spending level, extra shifts, taking a job (not
the NOK 0 run, which has none) and selling the moped, then ignoring; the careless runs
ignore every crisis), and a crisis's end needs no action. At each hub every option the
view shows takeable (the open options, the mopeds, the jobs, the credit card, the consumer
loan) is applied on the side, the run's state unchanged, again whenever the month's
takeable set changes; an open option that makes more options takeable (the licence and the
mopeds) has those probed from the state after it, once per game year. A refusal is FR-48's
open-option failure, recorded once per month and option, and so is a policy's own take the
engine refuses.
A run that needs an action the kernel lacks is `skipped` with the reason, never invented
around the missing action.

The catalogue (FR-9b, worked examples 17b, 20 and 21), per library:

- the reference run (example 20): the pengegave of `pengegave_min` saved, the three summer
  jobs, the part-time job taken in month 19 (from 20), full-time taken in 54 (from 55),
  normal spending, the surplus moved to savings each month, and for goal 3 the experience
  taken in month 56; the second reference run adds the free basic activities and the
  cheapest paid basic one once a month;
- the careless runs a, a2, a3, a4, a5, b, d and e of example 21;
- 4 random-choice pairs and 3 same-seed pairs (first against last unlocked option);
- a NOK 0 run (the gift spent, no job, no saving), runs with 1-4 free activities, run 21c
  (played, and as a set state with each fill, FR-33's report, #440);
- example 17b's money chaser, played (the hollow win must be a win: it must complete and
  reach goal 1);
- the borrower and shift runs (J1 and F3 of the 2026-12-13 retros, #48): a card borrower
  (the card from 18 at the minimum payment, card use on, high spending), the same
  borrower who spends the gift, saves nothing, quits the part-time job in month 40 and
  takes no full-time job, a loan
  borrower (the most over the longest term from 18, high spending) and a shift taker (yes
  to every extra shift, every one-off shift placed). They are in the whole-life gates and
  have their own report (crises, payment plans, debt at 20, shift pay); no gate judges
  their goals.

Weekly hours change only as in play (Story 6.6, FR-47, Rule Set note of 2026-11-23, #117): a
policy with weekly-hours targets asks for more or fewer hours, 2 h at a time, and says yes
to the employer's answer when it brings the hours closer to the target; the answer comes
the month after the ask and applies the month after that. The played money chaser therefore
ramps towards example 17b's hours instead of setting them: its 40 h from month 19 is
reached around month 32, and its 10 h from month 49 isn't reached before the full-time job.
Extra-shift offers are left to lapse, but by the shift taker, which says yes to each and
places every one-off shift the plan view shows placeable (no free evening and rule 10's
monthly cap lock a shift there); a placeable shift the engine refuses is FR-48's failure.

Example 17b's exact hours are set test states (the same note: «the content check computes
the hollow-win run (26c) as a set state, not as a played run»): `set_wellbeing` runs rule
12 alone month by month on the hours set directly, from config's start values, with no
event and no debt, and with each free evening filled by nothing, by activities at config's
effect limits (worked example 26c and d) or by the library's best free basic activities
(FR-33's report). The money chaser (26c) and the boundary runs at 25 h and 26 h come out
at the Rule Set's figures on v1's config: 34/37/29 and 42/46/37 with the three goals'
weights, and 68 and 41, 79 and 52 at the limits. Careless run 21c (example 21) is a set
state too (#440): example 20's hours on low spending, 57 without activities with goal 1's
weights.

Story 7.7 adds a report on the library alone: the crisis events per rule 8 trigger and age
year (below zero 15-19, the card's two triggers 18-19), whether an event of the trigger
covers the year, else the `general` fallback does, else the gap.

Goals 1 and 2 are read from one run with goal 1, since no policy depends on the goal;
goal 3 needs its own run, since only the experience goal is offered the experience.
"""

import hashlib
import random
import re
import uuid
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from itertools import combinations
from typing import Any, Literal

from pydantic import BaseModel, TypeAdapter

from app.shared.content.check import FOLLOW_UPS_PER_RUN_MIN
from app.shared.content.check_runner import (
    CRISIS_TRIGGER_AGES,
    GAME_AGES,
    GateResult,
    RunResults,
    crisis_year_covered,
    make_gate,
)
from app.shared.engine.choices import event_records
from app.shared.engine.content_model import (
    GRUNNSKOLE_LAST,
    ConfigVersion,
    ContentSet,
    DrawnArrival,
    LibraryVersion,
    LifeGoal,
    SpendingLevel,
)
from app.shared.engine.facts import event_flags_set, merged_facts
from app.shared.engine.follow_ups import (
    FollowUpsSection,
    ScheduledFollowUp,
    is_active,
    opener_drawable,
)
from app.shared.engine.goals import (
    DEBT_FREE,
    SAVE_BIG,
    available_money,
    buffer_measure,
    check,
    debt,
    goal_result,
    net_savings,
)
from app.shared.engine.kernel import Kernel
from app.shared.engine.ledger import LedgerSection, system_cause, year_of, year_totals
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.rounding import round_half_up
from app.shared.engine.selection import (
    MessagesSection,
    SelectionSection,
    event_eligible,
    message_eligible,
    seen_events,
)
from app.shared.engine.state import LAST_MONTH, GameCore, age_in_months, new_state, section
from app.shared.engine.view import view
from app.shared.engine.wellbeing import (
    AVERAGE_FROM,
    MonthInputs,
    Rule12Result,
    WellbeingSection,
    average_from_19,
    evenings,
    free_time,
    rule12,
    school_hours,
    score,
)

# The playthrough ids of the runs: uuid5 under it, so a run is the same every time.
RUN_NAMESPACE = uuid.UUID("5eed8011-0000-4000-8000-000000000811")
NICKNAME = "Test"
# A run's seed search starts at a number derived from its name (`run_seed_from`) below
# this bound, so every seed tried stays a non-negative 32-bit integer.
SEED_FROM_BOUND = 2**31 - 1_000
# The seeds of the random-choice pairs (two per pair) and of the same-seed pairs.
RANDOM_PAIR_SEEDS = (
    (20_261_301, 20_261_302),
    (20_261_303, 20_261_304),
    (20_261_305, 20_261_306),
    (20_261_307, 20_261_308),
)
SAME_SEED_SEEDS = (20_261_401, 20_261_402, 20_261_403)
# A life takes a few actions a month; a run still active after this many is stuck.
MAX_ACTIONS = 3_000
# How many seeds a run's seed search tries before it gives up.
SEED_SEARCH_LIMIT = 500

# FR-46b: at most one active month per run with no eligible event.
MONTHS_WITHOUT_EVENT_MAX = 1
# FR-55: at most 2 months a game year with no eligible invitation.
MONTHS_WITHOUT_INVITATION_MAX = 2
# FR-33: a hollow-win run's ending wellbeing stays below 50 (49 shown).
HOLLOW_WIN_MAX = 49
# FR-43: a random-choice pair shares at most two-thirds of its regular events.
SHARED_MAX = Fraction(2, 3)

# The job view's weekly hours, «10 t i uka» or «37,5 t i uka» (`work`'s `WEEKLY_TEXT`), at
# the start of a job's terms and of an hours offer's («12 t i uka fra mars · 2 t mer»).
WEEKLY_HOURS = re.compile(r"^(\d+(?:,\d+)?) t i uka")

GiftChoice = Literal["save_all", "spend"]
EventChoice = Literal["free_first", "first", "last", "random"]
# Story 7.7: a crisis step taken carefully (`CAREFUL_CRISIS`), or every crisis ignored.
CrisisChoice = Literal["careful", "ignore"]
# The careful order: the first of these the step offers, then `ignore`. The payment plan
# comes right after asking family: it solves the missed-minimum trigger at once (rule 8)
# and turns card use off itself; taking a job comes with extra shifts, the two work
# options (one needs a job held, the other none) (J1 of the Epic 7 retro, #48).
CAREFUL_CRISIS = (
    "ask_family",
    "payment_plan",
    "card_off",
    "lower_spending",
    "extra_shifts",
    "take_job",
    "sell",
)
# In `done`, before a one-off shift's id: the engine refused it this month (F3, #48).
SHIFT_TRIED = "shift_tried:"
# How a borrower pays the card's bill (Story 7.1), and answers the card warning (7.6).
CardPaymentMode = Literal["full", "minimum"]
WarningAnswer = Literal["pay_full", "use_off", "nothing"]
GOAL_1: LifeGoal = "save_big"
GOAL_3: LifeGoal = "experience"


class RunStopped(Exception):
    """The run can't go on: a `pending` no policy answers."""


@dataclass(frozen=True)
class Policy:
    """A run's choices, every field explicit (FR-9b). A pure function of the view plays it."""

    # The pengegave: the largest amount saved, or the most spent.
    gift: GiftChoice
    # The summer job in each offer month the job view shows it.
    summer_jobs: bool
    # The month the part-time job is taken (19: it runs from 20), or None for none.
    part_time_month: int | None
    # The month the full-time job is taken (54: it runs from 55), or None for none.
    full_time_month: int | None
    # The spending level by month: (from month, level), the first from month 1; each is set
    # the month before it applies (rule 16).
    spending: tuple[tuple[int, SpendingLevel], ...]
    # The surplus moved to savings at each month's choice step (the `to_savings` max).
    to_savings: bool
    # Free basic activities placed each month, up to this many evenings.
    free_activities: int
    # The cheapest paid basic activity, once a month.
    paid_activity: bool
    # The month the experience is taken when the view shows it available (goal 3), or None.
    experience_month: int | None
    # An event: the first unlocked option with amount 0 (else the first unlocked one), the
    # first or the last unlocked option, or a random unlocked one.
    events: EventChoice
    # The weekly hours wanted by month: (from month, hours, or None for no target), the
    # first entry's month the first with a target. Reached only through hours offers
    # (Story 6.6): () never asks.
    hours: tuple[tuple[int, Decimal | None], ...]
    # A crisis step (Story 7.7): careful, or every crisis ignored.
    crisis: CrisisChoice = "careful"
    # Whether the careful crisis policy takes a job (`take_job`); the NOK 0 run is the
    # player with no job (FR-17's report), so it never does.
    crisis_take_job: bool = True
    # The month the job held is quit (from the next month), or None.
    quit_month: int | None = None
    # The borrower runs (J1 of the Epic 7 retro, #48); every default borrows nothing.
    # The card, taken the first month from this one its offer is open, paid by
    # `card_payment`, with card use turned on the month it is taken; None takes no card.
    card_month: int | None = None
    card_payment: CardPaymentMode = "minimum"
    # The card warning's answer when it is offered, else «Ikke gjør noe nå» (Story 7.6).
    card_warning: WarningAnswer = "nothing"
    # The consumer loan, the most over the longest term, the first month from this one
    # its offer is open while no loan runs (Story 7.3); None takes none.
    loan_month: int | None = None
    # The shift runs (F3 of the Epic 6 retro, #48): yes to each extra-shift offer (Story
    # 6.6), and every one-off shift offered placed while it fits (Story 6.7).
    extra_shifts: bool = False
    one_off_shifts: bool = False

    def level_for(self, month: int) -> SpendingLevel:
        level: SpendingLevel = self.spending[0][1]
        for start, chosen in self.spending:
            if start <= month:
                level = chosen
        return level

    def hours_for(self, month: int) -> Decimal | None:
        """The weekly hours wanted in `month`, or None for no target."""
        wanted: Decimal | None = None
        for start, hours in self.hours:
            if start <= month:
                wanted = hours
        return wanted


REFERENCE = Policy(
    gift="save_all",
    summer_jobs=True,
    part_time_month=19,
    full_time_month=54,
    spending=((1, "normal"),),
    to_savings=True,
    free_activities=0,
    paid_activity=False,
    experience_month=None,
    events="free_first",
    hours=(),
)
SECOND_REFERENCE = replace(REFERENCE, free_activities=4, paid_activity=True)
CARELESS_A = replace(REFERENCE, gift="spend", spending=((1, "high"), (55, "low")), crisis="ignore")
CARELESS: Mapping[str, Policy] = {
    "a": CARELESS_A,
    # Full-time at 40 h: 37.5 h from month 55, then asked up to 39.5 h from 57 and 40 h from 58.
    "a2": replace(CARELESS_A, hours=((57, Decimal(40)),)),
    "a3": replace(CARELESS_A, spending=((1, "high"), (53, "low"))),
    "a4": replace(CARELESS_A, gift="save_all"),
    "a5": replace(CARELESS_A, spending=((1, "high"), (49, "low"))),
    "b": replace(REFERENCE, spending=((1, "high"),), crisis="ignore"),
    "d": replace(
        REFERENCE, gift="spend", part_time_month=None, spending=((1, "low"),), crisis="ignore"
    ),
    "e": replace(
        REFERENCE,
        crisis="ignore",
        gift="spend",
        summer_jobs=False,
        part_time_month=None,
        spending=((1, "normal"), (55, "low")),
    ),
}
RUN_21C = replace(REFERENCE, spending=((1, "low"),))
NOK_0 = replace(
    REFERENCE,
    gift="spend",
    summer_jobs=False,
    part_time_month=None,
    full_time_month=None,
    to_savings=False,
    crisis_take_job=False,
)
EXPERIENCE_MONTH = 56
# Example 17b's money chaser (FR-33): low spending, no summer job, the part-time job from
# month 4 asked up to 12 h, then towards 40 h from month 19 and 10 h from month 49, and the
# full-time job's 37.5 h from month 55 (no target then, so nothing is asked of the
# part-time job it replaces).
MONEY_CHASER = replace(
    REFERENCE,
    summer_jobs=False,
    part_time_month=3,
    spending=((1, "low"),),
    hours=((4, Decimal(12)), (19, Decimal(40)), (49, Decimal(10)), (55, None)),
)
# FR-33 judges a hollow win with each life goal's weights.
GOALS: tuple[LifeGoal, ...] = ("save_big", "debt_free", "experience")
# The borrower and shift runs (J1 and F3 of the 2026-12-13 retros, #48): lives that use
# Epic 7's credit and Epic 6's shifts, so the whole-life gates and reports see them. Each
# is the reference run with high spending plus one thing, but the shift taker, which keeps
# normal spending. The card borrower keeps the card from 18 at the minimum payment with
# card use on (the most likely card player, Epic 7 retro R2); the job-losing card borrower
# does the same but spends the gift, saves nothing, takes no full-time job and quits the
# part-time job in month 40, so it meets crisis months with card debt and a payment plan
# (the retro's set C, UJ-4; with the gift kept and the surplus saved, the debt crossed
# the line only in month 60 on v1, where the plan is hidden); the loan borrower takes
# the most it can borrow over the longest term from 18; the shift taker says yes to every
# extra shift and places every one-off shift.
BORROWER_MONTH = 37
QUIT_MONTH = 40
CARD_BORROWER = replace(REFERENCE, spending=((1, "high"),), card_month=BORROWER_MONTH)
CARD_BORROWER_QUITS = replace(
    CARD_BORROWER, gift="spend", to_savings=False, full_time_month=None, quit_month=QUIT_MONTH
)
LOAN_BORROWER = replace(REFERENCE, spending=((1, "high"),), loan_month=BORROWER_MONTH)
SHIFT_TAKER = replace(REFERENCE, extra_shifts=True, one_off_shifts=True)
EXTRA_RUNS: Mapping[str, Policy] = {
    "card borrower": CARD_BORROWER,
    "card borrower, job quit": CARD_BORROWER_QUITS,
    "loan borrower": LOAN_BORROWER,
    "shift taker": SHIFT_TAKER,
}


def goal_3(policy: Policy) -> Policy:
    """The policy's goal 3 run: the experience taken in month 56 when it's available."""
    return replace(policy, experience_month=EXPERIENCE_MONTH)


@dataclass(frozen=True)
class RunSpec:
    name: str
    goal: LifeGoal
    seed: int
    policy: Policy
    # Why the kernel can't play it yet, or None.
    skipped: str | None = None

    @property
    def key(self) -> str:
        return f"{self.name} (goal {'3' if self.goal == GOAL_3 else '1'})"


@dataclass(frozen=True)
class MonthRecord:
    """What a month held when it opened."""

    month: int
    active: bool
    event: str | None
    invitations: int
    invitation_eligible: bool


@dataclass
class RunRecord:
    spec: RunSpec
    months: list[MonthRecord] = field(default_factory=list)
    # Unseen eligible regular events at each game year's last active month, by age.
    left: dict[int, int] = field(default_factory=dict)
    # Each event met: (month, event id, how many unlocked options have amount 0).
    events_met: list[tuple[int, str, int]] = field(default_factory=list)
    # Each take the engine refused though the view showed it takeable (FR-48).
    refused: list[str] = field(default_factory=list)
    # What the hub probe applied: (month, option, the month's takeable set), and the
    # (game year, open option) whose state after it was probed (FR-48).
    probed: set[tuple[int, str, frozenset[str]]] = field(default_factory=set)
    branched: set[tuple[int, str]] = field(default_factory=set)
    # The jobs, options and spending levels taken, as (month, action type, what).
    taken: list[tuple[int, str, str]] = field(default_factory=list)
    # Each crisis step taken, as (month, option) (J1, #48).
    crisis_steps: list[tuple[int, str]] = field(default_factory=list)
    # One-off shifts the engine refused, as (month, shift, code), and the pay of those
    # placed, summed as each next month's income step pays it (F3, #48).
    shifts_refused: list[tuple[int, str, str]] = field(default_factory=list)
    shift_pay: int = 0
    # The months an extra-shift offer was said yes to (F3, #48).
    extra_shifts_taken: list[int] = field(default_factory=list)
    # Everything booked `in/wage` over the life, one-off shifts included.
    wages: int = 0
    error: str | None = None
    completed: bool = False
    net_savings: int = 0
    buffer: int = 0
    debt: int = 0
    available: int = 0
    goal_1: bool = False
    goal_2: bool = False
    goal_reached: bool = False
    wellbeing: int | None = None
    # The ending wellbeing with each goal's weights (FR-33), from the stored months.
    wellbeing_by_goal: dict[str, int] = field(default_factory=dict)
    ending: str | None = None
    follow_ups: list[ScheduledFollowUp] = field(default_factory=list)
    regular_events: frozenset[str] = frozenset()

    @property
    def played(self) -> bool:
        return self.spec.skipped is None

    @property
    def arrived_follow_ups(self) -> frozenset[str]:
        return frozenset(item.id for item in self.follow_ups if item.status == "arrived")


# --- the policies: pure functions of the view ------------------------------------------------


def _gift_option(policy: Policy, gift: Any) -> int:
    options = gift.options
    if policy.gift == "save_all":
        return max(options, key=lambda o: o.amount).option
    return min(options, key=lambda o: o.amount).option


def _event_option(policy: Policy, event: Any, rng: random.Random) -> int:
    """The option the policy answers with `event_choice`. An option answered by its own
    action (Story 7.4: asking family, `action: "ask_family"`) is never picked: the policies
    are `event_choice` policies, and `event_choice` refuses such an option (Story 8.6)."""
    unlocked = [o for o in event.options if not o.locked and o.action is None]
    if not unlocked:
        raise RunStopped(
            f"no option of event {event.event_id} can be chosen with event_choice "
            "(each is locked or answered by its own action)"
        )
    if policy.events == "first":
        return unlocked[0].option
    if policy.events == "last":
        return unlocked[-1].option
    if policy.events == "random":
        return rng.choice(unlocked).option
    free = [o for o in unlocked if o.amount == 0]
    return (free or unlocked)[0].option


def _job_offer(shown: Any, option: str) -> Any | None:
    job = shown.job
    if job is None:
        return None
    return next((o for o in job.offers if o.option == option and o.locked_reason is None), None)


def _job_wanted(policy: Policy, month: int) -> list[str]:
    wanted = []
    if policy.summer_jobs:
        wanted.append("summer_job")
    if month == policy.part_time_month:
        wanted += ["part_time_job_after_school", "part_time_job"]
    if month == policy.full_time_month:
        wanted.append("full_time_job")
    return wanted


def _weekly(text: str) -> Decimal | None:
    """The weekly hours at the start of a view text, «37,5 t i uka …»; None if none."""
    found = WEEKLY_HOURS.match(text)
    if found is None:
        return None
    try:
        return Decimal(found.group(1).replace(",", "."))
    except InvalidOperation:
        return None


def _closer(new: Decimal, old: Decimal, wanted: Decimal) -> bool:
    return abs(new - wanted) < abs(old - wanted)


def _hours_action(policy: Policy, shown: Any, month: int, done: set[str]) -> dict[str, Any] | None:
    """Story 6.6 as a player does it: say yes to this month's hours offer when it brings
    next month's hours closer to the target (no to one that doesn't), then ask for more or
    fewer when the hours the month after next aren't the target. Reads only the job view."""
    job = getattr(shown, "job", None)
    if not policy.hours or job is None or job.current is None or job.hours is None:
        return None
    now = _weekly(job.current.weekly_text)
    if now is None:
        return None
    offers = [o for o in job.employer_offers if o.kind == "hours" and o.month == month]
    if "hours_answer" not in done:
        done.add("hours_answer")
        offer = next((o for o in offers if o.status == "open" and o.locked_reason is None), None)
        if offer is not None:
            wanted = policy.hours_for(month + 1)
            new = _weekly(offer.terms)
            if wanted is not None and new is not None:
                answer = "yes" if _closer(new, now, wanted) else "no"
                return {"type": "answer_work_offer", "offer": "hours", "answer": answer}
    if "hours_ask" not in done:
        done.add("hours_ask")
        accepted = next((o for o in offers if o.status == "accepted"), None)
        then = _weekly(accepted.terms) if accepted is not None else now
        wanted = policy.hours_for(month + 2)
        if (
            wanted is not None
            and then is not None
            and then != wanted
            and job.hours.pending_text is None
            and job.hours.locked_reason is None
        ):
            return {"type": "ask_hours", "direction": "more" if wanted > then else "fewer"}
    return None


def _shifts_action(policy: Policy, shown: Any, month: int, done: set[str]) -> dict[str, Any] | None:
    """F3 (#48): yes to this month's extra-shift offer (Story 6.6), then each one-off shift
    the plan view shows placeable (`plan.shifts`: not placed, no `locked_reason`, which
    names the turn lock, no free evening or rule 10's monthly cap), in the view's order
    (Story 6.7). A shift the engine refused anyway is marked tried (`SHIFT_TRIED`), and
    the driver records the refusal as FR-48's failure."""
    job = getattr(shown, "job", None)
    if job is None:
        return None
    if policy.extra_shifts and "extra_answer" not in done:
        done.add("extra_answer")
        offer = next(
            (
                o
                for o in job.employer_offers
                if o.kind == "extra_shifts"
                and o.month == month
                and o.status == "open"
                and o.locked_reason is None
            ),
            None,
        )
        if offer is not None:
            return {"type": "answer_work_offer", "offer": "extra_shifts", "answer": "yes"}
    plan = getattr(shown, "plan", None)
    shifts = getattr(plan, "shifts", None) if plan is not None else None
    if policy.one_off_shifts and shifts:
        item = next(
            (
                i
                for i in shifts
                if not i.placed and i.locked_reason is None and f"{SHIFT_TRIED}{i.id}" not in done
            ),
            None,
        )
        if item is not None:
            return {"type": "place_shift", "shift": item.id, "plan_version": shown.plan_version}
    return None


def _credit_action(policy: Policy, shown: Any, month: int, done: set[str]) -> dict[str, Any] | None:
    """J1 (#48): the card from `card_month` when its offer is open, with card use turned
    on the month it is taken; the consumer loan from `loan_month`, the most over the
    longest term, when its offer is open and no loan runs."""
    credit = getattr(shown, "credit", None)
    if credit is None:
        return None
    if policy.card_month is not None and month >= policy.card_month:
        offer = credit.offer
        if "card" not in done and offer is not None and offer.locked_reason is None:
            if any(choice.mode == policy.card_payment for choice in offer.choices):
                done.add("card")
                return {"type": "take_card", "payment": {"mode": policy.card_payment}}
        card = credit.card
        if "card" in done and "card_use" not in done and card is not None:
            done.add("card_use")
            if not card.use.on and card.use.locked_reason is None:
                return {"type": "set_card_use", "on": True}
    loan = credit.loan
    if policy.loan_month is not None and month >= policy.loan_month and "loan" not in done:
        done.add("loan")
        offer = loan.offer if loan is not None else None
        if (
            offer is not None
            and loan.current is None
            and offer.locked_reason is None
            and offer.max is not None
            and offer.terms
        ):
            term = max(t.term for t in offer.terms)
            return {"type": "take_loan", "amount": offer.max, "term": term}
    return None


def _month_action(policy: Policy, shown: Any, month: int, done: set[str]) -> dict[str, Any] | None:
    """The next thing the policy does in the open month, or None when it is done."""
    if "jobs" not in done:
        for option in _job_wanted(policy, month):
            if _job_offer(shown, option) is not None:
                done.add("jobs")
                return {"type": "take_job", "option": option}
        done.add("jobs")
    if month == policy.quit_month and "quit" not in done:
        done.add("quit")
        job = getattr(shown, "job", None)
        if job is not None and job.current is not None and job.current.quit_locked_reason is None:
            return {"type": "quit_job"}
    hours = _hours_action(policy, shown, month, done)
    if hours is not None:
        return hours
    credit = _credit_action(policy, shown, month, done)
    if credit is not None:
        return credit
    if "experience" not in done:
        done.add("experience")
        if month == policy.experience_month:
            offered = next((o for o in shown.phone.options if o.option == "experience"), None)
            if offered is not None and not offered.locked:
                return {"type": "take_option", "option": "experience"}
    if "spending" not in done:
        done.add("spending")
        spending = shown.bank.spending
        wanted = policy.level_for(month + 1)
        current = next(level.level for level in spending.levels if level.current)
        chosen = next((level.level for level in spending.levels if level.chosen), current)
        if spending.locked_reason is None and chosen != wanted:
            return {"type": "set_spending_level", "level": wanted}
    plan = shown.plan
    if plan is not None:
        basic = [a for a in plan.activities if a.invitation is None]
        if policy.paid_activity and "paid" not in done:
            done.add("paid")
            paid = [a for a in basic if a.cost > 0 and not a.placed and a.locked_reason is None]
            if paid:
                cheapest = min(paid, key=lambda a: (a.cost, a.id))
                return _place(shown, cheapest.id)
        placed_free = sum(1 for a in basic if a.cost == 0 and a.placed)
        if placed_free < policy.free_activities and "free" not in done:
            free = [a for a in basic if a.cost == 0 and not a.placed and a.locked_reason is None]
            if free:
                return _place(shown, free[0].id)
            done.add("free")
    shifts = _shifts_action(policy, shown, month, done)
    if shifts is not None:
        return shifts
    if policy.to_savings and "savings" not in done:
        done.add("savings")
        direction = next((d for d in shown.bank.directions if d.id == "to_savings"), None)
        if direction is not None and direction.locked_reason is None and direction.max > 0:
            return {"type": "transfer", "source": "current", "amount": direction.max}
    return None


def _place(shown: Any, activity: str) -> dict[str, Any]:
    return {"type": "place_activity", "activity": activity, "plan_version": shown.plan_version}


def _crisis_option(policy: Policy, step: Any) -> str:
    """The policy's crisis step (Story 7.7): careful takes the first offered of
    `CAREFUL_CRISIS` (asking family only until family has answered, taking a job only
    when `crisis_take_job`), else ignores."""
    if policy.crisis == "careful":
        offered = {option.id: option for option in step.options}
        for wanted in CAREFUL_CRISIS:
            option = offered.get(wanted)
            if option is None or (wanted == "ask_family" and option.note is not None):
                continue
            if wanted == "take_job" and not policy.crisis_take_job:
                continue
            return wanted
    return "ignore"


def _warning_answer(policy: Policy, shown: Any) -> dict[str, Any] | None:
    """The card warning (Story 7.6), open as the month's event with no library event to
    show: `card_warning` when offered, else «Ikke gjør noe nå»; None with no warning."""
    credit = getattr(shown, "credit", None)
    card = getattr(credit, "card", None) if credit is not None else None
    warning = getattr(card, "warning", None) if card is not None else None
    if warning is None:
        return None
    offered = {option.option for option in warning.options}
    answer = policy.card_warning if policy.card_warning in offered else "nothing"
    return {"type": "answer_card_warning", "option": answer}


def next_action(policy: Policy, shown: Any, done: set[str], rng: random.Random) -> dict[str, Any]:
    """The policy's next action on the view `shown`; `done` holds what it did this month."""
    if shown.pending == "setup_avatar":
        return {"type": "avatar_choice", "look": shown.avatar.looks[0].id}
    if shown.pending == "setup_gift":
        return {"type": "gift_choice", "option": _gift_option(policy, shown.gift)}
    if shown.pending == "event" and getattr(shown, "event", None) is None:
        warning = _warning_answer(policy, shown)
        if warning is not None:
            return warning
    if shown.pending == "event":
        return {"type": "event_choice", "option": _event_option(policy, shown.event, rng)}
    if shown.pending == "crisis_step":
        return {"type": "crisis_choice", "option": _crisis_option(policy, shown.crisis.step)}
    if shown.pending != "none":
        raise RunStopped(f"no policy answers pending {shown.pending!r}")
    action = _month_action(policy, shown, shown.calendar.month, done)
    return action or {"type": "continue", "plan_version": shown.plan_version}


# --- the driver ------------------------------------------------------------------------------

TAKES = frozenset({"take_job", "take_option"})
# The actions a record logs, with the field that says what was taken.
LOGGED: Mapping[str, str] = {
    "take_job": "option",
    "take_option": "option",
    "set_spending_level": "level",
    "gift_choice": "option",
    "ask_hours": "direction",
    "answer_work_offer": "answer",
    "take_card": "payment",
    "set_card_use": "on",
    "answer_card_warning": "option",
    "take_loan": "amount",
    "place_shift": "shift",
    "quit_job": "type",
}
# The system cause of a one-off shift's pay (`work`'s income step, Story 6.7).
SHIFT_PAY_CAUSE = system_cause("one_off_shift")


@dataclass(frozen=True)
class Game:
    """What every run of a library plays with."""

    content: ContentSet
    library: LibraryVersion
    kernel: Kernel
    adapter: TypeAdapter[Any]

    @property
    def versions(self) -> tuple[str, str]:
        return self.library.name, self.library.manifest.config

    def show(self, state: BaseModel) -> Any:
        return view(
            state, self.content, self.kernel, nickname=NICKNAME, start_versions=self.versions
        )

    def apply(self, state: BaseModel, action: Mapping[str, Any], seed: int) -> BaseModel:
        return apply(state, self.adapter.validate_python(action), self.content, seed, self.kernel)

    def start(self, name: str, goal: LifeGoal, seed: int) -> BaseModel:
        state = new_state(
            self.kernel,
            playthrough_id=uuid.uuid5(RUN_NAMESPACE, f"{self.library.name}/{name}/{seed}"),
            config_version=self.library.manifest.config,
            library_version=self.library.name,
        )
        start = {"type": "start", "life_goal": goal, "library_version": self.library.name}
        return self.apply(state, start, seed)


def _invitation_eligible(game: Game, state: BaseModel, month: int, flags: frozenset[str]) -> bool:
    """An invitation arrived in `month`, or one that hasn't arrived this game year is
    eligible (`message_eligible`)."""
    arrived = section(state, MessagesSection).arrived
    messages = game.library.messages
    if any(
        m.month == month and m.id in messages and messages[m.id].kind == "invitation"
        for m in arrived
    ):
        return True
    ids = frozenset(m.id for m in arrived)
    this_year = frozenset(m.id for m in arrived if year_of(m.month) == year_of(month))
    return any(
        message.kind == "invitation"
        and isinstance(message.arrival, DrawnArrival)
        and message_eligible(message, month, flags, ids, this_year)
        for message in messages.values()
    )


def _unseen_eligible(game: Game, state: BaseModel, month: int, flags: frozenset[str]) -> int:
    """The regular events still drawable in `month` after its own event (FR-46b)."""
    seen = seen_events(state)
    selected = section(state, SelectionSection).event
    figures = game.content.configs[game.library.manifest.config].figures
    return sum(
        1
        for event in game.library.regular_events
        if not event.is_follow_up
        and opener_drawable(event, month, figures)
        and event_eligible(event, month, flags, seen)
        and (selected is None or selected.id != event.id)
    )


def _last_active_months(game: Game) -> Mapping[int, int]:
    """Each game year's last active month."""
    figures = game.content.configs[game.library.manifest.config].figures
    last: dict[int, int] = {}
    for month in range(1, LAST_MONTH + 1):
        if is_active(figures, month):
            last[year_of(month)] = month
    return last


def _record_month(game: Game, state: BaseModel, record: RunRecord, last: Mapping[int, int]) -> None:
    core = section(state, GameCore)
    if core.status != "active":
        return
    month = core.current_month
    figures = game.content.configs[game.library.manifest.config].figures
    flags = event_flags_set(merged_facts(state, game.kernel))
    selection = section(state, SelectionSection)
    # A crisis takes the month first (FR-46c) and is stored in `crisis`, never as `event`;
    # the month still had its event, so it is no quiet month (FR-46b, #488).
    taken = selection.event or selection.crisis
    event = taken.id if taken is not None and selection.month == month else None
    messages = game.library.messages
    invitations = sum(
        1
        for m in section(state, MessagesSection).arrived
        if m.month == month and m.id in messages and messages[m.id].kind == "invitation"
    )
    record.months.append(
        MonthRecord(
            month=month,
            active=is_active(figures, month),
            event=event,
            invitations=invitations,
            invitation_eligible=_invitation_eligible(game, state, month, flags),
        )
    )
    if last.get(year_of(month)) == month:
        record.left[GAME_AGES[0] + year_of(month)] = _unseen_eligible(game, state, month, flags)


def _record_pay(state: BaseModel, record: RunRecord) -> None:
    """The open month's one-off shift pay (its entries hold only that month's)."""
    if section(state, GameCore).status != "active":
        return
    entries = section(state, LedgerSection).entries
    record.shift_pay += sum(e.amount for e in entries if e.cause == SHIFT_PAY_CAUSE)


def _reached(game: Game, state: BaseModel, goal: LifeGoal) -> bool:
    """Rule 13's check (`goals.check`) for `goal`, whatever goal the run has."""
    facts = {**merged_facts(state, game.kernel), "life_goal": goal}
    result = check(state, facts, game.content.configs[game.library.manifest.config])
    return result is not None and result.reached


def _finish(game: Game, state: BaseModel, record: RunRecord) -> None:
    record.completed = section(state, GameCore).status == "completed"
    record.net_savings = net_savings(state)
    record.buffer = buffer_measure(state)
    record.debt = debt(state)
    record.available = available_money(state)
    # Each game year's `in/wage` through the ledger's one reader of a year's totals.
    record.wages = sum(
        year_totals(state, december).get("in", {}).get("wage", 0)
        for december in range(12, LAST_MONTH + 1, 12)
    )
    record.goal_1 = _reached(game, state, SAVE_BIG)
    record.goal_2 = _reached(game, state, DEBT_FREE)
    result = goal_result(state)
    record.goal_reached = result is not None and result.reached
    record.wellbeing = average_from_19(state)
    config = game.content.configs[game.library.manifest.config]
    months = [m for m in section(state, WellbeingSection).months if m.month >= AVERAGE_FROM]
    if months:
        for goal in GOALS:
            weights = config.figures.wellbeing_weights.value[goal]
            scores = [score(m.stress, m.free_time, m.social, weights) for m in months]
            record.wellbeing_by_goal[goal] = round_half_up(Fraction(sum(scores), len(scores)))
    ending = merged_facts(state, game.kernel)["ending"]
    record.ending = str(ending) if ending is not None else None
    record.follow_ups = list(section(state, FollowUpsSection).items)
    regular = {event.id for event in game.library.regular_events}
    record.regular_events = frozenset(
        r.event_id for r in event_records(state) if r.event_id in regular
    )


def _reason(exc: Exception) -> str:
    if isinstance(exc, ActionRefused):
        return f"{type(exc).__name__} {exc.code}"
    return f"{type(exc).__name__} {exc}"


def _refuse(record: RunRecord, month: int, option: str, code: str) -> None:
    """Record an open-option failure once per month and option (FR-48)."""
    item = f"month {month}: {option} ({code})"
    if item not in record.refused:
        record.refused.append(item)


def _card_payment(offer: Any) -> dict[str, Any]:
    """The first payment choice the card offer shows; a fixed amount at its range's
    minimum."""
    mode = offer.choices[0].mode
    return {"mode": mode, "amount": offer.fixed.min} if mode == "fixed" else {"mode": mode}


def _takeable(shown: Any) -> list[tuple[str, dict[str, Any]]]:
    """Every option the hub `shown` shows takeable, with the action that takes it: the open
    options (`phone.options`), the mopeds (`belongings.moped_offers`), the gift moped
    (`belongings.gift`, Story 8.4), the jobs, the credit card (`credit.offer`, with its
    first payment choice) and the consumer loan (`credit.loan.offer`, Story 7.3: the most
    it offers over its first term; J1, #48)."""
    takes: list[tuple[str, dict[str, Any]]] = []
    phone = getattr(shown, "phone", None)
    if phone is not None:
        takes += [
            (o.option, {"type": "take_option", "option": o.option})
            for o in phone.options
            if not o.locked
        ]
    belongings = getattr(shown, "belongings", None)
    if belongings is not None:
        takes += [
            (f"{o.option} ({o.model})", {"type": "buy_moped", "model": o.model})
            for o in belongings.moped_offers
            if not o.locked
        ]
        gift = getattr(belongings, "gift", None)
        if gift is not None and not gift.locked:
            takes.append(("gift_moped", {"type": "take_gift_moped"}))
    job = getattr(shown, "job", None)
    if job is not None:
        takes += [
            (o.option, {"type": "take_job", "option": o.option})
            for o in job.offers
            if o.locked_reason is None
        ]
    credit = getattr(shown, "credit", None)
    offer = getattr(credit, "offer", None) if credit is not None else None
    if offer is not None and offer.locked_reason is None and offer.choices:
        takes.append(("credit_card", {"type": "take_card", "payment": _card_payment(offer)}))
    loan = getattr(credit, "loan", None) if credit is not None else None
    loan_offer = getattr(loan, "offer", None) if loan is not None else None
    if (
        loan_offer is not None
        and loan_offer.locked_reason is None
        and loan_offer.max is not None
        and loan_offer.terms
    ):
        action = {"type": "take_loan", "amount": loan_offer.max, "term": loan_offer.terms[0].term}
        takes.append(("consumer_loan", action))
    return takes


def _try(
    game: Game, state: BaseModel, action: Mapping[str, Any], seed: int
) -> tuple[BaseModel | None, str | None]:
    """`action` applied on the side: the state after it, or the engine's refusal. Only a
    refusal is FR-48's failure; any other error (a `ValidationError` of an action the
    harness built, an engine error) stops the run, so its gates warn and the check goes
    on, never a false open-option failure."""
    try:
        return game.apply(state, action, seed), None
    except ActionRefused as refused:
        return None, refused.code


def _probe(game: Game, state: BaseModel, shown: Any, seed: int, record: RunRecord) -> None:
    """FR-48 at a hub: apply each option the view shows takeable on the side (`apply` is
    pure, so the run's state is unchanged); a refusal is an open-option failure. Each
    option is probed again whenever the month's takeable set changes. An open option that
    makes other options takeable (the moped licence and the mopeds) has them probed from the
    state after it too, once per game year, so options no policy reaches are tried, unless
    that state has an open step (`pending`), whose answer they would wait for."""
    month = shown.calendar.month
    takes = _takeable(shown)
    offered = frozenset(name for name, _ in takes)
    for name, action in takes:
        key = (month, name, offered)
        if key in record.probed:
            continue
        record.probed.add(key)
        after, refused = _try(game, state, action, seed)
        if refused is not None:
            _refuse(record, month, name, refused)
            continue
        branch = (year_of(month), name)
        if after is None or action["type"] != "take_option" or branch in record.branched:
            continue
        record.branched.add(branch)
        then_shown = game.show(after)
        if then_shown.pending != "none":  # an open step: the options wait for its answer
            continue
        for then, then_action in _takeable(then_shown):
            if then in offered:
                continue
            record.probed.add((month, then, offered))
            _, refused = _try(game, after, then_action, seed)
            if refused is not None:
                _refuse(record, month, f"{then} after {name}", refused)


def play(game: Game, spec: RunSpec) -> RunRecord:
    """One seeded life, every error caught into the record (`the run stopped`)."""
    record = RunRecord(spec)
    if spec.skipped is not None:
        return record
    rng = random.Random(f"{spec.seed}:{spec.name}")
    state: BaseModel | None = None
    try:
        last = _last_active_months(game)
        state = game.start(spec.name, spec.goal, spec.seed)
        _record_month(game, state, record, last)
        done: set[str] = set()
        for _ in range(MAX_ACTIONS):
            if section(state, GameCore).status != "active":
                break
            shown = game.show(state)
            month = shown.calendar.month
            if shown.pending == "none":
                _probe(game, state, shown, spec.seed, record)
            action = next_action(spec.policy, shown, done, rng)
            if action["type"] == "event_choice":
                free = sum(1 for o in shown.event.options if o.amount == 0 and not o.locked)
                record.events_met.append((month, shown.event.event_id, free))
            try:
                state = game.apply(state, action, spec.seed)
            except ActionRefused as refused:
                if action["type"] == "place_shift":
                    # F3: the plan view showed the shift placeable and the engine refused
                    # it: FR-48's failure, and the shift is skipped for the month.
                    record.shifts_refused.append((month, action["shift"], refused.code))
                    done.add(f"{SHIFT_TRIED}{action['shift']}")
                    _refuse(record, month, f"one-off shift {action['shift']}", refused.code)
                    continue
                if action["type"] not in TAKES:
                    raise
                # FR-48: the view showed it takeable and the engine refused it.
                _refuse(record, month, action["option"], refused.code)
                continue
            if action["type"] in LOGGED:
                record.taken.append((month, action["type"], _what(action)))
            if action["type"] == "crisis_choice":
                record.crisis_steps.append((month, action["option"]))
            if action.get("offer") == "extra_shifts" and action.get("answer") == "yes":
                record.extra_shifts_taken.append(month)
            if action["type"] == "continue":
                done = set()
                _record_month(game, state, record, last)
                _record_pay(state, record)
        if section(state, GameCore).status == "active":
            raise RunStopped(f"still active after {MAX_ACTIONS} actions")
        _finish(game, state, record)
    except Exception as exc:  # any error stops this run, never the check (AD-7)
        month = section(state, GameCore).current_month if state is not None else 1
        record.error = f"month {month}: {_reason(exc)}"
    return record


def _what(action: Mapping[str, Any]) -> str:
    """What a logged action took: its `LOGGED` field, a card payment's mode, or a loan's
    amount and term."""
    if action["type"] == "take_card":
        return str(action["payment"]["mode"])
    if action["type"] == "take_loan":
        return f"{action['amount']} over {action['term']} months"
    return str(action[LOGGED[action["type"]]])


def run_seed_from(name: str) -> int:
    """Where the seed search of the run `name` starts: SHA-256 of the name, read as a
    big-endian integer, below `SEED_FROM_BOUND` (#455)."""
    digest = hashlib.sha256(name.encode("utf-8")).digest()
    return int.from_bytes(digest, "big") % SEED_FROM_BOUND


def gift_seed(game: Game, name: str) -> int:
    """The run `name`'s seed: the first from `run_seed_from(name)` whose pengegave is
    `pengegave_min`, read from the gift's view after the start and the look, so example
    20's NOK 10,000 gift holds and every other draw differs from run to run (#455)."""
    figures = game.content.configs[game.library.manifest.config].figures
    low = figures.pengegave_min.value
    start = run_seed_from(name)
    for seed in range(start, start + SEED_SEARCH_LIMIT):
        state = game.start("seed", GOAL_1, seed)
        shown = game.show(state)
        if shown.pending == "setup_avatar":
            state = game.apply(
                state, {"type": "avatar_choice", "look": shown.avatar.looks[0].id}, seed
            )
            shown = game.show(state)
        if shown.gift is not None and shown.gift.amount == low:
            return seed
    raise RunStopped(f"no seed from {start} draws a pengegave of {low}")


# --- the catalogue ---------------------------------------------------------------------------

SLOTS = (1, 2, 3, 4)
HOLLOW_WIN = "hollow win (17b)"
HOLLOW_WIN_KEY = f"{HOLLOW_WIN} (goal 1)"


def catalogue(seeds: Callable[[str], int]) -> list[RunSpec]:
    """Every run of a library (Design notes, Story 8.11). `seeds` gives the seed of each run
    by its name (`gift_seed`, #455), so goal 1 and goal 3 of a run share it; the random and
    same-seed pairs keep `RANDOM_PAIR_SEEDS` and `SAME_SEED_SEEDS`."""

    def spec(name: str, goal: LifeGoal, policy: Policy) -> RunSpec:
        return RunSpec(name, goal, seeds(name), policy)

    runs = [
        spec("reference", GOAL_1, REFERENCE),
        spec("reference", GOAL_3, goal_3(REFERENCE)),
        spec("second reference", GOAL_1, SECOND_REFERENCE),
        spec("second reference", GOAL_3, goal_3(SECOND_REFERENCE)),
    ]
    for name, policy in CARELESS.items():
        runs += [
            spec(f"careless {name}", GOAL_1, policy),
            spec(f"careless {name}", GOAL_3, goal_3(policy)),
        ]
    for index, pair in enumerate(RANDOM_PAIR_SEEDS, start=1):
        for side, pair_seed in zip("ab", pair, strict=True):
            policy = replace(REFERENCE, events="random")
            runs.append(RunSpec(f"random {index}{side}", GOAL_1, pair_seed, policy))
    for index, pair_seed in enumerate(SAME_SEED_SEEDS, start=1):
        runs += [
            RunSpec(
                f"same seed {index} first", GOAL_1, pair_seed, replace(REFERENCE, events="first")
            ),
            RunSpec(
                f"same seed {index} last", GOAL_1, pair_seed, replace(REFERENCE, events="last")
            ),
        ]
    runs.append(spec("NOK 0", GOAL_1, NOK_0))
    runs += [
        spec(f"{slots} slots", GOAL_1, replace(REFERENCE, free_activities=slots)) for slots in SLOTS
    ]
    runs += [
        spec("21c", GOAL_1, RUN_21C),
        spec("21c", GOAL_3, goal_3(RUN_21C)),
        spec(HOLLOW_WIN, GOAL_1, MONEY_CHASER),
    ]
    runs += [spec(name, GOAL_1, policy) for name, policy in EXTRA_RUNS.items()]
    return runs


# --- example 17b as set test states (worked example 26c and d, FR-33) -------------------------

# How a set run fills each month's free evenings: not at all, with activities at config's
# effect limits (26c and d), or with the library's best free basic activities (FR-33).
Fill = Literal["none", "limits", "best_free"]
FILLS: tuple[Fill, ...] = ("none", "limits", "best_free")


@dataclass(frozen=True)
class SetRun:
    """A run whose weekly hours are set month by month, not reached through hours offers
    (Rule Set note of 2026-11-23, #117)."""

    name: str
    # (from month, weekly hours); no job before the first.
    hours: tuple[tuple[int, Decimal], ...]
    spending: SpendingLevel
    # The summer jobs, cut to the monthly cap (example 17b's boundary runs).
    summer_jobs: bool

    def hours_in(self, month: int) -> Decimal:
        weekly = Decimal(0)
        for start, hours in self.hours:
            if start <= month:
                weekly = hours
        return weekly


# Example 17b's money chaser (26c): 12 h from month 4 to 18, 40 h from 19 to 48, 10 h in
# 49-54 and the full-time job's 37.5 h after, low spending, no summer job.
MONEY_CHASER_SET = SetRun(
    "money chaser (26c)",
    (
        (4, Decimal(12)),
        (19, Decimal(40)),
        (49, Decimal(10)),
        (55, Decimal("37.5")),
    ),
    "low",
    summer_jobs=False,
)
# Example 17b's boundary runs (26d): no job before month 19, the same hours to 60, no
# full-time job, the summer jobs cut to the cap.
BOUNDARY_SETS = (
    SetRun("boundary 25 h", ((19, Decimal(25)),), "normal", summer_jobs=True),
    SetRun("boundary 26 h", ((19, Decimal(26)),), "normal", summer_jobs=True),
    SetRun("boundary 25 h, low spending", ((19, Decimal(25)),), "low", summer_jobs=True),
)
# Careless run 21c (worked example 21, FR-33's report, #440): example 20's jobs (the summer
# jobs, part-time 10 h from month 20, full-time 37.5 h from 55) on low spending. Without
# activities 57 with goal 1's weights, as the example says.
RUN_21C_SET = SetRun(
    "21c",
    ((20, Decimal(10)), (55, Decimal("37.5"))),
    "low",
    summer_jobs=True,
)
WEEKS_PER_YEAR = 52
MONTHS_PER_YEAR = 12
JULY = 7


def _monthly_cap(month: int, config: ConfigVersion) -> int:
    """Rule 10's monthly cap: the weekly limit × 52 / 12, rounded down."""
    figures = config.figures
    limit = (
        figures.weekly_hours_limit_school.value
        if month <= GRUNNSKOLE_LAST
        else figures.weekly_hours_limit.value
    )
    return limit * WEEKS_PER_YEAR // MONTHS_PER_YEAR


def _summer_julys(config: ConfigVersion) -> frozenset[int]:
    """The July after each of the summer job's offer months (FR-18)."""
    offers = [
        month
        for row in config.figures.unlock_table.value
        if row.option == "summer_job"
        for month in row.offers
    ]
    return frozenset(
        next(m for m in range(offer + 1, offer + 13) if (m - 1) % 12 + 1 == JULY)
        for offer in offers
    )


def _paid_weekly(run: SetRun, month: int, config: ConfigVersion, julys: frozenset[int]) -> Fraction:
    """Rule 12's weekly work hours: the month's paid hours, capped (rule 10), × 12 / 52."""
    twelfths = run.hours_in(month) * WEEKS_PER_YEAR
    if run.summer_jobs and month in julys:
        twelfths += MONTHS_PER_YEAR * config.figures.summer_job_hours.value
    paid = min(twelfths, Decimal(MONTHS_PER_YEAR * _monthly_cap(month, config)))
    return Fraction(paid) / WEEKS_PER_YEAR


def _fillings(
    fill: Fill, slots: int, config: ConfigVersion, library: LibraryVersion, month: int
) -> list[tuple[tuple[int, int], ...]]:
    """The month's possible activities for `fill` on `slots` free evenings."""
    if fill == "none":
        return [()]
    if fill == "limits":
        each = config.figures.wellbeing_activity_limits.value.each
        return [((-each, each),) * slots]
    age = age_in_months(month)
    free = [
        (activity.stress, activity.social)
        for activity in library.activities.values()
        if activity.availability == "basic"
        and activity.is_free
        and not activity.requires_flags
        and activity.age.from_months <= age <= activity.age.to_months
    ]
    return list(combinations(free, min(slots, len(free)))) or [()]


def set_wellbeing(
    run: SetRun, goal: LifeGoal, fill: Fill, config: ConfigVersion, library: LibraryVersion
) -> int:
    """The ending wellbeing of `run` with `goal`'s weights: rule 12 month by month from
    config's start values, with no event and no debt, the free evenings filled by `fill`
    (each month the filling with the highest score; activities count for their month
    only, so the usual values don't depend on it)."""
    figures = config.figures
    stress, social = figures.wellbeing_start_stress.value, figures.wellbeing_start_social.value
    weights = figures.wellbeing_weights.value[goal]
    julys = _summer_julys(config)
    scores: list[int] = []
    for month in range(1, LAST_MONTH + 1):
        weekly = _paid_weekly(run, month, config, julys)
        school = school_hours(month)
        slots = evenings(free_time(school, weekly), config)
        # Rule 12's spending row needs a month that spent above 0, so a wage.
        spending = run.spending if weekly > 0 else None
        results: list[Rule12Result] = [
            rule12(
                stress=stress,
                social=social,
                school=school,
                inputs=MonthInputs(weekly_hours=weekly, spending=spending, activities=acts),
                effects=(),
                weights=weights,
                changes=figures.wellbeing_changes.value,
                limits=figures.wellbeing_activity_limits.value,
            )
            for acts in _fillings(fill, slots, config, library, month)
        ]
        best = max(results, key=lambda result: result.score)
        stress, social = best.usual_stress, best.usual_social
        if month >= AVERAGE_FROM:
            scores.append(best.score)
    return round_half_up(Fraction(sum(scores), len(scores)))


@dataclass(frozen=True)
class SetResults:
    """Each set run's ending wellbeing by fill and goal."""

    by_run: Mapping[str, Mapping[Fill, Mapping[LifeGoal, int]]]

    def get(self, run: SetRun, fill: Fill) -> Mapping[LifeGoal, int]:
        return self.by_run[run.name][fill]


def set_results(game: Game) -> SetResults:
    """The money chaser (26c), the boundary runs (26d) and run 21c on the library's
    config."""
    config = game.content.configs[game.library.manifest.config]
    return SetResults(
        {
            run.name: {
                fill: {goal: set_wellbeing(run, goal, fill, config, game.library) for goal in GOALS}
                for fill in FILLS
            }
            for run in (MONEY_CHASER_SET, *BOUNDARY_SETS, RUN_21C_SET)
        }
    )


# --- the gates and reports -------------------------------------------------------------------


def _stopped(records: Sequence[RunRecord]) -> str | None:
    stopped = [f"{r.spec.key}: {r.error}" for r in records if r.error is not None]
    return "; ".join(stopped) if stopped else None


def _empty_active_months(record: RunRecord) -> list[int]:
    return [m.month for m in record.months if m.active and m.event is None]


def _no_invitation_months(record: RunRecord) -> dict[int, list[int]]:
    """By age, the months of that game year with no eligible invitation."""
    by_age: dict[int, list[int]] = {}
    for m in record.months:
        if not m.invitation_eligible:
            by_age.setdefault(GAME_AGES[0] + year_of(m.month), []).append(m.month)
    return by_age


def _goal_misses(by_key: Mapping[str, RunRecord]) -> list[str]:
    """Each goal a run of FR-9b misses (the reference and second reference runs) or
    reaches (a careless run). A skipped or stopped run is reported apart."""
    misses = []

    def want(key: str, goal: str, got: bool, expected: bool) -> None:
        record = by_key[key]
        if record.played and record.error is None and got != expected:
            misses.append(f"{record.spec.name}: {goal} {'reached' if got else 'missed'}")

    for name in ("reference", "second reference"):
        record = by_key[f"{name} (goal 1)"]
        want(record.spec.key, "goal 1", record.goal_1, True)
        want(record.spec.key, "goal 2", record.goal_2, True)
    want("reference (goal 3)", "goal 3", by_key["reference (goal 3)"].goal_reached, True)
    for careless in CARELESS:
        record = by_key[f"careless {careless} (goal 1)"]
        want(record.spec.key, "goal 1", record.goal_1, False)
        want(record.spec.key, "goal 2", record.goal_2, False)
        key = f"careless {careless} (goal 3)"
        want(key, "goal 3", by_key[key].goal_reached, False)
    return misses


# The runs `_goal_misses` judges, by key; only these can mark goal reachability stopped.
GOAL_KEYS = (
    "reference (goal 1)",
    "reference (goal 3)",
    "second reference (goal 1)",
    *(f"careless {c} (goal {g})" for c in CARELESS for g in (1, 3)),
)


def _goal_records(records: Sequence[RunRecord]) -> list[RunRecord]:
    """The runs goal reachability reads (`GOAL_KEYS`)."""
    return [r for r in records if r.spec.key in GOAL_KEYS]


def _kr(amount: int) -> str:
    return f"NOK {amount:,}"


def _hollow_win_stopped(record: RunRecord) -> str | None:
    """Why the played money chaser isn't a hollow win to judge: it stopped, didn't
    complete or missed goal 1 (FR-33: a hollow win is a win)."""
    if record.error is not None:
        return f"{record.spec.key}: {record.error}"
    if not record.completed:
        return f"{record.spec.key}: the life didn't complete"
    if not record.goal_1:
        return (
            f"{record.spec.key}: goal 1 missed (net savings {_kr(record.net_savings)}), "
            "so it isn't a win"
        )
    return None


def _goals(values: Mapping[LifeGoal, int] | Mapping[str, int]) -> str:
    return "/".join(str(values[goal]) for goal in GOALS if goal in values)


def run_gates(
    game: Game, records: Sequence[RunRecord], sets: SetResults | None = None
) -> list[GateResult]:
    library = game.library
    sets = sets if sets is not None else set_results(game)
    by_key = {r.spec.key: r for r in records}
    played = [r for r in records if r.played]
    whole = [r for r in played if r.error is None]
    gates = []

    goal_records = _goal_records(records)
    misses = _goal_misses(by_key)
    detail = "; ".join(misses) if misses else None
    gates.append(
        make_gate(
            library,
            "goal_reachability",
            len(misses),
            0,
            at_most=True,
            stopped=_stopped(goal_records),
            detail=detail,
        )
    )

    # FR-33: the highest ending wellbeing, with each goal's weights, of the money chaser as
    # a set state with activities at the limits (26c) and as played; the played run must
    # complete and reach goal 1, or the gate is stopped.
    chaser = by_key[HOLLOW_WIN_KEY]
    bound = sets.get(MONEY_CHASER_SET, "limits")
    chaser_figures = chaser.wellbeing_by_goal if _hollow_win_stopped(chaser) is None else {}
    gates.append(
        make_gate(
            library,
            "hollow_win",
            max([*bound.values(), *chaser_figures.values()]),
            HOLLOW_WIN_MAX,
            at_most=True,
            stopped=_hollow_win_stopped(chaser),
            detail=(
                f"goals 1/2/3: {MONEY_CHASER_SET.name} at the activity limits {_goals(bound)}"
                + (
                    f"; {HOLLOW_WIN} played {_goals(chaser_figures)}, goal 1 reached, net savings "
                    f"{_kr(chaser.net_savings)}"
                    if chaser_figures
                    else ""
                )
            ),
        )
    )

    worst = max(whole, key=lambda r: len(_empty_active_months(r)), default=None)
    empty = _empty_active_months(worst) if worst is not None else []
    gates.append(
        make_gate(
            library,
            "months_without_event",
            len(empty),
            MONTHS_WITHOUT_EVENT_MAX,
            at_most=True,
            stopped=_stopped(played),
            detail=(
                f"most in {worst.spec.key}: months {', '.join(map(str, empty))}"
                if worst is not None and empty
                else None
            ),
        )
    )

    most, where = 0, None
    for record in whole:
        for age, months in sorted(_no_invitation_months(record).items()):
            if len(months) > most:
                most, where = (
                    len(months),
                    f"{record.spec.key} at {age}: months {', '.join(map(str, months))}",
                )
    gates.append(
        make_gate(
            library,
            "months_without_invitation",
            most,
            MONTHS_WITHOUT_INVITATION_MAX,
            at_most=True,
            stopped=_stopped(played),
            detail=f"most in {where}" if where else None,
        )
    )

    arrived = [len(r.arrived_follow_ups) for r in whole]
    average = Fraction(sum(arrived), len(arrived)) if arrived else Fraction(0)
    gates.append(
        make_gate(
            library,
            "follow_ups_per_run",
            average,
            FOLLOW_UPS_PER_RUN_MIN,
            stopped=_stopped(played),
            detail=f"over {len(arrived)} runs",
        )
    )

    over, worst_pair, worst_share = 0, None, Fraction(0)
    random_records = [r for r in played if r.spec.name.startswith("random ")]
    for index in range(1, len(RANDOM_PAIR_SEEDS) + 1):
        a, b = by_key[f"random {index}a (goal 1)"], by_key[f"random {index}b (goal 1)"]
        if a.error is not None or b.error is not None:
            continue
        shared = len(a.regular_events & b.regular_events)
        smallest = min(len(a.regular_events), len(b.regular_events))
        if smallest and Fraction(shared, smallest) > SHARED_MAX:
            over += 1
            if Fraction(shared, smallest) > worst_share:
                worst_share = Fraction(shared, smallest)
                worst_pair = f"most: pair {index} shares {shared} of {smallest}"
    gates.append(
        make_gate(
            library,
            "random_pair_overlap",
            over,
            0,
            at_most=True,
            stopped=_stopped(random_records),
            detail=f"pairs sharing more than two-thirds of their regular events; {worst_pair}"
            if worst_pair
            else None,
        )
    )

    same, same_records = [], [r for r in played if r.spec.name.startswith("same seed ")]
    for index in range(1, len(SAME_SEED_SEEDS) + 1):
        first = by_key[f"same seed {index} first (goal 1)"]
        last = by_key[f"same seed {index} last (goal 1)"]
        if (
            first.error is None
            and last.error is None
            and first.arrived_follow_ups == last.arrived_follow_ups
        ):
            same.append(str(index))
    gates.append(
        make_gate(
            library,
            "same_seed_follow_up",
            len(same),
            0,
            at_most=True,
            stopped=_stopped(same_records),
            detail=f"pairs with the same follow-ups: {', '.join(same)}" if same else None,
        )
    )

    # Only refusals fail it (kind open_option, failing even unfrozen): a stopped run is
    # named in the detail, with the hubs probed, never as `stopped`, which would fail
    # the check for a run that met no refusal.
    refused = [f"{r.spec.key}: {item}" for r in played for item in r.refused]
    hubs = sum(len({month for month, _, _ in r.probed}) for r in played)
    probed = f"{hubs} hubs probed over {len(played)} runs"
    stopped = [r.spec.key for r in played if r.error is not None]
    if stopped:
        probed += f"; stopped before the end, their later hubs unprobed: {', '.join(stopped)}"
    gates.append(
        make_gate(
            library,
            "open_options",
            len(refused),
            0,
            at_most=True,
            detail="; ".join([*refused, probed]),
        )
    )
    return gates


def _met(reached: bool) -> str:
    return "reached" if reached else "missed"


def _goals_text(goal_1: RunRecord, goal_3_run: RunRecord | None) -> str:
    if goal_1.error is not None:
        return f"the run stopped: {goal_1.error}"
    parts = [
        f"goal 1 {_met(goal_1.goal_1)} (net savings {_kr(goal_1.net_savings)})",
        f"goal 2 {_met(goal_1.goal_2)} "
        f"(lowest available from 49 {_kr(goal_1.buffer)}, debt {_kr(goal_1.debt)})",
    ]
    if goal_3_run is not None:
        if goal_3_run.error is not None:
            parts.append(f"goal 3: the run stopped: {goal_3_run.error}")
        else:
            parts.append(
                f"goal 3 {_met(goal_3_run.goal_reached)} "
                f"(available at 20 {_kr(goal_3_run.available)})"
            )
    parts.append(f"ending wellbeing {goal_1.wellbeing}")
    return ", ".join(parts)


def run_reports(
    game: Game, records: Sequence[RunRecord], sets: SetResults | None = None
) -> list[str]:
    sets = sets if sets is not None else set_results(game)
    where = f"library/{game.library.name}"
    by_key = {r.spec.key: r for r in records}
    whole = [r for r in records if r.played and r.error is None]
    reports = []

    for name, label in (
        ("reference", "reference run, no activities"),
        ("second reference", "second reference run, free activities and the cheapest paid one"),
    ):
        text = _goals_text(by_key[f"{name} (goal 1)"], by_key[f"{name} (goal 3)"])
        reports.append(f"{where}: {label}: {text}")
    careless = [
        f"{c} {_kr(by_key[f'careless {c} (goal 1)'].net_savings)}"
        if by_key[f"careless {c} (goal 1)"].error is None
        else f"{c} stopped"
        for c in CARELESS
    ]
    reports.append(
        f"{where}: careless runs (worked example 21), net savings at 20: {', '.join(careless)}"
    )

    nok_0 = by_key["NOK 0 (goal 1)"]
    before_18 = [free for month, _, free in nok_0.events_met if month <= 36]
    two_free = sum(1 for free in before_18 if free >= 2)
    share = f" ({round(100 * two_free / len(before_18))} %)" if before_18 else ""
    stopped = f"; the run stopped: {nok_0.error}" if nok_0.error else ""
    reports.append(
        f"{where}: free-option share before 18 (NOK 0 run): {two_free} of {len(before_18)} "
        f"events met have two unlocked options with no cost{share} (FR-17: at least half)"
        f"{stopped}"
    )

    left = {
        age: min((r.left[age] for r in whole if age in r.left), default=None) for age in GAME_AGES
    }
    reports.append(
        f"{where}: drawn events left at each game year's last active month (least over the "
        f"runs): {', '.join(f'{age}: {count}' for age, count in left.items())}"
    )

    dropped = Counter(
        (item.id, item.reason) for r in whole for item in r.follow_ups if item.status == "dropped"
    )
    shown = ", ".join(f"{id} {reason} ×{count}" for (id, reason), count in sorted(dropped.items()))
    reports.append(f"{where}: dropped follow-ups (FR-46c): {shown or 'none'}")

    slots = []
    for count in SLOTS:
        record = by_key[f"{count} slots (goal 1)"]
        slots.append(f"{count}: {record.wellbeing if record.error is None else 'stopped'}")
    reports.append(
        f"{where}: ending wellbeing with 1-4 free activities a month: {', '.join(slots)}"
    )

    per_year = []
    for age in GAME_AGES:
        counts = [
            sum(m.invitations for m in r.months if GAME_AGES[0] + year_of(m.month) == age)
            for r in whole
        ]
        if counts:
            per_year.append(f"{age}: {min(counts)} / {sum(counts) / len(counts):.1f}")
    reports.append(
        f"{where}: invitations arrived per game year (least / average over the runs): "
        f"{', '.join(per_year) or 'no run'}"
    )

    reports.append(f"{where}: {crisis_coverage(game.library)}")
    reports.append(f"{where}: {_extra_runs_text(by_key)}")

    reports.append(
        f"{where}: run 21c (low spending, the gift kept): "
        f"{_goals_text(by_key['21c (goal 1)'], by_key['21c (goal 3)'])}; as a set state (rule "
        f"12 alone, no events), goals 1/2/3 without activities / at the activity limits / with "
        f"the best free activities: {_set_text(sets, RUN_21C_SET, all_goals=True)}"
    )
    chaser = by_key[HOLLOW_WIN_KEY]
    played = (
        f"the run stopped: {chaser.error}"
        if chaser.error is not None
        else f"{_kr(chaser.net_savings)}, goal 1 {_met(chaser.goal_1)}, ending wellbeing "
        f"{_goals(chaser.wellbeing_by_goal)}"
    )
    parts = [
        f"{MONEY_CHASER_SET.name} (goals 1/2/3) {_set_text(sets, MONEY_CHASER_SET, all_goals=True)}"
    ]
    parts += [f"{run.name} {_set_text(sets, run)}" for run in BOUNDARY_SETS]
    reports.append(
        f"{where}: worked example 17b's money chaser and boundary runs: set states (rule 12 "
        f"alone, no events), without activities / at the activity limits / with the best free "
        f"activities: {'; '.join(parts)}; {HOLLOW_WIN} played (hours through hours offers): "
        f"{played}"
    )
    return reports


def _taken_text(record: RunRecord, kind: str) -> str:
    taken = [f"{what} in {month}" for month, logged, what in record.taken if logged == kind]
    return ", ".join(taken) or "none"


def _extra_runs_text(by_key: Mapping[str, RunRecord]) -> str:
    """The borrower and shift runs (J1, F3, #48): for each, the crises met and the payment
    plans taken, the debt at 20 and the ending; the card and the loan taken; the shift
    taker's wages against the reference run's, and its one-off shift pay."""
    reference = by_key["reference (goal 1)"]
    parts = []
    for name in EXTRA_RUNS:
        record = by_key[f"{name} (goal 1)"]
        if record.error is not None:
            parts.append(f"{name}: the run stopped: {record.error}")
            continue
        crises = sorted({month for month, _ in record.crisis_steps})
        policy = EXTRA_RUNS[name]
        borrowed = policy.card_month or policy.loan_month
        before = sum(1 for month in crises if borrowed is not None and month < borrowed)
        plans = sum(1 for _, option in record.crisis_steps if option == "payment_plan")
        steps = Counter(option for _, option in record.crisis_steps)
        counted = ", ".join(f"{option} ×{count}" for option, count in sorted(steps.items()))
        text = (
            f"{name}: crises {len(crises)}"
            + (f" (months {', '.join(map(str, crises))})" if crises else "")
            + (f", {before} before it borrowed" if before else "")
            + f", payment plans {plans}"
            + (f", steps {counted}" if counted else "")
            + f", debt at 20 {_kr(record.debt)}, net savings {_kr(record.net_savings)}, "
            f"goal 1 {_met(record.goal_1)}, ending {record.ending}"
        )
        if policy.card_month is not None:
            text += f", card {_taken_text(record, 'take_card')}"
            text += f", card warnings {_taken_text(record, 'answer_card_warning')}"
        if policy.loan_month is not None:
            text += f", loan {_taken_text(record, 'take_loan')}"
        if policy.extra_shifts or policy.one_off_shifts:
            extra = record.extra_shifts_taken
            placed = sum(1 for _, kind, _ in record.taken if kind == "place_shift")
            codes = Counter(code for _, _, code in record.shifts_refused)
            refused = ", ".join(f"{code} ×{n}" for code, n in sorted(codes.items())) or "none"
            more = _kr(record.wages - reference.wages) if reference.error is None else "unknown"
            text += (
                f", extra shifts said yes to in months {', '.join(map(str, extra)) or 'none'}, "
                f"one-off shifts placed {placed} (refused: {refused}) paying "
                f"{_kr(record.shift_pay)}, wages at 20 {_kr(record.wages)} "
                f"({more} more than the reference run, on its own seed)"
            )
        parts.append(text)
    return f"borrower and shift runs (J1, F3, #48): {'; '.join(parts)}"


def crisis_coverage(library: LibraryVersion) -> str:
    """The report «crisis events per trigger and age (rule 8)» (Story 7.7): for each trigger
    and age year of the gate's table (`CRISIS_TRIGGER_AGES`), `fits` when the trigger's own
    crisis events cover every month of the year (the gate's rule), `via fallback` when they
    do together with the `general` ones, else `gap` (#499)."""
    events = library.crisis_events
    parts = []
    for trigger, ages in CRISIS_TRIGGER_AGES:
        cells = []
        for age in ages:
            if crisis_year_covered(events, trigger, age):
                cells.append(f"{age} fits")
            elif crisis_year_covered(events, trigger, age, fallback=True):
                cells.append(f"{age} via fallback")
            else:
                cells.append(f"{age} gap")
        parts.append(f"{trigger}: {', '.join(cells)}")
    return f"crisis events per trigger and age (rule 8): {'; '.join(parts)}"


def _set_text(sets: SetResults, run: SetRun, *, all_goals: bool = False) -> str:
    """A set run's ending wellbeing without activities, at the limits and with the best
    free ones: goal 1's weights, or all three goals'."""
    texts = []
    for fill in FILLS:
        values = sets.get(run, fill)
        texts.append(_goals(values) if all_goals else str(values[GOAL_1]))
    return " / ".join(texts)


def seeded_runs(content: ContentSet, library: LibraryVersion, kernel: Kernel) -> RunResults:
    """Every run of the catalogue on `library`, with its gates and reports."""
    game = Game(content, library, kernel, TypeAdapter(kernel.action_type))
    found: dict[str, int] = {}
    failed: dict[str, str] = {}

    def seeds(name: str) -> int:
        """The run's seed, searched once per name; a failed search is kept as the reason
        and the run gets its search start, never played (AD-7)."""
        if name not in found:
            try:
                found[name] = gift_seed(game, name)
            except Exception as exc:  # this run reports it; the others still play
                failed[name] = f"the seed search: {_reason(exc)}"
                found[name] = run_seed_from(name)
        return found[name]

    records = [
        RunRecord(spec, error=None if spec.skipped else failed[spec.name])
        if spec.name in failed
        else play(game, spec)
        for spec in catalogue(seeds)
    ]
    sets = set_results(game)
    return RunResults(run_gates(game, records, sets), run_reports(game, records, sets))


def library_runs(kernel: Kernel) -> Callable[[ContentSet, LibraryVersion], RunResults]:
    """The content check's `runs` for `kernel` (`check_runner.LibraryRuns`)."""
    return lambda content, library: seeded_runs(content, library, kernel)
