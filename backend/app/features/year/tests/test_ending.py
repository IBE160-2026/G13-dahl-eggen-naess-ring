"""The ending at 20 (Story 4.4): `decide`, the stored ending, the view and the fact, row by
row of the spec's I/O matrix and worked example 18, on a stub goal slice. Balances, the
wellbeing months and rule 8's month-end records are prepared on the state (the card and
the loans come with Epic 7); a slice's tests never import another slice (AD-21). The real
kernel with v1's words is `backend/tests/test_ending.py`.
"""

import uuid
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict

from app.features.year import contrib
from app.features.year.engine.ending import (
    EndingRecord,
    YearSection,
    decide,
    ending_for,
    ending_of,
    stored_ending,
)
from app.features.year.engine.view import EndingView, YearPart
from app.shared.engine.actions import ContinueAction
from app.shared.engine.facts import merged_facts
from app.shared.engine.goals import GoalResult, GoalsSection
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.state import (
    LAST_MONTH,
    GameCore,
    load_state,
    new_state,
    section,
    with_section,
)
from app.shared.engine.triggers import MonthEndTriggers, Trigger, TriggersSection
from app.shared.engine.view import view
from app.shared.engine.wellbeing import MonthWellbeing, WellbeingSection
from app.shared.tests.engine_fixtures import content_set

SEED = 11
NBSP = "\u00a0"
THRESHOLD = 50
BELOW_ZERO: tuple[Trigger, ...] = ("below_zero",)


class Stub(BaseModel):
    """The facts `life` and `phone` provide: the goal and the experience's purchase."""

    model_config = ConfigDict(frozen=True)
    goal: str | None = "save_big"
    bought: bool = False


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("goal")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("life_goal", 10, lambda state: section(state, Stub).goal)
    builder.add_fact("avatar_done", 11, lambda state: True)
    builder.add_fact("gift_done", 12, lambda state: True)
    builder.add_fact("experience_bought", 13, lambda state: section(state, Stub).bought)
    builder.add_slice("year")
    contrib.contribute(builder)
    return builder.build()


KERNEL = _kernel()
CONFIG = content_set().configs["v1"]


