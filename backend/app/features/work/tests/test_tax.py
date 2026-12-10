"""Tax on wages (Story 6.5, rule 3, FR-21): the year's tax, the monthly tax step, the facts
`tax_this_year` and `wage_after_tax`, the month summary's tax row and the year end's tax
line, row by row of the spec's I/O matrix up to «Year end», on a test kernel.

The test kernel is `work` and a stub slice with the setup, the life goal and next month's
spending level as facts (AD-16). Game year 1 is months 1-12 (age 15), year 2 months 13-24
(16), year 3 months 25-36 (17), year 4 months 37-48 (18) and year 5 months 49-60 (19).
"""

import uuid
from decimal import Decimal
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from app.features.work import contrib
from app.features.work.engine.facts import tax_this_year, wage_after_tax
from app.features.work.engine.section import Job, TaxRecord, WageRecord, WorkSection
from app.features.work.engine.tax import (
    TAX_CAUSE,
    apply_tax,
    trygdeavgift_rate,
    year_tax,
    year_wages,
)
from app.shared.engine import ledger
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.context import KernelContext, ViewContext
from app.shared.engine.draws import Draws
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerEntry, LedgerSection, system_cause
from app.shared.engine.pipeline import apply
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import HUB_SUMMARY, YEAR_END_MONEY
from app.shared.tests.engine_fixtures import config, content_set, figures, library

SEED = 11
CONFIG = config()
NBSP = " "
GIFT = system_cause("pengegave")


class Stub(BaseModel):
    """The stub slice's section: the facts other slices provide."""

    model_config = ConfigDict(frozen=True)
    gift_done: bool = True


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("work")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("gift_done", 90, lambda state: section(state, Stub).gift_done)
    builder.add_fact("life_goal", 91, lambda state: "save_big")
    builder.add_fact("next_spending_level", 92, lambda state: "normal")
    return builder.build()


KERNEL = _kernel()


def _started() -> Any:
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
    return with_section(state, Stub())


def _at(state: Any, month: int) -> Any:
    """The state moved to `month` by hand, with no month run between."""
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    return with_section(state, book.model_copy(update={"month": month}))


def _work(state: Any) -> WorkSection:
    return section(state, WorkSection)


def _with_work(state: Any, **update: Any) -> Any:
    return with_section(state, _work(state).model_copy(update=update))


def _job(weekly: str, start: int) -> Job:
    return Job(
        option="part_time_job", weekly_hours=Decimal(weekly), start_month=start, choice_seq=0
    )


def _wages(*wages: tuple[int, int]) -> tuple[WageRecord, ...]:
    return tuple(WageRecord(month=m, amount=a, paid_twelfths=Decimal(520)) for m, a in wages)


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return apply(state, action, content_set(), SEED, KERNEL)


def _continue_to(state: Any, month: int) -> Any:
    while section(state, GameCore).current_month < month:
        state = _continue(state)
    return state


def _taxes(state: Any) -> list[LedgerEntry]:
    return [e for e in section(state, LedgerSection).entries if e.cause == TAX_CAUSE]


def _ctx() -> KernelContext:
    return KernelContext(content=library(), config=CONFIG, facts={}, draws=Draws(SEED))


def _rows(state: Any, slot: str) -> list[Any]:
    vctx = ViewContext(
        state=state,
        content=library(),
        config=CONFIG,
        facts=merged_facts(state, KERNEL),
        nickname="Ola",
        start_content=None,
        start_config=None,
        pending="none",
    )
    return KERNEL.build_rows(vctx)[slot]


# --- rule 3 -------------------------------------------------------------------------------


def test_worked_example_5_110000_at_18_pays_2588_all_trygdeavgift() -> None:
    """min(7.6 % × 110 000 = 8 360, 25 % × 10 350 = 2 587.50) = 2 588; income tax 0."""
    assert year_tax(110_000, 37, CONFIG) == 2588


def test_worked_example_1_16728_at_16_pays_nothing() -> None:
    assert year_tax(16_728, 13, CONFIG) == 0
    assert year_tax(99_650, 37, CONFIG) == 0  # at the lower limit, still none


def test_worked_example_20b_with_and_without_the_shift() -> None:
    assert year_tax(124_829, 37, CONFIG) == 6295
    assert year_tax(125_735, 37, CONFIG) == 6521


def test_the_5_1_percent_years() -> None:
    """135 915 at 16: min(5.1 % × I = 6 931.665, 25 % × 36 265) = 6 932; income tax 0."""
    assert trygdeavgift_rate(1, CONFIG) == Decimal("0.051")  # 15
    assert trygdeavgift_rate(24, CONFIG) == Decimal("0.051")  # 16
    assert trygdeavgift_rate(25, CONFIG) == Decimal("0.076")  # 17
    assert year_tax(135_915, 13, CONFIG) == 6932


