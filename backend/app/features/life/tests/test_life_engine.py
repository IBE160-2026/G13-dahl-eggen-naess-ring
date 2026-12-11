"""The `life` slice's engine: section, start hook, fact and view parts (FR-9, AD-13, AD-21)."""

import uuid
from typing import Any

import pytest

from app.features.life import contrib
from app.features.life.engine.facts import provide_life_goal
from app.features.life.engine.section import LifeSection
from app.features.life.engine.view import LifePart, StartPart
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.choices import record_choice
from app.shared.engine.content_model import ContentSet
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.pipeline import apply
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.engine.wellbeing import MonthWellbeing, WellbeingSection
from app.shared.tests.engine_fixtures import config, content_set, library


@pytest.fixture
def kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("life")
    contrib.contribute(builder)
    return builder.build()


def _started(kernel: Kernel, goal: str = "experience") -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    action = StartAction(type="start", life_goal=goal, library_version="v1")  # type: ignore[arg-type]
    return apply(state, action, content_set(), 12345, kernel)


def test_the_start_hook_stores_the_goal_and_changes_only_life_and_the_kernel_functions(
    kernel: Kernel,
) -> None:
    before = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    assert section(before, LifeSection).life_goal is None
    after = apply(
        before,
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        content_set(),
        1,
        kernel,
    )
    assert section(after, LifeSection).life_goal == "save_big"
    # The start opens month 1 (ledger, results), draws (draws) and stores the goal (life).
    changed = {"life", "draws", "ledger", "results"}
    for registration in kernel.sections:
        if registration.name not in changed:
            assert getattr(after, registration.name) == getattr(before, registration.name)
    assert section(after, GameCore) == section(before, GameCore)


def test_the_fact_reads_the_goal(kernel: Kernel) -> None:
    state = _started(kernel, "debt_free")
    assert provide_life_goal(state) == "debt_free"
    assert merged_facts(state, kernel)["life_goal"] == "debt_free"


def test_the_start_part_has_three_goals_in_life_goal_order_with_engine_formatted_targets(
    kernel: Kernel,
) -> None:
    result = view(None, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))
    start = result.start  # type: ignore[attr-defined]
    assert isinstance(start, StartPart)
    assert start.heading == "Hei, Ola"
    assert start.question == "Hva er målet?"
    assert start.library_version == "v1"
    assert [(g.id, g.name, g.target, g.target_text, g.meaning) for g in start.goals] == [
        ("save_big", "Spare stort", 100000, "100 000 kr", "Spart ved 20"),
        ("debt_free", "Uten gjeld", 30000, "30 000 kr", "Buffer og ingen gjeld"),
        ("experience", "Opplevelse", 60000, "60 000 kr", "En lang tur"),
    ]
    assert result.life == LifePart(goal=None, look="look-1")  # type: ignore[attr-defined]
    assert result.pending == "none"  # type: ignore[attr-defined]


def test_an_active_life_shows_its_goal_and_no_start_part(kernel: Kernel) -> None:
    state = _started(kernel)
    result = view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))
    assert result.start is None  # type: ignore[attr-defined]
    assert result.life.model_dump() == {  # type: ignore[attr-defined]
        "goal": {"id": "experience", "name": "Opplevelse"},
        "look": "look-1",
    }
    # The look comes before the gift (Story 2.4).
    assert result.pending == "setup_avatar"  # type: ignore[attr-defined]
    assert result.status == "active"  # type: ignore[attr-defined]


def test_the_view_never_holds_the_seed(kernel: Kernel) -> None:
    seed = 4_611_686_018_427_387_903
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = apply(
        state,
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        content_set(),
        seed,
        kernel,
    )
    dumped = view(
        state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1")
    ).model_dump_json()
    assert str(seed) not in dumped and "seed" not in dumped


# --- the wellbeing part (Story 2.7, FR-33, UX-DR13) -----------------------------------------


def _wellbeing(kernel: Kernel, state: Any) -> Any:
    shown = view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))
    return shown.wellbeing  # type: ignore[attr-defined]


def _months(state: Any, scores: dict[int, int], **figures: int) -> Any:
    parts = {"stress": 20, "free_time": 100, "social": 60} | figures
    months = [MonthWellbeing(month=m, score=score, **parts) for m, score in scores.items()]
    return with_section(state, WellbeingSection(months=months))


def _status(state: Any, status: str, month: int | None = None) -> Any:
    core = section(state, GameCore)
    update: dict[str, Any] = {"status": status}
    if month is not None:
        update["current_month"] = month
    return with_section(state, core.model_copy(update=update))


