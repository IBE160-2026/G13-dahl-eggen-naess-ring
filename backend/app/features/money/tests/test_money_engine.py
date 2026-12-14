"""The `money` slice (Story 3.1): the transfer, savings interest, the bank and the hub's
interest chip, row by row of the spec's I/O matrix, on a test kernel.

The slice reads the start's setup only through the `gift_done` fact (AD-16), so the test
kernel has a stub slice that provides it from its own section. Money comes into the
current account through the ledger under the pengegave's system cause, or under a choice
recorded for the purpose, so the cause shares can be followed.
"""

import json
import uuid
from decimal import Decimal
from typing import Any, Literal, get_args

import pytest
from pydantic import BaseModel, ConfigDict

from app.features.money import contrib
from app.features.money.engine.interest import monthly_interest
from app.features.money.engine.section import InterestRecord, MoneySection
from app.features.money.engine.transfer import TARGETS, TransferAction, TransferSource
from app.shared.engine import ledger
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import ChoicesSection, record_choice
from app.shared.engine.content_model import MONEY_ENTRY_KINDS, ContentSet
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerSection, choice_cause, system_cause
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import config, content_set, library

SEED = 99
GIFT = system_cause("pengegave")
NBSP = " "


class Setup(BaseModel):
    """The stub slice's section: whether the start's setup is done."""

    model_config = ConfigDict(frozen=True)
    gift_done: bool = True


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("money")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_state_section("stub", Setup, 90)
    builder.add_fact("gift_done", 90, lambda state: section(state, Setup).gift_done)
    return builder.build()


KERNEL = _kernel()


def _started(*, current: int = 0, savings: int = 0, gift_done: bool = True) -> Any:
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
    state = with_section(state, Setup(gift_done=gift_done))
    if current + savings:
        state = ledger.receive(state, current + savings, cause=GIFT, flow_class="in", part="other")
    if savings:
        state = ledger.transfer(
            state,
            savings,
            source="current",
            target="savings",
            cause=GIFT,
            flow_class="internal",
            part="transfer",
        )
    return state


def _transfer(state: Any, amount: Any, source: Literal["current", "savings"] = "current") -> Any:
    action = TransferAction(type="transfer", source=source, amount=amount)
    return apply(state, action, content_set(), SEED, KERNEL)


def _refused(state: Any, amount: Any, source: Literal["current", "savings"] = "current") -> str:
    with pytest.raises(ActionRefused) as refused:
        _transfer(state, amount, source)
    return refused.value.code


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return apply(state, action, content_set(), SEED, KERNEL)


def _view(state: Any, content: ContentSet | None = None) -> Any:
    shown = content if content is not None else content_set()
    return view(state, shown, KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _book(state: Any) -> LedgerSection:
    return section(state, LedgerSection)


# --- the transfer ---------------------------------------------------------------------------


def test_a_transfer_to_savings_moves_the_money_and_carries_its_causes() -> None:
    state = _started(current=1000)
    after = _transfer(state, 400)
    book = _book(after)
    assert book.current == ledger.Balance(amount=600, parts={GIFT: 600})
    assert book.savings == ledger.Balance(amount=400, parts={GIFT: 400})
    assert book.entries[-1] == ledger.LedgerEntry(
        flow_class="internal",
        part="transfer",
        amount=400,
        source="current",
        target="savings",
        cause=system_cause("transfer"),
    )
    assert len(book.entries) == len(_book(state).entries) + 1
    # A money action is never a choice (AD-9).
    assert section(after, ChoicesSection) == section(state, ChoicesSection)
    assert book.choice_money == {}
    assert cause_link_errors(after) == []


def test_a_transfer_keeps_the_choice_that_put_the_money_there() -> None:
    """Savings trace back to the pengegave choice through a transfer (FR-39)."""
    state = _started(current=250)
    state, seq = record_choice(
        state, month=1, event_id="E-000", event_version=1, option=0, stress=0, social=0
    )
    state = ledger.receive(state, 750, cause=choice_cause(seq), flow_class="in", part="other")
    after = _transfer(state, 400)
    assert _book(after).savings.parts == {GIFT: 100, choice_cause(seq): 300}
    back = _transfer(after, 100, source="savings")
    assert _book(back).current.parts == {GIFT: 175, choice_cause(seq): 525}
    assert cause_link_errors(back) == []


def test_a_transfer_back_to_the_current_account() -> None:
    after = _transfer(_started(current=0, savings=300), 300, source="savings")
    assert (_book(after).current.amount, _book(after).savings.amount) == (300, 0)
    assert _book(after).entries[-1].source == "savings"


def test_more_than_the_source_holds_is_out_of_range() -> None:
    state = _started(savings=300)
    assert _refused(state, 301, source="savings") == "amount_out_of_range"


@pytest.mark.parametrize("amount", [0, -5])
def test_zero_or_below_is_not_positive(amount: int) -> None:
    assert _refused(_started(current=1000), amount) == "amount_not_positive"


@pytest.mark.parametrize("amount", [12.5, 12.0, -1.5])
def test_any_float_is_not_whole(amount: float) -> None:
    assert _refused(_started(current=1000), amount) == "amount_not_whole"


def test_the_checks_come_in_the_spec_order() -> None:
    """wrong_step first, then not whole, then not positive, then out of range."""
    assert _refused(_started(current=10, gift_done=False), 0.5) == "wrong_step"
    assert _refused(_started(current=10), -0.5) == "amount_not_whole"
    assert _refused(_started(current=0), 0) == "amount_not_positive"
    assert _refused(_started(current=0), 1) == "amount_out_of_range"


def test_a_transfer_during_setup_is_wrong_step() -> None:
    assert _refused(_started(current=1000, gift_done=False), 100) == "wrong_step"


def test_a_transfer_on_a_finished_life_is_game_ended() -> None:
    state = _started(current=1000)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"status": "completed"}))
    assert _refused(state, 100) == "game_ended"


