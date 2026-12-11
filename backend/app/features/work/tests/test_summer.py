"""The summer job (Story 6.4, rule 10, FR-20, FR-47, FR-48, FR-55, NFR-7): taking it, July's
income step paying it beside the job under the shared 173 h cap, the fact `has_summer_job`,
the offer and the summer card in the `job` view part, and July's note, row by row of the
spec's I/O matrix, on a test kernel.

The test kernel is `work` and a stub slice with the setup, the life goal and next month's
spending level as facts (AD-16). Month 18 is June at 16 (the first offer month), 19 its
July; 30/31 at 17 and 42/43 at 18. Raised hours (Story 6.6) are prepared jobs.
"""

import uuid
from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict

from app.features.work import contrib
from app.features.work.engine.facts import has_summer_job, wage_after_tax
from app.features.work.engine.jobs import QuitJobAction, TakeJobAction
from app.features.work.engine.section import Job, SummerJob, WorkSection
from app.features.work.engine.summer import room_twelfths, summer_twelfths
from app.features.work.engine.view import preview
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.context import ViewContext
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerEntry, LedgerSection, system_cause
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import HUB_MONTH, HUB_SUMMARY, view
from app.shared.engine.wellbeing import evenings, free_time, school_hours
from app.shared.tests.engine_fixtures import config, content_set, library

SEED = 13
CONFIG = config()
NBSP = " "
WAGE = system_cause("wage")
TAX = system_cause("tax")
SUMMER = "summer_job"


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


def _started(month: int = 18, **stub: Any) -> Any:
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
    return _at(with_section(state, Stub(**stub)), month)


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


def _job(weekly: str, start: int = 10) -> Job:
    """A part-time job running from `start`, with `weekly` hours (raised hours are Story
    6.6's, so the 30 h and 40 h weeks are prepared)."""
    return Job(
        option="part_time_job", weekly_hours=Decimal(weekly), start_month=start, choice_seq=0
    )


def _apply(state: Any, action: BaseModel) -> Any:
    return apply(state, action, content_set(), SEED, KERNEL)


def _take(state: Any) -> Any:
    return _apply(state, TakeJobAction(type="take_job", option=SUMMER))


def _refused(state: Any) -> str:
    with pytest.raises(ActionRefused) as refused:
        _take(state)
    return refused.value.code


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return _apply(state, action)


def _entries(state: Any, cause: str) -> list[LedgerEntry]:
    return [e for e in section(state, LedgerSection).entries if e.cause == cause]


def _view(state: Any) -> Any:
    return view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _summary(state: Any) -> list[Any]:
    return _rows(state, HUB_SUMMARY)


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


def _summer_offer(state: Any) -> Any:
    return next((o for o in _view(state).job.offers if o.option == SUMMER), None)


# --- taking it ------------------------------------------------------------------------------


def test_taking_it_stores_it_for_july_and_records_a_choice() -> None:
    taken = _take(_started(18))
    (summer,) = _work(taken).summer_jobs
    assert (summer.month, summer.hours, summer.paid_twelfths, summer.amount) == (
        19,
        Decimal(120),
        None,
        None,
    )
    (record,) = section(taken, ChoicesSection).records
    assert (record.kind, record.event_id, record.month, record.stress, record.social) == (
        "option",
        SUMMER,
        18,
        0,
        0,
    )
    assert summer.choice_seq == record.seq
    assert _work(taken).jobs == ()
    assert has_summer_job(taken) and merged_facts(taken, KERNEL)["has_summer_job"] is True


def test_worked_example_1_f7_month_19_pays_16728_and_no_tax() -> None:
    """120 h × 139,40 = 16 728 kr at 16, under trygdeavgift's lower limit."""
    july = _continue(_take(_started(18)))
    assert section(july, GameCore).current_month == 19
    (wage,) = _entries(july, WAGE)
    assert wage.amount == 16_728
    (record,) = _work(july).wages
    assert (record.month, record.amount, record.paid_twelfths) == (19, 16_728, Decimal(1440))
    (summer,) = _work(july).summer_jobs
    assert (summer.paid_twelfths, summer.amount) == (Decimal(1440), 16_728)
    assert _entries(july, TAX) == [] and _work(july).taxes == ()
    assert wage_after_tax(july) == 16_728
    assert cause_link_errors(july) == []
    assert _summary(july) == []


