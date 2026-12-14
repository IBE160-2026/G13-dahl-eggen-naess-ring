"""The `work` slice (Story 6.3, rule 10, FR-47, FR-48): rule 10's hours and pay, taking and
quitting a job, the income step, the facts, the `job` view part and the wage chip, row by
row of the spec's I/O matrix, on a test kernel.

The slice reads the setup (`gift_done`), the life goal and next month's spending level only
as facts (AD-16); the test kernel's stub slice provides them from its own section. Month 3
is the part-time job's offer month, month 54 the full-time job's, month 37 the first at 18.
"""

import uuid
from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from app.features.work import contrib
from app.features.work.engine.facts import (
    average_wage_3m,
    has_job,
    steady_monthly_wage,
    wage_after_tax,
    weekly_work_hours,
)
from app.features.work.engine.hours import (
    format_hours,
    hourly_rate,
    monthly_cap,
    monthly_pay,
    paid_twelfths,
    weekly_limit,
    within_cap,
    within_limit,
)
from app.features.work.engine.jobs import QuitJobAction, TakeJobAction
from app.features.work.engine.section import Job, WageRecord, WorkSection
from app.features.work.engine.view import preview
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerEntry, LedgerSection, system_cause
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import seen_events
from app.shared.engine.state import LAST_MONTH, GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.engine.wellbeing import (
    evenings,
    free_time,
    month_figures,
    month_inputs,
    school_hours,
)
from app.shared.tests.engine_fixtures import config, content_set

SEED = 7
WAGE = system_cause("wage")
NBSP = "\u00a0"
CONFIG = config()
TEN, FULL, FORTY = Decimal("10"), Decimal("37.5"), Decimal("40")


class Stub(BaseModel):
    """The stub slice's section: the facts other slices provide."""

    model_config = ConfigDict(frozen=True)
    gift_done: bool = True
    level: str = "normal"


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("work")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("gift_done", 90, lambda state: section(state, Stub).gift_done)
    builder.add_fact("life_goal", 91, lambda state: "save_big")
    builder.add_fact("next_spending_level", 92, lambda state: section(state, Stub).level)
    return builder.build()


KERNEL = _kernel()


def _started(month: int = 3, **stub: Any) -> Any:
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


def _apply(state: Any, action: BaseModel) -> Any:
    return apply(state, action, content_set(), SEED, KERNEL)


def _take(state: Any, option: str = "part_time_job") -> Any:
    return _apply(state, TakeJobAction(type="take_job", option=option))  # type: ignore[arg-type]


def _quit(state: Any) -> Any:
    return _apply(state, QuitJobAction(type="quit_job"))


def _continue(state: Any) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return _apply(state, action)


def _refused(state: Any, action: BaseModel) -> str:
    with pytest.raises(ActionRefused) as refused:
        _apply(state, action)
    return refused.value.code


def _work(state: Any) -> WorkSection:
    return section(state, WorkSection)


def _wages(state: Any) -> list[LedgerEntry]:
    return [e for e in section(state, LedgerSection).entries if e.cause == WAGE]


def _view(state: Any) -> Any:
    return view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _with_wages(state: Any, *wages: tuple[int, int]) -> Any:
    records = tuple(WageRecord(month=m, amount=a, paid_twelfths=Decimal(520)) for m, a in wages)
    return with_section(state, _work(state).model_copy(update={"wages": records}))


# --- rule 10 ------------------------------------------------------------------------------


def test_pay_at_18_for_10_37_5_and_40_hours() -> None:
    # Rule 10 and the Rule Set's game-year table: multiply first, divide by 12 last.
    assert monthly_pay(TEN, 37, CONFIG) == 8452
    assert monthly_pay(FULL, 37, CONFIG) == 31694
    # 40 h is 2 080 twelfths, over 12 × 173 = 2 076: paid for the cap, 173 × 195.04.
    assert paid_twelfths(FORTY, 37, CONFIG) == 2076
    assert monthly_pay(FORTY, 37, CONFIG) == 33742


def test_the_rate_follows_the_age_in_the_month() -> None:
    assert [hourly_rate(m, CONFIG) for m in (1, 12, 13, 36, 37, 60)] == [
        Decimal("136.41"),
        Decimal("136.41"),
        Decimal("139.40"),
        Decimal("139.40"),
        Decimal("195.04"),
        Decimal("195.04"),
    ]
    # Part-time at 15 from month 4: 10 × 52 × 136.41 / 12 = 5 911.1.
    assert monthly_pay(TEN, 4, CONFIG) == 5911


