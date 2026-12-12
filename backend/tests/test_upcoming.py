"""Next month's known costs through the whole kernel (FR-57, FR-49, FR-23, FR-24, AD-9,
AD-13, AD-21; Story 9.4), row by row of the spec's I/O matrix.

The kernel's extension point `add_upcoming_costs` runs `work`'s tax, `money`'s bills and
everyday costs and `belongings`' moped, in order, and `explain` builds the bank's «Hva kommer
neste måned» from the list. The central check is the seeded runs: in every month M < 60 of
every catalogue run on test-v1, the charges listed in M equal, as a multiset of (flow class,
part, cause, amount), M + 1's charged `out/costs` and `tax/tax` entries. The unexpected
expense (`out/unexpected`) is left out of the comparison on purpose (FR-24: it is meant to
surprise), and so are the rows marked `balance` (a debt's current balance, FR-57's card).
`credit`'s instalments (the family loan's and the consumer loan's, #422 and Story 7.3) book
`internal/transfer`, which savings cover and the card bill book too, so the pair stays out
of `COMPARED`; `credit`'s own tests (`test_family.py`, `test_loan.py`) compare each listed
instalment with the one M + 1 books, and `test_credit_engine.py` the card's balance row.
The seeded runs hold family loans since Story 7.7 (the careful crisis policy asks family), so
they also check each listed family instalment against the `debt` step's record for M + 1:
the same amount, paid in full under `system:family` or postponed (when the accounts don't
cover it, as `upcoming_family` says), and no record with nothing listed.

The month-18 bills and the moped run on the real v1 content (its figures); the costs an
option starts and stops, the job's note and month 60 run on the engine fixtures, whose
event E-001 starts a 139 kr monthly cost.
"""

import uuid
from collections import Counter
from dataclasses import dataclass, field
from functools import cache
from typing import Any

import pytest
from pydantic import BaseModel, TypeAdapter

from app.features.belongings.engine.moped import BuyMopedAction, monthly_insurance
from app.features.belongings.engine.section import BelongingsSection
from app.features.credit.engine.family import FAMILY_CAUSE
from app.features.credit.engine.section import CreditSection
from app.features.explain.engine.upcoming import build_upcoming
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.costs import StopCostAction
from app.features.life.engine.event import EventChoiceAction
from app.features.life.engine.gift import GiftChoiceAction
from app.features.work.engine.jobs import TakeJobAction
from app.registry import build_kernel
from app.seeded_runs import GOAL_1, NOK_0, Game, RunSpec, catalogue, gift_seed, play
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.content_model import ContentSet
from app.shared.engine.context import ViewContext
from app.shared.engine.draws import DrawStore, moped_insurance_share_key, pengegave_key, store_key
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import KernelBuilder, KernelError
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply, upcoming_costs
from app.shared.engine.state import LAST_MONTH, GameCore, new_state, section, with_section
from app.shared.engine.upcoming import Upcoming, UpcomingCost, UpcomingWage
from app.shared.engine.view import view
from app.shared.tests.engine_fixtures import content_set, with_event

KERNEL = build_kernel()
SEED = 9040
NBSP = " "
MINUS = "−"
# The ledger entries a provider's charge books, compared with the listed charges.
COMPARED = frozenset({("out", "costs"), ("tax", "tax")})
EMPTY = "Ingen kjente kostnader neste måned."
LAST = "Dette er siste måned. Det kommer ingen flere kostnader."
NOTE = "Hverdagsforbruket kommer i tillegg. Det er en del av lønna di."
ENDED = "Livet er avsluttet, så det kommer ingen flere kostnader."


def _kr(amount: int) -> str:
    """«−1 234 kr» as the engine formats money out."""
    digits = f"{abs(amount):,}".replace(",", NBSP)
    return f"{MINUS if amount < 0 else '+'}{digits}{NBSP}kr"


def _listed(costs: tuple[Upcoming, ...]) -> Counter[tuple[str, str, str, int]]:
    return Counter(
        (c.flow_class, c.part, c.cause, c.amount)
        for c in costs
        # The instalments' `internal/transfer` stays out, as in `_charged`; the family
        # loan's is checked against the debt step's record by `_family_mismatch`.
        if isinstance(c, UpcomingCost) and not c.balance and (c.flow_class, c.part) in COMPARED
    )


