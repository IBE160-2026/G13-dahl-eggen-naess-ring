"""The bank's life-goal card (Story 3.6, rule 13, UX-DR23) on a test kernel: the card per
goal, goal 2's window label, goal 3 after a purchase, and the marking after the plan.

The slice reads the setup (`gift_done`), the goal (`life_goal`, from `life`) and
`experience_bought` (Story 5.4) only as facts (AD-16); the stub slice provides them
(Story 2.6's pattern). Balances are set on the ledger directly, since rule 13 reads
balances only. The after-the-plan copy (Story 6.2) is `view()`'s `apply_plan`: the stub
slice's `planned_activities` step stands in for `work`'s and pays its planned costs.
"""

import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.features.money import contrib
from app.features.money.engine.view import LifeGoalCardView, _life_goal
from app.shared.engine.actions import StartAction
from app.shared.engine.context import ViewContext
from app.shared.engine.facts import merged_facts
from app.shared.engine.goals import GoalsSection
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import (
    Balance,
    LedgerSection,
    choice_cause,
    missing_for_choice,
    pay,
)
from app.shared.engine.pipeline import apply
from app.shared.engine.state import GameCore, section, with_section
from app.shared.engine.state import new_state as fresh_state
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set

SEED = 99
NBSP = "\u00a0"
MINUS = "\u2212"


class Stub(BaseModel):
    """The stub slice's section: the facts other slices will provide."""

    model_config = ConfigDict(frozen=True)
    gift_done: bool = True
    goal: str | None = "save_big"
    bought: bool = False
    # What the stub's `planned_activities` step pays, in order (Story 6.2 stand-in).
    planned: tuple[int, ...] = ()


def _pay_planned(state: Any, ctx: Any, month: int) -> Any:
    """The stub's `planned_activities` step: each planned cost above 0 that fits, paid on
    the choice row as `work`'s step pays an applied activity."""
    for cost in section(state, Stub).planned:
        if cost > 0 and missing_for_choice(state, cost) == 0:
            state = pay(
                state,
                cost,
                cause=choice_cause(1),
                flow_class="out",
                part="activities",
                row="choice",
            )
    return state


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("money")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("gift_done", 90, lambda state: section(state, Stub).gift_done)
    builder.add_fact("life_goal", 91, lambda state: section(state, Stub).goal)
    builder.add_fact("experience_bought", 92, lambda state: section(state, Stub).bought)
    builder.add_month_step("planned_activities", 10, _pay_planned)
    return builder.build()


KERNEL = _kernel()


def _started(goal: str | None = "save_big", *, bought: bool = False, month: int = 1) -> Any:
    state = fresh_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = apply(
        state,
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        content_set(),
        SEED,
        KERNEL,
    )
    state = with_section(state, Stub(goal=goal, bought=bought))
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    return with_section(state, section(state, LedgerSection).model_copy(update={"month": month}))


def _money(state: Any, *, current: int = 0, savings: int = 0, bsu: int = 0) -> Any:
    book = section(state, LedgerSection)
    return with_section(
        state,
        book.model_copy(
            update={
                "current": Balance(amount=current),
                "savings": Balance(amount=savings),
                "bsu": Balance(amount=bsu),
            }
        ),
    )


def _card(state: Any) -> LifeGoalCardView | None:
    bank = view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1")).bank  # type: ignore[attr-defined]
    assert bank is not None
    return bank.life_goal


def _rows(card: LifeGoalCardView) -> list[tuple[str, str]]:
    return [(row.label, row.amount_text) for row in card.rows]


def kr(text: str) -> str:
    return text.replace(" ", NBSP)


def test_goal_1_shows_net_savings_against_the_target() -> None:
    card = _card(_money(_started(), current=2_000, savings=30_000, bsu=10_000))
    assert card is not None
    assert card.goal == "save_big"
    assert card.heading == "Livsmål: Spare stort"
    assert (card.percent, card.percent_text) == (42, f"42{NBSP}%")
    assert _rows(card) == [("Spart", kr("42 000 kr")), ("Målet", kr("100 000 kr"))]
    assert card.note is None
    assert (card.after_plan, card.before_plan) == (None, None)


def test_goal_1_negative_is_0_percent() -> None:
    card = _card(_money(_started(), current=-437))
    assert card is not None
    assert (card.percent, card.percent_text) == (0, f"0{NBSP}%")
    assert _rows(card)[0] == ("Spart", MINUS + "437" + NBSP + "kr")


def test_goal_2_before_49_shows_available_money_debt_and_the_rule() -> None:
    card = _card(_money(_started("debt_free", month=30), current=5_000, savings=10_000, bsu=9_000))
    assert card is not None
    assert card.percent == 50
    assert _rows(card) == [
        ("Tilgjengelig", kr("15 000 kr")),
        ("Målet", kr("30 000 kr")),
        ("Gjeld", kr("0 kr")),
    ]
    # Month 49 lies in another year than month 30, so the rule names the year.
    assert card.note == "Fra januar 2030 teller den laveste summen."