def test_the_grunnskole_cap_holds_12_hours_and_not_12_5() -> None:
    assert (weekly_limit(18, CONFIG), weekly_limit(19, CONFIG)) == (12, 40)
    assert (monthly_cap(10, CONFIG), monthly_cap(19, CONFIG)) == (52, 173)
    # 12 h in month 10: 624 twelfths ≤ 12 × 52, 52 h, paid 52 × 136.41 = 7 093.32.
    assert within_limit(Decimal(12), 10, CONFIG) and within_cap(Decimal(12), 10, CONFIG)
    assert paid_twelfths(Decimal(12), 10, CONFIG) == 624
    assert monthly_pay(Decimal(12), 10, CONFIG) == 7093
    # 12.5 h doesn't fit the limit, nor the cap (650 > 624).
    assert not within_limit(Decimal("12.5"), 10, CONFIG)
    assert not within_cap(Decimal("12.5"), 10, CONFIG)
    # Worked example 29 c: 10 h and two 4 h shifts fit (616 ≤ 624), a third doesn't (664).
    assert within_cap(TEN, 10, CONFIG, other=Decimal(8))
    assert not within_cap(TEN, 10, CONFIG, other=Decimal(12))


def test_hours_are_shown_with_at_most_one_decimal() -> None:
    assert [format_hours(h) for h in (TEN, FULL, Fraction(520, 12), Fraction(2076, 12))] == [
        "10",
        "37,5",
        "43,3",
        "173",
    ]


# --- taking a job -------------------------------------------------------------------------


def test_take_part_time_in_month_3_runs_from_april_and_pays_5911() -> None:
    state = _started(3)
    taken = _take(state)
    job = _work(taken).jobs[0]
    assert (job.option, job.weekly_hours, job.start_month, job.end_month) == (
        "part_time_job",
        TEN,
        4,
        None,
    )
    # Taking a job is a choice (FR-48): an `option` record naming the job (Story 5.4's
    # model), no event, no wellbeing; the fixtures have no item for it, so version 0.
    record = section(taken, ChoicesSection).records[-1]
    assert (record.seq, record.month, record.kind) == (job.choice_seq, 3, "option")
    assert (record.event_id, record.event_version, record.option) == ("part_time_job", 0, 0)
    assert (record.stress, record.social) == (0, 0)
    assert "" not in seen_events(taken)
    # Nothing is paid in month 3; month 4's income step pays it under `system:wage`.
    assert _wages(taken) == []
    april = _continue(taken)
    assert [(e.amount, e.flow_class, e.part) for e in _wages(april)] == [(5911, "in", "wage")]
    assert section(april, LedgerSection).current.parts == {WAGE: 5911}
    assert _work(april).wages == (WageRecord(month=4, amount=5911, paid_twelfths=Decimal(520)),)
    assert cause_link_errors(april) == []


def test_take_refuses_before_its_month() -> None:
    assert _refused(_started(2), TakeJobAction(type="take_job", option="part_time_job")) == (
        "invalid_option"
    )
    for month in (53, 18):
        state = _started(month)
        action = TakeJobAction(type="take_job", option="full_time_job")
        assert _refused(state, action) == "invalid_option"
    action = TakeJobAction(type="take_job", option="part_time_job_after_school")
    assert _refused(_started(18), action) == "invalid_option"
    # In its offer month the full-time job is open (FR-18: offered in 54, starts in 55).
    assert _work(_take(_started(54), "full_time_job")).jobs[0].start_month == 55


def test_take_refuses_hours_over_the_start_months_limit() -> None:
    # Unreachable with a valid config (the config check refuses it): a part-time job of
    # 13 h in grunnskole, set past the validation to test the handler's own guard.
    valid = config()
    hours = {**valid.figures.job_weekly_hours.value, "part_time_job": Decimal("13")}
    figure = valid.figures.job_weekly_hours.model_copy(update={"value": hours})
    figures = valid.figures.model_copy(update={"job_weekly_hours": figure})
    cfg = valid.model_copy(update={"figures": figures})
    content = content_set().model_copy(update={"configs": {"v1": cfg}})
    action = TakeJobAction(type="take_job", option="part_time_job")
    with pytest.raises(ActionRefused) as refused:
        apply(_started(3), action, content, SEED, KERNEL)
    assert refused.value.code == "invalid_option"


def test_take_refuses_while_a_job_is_held() -> None:
    held = _take(_started(20))
    for option in ("part_time_job", "part_time_job_after_school"):
        action = TakeJobAction(type="take_job", option=option)  # type: ignore[arg-type]
        assert _refused(held, action) == "job_held"
    full = _take(_started(54), "full_time_job")
    for option in ("part_time_job", "full_time_job"):
        action = TakeJobAction(type="take_job", option=option)  # type: ignore[arg-type]
        assert _refused(full, action) == "job_held"