def _wage(costs: tuple[Upcoming, ...]) -> int:
    """The `UpcomingWage` in a list, 0 with none."""
    return sum(c.amount for c in costs if isinstance(c, UpcomingWage))


def _charged(state: BaseModel) -> Counter[tuple[str, str, str, int]]:
    return Counter(
        (e.flow_class, e.part, e.cause, e.amount)
        for e in section(state, LedgerSection).entries
        if (e.flow_class, e.part) in COMPARED
    )


def _family_mismatch(costs: tuple[Upcoming, ...], state: BaseModel) -> str | None:
    """The listed family instalment against what the `debt` step did with it when M + 1
    opened (Story 7.7, review of PR #453): None when they agree, else what differs."""
    listed = [
        c.amount
        for c in costs
        if isinstance(c, UpcomingCost) and not c.balance and c.cause == FAMILY_CAUSE
    ]
    month = _month(state)
    records = [r for r in section(state, CreditSection).family_instalments if r.month == month]
    booked = sum(
        e.amount
        for e in section(state, LedgerSection).entries
        if e.cause == FAMILY_CAUSE and (e.flow_class, e.part) == ("internal", "transfer")
    )
    if not listed:
        return None if not records and booked == 0 else f"unlisted {records}, booked {booked}"
    if len(listed) != 1 or len(records) != 1 or records[0].amount != listed[0]:
        return f"listed {listed}, recorded {records}"
    expected = listed[0] if records[0].paid else 0
    return None if booked == expected else f"listed {listed}, booked {booked}"


def _month(state: Any) -> int:
    return section(state, GameCore).current_month


# --- the kernel's extension point -------------------------------------------------------------


def test_the_providers_run_in_their_order_with_their_owners() -> None:
    assert [(u.order, u.owner, u.provide.__name__) for u in KERNEL.upcoming_providers] == [
        (10, "work", "upcoming_tax"),
        (20, "money", "upcoming_bills"),
        (30, "belongings", "upcoming_moped_costs"),
        # Story 8.5: the car's fuel, right after the moped's.
        (31, "belongings", "upcoming_car_fuel"),
        (40, "money", "upcoming_everyday_costs"),
        # #422: credit's, in the debt step's order, the card's balance row last.
        (50, "credit", "upcoming_family"),
        (51, "credit", "upcoming_loan"),
        # Story 7.8: the payment plan's instalment (debt order 40).
        (52, "credit", "upcoming_plan"),
        (59, "credit", "upcoming_card"),
    ]


def test_a_repeated_order_is_refused_at_build() -> None:
    builder = KernelBuilder()
    builder.add_slice("one")
    builder.add_upcoming_costs(10, lambda state, ctx: [])
    builder.add_slice("two")
    builder.add_upcoming_costs(10, lambda state, ctx: [])
    with pytest.raises(KernelError, match="upcoming costs"):
        builder.build()


def test_only_a_slice_registers_a_provider() -> None:
    with pytest.raises(KernelError, match="slice"):
        KernelBuilder().add_upcoming_costs(10, lambda state, ctx: [])


def test_a_charge_is_above_0_and_a_balance_may_be_0() -> None:
    with pytest.raises(ValueError, match="above 0"):
        UpcomingCost(key="k", text="t", amount=0, cause="system:tax", flow_class="tax", part="tax")
    with pytest.raises(ValueError, match="0 kr or more"):
        UpcomingCost(
            key="k",
            text="t",
            amount=-1,
            cause="system:tax",
            flow_class="tax",
            part="tax",
            balance=True,
        )
    owed = UpcomingCost(
        key="k", text="t", amount=0, cause="system:tax", flow_class="tax", part="tax", balance=True
    )
    assert owed.amount == 0


# --- the seeded runs --------------------------------------------------------------------------