def test_beside_a_part_time_job_both_are_paid_and_rounded_on_their_own() -> None:
    """10 h: 520 × 139,40 / 12 = 6 040,67 → 6 041; the summer job 16 728; 163⅓ h in all."""
    state = _with_work(_started(18), jobs=(_job("10"),))
    july = _continue(_take(state))
    (wage,) = _entries(july, WAGE)
    assert wage.amount == 6_041 + 16_728
    record = _work(july).wages[-1]
    assert (record.amount, record.paid_twelfths) == (22_769, Decimal(1960))
    assert record.paid_twelfths / 12 == Decimal(1960) / 12  # 163⅓ h, below 173 h
    assert _work(july).summer_jobs[0].paid_twelfths == Decimal(1440)
    assert _summary(july) == []


def test_july_with_both_jobs_reads_both_jobs_hours_for_free_time() -> None:
    state = _with_work(_started(18), jobs=(_job("10"),))
    july = _continue(_take(state))
    hours = merged_facts(july, KERNEL)["weekly_work_hours"]
    assert hours == Fraction(1960, 52)
    # No school in July: 100 − 2 × (1 960 / 52 − 30) = 84,6…, shown as 85 (rule 12).
    assert free_time(school_hours(19), hours) == 85


def test_a_30_hour_job_cuts_it_to_43_hours_with_a_note() -> None:
    """NFR-7 non-refusal: 30 h × 52 = 1 560 twelfths; 12 × 173 − 1 560 = 516 (43 h)."""
    state = _with_work(_started(18), jobs=(_job("30"),))
    offer = _summer_offer(state)
    assert offer.cut_text == "Kortet ned til 43 t av 173 t."
    assert offer.locked_reason is None
    july = _continue(_take(state))
    (wage,) = _entries(july, WAGE)
    # Job: 1 560 × 139,40 / 12 = 18 122; summer: 516 × 139,40 / 12 = 5 994,20 → 5 994.
    assert wage.amount == 18_122 + 5_994
    (summer,) = _work(july).summer_jobs
    assert (summer.paid_twelfths, summer.amount) == (Decimal(516), 5_994)
    assert _work(july).wages[-1].paid_twelfths == Decimal(2076)
    (row,) = _summary(july)
    assert (row.id, row.title, row.amount, row.amount_text, row.meta) == (
        "work.summer",
        "Kortet ned til 43 t av 173 t.",
        None,
        None,
        None,
    )
    card = _view(july).job.summer
    assert card.status_text == "Kortet ned til 43 t av 173 t."
    assert card.terms == f"43 t i juli · 139,40 kr i timen · 5{NBSP}994{NBSP}kr"


def test_a_cut_to_0_hours_cancels_it_with_a_note() -> None:
    """NFR-7 non-refusal: a 40 h job fills July (2 080 twelfths, paid for 2 076 = 173 h)."""
    state = _with_work(
        _started(18),
        jobs=(_job("40"),),
        summer_jobs=(SummerJob(month=19, hours=Decimal(120), choice_seq=0),),
    )
    july = _continue(state)
    (wage,) = _entries(july, WAGE)
    # 2 076 × 139,40 / 12 = 24 116,20 → 24 116.
    assert wage.amount == 24_116
    (summer,) = _work(july).summer_jobs
    assert (summer.paid_twelfths, summer.amount) == (Decimal(0), 0)
    assert _work(july).wages[-1].paid_twelfths == Decimal(2076)
    assert not has_summer_job(july)
    (row,) = _summary(july)
    assert (row.id, row.title, row.amount) == ("work.summer", "Avlyst: 173 t fullt.", None)
    assert _view(july).job.summer.status_text == "Avlyst: 173 t fullt."


# --- refusals (NFR-7) ----------------------------------------------------------------------