def test_full_time_replaces_part_time_and_never_runs_beside_it() -> None:
    part = _continue(_take(_started(52)))  # part-time from 53
    action = TakeJobAction(type="take_job", option="full_time_job")
    assert _refused(part, action) == "invalid_option"  # not open in 53
    state = _at(part, 54)
    state = _take(state, "full_time_job")
    jobs = _work(state).jobs
    assert [(j.option, j.start_month, j.end_month) for j in jobs] == [
        ("part_time_job", 53, 54),
        ("full_time_job", 55, None),
    ]
    assert len(section(state, ChoicesSection).records) == 2
    for month in range(53, 61):
        assert sum(job.runs_in(month) for job in jobs) == 1, month
    # Month 55 pays the full-time job only: 37.5 h at 19.
    june = _continue(state)
    assert [e.amount for e in _wages(june)] == [31694]


def test_full_time_removes_a_part_time_job_that_hasnt_started() -> None:
    state = _take(_started(54))
    state = _take(state, "full_time_job")
    assert [(j.option, j.start_month) for j in _work(state).jobs] == [("full_time_job", 55)]


def test_quit_keeps_this_months_pay_and_nothing_after() -> None:
    working = _continue(_take(_started(3)))  # paid in month 4
    quit = _quit(working)
    assert _work(quit).jobs[0].end_month == 4
    assert [e.amount for e in _wages(quit)] == [5911]
    may = _continue(quit)
    assert _wages(may) == []
    assert _work(may).wages[-1].month == 4
    assert not has_job(quit)
    # Quitting is no choice: no record beyond the one taking it made.
    assert len(section(quit, ChoicesSection).records) == 1


def test_quit_removes_a_job_that_hasnt_started() -> None:
    assert _work(_quit(_take(_started(3)))).jobs == ()


def test_full_time_removes_the_record_of_a_part_time_job_that_hasnt_started() -> None:
    state = _take(_take(_started(54)), "full_time_job")
    records = section(state, ChoicesSection).records
    assert [(r.event_id, r.kind) for r in records] == [("full_time_job", "option")]


def test_take_quit_and_take_again_in_one_month_leave_one_record() -> None:
    # Review after merge (2026-12-10): a job removed before it starts takes its record
    # with it, so FR-42's ranking sees no 0/0 cause for it and the month has one take.
    assert section(_quit(_take(_started(3))), ChoicesSection).records == []
    state = _take(_quit(_take(_started(3))))
    records = section(state, ChoicesSection).records
    assert [(r.event_id, r.kind) for r in records] == [("part_time_job", "option")]
    assert _work(state).jobs[0].choice_seq == records[0].seq
    assert cause_link_errors(_continue(state)) == []


def test_quitting_the_full_time_job_in_its_swap_month_keeps_the_part_time_job() -> None:
    # Review after merge (2026-12-10): the swap is undone, not the part-time job lost.
    part = _at(_continue(_take(_started(52))), 54)  # part-time from 53
    state = _quit(_take(part, "full_time_job"))
    assert [(j.option, j.start_month, j.end_month) for j in _work(state).jobs] == [
        ("part_time_job", 53, None),
    ]
    assert [r.event_id for r in section(state, ChoicesSection).records] == ["part_time_job"]
    assert has_job(state)
    # Month 55 pays the part-time job: 10 h at 19.
    assert [e.amount for e in _wages(_continue(state))] == [
        e.amount for e in _wages(_continue(part))
    ]


def test_a_job_quit_by_hand_is_not_given_back_by_quitting_the_next() -> None:
    part = _at(_continue(_take(_started(52))), 54)
    state = _quit(_take(_quit(part), "full_time_job"))
    assert [(j.option, j.end_month) for j in _work(state).jobs] == [("part_time_job", 54)]
    assert not has_job(state)


def test_quit_with_no_job_or_twice_refuses_no_job() -> None:
    assert _refused(_started(3), QuitJobAction(type="quit_job")) == "no_job"
    quit = _quit(_continue(_take(_started(3))))
    assert _refused(quit, QuitJobAction(type="quit_job")) == "no_job"
    # After a quit the player may take a job again, from next month.
    again = _take(quit)
    assert [(j.start_month, j.end_month) for j in _work(again).jobs] == [(4, 4), (5, None)]