@dataclass(frozen=True)
class _Checked(Game):
    """A `Game` that, at every continue from a month before 60, compares the costs listed
    before it with what the month it opens charges."""

    months: list[tuple[str, int]] = field(default_factory=list)
    mismatches: list[str] = field(default_factory=list)
    taxed: list[int] = field(default_factory=list)
    paid: list[int] = field(default_factory=list)
    instalments: list[int] = field(default_factory=list)

    def apply(self, state: BaseModel, action: Any, seed: int) -> BaseModel:
        listed = None
        if action["type"] == "continue":
            listed = upcoming_costs(state, self.content, self.kernel)
        after = super().apply(state, action, seed)
        if listed is None or section(after, GameCore).status != "active":
            return after
        month = _month(after)
        key = str(section(after, GameCore).playthrough_id)
        self.months.append((key, month))
        if _listed(listed) != _charged(after):
            self.mismatches.append(
                f"{key} month {month}: listed {_listed(listed)}, charged {_charged(after)}"
            )
        family = _family_mismatch(listed, after)
        if family is not None:
            self.mismatches.append(f"{key} month {month}: family instalment: {family}")
        if any(c.cause == FAMILY_CAUSE for c in listed if isinstance(c, UpcomingCost)):
            self.instalments.append(month)
        if any(isinstance(c, UpcomingCost) and c.key == "work.tax" for c in listed):
            self.taxed.append(month)
        # The wage after tax `work` lists is the `wage_after_tax` M + 1 gives (review of
        # #421): the job, a summer job and one-off shifts alike.
        given = merged_facts(after, self.kernel)["wage_after_tax"]
        if _wage(listed) != given:
            self.mismatches.append(f"{key} month {month}: wage {_wage(listed)}, given {given}")
        if given:
            self.paid.append(month)
        return after


# A seed on which the NOK 0 run's careful crisis policy gets a family loan on test-v1: the
# catalogue's one seed before each run got its own (#455). Family's answer is drawn from the
# seed, and the NOK 0 run's own seed draws no loan, so this run keeps the family
# instalments checked.
FAMILY_LENDS_SEED = 20_261_283


@cache
def _test_content() -> ContentSet:
    return load_content(CONTENT_ROOT, KERNEL.effect_table)


def test_in_every_seeded_run_the_listed_charges_are_what_the_next_month_charges() -> None:
    """The matrix row «Seeded runs», and AC 2: every catalogue run on test-v1, and the
    NOK 0 run on a seed whose family lends (`FAMILY_LENDS_SEED`)."""
    content = _test_content()
    game = _Checked(content, content.libraries["test-v1"], KERNEL, TypeAdapter(KERNEL.action_type))
    played = 0
    family_lends = RunSpec("NOK 0, family lends", GOAL_1, FAMILY_LENDS_SEED, NOK_0)
    for spec in [*catalogue(cache(lambda name: gift_seed(game, name))), family_lends]:
        if spec.skipped is not None:
            continue
        record = play(game, spec)
        assert record.error is None, f"{spec.key}: {record.error}"
        played += 1
    assert game.mismatches == []
    # Not vacuous: every run checked its months, and the runs met a wage that was taxed.
    assert len(game.months) >= played * (LAST_MONTH - 2)
    assert game.taxed
    assert game.paid
    # The careful crisis policy asks family (Story 7.7): family instalments were listed.
    assert game.instalments


# --- v1: the bills from 18 and the moped ------------------------------------------------------


@cache
def _v1() -> ContentSet:
    content = _test_content()
    return ContentSet(
        configs={"v1": content.configs["v1"]}, libraries={"v1": content.libraries["v1"]}
    )


