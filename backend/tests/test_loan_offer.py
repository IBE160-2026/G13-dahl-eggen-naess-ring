"""The consumer loan's offer M-130 through the whole kernel (FR-18, FR-19, FR-25, FR-55, #431):
on the real v1 content it arrives from the bank in month 49, the FR-18 row's offer month,
outside the cap, and not while a consumer loan runs (`has_consumer_loan`). The library has
no option item for the loan, so the thread row carries no option card: the loan offer in
Penger shows the cost and why it can't be taken.
"""

import uuid
from functools import cache
from typing import Any

from app.features.credit.engine.section import ConsumerLoan, CreditSection
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.registry import build_kernel
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.content_model import ContentSet
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.selection import MessagesSection
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view

KERNEL = build_kernel()
SEED = 1300
OFFER = "M-130"
OFFER_MONTH = 49
CAP = 3


@cache
def _content() -> ContentSet:
    """Library v1 and config v1 as the repo has them."""
    content = load_content(CONTENT_ROOT, KERNEL.effect_table)
    return ContentSet(
        configs={"v1": content.configs["v1"]}, libraries={"v1": content.libraries["v1"]}
    )


def _view(state: Any) -> Any:
    return view(state, _content(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _month_48() -> Any:
    """Started on v1, a look picked, the gift saved, and month 48 open."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 20000}))
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    state = apply(state, start, _content(), SEED, KERNEL)
    for action in (
        AvatarChoiceAction(type="avatar_choice", look="look-1"),
        GiftChoiceAction(type="gift_choice", option=0),
    ):
        state = apply(state, action, _content(), SEED, KERNEL)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": OFFER_MONTH - 1}))
    book = section(state, LedgerSection)
    return with_section(state, book.model_copy(update={"month": OFFER_MONTH - 1}))


def _to_month_49(state: Any) -> Any:
    """Answers each event with its first free option, or continues, until month 49 opens."""
    while section(state, GameCore).current_month < OFFER_MONTH:
        shown = _view(state)
        if shown.pending == "event":
            free = [o.option for o in shown.event.options if o.amount == 0 and not o.locked]
            action: Any = EventChoiceAction(type="event_choice", option=free[0])
        else:
            version = section(state, GameCore).plan_version
            action = ContinueAction(type="continue", plan_version=version)
        state = apply(state, action, _content(), SEED, KERNEL)
    return state


def _in_month(state: Any) -> list[str]:
    arrived = section(state, MessagesSection).arrived
    return [m.id for m in arrived if m.month == OFFER_MONTH]


def test_month_49_brings_m_130_from_the_bank_outside_the_cap() -> None:
    state = _to_month_49(_month_48())
    ids = _in_month(state)
    # Offers arrive outside the cap of 3 (FR-55): at most 3 others beside it.
    assert OFFER in ids
    assert len([i for i in ids if i != OFFER]) <= CAP
    row = next(row for row in _view(state).phone.rows if row.month == OFFER_MONTH)
    assert (row.kind, row.sender_name, row.new, row.option) == ("offer", "Banken", True, None)
    assert row.text.startswith("Hei Ola! Du kan søke om forbrukslån hos oss")


def test_no_m_130_while_a_consumer_loan_runs() -> None:
    state = _month_48()
    loan = ConsumerLoan(taken_month=40, amount=20000, term=24, payment=970, choice_seq=1)
    state = with_section(state, section(state, CreditSection).model_copy(update={"loan": loan}))
    book = section(state, LedgerSection)
    owed = Balance(amount=12000, parts={"system:consumer_loan": 12000})
    state = with_section(state, book.model_copy(update={"consumer_loan": owed}))
    state = _to_month_49(state)
    # The loan still runs in month 49, so `has_consumer_loan` blocks the offer.
    assert section(state, CreditSection).loan is not None
    assert OFFER not in _in_month(state)
