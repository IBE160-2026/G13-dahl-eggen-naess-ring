"""The after-the-plan copy on the real kernel and v1 (Story 6.2, AD-4): `apply_plan` runs
`work`'s real `planned_activities` step and the kernel's wellbeing step without a single
draw, and one `view()` hands the same copy to the wellbeing tile («Vanligvis n») and the
bank's goal card («Etter planlagte aktiviteter»). The slice tests run the step on a test
kernel (`app/features/work/tests/test_live.py`) or a stand-in step
(`app/shared/tests/test_month_loop.py`).
"""

import uuid
from typing import Any

import pytest

from app.features.explain.engine.savings_target import PinSavingsTargetAction
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.work.engine.plan import PlaceActivityAction
from app.features.year.engine.choices import ending_choices
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.choices import ACTIVITY_CHOICE, ChoicesSection
from app.shared.engine.content_model import ContentSet
from app.shared.engine.draws import Draws, DrawStore, pengegave_key
from app.shared.engine.format import NBSP
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply, apply_plan
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.engine.wellbeing import stored_month
from tests.content_fixtures import EFFECTS

SEED = 424242
KERNEL = build_kernel()
# v1's «Slappe av hjemme» (free, stress −5) and «Kafé med en venn» (129 kr, stress −1,
# social +4).
REST, CAFE = "A-003", "A-005"
CURRENT = 10_000


@pytest.fixture(scope="module")
def real() -> ContentSet:
    return load_content(CONTENT_ROOT, EFFECTS)


def _set_up(content: ContentSet) -> Any:
    """A v1 life past the gift, in month 1 with 10 000 kr on the current account."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": CURRENT}))
    for action in (
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = apply(state, action, content, SEED, KERNEL)
    book = section(state, LedgerSection)
    balances = {
        "current": Balance(amount=CURRENT, parts={"system:pengegave": CURRENT}),
        "savings": Balance(amount=0),
        "bsu": Balance(amount=0),
    }
    return with_section(state, book.model_copy(update=balances))


def _place(state: Any, content: ContentSet, activity: str) -> Any:
    version = section(state, GameCore).plan_version
    action = PlaceActivityAction(type="place_activity", activity=activity, plan_version=version)
    return apply(state, action, content, SEED, KERNEL)


def _view(state: Any, content: ContentSet) -> Any:
    return view(state, content, KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def test_apply_plan_draws_nothing(real: ContentSet, monkeypatch: pytest.MonkeyPatch) -> None:
    """The copy runs with seed 0 because no step up to the wellbeing step draws: with a
    paid and a free activity placed, a draw would raise, and the draw store is unchanged."""
    state = _place(_place(_set_up(real), real, REST), real, CAFE)

    def no_draw(*args: object, **kwargs: object) -> None:
        raise AssertionError("apply_plan drew")

    monkeypatch.setattr(Draws, "draw", no_draw)
    copy = apply_plan(state, real, KERNEL)
    assert section(copy, DrawStore) == section(state, DrawStore)
    # The copy did run the step: the café is paid there, and only there.
    assert section(copy, LedgerSection).current.amount == CURRENT - 129
    assert section(state, LedgerSection).current.amount == CURRENT


def test_the_tile_and_the_goal_card_read_one_after_plan_copy(real: ContentSet) -> None:
    """Spec 6.2's tile row on the whole kernel: «Slappe av hjemme» (−5 stress) planned
    shows stress 5 lower with «Vanligvis n»; with the café as well, the same view's tile
    and goal card both read the copy (stress 6 lower, «Spart» 129 kr lower)."""
    state = _set_up(real)
    usual = _view(state, real).wellbeing
    assert usual.stress.usual_text is None
    assert usual.social.usual_text is None

    rest = _place(state, real, REST)
    tile = _view(rest, real).wellbeing
    assert tile.stress.value == usual.stress.value - 5
    assert tile.stress.usual_text == f"Vanligvis {usual.stress.value}"
    assert tile.social.usual_text is None

    both = _place(rest, real, CAFE)
    shown = _view(both, real)
    copy = apply_plan(both, real, KERNEL)
    month = stored_month(copy, section(both, GameCore).current_month)
    assert month is not None
    assert shown.wellbeing.stress.value == month.stress == usual.stress.value - 6
    assert shown.wellbeing.social.value == month.social == usual.social.value + 4
    assert shown.wellbeing.social.usual_text == f"Vanligvis {usual.social.value}"
    card = shown.bank.life_goal
    assert card.after_plan == "Etter planlagte aktiviteter"
    spart = next(row for row in card.rows if row.label == "Spart")
    assert spart.amount_text == f"9{NBSP}871{NBSP}kr"
    assert section(copy, LedgerSection).current.amount == CURRENT - 129


def test_the_savings_target_reads_the_after_plan_copy(real: ContentSet) -> None:
    """Story 9.5 (FR-49, FR-57) on the whole kernel: with «Billappen» pinned and the café
    planned, the bank's savings target shows its progress after the plan, marked, with the
    planned amount and the figure before the plan. A life that is over runs no plan."""
    pin = PinSavingsTargetAction(type="pin_savings_target", target="car_licence")
    state = _place(apply(_set_up(real), pin, real, SEED, KERNEL), real, CAFE)
    target = _view(state, real).explain.savings_target
    assert target is not None and target.target == "car_licence"
    # 10 000 kr of 32 500 kr before the plan, 9 871 kr after the café's 129 kr.
    assert (target.tenths, target.percent_text) == (304, f"30,4{NBSP}%")
    assert target.after_plan == "Etter planlagte aktiviteter"
    assert target.before_plan == f"Før planen: 30,8{NBSP}%."
    rows = [(row.label, row.amount, row.amount_text) for row in target.rows]
    assert ("Planlagte aktiviteter", -129, f"−129{NBSP}kr") in rows
    assert ("Brukskonto og sparekonto", 9_871, f"9{NBSP}871{NBSP}kr") in rows

    core = section(state, GameCore)
    over = with_section(state, core.model_copy(update={"status": "ended"}))
    ended = _view(over, real).explain.savings_target
    assert ended is not None
    assert (ended.after_plan, ended.before_plan) == (None, None)
    assert (ended.tenths, ended.percent_text) == (308, f"30,8{NBSP}%")
    assert "Planlagte aktiviteter" not in [row.label for row in ended.rows]
    assert ended.locked


def test_lived_activities_join_their_kinds_group_in_the_ending(real: ContentSet) -> None:
    """Story 6.2 records each applied activity with its kind (`activity_kind`), so Story
    4.5's ending groups two of one kind into one entry (FR-42, worked example 28): «Kafé
    med en venn» lived in month 1 and month 2 is the group `friends`, «Venner»."""
    state = _set_up(real)
    for _ in range(2):
        state = _place(state, real, CAFE)
        version = section(state, GameCore).plan_version
        state = apply(
            state, ContinueAction(type="continue", plan_version=version), real, SEED, KERNEL
        )
    lived = [r for r in section(state, ChoicesSection).records if r.kind == ACTIVITY_CHOICE]
    assert [(r.month, r.event_id, r.activity_kind) for r in lived] == [
        (1, CAFE, "friends"),
        (2, CAFE, "friends"),
    ]
    library, config = real.libraries["v1"], real.configs["v1"]
    facts: dict[str, object] = {"life_goal": "save_big", "everyday_costs": ()}
    choices = ending_choices(state, library, config, facts, KERNEL.effects, "Ola", hollow=False)
    (group,) = [choice for choice in choices if choice.id == "group:friends"]
    assert "Venner" in group.title
    assert group.amount == -258
