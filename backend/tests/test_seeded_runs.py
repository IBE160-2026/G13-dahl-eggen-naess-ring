"""The content check's seeded runs (Story 8.11, FR-58, FR-9b, AD-7, AD-21).

The runs play the test library test-v1 through the real kernel, purely, never a play
library: only the content check, the seed-state check, replay and the timing gate load
one (AD-7), so a content PR (Stories 8.6-8.10) can't turn these tests red. What v1 gives
is the check's own WARN/FAIL lines; here the gates are judged on stub records, the
policies on stub views and on test-v1, and the end-to-end test runs the command on a
content root holding only test-v1's copy.
"""

import random
import shutil
from dataclasses import replace
from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, TypeAdapter

from app import cli
from app import seeded_runs as seeded_runs_module
from app.registry import build_kernel
from app.seeded_runs import (
    BOUNDARY_SETS,
    CARD_BORROWER,
    CARELESS,
    EXTRA_RUNS,
    GOAL_1,
    GOAL_3,
    HOLLOW_WIN,
    HOLLOW_WIN_KEY,
    MONEY_CHASER,
    MONEY_CHASER_SET,
    NOK_0,
    RANDOM_PAIR_SEEDS,
    REFERENCE,
    RUN_21C,
    RUN_21C_SET,
    SAME_SEED_SEEDS,
    SHIFT_TAKER,
    SHIFT_TRIED,
    EventChoice,
    Game,
    GiftChoice,
    MonthRecord,
    Policy,
    RunRecord,
    RunSpec,
    RunStopped,
    SetResults,
    _credit_action,
    _hours_action,
    _probe,
    _shifts_action,
    _takeable,
    catalogue,
    crisis_coverage,
    gift_seed,
    goal_3,
    next_action,
    play,
    run_gates,
    run_reports,
    run_seed_from,
    seeded_runs,
    set_results,
    set_wellbeing,
)
from app.shared.content.check_runner import GATE_KINDS, GateResult
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import ContentSet
from app.shared.engine.follow_ups import ScheduledFollowUp
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import MessagesSection, SelectionSection
from app.shared.engine.state import GameCore, section

KERNEL = build_kernel()


@cache
def _content() -> ContentSet:
    return load_content(CONTENT_ROOT, KERNEL.effect_table)


@cache
def _game() -> Game:
    content = _content()
    return Game(content, content.libraries["test-v1"], KERNEL, TypeAdapter(KERNEL.action_type))


@cache
def _seed(name: str = "reference") -> int:
    """The run `name`'s own seed on test-v1 (#455)."""
    return gift_seed(_game(), name)


@cache
def _played(name: str, goal: str) -> RunRecord:
    spec = next(s for s in catalogue(_seed) if s.name == name and s.goal == goal)
    return play(_game(), spec)


# --- the repo, end to end ----------------------------------------------------------------------


def _test_root(tmp_path: Path) -> Path:
    """A content root whose only library is test-v1's fixed copy, named v1 so it is a
    candidate and the runs play it; never the repo's play library."""
    shutil.copytree(CONTENT_ROOT / "config" / "test-v1", tmp_path / "config" / "v1")
    shutil.copytree(CONTENT_ROOT / "library" / "test-v1", tmp_path / "library" / "v1")
    manifest = tmp_path / "library" / "v1" / "manifest.yaml"
    manifest.write_text(manifest.read_text().replace("config: test-v1", "config: v1"))
    return tmp_path