def test_every_transfer_source_has_a_target() -> None:
    assert set(get_args(TransferSource)) == set(TARGETS)
    assert TransferAction.model_fields["source"].annotation == TransferSource


@pytest.mark.parametrize("source", ["bsu", "loan"])
def test_a_source_that_isnt_a_transfer_source_is_invalid_input(source: str) -> None:
    """A transfer moves money between the current account and savings only, also once
    Story 3.2 adds `bsu` to the ledger's accounts (rule 9 has its own actions)."""
    model = KERNEL.game_request_type
    base = {"request_id": str(uuid.uuid4()), "playthrough_id": None, "month": 1}
    body = {**base, "action": {"type": "transfer", "source": source, "amount": 12}}
    with pytest.raises(ValueError):
        model.model_validate_json(json.dumps(body), strict=True)


def test_a_transfer_is_strict_about_its_type() -> None:
    model = KERNEL.game_request_type
    base = {"request_id": str(uuid.uuid4()), "playthrough_id": None, "month": 1}
    for amount in ("12", True, None):
        body = {**base, "action": {"type": "transfer", "source": "current", "amount": amount}}
        with pytest.raises(ValueError):
            model.model_validate_json(json.dumps(body), strict=True)
    ok = {**base, "action": {"type": "transfer", "source": "current", "amount": 12}}
    assert model.model_validate_json(json.dumps(ok), strict=True).action.amount == 12


# --- savings interest ---------------------------------------------------------------------


def _year(savings: int) -> Any:
    """Savings put away in month 1, then 12 month opens (months 2-13)."""
    state = _started(savings=savings)
    for _ in range(12):
        state = _continue(state)
    return state


def test_worked_example_2_ten_thousand_grows_to_10289() -> None:
    state = _year(10000)
    assert section(state, GameCore).current_month == 13
    assert _book(state).savings.amount == 10289
    assert cause_link_errors(state) == []


def test_fr22_three_thousand_earns_84_in_a_year() -> None:
    assert _book(_year(3000)).savings.amount == 3084


def test_interest_is_rule_2_half_up() -> None:
    rate = Decimal("0.0287")
    assert monthly_interest(10000, rate) == 24  # 23.9167
    assert monthly_interest(5048, rate) == 12  # 12.07
    assert monthly_interest(100, rate) == 0  # 0.239
    assert monthly_interest(0, rate) == 0
    # Exactly 0.5 rounds up (rule 2): rates that land on it.
    assert monthly_interest(1, Decimal("6")) == 1  # 0.5
    assert monthly_interest(3, Decimal("2")) == 1  # 0.5


def test_the_step_runs_on_the_balance_when_the_month_opens_and_records_it() -> None:
    state = _continue(_started(savings=5048))
    book = _book(state)
    assert book.savings.amount == 5060
    assert book.totals["interest"] == {"earned": 12}
    assert book.entries == [
        ledger.LedgerEntry(
            flow_class="interest",
            part="earned",
            amount=12,
            source=None,
            target="savings",
            cause=system_cause("savings_interest"),
            # Story 9.1: the entry keeps the shares, here all the test's pengegave's.
            shares={system_cause("pengegave"): 12},
        )
    ]
    assert section(state, MoneySection).interest == InterestRecord(
        month=2, basis=5048, amount=12, rate=Decimal("0.0287")
    )