def test_the_tile_shows_the_open_month_with_bands_words_and_the_threshold(kernel: Kernel) -> None:
    tile = _wellbeing(kernel, _started(kernel, "save_big"))
    assert tile.model_dump() == {
        "label": "Trivsel",
        "info_label": "Hva er trivselsmålet?",
        "info_title": "Trivselsmålet",
        "info_body": "Målet er 50.",
        "score": {"value": 80, "band": "good", "word": "Det går bra", "usual_text": None},
        "stress": {"value": 20, "band": "good", "word": "lavt", "usual_text": None},
        "free_time": {"value": 100, "band": "good", "word": "bra", "usual_text": None},
        "social": {"value": 60, "band": "good", "word": "bra", "usual_text": None},
        "part_labels": {"stress": "Stress", "free_time": "Fritid", "social": "Sosialt"},
        "average": None,
        "footer": "Trivselsmålet er 50.",
    }


def test_the_tile_bands_stress_on_100_minus_stress_and_keeps_the_raw_value(
    kernel: Kernel,
) -> None:
    state = with_section(_started(kernel), WellbeingSection(stress=46, social=45))
    # This life's goal is `experience`, which the fixtures weight 40/30/30 like every goal:
    # 46 + no rise falls to 41 (warn: 59), social 45 (bad), score 0.4×59 + 30 + 13.5 = 67.1.
    tile = _wellbeing(kernel, state)
    assert tile.stress.model_dump() == {
        "value": 41,
        "band": "warn",
        "word": "middels",
        "usual_text": None,
    }
    assert tile.social.model_dump() == {
        "value": 45,
        "band": "bad",
        "word": "lite",
        "usual_text": None,
    }
    assert tile.score.model_dump() == {
        "value": 67,
        "band": "good",
        "word": "Det går bra",
        "usual_text": None,
    }


def test_a_choice_moves_the_tile_before_continue(kernel: Kernel) -> None:
    state, _ = record_choice(
        _started(kernel), month=1, event_id="E-000", event_version=1, option=0, stress=4, social=-3
    )
    tile = _wellbeing(kernel, state)
    # 24 falls to 20; social 57.
    assert (tile.stress.value, tile.social.value) == (20, 57)
    assert section(state, WellbeingSection) == WellbeingSection()  # computed, not stored


def _rest_planned(state: Any, ctx: Any, month: int) -> Any:
    """A stand-in for `work`'s `planned_activities` step (Story 6.2): «Slappe av hjemme»
    (stress −5) applied as an `activity` record."""
    state, _ = record_choice(
        state,
        month=month,
        event_id="A-003",
        event_version=1,
        option=1,
        stress=-5,
        social=0,
        kind="activity",
    )
    return state


def _planned_kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("life")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_month_step("planned_activities", 10, _rest_planned)
    return builder.build()


def test_the_tile_reads_the_plan_and_says_what_is_usual() -> None:
    """Story 6.2: with a rest evening (stress −5) planned, the tile reads the view's copy
    with the plan applied: stress 5 lower than usual, «Vanligvis 41» under it; social and
    the stored state don't move."""
    planned = _planned_kernel()
    started = _started(planned)
    state = with_section(
        started,
        section(started, LifeSection).model_copy(update={"gift_done": True, "look": "look-1"}),
    )
    state = with_section(state, WellbeingSection(stress=46, social=45))
    tile = _wellbeing(planned, state)
    # 46 falls to 41 (usual), the rest evening takes it to 36 this month.
    assert (tile.stress.value, tile.stress.usual_text) == (36, "Vanligvis 41")
    assert (tile.social.value, tile.social.usual_text) == (45, None)
    assert tile.free_time.usual_text is None and tile.score.usual_text is None
    assert section(state, WellbeingSection) == WellbeingSection(stress=46, social=45)
    # During the setup there is no copy, so nothing planned shows.
    setup = with_section(state, section(state, LifeSection).model_copy(update={"gift_done": False}))
    assert (
        _wellbeing(planned, setup).stress.value,
        _wellbeing(planned, setup).stress.usual_text,
    ) == (
        41,
        None,
    )
    # A completed life shows month 60's stored figures and nothing usual.
    stored = _months(state, {60: 41}, stress=63, free_time=55, social=30)
    done = _wellbeing(planned, _status(stored, "completed", 60))
    assert (done.stress.usual_text, done.social.usual_text) == (None, None)


