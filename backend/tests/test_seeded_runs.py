"""The content check's seeded runs (Story 8.11, FR-58, FR-9b, AD-7, AD-21).

The runs play the repo's play library v1 through the real kernel, purely: the content
check, like the seed-state check, is allowed to load a play library (AD-7). The gates
are also checked on stub records, so their rules don't depend on today's library.
"""

import random
from dataclasses import replace
from functools import cache
from typing import Any

import pytest
from pydantic import BaseModel, TypeAdapter

from app import cli
from app.registry import build_kernel
from app.seeded_runs import (
    A2_MISSING,
    CARELESS,
    GOAL_1,
    GOAL_3,
    HOURS_MISSING,
    REFERENCE,
    RUN_21C,
    Game,
    GiftChoice,
    MonthRecord,
    Policy,
    RunRecord,
    RunSpec,
    catalogue,
    goal_3,
    next_action,
    play,
    reference_seed,
    run_gates,
    run_reports,
)
from app.shared.content.check_runner import GATE_KINDS, GateResult
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import ContentSet
from app.shared.engine.follow_ups import ScheduledFollowUp
from app.shared.engine.ledger import year_of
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
    return Game(content, content.libraries["v1"], KERNEL, TypeAdapter(KERNEL.action_type))


@cache
def _seed() -> int:
    return reference_seed(_game())


@cache
def _played(name: str, goal: str) -> RunRecord:
    spec = next(s for s in catalogue(_seed()) if s.name == name and s.goal == goal)
    return play(_game(), spec)


# --- the repo, end to end ----------------------------------------------------------------------


