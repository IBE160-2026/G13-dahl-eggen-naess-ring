"""The life goal on the real kernel (Story 3.6): the bank's card with the v1 library's
words, and month 60's check, stored before the ending, holding the measure the card
showed. Balances are set on the ledger directly, since rule 13 reads balances only.
"""

import uuid
from typing import Any

import pytest

from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.content_model import ContentSet
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.goals import GoalsSection, net_savings
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.state import LAST_MONTH, GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set
from tests.content_fixtures import EFFECTS

SEED = 424242
KERNEL = build_kernel()
NBSP = " "


@pytest.fixture(scope="module")
def real() -> ContentSet:
    return load_content(CONTENT_ROOT, EFFECTS)


def _set_up(content: ContentSet, goal: str) -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = state.model_copy(update={"draws": DrawStore(values={f"1:{pengegave_key()}": 10_000})})
    for action in (
        StartAction(type="start", life_goal=goal, library_version="v1"),  # type: ignore[arg-type]
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = apply(state, action, content, SEED, KERNEL)
    return state


def _money(state: Any, *, current: int, savings: int, bsu: int = 0) -> Any:
    book = section(state, LedgerSection)
    return with_section(
        state,
        book.model_copy(
            update={
                "current": Balance(amount=current, parts={"system:pengegave": current}),
                "savings": Balance(amount=savings, parts={"system:pengegave": savings}),
                "bsu": Balance(amount=bsu, parts={"system:pengegave": bsu} if bsu else {}),
            }
        ),
    )


def _at(state: Any, month: int) -> Any:
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(state, book.model_copy(update={"month": month}))


def _bank(state: Any, content: ContentSet) -> Any:
    return view(state, content, KERNEL, nickname="Ola", start_versions=("v1", "v1")).bank  # type: ignore[attr-defined]


def test_the_card_names_the_goal_with_the_v1_words(real: ContentSet) -> None:
    state = _money(_set_up(real, "save_big"), current=2_000, savings=30_000, bsu=10_000)
    card = _bank(state, real).life_goal
    assert card.heading == "Livsmål: Spare til noe stort"
    assert card.percent_text == f"42{NBSP}%"
    assert [(r.label, r.amount_text) for r in card.rows] == [
        ("Spart", f"42{NBSP}000{NBSP}kr"),
        ("Målet", f"100{NBSP}000{NBSP}kr"),
    ]


def test_goal_2_in_month_55_shows_the_lowest_from_january_and_no_debt(real: ContentSet) -> None:
    state = _at(_money(_set_up(real, "debt_free"), current=0, savings=40_000), 55)
    state = with_section(state, GoalsSection(lowest_available_from_49=31_000))
    card = _bank(state, real).life_goal
    assert [(r.label, r.amount_text) for r in card.rows] == [
        ("Lavest fra januar", f"31{NBSP}000{NBSP}kr"),
        ("Målet", f"30{NBSP}000{NBSP}kr"),
        ("Gjeld", f"0{NBSP}kr"),
    ]
    # v1's T-236 with month 49 filled in (same year as month 55, so no year).
    rule = real.libraries["v1"].text("money", "goal.buffer_rule").text
    assert card.note == rule.replace("{month}", "januar")
    assert card.note == (
        "Fra januar teller den laveste summen ved slutten av hver måned, og du må være uten "
        "gjeld når du fyller 20."
    )


@pytest.mark.parametrize("goal", ["save_big", "debt_free", "experience"])
def test_month_60_stores_the_check_with_the_measure_the_card_showed(goal: str) -> None:
    content = content_set()
    state = _at(_money(_set_up(content, goal), current=3_000, savings=45_000), LAST_MONTH)
    state = with_section(state, GoalsSection(lowest_available_from_49=44_000))
    shown = _bank(state, content).life_goal
    before = net_savings(state)
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    done = apply(state, action, content, SEED, KERNEL)
    assert section(done, GameCore).status == "completed"
    result = section(done, GoalsSection).goal_result
    assert result is not None and result.goal == goal
    # The card's first row is the measure (goal 3 not bought: available money).
    assert result.measure == shown.rows[0].amount
    # Savings interest is credited at month open, never after month 60, so it is unchanged.
    assert net_savings(done) == before