def test_with_a_full_cap_the_offer_is_locked_and_taking_it_refused() -> None:
    state = _with_work(_started(18), jobs=(_job("40"),))
    assert room_twelfths(_work(state), 19, CONFIG) == 0
    offer = _summer_offer(state)
    assert offer.locked_reason == "Fullt: 173 t."
    assert offer.cut_text is None
    assert _refused(state) == "invalid_option"
    assert _work(state).summer_jobs == ()


def test_quitting_in_june_makes_room_and_the_offer_opens() -> None:
    state = _with_work(_started(18), jobs=(_job("40"),))
    quit = _apply(state, QuitJobAction(type="quit_job"))
    offer = _summer_offer(quit)
    assert (offer.locked_reason, offer.cut_text) == (None, None)
    taken = _take(quit)
    assert [s.month for s in _work(taken).summer_jobs] == [19]
    july = _continue(taken)
    assert _entries(july, WAGE)[-1].amount == 16_728


def test_taking_it_twice_is_job_held() -> None:
    taken = _take(_started(18))
    assert _refused(taken) == "job_held"
    assert len(_work(taken).summer_jobs) == 1
    assert _summer_offer(taken) is None


def test_job_held_comes_before_the_full_cap() -> None:
    state = _with_work(
        _started(18),
        jobs=(_job("40"),),
        summer_jobs=(SummerJob(month=19, hours=Decimal(120), choice_seq=0),),
    )
    assert _refused(state) == "job_held"


@pytest.mark.parametrize("month", [17, 19, 29, 31, 43])
def test_it_is_refused_outside_its_offer_months(month: int) -> None:
    state = _started(month)
    assert _refused(state) == "invalid_option"
    assert _summer_offer(state) is None


def test_it_is_refused_during_the_setup() -> None:
    assert _refused(_started(18, gift_done=False)) == "wrong_step"


def test_not_offered_now_comes_before_job_held() -> None:
    """A summer job taken for 19 is held in 19; taking it again there is not offered now."""
    july = _continue(_take(_started(18)))
    assert _refused(july) == "invalid_option"


# --- later years ----------------------------------------------------------------------------


def test_at_18_month_43_pays_23405() -> None:
    """120 h × 195,04 = 23 404,80 → 23 405."""
    july = _continue(_take(_started(42)))
    assert section(july, GameCore).current_month == 43
    assert _entries(july, WAGE)[-1].amount == 23_405


def test_next_year_the_flag_is_down_and_the_offer_comes_again() -> None:
    july = _continue(_take(_started(18)))
    assert not has_summer_job(july)
    assert merged_facts(july, KERNEL)["has_summer_job"] is False
    june = _at(july, 30)
    offer = _summer_offer(june)
    assert offer is not None and offer.starts_text == "Starter i juli"
    taken = _take(june)
    assert [s.month for s in _work(taken).summer_jobs] == [19, 31]
    assert has_summer_job(taken)


# --- the view -------------------------------------------------------------------------------


def test_the_offer_shows_its_terms_july_and_the_july_preview() -> None:
    offer = _summer_offer(_started(18))
    assert (offer.title, offer.workplace, offer.role) == (
        "name summer_job",
        "Sted summer_job",
        "Rolle summer_job",
    )
    assert offer.terms == f"120 t i juli · 139,40 kr i timen · 16{NBSP}728{NBSP}kr"
    assert (offer.starts_text, offer.replaces_text, offer.cut_text, offer.locked_reason) == (
        "Starter i juli",
        None,
        None,
        None,
    )
    # 16 728 − round(0.75 × 16 728) = 4 182 left after normal spending.
    assert offer.preview.left == 4_182
    assert offer.preview.evenings_text == "4 frie kvelder i juli"