def test_repo_check_with_the_runs_exits_0_and_prints_every_gate_and_report(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """AC 1: today's repo passes (the CLI prints the time it took); every run gate warns,
    skips or passes (none fails while v1 is unfrozen), and every report is written."""
    assert cli.main(["content", "check"]) == 0
    out = capsys.readouterr().out
    lines = out.splitlines()
    for gate in GATE_KINDS:
        shown = [line for line in lines if line.split(" library/v1: ")[-1].startswith(gate)]
        shown += [line for line in lines if f"[{gate}]" in line and "library/v1:" in line]
        assert shown, gate
        assert all(line.split()[0] in ("ok", "WARN", "SKIP") for line in shown), shown
    assert "ok    library/v1: open_options: 0 (at most 0)" in out
    assert "SKIP  library/v1: hollow_win: skipped: " in out
    for report in (
        "reference run, no activities: goal 1 ",
        "second reference run, free activities and the cheapest paid one: goal 1 ",
        "careless runs (worked example 21), net savings at 20: a NOK ",
        "free-option share before 18 (NOK 0 run): ",
        "LK20 aims covered: ",
        "drawn events left at each game year's last active month (least over the runs): 15: ",
        "dropped follow-ups (FR-46c): ",
        "ending wellbeing with 1-4 free activities a month: 1: ",
        "invitations arrived per game year (least / average over the runs): 15: ",
        "run 21c (low spending, the gift kept): goal 1 ",
        "worked example 17b's money chaser and boundary runs: not playable yet",
    ):
        assert f"REPORT library/v1: {report}" in out, report
    # The runs play only the candidate libraries, never test-v1.
    assert "library/test-v1: open_options" not in out
    assert "content check passed: 0 schema errors, 0 failed gates" in out
    assert "content check took " in out


def test_no_runs_leaves_the_run_gates_out(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["content", "check", "--no-runs"]) == 0
    out = capsys.readouterr().out
    assert "open_options" not in out
    assert "REPORT library/v1: reference run" not in out
    assert "regular events [regular_events]" in out


# --- the policies on the play library -----------------------------------------------------------


def test_the_reference_seed_draws_the_smallest_pengegave() -> None:
    game = _game()
    seed = _seed()
    state = game.start("check", GOAL_1, seed)
    shown = game.show(state)
    state = game.apply(state, {"type": "avatar_choice", "look": shown.avatar.looks[0].id}, seed)
    figures = _content().configs["v1"].figures
    assert game.show(state).gift.amount == figures.pengegave_min.value == 10_000


def test_the_reference_run_follows_worked_example_20_and_reaches_every_goal() -> None:
    """AC 2: the gift saved, the summer jobs in their offer months, part-time taken in 19
    (from 20), full-time in 54 (from 55), the experience in 56, normal spending all the way
    (never set), and the run's own unexpected expenses."""
    goal_1_run = _played("reference", GOAL_1)
    goal_3_run = _played("reference", GOAL_3)
    assert goal_1_run.error is None and goal_3_run.error is None
    assert goal_1_run.completed and goal_3_run.completed
    jobs = [(month, what) for month, kind, what in goal_3_run.taken if kind != "gift_choice"]
    assert jobs == [
        (18, "summer_job"),
        (19, "part_time_job_after_school"),
        (30, "summer_job"),
        (42, "summer_job"),
        (54, "full_time_job"),
        (56, "experience"),
    ]
    assert (goal_1_run.goal_1, goal_1_run.goal_2, goal_3_run.goal_reached) == (True, True, True)
    assert goal_1_run.ending == "real_win"
    second = _played("second reference", GOAL_1)
    assert (second.goal_1, second.goal_2) == (True, True)


@pytest.mark.parametrize("name", list(CARELESS))
def test_each_careless_run_misses_every_goal(name: str) -> None:
    """AC 2, as measured on v1: each careless run of worked example 21 the kernel can
    play misses goals 1, 2 and 3."""
    goal_1_run = _played(f"careless {name}", GOAL_1)
    goal_3_run = _played(f"careless {name}", GOAL_3)
    assert goal_1_run.error is None and goal_3_run.error is None
    assert (goal_1_run.goal_1, goal_1_run.goal_2, goal_3_run.goal_reached) == (False, False, False)


def test_the_month_records_match_the_state_of_a_real_run() -> None:
    """Each month record of the reference run (goal 1) against the state it was read from:
    the month's event is the selection step's pick, v1 leaves some active months empty
    today, and month 58 still has an invitation that hasn't arrived in game year 19."""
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
    for month in record.months:
        selection = section(states[month.month], SelectionSection)
        picked = selection.event.id if selection.event and selection.month == month.month else None
        if month.active:
            assert month.event == picked, month.month
    assert any(m.active and m.event is None for m in record.months)

    library = game.library
    at_58 = next(m for m in record.months if m.month == 58)
    assert (at_58.invitations, at_58.invitation_eligible) == (0, True)
    arrived_at_19 = {
        m.id
        for m in section(states[58], MessagesSection).arrived
        if year_of(m.month) == year_of(58)
    }
    general = [
        m.id
        for m in library.messages.values()
        if m.kind == "invitation"
        and m.arrival.type == "drawn"
        and not m.arrival.requires_flags
        and m.arrival.age.to_months >= 19 * 12 + 9
    ]
    assert set(general) - arrived_at_19
    at_13 = next(m for m in record.months if m.month == 13)
    assert at_13.invitations > 0 and at_13.invitation_eligible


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


def test_a_run_the_kernel_cant_play_is_skipped_with_its_reason() -> None:
    specs = {s.key: s for s in catalogue(_seed())}
    assert specs["careless a2 (goal 1)"].skipped == A2_MISSING
    assert specs["hollow win (17b) (goal 1)"].skipped == HOURS_MISSING
    record = play(_game(), specs["careless a2 (goal 1)"])
    assert (record.played, record.months, record.error) == (False, [], None)


def test_the_runs_are_deterministic() -> None:
    spec = RunSpec("random 1a", GOAL_1, 20_261_301, replace(REFERENCE, events="random"))
    first, again = play(_game(), spec), play(_game(), spec)
    assert first.error is None
    assert first.months == again.months
    assert first.events_met == again.events_met
    assert (first.net_savings, first.wellbeing) == (again.net_savings, again.wellbeing)


def test_a_run_that_meets_an_unknown_pending_stops_and_the_check_goes_on() -> None:
    class CrisisGame(Game):
        def show(self, state: BaseModel) -> Any:
            shown = super().show(state)
            if shown.calendar is not None and shown.calendar.month == 4:
                return shown.model_copy(update={"pending": "crisis_step"})
            return shown

    base = _game()
    game = CrisisGame(base.content, base.library, base.kernel, base.adapter)
    record = play(game, RunSpec("crisis", GOAL_1, _seed(), REFERENCE))
    assert record.error == "month 4: RunStopped no policy answers pending 'crisis_step'"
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
    no run takes the moped licence, so only the probe can see the engine refuse it."""

    class RefusingGame(Game):
        def apply(self, state: BaseModel, action: Any, seed: int) -> BaseModel:
            if action == {"type": "take_option", "option": "moped_licence"}:
                raise ActionRefused("invalid_option")
            return super().apply(state, action, seed)

    base = _game()
    game = RefusingGame(base.content, base.library, base.kernel, base.adapter)
    record = play(game, RunSpec("probed", GOAL_1, _seed(), REFERENCE))
    plain = _played("reference", GOAL_1)
    assert record.error is None and record.completed
    assert record.refused
    assert all(item.endswith(": moped_licence (invalid_option)") for item in record.refused)
    # The probe applies on the side: the run plays exactly as without it.
    assert (record.months, record.net_savings) == (plain.months, plain.net_savings)
    assert plain.refused == []
    assert any(name == "moped_licence" for _, name in plain.probed)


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
        _View(option=0, amount=-2_500, locked=False),
        _View(option=1, amount=0, locked=True),
        _View(option=2, amount=0, locked=False),
    ]
    shown = _View(pending="event", event=_View(event_id="E-001", options=options))
    rng = random.Random(0)
    assert next_action(REFERENCE, shown, set(), rng)["option"] == 2
    assert next_action(replace(REFERENCE, events="first"), shown, set(), rng)["option"] == 0
    assert next_action(replace(REFERENCE, events="last"), shown, set(), rng)["option"] == 2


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
    for index, spec in enumerate(catalogue(1)):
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


def test_the_run_gates_pass_on_records_that_meet_them() -> None:
    gates = _gates(_records())
    assert {gate_id for gate_id, gate in gates.items() if not gate.passed} == {"hollow_win"}
    assert gates["hollow_win"].skipped == HOURS_MISSING
    assert gates["follow_ups_per_run"].actual == 3
    assert all(gate.library == "v1" and not gate.frozen for gate in gates.values())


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
    assert gate.detail == "reference (goal 1): month 54: full_time_job (x)"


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
        "run 21c (low spending, the gift kept)",
        "worked example 17b's money chaser and boundary runs",
    ]