def _state(
    goal: str | None = "save_big",
    *,
    bought: bool = False,
    status: str = "completed",
    current: int = 0,
    savings: int = 0,
    wellbeing: int | list[int] | None = 70,
    triggers: tuple[tuple[int, tuple[Trigger, ...]], ...] = ((59, ()), (60, ())),
    lowest: int | None = None,
) -> Any:
    """A life after month 60 (or in it, `status="active"`): balances, the scores of months
    19-60 (one score for all, or one per month), and rule 8's last two month-ends."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    core = section(state, GameCore).model_copy(
        update={"current_month": LAST_MONTH, "status": status}
    )
    state = with_section(with_section(state, core), Stub(goal=goal, bought=bought))
    book = section(state, LedgerSection).model_copy(
        update={
            "month": LAST_MONTH,
            "current": Balance(amount=current, parts={"system:pengegave": current})
            if current > 0
            else Balance(amount=current),
            "savings": Balance(amount=savings, parts={"system:pengegave": savings})
            if savings > 0
            else Balance(amount=savings),
        }
    )
    state = with_section(state, book)
    if wellbeing is not None:
        scores = wellbeing if isinstance(wellbeing, list) else [wellbeing] * 42
        parts = {"stress": 20, "free_time": 100, "social": 60}
        # Months before 19 never count: give them a score far from the threshold.
        early = [MonthWellbeing(month=m, score=99, **parts) for m in range(1, 19)]
        late = [MonthWellbeing(month=19 + i, score=s, **parts) for i, s in enumerate(scores)]
        state = with_section(state, WellbeingSection(months=early + late))
    else:
        state = with_section(state, WellbeingSection(months=[]))
    records = [MonthEndTriggers(month=month, true=true) for month, true in triggers]
    previous = records[0] if len(records) == 2 else None
    state = with_section(
        state, TriggersSection(previous=previous, latest=records[-1] if records else None)
    )
    return with_section(state, GoalsSection(lowest_available_from_49=lowest))


def _ending(state: Any) -> EndingRecord:
    return ending_for(state, merged_facts(state, KERNEL), CONFIG)


def _view(state: Any) -> EndingView | None:
    shown = view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    part = shown.year  # type: ignore[attr-defined]
    assert isinstance(part, YearPart)
    return part.ending


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return apply(state, action, content_set(), SEED, KERNEL)


def _scores(total: int) -> list[int]:
    """42 scores for months 19-60 summing to `total`."""
    base, rest = divmod(total, 42)
    return [base + 1] * rest + [base] * (42 - rest)


# --- decide: FR-41's order -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("loss", "reached", "wellbeing", "kind"),
    [
        (True, True, 90, "loss"),
        (True, False, 10, "loss"),
        (False, True, THRESHOLD, "real_win"),
        (False, True, THRESHOLD - 1, "hollow_win"),
        (False, True, None, "hollow_win"),
        (False, False, 90, "not_reached"),
        (False, False, None, "not_reached"),
    ],
)
def test_decide_checks_in_fr_41s_order(
    loss: bool, reached: bool, wellbeing: int | None, kind: str
) -> None:
    assert decide(loss, reached, wellbeing, THRESHOLD) == kind


# --- worked example 18 ---------------------------------------------------------------------


def test_18a_below_zero_at_59_and_60_is_a_loss_with_the_good_lead() -> None:
    state = _state(
        current=-400, savings=120_400, wellbeing=70, triggers=((59, BELOW_ZERO), (60, BELOW_ZERO))
    )
    record = _ending(state)
    assert (record.kind, record.reached, record.loss_triggers) == ("loss", True, BELOW_ZERO)
    shown = _view(state)
    assert shown is not None and shown.lead == "Tap, men bra."
    assert (shown.heading, shown.scene_art) == ("Tap", "selfie")


def test_18b_a_loss_with_low_wellbeing_has_the_bad_lead() -> None:
    state = _state(savings=30_000, wellbeing=30, triggers=((59, BELOW_ZERO), (60, BELOW_ZERO)))
    assert _ending(state).kind == "loss"
    shown = _view(state)
    assert shown is not None and shown.lead == "Tap, og tungt."


def test_18c_exactly_the_target_with_62_is_a_real_win() -> None:
    record = _ending(_state(savings=100_000, wellbeing=62))
    assert (record.kind, record.wellbeing, record.threshold) == ("real_win", 62, THRESHOLD)


@pytest.mark.parametrize(
    ("total", "average", "kind"), [(2_079, 50, "real_win"), (2_078, 49, "hollow_win")]
)
def test_18d_and_e_the_rounded_average_decides_the_boundary(
    total: int, average: int, kind: str
) -> None:
    scores = _scores(total)
    assert sum(scores) == total
    record = _ending(_state(savings=112_000, wellbeing=scores))
    assert (record.kind, record.wellbeing) == (kind, average)


def test_18f_one_krone_under_the_target_is_not_reached() -> None:
    assert _ending(_state(savings=99_999, wellbeing=80)).kind == "not_reached"


@pytest.mark.parametrize(("lowest", "kind"), [(30_000, "real_win"), (29_999, "not_reached")])
def test_18i_and_i2_goal_2_on_the_lowest_month_end(lowest: int, kind: str) -> None:
    state = _state("debt_free", savings=150_000, wellbeing=55, lowest=lowest)
    assert _ending(state).kind == kind


@pytest.mark.parametrize(
    ("bought", "current", "wellbeing", "kind"),
    [
        (True, 1_000, 66, "real_win"),
        (True, 1_000, 29, "hollow_win"),
        (False, 200_000, 70, "not_reached"),
    ],
)
def test_18j_k_and_k2_goal_3(bought: bool, current: int, wellbeing: int, kind: str) -> None:
    state = _state("experience", bought=bought, current=current, wellbeing=wellbeing)
    assert _ending(state).kind == kind


# --- the loss rule's edges -----------------------------------------------------------------


def test_a_trigger_new_at_60_is_no_loss_and_the_note_names_it() -> None:
    state = _state(current=-1, savings=150_000, wellbeing=70, triggers=((59, ()), (60, BELOW_ZERO)))
    record = _ending(state)
    assert (record.kind, record.new_at_60) == ("real_win", BELOW_ZERO)
    shown = _view(state)
    assert shown is not None and shown.note == "Minus ved 20."


@pytest.mark.parametrize(
    ("both", "note"),
    [
        (("below_zero",), "Tap: minus."),
        (("missed_minimum",), "Tap: minstebeløp."),
        (("debt",), "Tap: gjeld."),
        # Several, in rule 8's order.
        (("below_zero", "debt"), "Tap: minus. Tap: gjeld."),
    ],
)
def test_a_loss_names_the_triggers_behind_it(both: tuple[Trigger, ...], note: str) -> None:
    """#378 point 2 (FR-41): the note says which rule 8 trigger held at both month ends."""
    state = _state(current=-1, savings=150_000, wellbeing=70, triggers=((59, both), (60, both)))
    assert _ending(state).kind == "loss"
    shown = _view(state)
    assert shown is not None and (shown.kind, shown.note) == ("loss", note)