def test_income_tax_and_trinnskatt_are_added_and_rounded_once() -> None:
    """300 000 at 19: 22 800 + 22 % × (300 000 − 95 700 − 114 540) + 1.7 % × 73 900 =
    43 803.5, rounded once to 43 804 (the parts unrounded would be 22 800 + 19 747.2 +
    1 256.3)."""
    assert year_tax(300_000, 49, CONFIG) == 43_804


def test_the_tax_figures_are_checked() -> None:
    with pytest.raises(ValidationError, match="trygdeavgift_rates must start at age 15"):
        figures(trygdeavgift_rates=[{"from_age": 16, "rate": "0.051"}])
    with pytest.raises(ValidationError, match="distinct ages in order"):
        figures(
            trygdeavgift_rates=[
                {"from_age": 15, "rate": "0.051"},
                {"from_age": 15, "rate": "0.076"},
            ]
        )
    with pytest.raises(ValidationError, match="an age rate must be a share"):
        figures(trygdeavgift_rates=[{"from_age": 15, "rate": "1"}])
    with pytest.raises(ValidationError, match="income_tax_rate must be a share"):
        figures(income_tax_rate="1.0")
    with pytest.raises(ValidationError, match="personfradrag can't be negative"):
        figures(personfradrag=-1)


# --- the tax step ---------------------------------------------------------------------------


def test_uj_4_w6_the_first_tax_comes_in_month_47() -> None:
    """Year 4's wages to month 46 are 92 970 kr, below the lower limit, so months 37-46 pay
    no tax; month 47 pays 16 903 kr (20 h a week at 18), 109 873 kr in the year: tax
    min(7.6 % × 109 873, 25 % × 10 223) = 2 556 kr, and the wage after tax is 14 347 kr."""
    assert all(year_tax(income, 37, CONFIG) == 0 for income in range(0, 92_971, 9297))
    paid = ((37, 9297), (38, 9297), (39, 9297), (40, 9297), (41, 9297))
    paid += ((42, 9297), (43, 9297), (44, 9297), (45, 9297), (46, 9297))
    state = _with_work(_at(_started(), 46), wages=_wages(*paid), jobs=(_job("20", 47),))
    assert year_wages(state, 46) == 92_970
    after = _continue(state)
    (wage,) = _work(after).wages[-1:]
    assert (wage.month, wage.amount) == (47, 16_903)
    assert _work(after).taxes == (TaxRecord(month=47, amount=2556),)
    (entry,) = _taxes(after)
    assert (entry.flow_class, entry.part, entry.amount, entry.source) == (
        "tax",
        "tax",
        2556,
        "current",
    )
    facts = merged_facts(after, KERNEL)
    assert (facts["wage_after_tax"], facts["tax_this_year"]) == (14_347, 2556)
    assert wage_after_tax(after) == 14_347
    assert section(after, LedgerSection).current.amount == 16_903 - 2556
    assert section(after, LedgerSection).totals["tax"] == {"tax": 2556}
    assert cause_link_errors(after) == []


def test_each_month_charges_the_increase_and_a_year_sums_to_its_tax() -> None:
    """37.5 h from month 37 (31 694 kr a month at 18): the year's wages pass the lower
    limit in month 40 (126 776 kr), so months 37-39 pay none; from then each month's record
    is the rise in the year's tax, never negative, and the year's records sum to the year's
    tax."""
    state = _with_work(_at(_started(), 36), jobs=(_job("37.5", 37),))
    state = _continue_to(state, 48)
    records = _work(state).taxes
    assert [r.month for r in records] == list(range(40, 49))
    assert records[0].amount == year_tax(4 * 31_694, 40, CONFIG)
    for record in records[1:]:
        n = record.month - 36
        rise = year_tax(n * 31_694, record.month, CONFIG) - year_tax(
            (n - 1) * 31_694, record.month, CONFIG
        )
        assert record.amount == rise > 0
    assert sum(r.amount for r in records) == year_tax(12 * 31_694, 48, CONFIG)
    assert tax_this_year(state) == year_tax(12 * 31_694, 48, CONFIG)
    assert [e.amount for e in _taxes(state)] == [records[-1].amount]