def test_in_june_the_quit_and_job_previews_count_the_summer_job_taken() -> None:
    """Review after merge (2026-12-10): July's previews count the summer job taken, cut as
    July's income step cuts it, not July as if it didn't exist."""
    taken = _take(_with_work(_started(18), jobs=(_job("10"),)))
    quit = _view(taken).job.current.quit_preview
    # No job in July: the summer job's 120 h, 16 728 − round(0,75 × 16 728) = 4 182 left.
    assert quit.left == 4_182
    assert quit.evenings == evenings(free_time(school_hours(19), Fraction(1440, 52)), CONFIG)
    offer = next(o for o in _view(_take(_started(18))).job.offers if o.option != SUMMER)
    # The 10 h job and the summer job: 6 041 + 16 728 = 22 769, 22 769 − 17 077 = 5 692.
    assert offer.preview.left == 5_692
    assert offer.preview.evenings == evenings(
        free_time(school_hours(19), Fraction(1960, 52)), CONFIG
    )
    summer = _work(taken).summer_jobs[0]
    # A 30 h week leaves 516 twelfths (43 h): 18 122 + 5 994; a 40 h week leaves none.
    assert preview(Decimal(30), 18, CONFIG, "normal", taken, summer).left == (
        18_122 + 5_994
    ) - round(Decimal("0.75") * (18_122 + 5_994))
    assert preview(Decimal(40), 18, CONFIG, "normal", taken, summer) == preview(
        Decimal(40), 18, CONFIG, "normal", taken
    )


def test_the_offer_sits_beside_the_open_job_offer() -> None:
    offers = _view(_started(18)).job.offers
    assert [o.option for o in offers] == ["part_time_job", SUMMER]
    assert all(o.cut_text is None for o in offers if o.option != SUMMER)


def test_the_offer_is_locked_by_the_turn_lock_when_the_cap_has_room() -> None:
    offer = _summer_offer(_started(18, gift_done=False))
    assert offer.locked_reason == "Du kan ta en jobb når oppstarten er ferdig."


def test_the_summer_card_runs_from_the_take_through_its_july() -> None:
    assert _view(_started(18)).job.summer is None
    taken = _take(_started(18))
    card = _view(taken).job.summer
    assert (card.month, card.title, card.workplace, card.role, card.status_text) == (
        19,
        "name summer_job",
        "Sted summer_job",
        "Rolle summer_job",
        "Starter i juli",
    )
    assert card.terms == f"120 t i juli · 139,40 kr i timen · 16{NBSP}728{NBSP}kr"
    july = _continue(taken)
    assert _view(july).job.summer.status_text == "Betalt i juli."
    assert _view(_at(july, 20)).job.summer is None


def test_before_july_the_card_says_why_its_hours_are_cut() -> None:
    """A prepared 30 h job running in July: the card shows the 43 h it would get and why."""
    taken = _take(_with_work(_started(18), jobs=(_job("30"),)))
    card = _view(taken).job.summer
    assert card.status_text == "Kortet ned til 43 t av 173 t."
    assert card.terms == f"43 t i juli · 139,40 kr i timen · 5{NBSP}994{NBSP}kr"


def test_before_july_the_card_says_when_the_cap_is_full() -> None:
    state = _with_work(
        _started(18),
        jobs=(_job("40"),),
        summer_jobs=(SummerJob(month=19, hours=Decimal(120), choice_seq=0),),
    )
    assert _view(state).job.summer.status_text == "Fullt: 173 t."


def test_julys_hub_shows_the_wage_chip_with_the_summer_pay() -> None:
    """AC 1: July's Hjem shows «+16 728 kr lønn»; beside a 10 h job one chip of the sum."""
    alone = _continue(_take(_started(18)))
    (chip,) = _rows(alone, HUB_MONTH)
    assert (chip.kind, chip.amount, chip.text) == ("wage", 16_728, f"+16{NBSP}728{NBSP}kr lønn")
    both = _continue(_take(_with_work(_started(18), jobs=(_job("10"),))))
    (chip,) = _rows(both, HUB_MONTH)
    assert (chip.amount, chip.text) == (22_769, f"+22{NBSP}769{NBSP}kr lønn")


def test_summer_hours_are_cut_without_rounding() -> None:
    """A 30,1 h week leaves 2 076 − 1 565,2 = 510,8 twelfths: kept exact."""
    work = WorkSection(jobs=(_job("30.1"),))
    room = room_twelfths(work, 19, CONFIG)
    assert room == Decimal("510.8")
    assert summer_twelfths(Decimal(120), room) == Decimal("510.8")


def test_old_documents_load_with_no_summer_jobs() -> None:
    work = WorkSection.model_validate({"jobs": [], "wages": [], "taxes": []})
    assert work.summer_jobs == ()
