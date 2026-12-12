"""The savings target through the whole kernel (FR-57, FR-55, FR-48; AD-8, AD-21; Story 9.5)
on the real v1 content: pinning is refused during the setup, a bank message arrives through
the selection step with the target's name and price, and the after-action hook clears a
target that `phone`'s `take_option` or `belongings`' `buy_moped` takes, writing only
`explain`'s section (the pipeline checks it). The slice's own matrix is
`app/features/explain/tests/test_savings_target.py`.
"""

import uuid
from functools import cache
from typing import Any

import pytest

from app.features.belongings.engine.moped import BuyMopedAction
from app.features.belongings.engine.section import BelongingsSection
from app.features.explain.engine.savings_target import ExplainSection, PinSavingsTargetAction
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.phone.engine.options import TakeOptionAction, option_state
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.content_model import ContentSet
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.goals import available_money
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import MessagesSection
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view

KERNEL = build_kernel()
SEED = 9050
NBSP = " "


@cache
def _content() -> ContentSet:
    """Library v1 and config v1 as the repo has them."""
    content = load_content(CONTENT_ROOT, KERNEL.effect_table)
    return ContentSet(
        configs={"v1": content.configs["v1"]}, libraries={"v1": content.libraries["v1"]}
    )


def _apply(state: Any, action: Any) -> Any:
    return apply(state, action, _content(), SEED, KERNEL)


def _view(state: Any) -> Any:
    return view(state, _content(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _started(goal: str = "save_big") -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 20000}))
    start = StartAction(type="start", life_goal=goal, library_version="v1")  # type: ignore[arg-type]
    return _apply(state, start)


def _past_gift(goal: str = "save_big") -> Any:
    """A look picked and a gift of 20 000 put in savings."""
    state = _started(goal)
    for action in (
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = _apply(state, action)
    return state


def _pin(target: str) -> PinSavingsTargetAction:
    return PinSavingsTargetAction(type="pin_savings_target", target=target)  # type: ignore[arg-type]


def _at(state: Any, month: int, current: int) -> Any:
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    money = Balance(amount=current, parts={"system:pengegave": current})
    return with_section(state, book.model_copy(update={"month": month, "current": money}))


def test_pinning_during_the_setup_is_refused() -> None:
    with pytest.raises(ActionRefused) as refused:
        _apply(_started(), _pin("car_licence"))
    assert refused.value.code == "wrong_step"


def test_the_bank_message_arrives_through_the_selection_step() -> None:
    """20 000 of the car licence's 32 500 kr is past 50 %: the next month's selection step
    brings M-171 with the name and the price, and the bank's panel shows the target."""
    state = _apply(_past_gift(), _pin("car_licence"))
    panel = _view(state).explain.savings_target
    assert panel.heading == "Sparemål: Billappen"
    assert panel.status_text == "Kan kjøpes fra januar 2029."
    version = section(state, GameCore).plan_version
    state = _apply(state, ContinueAction(type="continue", plan_version=version))
    arrived = [m for m in section(state, MessagesSection).arrived if m.id == "M-171"]
    assert [(m.month, m.params) for m in arrived] == [
        (2, {"key": "car_licence", "target": "Billappen", "amount": f"32{NBSP}500{NBSP}kr"})
    ]
    assert not [m for m in section(state, MessagesSection).arrived if m.id == "M-170"]


def test_taking_the_pinned_licence_clears_it_and_only_explain_changes() -> None:
    pinned = _apply(_at(_past_gift(), 13, 30000), _pin("moped_licence"))
    taken = _apply(pinned, TakeOptionAction(type="take_option", option="moped_licence"))
    stored = section(taken, ExplainSection)
    assert stored.savings_target is None and stored.cleared is not None
    panel = _view(taken).explain.savings_target
    assert panel.cleared == "Du har Mopedlappen nå, så sparemålet er fjernet."
    assert "moped_licence" not in [choice.key for choice in panel.choices]


def test_buying_the_pinned_moped_clears_it() -> None:
    state = _at(_past_gift(), 13, 30000)
    licensed = section(state, BelongingsSection).model_copy(update={"moped_licence_month": 13})
    state = _apply(with_section(state, licensed), _pin("moped_new"))
    bought = _apply(state, BuyMopedAction(type="buy_moped", model="used"))
    assert section(bought, ExplainSection).savings_target is None
    panel = _view(bought).explain.savings_target
    # Pinned as new, bought used: the note names the item, not the model.
    assert panel.cleared == "Du har Egen moped nå, så sparemålet er fjernet."


def test_the_experiences_missing_amount_is_the_bank_rows() -> None:
    """Rule 13 (FR-48): the accounts cover the experience's price, the card's debt doesn't
    leave enough. The target is below 100 %, its «Mangler» is the bank row's missing
    amount, and the month opening after it brings no «Sparemålet er nådd!»."""
    content = _content()
    price = content.configs["v1"].figures.experience_price.value
    state = _at(_past_gift("experience"), 50, price)
    book = section(state, LedgerSection)
    debt = {"savings": Balance(amount=0), "card": Balance(amount=2000)}
    state = with_section(state, book.model_copy(update=debt))
    state = _apply(state, _pin("experience"))
    item = content.libraries["v1"].options["experience"]
    facts = merged_facts(state, KERNEL)
    shown = option_state(state, content.configs["v1"], facts, item, 50)
    assert shown is not None and shown.status == "missing_money"
    panel = _view(state).explain.savings_target
    assert panel.tenths is not None and panel.tenths < 1000
    missing = next(row for row in panel.rows if row.label == "Mangler")
    assert missing.amount == shown.missing == price - available_money(state)
    version = section(state, GameCore).plan_version
    state = _apply(state, ContinueAction(type="continue", plan_version=version))
    assert not [m for m in section(state, MessagesSection).arrived if m.id == "M-173"]