def test_small_savings_earn_0_kr_with_no_ledger_call() -> None:
    state = _continue(_started(savings=100))
    book = _book(state)
    assert book.savings.amount == 100
    assert book.entries == [] and "interest" not in book.totals
    assert section(state, MoneySection).interest == InterestRecord(
        month=2, basis=100, amount=0, rate=Decimal("0.0287")
    )


def test_no_savings_still_records_the_month() -> None:
    state = _continue(_started(current=500))
    assert section(state, MoneySection).interest == InterestRecord(
        month=2, basis=0, amount=0, rate=Decimal("0.0287")
    )


def test_interest_is_split_over_the_savings_causes() -> None:
    """24 kr over 6 000 (a choice) and 4 000 (the pengegave): 14.4 and 9.6, so 14 and 10
    by largest remainder; the choice's share adds to its money total (AD-9)."""
    state = _started()
    state, seq = record_choice(
        state, month=1, event_id="E-000", event_version=1, option=0, stress=0, social=0
    )
    cause = choice_cause(seq)
    state = ledger.receive(state, 6000, cause=cause, flow_class="in", part="other")
    state = ledger.receive(state, 4000, cause=GIFT, flow_class="in", part="other")
    state = _transfer(state, 10000)
    state = _continue(state)
    book = _book(state)
    assert book.savings.parts == {GIFT: 4010, cause: 6014}
    assert book.choice_money == {cause: 6000 + 14}
    assert cause_link_errors(state) == []


# --- the view -------------------------------------------------------------------------------


def test_the_bank_shows_the_accounts_the_month_and_the_transfer() -> None:
    state = _transfer(_started(current=1000), 400)
    bank = _view(state).bank
    assert [(a.key, a.title, a.amount, a.amount_text) for a in bank.accounts] == [
        ("current", "Brukskonto", 600, f"600{NBSP}kr"),
        ("savings", "Sparekonto", 400, f"400{NBSP}kr"),
    ]
    assert bank.accounts[1].sub == f"2,87{NBSP}% rente i året"
    # Newest first: the transfer, then the money that came in.
    assert [(e.key, e.text, e.amount_text) for e in bank.entries] == [
        ("move", "Post to_savings", f"400{NBSP}kr"),
        ("in", "Post in_other", f"+1{NBSP}000{NBSP}kr"),
    ]
    to_savings, to_current, _to_bsu = bank.directions
    assert (to_savings.id, to_savings.kind) == ("to_savings", "transfer")
    assert (to_savings.source, to_savings.target) == ("current", "savings")
    assert (to_savings.min, to_savings.max, to_savings.step) == (1, 600, 1)
    assert to_savings.range_hint == f"Fra 1{NBSP}kr til 600{NBSP}kr"
    assert to_current.range_error == f"Velg et beløp fra 1{NBSP}kr til 400{NBSP}kr."
    assert to_savings.locked_reason is None and to_current.locked_reason is None
    assert to_savings.cap_left is None and to_current.cap_left is None


def test_the_bank_shows_money_out_signed_with_its_own_key() -> None:
    state = ledger.pay(_started(current=1000), 250, cause=GIFT, flow_class="out", part="purchases")
    newest = _view(state).bank.entries[0]
    assert (newest.key, newest.text, newest.amount, newest.amount_text) == (
        "out",
        "Post out_purchases",
        -250,
        f"\u2212250{NBSP}kr",
    )


def test_a_card_payment_is_listed_as_paid_on_the_card() -> None:
    """Story 7.1: the card bill and an extra payment go from the current account to the
    card, and the bank lists them as `to_card` with that entry text."""
    state = _started(current=1000)
    book = _book(state)
    owed = ledger.Balance(amount=500, parts={"system:card_interest": 500})
    state = with_section(state, book.model_copy(update={"card": owed}))
    state = ledger.pay(
        state,
        200,
        cause=ledger.system_cause("card_payment"),
        flow_class="internal",
        part="transfer",
        row="card",
    )
    newest = _view(state).bank.entries[0]
    assert (newest.key, newest.kind, newest.text, newest.amount) == (
        "move",
        "to_card",
        "Post to_card",
        200,
    )


