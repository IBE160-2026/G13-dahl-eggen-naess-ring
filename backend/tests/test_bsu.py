"""The BSU on the real kernel (Story 3.2): it never pays for a choice, and the year end
shows its expected deduction under the money chips.

The `life` slice's `money` effect and the `year` slice's year end read the BSU only
through the ledger and the `year_end.money` row slot; a slice's own tests can't import
another slice, so these run here on the full kernel and the engine fixtures' content.
Story 6.5 gives `tax_this_year` its provider, `work`'s tax step: with no wage the
deduction is 0 kr, and with real tax December pays the real deduction, a withdrawal claws
it back, and the year end shows `work`'s tax line before the BSU line.
"""

import uuid
from decimal import Decimal
from typing import Any

from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.effects import MoneyParams, money_possible
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.money.engine.bsu import BsuDepositAction, BsuWithdrawAction
from app.features.money.engine.section import MoneySection
from app.features.money.engine.transfer import TransferAction
from app.features.work.engine.section import Job, WorkSection
from app.features.work.engine.tax import year_tax
from app.registry import build_kernel
from app.shared.engine import ledger
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.format import format_kroner
from app.shared.engine.ledger import LedgerSection, system_cause
from app.shared.engine.pipeline import apply
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import config, content_set, with_event

SEED = 424242
KERNEL = build_kernel()
NBSP = " "


def _apply(state: Any, action: Any) -> Any:
    return apply(state, action, content_set(), SEED, KERNEL)


def _view(state: Any) -> Any:
    return view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _saved_gift(gift: int = 20_000) -> Any:
    """Past the setup with the whole gift on savings."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = state.model_copy(update={"draws": DrawStore(values={f"1:{pengegave_key()}": gift})})
    state = _apply(state, StartAction(type="start", life_goal="save_big", library_version="v1"))
    state = _apply(state, AvatarChoiceAction(type="avatar_choice", look="look-1"))
    return _apply(state, GiftChoiceAction(type="gift_choice", option=0))


def _play_to(state: Any, month: int) -> Any:
    while section(state, GameCore).current_month < month:
        shown = _view(state)
        if shown.pending == "event":
            free = [o.option for o in shown.event.options if o.amount == 0 and not o.locked]
            action: Any = EventChoiceAction(type="event_choice", option=free[0])
        else:
            action = ContinueAction(
                type="continue", plan_version=section(state, GameCore).plan_version
            )
        state = _apply(state, action)
    return state


def test_the_bsu_never_pays_for_an_option() -> None:
    """BSU 20 000, savings 0, current 100: a 500 kr option isn't possible (400 kr
    missing). Savings stay at 0, because savings cover comes with Story 3.4."""
    state = _saved_gift()
    state = _apply(state, TransferAction(type="transfer", source="savings", amount=20_000))
    state = ledger.receive(
        state, 100, cause=system_cause("pengegave"), flow_class="in", part="other"
    )
    state = _apply(state, BsuDepositAction(type="bsu_deposit", amount=20_000))
    book = section(state, LedgerSection)
    assert (book.current.amount, book.savings.amount, book.bsu.amount) == (100, 0, 20_000)
    assert money_possible(state, MoneyParams(amount=-500), None) is False
    assert money_possible(state, MoneyParams(amount=-100), None) is True
    # The event view says what is missing from the current account alone: E-004's repair
    # costs 2 500 kr, so 2 400 kr is missing although the BSU holds 20 000 kr.
    repair = _view(with_event(state, "E-004")).event.options[0]
    assert repair.locked is True
    assert repair.missing_text is not None and f"2{NBSP}400{NBSP}kr" in repair.missing_text
    assert section(state, LedgerSection).savings.amount == 0


def test_the_year_end_shows_the_expected_deduction_for_an_open_bsu() -> None:
    """No wage, so no tax: the tax line says so, and the BSU line says 0 kr and that the
    BSU still pays through its higher interest (worked example 6); December pays nothing."""
    state = _saved_gift()
    state = _apply(state, TransferAction(type="transfer", source="savings", amount=5000))
    state = _apply(state, BsuDepositAction(type="bsu_deposit", amount=5000))
    state = _play_to(state, 12)
    end = _view(state).year.end
    assert end is not None
    tax, row = end.money_rows
    assert (tax.id, tax.text) == ("work.tax", "Ingen skatt: ingen lønn.")
    assert row.id == "money.bsu_deduction"
    assert row.text == f"Fradrag 0{NBSP}kr. Ingen skatt. 5,61{NBSP}% mot 2,87{NBSP}%."
    after = _apply(
        state, ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    )
    december = section(after, LedgerSection).closed[-1]
    assert december.month == 12 and "bsu_deduction" not in december.totals.get("in", {})


def _continue(state: Any) -> Any:
    return _apply(
        state, ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    )


def test_with_real_tax_december_pays_the_deduction_and_a_withdrawal_claws_it_back() -> None:
    """Story 6.5 with Story 3.2: 37.5 h a week from month 37 (31 694 kr a month at 18) and
    10 000 kr in the BSU in year 4. The year's tax is far above 1 000 kr, so the year end
    shows the tax line, then the BSU line with 1 000 kr; continuing pays 1 000 kr, and a
    withdrawal in January takes the 1 000 kr back."""
    state = _saved_gift()
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": 36}))
    book = section(state, LedgerSection)
    state = with_section(state, book.model_copy(update={"month": 36}))
    job = Job(option="part_time_job", weekly_hours=Decimal("37.5"), start_month=37, choice_seq=0)
    state = with_section(state, section(state, WorkSection).model_copy(update={"jobs": (job,)}))
    state = _play_to(state, 37)
    state = _apply(state, TransferAction(type="transfer", source="savings", amount=10_000))
    state = _apply(state, BsuDepositAction(type="bsu_deposit", amount=10_000))
    state = _play_to(state, 48)
    tax = year_tax(12 * 31_694, 48, config())
    assert sum(r.amount for r in section(state, WorkSection).taxes) == tax > 1000
    # December's tax is a «Skatt» transaction in the bank, money out under `system:tax`.
    taxed = [e for e in section(state, LedgerSection).entries if e.cause == "system:tax"]
    (entry,) = [e for e in _view(state).bank.entries if e.kind == "tax_tax"]
    assert (entry.key, entry.text, entry.amount) == ("out", "Post tax_tax", -taxed[0].amount)
    end = _view(state).year.end
    assert end is not None
    line, row = end.money_rows
    assert line.id == "work.tax"
    assert line.text == f"Skatt {format_kroner(tax)} av {format_kroner(12 * 31_694)}."
    assert (row.id, row.text) == (
        "money.bsu_deduction",
        f"Fradrag 1{NBSP}000{NBSP}kr. Kommer når du fortsetter.",
    )
    january = _continue(state)
    december = section(january, LedgerSection).closed[-1]
    assert december.month == 48 and december.totals["in"]["bsu_deduction"] == 1000
    assert section(january, MoneySection).bsu.deductions_received == 1000
    before = section(january, LedgerSection)
    after = _apply(january, BsuWithdrawAction(type="bsu_withdraw"))
    clawback = [e for e in section(after, LedgerSection).entries if e.part == "bsu_deduction"]
    assert [(e.flow_class, e.amount) for e in clawback] == [("out", 1000)]
    # The rest of the BSU reaches the current account.
    book = section(after, LedgerSection)
    assert book.bsu.amount == 0
    assert book.current.amount - before.current.amount == before.bsu.amount - 1000 > 0