def test_goal_2_in_the_window_shows_the_lowest_from_january() -> None:
    state = _money(_started("debt_free", month=55), savings=40_000)
    state = with_section(state, GoalsSection(lowest_available_from_49=20_000))
    card = _card(state)
    assert card is not None
    assert (card.percent, card.percent_text) == (66, f"66{NBSP}%")
    assert _rows(card) == [
        ("Lavest fra januar", kr("20 000 kr")),
        ("Målet", kr("30 000 kr")),
        ("Gjeld", kr("0 kr")),
    ]
    assert card.note == "Fra januar teller den laveste summen."


def test_goal_2_in_open_month_49_shows_this_months_figure() -> None:
    card = _card(_money(_started("debt_free", month=49), savings=12_000))
    assert card is not None
    assert _rows(card)[0] == ("Tilgjengelig", kr("12 000 kr"))
    assert card.percent == 40


def test_goal_3_before_the_purchase_is_available_money_against_the_price() -> None:
    card = _card(_money(_started("experience"), current=10_000, savings=20_000, bsu=5_000))
    assert card is not None
    assert card.heading == "Livsmål: Opplevelse"
    assert card.percent == 50
    assert _rows(card) == [("Tilgjengelig", kr("30 000 kr")), ("Målet", kr("60 000 kr"))]
    assert card.note is None


def test_goal_3_after_the_purchase_is_whether_available_money_is_at_least_0() -> None:
    reached = _card(_money(_started("experience", bought=True), current=0))
    assert reached is not None
    assert (reached.percent, _rows(reached)) == (100, [("Tilgjengelig", kr("0 kr"))])
    assert reached.note == "Opplevelsen er kjøpt."
    missed = _card(_money(_started("experience", bought=True), current=-1))
    assert missed is not None
    assert (missed.percent, _rows(missed)) == (0, [("Tilgjengelig", MINUS + "1" + NBSP + "kr")])


def test_no_goal_gives_no_card() -> None:
    assert _card(_money(_started(None), savings=1_000)) is None


def _vctx(state: Any) -> ViewContext:
    return ViewContext(
        state=state,
        content=content_set().libraries["v1"],
        config=content_set().configs["v1"],
        facts=merged_facts(state, KERNEL),
        nickname="Ola",
        start_content=None,
        start_config=None,
        pending="none",
    )


def test_a_plan_that_changes_the_money_marks_the_card_with_the_figure_before_it() -> None:
    """`after` is the view's copy with the plan applied; a lower after-state stands in."""
    before = _money(_started(), savings=40_000)
    after = _money(before, savings=38_000)
    library, config = content_set().libraries["v1"], content_set().configs["v1"]
    card = _life_goal(_vctx(before), before, after, library, config)
    assert card is not None
    assert (card.percent, card.percent_text) == (38, f"38{NBSP}%")
    assert _rows(card)[0] == ("Spart", kr("38 000 kr"))
    assert card.after_plan == "Etter planlagte aktiviteter"
    assert card.before_plan == f"Før planen: 40{NBSP}%."
    # An unchanged plan marks nothing.
    same = _life_goal(_vctx(before), before, before, library, config)
    assert same is not None
    assert (same.after_plan, same.before_plan) == (None, None)


def _owned(state: Any, *, current: int, savings: int = 0) -> Any:
    """Balances with their parts (the pengegave's), so a payment can split them."""
    gift = "system:pengegave"
    book = section(state, LedgerSection)
    return with_section(
        state,
        book.model_copy(
            update={
                "current": Balance(amount=current, parts={gift: current} if current else {}),
                "savings": Balance(amount=savings, parts={gift: savings} if savings else {}),
            }
        ),
    )


def test_the_card_pays_the_planned_activities_on_a_copy() -> None:
    """Story 6.2: `after` is `view()`'s copy (`ViewContext.after_plan`), on which the
    `planned_activities` step paid what fits; the stored balances don't move."""
    state = _owned(_started(), current=300, savings=39_700)
    state = with_section(state, Stub(planned=(129, 0, 349)))
    card = _card(state)
    assert card is not None
    assert _rows(card)[0] == ("Spart", kr("39 522 kr"))
    assert card.after_plan == "Etter planlagte aktiviteter"
    assert card.before_plan == f"Før planen: 40{NBSP}%."
    book = section(state, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (300, 39_700)
    # One that no longer fits is skipped: 200 kr pays the café, not the gym.
    poor = with_section(_owned(_started(), current=200), Stub(planned=(129, 349)))
    card = _card(poor)
    assert card is not None
    assert _rows(card)[0] == ("Spart", kr("71 kr"))
    # Nothing planned marks nothing.
    plain = _card(_owned(_started(), current=300, savings=39_700))
    assert plain is not None
    assert (plain.after_plan, plain.before_plan) == (None, None)
    # A life that is over runs no plan, so its card shows none paid.
    over = _owned(_started(), current=300, savings=39_700)
    core = section(over, GameCore)
    over = with_section(over, core.model_copy(update={"status": "ended"}))
    ended = _card(with_section(over, Stub(planned=(129,))))
    assert ended is not None
    assert (ended.after_plan, ended.before_plan) == (None, None)
