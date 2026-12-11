"""The ending at 20 on the real kernel with the v1 library's words (Story 4.4): month 60's
continue stores the ending after rule 13's check, `/hjem`'s `year.ending` shows it, and
goal 3 is bought through Story 5.4's `take_option`. Balances and the wellbeing months
before 60 are set on the state directly; month 60's own score comes from the wellbeing step.
Story 4.5: the ending lists the choices that mattered most with v1's lines and tips.
"""

import uuid
from typing import Any

import pytest

from app.features.credit.engine.crisis_month import CrisisChoiceAction
from app.features.credit.engine.crisis_month import crisis_open as credit_crisis_open
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.phone.engine.options import TakeOptionAction
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.content_model import ContentSet
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.state import LAST_MONTH, GameCore, new_state, section, with_section
from app.shared.engine.triggers import MonthEndTriggers, TriggersSection
from app.shared.engine.view import view
from app.shared.engine.wellbeing import MonthWellbeing, WellbeingSection
from tests.content_fixtures import EFFECTS

SEED = 424242
KERNEL = build_kernel()
NBSP = " "
MONTHS_FROM_19 = LAST_MONTH - 18
# Words that would frame a goal not reached as a failure (NFR-8).
FAILURE_WORDS = ("tap", "feil", "mislykk", "dårlig", "nederlag")


@pytest.fixture(scope="module")
def real() -> ContentSet:
    return load_content(CONTENT_ROOT, EFFECTS)


def _set_up(content: ContentSet, goal: str, *, gift: int = 10_000, option: int = 0) -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = state.model_copy(update={"draws": DrawStore(values={f"1:{pengegave_key()}": gift})})
    for action in (
        StartAction(type="start", life_goal=goal, library_version="v1"),  # type: ignore[arg-type]
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        GiftChoiceAction(type="gift_choice", option=option),
    ):
        state = apply(state, action, content, SEED, KERNEL)
    return state


def _money(state: Any, *, current: int, savings: int) -> Any:
    def balance(amount: int) -> Balance:
        if amount > 0:
            return Balance(amount=amount, parts={"system:pengegave": amount})
        return Balance(amount=amount)

    book = section(state, LedgerSection)
    return with_section(
        state, book.model_copy(update={"current": balance(current), "savings": balance(savings)})
    )


def _at(state: Any, month: int) -> Any:
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(state, book.model_copy(update={"month": month}))


def _scores(state: Any, scores: list[int]) -> Any:
    """Months 19-59's stored scores, in order."""
    parts = {"stress": 20, "free_time": 100, "social": 60}
    months = [MonthWellbeing(month=19 + i, score=s, **parts) for i, s in enumerate(scores)]
    return with_section(
        state, section(state, WellbeingSection).model_copy(update={"months": months})
    )


def _continue(state: Any, content: ContentSet) -> Any:
    """Continue, with an open crisis ignored first (Story 7.7: month 60 may open one)."""
    if credit_crisis_open(state):
        ignore = CrisisChoiceAction(type="crisis_choice", option="ignore")
        state = apply(state, ignore, content, SEED, KERNEL)
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return apply(state, action, content, SEED, KERNEL)


def _averaging(state: Any, content: ContentSet, average: int) -> Any:
    """`state` in month 60 with months 19-59 set so that, with month 60's own score from
    the wellbeing step, months 19-60 sum to exactly `average` × 42."""
    probe = _continue(_scores(state, [average] * (MONTHS_FROM_19 - 1)), content)
    last = section(probe, WellbeingSection).months[-1]
    assert last.month == LAST_MONTH
    rest = average * MONTHS_FROM_19 - last.score
    base, extra = divmod(rest, MONTHS_FROM_19 - 1)
    scores = [base + 1] * extra + [base] * (MONTHS_FROM_19 - 1 - extra)
    return _scores(state, scores)