def test_family_money_is_listed_as_lent_and_paid_back() -> None:
    """Story 7.4: a family loan's payout goes from the loan to the current account and an
    instalment back; the bank lists them as `from_family` and `to_family`."""
    cause = ledger.system_cause("family")
    state = ledger.lend(_started(current=0), 500, debt="family_loan", cause=cause)
    newest = _view(state).bank.entries[0]
    assert (newest.key, newest.kind, newest.text, newest.amount) == (
        "move",
        "from_family",
        "Post from_family",
        500,
    )
    state = ledger.pay(
        state, 200, cause=cause, flow_class="internal", part="transfer", row="family_loan"
    )
    newest = _view(state).bank.entries[0]
    assert (newest.key, newest.kind, newest.text, newest.amount) == (
        "move",
        "to_family",
        "Post to_family",
        200,
    )


def test_consumer_loan_money_is_listed_as_paid_out_and_paid_back() -> None:
    """Story 7.3: a consumer loan's payout goes from the loan to the current account and an
    instalment back; the bank lists them as `from_loan` and `to_loan`."""
    cause = ledger.system_cause("consumer_loan")
    state = ledger.lend(_started(current=0), 5000, debt="consumer_loan", cause=cause)
    newest = _view(state).bank.entries[0]
    assert (newest.key, newest.kind, newest.text, newest.amount) == (
        "move",
        "from_loan",
        "Post from_loan",
        5000,
    )
    state = ledger.pay(
        state,
        451,
        cause=cause,
        flow_class="internal",
        part="transfer",
        row="consumer_loan_instalment",
    )
    newest = _view(state).bank.entries[0]
    assert (newest.key, newest.kind, newest.text, newest.amount) == (
        "move",
        "to_loan",
        "Post to_loan",
        451,
    )


def test_a_payment_plan_is_listed_as_moved_from_the_card_and_paid_back() -> None:
    """Story 7.8: the card balance moved into a payment plan is a move off the card (not a
    purchase on it), and an instalment goes from the current account to the plan; the bank
    lists them as `card_to_plan` and `to_plan`."""
    cause = ledger.system_cause("payment_plan")
    state = _started(current=1000)
    book = _book(state)
    owed = ledger.Balance(amount=4000, parts={"system:card_interest": 4000})
    state = with_section(state, book.model_copy(update={"card": owed}))
    state = ledger.move_debt(state, 4000, source="card", target="payment_plan", cause=cause)
    newest = _view(state).bank.entries[0]
    assert (newest.key, newest.kind, newest.text, newest.amount) == (
        "move",
        "card_to_plan",
        "Post card_to_plan",
        4000,
    )
    state = ledger.pay(
        state,
        376,
        cause=cause,
        flow_class="internal",
        part="transfer",
        row="payment_plan_instalment",
    )
    newest = _view(state).bank.entries[0]
    assert (newest.key, newest.kind, newest.text, newest.amount) == (
        "move",
        "to_plan",
        "Post to_plan",
        376,
    )


def test_every_ledger_part_has_an_entry_text() -> None:
    """A part without its `entry.<class>_<part>` text would break the bank for every
    player; a transfer gets its text from its direction instead."""
    for flow_class, parts in ledger.FLOW_PARTS.items():
        for part in parts:
            if (flow_class, part) != ("internal", "transfer"):
                assert f"{flow_class}_{part}" in MONEY_ENTRY_KINDS


def _without_text(key: str) -> ContentSet:
    """The test content with library v1 missing the money text `key`, as a pinned older
    library would be."""
    base = library()
    texts = {id_: item for id_, item in base.texts.items() if item.key != key}
    return ContentSet(
        configs={"v1": config()}, libraries={"v1": base.model_copy(update={"texts": texts})}
    )


@pytest.mark.parametrize(
    ("missing", "make", "key", "text"),
    [
        ("entry.in_other", lambda: _started(current=1000), "in", "Penger inn"),
        (
            "entry.out_purchases",
            lambda: ledger.pay(
                _started(current=1000), 250, cause=GIFT, flow_class="out", part="purchases"
            ),
            "out",
            "Penger ut",
        ),
        ("entry.interest_earned", lambda: _continue(_started(savings=5048)), "rate", "Rente"),
        ("entry.to_savings", lambda: _transfer(_started(current=1000), 400), "move", "Flyttet"),
    ],
)
def test_an_entry_whose_text_the_library_lacks_shows_its_keys_generic_text(
    missing: str, make: Any, key: str, text: str
) -> None:
    """GET never fails on a pinned library that lacks an `entry.<kind>` text."""
    newest = _view(make(), _without_text(missing)).bank.entries[0]
    assert (newest.key, newest.text) == (key, text)


