"""The moped's unexpected expenses through the whole kernel (FR-24, FR-28, FR-29, FR-48,
AD-6, AD-16; Stories 3.5, 8.2 and 8.3; Epic 3 retro R3, action C4, #529).

`money`'s unexpected-expense step reads `owns_moped` only as a fact (AD-16), and its own
tests stub that fact. Here the real slices provide it on library v1: the player takes the
moped licence (`take_option`, Story 8.2) and buys a used moped (`buy_moped`, Story 8.3),
then the next game year plans a moped expense (U-002 to U-005). Kept, the moped is
charged that expense in its month; sold before that month (`sell_moped`), the re-check
finds it no longer fits and charges the general U-001 instead (Story 3.5's «a moped sold
since the draw»), storing that draw so a reload repeats it.

The year's draws are stored at its first month before it opens, so the slot is a moped
expense in a known month whatever the seed draws (AD-6: a stored draw is read back).
"""

import uuid
from functools import cache
from typing import Any

import pytest

from app.features.belongings.engine.moped import BuyMopedAction, SellMopedAction
from app.features.belongings.engine.section import BelongingsSection
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.money.engine.section import MoneySection
from app.features.phone.engine.options import TakeOptionAction
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.content_model import ContentSet
from app.shared.engine.draws import (
    DrawStore,
    moped_insurance_share_key,
    pengegave_key,
    store_key,
    unexpected_general_key,
    unexpected_kind_key,
    unexpected_month_key,
)
from app.shared.engine.facts import merged_facts
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view

KERNEL = build_kernel()
SEED = 9040
# Game year 2 (age 17) opens in month 25; slot 0's expense falls in month 27 (March).
YEAR_START = 25
EXPENSE_MONTH = 27
# The moped expenses and the price each is charged at (config v1's figures).
MOPED_EXPENSES = {
    "U-002": "price_moped_service",
    "U-003": "price_moped_tyre",
    "U-004": "price_moped_brake_pads",
    "U-005": "price_moped_drive_belt",
}


@cache
def _v1() -> ContentSet:
    content = load_content(CONTENT_ROOT, KERNEL.effect_table)
    return ContentSet(
        configs={"v1": content.configs["v1"]}, libraries={"v1": content.libraries["v1"]}
    )


def _apply(state: Any, action: Any) -> Any:
    return apply(state, action, _v1(), SEED, KERNEL)


def _month(state: Any) -> int:
    return section(state, GameCore).current_month