def test_both_actions_refuse_during_the_setup() -> None:
    state = _started(3, gift_done=False)
    assert _refused(state, TakeJobAction(type="take_job", option="part_time_job")) == ("wrong_step")
    assert _refused(state, QuitJobAction(type="quit_job")) == "wrong_step"


@pytest.mark.parametrize("option", [None, "moped", "hoverboard", 1])
def test_a_bad_option_is_refused_by_the_model(option: Any) -> None:
    with pytest.raises(ValidationError):
        TakeJobAction.model_validate({"type": "take_job", "option": option})
    with pytest.raises(ValidationError):
        TakeJobAction.model_validate({"type": "take_job"})


# --- facts ----------------------------------------------------------------------------------


def test_the_three_month_average_and_the_steady_wage() -> None:
    state = _with_wages(_started(39), (38, 8452), (39, 8452))
    assert average_wage_3m(state) == Fraction(16904, 3)
    assert steady_monthly_wage(state) is None
    assert wage_after_tax(state) == 8452
    steady = _with_wages(_started(39), (37, 8452), (38, 8452), (39, 8452))
    assert steady_monthly_wage(steady) == 8452
    # Months before the game count 0.
    early = _with_wages(_started(2), (1, 100), (2, 100))
    assert (average_wage_3m(early), steady_monthly_wage(early)) == (Fraction(200, 3), None)


def test_facts_with_no_job_are_their_defaults() -> None:
    state = _started(3)
    facts = merged_facts(state, KERNEL)
    assert (facts["has_job"], facts["wage_after_tax"], facts["weekly_work_hours"]) == (
        False,
        0,
        Fraction(0),
    )
    assert (facts["average_wage_3m"], facts["steady_monthly_wage"]) == (Fraction(0), None)
    assert has_job(_take(state))


def test_ten_hours_in_a_school_month_give_free_time_80_and_4_evenings() -> None:
    april = _continue(_take(_started(3)))
    assert weekly_work_hours(april) == 10
    assert month_inputs(april, merged_facts(april, KERNEL)).weekly_hours == 10
    figures = month_figures(april, CONFIG, merged_facts(april, KERNEL), 4)
    assert figures is not None and figures.free_time == 80
    assert evenings(80, CONFIG) == 4
    # Full time out of school (37.5 h): free time 100 − 2 × 7.5 = 85, still 4 evenings;
    # a school month with 37.5 h: 25, 1 evening (never fewer).
    assert free_time(0, Fraction(75, 2)) == 85
    assert evenings(free_time(30, Fraction(75, 2)), CONFIG) == 1
    assert [evenings(free, CONFIG) for free in (0, 19, 20, 59, 60, 100)] == [1, 1, 1, 2, 3, 4]


def test_old_documents_load_with_an_empty_work_section() -> None:
    state = _started(3)
    document = state.model_dump(mode="json")
    del document["work"]
    for record in document["choices"]["records"]:
        record.pop("kind", None)
    loaded = KERNEL.state_type.model_validate(document)
    assert section(loaded, WorkSection) == WorkSection()
    stored = Job(option="part_time_job", weekly_hours=TEN, start_month=4, choice_seq=1)
    dumped = WorkSection(jobs=(stored,)).model_dump(mode="json")
    assert WorkSection.model_validate(dumped).jobs == (stored,)


# --- the job view and the wage chip ---------------------------------------------------------


def test_no_job_shows_the_open_offer_with_its_preview() -> None:
    job = _view(_started(3)).job
    assert job.current is None and job.sticker is None and job.next_text is None
    (offer,) = job.offers
    assert offer.option == "part_time_job"
    assert (offer.title, offer.workplace, offer.role) == (
        "name part_time_job",
        "Sted part_time_job",
        "Rolle part_time_job",
    )
    assert offer.terms == f"10 t i uka · 136,41 kr i timen · 5{NBSP}911{NBSP}kr i måneden"
    assert (offer.starts_text, offer.replaces_text, offer.locked_reason) == (
        "Starter i april",
        None,
        None,
    )
    # Kroner left after normal spending: 5 911 − round(0.75 × 5 911) = 1 478.
    assert offer.preview.left == 1478
    assert offer.preview.left_text == f"1{NBSP}478{NBSP}kr igjen etter forbruk hver måned"
    assert (offer.preview.evenings, offer.preview.evenings_text) == (4, "4 frie kvelder i april")
    assert offer.preview.warning is None


def test_the_preview_uses_next_months_spending_level() -> None:
    assert _view(_started(3, level="high")).job.offers[0].preview.left == 5911 - 5615