def test_the_setup_steps_lock_every_direction_with_their_reason() -> None:
    """Before the gift is done the engine refuses a transfer and a BSU deposit
    (`wrong_step`), so the view offers none: every direction is locked, also the one with
    money in it."""
    bank = _view(_started(current=1000, gift_done=False)).bank
    reasons = [d.locked_reason for d in bank.directions]
    assert reasons == ["Du kan flytte penger når oppstarten er ferdig."] * 3
    assert bank.directions[0].max == 1000


def test_an_empty_source_locks_its_direction() -> None:
    bank = _view(_started(current=500)).bank
    assert bank.directions[1].max == 0
    assert bank.directions[1].locked_reason == "Du har ingen penger å flytte herfra."


def test_a_finished_life_locks_both_directions() -> None:
    state = _started(current=500, savings=500)
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"status": "completed"}))
    reasons = {d.locked_reason for d in _view(state).bank.directions}
    assert reasons == {"Spillet er avsluttet, så du kan ikke flytte penger."}


def test_there_is_no_bank_with_no_playthrough() -> None:
    shown = view(None, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    assert shown.bank is None


def test_the_interest_chip_opens_the_sheet_with_the_ledgers_figure() -> None:
    state = _continue(_started(savings=5048))
    (chip,) = _view(state).hub.chips
    assert (chip.kind, chip.amount, chip.text) == ("interest", 12, f"+12{NBSP}kr rente")
    # 5 048 × 2,87 % ÷ 12 = 12,07…, rounded to 12 kr: the last line says «≈».
    assert chip.sheet.lines == [
        f"5{NBSP}048{NBSP}kr",
        f"× 2,87{NBSP}%",
        "÷ 12 måneder",
        f"≈ 12{NBSP}kr denne måneden",
    ]
    assert chip.sheet.lines[-1] == f"≈ {_book(state).totals['interest']['earned']}{NBSP}kr" + (
        " denne måneden"
    )
    assert chip.sheet.bsu == f"BSU gir 5,61{NBSP}% rente."
    assert (chip.sheet.title, chip.sheet.pointer) == ("Rente", "Spar mer.")
    # Story 6.3 review: a month with only interest still says it paid no wage.
    assert _view(state).hub.summary is not None


def test_an_exact_interest_reads_equals() -> None:
    """120 000 × 2,87 % ÷ 12 is exactly 287 kr: no rounding, so «=»."""
    state = _continue(_started(savings=120_000))
    (chip,) = _view(state).hub.chips
    assert chip.sheet.lines[-1] == f"= 287{NBSP}kr denne måneden"
    assert _book(state).totals["interest"] == {"earned": 287}


def test_the_sheet_uses_the_rate_the_step_used() -> None:
    """A config rate changed after the month opened can't make the lines disagree: the
    sheet shows the record's rate, and the lines add up to the record's amount."""
    state = _continue(_started(savings=10_000))
    record = section(state, MoneySection).interest
    assert record is not None and record.rate == Decimal("0.0287")
    other = record.model_copy(update={"rate": Decimal("0.06"), "amount": 50})
    (chip,) = _view(with_section(state, MoneySection(interest=other))).hub.chips
    assert chip.sheet.lines == [
        f"10{NBSP}000{NBSP}kr",
        f"× 6{NBSP}%",
        "÷ 12 måneder",
        f"= 50{NBSP}kr denne måneden",
    ]


def test_a_record_from_before_the_rate_was_kept_uses_the_configs() -> None:
    state = _continue(_started(savings=10_000))
    record = section(state, MoneySection).interest
    assert record is not None
    older = record.model_copy(update={"rate": None})
    (chip,) = _view(with_section(state, MoneySection(interest=older))).hub.chips
    assert chip.sheet.lines[1:] == [f"× 2,87{NBSP}%", "÷ 12 måneder", f"≈ 24{NBSP}kr denne måneden"]


def test_a_small_interest_shows_as_it_is() -> None:
    (chip,) = _view(_continue(_started(savings=100))).hub.chips
    assert chip.text == f"+0{NBSP}kr rente"


def test_no_savings_no_chip_and_no_chip_in_month_1() -> None:
    assert _view(_continue(_started(current=500))).hub.chips == []
    assert _view(_started(savings=500)).hub.chips == []


def test_the_chip_is_only_for_the_month_the_step_ran() -> None:
    state = _continue(_started(savings=5048))
    record = section(state, MoneySection).interest
    assert record is not None
    stale = with_section(state, MoneySection(interest=record.model_copy(update={"month": 1})))
    assert _view(stale).hub.chips == []