def _v1_view(state: Any) -> Any:
    return view(state, _v1(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _v1_apply(state: Any, action: Any) -> Any:
    return apply(state, action, _v1(), SEED, KERNEL)


def _v1_next(state: Any) -> Any:
    """Answers the month's event with its first free option, or continues."""
    shown = _v1_view(state)
    if shown.pending == "event":
        free = [o.option for o in shown.event.options if o.amount == 0 and not o.locked]
        return _v1_apply(state, EventChoiceAction(type="event_choice", option=free[0]))
    version = section(state, GameCore).plan_version
    return _v1_apply(state, ContinueAction(type="continue", plan_version=version))


@cache
def _v1_at(month: int) -> Any:
    """A life played on v1 until `month` has opened, the gift of 20 000 kr saved."""
    if month > 13:
        state = _v1_at(13)
    else:
        state = new_state(
            KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
        )
        state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": 20000}))
        state = _v1_apply(
            state, StartAction(type="start", life_goal="save_big", library_version="v1")
        )
        state = _v1_apply(state, AvatarChoiceAction(type="avatar_choice", look="look-1"))
        state = _v1_apply(state, GiftChoiceAction(type="gift_choice", option=0))
    while _month(state) < month:
        state = _v1_next(state)
    return state


def _continued(state: Any, view_of: Any, next_of: Any) -> tuple[Any, Any]:
    """The month's event answered, the costs listed, then continued: (listed, after)."""
    while view_of(state).pending == "event":
        state = next_of(state)
    listed = view_of(state).explain.upcoming
    month = _month(state)
    while _month(state) == month:
        state = next_of(state)
    return listed, state


def _rows(upcoming: Any) -> list[tuple[str, str, str]]:
    return [(row.key, row.text, row.amount_text) for row in upcoming.rows]


def test_from_18_the_mobile_and_the_ticket_are_listed_and_charged() -> None:
    """The matrix row «From 18»: month 36 lists month 37's bills with v1's figures."""
    figures = _v1().configs["v1"].figures
    mobile, ticket = figures.cost_mobile.value, figures.cost_transport_ticket.value
    state = _v1_at(36)
    before = upcoming_costs(state, _v1(), KERNEL)
    upcoming, after = _continued(state, _v1_view, _v1_next)
    rows = _rows(upcoming)
    assert ("money.cost_mobile", "Mobilabonnement", _kr(-mobile)) in rows
    assert ("money.cost_transport", "Månedskort", _kr(-ticket)) in rows
    assert upcoming.total == sum(row.amount for row in upcoming.rows)
    assert upcoming.total_text == _kr(upcoming.total)
    assert upcoming.total_label == "Sum neste måned"
    assert upcoming.empty is None
    assert _listed(before) == _charged(after)


def _v1_moped(share: int = 9_999) -> Any:
    """Month 16 (April) with the licence and 20 000 kr, the share drawn no (below 5 000 is
    yes), a used moped bought."""
    state = _v1_at(16)
    book = section(state, LedgerSection)
    parts = {"system:pengegave": 20_000}
    state = with_section(
        state, book.model_copy(update={"current": Balance(amount=20_000, parts=parts)})
    )
    owned = section(state, BelongingsSection)
    state = with_section(state, owned.model_copy(update={"moped_licence_month": 13}))
    store = section(state, DrawStore)
    where = store_key(16, moped_insurance_share_key())
    state = with_section(state, DrawStore(values={**store.values, where: share}))
    return _v1_apply(state, BuyMopedAction(type="buy_moped", model="used"))


def test_a_moped_lists_its_insurance_and_fuel_and_no_ticket_from_18() -> None:
    """The matrix row «Moped owned»: bought in April, listed from May with fuel in the fuel
    months, never the ticket, and each month charges what was listed."""
    figures = _v1().configs["v1"].figures
    fuel_months = figures.moped_fuel_months.value
    state = _v1_moped()
    seen: dict[int, list[str]] = {}
    while _month(state) < 40:
        while _v1_view(state).pending == "event":
            state = _v1_next(state)
        listed = upcoming_costs(state, _v1(), KERNEL)
        rows = _v1_view(state).explain.upcoming.rows
        month = _month(state)
        while _month(state) == month:
            state = _v1_next(state)
        assert _listed(listed) == _charged(state), month
        seen[month + 1] = [row.key for row in rows]
    for month, keys in seen.items():
        assert "belongings.moped_insurance" in keys
        assert ("belongings.moped_fuel" in keys) == ((month - 1) % 12 + 1 in fuel_months)
        assert "money.cost_transport" not in keys
    assert "money.cost_mobile" in seen[37]
    rows = {row.key: row for row in _v1_view(_v1_moped()).explain.upcoming.rows}
    assert (rows["belongings.moped_insurance"].text, rows["belongings.moped_insurance"].amount) == (
        "Mopedforsikring",
        -250,
    )
    assert (rows["belongings.moped_fuel"].text, rows["belongings.moped_fuel"].amount_text) == (
        "Bensin til mopeden",
        _kr(-figures.cost_moped_fuel.value),
    )


def test_the_insurance_listed_is_less_the_parents_share_when_they_pay_part() -> None:
    """The parents' share drawn yes: the listed insurance is the reduced amount, and the next
    month charges what was listed."""
    config = _v1().configs["v1"]
    state = _v1_moped(share=0)
    assert section(state, BelongingsSection).parents_pay_insurance is True
    reduced = monthly_insurance(config, True)
    assert reduced < monthly_insurance(config, False)
    listed = upcoming_costs(state, _v1(), KERNEL)
    (insurance,) = [cost for cost in listed if cost.key == "belongings.moped_insurance"]
    assert insurance.amount == reduced
    _, after = _continued(state, _v1_view, _v1_next)
    assert _listed(listed) == _charged(after)


# --- explain: the balance rows ----------------------------------------------------------------


def test_a_balance_row_comes_after_the_charges_and_is_out_of_the_total() -> None:
    """FR-57's card (Epic 7): a `balance` row listed before a charge is shown after it, and
    the total counts only the charges."""
    state = _at(5)
    library, config = content_set().libraries["v1"], content_set().configs["v1"]
    card = UpcomingCost(
        key="credit.card",
        text="Kortet",
        amount=1200,
        cause="system:card_bill",
        flow_class="internal",
        part="transfer",
        balance=True,
    )
    charge = UpcomingCost(
        key="money.cost_mobile",
        text="Mobilabonnement",
        amount=299,
        cause="system:mobile",
        flow_class="out",
        part="costs",
    )
    vctx = ViewContext(
        state=state,
        content=library,
        config=config,
        facts={},
        nickname="Ola",
        start_content=None,
        start_config=None,
        pending="none",
        upcoming_costs=(card, charge),
    )
    upcoming = build_upcoming(vctx, library, state)
    assert [(row.key, row.amount, row.amount_text, row.balance) for row in upcoming.rows] == [
        ("money.cost_mobile", -299, _kr(-299), False),
        # A balance shows what is owed now, with no sign (review of #421).
        ("credit.card", -1200, f"1{NBSP}200{NBSP}kr", True),
    ]
    assert (upcoming.total, upcoming.total_text) == (-299, _kr(-299))
    assert upcoming.empty is None
    # No wage next month: no note, even with rows.
    assert upcoming.note is None
    paid_off = card.model_copy(update={"amount": 0})
    (row,) = build_upcoming(_vctx(state, (paid_off,)), library, state).rows
    assert row.amount_text == f"0{NBSP}kr"


def _vctx(state: Any, items: tuple[Upcoming, ...]) -> ViewContext:
    library, config = content_set().libraries["v1"], content_set().configs["v1"]
    return ViewContext(
        state=state,
        content=library,
        config=config,
        facts={},
        nickname="Ola",
        start_content=None,
        start_config=None,
        pending="none",
        upcoming_costs=items,
    )


def test_the_note_follows_next_months_wage_and_needs_a_row() -> None:
    """Review of #421: the note shows when `work` lists next month's wage (a summer job or
    one-off shifts after a quit count, with no job held) and there is a row; never under the
    empty line."""
    state = _at(5)
    library = content_set().libraries["v1"]
    charge = UpcomingCost(
        key="money.cost_mobile",
        text="Mobilabonnement",
        amount=299,
        cause="system:mobile",
        flow_class="out",
        part="costs",
    )
    wage = UpcomingWage(amount=4000)
    assert build_upcoming(_vctx(state, (charge, wage)), library, state).note == NOTE
    assert build_upcoming(_vctx(state, (charge,)), library, state).note is None
    alone = build_upcoming(_vctx(state, (wage,)), library, state)
    assert (alone.rows, alone.note, alone.empty) == ([], None, EMPTY)


# --- the engine fixtures: costs an option starts and stops, the job, month 60 -----------------


def _apply(state: Any, action: Any) -> Any:
    return apply(state, action, content_set(), SEED, KERNEL)


def _view(state: Any) -> Any:
    return view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _next(state: Any) -> Any:
    shown = _view(state)
    if shown.pending == "event":
        free = [o.option for o in shown.event.options if o.amount == 0 and not o.locked]
        return _apply(state, EventChoiceAction(type="event_choice", option=free[0]))
    plan = section(state, GameCore).plan_version
    return _apply(state, ContinueAction(type="continue", plan_version=plan))


@cache
def _at(month: int) -> Any:
    """Past the setup on the fixtures, the gift saved, played to `month`."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = state.model_copy(update={"draws": DrawStore(values={f"1:{pengegave_key()}": 10_000})})
    state = _apply(state, StartAction(type="start", life_goal="save_big", library_version="v1"))
    state = _apply(state, AvatarChoiceAction(type="avatar_choice", look="look-1"))
    state = _apply(state, GiftChoiceAction(type="gift_choice", option=0))
    while _month(state) < month:
        state = _next(state)
    return state


def test_before_18_with_no_cost_the_list_is_empty() -> None:
    """The matrix row «Before 18, no costs»: month 5, no job, no cost."""
    upcoming = _view(_at(5)).explain.upcoming
    assert upcoming.rows == []
    assert (upcoming.total, upcoming.total_text) == (None, None)
    assert upcoming.empty == EMPTY
    assert upcoming.note is None


def test_a_new_cost_is_listed_under_its_event_and_a_stopped_one_is_not() -> None:
    """The matrix rows «New cost» and «Cost stops»."""
    state = _apply(with_event(_at(5), "E-001"), EventChoiceAction(type="event_choice", option=0))
    listed = upcoming_costs(state, content_set(), KERNEL)
    (row,) = _view(state).explain.upcoming.rows
    assert (row.text, row.amount, row.amount_text, row.balance) == (
        "Hendelse E-001",
        -139,
        _kr(-139),
        False,
    )
    assert row.key.startswith("money.cost.choice:")
    state = _apply(state, ContinueAction(type="continue", plan_version=0))
    assert _listed(listed) == _charged(state)
    (cost,) = _view(state).bank.everyday_costs
    state = _apply(state, StopCostAction(type="stop_cost", cost=cost.id))
    assert upcoming_costs(state, content_set(), KERNEL) == ()
    assert _view(state).explain.upcoming.empty == EMPTY


def test_a_job_held_adds_the_note_that_spending_comes_on_top() -> None:
    """The matrix row «Wage»: the note shows when next month pays a wage and there is a
    row; with no row (month 3, no cost) it stays away, as it can't be «i tillegg» to
    nothing (review of #421)."""
    state = _at(3)
    taken = _apply(state, TakeJobAction(type="take_job", option="part_time_job"))
    assert _wage(upcoming_costs(taken, content_set(), KERNEL)) > 0
    upcoming = _view(taken).explain.upcoming
    assert (upcoming.rows, upcoming.note, upcoming.empty) == ([], None, EMPTY)
    state = _apply(with_event(_at(5), "E-001"), EventChoiceAction(type="event_choice", option=0))
    assert _view(state).explain.upcoming.note is None
    taken = _apply(state, TakeJobAction(type="take_job", option="part_time_job"))
    assert _view(taken).explain.upcoming.note == NOTE


def _moved_to(state: Any, month: int) -> Any:
    """The state moved to `month` by hand, with no month run between."""
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(state, book.model_copy(update={"month": month}))


def test_month_60_lists_nothing_and_has_no_note() -> None:
    """The matrix row «Month 60» (FR-49): no provider runs, even with a cost and a job."""
    state = _apply(with_event(_at(5), "E-001"), EventChoiceAction(type="event_choice", option=0))
    state = _apply(state, TakeJobAction(type="take_job", option="part_time_job"))
    assert upcoming_costs(_moved_to(state, LAST_MONTH - 1), content_set(), KERNEL) != ()
    last = _moved_to(state, LAST_MONTH)
    assert upcoming_costs(last, content_set(), KERNEL) == ()
    upcoming = _view(last).explain.upcoming
    assert upcoming.rows == []
    assert (upcoming.empty, upcoming.note, upcoming.total) == (LAST, None, None)


def test_a_life_that_isnt_active_lists_nothing() -> None:
    """Ended early, before month 60, with a cost and a job: no next month comes."""
    state = _apply(with_event(_at(5), "E-001"), EventChoiceAction(type="event_choice", option=0))
    state = _apply(state, TakeJobAction(type="take_job", option="part_time_job"))
    assert _view(state).explain.upcoming.note == NOTE
    core = section(state, GameCore)
    ended = with_section(state, core.model_copy(update={"status": "ended"}))
    assert upcoming_costs(ended, content_set(), KERNEL) == ()
    upcoming = _view(ended).explain.upcoming
    assert upcoming.rows == []
    # Ended early in month 5: its own line, not «Dette er siste måned» (review of #421).
    assert (upcoming.empty, upcoming.note) == (ENDED, None)
    completed = with_section(state, core.model_copy(update={"status": "completed"}))
    assert _view(completed).explain.upcoming.empty == LAST


def test_no_playthrough_has_no_explain_part() -> None:
    assert _view(None).explain is None
