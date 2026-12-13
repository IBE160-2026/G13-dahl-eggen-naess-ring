"""Rule 8's crisis check on the real kernel (Story 7.5, FR-32a, FR-49, UX-DR26, worked
examples 10 and 11): played months 40-44 make 41 and 44 crisis months, month 42's band
names month 44 with no confirm, and month 43's continue asks to confirm; a due month whose
trigger is gone when it opens is skipped with the note in «Denne måneden»; in month 60
the actions that start next month are listed and locked as having no effect; the check
reads the state after the month's plan; and in December after the BSU deduction too.

A slice's own tests can't import another slice, so these run here on the full kernel and
the engine fixtures' content (test wording, «Krise <key> <month>»). The months are set on
the state directly (as in `test_card_warning.py`); month 40 is April (active), 41 May, 42
June, 43 July (active) and 44 August. An active month's drawn event is set aside before
continuing, since these tests are about the cadence, not the event.
"""

import uuid
from typing import Any

from app.features.credit.engine.section import Card, CardPayment, CreditSection
from app.features.credit.engine.view import LOCKED_LAST_MONTH
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.money.engine.section import BsuRecord, MoneySection
from app.features.work.engine.plan import PlaceActivityAction
from app.features.work.engine.section import TaxRecord, WorkSection
from app.registry import build_kernel
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.draws import DrawStore, pengegave_key
from app.shared.engine.ledger import Balance, LedgerSection, year_of
from app.shared.engine.pipeline import apply
from app.shared.engine.selection import SelectionSection, open_event
from app.shared.engine.state import LAST_MONTH, GameCore, new_state, section, with_section
from app.shared.engine.triggers import CrisisMonth, TriggersSection
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set

SEED = 424242
KERNEL = build_kernel()


def _apply(state: Any, action: Any) -> Any:
    return apply(state, action, content_set(), SEED, KERNEL)


def _view(state: Any) -> Any:
    return view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _balance(amount: int, cause: str = "system:wage") -> Balance:
    return Balance(amount=amount, parts={cause: amount} if amount > 0 else {})


def _at(month: int, *, current: int, savings: int = 0) -> Any:
    """Past the setup in `month`, with no event open and `current` kroner on the current
    account."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = state.model_copy(update={"draws": DrawStore(values={f"1:{pengegave_key()}": 1000})})
    state = _apply(state, StartAction(type="start", life_goal="save_big", library_version="v1"))
    state = _apply(state, AvatarChoiceAction(type="avatar_choice", look="look-1"))
    state = _apply(state, GiftChoiceAction(type="gift_choice", option=0))
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(
        state,
        book.model_copy(
            update={
                "month": month,
                "current": _balance(current),
                "savings": _balance(savings),
                "entries": [],
            }
        ),
    )


def _set_aside_the_event(state: Any) -> Any:
    """The month's drawn event, if any, set aside: the cadence is under test."""
    if open_event(state) is None:
        return state
    return with_section(state, SelectionSection(month=section(state, GameCore).current_month))


def _continue(state: Any) -> Any:
    state = _set_aside_the_event(state)
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return _apply(state, action)


def _crisis(state: Any) -> CrisisMonth | None:
    return section(state, TriggersSection).crisis


def test_worked_example_10_months_40_to_44() -> None:
    # Below zero at the end of month 40, and nothing coming in to clear it.
    state = _continue(_at(40, current=-5000))
    assert section(state, GameCore).current_month == 41
    assert _crisis(state) == CrisisMonth(month=41, true=("below_zero",))
    # Month 41, the crisis month: the band names 44, after the cooldown; no confirm.
    shown = _view(state)
    assert (shown.crisis.check.status, shown.crisis.check.month) == ("later", 44)
    assert shown.continue_warning == "none"

    state = _continue(state)
    assert _crisis(state) == CrisisMonth(month=41, true=("below_zero",))
    # Month 42: the trigger shown with month 44 («hvis det fortsatt gjelder da»), no confirm.
    shown = _view(state)
    check = shown.crisis.check
    assert (check.status, check.month, check.tone) == ("later", 44, "bad")
    assert check.heading == "Krise check.later august"
    assert (shown.continue_warning, shown.continue_warning_text) == ("none", None)
    # Hjem's CTA would continue at once; the bank's band says what comes.
    assert shown.hub.continue_label is not None

    state = _continue(state)
    assert section(state, GameCore).current_month == 43
    # Month 43, the last cooldown month: the next month can be a crisis month.
    shown = _view(state)
    assert (shown.crisis.check.status, shown.crisis.check.month) == ("now", 44)
    assert shown.crisis.check.heading == "Krise check.now august"
    assert shown.continue_warning == "trigger"
    assert shown.continue_warning_text == "Krise warning.trigger august"

    state = _continue(state)
    assert section(state, GameCore).current_month == 44
    assert _crisis(state) == CrisisMonth(month=44, true=("below_zero",))
    # Until Story 7.7 a crisis month opens as an ordinary month: August is quiet.
    assert _view(state).pending == "none"