def test_a_month_whose_tax_didnt_rise_charges_nothing() -> None:
    state = _with_work(
        _at(_started(), 40),
        wages=_wages((37, 120_000)),
        taxes=(TaxRecord(month=37, amount=year_tax(120_000, 37, CONFIG)),),
    )
    after = apply_tax(state, _ctx(), 40)
    assert after == state
    assert _taxes(after) == []


def test_january_starts_the_years_income_again() -> None:
    """Year 4 paid 120 000 kr and its tax; month 49 pays 10 000 kr: the new year's income
    is 10 000 kr, so no tax, and `tax_this_year` starts again from 0."""
    taxed = year_tax(120_000, 48, CONFIG)
    state = _with_work(
        _at(_started(), 48),
        wages=_wages((48, 120_000)),
        taxes=(TaxRecord(month=48, amount=taxed),),
    )
    assert tax_this_year(state) == taxed
    state = _with_work(state, wages=(*_work(state).wages, *_wages((49, 10_000))))
    after = apply_tax(_at(state, 49), _ctx(), 49)
    assert _work(after).taxes == (TaxRecord(month=48, amount=taxed),)
    assert tax_this_year(after) == 0
    assert year_wages(after, 49) == 10_000


def test_with_no_cash_savings_cover_then_the_current_account_goes_below_0() -> None:
    """300 000 kr at 19 with 1 000 kr current and 500 kr savings: 43 804 kr is charged like
    an `always` row, savings first, then the current account below 0 (AD-9)."""
    state = _at(_started(), 49)
    state = ledger.receive(state, 1500, cause=GIFT, flow_class="in", part="other")
    state = ledger.transfer(
        state,
        500,
        source="current",
        target="savings",
        cause=system_cause("transfer"),
        flow_class="internal",
        part="transfer",
        carry_parts=True,
    )
    state = _with_work(state, wages=_wages((49, 300_000)))
    after = apply_tax(state, _ctx(), 49)
    book = section(after, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (1500 - 43_804, 0)
    assert book.entries[-2].cause == system_cause("savings_cover")
    assert _work(after).taxes == (TaxRecord(month=49, amount=43_804),)


def test_no_wage_means_no_tax_and_the_facts_are_0() -> None:
    state = _continue_to(_with_work(_at(_started(), 36), jobs=()), 38)
    assert _work(state).taxes == ()
    facts = merged_facts(state, KERNEL)
    assert (facts["wage_after_tax"], facts["tax_this_year"]) == (0, 0)


def test_old_documents_load_with_no_tax_records() -> None:
    work = WorkSection.model_validate({"jobs": [], "wages": []})
    assert work.taxes == ()


# --- the rows -------------------------------------------------------------------------------


def test_the_month_summary_shows_the_months_tax() -> None:
    state = _with_work(_at(_started(), 46), wages=_wages((37, 92_970)), jobs=(_job("20", 47),))
    after = _continue(state)
    (row,) = _rows(after, HUB_SUMMARY)
    assert (row.id, row.title, row.amount, row.amount_text, row.meta, row.key) == (
        "work.tax",
        "Skatt",
        -2556,
        f"−2{NBSP}556{NBSP}kr",
        "Årets økning.",
        "out",
    )


def test_a_month_with_no_tax_has_no_summary_row() -> None:
    assert _rows(_at(_started(), 46), HUB_SUMMARY) == []


def test_the_year_end_line_names_the_years_tax_and_wages() -> None:
    taxed = year_tax(110_000, 48, CONFIG)
    state = _with_work(
        _at(_started(), 48),
        wages=_wages((40, 60_000), (48, 50_000), (36, 99_000)),
        taxes=(TaxRecord(month=48, amount=taxed),),
    )
    (row,) = _rows(state, YEAR_END_MONEY)
    assert row.id == "work.tax"
    assert row.text == f"Skatt 2{NBSP}588{NBSP}kr av 110{NBSP}000{NBSP}kr."


def test_the_year_end_line_with_wages_at_or_under_the_limit() -> None:
    state = _with_work(_at(_started(), 12), wages=_wages((7, 16_728)))
    (row,) = _rows(state, YEAR_END_MONEY)
    assert row.text == f"Ingen skatt: 16{NBSP}728{NBSP}kr under 99{NBSP}650{NBSP}kr."
    at_limit = _with_work(_at(_started(), 12), wages=_wages((7, 99_650)))
    (row,) = _rows(at_limit, YEAR_END_MONEY)
    assert row.text.startswith(f"Ingen skatt: 99{NBSP}650{NBSP}kr")


def test_the_year_end_line_with_no_wages() -> None:
    (row,) = _rows(_at(_started(), 12), YEAR_END_MONEY)
    assert row.text == "Ingen skatt: ingen lønn."