def test_a_loss_names_its_triggers_before_a_trigger_new_at_60() -> None:
    """A trigger new at 60 beside a loss isn't a cause of it: the loss's come first, then
    the month-60 note as on any ending."""
    state = _state(
        current=-1,
        savings=150_000,
        wellbeing=70,
        triggers=((59, ("debt",)), (60, ("below_zero", "debt"))),
    )
    shown = _view(state)
    assert shown is not None and (shown.kind, shown.note) == ("loss", "Tap: gjeld. Minus ved 20.")


def test_example_11_a_minimum_missed_at_58_and_59_and_paid_at_60_is_no_loss() -> None:
    state = _state(savings=100_000, wellbeing=70, triggers=((59, ("missed_minimum",)), (60, ())))
    record = _ending(state)
    assert (record.kind, record.loss_triggers, record.new_at_60) == ("real_win", (), ())
    shown = _view(state)
    assert shown is not None and shown.note is None


def test_a_skipped_crisis_still_counts_the_two_month_ends() -> None:
    # Month 60's crisis was skipped at its opening re-check; the two ends decide.
    state = _state(savings=100_000, triggers=((59, BELOW_ZERO), (60, BELOW_ZERO)))
    assert _ending(state).kind == "loss"


def test_another_trigger_at_59_and_below_zero_only_at_60_is_no_loss() -> None:
    state = _state(
        current=-5, savings=100_005, triggers=((59, ("missed_minimum",)), (60, BELOW_ZERO))
    )
    record = _ending(state)
    assert (record.kind, record.new_at_60) == ("real_win", BELOW_ZERO)


# --- storing, the fact, old documents ------------------------------------------------------


def test_month_60s_continue_stores_the_ending_and_the_fact() -> None:
    state = _state(status="active", savings=100_000, wellbeing=70, triggers=((59, ()),))
    assert merged_facts(state, KERNEL)["ending"] is None
    done = _continue(state)
    assert section(done, GameCore).status == "completed"
    stored = stored_ending(done)
    assert stored is not None and stored.kind == "real_win"
    assert merged_facts(done, KERNEL)["ending"] == "real_win"
    # Rule 13's check ran first and the ending read it.
    assert section(done, GoalsSection).goal_result is not None


def test_month_60s_continue_below_zero_at_59_and_60_stores_a_loss() -> None:
    state = _state(status="active", current=-400, savings=120_400, triggers=((59, BELOW_ZERO),))
    done = _continue(state)
    stored = stored_ending(done)
    assert stored is not None
    assert (stored.kind, stored.loss_triggers) == ("loss", BELOW_ZERO)


def test_the_stored_check_wins_over_the_balances() -> None:
    stored = GoalResult(
        goal="save_big",
        reached=False,
        measure=1,
        target=100_000,
        debt=0,
        lowest_available_from_49=None,
        partial_window=False,
        bought=None,
    )
    state = _state(savings=500_000)
    state = with_section(state, GoalsSection(goal_result=stored))
    assert _ending(state).kind == "not_reached"


def test_an_old_completed_document_gets_its_ending_on_read() -> None:
    state = _state(savings=100_000, wellbeing=70)
    document = state.model_dump(mode="json")
    for name in ("year", "goals", "triggers"):
        del document[name]
    loaded = load_state(KERNEL, document)
    assert section(loaded, YearSection) == YearSection()
    assert stored_ending(loaded) is None
    record = ending_of(loaded, merged_facts(loaded, KERNEL), CONFIG)
    assert record is not None and record.kind == "real_win"
    shown = _view(loaded)
    assert shown is not None and shown.kind == "real_win"
    # No fact until an ending is stored.
    assert merged_facts(loaded, KERNEL)["ending"] is None