def test_a_due_month_cleared_at_its_opening_is_skipped_with_the_note() -> None:
    # Missed twice with 600 kr overdue at the end of month 50 (February); the whole bill is
    # paid when month 51 (March, quiet) opens, so its opening recheck finds no trigger.
    state = _at(50, current=20000)
    book = section(state, LedgerSection)
    state = with_section(state, book.model_copy(update={"card": _balance(3000, "system:spending")}))
    card = Card(
        taken_month=37,
        limit=10000,
        payment=CardPayment(mode="full"),
        overdue=600,
        missed_months=2,
        choice_seq=1,
    )
    state = with_section(state, CreditSection(card=card))
    assert _view(state).crisis.check.triggers == ["missed_minimum"]
    after = _continue(state)
    own = section(after, TriggersSection)
    assert own.latest is not None and own.latest.true == ("missed_minimum",)
    assert own.skipped == 51 and own.crisis is None
    shown = _view(after)
    # The note in «Denne måneden», no crisis, nothing else changes: a quiet month.
    assert shown.crisis.skipped == "Krise skipped"
    assert shown.pending == "none"
    assert section(after, SelectionSection).event is None
    # The overdue amount is paid: the band reads «Kortet er betalt».
    assert (shown.crisis.check.status, shown.crisis.check.tone) == ("paid", "good")
    assert shown.continue_warning == "none"


def test_worked_example_11_month_60_is_a_crisis_month_and_continue_warns_of_the_loss() -> None:
    state = _continue(_at(LAST_MONTH - 2, current=-5000))
    assert _crisis(state) == CrisisMonth(month=LAST_MONTH - 1, true=("below_zero",))
    # Month 59 in the cooldown: month 60 can be a crisis month all the same.
    shown = _view(state)
    assert (shown.crisis.check.status, shown.crisis.check.month) == ("now", LAST_MONTH)
    assert shown.continue_warning == "month_59"
    assert shown.continue_warning_text == "Krise warning.month_59 desember"
    state = _continue(state)
    assert _crisis(state) == CrisisMonth(month=LAST_MONTH, true=("below_zero",))
    shown = _view(state)
    assert shown.crisis.check.status == "last"
    assert (shown.continue_warning, shown.continue_warning_text) == (
        "month_60",
        "Krise warning.month_60",
    )


def test_month_60s_next_month_actions_have_no_effect() -> None:
    state = _at(LAST_MONTH, current=1000)
    card = Card(taken_month=37, limit=10000, payment=CardPayment(mode="full"), choice_seq=1)
    shown = _view(with_section(state, CreditSection(card=card)))
    # Listed as having no effect (FR-49) and locked by the slices.
    assert "set_card_payment" in shown.no_effect_actions
    # #505: every action whose effect starts next month, except the two whose handler
    # refuses them in month 60 (`invalid_option`), which month 60 can't send at all.
    refused = {"ask_hours", "borrow_car"}
    assert refused <= set(KERNEL.next_month_actions)
    assert "take_job" in shown.no_effect_actions
    assert shown.no_effect_actions == [
        action for action in KERNEL.next_month_actions if action not in refused
    ]
    for month in (LAST_MONTH - 1, LAST_MONTH + 1):
        assert _view(_at(month, current=1000)).no_effect_actions == []
    assert shown.credit.card.payment_locked_reason == LOCKED_LAST_MONTH
    assert shown.continue_warning == "none"


def test_the_check_reads_the_state_after_the_months_plan() -> None:
    # No wage, so the debt line is the 5 000 kr floor. 5 100 kr on the card less 200 kr on
    # the current account is 4 900 kr; «Kafé med en venn» (129 kr, card use off) paid from
    # the account at the month's end leaves 71 kr, so net debt is 5 029 kr, over the line.
    state = _at(20, current=200)
    book = section(state, LedgerSection)
    state = with_section(state, book.model_copy(update={"card": _balance(5100, "system:spending")}))
    card = Card(taken_month=19, limit=10000, payment=CardPayment(mode="full"), choice_seq=1)
    state = with_section(state, CreditSection(card=card))
    shown = _view(state)
    assert (shown.crisis.check.status, shown.continue_warning) == ("none", "none")
    plan = section(state, GameCore).plan_version
    planned = _apply(
        state, PlaceActivityAction(type="place_activity", activity="A-005", plan_version=plan)
    )
    shown = _view(planned)
    check = shown.crisis.check
    assert check.triggers == ["debt"]
    assert (check.status, check.month) == ("now", 21)
    assert shown.continue_warning == "trigger"


def test_a_december_bsu_deduction_that_clears_the_trigger_asks_nothing() -> None:
    # December of year 4 (month 48): 300 kr below 0, and 10 000 kr put in the BSU this year
    # with tax well above the 1 000 kr deduction. The deduction is paid when continuing,
    # before the month-end trigger record, so the account ends at 700 kr: no crisis.
    state = _at(48, current=-300)
    work = section(state, WorkSection)
    taxed = work.model_copy(update={"taxes": (TaxRecord(month=45, amount=5000),)})
    state = with_section(state, taxed)
    assert _view(state).continue_warning == "trigger"
    bsu = BsuRecord(opened=True, deposit_year=year_of(48), deposited=10_000)
    saved = with_section(state, section(state, MoneySection).model_copy(update={"bsu": bsu}))
    shown = _view(saved)
    assert shown.crisis.check.status == "none"
    assert (shown.continue_warning, shown.continue_warning_text) == ("none", None)
    # Continuing records no trigger at the end of month 48.
    after = _continue(saved)
    own = section(after, TriggersSection)
    assert own.latest is not None and (own.latest.month, own.latest.true) == (48, ())
