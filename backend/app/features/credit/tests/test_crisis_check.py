"""Rule 8's crisis check in `credit` (Story 7.5, FR-32a, FR-49, UX-DR26, worked examples 9-11):
the fact `net_debt_excl_family`, the opening recheck in the month loop, the band (`crisis`
part) with its statuses and sentence, the skipped note, and the kernel's `continue_warning`,
on a test kernel of `credit` and a stub slice that provides the facts other slices own
(the setup, the life goal, the steady wage and the 3-month average wage).

The texts are the engine fixtures' test wording («Krise <key> <month>»), so the tests read
which text was chosen and the month filled in.
"""

import uuid
from fractions import Fraction
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.features.credit import contrib
from app.features.credit.engine.crisis import net_debt_excl_family
from app.features.credit.engine.loan import TakeLoanAction
from app.features.credit.engine.section import Card, CardPayment, CreditSection
from app.features.credit.tests import test_credit_engine as engine
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.state import LAST_MONTH, GameCore, new_state, section, with_section
from app.shared.engine.triggers import (
    CrisisMonth,
    MonthEndTriggers,
    Trigger,
    TriggersSection,
)
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set

SEED = 7


class Stub(BaseModel):
    """The stub slice's section: the facts other slices provide."""

    model_config = ConfigDict(frozen=True)
    gift_done: bool = True
    average: int = 0


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("credit")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("gift_done", 90, lambda state: section(state, Stub).gift_done)
    builder.add_fact("life_goal", 91, lambda state: "save_big")
    builder.add_fact("steady_monthly_wage", 92, lambda state: None)
    builder.add_fact("average_wage_3m", 93, lambda state: Fraction(section(state, Stub).average))
    return builder.build()


KERNEL = _kernel()


def _balance(amount: int) -> Balance:
    return Balance(amount=amount, parts={"system:wage": amount} if amount > 0 else {})


def _started(
    month: int,
    *,
    current: int = 0,
    savings: int = 0,
    card: int = 0,
    family: int = 0,
    bsu: int = 0,
    **stub: Any,
) -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = apply(
        state,
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        content_set(),
        SEED,
        KERNEL,
    )
    state = with_section(state, Stub(**stub))
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    owed = {
        "card": Balance(amount=card, parts={"system:spending": card} if card else {}),
        "family_loan": Balance(amount=family, parts={"system:family": family} if family else {}),
    }
    return with_section(
        state,
        book.model_copy(
            update={
                "month": month,
                "current": _balance(current),
                "savings": _balance(savings),
                "bsu": _balance(bsu),
                **owed,
            }
        ),
    )


def _triggers(state: Any, **fields: Any) -> Any:
    return with_section(state, TriggersSection(**fields))


def _end(month: int, *true: Trigger) -> MonthEndTriggers:
    return MonthEndTriggers(month=month, true=true)


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return apply(state, action, content_set(), SEED, KERNEL)


def _view(state: Any) -> Any:
    return view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _with_card(state: Any, *, overdue: int, missed: int) -> Any:
    card = Card(
        taken_month=37,
        limit=10000,
        payment=CardPayment(mode="full"),
        overdue=overdue,
        missed_months=missed,
        choice_seq=1,
    )
    return with_section(state, CreditSection(card=card))


# --- the fact (rule 8, worked example 9) ----------------------------------------------------


def test_worked_example_9_net_debt() -> None:
    # (a) card 9 000 + a consumer loan of 17 000 (a 26 000 card stands in here; the real loan
    # is the next test).
    assert net_debt_excl_family(_started(43, card=26000)) == 26000
    # (b) the 17 000 is a family loan: it doesn't count.
    assert net_debt_excl_family(_started(43, card=9000, family=17000)) == 9000
    # (c) 2 000 in savings and (f) 2 000 on the current account are taken off.
    assert net_debt_excl_family(_started(43, card=26000, savings=2000)) == 24000
    assert net_debt_excl_family(_started(43, card=26000, current=2000)) == 24000