def _next(state: Any) -> Any:
    """Answers the month's event with its first free option, or continues."""
    shown = view(state, _v1(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    if shown.pending == "event":
        free = [o.option for o in shown.event.options if o.amount == 0 and not o.locked]
        return _apply(state, EventChoiceAction(type="event_choice", option=free[0]))
    version = section(state, GameCore).plan_version
    return _apply(state, ContinueAction(type="continue", plan_version=version))


def _until(state: Any, month: int) -> Any:
    """Played until `month` has opened and its event is answered."""
    while _month(state) < month or _pending(state) == "event":
        state = _next(state)
    return state


def _pending(state: Any) -> str:
    return view(state, _v1(), KERNEL, nickname="Ola", start_versions=("v1", "v1")).pending


def _with_draws(state: Any, values: dict[str, int]) -> Any:
    store = section(state, DrawStore)
    return with_section(state, DrawStore(values={**store.values, **values}))


def _kind_index(expense: str) -> int:
    """The draw's index of `expense` among those eligible for a moped owner at 17: the
    library's expenses with no flag or `owns_moped`, sorted by id (AD-6)."""
    expenses = _v1().libraries["v1"].expenses.values()
    owner = sorted(e.id for e in expenses if set(e.requires_flags) <= {"owns_moped"})
    return owner.index(expense)


def _general_index(expense: str) -> int:
    """The fallback draw's index of `expense` among the expenses that require no flag,
    sorted by id (Story 3.5's re-check)."""
    expenses = _v1().libraries["v1"].expenses.values()
    return sorted(e.id for e in expenses if not e.requires_flags).index(expense)


@cache
def _bought() -> Any:
    """Month 24 on v1: the moped licence taken and a used moped bought in month 16, with
    30 000 kr put on the current account by hand (the licence alone is 12 000 kr); the
    licence, the purchase and the play are the real actions."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = _with_draws(state, {store_key(1, pengegave_key()): 20_000})
    state = _apply(state, StartAction(type="start", life_goal="save_big", library_version="v1"))
    state = _apply(state, AvatarChoiceAction(type="avatar_choice", look="look-1"))
    state = _apply(state, GiftChoiceAction(type="gift_choice", option=0))
    state = _until(state, 16)
    book = section(state, LedgerSection)
    money = Balance(amount=30_000, parts={"system:pengegave": 30_000})
    state = with_section(state, book.model_copy(update={"current": money}))
    state = _apply(state, TakeOptionAction(type="take_option", option="moped_licence"))
    # The insurance share drawn «no» (below 5 000 is yes), as in `test_upcoming`.
    state = _with_draws(state, {store_key(16, moped_insurance_share_key()): 9_999})
    state = _apply(state, BuyMopedAction(type="buy_moped", model="used"))
    state = _until(state, YEAR_START - 1)
    # Still owned just before year 2 is planned, so a failure below is the provider's.
    assert merged_facts(state, KERNEL)["owns_moped"] is True
    assert section(state, BelongingsSection).moped is not None
    return state


def _owner(expense: str) -> Any:
    """`_bought()` with year 2's slot 0 stored as `expense` in month 27."""
    return _with_draws(
        _bought(),
        {
            store_key(YEAR_START, unexpected_month_key(0)): EXPENSE_MONTH,
            store_key(YEAR_START, unexpected_kind_key(0)): _kind_index(expense),
        },
    )


def _slot_0(state: Any) -> Any:
    (record,) = [r for r in section(state, MoneySection).unexpected if r.year == 2 and r.slot == 0]
    return record


def _unexpected_entries(state: Any) -> list[tuple[str, int]]:
    """The open month's `out/unexpected` entries (the ledger keeps only the open month's)."""
    return [
        (entry.cause, entry.amount)
        for entry in section(state, LedgerSection).entries
        if (entry.flow_class, entry.part) == ("out", "unexpected")
    ]


def _price(name: str) -> int:
    return getattr(_v1().configs["v1"].figures, name).value


@pytest.mark.parametrize("expense", sorted(MOPED_EXPENSES))
def test_a_moped_owner_is_charged_the_planned_moped_expense(expense: str) -> None:
    state = _until(_owner(expense), YEAR_START)
    assert (_slot_0(state).month, _slot_0(state).expense) == (EXPENSE_MONTH, expense)
    state = _until(state, EXPENSE_MONTH)
    assert section(state, BelongingsSection).moped is not None
    price = _price(MOPED_EXPENSES[expense])
    assert (_slot_0(state).charged, _slot_0(state).amount) == (expense, price)
    assert _unexpected_entries(state) == [("system:unexpected_expense", price)]


def test_a_moped_sold_before_its_expense_is_charged_the_general_one() -> None:
    state = _until(_owner("U-002"), YEAR_START)
    assert _slot_0(state).expense == "U-002"
    state = _apply(state, SellMopedAction(type="sell_moped"))
    assert section(state, BelongingsSection).moped is None
    assert merged_facts(state, KERNEL)["owns_moped"] is False
    state = _until(state, EXPENSE_MONTH)
    price = _price("price_phone_screen")
    assert (_slot_0(state).charged, _slot_0(state).amount) == ("U-001", price)
    assert _unexpected_entries(state) == [("system:unexpected_expense", price)]
    # The replacement is a stored draw (AD-6) holding U-001's index among the general
    # expenses, so a reload charges U-001 again.
    stored = section(state, DrawStore).values
    assert stored[store_key(EXPENSE_MONTH, unexpected_general_key(0))] == _general_index("U-001")