def test_the_check_with_the_runs_runs_and_exits_0(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC 1, on a root with test-v1's content only: the command plays the runs, prints a
    line for each gate, the reports and the time it took, and exits 0 while unfrozen.
    It asserts no gate status, report value or library outcome; v1's are the CI step's
    own WARN/FAIL lines."""
    assert cli.main(["content", "check", "--root", str(_test_root(tmp_path))]) == 0
    out = capsys.readouterr().out
    lines = out.splitlines()
    for gate in GATE_KINDS:
        assert any(f" {gate}" in line or f"[{gate}]" in line for line in lines), gate
    assert any(line.startswith("REPORT library/v1: reference run") for line in lines)
    assert "content check took " in out


def test_no_runs_leaves_the_run_gates_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["content", "check", "--root", str(_test_root(tmp_path)), "--no-runs"]) == 0
    out = capsys.readouterr().out
    assert "open_options" not in out
    assert "REPORT library/v1: reference run" not in out
    assert "regular events [regular_events]" in out


# --- the policies on the test library ------------------------------------------------------------


def _gift_amount(seed: int) -> int:
    game = _game()
    state = game.start("check", GOAL_1, seed)
    shown = game.show(state)
    state = game.apply(state, {"type": "avatar_choice", "look": shown.avatar.looks[0].id}, seed)
    return game.show(state).gift.amount


def _pair_names() -> set[str]:
    return {
        *(f"random {i}{side}" for i in range(1, len(RANDOM_PAIR_SEEDS) + 1) for side in "ab"),
        *(
            f"same seed {i} {end}"
            for i in range(1, len(SAME_SEED_SEEDS) + 1)
            for end in ("first", "last")
        ),
    }


def test_each_run_has_its_own_seed_with_the_smallest_pengegave() -> None:
    """#455: each run but the pairs gets its own seed, searched from its name, whose
    pengegave is `pengegave_min` (example 20's NOK 10,000); goal 1 and goal 3 of a run share
    it, the pairs keep their fixed seeds, and the catalogue is the same built twice."""
    specs = catalogue(_seed)
    figures = _content().configs[_game().library.manifest.config].figures
    by_name: dict[str, set[int]] = {}
    for spec in specs:
        by_name.setdefault(spec.name, set()).add(spec.seed)
    assert all(len(seeds) == 1 for seeds in by_name.values())
    own = {name: next(iter(seeds)) for name, seeds in by_name.items() if name not in _pair_names()}
    assert len(own) == 17 + len(EXTRA_RUNS)
    assert len(set(own.values())) == len(own)
    for name, seed in own.items():
        assert seed >= run_seed_from(name), name
        assert _gift_amount(seed) == figures.pengegave_min.value, name
    pairs = {name: next(iter(by_name[name])) for name in _pair_names()}
    assert {pairs[f"random {i}a"] for i in range(1, 5)} == {a for a, _ in RANDOM_PAIR_SEEDS}
    assert {pairs[f"random {i}b"] for i in range(1, 5)} == {b for _, b in RANDOM_PAIR_SEEDS}
    assert {pairs[f"same seed {i} first"] for i in range(1, 4)} == set(SAME_SEED_SEEDS)
    assert {pairs[f"same seed {i} last"] for i in range(1, 4)} == set(SAME_SEED_SEEDS)
    # Deterministic: the same seeds from a fresh search.
    assert catalogue(lambda name: gift_seed(_game(), name)) == specs
    assert run_seed_from("careless a") != run_seed_from("reference")
    # Pinned: a change to the encoding, byte order or bound would move every run's seed.
    assert run_seed_from("reference") == 733_514_056


def test_the_reference_run_takes_worked_example_20s_actions() -> None:
    """AC 2: the gift saved, the summer jobs in their offer months, part-time taken in 19
    (from 20), full-time in 54 (from 55), normal spending all the way (never set). test-v1
    has no experience; `goal_3` sets its month (the stub test below). Whether the goals
    are reached in v1 is the goal reachability gate's line, never asserted here."""
    for goal in (GOAL_1, GOAL_3):
        record = _played("reference", goal)
        assert record.error is None and record.completed
        assert record.taken == [
            (1, "gift_choice", record.taken[0][2]),
            (18, "take_job", "summer_job"),
            (19, "take_job", "part_time_job_after_school"),
            (30, "take_job", "summer_job"),
            (42, "take_job", "summer_job"),
            (54, "take_job", "full_time_job"),
        ]
    assert _played("second reference", GOAL_1).error is None


@pytest.mark.parametrize("name", list(CARELESS))
def test_each_careless_run_plays_to_the_end_and_saves_less(name: str) -> None:
    """AC 2: each careless run of worked example 21 the kernel can play runs to the end
    and saves less than the reference; whether it misses the goals in v1 is the goal
    reachability gate's line."""
    reference = _played("reference", GOAL_1)
    for goal in (GOAL_1, GOAL_3):
        record = _played(f"careless {name}", goal)
        assert record.error is None and record.completed
        assert record.net_savings < reference.net_savings


def test_the_month_records_match_the_state_of_a_real_run() -> None:
    """Each month record of the reference run (goal 1) against the state it was read from:
    the month's event is the selection step's pick, and its invitations are the ones that
    arrived that month."""
    states: dict[int, BaseModel] = {}

    class Recording(Game):
        def apply(self, state: BaseModel, action: Any, seed: int) -> BaseModel:
            after = super().apply(state, action, seed)
            if action["type"] in ("start", "continue"):
                core = section(after, GameCore)
                if core.status == "active":
                    states[core.current_month] = after
            return after

    base = _game()
    game = Recording(base.content, base.library, base.kernel, base.adapter)
    record = play(game, RunSpec("reference", GOAL_1, _seed(), REFERENCE))
    assert record.months == _played("reference", GOAL_1).months
    messages = game.library.messages
    for month in record.months:
        selection = section(states[month.month], SelectionSection)
        picked = selection.event.id if selection.event and selection.month == month.month else None
        if month.active:
            assert month.event == picked, month.month
        arrived = [
            m.id
            for m in section(states[month.month], MessagesSection).arrived
            if m.month == month.month and messages[m.id].kind == "invitation"
        ]
        assert month.invitations == len(arrived), month.month


def test_a_crisis_month_is_recorded_with_its_crisis_not_as_a_quiet_month() -> None:
    """#488: a crisis takes the month first (FR-46c) and is stored in the selection's
    `crisis`, never as its `event`; the month still had its event, so it isn't a quiet
    month (FR-46b) and `months_without_event` doesn't count it. Careless e ignores every
    crisis, so it meets several; on test-v1's config they fall in months that aren't
    active, so every month record is checked, not only the active ones."""
    states: dict[int, BaseModel] = {}

    class Recording(Game):
        def apply(self, state: BaseModel, action: Any, seed: int) -> BaseModel:
            after = super().apply(state, action, seed)
            if action["type"] in ("start", "continue"):
                core = section(after, GameCore)
                if core.status == "active":
                    states[core.current_month] = after
            return after

    base = _game()
    game = Recording(base.content, base.library, base.kernel, base.adapter)
    spec = next(s for s in catalogue(_seed) if s.name == "careless e" and s.goal == GOAL_1)
    record = play(game, spec)
    crisis_months = 0
    for month in record.months:
        selection = section(states[month.month], SelectionSection)
        crisis = selection.crisis if selection.month == month.month else None
        if crisis is not None:
            crisis_months += 1
            assert month.event == crisis.id, month.month
    assert crisis_months > 0


def test_the_activity_policies_play_their_activities() -> None:
    """The second reference run pays for its activities and feels better for them, and
    the slot runs differ in wellbeing."""
    reference, second = _played("reference", GOAL_1), _played("second reference", GOAL_1)
    assert second.net_savings < reference.net_savings
    assert second.wellbeing is not None and reference.wellbeing is not None
    assert second.wellbeing > reference.wellbeing
    slots = [_played(f"{count} slots", GOAL_1).wellbeing for count in (1, 2, 3, 4)]
    assert len(set(slots)) > 1


def test_careless_a_spends_the_gift_and_spends_high_until_54() -> None:
    record = _played("careless a", GOAL_1)
    levels = [(month, what) for month, kind, what in record.taken if kind == "set_spending_level"]
    assert levels == [(1, "high"), (54, "low")]
    reference = _played("reference", GOAL_1)
    assert record.net_savings < reference.net_savings


def _hours_taken(record: RunRecord) -> list[tuple[int, str, str]]:
    return [t for t in record.taken if t[1] in ("ask_hours", "answer_work_offer")]


def test_no_catalogue_run_is_skipped_since_story_6_6() -> None:
    """#406: the played money chaser and careless a2 play through Story 6.6's hours offers;
    a SKIP is left only for a run that needs an action the kernel lacks."""
    specs = catalogue(_seed)
    assert all(spec.skipped is None for spec in specs)
    assert HOLLOW_WIN_KEY in {spec.key for spec in specs}


def test_careless_a2_asks_the_full_time_job_up_to_40_h() -> None:
    """Worked example 21 a2 as play allows: 37.5 h from 55, asked up to 39.5 h (from 57)
    and 40 h (from 58), and it saves more than careless a."""
    record = _played("careless a2", GOAL_1)
    assert record.error is None and record.completed
    assert _hours_taken(record) == [
        (55, "ask_hours", "more"),
        (56, "answer_work_offer", "yes"),
        (56, "ask_hours", "more"),
        (57, "answer_work_offer", "yes"),
    ]
    assert record.net_savings > _played("careless a", GOAL_1).net_savings


def test_the_played_money_chaser_is_a_hollow_win() -> None:
    """Worked example 17b's money chaser (FR-33), its hours asked for 2 h at a time: it
    completes and reaches goal 1 with an ending wellbeing below 50 with each goal's
    weights."""
    record = _played(HOLLOW_WIN, GOAL_1)
    assert record.error is None and record.completed
    assert record.goal_1
    assert set(record.wellbeing_by_goal) == {"save_big", "debt_free", "experience"}
    assert record.wellbeing_by_goal["save_big"] == record.wellbeing
    assert all(value <= 49 for value in record.wellbeing_by_goal.values())
    taken = _hours_taken(record)
    # 10 h to 12 h in grunnskole, then up towards 40 h from 17 and down towards 10 h from 47.
    assert taken[:3] == [(3, "ask_hours", "more"), (4, "answer_work_offer", "yes")] + [
        (17, "ask_hours", "more")
    ]
    assert (47, "ask_hours", "fewer") in taken
    assert all(answer == "yes" for _, kind, answer in taken if kind == "answer_work_offer")


def _config() -> Any:
    return _content().configs[_game().library.manifest.config]


def test_worked_example_26c_the_hollow_win_holds_at_the_activity_limits() -> None:
    """26c as a set test state on test-v1's config (v1's figures): the money chaser's
    hours set directly, rule 12 alone. Without activities 34/37/29 (example 17b); with
    activities at the effect limits in every free evening 42/46/37, all below 50."""
    library = _game().library
    for fill, expected in (("none", (34, 37, 29)), ("limits", (42, 46, 37))):
        got = tuple(
            set_wellbeing(MONEY_CHASER_SET, goal, fill, _config(), library)
            for goal in ("save_big", "debt_free", "experience")
        )
        assert got == expected, fill


def test_run_21c_as_a_set_state_gives_worked_example_21s_57() -> None:
    """#440: careless run 21c (example 21) as a set state on test-v1's config (v1's
    figures): 57 without activities with goal 1's weights, and the best free activities
    between none and the limits with each goal's weights."""
    library = _game().library
    figures = {
        fill: {
            goal: set_wellbeing(RUN_21C_SET, goal, fill, _config(), library)
            for goal in ("save_big", "debt_free", "experience")
        }
        for fill in ("none", "limits", "best_free")
    }
    # None and the limits read config only (test-v1's has v1's figures); the best free
    # activities read the library, so only their order is checked.
    assert tuple(figures["none"].values()) == (57, 59, 53)
    assert tuple(figures["limits"].values()) == (68, 70, 63)
    for goal in ("save_big", "debt_free", "experience"):
        assert figures["none"][goal] <= figures["best_free"][goal] <= figures["limits"][goal]
    assert set_results(_game()).get(RUN_21C_SET, "none") == figures["none"]


def test_worked_example_26d_the_boundary_moves_with_activities() -> None:
    """26d: 25 h gives 68 and 79 at the limits, 26 h 41 and 52 (a real win); 25 h on low
    spending 50 (example 17b: 50.43). The best free activities lie between."""
    library = _game().library
    figures = {
        run.name: {
            fill: set_wellbeing(run, "save_big", fill, _config(), library)
            for fill in ("none", "limits", "best_free")
        }
        for run in BOUNDARY_SETS
    }
    assert (figures["boundary 25 h"]["none"], figures["boundary 25 h"]["limits"]) == (68, 79)
    assert (figures["boundary 26 h"]["none"], figures["boundary 26 h"]["limits"]) == (41, 52)
    assert figures["boundary 25 h, low spending"]["none"] == 50
    for run in figures.values():
        assert run["none"] <= run["best_free"] <= run["limits"]


def _job_view(weekly: str, offers: list[Any], pending: str | None = None) -> Any:
    return _View(
        current=_View(weekly_text=f"{weekly} t i uka"),
        hours=_View(pending_text=pending, locked_reason=None),
        employer_offers=offers,
        offers=[],
    )


def _hours_offer(month: int, weekly: str, status: str = "open") -> Any:
    terms = f"{weekly} t i uka fra mars · 2 t mer"
    return _View(kind="hours", month=month, terms=terms, status=status, locked_reason=None)


def test_the_hours_policy_answers_towards_its_target_and_asks_again() -> None:
    """A yes when the offer brings the hours closer to the target, a no when it doesn't,
    then an ask for the month after next from the hours the answer leaves."""
    policy = replace(REFERENCE, hours=((20, Decimal(40)),))
    shown = _hub(19, job=_job_view("37,5", [_hours_offer(19, "39,5")]))
    yes = {"type": "answer_work_offer", "offer": "hours", "answer": "yes"}
    assert next_action(policy, shown, {"jobs"}, random.Random(0)) == yes
    accepted = _job_view("37,5", [_hours_offer(19, "39,5", status="accepted")])
    action = _hours_action(policy, _hub(19, job=accepted), 19, {"hours_answer"})
    assert action == {"type": "ask_hours", "direction": "more"}
    away = replace(policy, hours=((20, Decimal(10)),))
    shown = _hub(19, job=_job_view("12", [_hours_offer(19, "14")]))
    assert _hours_action(away, shown, 19, set()) == {**yes, "answer": "no"}
    # At the target, with a request waiting, or with no target, nothing is asked.
    assert _hours_action(policy, _hub(19, job=_job_view("40", [])), 19, set()) is None
    waiting = _job_view("12", [], pending="Du har spurt om flere timer.")
    assert _hours_action(policy, _hub(19, job=waiting), 19, set()) is None
    assert _hours_action(REFERENCE, _hub(19, job=_job_view("12", [])), 19, set()) is None
    assert MONEY_CHASER.hours_for(54) == Decimal(10)
    assert MONEY_CHASER.hours_for(55) is None


def test_the_runs_are_deterministic() -> None:
    spec = RunSpec("random 1a", GOAL_1, 20_261_301, replace(REFERENCE, events="random"))
    first, again = play(_game(), spec), play(_game(), spec)
    assert first.error is None
    assert first.months == again.months
    assert first.events_met == again.events_met
    assert (first.net_savings, first.wellbeing) == (again.net_savings, again.wellbeing)


def test_a_run_that_meets_an_unknown_pending_stops_and_the_check_goes_on() -> None:
    # Story 7.7 answers `crisis_step`, so a made-up pending stands in for a future one.
    class FutureGame(Game):
        def show(self, state: BaseModel) -> Any:
            shown = super().show(state)
            if shown.calendar is not None and shown.calendar.month == 4:
                return shown.model_copy(update={"pending": "payment_plan_step"})
            return shown

    base = _game()
    game = FutureGame(base.content, base.library, base.kernel, base.adapter)
    record = play(game, RunSpec("future", GOAL_1, _seed(), REFERENCE))
    assert record.error == "month 4: RunStopped no policy answers pending 'payment_plan_step'"
    assert not record.completed


def test_a_take_the_engine_refuses_though_the_view_showed_it_is_an_open_option_failure() -> None:
    class RefusingGame(Game):
        def apply(self, state: BaseModel, action: Any, seed: int) -> BaseModel:
            if action["type"] == "take_job" and action["option"] == "full_time_job":
                raise ActionRefused("invalid_option")
            return super().apply(state, action, seed)

    base = _game()
    game = RefusingGame(base.content, base.library, base.kernel, base.adapter)
    record = play(game, RunSpec("refused", GOAL_1, _seed(), REFERENCE))
    # The state is unchanged and the run goes on to the end; the hub probe and the
    # policy's own take in month 54 count once.
    assert record.error is None and record.completed
    assert record.refused[0] == "month 54: full_time_job (invalid_option)"
    assert len(record.refused) == len(set(record.refused))


def test_the_hub_probe_finds_a_refused_option_no_policy_takes() -> None:
    """FR-48 for every option the view shows takeable, not only the ones a policy takes:
    no run takes the credit card, so only the probe can see the engine refuse it."""

    class RefusingGame(Game):
        def apply(self, state: BaseModel, action: Any, seed: int) -> BaseModel:
            if action["type"] == "take_card":
                raise ActionRefused("invalid_option")
            return super().apply(state, action, seed)

    base = _game()
    game = RefusingGame(base.content, base.library, base.kernel, base.adapter)
    record = play(game, RunSpec("probed", GOAL_1, _seed(), REFERENCE))
    plain = _played("reference", GOAL_1)
    assert record.error is None and record.completed
    assert record.refused
    assert all(item.endswith(": credit_card (invalid_option)") for item in record.refused)
    # The probe applies on the side: the run plays exactly as without it.
    assert (record.months, record.net_savings) == (plain.months, plain.net_savings)
    assert plain.refused == []
    assert any(name == "credit_card" for _, name, _ in plain.probed)


def test_a_placeable_shift_the_engine_refuses_is_an_open_option_failure() -> None:
    """F3 (#48): the plan view locks a shift that won't fit, so a refused shift it showed
    placeable is FR-48's failure; the run skips it for the month and goes on."""

    class RefusingGame(Game):
        def apply(self, state: BaseModel, action: Any, seed: int) -> BaseModel:
            if action["type"] == "place_shift":
                raise ActionRefused("invalid_option")
            return super().apply(state, action, seed)

    base = _game()
    game = RefusingGame(base.content, base.library, base.kernel, base.adapter)
    record = play(game, RunSpec("shift taker", GOAL_1, _seed(), SHIFT_TAKER))
    assert record.error is None and record.completed
    assert record.shifts_refused
    assert record.refused
    assert all(": one-off shift " in item for item in record.refused)
    assert len(record.refused) == len(set(record.refused))


def test_a_policy_action_the_engine_refuses_stops_the_run() -> None:
    class RefusingGame(Game):
        def apply(self, state: BaseModel, action: Any, seed: int) -> BaseModel:
            if action["type"] == "transfer":
                raise ActionRefused("invalid_option")
            return super().apply(state, action, seed)

    base = _game()
    game = RefusingGame(base.content, base.library, base.kernel, base.adapter)
    record = play(game, RunSpec("refused", GOAL_1, _seed(), REFERENCE))
    assert record.error is not None
    assert record.error.endswith("ActionRefused invalid_option")


# --- the policies on a stub view ------------------------------------------------------------


class _View(BaseModel):
    model_config = {"extra": "allow"}


def _gift_view(amount: int, amounts: list[int]) -> Any:
    options = [_View(option=i, amount=a) for i, a in enumerate(amounts)]
    return _View(pending="setup_gift", gift=_View(amount=amount, options=options))


@pytest.mark.parametrize(("gift", "expected"), [("save_all", 0), ("spend", 2)])
def test_the_gift_policy_reads_the_signed_amounts(gift: GiftChoice, expected: int) -> None:
    policy = replace(REFERENCE, gift=gift)
    shown = _gift_view(10_000, [10_000, -5_000, -9_490, -4_120])
    action = next_action(policy, shown, set(), random.Random(0))
    assert action == {"type": "gift_choice", "option": expected}


def test_the_event_policy_takes_the_first_free_unlocked_option() -> None:
    options = [
        _View(option=0, amount=-2_500, locked=False, action=None),
        _View(option=1, amount=0, locked=True, action=None),
        _View(option=2, amount=0, locked=False, action=None),
    ]
    shown = _View(pending="event", event=_View(event_id="E-001", options=options))
    rng = random.Random(0)
    assert next_action(REFERENCE, shown, set(), rng)["option"] == 2
    assert next_action(replace(REFERENCE, events="first"), shown, set(), rng)["option"] == 0
    assert next_action(replace(REFERENCE, events="last"), shown, set(), rng)["option"] == 2


def _crisis_view(*ids: str, asked: bool = False) -> Any:
    options = [_View(id=id, note="Svar." if asked and id == "ask_family" else None) for id in ids]
    return _View(pending="crisis_step", crisis=_View(step=_View(options=options)))


def test_the_careful_crisis_policy_takes_the_first_offered_in_its_order() -> None:
    """Story 7.7: careful asks family first (until family has answered), then the card,
    the spending level, extra shifts and the moped; the careless runs ignore."""
    rng = random.Random(0)
    offered = ("lower_spending", "card_off", "ask_family", "ignore")
    action = next_action(REFERENCE, _crisis_view(*offered), set(), rng)
    assert action == {"type": "crisis_choice", "option": "ask_family"}
    action = next_action(REFERENCE, _crisis_view(*offered, asked=True), set(), rng)
    assert action["option"] == "card_off"
    assert next_action(REFERENCE, _crisis_view("sell", "ignore"), set(), rng)["option"] == "sell"
    assert next_action(REFERENCE, _crisis_view("ignore"), set(), rng)["option"] == "ignore"
    for policy in CARELESS.values():
        assert next_action(policy, _crisis_view(*offered), set(), rng)["option"] == "ignore"


def test_the_careful_crisis_policy_takes_the_plan_and_a_job_in_its_order() -> None:
    """J1 (#48): the payment plan right after asking family, before turning the card off;
    taking a job with extra shifts, before selling; the NOK 0 run, the player with no job,
    never takes one."""
    rng = random.Random(0)
    offered = ("payment_plan", "card_off", "lower_spending", "ask_family", "ignore")
    assert next_action(REFERENCE, _crisis_view(*offered), set(), rng)["option"] == "ask_family"
    asked = _crisis_view(*offered, asked=True)
    assert next_action(REFERENCE, asked, set(), rng)["option"] == "payment_plan"
    job = _crisis_view("sell", "take_job", "ignore")
    assert next_action(REFERENCE, job, set(), rng)["option"] == "take_job"
    assert next_action(NOK_0, job, set(), rng)["option"] == "sell"
    assert next_action(NOK_0, _crisis_view("take_job", "ignore"), set(), rng)["option"] == "ignore"


def test_the_crisis_coverage_report_names_fits_fallback_and_gaps() -> None:
    """Story 7.7: v1's starter crisis events cover every trigger at every age it occurs."""
    text = crisis_coverage(_game().library)
    assert text.startswith("crisis events per trigger and age (rule 8): below_zero: 15 fits")
    assert "gap" not in text
    assert "missed_minimum: 18 fits, 19 fits" in text


@pytest.mark.parametrize("events", ["free_first", "first", "last", "random"])
def test_the_event_policy_never_picks_an_option_answered_by_its_own_action(
    events: EventChoice,
) -> None:
    """Story 8.6: E-004's «Spør mamma om hjelp» is answered with `ask_family`, which
    `event_choice` refuses, so no policy picks it; it stopped 6 of the 36 runs."""
    options = [
        _View(option=0, amount=-2_500, locked=True, action=None),
        _View(option=1, amount=0, locked=False, action=None),
        _View(option=2, amount=0, locked=False, action="ask_family"),
    ]
    shown = _View(pending="event", event=_View(event_id="E-004", options=options))
    policy = replace(REFERENCE, events=events)
    for seed in range(20):
        assert next_action(policy, shown, set(), random.Random(seed))["option"] == 1


def _hub(month: int, pending: str = "none", **parts: Any) -> Any:
    return _View(pending=pending, calendar=_View(month=month), **parts)


def _phone(*options: str) -> Any:
    return _View(options=[_View(option=o, locked=False) for o in options])


def _mopeds(*models: str) -> Any:
    return _View(moped_offers=[_View(option="moped", model=m, locked=False) for m in models])


class _StubGame:
    """A game whose `apply` records each action and whose `show` after the licence shows
    the mopeds: the hub probe's side branch on a stub (test-v1 has no moped licence)."""

    def __init__(
        self, refuse: str | None = None, pending: str = "none", error: str | None = None
    ) -> None:
        self.applied: list[tuple[str, dict[str, Any]]] = []
        self.refuse = refuse
        self.pending = pending
        self.error = error

    def apply(self, state: Any, action: Any, seed: int) -> Any:
        self.applied.append((state, action))
        if action["type"] == self.refuse:
            raise ActionRefused("invalid_option")
        if action["type"] == self.error:
            raise ValueError("the harness built a bad action")
        return f"after {action['type']}"

    def show(self, state: Any) -> Any:
        if state == "after take_option":
            mopeds = _mopeds("used", "new")
            return _hub(13, self.pending, phone=_phone(), belongings=mopeds)
        return _hub(13)


def _credit(offer: Any = None, card: Any = None, loan: Any = None, warning: Any = None) -> Any:
    if card is not None:
        card = _View(use=card.use, warning=warning)
    return _View(offer=offer, card=card, loan=loan)


def _card_offer(locked: str | None = None) -> Any:
    choices = [_View(mode=m) for m in ("full", "minimum", "fixed")]
    return _View(locked_reason=locked, choices=choices, fixed=_View(min=300))


def _card(on: bool = False, locked: str | None = None) -> Any:
    return _View(use=_View(on=on, locked_reason=locked))


def _loan(current: Any = None, locked: str | None = None, most: int | None = 21_000) -> Any:
    terms = [_View(term=t) for t in (12, 24, 36)]
    offer = _View(locked_reason=locked, max=most, terms=terms)
    return _View(offer=offer, current=current)


def test_the_card_borrower_takes_the_card_at_the_minimum_and_turns_card_use_on() -> None:
    """J1 (#48): from `card_month`, the card when its offer is open, then card use on in
    the month it is taken, never again (a crisis's «card off» stays off)."""
    done: set[str] = set()
    shown = _hub(37, credit=_credit(offer=_card_offer()))
    assert _credit_action(CARD_BORROWER, shown, 37, done) == {
        "type": "take_card",
        "payment": {"mode": "minimum"},
    }
    after = _hub(37, credit=_credit(card=_card()))
    assert _credit_action(CARD_BORROWER, after, 37, done) == {"type": "set_card_use", "on": True}
    assert _credit_action(CARD_BORROWER, after, 37, done) is None
    # A later month with card use off (after «Slå av kortet») leaves it off.
    assert _credit_action(CARD_BORROWER, _hub(45, credit=_credit(card=_card())), 45, set()) is None
    # Before `card_month`, with the offer locked, or with no card policy: no card.
    assert _credit_action(CARD_BORROWER, shown, 36, set()) is None
    locked = _hub(37, credit=_credit(offer=_card_offer("Du trenger fast lønn.")))
    assert _credit_action(CARD_BORROWER, locked, 37, set()) is None
    assert _credit_action(REFERENCE, shown, 37, set()) is None


def test_the_loan_borrower_takes_the_most_over_the_longest_term_once_none_runs() -> None:
    policy = EXTRA_RUNS["loan borrower"]
    shown = _hub(37, credit=_credit(loan=_loan()))
    action = {"type": "take_loan", "amount": 21_000, "term": 36}
    assert _credit_action(policy, shown, 37, set()) == action
    assert _credit_action(policy, shown, 37, {"loan"}) is None
    running = _hub(40, credit=_credit(loan=_loan(current=_View(left=10_000))))
    assert _credit_action(policy, running, 40, set()) is None
    locked = _hub(37, credit=_credit(loan=_loan(locked="Du trenger fast lønn.", most=None)))
    assert _credit_action(policy, locked, 37, set()) is None
    assert _credit_action(policy, shown, 36, set()) is None


def test_the_card_warning_is_answered_by_the_policy_or_with_nothing() -> None:
    """Story 7.6: the warning is the month's event with no library event to show."""
    options = [_View(option=o) for o in ("pay_full", "nothing")]
    warning = _View(options=options)
    shown = _View(pending="event", event=None, credit=_credit(card=_card(on=True), warning=warning))
    rng = random.Random(0)
    answer = {"type": "answer_card_warning", "option": "nothing"}
    assert next_action(CARD_BORROWER, shown, set(), rng) == answer
    paying = replace(CARD_BORROWER, card_warning="pay_full")
    assert next_action(paying, shown, set(), rng) == {**answer, "option": "pay_full"}
    # «Bruk ikke kortet» isn't offered (card use is off): «Ikke gjør noe nå».
    off = replace(CARD_BORROWER, card_warning="use_off")
    assert next_action(off, shown, set(), rng) == answer


def test_the_quit_month_quits_the_job_held_once() -> None:
    policy = EXTRA_RUNS["card borrower, job quit"]
    rest = {"jobs", "experience", "spending"}

    def hub(month: int, locked: str | None = None) -> Any:
        job = _View(current=_View(quit_locked_reason=locked), offers=[], employer_offers=[])
        return _hub(month, job=job, plan=None, plan_version=1)

    done = set(rest)
    assert next_action(policy, hub(40), done, random.Random(0)) == {"type": "quit_job"}
    assert next_action(policy, hub(40), done, random.Random(0))["type"] == "continue"
    assert next_action(policy, hub(41), set(rest), random.Random(0))["type"] == "continue"
    assert next_action(policy, hub(40, "Vent."), set(rest), random.Random(0))["type"] == "continue"


def test_an_open_event_with_nothing_to_show_and_no_warning_stops_the_run() -> None:
    """The warning answer only takes the month's event when a card warning is shown."""
    shown = _View(pending="event", event=None, credit=_credit(card=_card()))
    with pytest.raises(AttributeError):
        next_action(CARD_BORROWER, shown, set(), random.Random(0))


def _plan_shifts(*items: tuple[str, bool, str | None]) -> Any:
    shifts = [_View(id=i, placed=placed, locked_reason=locked) for i, placed, locked in items]
    return _View(shifts=shifts)


def test_the_shift_taker_says_yes_to_extra_shifts_and_places_each_one_off_shift() -> None:
    """F3 (#48): yes to the month's open extra-shift offer, then each one-off shift the plan
    view shows placeable (not placed, not locked); a shift the engine refused this month
    (`SHIFT_TRIED`) is skipped for the next."""
    offer = _View(kind="extra_shifts", month=36, status="open", locked_reason=None)
    job = _View(employer_offers=[offer])
    plan = _plan_shifts(
        ("evening_shift", True, None),
        ("restocking", False, "For mange timer: du kan jobbe høyst 52 t i desember."),
        ("stocktaking", False, None),
        ("x", False, None),
    )
    shown = _View(pending="none", calendar=_View(month=36), job=job, plan=plan, plan_version=4)
    done: set[str] = set()
    assert _shifts_action(SHIFT_TAKER, shown, 36, done) == {
        "type": "answer_work_offer",
        "offer": "extra_shifts",
        "answer": "yes",
    }
    place = {"type": "place_shift", "shift": "stocktaking", "plan_version": 4}
    assert _shifts_action(SHIFT_TAKER, shown, 36, done) == place
    tried = {*done, f"{SHIFT_TRIED}stocktaking"}
    assert _shifts_action(SHIFT_TAKER, shown, 36, tried) == {**place, "shift": "x"}
    # Last month's offer, every shift tried, or no shift policy: nothing.
    tried_all = {"extra_answer", f"{SHIFT_TRIED}stocktaking", f"{SHIFT_TRIED}x"}
    assert _shifts_action(SHIFT_TAKER, shown, 37, tried_all) is None
    assert _shifts_action(REFERENCE, shown, 36, set()) is None


@pytest.mark.parametrize("name", list(EXTRA_RUNS))
def test_the_borrower_and_shift_runs_play_to_the_end_on_test_v1(name: str) -> None:
    """J1 and F3 (#48), on test-v1: each run completes, and uses what it is for."""
    record = _played(name, GOAL_1)
    assert record.error is None and record.completed and record.refused == []
    kinds = {kind for _, kind, _ in record.taken}
    policy = EXTRA_RUNS[name]
    if policy.card_month is not None:
        assert (policy.card_month, "take_card", "minimum") in record.taken
        assert (policy.card_month, "set_card_use", "True") in record.taken
    if policy.loan_month is not None:
        assert "take_loan" in kinds and record.debt > 0
    if policy.quit_month is not None:
        assert (policy.quit_month, "quit_job", "quit_job") in record.taken
        assert any(option == "payment_plan" for _, option in record.crisis_steps)
    if policy.one_off_shifts:
        assert "place_shift" in kinds and record.shift_pay > 0
        assert record.extra_shifts_taken
        assert record.wages > _played("reference", GOAL_1).wages
        # The plan view locks a shift that won't fit, so the engine refuses none.
        assert record.shifts_refused == []
    report = run_reports(_game(), [_played(s.name, s.goal) for s in catalogue(_seed)])
    line = next(r for r in report if "borrower and shift runs" in r)
    assert f"{name}: crises " in line


def test_the_card_offer_is_takeable_with_its_first_payment_choice() -> None:
    def credit(locked: str | None, *modes: str) -> Any:
        choices = [_View(mode=m) for m in modes]
        return _View(offer=_View(locked_reason=locked, choices=choices, fixed=_View(min=300)))

    full = _takeable(_hub(40, credit=credit(None, "full", "minimum", "fixed")))
    assert full == [("credit_card", {"type": "take_card", "payment": {"mode": "full"}})]
    fixed = _takeable(_hub(40, credit=credit(None, "fixed")))
    assert fixed[0][1]["payment"] == {"mode": "fixed", "amount": 300}
    assert _takeable(_hub(40, credit=credit("Du trenger fast lønn.", "full"))) == []
    assert _takeable(_hub(40, credit=_View(offer=None))) == []


def test_the_consumer_loan_is_takeable_with_the_most_over_its_first_term() -> None:
    """J1 (#48): the loan's offer is probed like the card's (FR-48)."""
    loan = _takeable(_hub(40, credit=_View(offer=None, loan=_loan())))
    assert loan == [("consumer_loan", {"type": "take_loan", "amount": 21_000, "term": 12})]
    locked = _loan(locked="Du har allerede et lån.", most=None)
    assert _takeable(_hub(40, credit=_View(offer=None, loan=locked))) == []


def test_the_gift_moped_is_takeable_while_its_card_isnt_locked() -> None:
    def belongings(locked: bool) -> Any:
        return _View(moped_offers=[], gift=_View(locked=locked))

    assert _takeable(_hub(16, belongings=belongings(False))) == [
        ("gift_moped", {"type": "take_gift_moped"})
    ]
    assert _takeable(_hub(16, belongings=belongings(True))) == []


def test_the_probe_tries_the_mopeds_from_the_state_after_the_licence() -> None:
    """Item 3 of #407's review: no policy takes the licence, so the mopeds it unlocks are
    probed from the state after it, once per game year."""
    game: Any = _StubGame(refuse="buy_moped")
    record = RunRecord(RunSpec("stub", GOAL_1, 1, REFERENCE))
    _probe(game, "state", _hub(13, phone=_phone("moped_licence")), 1, record)
    assert game.applied == [
        ("state", {"type": "take_option", "option": "moped_licence"}),
        ("after take_option", {"type": "buy_moped", "model": "used"}),
        ("after take_option", {"type": "buy_moped", "model": "new"}),
    ]
    assert record.refused == [
        "month 13: moped (used) after moped_licence (invalid_option)",
        "month 13: moped (new) after moped_licence (invalid_option)",
    ]
    # Once per game year: the next hub of the year probes the licence, not the branch.
    game.applied.clear()
    _probe(game, "state", _hub(14, phone=_phone("moped_licence")), 1, record)
    assert [action["type"] for _, action in game.applied] == ["take_option"]


def test_the_probe_skips_the_branch_when_the_state_after_has_an_open_step() -> None:
    """Item 1 of #407's second review: options shown under an open step wait for its
    answer, so taking them there would give false FR-48 failures."""
    game: Any = _StubGame(refuse="buy_moped", pending="event")
    record = RunRecord(RunSpec("stub", GOAL_1, 1, REFERENCE))
    _probe(game, "state", _hub(13, phone=_phone("moped_licence")), 1, record)
    assert [action["type"] for _, action in game.applied] == ["take_option"]
    assert record.refused == []


def test_an_error_that_isnt_a_refusal_stops_the_run_not_the_check() -> None:
    """Item 2 of #407's second review: only `ActionRefused` is an open-option failure;
    another error (a bad action the harness built) stops the run, so its gates warn."""
    game: Any = _StubGame(error="take_job")
    record = RunRecord(RunSpec("stub", GOAL_1, 1, REFERENCE))
    job = _View(offers=[_View(option="summer_job", locked_reason=None)])
    with pytest.raises(ValueError):
        _probe(game, "state", _hub(18, job=job), 1, record)
    assert record.refused == []

    class BrokenGame(Game):
        def apply(self, state: BaseModel, action: Any, seed: int) -> BaseModel:
            if action["type"] == "take_card":
                raise ValueError("the harness built a bad action")
            return super().apply(state, action, seed)

    base = _game()
    broken = BrokenGame(base.content, base.library, base.kernel, base.adapter)
    stopped = play(broken, RunSpec("broken", GOAL_1, _seed(), REFERENCE))
    assert stopped.error is not None and "the harness built a bad action" in stopped.error
    assert stopped.refused == [] and not stopped.completed


def test_the_probe_runs_again_when_the_months_takeable_set_changes() -> None:
    """Item 4 of #407's review: an option that becomes takeable later in the month (after
    a policy's action at the same hub) is probed, and so is each option again."""
    game: Any = _StubGame()
    record = RunRecord(RunSpec("stub", GOAL_1, 1, REFERENCE))
    job = _View(offers=[_View(option="summer_job", locked_reason=None)])
    _probe(game, "state", _hub(18, job=job), 1, record)
    _probe(game, "state", _hub(18, job=job), 1, record)
    assert len(game.applied) == 1
    _probe(game, "state", _hub(18, job=job, belongings=_mopeds("used")), 1, record)
    assert [action["type"] for _, action in game.applied] == ["take_job", "buy_moped", "take_job"]


def test_a_policy_sets_its_spending_level_the_month_before_it_applies() -> None:
    policy = replace(REFERENCE, spending=((1, "high"), (55, "low")))
    assert [policy.level_for(month) for month in (1, 54, 55, 60)] == [
        "high",
        "high",
        "low",
        "low",
    ]
    assert RUN_21C.level_for(30) == "low"
    assert goal_3(REFERENCE).experience_month == 56
    assert isinstance(REFERENCE, Policy)


# --- the run gates on stub records -------------------------------------------------------------


def _months(empty: tuple[int, ...] = (), no_invitation: tuple[int, ...] = ()) -> list[MonthRecord]:
    return [
        MonthRecord(
            month=month,
            active=month > 1 and month % 3 == 1,
            event=None if month in empty or not (month > 1 and month % 3 == 1) else "E-001",
            invitations=0 if month in no_invitation else 1,
            invitation_eligible=month not in no_invitation,
        )
        for month in range(1, 61)
    ]


def _arrived(*ids: str) -> list[ScheduledFollowUp]:
    return [
        ScheduledFollowUp(id=id, version=1, opener="E-000", opened=4, due=7, status="arrived")
        for id in ids
    ]


def _records(**changes: dict[str, Any]) -> list[RunRecord]:
    """A record per catalogue run that passes every gate, with `changes` by run key."""
    records = []
    for index, spec in enumerate(catalogue(lambda name: 1)):
        record = RunRecord(spec)
        if spec.skipped is None:
            reference = spec.name in ("reference", "second reference", "21c")
            record.completed = True
            record.months = _months()
            record.goal_1 = record.goal_2 = record.goal_reached = reference
            record.follow_ups = _arrived("E-101", "E-102", "E-103")
            if spec.name.startswith("same seed") and spec.name.endswith("last"):
                record.follow_ups = _arrived("E-101", "E-102", "E-104")
            # Each random run meets its own events.
            record.regular_events = frozenset({f"E-{index}-1", f"E-{index}-2", "E-001"})
        for name, value in changes.get(spec.key, {}).items():
            setattr(record, name, value)
        records.append(record)
    return records


def _gates(records: list[RunRecord]) -> dict[str, GateResult]:
    return {gate.id: gate for gate in run_gates(_game(), records)}


CHASER_WON = {
    "goal_1": True,
    "net_savings": 415_355,
    "wellbeing_by_goal": {"save_big": 36, "debt_free": 40, "experience": 31},
}


def test_the_run_gates_pass_on_records_that_meet_them() -> None:
    gates = _gates(_records(**{HOLLOW_WIN_KEY: CHASER_WON}))
    assert {gate_id for gate_id, gate in gates.items() if not gate.passed} == set()
    # 26c's goal 2 figure, 46, is the highest.
    gate = gates["hollow_win"]
    assert (gate.actual, gate.skipped, gate.stopped) == (46, None, None)
    assert gate.detail == (
        "goals 1/2/3: money chaser (26c) at the activity limits 42/46/37; hollow win (17b) "
        "played 36/40/31, goal 1 reached, net savings NOK 415,355"
    )
    assert gates["follow_ups_per_run"].actual == 3
    assert all(gate.library == "test-v1" and not gate.frozen for gate in gates.values())


def test_any_goal_at_50_or_above_fails_the_hollow_win_gate() -> None:
    """FR-33: the highest figure over goals 1, 2 and 3, of 26c and of the played run."""
    played = {**CHASER_WON, "wellbeing_by_goal": {"save_big": 36, "debt_free": 52}}
    gate = _gates(_records(**{HOLLOW_WIN_KEY: played}))["hollow_win"]
    assert (gate.actual, gate.limit, gate.passed, gate.status) == (52, 49, False, "WARN")
    over = SetResults(
        {
            name: {fill: {**values, "experience": 50} for fill, values in fills.items()}
            for name, fills in set_results(_game()).by_run.items()
        }
    )
    records = _records(**{HOLLOW_WIN_KEY: CHASER_WON})
    gate = {g.id: g for g in run_gates(_game(), records, over)}["hollow_win"]
    assert (gate.actual, gate.passed) == (50, False)


def test_a_money_chaser_that_isnt_a_win_stops_the_hollow_win_gate() -> None:
    """A hollow win is a win: a played money chaser that stopped, didn't complete or missed
    goal 1 leaves the gate stopped, never passed."""
    error = "month 30: RunStopped no policy answers pending 'crisis_step'"
    cases = {
        "missed": (
            {"goal_1": False, "net_savings": 90_000},
            "goal 1 missed (net savings NOK 90,000)",
        ),
        "stopped": ({"error": error, "completed": False}, error),
        "ended": ({"goal_1": True, "completed": False}, "the life didn't complete"),
    }
    for name, (changes, reason) in cases.items():
        gate = _gates(_records(**{HOLLOW_WIN_KEY: {**CHASER_WON, **changes}}))["hollow_win"]
        assert gate.stopped is not None and reason in gate.stopped, name
        assert gate.stopped.startswith(HOLLOW_WIN_KEY), name
        assert not gate.passed, name
        # 26c is still judged.
        assert gate.actual == 46, name


def test_goal_reachability_names_each_goal_a_run_misses_or_reaches() -> None:
    gates = _gates(
        _records(
            **{
                "second reference (goal 1)": {"goal_2": False},
                "careless b (goal 3)": {"goal_reached": True},
            }
        )
    )
    gate = gates["goal_reachability"]
    assert (gate.actual, gate.passed, gate.status) == (2, False, "WARN")
    assert gate.detail is not None
    assert gate.detail.startswith("second reference: goal 2 missed; careless b: goal 3 reached")


def test_a_stopped_run_reports_on_the_gates_that_read_it() -> None:
    error = "month 4: RunStopped no policy answers pending 'crisis_step'"
    gates = _gates(_records(**{"careless a (goal 1)": {"error": error, "completed": False}}))
    for gate_id in ("goal_reachability", "months_without_event", "follow_ups_per_run"):
        gate = gates[gate_id]
        assert gate.stopped == f"careless a (goal 1): {error}", gate_id
        assert not gate.passed
        assert f"the run stopped: careless a (goal 1): {error}" in gate.line()
    # The random and same-seed gates don't read it, and the open-option gate counts refusals.
    assert gates["random_pair_overlap"].passed
    assert gates["open_options"].passed


def test_a_stopped_run_goal_reachability_doesnt_judge_leaves_it_unstopped() -> None:
    """Item 5 of #407's review: the second reference run's goal 3 run isn't judged by the
    goal gate, so it can't mark it stopped; the gates that read it still do."""
    error = "month 4: RunStopped no policy answers pending 'crisis_step'"
    key = "second reference (goal 3)"
    gates = _gates(_records(**{key: {"error": error, "completed": False}}))
    assert gates["goal_reachability"].stopped is None
    assert gates["goal_reachability"].passed
    assert gates["months_without_event"].stopped == f"{key}: {error}"


def test_a_stopped_run_never_fails_the_open_option_gate_and_is_named_in_it() -> None:
    """Item 4 of #407's second review: the gate fails only on refusals; the hubs probed and
    the runs that stopped before the end are in its detail."""
    error = "month 4: RunStopped no policy answers pending 'crisis_step'"
    probed = {(4, "summer_job", frozenset({"summer_job"})), (7, "x", frozenset({"x"}))}
    records = _records(
        **{
            "careless a (goal 1)": {"error": error, "completed": False},
            "reference (goal 1)": {"probed": probed},
        }
    )
    gate = _gates(records)["open_options"]
    assert (gate.passed, gate.status, gate.stopped) == (True, "ok", None)
    played = sum(1 for r in records if r.played)
    assert gate.detail == (
        f"2 hubs probed over {played} runs; stopped before the end, their later hubs "
        "unprobed: careless a (goal 1)"
    )


def test_a_failed_seed_search_stops_only_its_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """Item 3 of #407's second review and #455: a run whose seed search fails is stopped
    with the reason (both goals); the pairs and the other runs still play."""
    searched: list[str] = []
    played: list[str] = []

    def search(game: Game, name: str) -> int:
        searched.append(name)
        if name == "careless a":
            raise RunStopped("no seed draws the smallest pengegave")
        return 1

    def stub_play(game: Game, spec: RunSpec) -> RunRecord:
        played.append(spec.key)
        return RunRecord(spec, months=_months(), completed=True)

    monkeypatch.setattr(seeded_runs_module, "gift_seed", search)
    monkeypatch.setattr(seeded_runs_module, "play", stub_play)
    gates = {g.id: g for g in seeded_runs(_content(), _game().library, KERNEL).gates}
    reason = "the seed search: RunStopped no seed draws the smallest pengegave"
    assert gates["goal_reachability"].stopped == (
        f"careless a (goal 1): {reason}; careless a (goal 3): {reason}"
    )
    assert gates["random_pair_overlap"].stopped is None
    assert gates["same_seed_follow_up"].stopped is None
    # Searched once per run name, never for the pairs; every other run played.
    assert len(searched) == len(set(searched)) == 17 + len(EXTRA_RUNS)
    assert not set(searched) & _pair_names()
    keys = {spec.key for spec in catalogue(lambda name: 1)}
    assert set(played) == keys - {"careless a (goal 1)", "careless a (goal 3)"}


def test_more_than_one_empty_active_month_in_a_run_fails_the_event_gate() -> None:
    gates = _gates(_records(**{"NOK 0 (goal 1)": {"months": _months(empty=(31, 34))}}))
    gate = gates["months_without_event"]
    assert (gate.actual, gate.limit, gate.at_most, gate.passed) == (2, 1, True, False)
    assert gate.detail == "most in NOK 0 (goal 1): months 31, 34"
    one = _gates(_records(**{"NOK 0 (goal 1)": {"months": _months(empty=(31,))}}))
    assert one["months_without_event"].passed


def test_three_months_a_year_with_no_eligible_invitation_fail_the_invitation_gate() -> None:
    months = _months(no_invitation=(49, 50, 60))
    gate = _gates(_records(**{"1 slots (goal 1)": {"months": months}}))["months_without_invitation"]
    assert (gate.actual, gate.passed) == (3, False)
    assert gate.detail == "most in 1 slots (goal 1) at 19: months 49, 50, 60"
    # Two in one year and one in the next pass.
    months = _months(no_invitation=(47, 48, 49))
    assert _gates(_records(**{"1 slots (goal 1)": {"months": months}}))[
        "months_without_invitation"
    ].passed


def test_random_pairs_sharing_more_than_two_thirds_fail_the_variety_gate() -> None:
    shared = frozenset({"E-001", "E-002", "E-003"})
    gates = _gates(
        _records(
            **{
                "random 1a (goal 1)": {"regular_events": shared},
                "random 1b (goal 1)": {"regular_events": shared | {"E-004"}},
            }
        )
    )
    gate = gates["random_pair_overlap"]
    assert (gate.actual, gate.passed) == (1, False)
    assert gate.detail is not None and "pair 1 shares 3 of 3" in gate.detail
    # Exactly two-thirds passes.
    two_thirds = _gates(
        _records(
            **{
                "random 1a (goal 1)": {"regular_events": shared},
                "random 1b (goal 1)": {"regular_events": frozenset({"E-001", "E-002", "E-009"})},
            }
        )
    )
    assert two_thirds["random_pair_overlap"].passed


def test_a_same_seed_pair_with_the_same_follow_ups_fails_the_variety_gate() -> None:
    same = _arrived("E-101")
    gates = _gates(
        _records(
            **{
                "same seed 2 first (goal 1)": {"follow_ups": same},
                "same seed 2 last (goal 1)": {"follow_ups": same},
            }
        )
    )
    gate = gates["same_seed_follow_up"]
    assert (gate.actual, gate.passed, gate.detail) == (
        1,
        False,
        "pairs with the same follow-ups: 2",
    )


def test_an_open_option_refusal_fails_the_check_even_unfrozen() -> None:
    records = _records(**{"reference (goal 1)": {"refused": ["month 54: full_time_job (x)"]}})
    gate = _gates(records)["open_options"]
    assert (gate.kind, gate.actual, gate.passed, gate.blocking, gate.status) == (
        "open_option",
        1,
        False,
        True,
        "FAIL",
    )
    assert gate.detail is not None
    assert gate.detail.startswith("reference (goal 1): month 54: full_time_job (x); ")


def test_the_reports_name_every_report_of_fr_58() -> None:
    reports = run_reports(_game(), _records())
    starts = [report.split(": ", 1)[1].split(":")[0] for report in reports]
    assert starts == [
        "reference run, no activities",
        "second reference run, free activities and the cheapest paid one",
        "careless runs (worked example 21), net savings at 20",
        "free-option share before 18 (NOK 0 run)",
        "drawn events left at each game year's last active month (least over the runs)",
        "dropped follow-ups (FR-46c)",
        "ending wellbeing with 1-4 free activities a month",
        "invitations arrived per game year (least / average over the runs)",
        "crisis events per trigger and age (rule 8)",
        "borrower and shift runs (J1, F3, #48)",
        "run 21c (low spending, the gift kept)",
        "worked example 17b's money chaser and boundary runs",
    ]
    run_21c = next(r for r in reports if "run 21c" in r)
    sets = set_results(_game())
    fills = " / ".join(
        "/".join(
            str(sets.get(RUN_21C_SET, fill)[goal])
            for goal in ("save_big", "debt_free", "experience")
        )
        for fill in ("none", "limits", "best_free")
    )
    assert run_21c.endswith(
        "; as a set state (rule 12 alone, no events), goals 1/2/3 without activities / at the "
        f"activity limits / with the best free activities: {fills}"
    )