@pytest.mark.parametrize(
    ("month", "scores", "average", "footer"),
    [
        (19, {18: 70}, None, "Trivselsmålet er 50."),
        (20, {18: 70, 19: 55}, (55, "warn"), "Snittet ditt er 55. Trivselsmålet er 50."),
        (21, {19: 49, 20: 50}, (50, "warn"), "Snittet ditt er 50. Trivselsmålet er 50."),
        (21, {19: 48, 20: 49}, (49, "bad"), "Snittet ditt er 49. Trivselsmålet er 50."),
    ],
)
def test_the_average_shows_once_month_19_is_closed(
    kernel: Kernel, month: int, scores: dict[int, int], average: Any, footer: str
) -> None:
    state = _status(_months(_started(kernel), scores), "active", month)
    tile = _wellbeing(kernel, state)
    got = (tile.average.value, tile.average.band) if tile.average is not None else None
    assert (got, tile.footer) == (average, footer)


def test_a_completed_life_shows_month_60s_stored_figures(kernel: Kernel) -> None:
    stored = _months(_started(kernel), {59: 70, 60: 41}, stress=63, free_time=55, social=30)
    tile = _wellbeing(kernel, _status(stored, "completed", 60))
    assert (tile.score.value, tile.stress.value, tile.free_time.value, tile.social.value) == (
        41,
        63,
        55,
        30,
    )
    assert (tile.score.band, tile.stress.band) == ("bad", "bad")
    assert tile.footer == "Snittet ditt er 56. Trivselsmålet er 50."


def test_no_tile_with_no_row_no_goal_or_an_ended_life(kernel: Kernel) -> None:
    assert _wellbeing(kernel, None) is None
    no_goal = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    assert _wellbeing(kernel, no_goal) is None
    assert _wellbeing(kernel, _status(_started(kernel), "ended")) is None
    # A completed life with no stored month 60 (a development game) shows no tile.
    assert _wellbeing(kernel, _status(_started(kernel), "completed", 60)) is None


def test_the_tile_reads_the_threshold_from_config(kernel: Kernel) -> None:
    content = ContentSet(
        configs={"v1": config(wellbeing_threshold=55)}, libraries={"v1": library()}
    )
    shown = view(_started(kernel), content, kernel, nickname="Ola", start_versions=("v1", "v1"))
    tile = shown.wellbeing  # type: ignore[attr-defined]
    assert tile.footer == "Trivselsmålet er 55."
    assert tile.info_body == "Målet er 55."
    # Social life 60 is good at 50 (50 + 10) but only ok at 55 (below 65).
    assert tile.social.model_dump() == {
        "value": 60,
        "band": "warn",
        "word": "ok",
        "usual_text": None,
    }


def test_the_tile_reads_the_band_offset_from_config(kernel: Kernel) -> None:
    # Start at stress 47 (falls to 42: 100 − 42 = 58) and social 55. With offset 10 both
    # are ok (below 60); with offset 5 both are good (from 55), so a hard-coded 10 fails.
    def tile(offset: int) -> Any:
        figures = config(
            wellbeing_band_offset=offset, wellbeing_start_stress=47, wellbeing_start_social=55
        )
        content = ContentSet(configs={"v1": figures}, libraries={"v1": library()})
        shown = view(_started(kernel), content, kernel, nickname="Ola", start_versions=("v1", "v1"))
        return shown.wellbeing  # type: ignore[attr-defined]

    assert (tile(10).stress.value, tile(10).social.value) == (42, 55)
    assert (tile(10).stress.band, tile(10).social.band) == ("warn", "warn")
    assert (tile(5).stress.band, tile(5).social.band) == ("good", "good")


def test_the_open_months_tile_is_what_continue_stores(kernel: Kernel) -> None:
    # Month 1 with a choice (stress +4, social −3): the tile before continue is the month
    # the wellbeing step stores at continue (one rule 12 function, AD-13).
    state, _ = record_choice(
        _started(kernel), month=1, event_id="E-000", event_version=1, option=0, stress=4, social=-3
    )
    state = with_section(state, LifeSection(life_goal="experience", look="look-1", gift_done=True))
    tile = _wellbeing(kernel, state)
    after = apply(state, ContinueAction(type="continue", plan_version=0), content_set(), 1, kernel)
    stored = section(after, WellbeingSection).months[-1]
    assert stored.month == 1
    assert (stored.stress, stored.free_time, stored.social, stored.score) == (
        tile.stress.value,
        tile.free_time.value,
        tile.social.value,
        tile.score.value,
    )