def test_the_preview_warns_when_free_time_falls_under_50() -> None:
    # 37.5 h in a school month (September, month 33): 100 − 2 × 37.5 = 25, 1 evening.
    state = _started()
    low = preview(FULL, 32, CONFIG, "normal", state)
    assert (low.evenings, low.evenings_text) == (1, "1 fri kveld i september")
    assert low.warning == (
        "Fritiden blir 25 i september. Under 50 gir det mer stress og mindre sosialt liv."
    )
    # In July there is no school: 85, no warning.
    assert preview(FULL, 30, CONFIG, "normal", state).warning is None
    assert preview(TEN, 3, CONFIG, "normal", state).warning is None


def test_before_any_job_opens_it_says_when_the_next_does() -> None:
    job = _view(_started(2)).job
    assert (job.offers, job.next_text) == ([], "name part_time_job kan du ta fra mars.")


def test_a_held_job_shows_its_terms_and_the_quit_preview() -> None:
    taken = _take(_started(3))
    current = _view(taken).job.current
    assert current.month_hours_text == "43,3 t i april"
    assert current.starts_text == "Starter i april"
    april = _continue(taken)
    shown = _view(april).job
    current = shown.current
    assert (current.workplace, current.role) == ("Sted part_time_job", "Rolle part_time_job")
    assert current.rate_text == "136,41 kr i timen"
    assert (current.weekly_text, current.month_hours_text) == ("10 t i uka", "43,3 t denne måneden")
    assert current.limit_text == "12 t i uka"
    assert (current.pay_label, current.pay, current.pay_text) == (
        "Lønn i april",
        5911,
        f"5{NBSP}911{NBSP}kr",
    )
    assert (current.starts_text, current.ends_text, current.quit_locked_reason) == (
        None,
        None,
        None,
    )
    assert current.quit_preview.left == 0
    assert current.quit_preview.evenings == 4
    assert shown.sticker == "Jobb 10 t i uka"
    # Holding the part-time job, nothing else is open until the full-time job in 54.
    assert shown.offers == []
    assert shown.next_text == "name full_time_job kan du ta fra juni 2030."


def test_a_quit_job_shows_its_last_month_and_a_locked_quit() -> None:
    quit = _quit(_continue(_take(_started(3))))
    job = _view(quit).job
    assert job.current.ends_text == "Du har sagt opp. Siste måned i jobben er april."
    assert job.current.quit_locked_reason == "Du har allerede sagt opp."
    assert job.current.quit_preview is None
    assert job.sticker == "Jobb 10 t i uka"
    assert [offer.option for offer in job.offers] == ["part_time_job"]


def test_the_full_time_offer_replaces_the_part_time_job() -> None:
    state = _at(_continue(_take(_started(20))), 54)
    offers = _view(state).job.offers
    assert [offer.option for offer in offers] == ["full_time_job"]
    assert offers[0].replaces_text == "Deltidsjobben slutter når denne starter."
    assert offers[0].terms.startswith("37,5 t i uka · 195,04 kr i timen")


def test_both_part_time_rows_are_offered_from_month_19() -> None:
    offers = _view(_started(19)).job.offers
    assert [offer.option for offer in offers] == ["part_time_job", "part_time_job_after_school"]


def test_locked_reasons_follow_the_bank() -> None:
    setup = _view(_started(3, gift_done=False)).job
    assert setup.offers[0].locked_reason == "Du kan ta en jobb når oppstarten er ferdig."
    last = _view(_at(_take(_started(54), "full_time_job"), LAST_MONTH)).job
    assert last.current.quit_locked_reason == (
        "Siste måned. Endringer her gjelder fra neste måned, så de får ingen virkning."
    )
    ended = _at(_take(_started(3)), 4)
    core = section(ended, GameCore)
    ended = with_section(ended, core.model_copy(update={"status": "completed"}))
    assert _view(ended).job.current.quit_locked_reason == (
        "Spillet er avsluttet, så du kan ikke ta eller si opp en jobb."
    )


def test_the_job_part_is_null_with_no_playthrough() -> None:
    shown = view(None, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    assert shown.job is None


def test_the_wage_chip_shows_in_a_month_with_a_wage() -> None:
    taken = _take(_started(3))
    assert _view(taken).hub.chips == []
    april = _continue(taken)
    chips = _view(april).hub.chips
    assert [(c.kind, c.amount, c.text, c.sheet) for c in chips] == [
        ("wage", 5911, f"+5{NBSP}911{NBSP}kr lønn", None)
    ]
    # With a chip there is no sentence under «Denne måneden» (#276).
    assert _view(april).hub.summary is None
    assert _view(taken).hub.summary == "Ingen lønn."
    assert school_hours(4) == 30