def test_worked_example_9a_with_a_real_consumer_loan() -> None:
    # A 17 000 kr consumer loan taken through `take_loan` (Story 7.3; a wage whose cap fits
    # it), its money spent, and 9 000 kr on the card: 9 000 + 17 000 = 26 000 kr.
    take = TakeLoanAction.model_validate({"type": "take_loan", "amount": 17000, "term": 24})
    state = engine._apply(engine._started(37, average=20000), take)
    book = section(state, LedgerSection)
    assert book.consumer_loan.amount == 17000
    spent = book.model_copy(
        update={
            "current": _balance(0),
            "card": Balance(amount=9000, parts={"system:spending": 9000}),
        }
    )
    state = with_section(state, spent)
    assert net_debt_excl_family(state) == 26000
    assert merged_facts(state, engine.KERNEL)["net_debt_excl_family"] == 26000
    # With example 9's average wage of 8 452 kr the limit is 25 356 kr: the debt trigger.
    state = with_section(state, section(state, engine.Stub).model_copy(update={"average": 8452}))
    shown = view(state, content_set(), engine.KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    assert shown.crisis.check.triggers == ["debt"]


def test_net_debt_ignores_a_negative_account_and_the_bsu_and_is_never_below_0() -> None:
    assert net_debt_excl_family(_started(43, card=6000, current=-500)) == 6000
    assert net_debt_excl_family(_started(43, card=6000, bsu=5000)) == 6000
    assert net_debt_excl_family(_started(43, card=1000, savings=3000)) == 0
    assert net_debt_excl_family(_started(10)) == 0


def test_the_fact_feeds_the_debt_trigger_and_the_missed_minimum_fact_the_other() -> None:
    state = _started(43, card=26000, average=8452)
    facts = merged_facts(state, KERNEL)
    assert facts["net_debt_excl_family"] == 26000
    assert _view(state).crisis.check.triggers == ["debt"]
    # Missed twice with something overdue: the trigger; once: none.
    missed = _with_card(_started(43, current=100), overdue=600, missed=2)
    assert _view(missed).crisis.check.triggers == ["missed_minimum"]
    once = _with_card(_started(43, current=100), overdue=300, missed=1)
    assert _view(once).crisis.check.triggers == []
    # Below zero (F4's third trigger).
    assert _view(_started(20, current=-1)).crisis.check.triggers == ["below_zero"]


# --- the opening recheck in the month loop -------------------------------------------------


def test_a_trigger_at_the_months_end_makes_the_next_a_crisis_month() -> None:
    state = _continue(_started(40, current=-400))
    own = section(state, TriggersSection)
    assert own.latest == _end(40, "below_zero")
    assert own.crisis == CrisisMonth(month=41, true=("below_zero",))
    # Until Story 7.7 a crisis month opens as an ordinary month.
    assert _view(state).pending == "none"


def test_a_due_month_cleared_at_its_opening_is_skipped_with_a_note() -> None:
    # The end of 50 had the trigger; month 51 opens with the account above 0.
    state = _triggers(_started(51, current=300), latest=_end(50, "below_zero"))
    after_open = KERNEL.slot_steps("crisis_recheck")[0].run(state, _context(state), 51)
    own = section(after_open, TriggersSection)
    assert own.skipped == 51 and own.crisis is None
    shown = _view(after_open)
    assert shown.crisis.skipped == "Krise skipped"
    assert shown.pending == "none"
    # The note belongs to the skipped month only.
    later = with_section(
        after_open, section(after_open, GameCore).model_copy(update={"current_month": 52})
    )
    assert _view(later).crisis.skipped is None


def _context(state: Any) -> KernelContext:
    return KernelContext(
        content=content_set().libraries["v1"],
        config=content_set().configs["v1"],
        facts=merged_facts(state, KERNEL),
        draws=Draws(SEED),
    )


# --- the band and continue_warning ---------------------------------------------------------


def test_no_trigger_is_none_with_no_warning() -> None:
    shown = _view(_started(20, current=100))
    check = shown.crisis.check
    assert (check.status, check.tone, check.month) == ("none", "good", None)
    assert check.heading == "Krise check.none"
    assert check.sentence == "Krise sentence.none"
    assert (shown.continue_warning, shown.continue_warning_text) == ("none", None)
    assert shown.crisis.skipped is None


def test_a_trigger_with_no_cooldown_is_now_and_asks_to_confirm() -> None:
    shown = _view(_started(20, current=-1))
    check = shown.crisis.check
    assert (check.status, check.tone, check.month) == ("now", "bad", 21)
    assert check.heading == "Krise check.now september"
    assert check.sentence == "Krise trigger.below_zero"
    assert shown.continue_warning == "trigger"
    assert shown.continue_warning_text == "Krise warning.trigger september"


def test_a_crisis_month_in_the_next_calendar_year_carries_the_year() -> None:
    # December of year 3 (month 36): the crisis would start in January of year 4, so AD-13's
    # one month formatter adds the year (start year 2026 + 3).
    shown = _view(_started(36, current=-1))
    check = shown.crisis.check
    assert (check.status, check.month) == ("now", 37)
    assert check.heading == "Krise check.now januar 2029"
    assert shown.continue_warning_text == "Krise warning.trigger januar 2029"


def test_worked_example_10_month_42_names_44_and_asks_nothing() -> None:
    state = _triggers(
        _started(42, current=-1),
        latest=_end(41, "below_zero"),
        crisis=CrisisMonth(month=41, true=("below_zero",)),
    )
    shown = _view(state)
    check = shown.crisis.check
    assert (check.status, check.month) == ("later", 44)
    assert check.heading == "Krise check.later august"
    assert check.sentence == "Krise trigger.below_zero Krise line.cooldown"
    # A trigger during the cooldown: the next month can't be a crisis month, no confirm.
    assert (shown.continue_warning, shown.continue_warning_text) == ("none", None)


def test_worked_example_10_month_43_is_now_and_asks_to_confirm() -> None:
    state = _triggers(
        _started(43, current=-1),
        latest=_end(42, "below_zero"),
        crisis=CrisisMonth(month=41, true=("below_zero",)),
    )
    shown = _view(state)
    assert (shown.crisis.check.status, shown.crisis.check.month) == ("now", 44)
    assert shown.continue_warning == "trigger"


def test_every_true_trigger_is_named_in_rule_8s_order() -> None:
    state = _with_card(_started(43, current=-1, card=6000), overdue=600, missed=2)
    check = _view(state).crisis.check
    assert check.triggers == ["below_zero", "missed_minimum", "debt"]
    assert check.sentence == (
        "Krise trigger.below_zero Krise trigger.missed_minimum Krise trigger.debt"
    )


def test_month_59_in_a_cooldown_is_now_with_the_last_chance_line() -> None:
    state = _triggers(
        _started(LAST_MONTH - 1, current=-1),
        latest=_end(58, "below_zero"),
        crisis=CrisisMonth(month=58, true=("below_zero",)),
    )
    shown = _view(state)
    check = shown.crisis.check
    assert (check.status, check.month) == ("now", LAST_MONTH)
    assert check.sentence == "Krise trigger.below_zero Krise line.month_59 desember"
    assert shown.continue_warning == "month_59"
    assert shown.continue_warning_text == "Krise warning.month_59 desember"


def test_month_59_with_no_trigger_asks_nothing() -> None:
    shown = _view(_started(LAST_MONTH - 1, current=100))
    assert (shown.crisis.check.status, shown.continue_warning) == ("none", "none")


def test_month_60_skipped_and_true_again_is_last_and_month_60() -> None:
    # The end of 59 had the trigger, month 60's crisis was skipped at its opening, and the
    # account is below 0 again before continuing: only the two month-ends count.
    state = _triggers(
        _started(LAST_MONTH, current=-1),
        previous=_end(58, "below_zero"),
        latest=_end(59, "below_zero"),
        crisis=CrisisMonth(month=58, true=("below_zero",)),
        skipped=LAST_MONTH,
    )
    shown = _view(state)
    check = shown.crisis.check
    assert (check.status, check.tone, check.month) == ("last", "bad", None)
    assert check.heading == "Krise check.last"
    assert check.sentence == "Krise trigger.below_zero Krise line.month_60"
    assert shown.continue_warning == "month_60"
    assert shown.continue_warning_text == "Krise warning.month_60"
    assert shown.crisis.skipped == "Krise skipped"


def test_month_60_with_a_trigger_new_since_59_is_final() -> None:
    state = _triggers(_started(LAST_MONTH, current=-1), latest=_end(59))
    shown = _view(state)
    check = shown.crisis.check
    # No crisis comes after month 60, and a new trigger is no loss, but it holds: the band
    # says so and names it (review of #430), and continuing asks nothing.
    assert (check.status, check.tone, check.month) == ("final", "bad", None)
    assert check.heading == "Krise check.final"
    assert check.sentence == "Krise trigger.below_zero Krise line.final"
    assert check.triggers == ["below_zero"]
    assert shown.continue_warning == "none"


def test_month_60_never_falls_through_to_paid_while_another_trigger_holds() -> None:
    # The minimum was missed at the end of month 59 and is paid now, but the account is
    # below 0 (new in month 60): the band is `final`, never «Kortet er betalt».
    state = _triggers(_started(LAST_MONTH, current=-1), latest=_end(59, "missed_minimum"))
    shown = _view(state)
    check = shown.crisis.check
    assert check.triggers == ["below_zero"]
    assert check.status == "final"
    assert shown.continue_warning == "none"


def test_month_60_names_only_the_triggers_that_carried_over_from_59() -> None:
    # Below 0 is new in month 60; the debt was true at the end of month 59 too.
    state = _triggers(_started(LAST_MONTH, current=-1, card=6000), latest=_end(59, "debt"))
    shown = _view(state)
    check = shown.crisis.check
    assert check.triggers == ["below_zero", "debt"]
    assert check.status == "last"
    assert check.sentence == "Krise trigger.debt Krise line.month_60"
    assert shown.continue_warning == "month_60"


def test_another_trigger_at_59_than_now_is_no_loss() -> None:
    state = _triggers(_started(LAST_MONTH, current=-1), latest=_end(59, "debt"))
    assert _view(state).continue_warning == "none"


def test_paying_what_is_overdue_turns_the_band_to_paid() -> None:
    state = _triggers(_started(44, current=100), latest=_end(43, "missed_minimum"))
    paid = _with_card(state, overdue=0, missed=0)
    check = _view(paid).crisis.check
    assert (check.status, check.tone) == ("paid", "good")
    assert check.heading == "Krise check.paid"
    assert check.sentence == "Krise sentence.paid"
    # Still overdue: the trigger stands.
    unpaid = _with_card(state, overdue=600, missed=2)
    assert _view(unpaid).crisis.check.status == "now"


def test_the_check_reads_the_state_after_the_plan() -> None:
    # Nothing planned on this kernel: the copy is the state, so the check is the same; the
    # point is that the view hands the after-the-plan copy's check to the part.
    state = _started(20, current=-1)
    assert _view(state).crisis.check.triggers == ["below_zero"]


def test_no_check_during_the_setup_or_after_the_life() -> None:
    setup = _view(_started(1, current=-1, gift_done=False))
    assert setup.crisis.check is None
    assert setup.continue_warning == "none"
    state = _started(20, current=-1)
    done = with_section(state, section(state, GameCore).model_copy(update={"status": "ended"}))
    shown = _view(done)
    assert shown.crisis is None and shown.continue_warning == "none"


def test_no_playthrough_has_no_part() -> None:
    shown = view(None, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    assert shown.crisis is None
    assert (shown.continue_warning, shown.continue_warning_text) == ("none", None)