def test_no_month_from_19_counts_as_below_the_threshold() -> None:
    state = _state(savings=100_000, wellbeing=None)
    record = _ending(state)
    assert (record.kind, record.wellbeing) == ("hollow_win", None)
    shown = _view(state)
    assert shown is not None and [fact.id for fact in shown.facts] == ["goal", "debt"]


def test_no_goal_is_not_reached_and_has_no_goal_fact() -> None:
    state = _state(None, savings=500_000)
    assert _ending(state).kind == "not_reached"
    shown = _view(state)
    assert shown is not None and [fact.id for fact in shown.facts] == ["wellbeing", "debt"]


# --- the view ------------------------------------------------------------------------------


def test_the_ending_shows_exactly_when_the_life_is_completed() -> None:
    assert _view(_state(status="active", savings=100_000)) is None
    assert ending_of(_state(status="ended"), merged_facts(_state(), KERNEL), CONFIG) is None
    assert _view(_state(savings=100_000)) is not None


def test_a_real_win_shows_the_glad_mirror_and_the_three_facts() -> None:
    shown = _view(_state(savings=100_000, wellbeing=62))
    assert shown is not None
    assert (shown.kind, shown.heading, shown.lead) == ("real_win", "Ekte seier", "Bra.")
    assert (shown.scene_art, shown.scene.alt, shown.scene.marker) == ("glad", "Glad", "20 år")
    assert [fact.model_dump() for fact in shown.facts] == [
        {
            "id": "goal",
            "label": "Spart",
            "sub": f"Mål 100{NBSP}000{NBSP}kr",
            "text": f"100{NBSP}000{NBSP}kr",
            "band": None,
        },
        {
            "id": "wellbeing",
            "label": "Trivsel",
            "sub": "Mål 50",
            "text": "62 · Bra",
            "band": "good",
        },
        {"id": "debt", "label": "Gjeld", "sub": None, "text": f"0{NBSP}kr", "band": None},
    ]
    assert shown.note is None


@pytest.mark.parametrize(
    ("wellbeing", "text", "band"), [(59, "59 · Ok", "warn"), (49, "49 · Tungt", "bad")]
)
def test_the_wellbeing_status_is_the_band_in_past_tense(
    wellbeing: int, text: str, band: str
) -> None:
    shown = _view(_state(savings=100_000, wellbeing=wellbeing))
    assert shown is not None
    fact = next(fact for fact in shown.facts if fact.id == "wellbeing")
    assert (fact.text, fact.band) == (text, band)


def test_a_hollow_win_and_not_reached_take_their_mirrors() -> None:
    hollow = _view(_state(savings=100_000, wellbeing=30))
    assert hollow is not None
    assert (hollow.kind, hollow.heading, hollow.scene_art, hollow.scene.alt) == (
        "hollow_win",
        "Hul seier",
        "selfie",
        "Alvorlig",
    )
    missed = _view(_state(savings=10, wellbeing=70))
    assert missed is not None
    assert (missed.kind, missed.heading, missed.lead, missed.scene_art) == (
        "not_reached",
        "Ikke nådd",
        "Råd.",
        "glad",
    )


def test_goal_2s_fact_names_month_49_with_its_year() -> None:
    shown = _view(_state("debt_free", savings=40_000, lowest=31_000))
    assert shown is not None
    goal = shown.facts[0]
    assert (goal.label, goal.text, goal.sub) == (
        "Lavest fra januar 2030",
        f"31{NBSP}000{NBSP}kr",
        f"Mål 30{NBSP}000{NBSP}kr",
    )


@pytest.mark.parametrize(("bought", "sub"), [(True, "Kjøpt"), (False, "Ikke kjøpt")])
def test_goal_3s_fact_says_whether_the_experience_was_bought(bought: bool, sub: str) -> None:
    shown = _view(_state("experience", bought=bought, current=1_000))
    assert shown is not None
    goal = shown.facts[0]
    assert (goal.label, goal.text, goal.sub) == ("Tilgjengelig", f"1{NBSP}000{NBSP}kr", sub)