def _ending(state: Any, content: ContentSet) -> Any:
    shown = view(state, content, KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    return shown.year.ending  # type: ignore[attr-defined]


def test_a_goal_1_real_win_with_the_v1_words(real: ContentSet) -> None:
    state = _at(_money(_set_up(real, "save_big"), current=0, savings=100_000), LAST_MONTH)
    state = _averaging(state, real, 62)
    assert _ending(state, real) is None
    done = _continue(state, real)
    assert section(done, GameCore).status == "completed"
    assert done.year.ending.kind == "real_win"  # type: ignore[attr-defined]
    assert merged_facts(done, KERNEL)["ending"] == "real_win"
    shown = _ending(done, real)
    assert (shown.kind, shown.heading, shown.lead) == (
        "real_win",
        "Du klarte målet",
        "Du nådde livsmålet og har det bra.",
    )
    assert (shown.scene_art, shown.scene.alt, shown.scene.marker) == (
        "glad",
        "Speilbildet smiler.",
        "20 år",
    )
    assert [(f.label, f.sub, f.text) for f in shown.facts] == [
        ("Spart", f"Livsmålet var 100{NBSP}000{NBSP}kr", f"100{NBSP}000{NBSP}kr"),
        ("Trivsel i snitt", "Trivselsmålet var 50", "62 · Det gikk bra"),
        ("Gjeld", None, f"0{NBSP}kr"),
    ]
    assert shown.note is None


def test_below_zero_at_59_and_60_is_the_v1_loss(real: ContentSet) -> None:
    # No savings, so Story 3.4's automatic transfer has nothing to cover month 60's costs.
    state = _at(_money(_set_up(real, "save_big"), current=-400, savings=0), LAST_MONTH - 1)
    done = _continue(_continue(state, real), real)
    shown = _ending(done, real)
    assert (shown.kind, shown.heading, shown.scene_art) == (
        "loss",
        "Økonomien holdt ikke",
        "selfie",
    )


def test_below_zero_first_at_60_is_named_but_no_loss(real: ContentSet) -> None:
    state = _at(_money(_set_up(real, "save_big"), current=0, savings=10_000), LAST_MONTH)
    state = _money(state, current=-1, savings=10_000)
    # Month 59 ended with no trigger true, so the no-loss follows from the rule itself.
    state = with_section(state, TriggersSection(latest=MonthEndTriggers(month=59, true=())))
    shown = _ending(_continue(state, real), real)
    assert shown.kind == "not_reached"
    assert shown.note == "Brukskontoen var i minus da du fylte 20."


def test_a_goal_not_reached_gives_advice_and_never_calls_it_a_failure(real: ContentSet) -> None:
    state = _at(_money(_set_up(real, "save_big"), current=0, savings=10_000), LAST_MONTH)
    shown = _ending(_continue(state, real), real)
    assert shown.kind == "not_reached"
    for text in (shown.heading, shown.lead):
        assert not any(word in text.lower() for word in FAILURE_WORDS), text
    # The lead gives general advice.
    assert "sparing" in shown.lead


@pytest.mark.parametrize(("average", "kind"), [(66, "real_win"), (29, "hollow_win")])
def test_goal_3_bought_through_take_option(real: ContentSet, average: int, kind: str) -> None:
    state = _at(_money(_set_up(real, "experience"), current=0, savings=70_000), 50)
    state = apply(
        state, TakeOptionAction(type="take_option", option="experience"), real, SEED, KERNEL
    )
    assert merged_facts(state, KERNEL)["experience_bought"] is True
    state = _at(_money(state, current=1_000, savings=0), LAST_MONTH)
    done = _continue(_averaging(state, real, average), real)
    shown = _ending(done, real)
    assert shown.kind == kind
    assert [(f.label, f.sub, f.text) for f in shown.facts][0] == (
        "Tilgjengelig",
        "Opplevelsen ble kjøpt",
        f"1{NBSP}000{NBSP}kr",
    )


def test_goal_3_not_bought_is_not_reached(real: ContentSet) -> None:
    state = _at(_money(_set_up(real, "experience"), current=0, savings=200_000), LAST_MONTH)
    shown = _ending(_continue(_averaging(state, real, 70), real), real)
    assert shown.kind == "not_reached"
    assert shown.facts[0].sub == "Opplevelsen ble ikke kjøpt"


def test_goal_2_names_month_49_with_its_year(real: ContentSet) -> None:
    state = _at(_money(_set_up(real, "debt_free"), current=0, savings=40_000), LAST_MONTH)
    shown = _ending(_continue(state, real), real)
    assert shown.facts[0].label == "Lavest fra januar 2030"


# --- the choices that mattered most (Story 4.5) -------------------------------------------


def test_a_played_life_lists_the_pengegave_with_v1s_line_and_tip(real: ContentSet) -> None:
    """FR-39's example: 15 000 kr of a 30 000 kr gift spent instead of saved, from month 1:
    «… 17 270 kr mer …» (worked example 28's method)."""
    state = _set_up(real, "save_big", gift=30_000, option=1)
    state = _at(_money(state, current=0, savings=100_000), LAST_MONTH)
    shown = _ending(_continue(state, real), real)
    assert shown.choices_heading == "Valgene som betydde mest"
    first = shown.choices[0]
    assert (first.id, first.title, first.amount, first.amount_text) == (
        "choice:1",
        "Pengegaven",
        -15_000,
        f"−15{NBSP}000{NBSP}kr",
    )
    assert first.line == (
        f"Hadde du valgt «Sett alt på sparekontoen», ville du hatt 17{NBSP}270{NBSP}kr mer "
        "da du fylte 20."
    )
    assert first.tip == "Sett av en del før du handler."


def test_goal_3s_experience_is_compared_with_not_taking_it(real: ContentSet) -> None:
    state = _at(_money(_set_up(real, "experience"), current=0, savings=70_000), 50)
    state = apply(
        state, TakeOptionAction(type="take_option", option="experience"), real, SEED, KERNEL
    )
    state = _at(_money(state, current=1_000, savings=0), LAST_MONTH)
    shown = _ending(_continue(state, real), real)
    (experience,) = [c for c in shown.choices if c.title == "Den store opplevelsen"]
    assert experience.amount_text == f"−60{NBSP}000{NBSP}kr"
    assert experience.line.startswith("Hadde du latt være å ta «Den store opplevelsen», ")
    # Goal 3: not taking it would have missed the goal (D1 in the Epic 4 retro).
    assert experience.line.endswith(
        "kr mer da du fylte 20. Men da hadde du ikke nådd livsmålet ditt."
    )
    assert experience.tip == "Det du har igjen etterpå, er bufferen din fram til du fyller 20."
