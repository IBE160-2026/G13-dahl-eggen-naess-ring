"""Hours requests, the employer's offers and extra shifts (Story 6.6, FR-47, FR-55, FR-56,
NFR-7, rule 10): asking, the employer's month step and its messages, answering, ending,
the wind-down on a quit, the `extra_shifts` effect, and the job view's hours, extra shifts,
offer cards and dot, row by row of the spec's I/O matrix, on a test kernel.

The test kernel is `work` and a stub slice with the setup, the life goal and next month's
spending level as facts (AD-16). Its library adds the employer's messages (M-060-M-064).
Game year 1 is months 1-12 (age 15), year 2 13-24 (16), year 3 25-36 (17), year 4 37-48
(18). The extra-shift draws are forced by pre-filling the draw store (AD-6).
"""

import uuid
from decimal import Decimal
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict

from app.features.work import contrib
from app.features.work.engine.hours import monthly_pay, weekly_in
from app.features.work.engine.jobs import QuitJobAction, TakeJobAction
from app.features.work.engine.offers import (
    AnswerWorkOfferAction,
    AskHoursAction,
    EndExtraShiftsAction,
    ExtraShiftsParams,
    apply_extra_shifts,
    extra_shift_terms,
    extra_shifts_possible,
    hours_answer,
    open_offer,
)
from app.features.work.engine.section import (
    ExtraShifts,
    HoursChange,
    HoursRequest,
    Job,
    SummerJob,
    WageRecord,
    WorkOffer,
    WorkSection,
)
from app.features.work.engine.tax import year_tax
from app.features.work.engine.view import NO_ROOM_TEXT, preview, preview_tax
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.content_model import ContentSet
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import (
    Draws,
    DrawStore,
    extra_shift_chance_key,
    extra_shift_month_key,
    store_key,
)
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerSection, system_cause
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.rounding import round_half_up
from app.shared.engine.selection import MessagesSection
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.engine.wellbeing import evenings, free_time, school_hours
from app.shared.tests.engine_fixtures import config, employer_messages, library

SEED = 17
CONFIG = config()
WAGE = system_cause("wage")


class Stub(BaseModel):
    """The stub slice's section: the facts other slices provide."""

    model_config = ConfigDict(frozen=True)
    gift_done: bool = True
    # #416: the content flags set and a derived flag, for the extra shifts' FR-55 flags.
    content_flags: frozenset[str] = frozenset()
    owns_moped: bool = False


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("work")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("gift_done", 90, lambda state: section(state, Stub).gift_done)
    builder.add_fact("life_goal", 91, lambda state: "save_big")
    builder.add_fact("next_spending_level", 92, lambda state: "normal")
    builder.add_fact("content_flags", 93, lambda state: section(state, Stub).content_flags)
    builder.add_fact("owns_moped", 94, lambda state: section(state, Stub).owns_moped)
    return builder.build()


KERNEL = _kernel()


def _content(**values: Any) -> ContentSet:
    lib = library()
    lib = lib.model_copy(update={"messages": {**lib.messages, **employer_messages()}})
    return ContentSet(configs={"v1": config(**values)}, libraries={"v1": lib})


CONTENT = _content()
# The employer never offers extra shifts unless a test forces the draw.
NEVER = _content(extra_shift_chance="0")


def _started(month: int, **stub: Any) -> Any:
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = apply(
        state,
        StartAction(type="start", life_goal="save_big", library_version="v1"),
        CONTENT,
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


def _job(weekly: str, start: int = 4, option: str = "part_time_job", **extra: Any) -> Job:
    return Job(
        option=option,  # type: ignore[arg-type]
        weekly_hours=Decimal(weekly),
        start_month=start,
        choice_seq=0,
        **extra,
    )


def _with_job(month: int, weekly: str = "10", **extra: Any) -> Any:
    option = "full_time_job" if Decimal(weekly) > 12 and month >= 19 else "part_time_job"
    return _with_work(_started(month), jobs=(_job(weekly, option=option, **extra),))


def _apply(state: Any, action: BaseModel, content: ContentSet = NEVER) -> Any:
    return apply(state, action, content, SEED, KERNEL)


def _refused(state: Any, action: BaseModel) -> str:
    with pytest.raises(ActionRefused) as refused:
        _apply(state, action)
    return refused.value.code


def _continue(state: Any, content: ContentSet = NEVER) -> Any:
    action = ContinueAction(type="continue", plan_version=section(state, GameCore).plan_version)
    return _apply(state, action, content)


def _ask(direction: str = "more") -> AskHoursAction:
    return AskHoursAction(type="ask_hours", direction=direction)  # type: ignore[arg-type]


def _answer(offer: str = "hours", answer: str = "yes") -> AnswerWorkOfferAction:
    return AnswerWorkOfferAction(
        type="answer_work_offer",
        offer=offer,  # type: ignore[arg-type]
        answer=answer,  # type: ignore[arg-type]
    )


END = EndExtraShiftsAction(type="end_extra_shifts")
QUIT = QuitJobAction(type="quit_job")


def _view(state: Any, content: ContentSet = NEVER) -> Any:
    return view(state, content, KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _arrived(state: Any) -> list[Any]:
    return section(state, MessagesSection).arrived


def _forced(state: Any, month: int) -> Any:
    """The extra-shift draws stored: the year offers them, and `month` picks itself."""
    first = (month - 1) // 12 * 12 + 1
    values = {
        store_key(first, extra_shift_chance_key()): 1,
        store_key(month, extra_shift_month_key()): month,
    }
    store = section(state, DrawStore)
    return with_section(state, DrawStore(values={**store.values, **values}))


def _ctx(content: ContentSet = NEVER) -> KernelContext:
    return KernelContext(
        content=content.libraries["v1"],
        config=content.configs["v1"],
        facts={},
        draws=Draws(SEED),
    )


def _offer(**update: Any) -> WorkOffer:
    base = {
        "month": 30,
        "kind": "hours",
        "direction": "more",
        "weekly_hours": Decimal(12),
        "extra_hours": Decimal(2),
    }
    return WorkOffer.model_validate(base | update)


# --- the hours answer ---------------------------------------------------------------------


def test_more_with_room_offers_12_h_from_31_two_hours_more() -> None:
    """10 h, asked in 29: month 30's offer is 12 h from 31, «2 t mer», with M-060."""
    asked = _apply(_with_job(29), _ask("more"))
    assert _work(asked).requests == (HoursRequest(month=29, direction="more"),)
    june = _continue(asked)
    (offer,) = _work(june).offers
    assert (offer.month, offer.kind, offer.direction, offer.outcome) == (
        30,
        "hours",
        "more",
        "offer",
    )
    assert (offer.weekly_hours, offer.extra_hours, offer.answer) == (Decimal(12), Decimal(2), None)
    (message,) = _arrived(june)
    assert (message.id, message.month) == ("M-060", 30)
    assert message.params == {
        "hours": "2 t",
        "weekly": "12 t",
        "start": "juli",
        "months": "0 måneder",
    }
    (card,) = _view(june).job.employer_offers
    assert (card.kind, card.month, card.title, card.status) == ("hours", 30, "Flere timer", "open")
    assert card.terms == "12 t i uka fra juli · 2 t mer"
    assert card.status_text == "Tilbudet gjelder bare i juni."
    assert card.message_key == "m30-0"
    assert card.locked_reason is None and card.summer_warning is None


def test_more_stops_at_the_limit_37_5_39_5_40_then_no() -> None:
    """Full-time 37.5 h is offered 39.5 h, then 40 h (+0.5), then a no at the limit."""
    first = hours_answer(_job("37.5", 55, "full_time_job"), "more", 55, CONFIG)
    assert (first.weekly_hours, first.extra_hours, first.outcome) == (
        Decimal("39.5"),
        Decimal(2),
        "offer",
    )
    raised = _job(
        "37.5",
        55,
        "full_time_job",
        hours_changes=(HoursChange(from_month=56, weekly_hours=Decimal("39.5")),),
    )
    second = hours_answer(raised, "more", 56, CONFIG)
    assert (second.weekly_hours, second.extra_hours, second.outcome) == (
        Decimal(40),
        Decimal("0.5"),
        "offer",
    )
    top = raised.model_copy(
        update={
            "hours_changes": (
                *raised.hours_changes,
                HoursChange(from_month=57, weekly_hours=Decimal(40)),
            )
        }
    )
    third = hours_answer(top, "more", 57, CONFIG)
    assert (third.weekly_hours, third.extra_hours, third.outcome) == (
        Decimal(40),
        Decimal(0),
        "at_limit",
    )


def test_fewer_stops_at_the_floor_5_to_4_then_no() -> None:
    five = hours_answer(_job("5"), "fewer", 30, CONFIG)
    assert (five.weekly_hours, five.extra_hours, five.outcome) == (Decimal(4), Decimal(1), "offer")
    four = hours_answer(_job("4"), "fewer", 30, CONFIG)
    assert (four.weekly_hours, four.extra_hours, four.outcome) == (
        Decimal(4),
        Decimal(0),
        "at_floor",
    )
    ten = hours_answer(_job("10"), "fewer", 30, CONFIG)
    assert (ten.weekly_hours, ten.extra_hours, ten.outcome) == (Decimal(8), Decimal(2), "offer")


def test_a_no_arrives_with_its_message_and_is_never_open() -> None:
    state = _with_job(29, "40", start=20)
    june = _continue(_apply(state, _ask("more")))
    (offer,) = _work(june).offers
    assert offer.outcome == "at_limit"
    (message,) = _arrived(june)
    assert (message.id, message.params["weekly"]) == ("M-062", "40 t")
    (card,) = _view(june).job.employer_offers
    assert (card.status, card.terms, card.preview) == ("refused", "40 t i uka", None)
    assert card.status_text == "Sjefen sa nei: du jobber allerede så mye du kan, 40 t i uka."
    assert _refused(june, _answer("hours", "yes")) == "offer_not_open"
    assert not _view(june).job.dot
    # A no leaves the player free to ask again.
    assert _work(_apply(june, _ask("fewer"))).requests[-1] == HoursRequest(
        month=30, direction="fewer"
    )
    floor = _continue(_apply(_with_job(29, "4"), _ask("fewer")))
    assert _arrived(floor)[0].id == "M-063"
    (card,) = _view(floor).job.employer_offers
    assert card.status_text == "Sjefen sa nei: færre enn 4 t i uka går ikke."


def test_in_grunnskole_the_limit_is_the_month_the_change_applies_from() -> None:
    """Asked in 17, answered in 18, applying from 19: the limit there is 40 h, so 12 h."""
    june = _continue(_apply(_with_job(17), _ask("more")))
    (offer,) = _work(june).offers
    assert (offer.month, offer.weekly_hours, offer.outcome) == (18, Decimal(12), "offer")
    # Asked in 16, it applies from 18, still grunnskole: 12 h is the limit there.
    twelve = _with_work(_started(16), jobs=(_job("12"),))
    may = _continue(_apply(twelve, _ask("more")))
    assert _work(may).offers[0].outcome == "at_limit"


# --- asking -------------------------------------------------------------------------------


def test_asking_refuses_wrong_step_no_job_and_a_second_request() -> None:
    assert _refused(_setup(29), _ask()) == "wrong_step"
    assert _refused(_started(29), _ask()) == "no_job"
    asked = _apply(_with_job(29), _ask("more"))
    assert _refused(asked, _ask("fewer")) == "request_pending"
    june = _continue(asked)
    assert _refused(june, _ask("more")) == "request_pending"
    assert _view(june).job.hours.locked_reason == "Svar på tilbudet først."
    # The answer to a request in month 59 would apply after the last month.
    assert _refused(_with_job(59, "10", start=20), _ask()) == "invalid_option"
    assert _work(_apply(_with_job(58, "10", start=20), _ask())).requests[0].month == 58


def _setup(month: int) -> Any:
    state = _with_job(month)
    return with_section(state, Stub(gift_done=False))


def test_the_job_view_shows_the_pending_request_and_the_locks() -> None:
    held = _with_job(29)
    assert _view(held).job.hours.model_dump() == {"pending_text": None, "locked_reason": None}
    asked = _apply(held, _ask("fewer"))
    assert (
        _view(asked).job.hours.pending_text == "Du har spurt om færre timer. Sjefen svarer i juni."
    )
    assert _view(_with_job(59)).job.hours.locked_reason.startswith("Sjefen svarer i siste måned")
    assert _view(_with_job(60)).job.hours.locked_reason == (
        "Siste måned. Endringer her gjelder fra neste måned, så de får ingen virkning."
    )
    assert _view(_started(29)).job.hours is None


# --- answering ----------------------------------------------------------------------------


def test_yes_changes_the_hours_from_next_month_and_keeps_extra_shifts() -> None:
    shifts = ExtraShifts(start_month=29, end_month=32, hours=Decimal(4), offered_month=28)
    state = _with_work(_with_job(29), extra_shifts=(shifts,))
    june = _continue(_apply(state, _ask("more")))
    yes = _apply(june, _answer("hours", "yes"))
    (job,) = _work(yes).jobs
    assert job.hours_changes == (HoursChange(from_month=31, weekly_hours=Decimal(12)),)
    assert _work(yes).extra_shifts == (shifts,)
    assert _work(yes).offers[0].answer == "yes"
    work = _work(yes)
    assert (weekly_in(work, job, 30, CONFIG), weekly_in(work, job, 31, CONFIG)) == (
        Decimal(14),
        Decimal(16),
    )
    july = _continue(yes)
    (record,) = [r for r in _work(july).wages if r.month == 31]
    assert record.amount == monthly_pay(Decimal(16), 31, CONFIG)
    assert _view(july).job.current.weekly_text == "12 t i uka"
    (card,) = _view(yes).job.employer_offers
    assert (card.status, card.status_text) == ("accepted", "Du sa ja takk.")
    assert _refused(yes, _answer("hours", "no")) == "offer_not_open"


def test_no_is_stored_and_changes_nothing() -> None:
    june = _continue(_apply(_with_job(29), _ask("more")))
    no = _apply(june, _answer("hours", "no"))
    assert _work(no).offers[0].answer == "no"
    assert _work(no).jobs[0].hours_changes == ()
    (card,) = _view(no).job.employer_offers
    assert (card.status, card.status_text) == ("declined", "Du sa nei takk.")


def test_an_unanswered_offer_lapses_when_its_month_ends() -> None:
    june = _continue(_apply(_with_job(29), _ask("more")))
    july = _continue(june)
    assert _refused(july, _answer("hours", "yes")) == "offer_not_open"
    (card,) = _view(july).job.employer_offers
    assert (card.status, card.status_text) == ("expired", "Tilbudet gjaldt bare i juni.")
    assert _work(july).jobs[0].hours_changes == ()


def _extra_offer(**update: Any) -> WorkOffer:
    base = {
        "kind": "extra_shifts",
        "direction": None,
        "weekly_hours": Decimal(40),
        "extra_hours": Decimal(4),
        "months": 3,
    }
    return _offer(**(base | update))


def test_an_extra_shift_yes_after_an_hours_yes_to_the_limit_is_refused() -> None:
    """June (30): 38 h → 40 h said yes to, then the extra shifts: no room under rule 10."""
    state = _with_job(30, "38", start=20)
    state = _with_work(state, offers=(_offer(weekly_hours=Decimal(40)), _extra_offer()))
    yes = _apply(state, _answer("hours", "yes"))
    assert _refused(yes, _answer("extra_shifts", "yes")) == "invalid_option"
    # Extra shifts from an event already running: refused too.
    running = ExtraShifts(start_month=30, end_month=32, hours=Decimal(2), offered_month=29)
    busy = _with_work(_with_job(30, "10"), offers=(_extra_offer(),), extra_shifts=(running,))
    assert _refused(busy, _answer("extra_shifts", "yes")) == "invalid_option"


def test_an_extra_shift_yes_takes_only_the_room_left() -> None:
    """June (30): 36 h → 38 h said yes to leaves 2 h of the 4 h offered."""
    state = _with_job(30, "36", start=20)
    state = _with_work(state, offers=(_offer(weekly_hours=Decimal(38)), _extra_offer()))
    hours_yes = _apply(state, _answer("hours", "yes"))
    # The open card already shows what a yes gives now: 2 h, 40 h a week with them.
    open_card = next(c for c in _view(hours_yes).job.employer_offers if c.kind == "extra_shifts")
    assert open_card.status == "open"
    assert open_card.terms.startswith("2 t ekstra i uka") and open_card.terms.endswith("40 t i uka")
    yes = _apply(hours_yes, _answer("extra_shifts", "yes"))
    (shifts,) = _work(yes).extra_shifts
    assert (shifts.start_month, shifts.end_month, shifts.hours) == (31, 33, Decimal(2))
    # The answer is stored on the terms taken, so the card shows the hours paid.
    answered = next(o for o in _work(yes).offers if o.kind == "extra_shifts")
    assert (answered.answer, answered.extra_hours, answered.weekly_hours) == (
        "yes",
        Decimal(2),
        Decimal(40),
    )
    card = next(c for c in _view(yes).job.employer_offers if c.kind == "extra_shifts")
    assert card.terms.startswith("2 t ekstra i uka") and card.terms.endswith("40 t i uka")


def test_an_open_extra_shift_card_with_no_room_is_locked_and_gives_no_dot() -> None:
    """#408 review: after an hours yes to the limit a yes to the extra shifts is refused
    (`invalid_option`), so their open card says why, locks both answers, has no preview
    and gives the Jobb tab no dot."""
    state = _with_job(30, "38", start=20)
    state = _with_work(state, offers=(_offer(weekly_hours=Decimal(40)), _extra_offer()))
    assert _view(state).job.dot is True
    yes = _apply(state, _answer("hours", "yes"))
    job = _view(yes).job
    card = next(c for c in job.employer_offers if c.kind == "extra_shifts")
    assert card.status == "open"
    assert card.locked_reason == NO_ROOM_TEXT
    assert (card.preview, card.summer_warning) == (None, None)
    assert job.dot is False
    assert _refused(yes, _answer("extra_shifts", "yes")) == "invalid_option"


def test_an_hours_yes_after_an_extra_shift_yes_keeps_rule_10() -> None:
    """#408 review: June (30), 36 h a week. The extra shifts' yes takes 4 h (40 h); a yes
    to 38 h then cuts them to the 2 h left, and a yes to 40 h removes them (they hadn't
    started), so what the card and the job show is what is paid."""
    offers = (_extra_offer(), _offer(weekly_hours=Decimal(38)))
    state = _with_work(_with_job(30, "36", start=20), offers=offers)
    extra = _apply(state, _answer("extra_shifts", "yes"))
    (shifts,) = _work(extra).extra_shifts
    assert shifts.hours == Decimal(4)
    cut = _apply(extra, _answer("hours", "yes"))
    (shifts,) = _work(cut).extra_shifts
    assert shifts.hours == Decimal(2)
    job = _work(cut).jobs[0]
    assert weekly_in(_work(cut), job, 31, CONFIG) == Decimal(40)
    full = _with_work(
        _with_job(30, "36", start=20), offers=(_extra_offer(), _offer(weekly_hours=Decimal(40)))
    )
    gone = _apply(_apply(full, _answer("extra_shifts", "yes")), _answer("hours", "yes"))
    assert _work(gone).extra_shifts == ()


def test_answering_refuses_wrong_step_and_an_offer_that_never_came() -> None:
    assert _refused(_setup(30), _answer()) == "wrong_step"
    assert _refused(_with_job(30), _answer("hours")) == "offer_not_open"
    assert _refused(_with_job(30), _answer("extra_shifts")) == "offer_not_open"


# --- the drawn extra shifts ---------------------------------------------------------------


def test_extra_shifts_10_h_at_17_offered_in_september_then_14_h_oct_to_dec() -> None:
    """Worked example 25: 14 h in November at 17 pays 14 × 52 × 139,40 / 12 = 8 457 kr."""
    state = _forced(_with_job(32), 33)
    september = _continue(state, CONTENT)
    (offer,) = _work(september).offers
    assert (offer.kind, offer.extra_hours, offer.months, offer.weekly_hours) == (
        "extra_shifts",
        Decimal(4),
        3,
        Decimal(14),
    )
    (message,) = _arrived(september)
    assert (message.id, message.params) == (
        "M-064",
        {"hours": "4 t", "weekly": "14 t", "start": "oktober", "months": "3 måneder"},
    )
    (card,) = _view(september).job.employer_offers
    assert card.terms == "4 t ekstra i uka i 3 måneder fra oktober · 14 t i uka"
    assert card.title == "Ekstravakter"
    assert _view(september).job.dot
    yes = _apply(september, _answer("extra_shifts", "yes"))
    assert _work(yes).extra_shifts == (
        ExtraShifts(start_month=34, end_month=36, hours=Decimal(4), offered_month=33),
    )
    assert not _view(yes).job.dot
    extra = _view(yes).job.extra_shifts
    assert (extra.text, extra.status_text, extra.ended) == (
        "4 t ekstra i uka fra oktober",
        "Slutter etter desember",
        False,
    )
    state = yes
    for _ in range(4):
        state = _continue(state)
    wages = {record.month: record for record in _work(state).wages}
    assert {m: wages[m].paid_twelfths / 52 for m in (34, 35, 36, 37)} == {
        34: Decimal(14),
        35: Decimal(14),
        36: Decimal(14),
        37: Decimal(10),
    }
    assert wages[35].amount == 8_457
    assert wages[37].amount == monthly_pay(Decimal(10), 37, CONFIG)


def _flagged(**flags: list[str]) -> ContentSet:
    """CONTENT with M-064's arrival naming FR-55's flags (#416)."""
    lib = CONTENT.libraries["v1"]
    m064 = lib.messages["M-064"]
    arrival = m064.arrival.model_copy(update=flags)
    messages = {**lib.messages, "M-064": m064.model_copy(update={"arrival": arrival})}
    return CONTENT.model_copy(
        update={"libraries": {"v1": lib.model_copy(update={"messages": messages})}}
    )


def _september(content: ContentSet, **stub: Any) -> Any:
    """Worked example 25's month 33 opened with the extra shifts' draws forced."""
    state = _with_work(_started(32, **stub), jobs=(_job("10"),))
    return _continue(_forced(state, 33), content)


@pytest.mark.parametrize(
    ("flags", "stub", "offered"),
    [
        ({"requires_flags": ["lent_money"]}, {"content_flags": frozenset({"lent_money"})}, True),
        ({"requires_flags": ["lent_money"]}, {}, False),
        ({"blocks_flags": ["owns_moped"]}, {}, True),
        ({"blocks_flags": ["owns_moped"]}, {"owns_moped": True}, False),
        ({"blocks_flags": ["lent_money"]}, {"content_flags": frozenset({"lent_money"})}, False),
        ({"requires_flags": ["owns_moped"]}, {"owns_moped": True}, True),
        ({"requires_flags": ["owns_moped"]}, {}, False),
        (
            {"requires_flags": ["lent_money"], "blocks_flags": ["owns_moped"]},
            {"content_flags": frozenset({"lent_money"})},
            True,
        ),
        (
            {"requires_flags": ["lent_money"], "blocks_flags": ["owns_moped"]},
            {"content_flags": frozenset({"lent_money"}), "owns_moped": True},
            False,
        ),
    ],
)
def test_the_extra_shifts_come_only_while_their_fr55_flags_hold(
    flags: dict[str, list[str]], stub: dict[str, Any], offered: bool
) -> None:
    """#416: the extra shifts' message names required and blocking flags, read over the
    content flags and the derived flags set; when they don't hold, no offer is made, so no
    card and no message either."""
    september = _september(_flagged(**flags), **stub)
    offers = [offer for offer in _work(september).offers if offer.kind == "extra_shifts"]
    arrived = [message.id for message in _arrived(september)]
    assert (len(offers), "M-064" in arrived) == ((1, True) if offered else (0, False))


def test_an_hours_answer_arrives_while_the_extra_shifts_flags_block() -> None:
    """FR-55: the answer to an hours request always arrives; only the extra shifts read the
    flags (#416). Month 33 with the extra shifts blocked still has M-060, and no M-064."""
    state = _with_work(_started(32), jobs=(_job("10"),))
    asked = _apply(_forced(state, 33), _ask("more"))
    september = _continue(asked, _flagged(requires_flags=["lent_money"]))
    assert [offer.kind for offer in _work(september).offers] == ["hours"]
    assert [message.id for message in _arrived(september)] == ["M-060"]


def test_the_extra_shifts_flags_are_checked_before_the_draws() -> None:
    """#416: as with FR-47's conditions, the year's draws are made only when the flags hold,
    so a blocked year draws nothing; once they hold, the draws are made as before."""
    state = _with_work(_started(24), jobs=(_job("10"),))
    first = store_key(25, extra_shift_chance_key())
    blocked = _continue(state, _flagged(requires_flags=["lent_money"]))
    assert first not in section(blocked, DrawStore).values
    drawn = _continue(state, _flagged(blocks_flags=["lent_money"]))
    assert first in section(drawn, DrawStore).values


def test_the_extra_shifts_stop_at_the_weekly_limit() -> None:
    """Setting 38 h, limit 40: +2 h, never above the limit."""
    work = _work(_with_job(40, "38", start=20))
    assert extra_shift_terms(work, 40, CONFIG) == (Decimal(2), 3)
    april = _continue(_forced(_with_job(39, "38", start=20), 40), CONTENT)
    (offer,) = _work(april).offers
    assert (offer.extra_hours, offer.weekly_hours) == (Decimal(2), Decimal(40))


def test_no_extra_shifts_with_some_running_no_job_at_the_limit_or_in_month_60() -> None:
    running = ExtraShifts(start_month=33, end_month=35, hours=Decimal(4), offered_month=32)
    with_running = _work(_with_job(34)).model_copy(update={"extra_shifts": (running,)})
    assert extra_shift_terms(with_running, 34, CONFIG) is None
    assert extra_shift_terms(_work(_started(34)), 34, CONFIG) is None
    assert extra_shift_terms(_work(_with_job(40, "40", start=20)), 40, CONFIG) is None
    assert extra_shift_terms(_work(_with_job(60, "10", start=20)), 60, CONFIG) is None
    # The last months: extra shifts end no later than month 60.
    assert extra_shift_terms(_work(_with_job(58, "10", start=20)), 58, CONFIG) == (Decimal(4), 2)
    # Forced draws, but shifts are running: no offer and no message.
    state = _with_work(_forced(_with_job(33), 34), extra_shifts=(running,))
    october = _continue(state, CONTENT)
    assert _work(october).offers == () and _arrived(october) == []


def test_the_year_draws_are_stored_at_its_first_month_and_only_with_a_job() -> None:
    nobody = _continue(_started(32), CONTENT)
    assert section(nobody, DrawStore).values == section(_started(32), DrawStore).values
    some = _continue(_with_job(32), CONTENT)
    values = section(some, DrawStore).values
    assert store_key(25, extra_shift_chance_key()) in values
    # The chance 0 never offers; the month is picked only after a hit, at the month.
    never = _continue(_with_job(32), NEVER)
    assert section(never, DrawStore).values[store_key(25, extra_shift_chance_key())] == 0
    assert store_key(33, extra_shift_month_key()) not in section(never, DrawStore).values
    always = _continue(_with_job(32), _content(extra_shift_chance="1"))
    picked = section(always, DrawStore).values[store_key(33, extra_shift_month_key())]
    # September picks among the months left of the year: 33-36.
    assert 33 <= picked <= 36
    assert (_work(always).offers != ()) == (picked == 33)


def _extra_offer_months(
    state: Any, months: int, content: ContentSet, seed: int = SEED
) -> list[int]:
    """The months of the extra-shift offers over `months` more months, each said no to."""
    found: list[int] = []
    for _ in range(months):
        plan_version = section(state, GameCore).plan_version
        state = apply(
            state, ContinueAction(type="continue", plan_version=plan_version), content, seed, KERNEL
        )
        month = section(state, GameCore).current_month
        if open_offer(_work(state), "extra_shifts", month) is not None:
            found.append(month)
            state = apply(state, _answer("extra_shifts", "no"), content, seed, KERNEL)
    return found


def test_a_year_with_a_job_all_year_gets_exactly_one_offer() -> None:
    """#416 point 2: with the chance 1 and a job running the whole year, the year brings
    exactly one extra-shift offer, whatever month the draws pick: the real chance is the
    configured one."""
    always = _content(extra_shift_chance="1")
    for seed_month in (24, 36):
        months = _extra_offer_months(_with_job(seed_month, start=2), 12, always)
        first = seed_month + 1
        assert len(months) == 1 and first <= months[0] < first + 12, months


def test_the_offer_moves_on_to_a_month_with_a_job() -> None:
    """#416 point 2: a year whose job starts late still gets its offer, in a month the offer
    can come: the months before draw nothing, so the old loss (the year's month drawn
    before the job ran) is gone, whatever the seed. The job starts in October (month 34),
    so September is the first month whose next month it runs in."""
    always = _content(extra_shift_chance="1")
    state = _with_job(24, start=34)
    for n in range(12):
        seed = SEED + n
        months = _extra_offer_months(state, 12, always, seed)
        assert len(months) == 1 and 33 <= months[0] <= 36, (n, months)
    before = state
    for _ in range(8):
        before = _continue(before, always)
    values = section(before, DrawStore).values
    assert not [m for m in range(25, 33) if store_key(m, extra_shift_month_key()) in values]


# --- ending them --------------------------------------------------------------------------


def test_ending_in_november_stops_them_after_november() -> None:
    shifts = ExtraShifts(start_month=34, end_month=36, hours=Decimal(4), offered_month=33)
    state = _with_work(_with_job(35), extra_shifts=(shifts,))
    shown = _view(state).job.extra_shifts
    assert shown.locked_reason is None and shown.end_preview is not None
    assert shown.end_preview.left_text.startswith("1")
    ended = _apply(state, END)
    assert _work(ended).extra_shifts == (
        shifts.model_copy(update={"end_month": 35, "ended": True}),
    )
    extra = _view(ended).job.extra_shifts
    assert (extra.status_text, extra.ended, extra.end_preview) == (
        "Slutter etter november",
        True,
        None,
    )
    assert _refused(ended, END) == "no_extra_shifts"
    december = _continue(ended)
    assert [r for r in _work(december).wages if r.month == 36][0].paid_twelfths == Decimal(520)
    assert _view(december).job.extra_shifts is None


def test_ending_shifts_that_start_next_month_removes_them() -> None:
    shifts = ExtraShifts(start_month=34, end_month=36, hours=Decimal(4), offered_month=33)
    state = _with_work(_with_job(33), extra_shifts=(shifts,))
    assert _work(_apply(state, END)).extra_shifts == ()


def test_ending_refuses_wrong_step_none_and_shifts_in_their_last_month() -> None:
    assert _refused(_setup(35), END) == "wrong_step"
    assert _refused(_with_job(35), END) == "no_extra_shifts"
    last = ExtraShifts(start_month=34, end_month=36, hours=Decimal(4), offered_month=33)
    state = _with_work(_with_job(36), extra_shifts=(last,))
    assert _refused(state, END) == "no_extra_shifts"
    assert _view(state).job.extra_shifts.locked_reason == (
        "Ekstravaktene slutter etter denne måneden uansett."
    )


# --- the wind-down ------------------------------------------------------------------------


def test_quitting_cancels_the_request_lapses_the_offer_and_ends_the_shifts() -> None:
    running = ExtraShifts(start_month=29, end_month=32, hours=Decimal(4), offered_month=28)
    state = _with_work(_with_job(30), extra_shifts=(running,))
    open_ = _offer(month=30)
    state = _with_work(state, offers=(open_,))
    quit_ = _apply(state, QUIT)
    work = _work(quit_)
    assert work.offers == (open_.model_copy(update={"lapsed": True}),)
    assert work.extra_shifts == (running.model_copy(update={"end_month": 30, "ended": True}),)
    assert _refused(quit_, _answer("hours")) == "offer_not_open"
    (card,) = _view(quit_).job.employer_offers
    assert (card.status, card.status_text) == (
        "expired",
        "Tilbudet falt bort da du sluttet i jobben.",
    )
    # A request asked this month is cancelled: no answer comes next month.
    asked = _apply(_with_job(29), _ask("more"))
    gone = _apply(asked, QUIT)
    assert _work(gone).requests == (HoursRequest(month=29, direction="more", cancelled=True),)
    june = _continue(gone)
    assert _work(june).offers == () and _arrived(june) == []


def test_the_full_time_job_replacing_the_part_time_job_winds_down_too() -> None:
    running = ExtraShifts(start_month=53, end_month=55, hours=Decimal(4), offered_month=52)
    state = _with_work(_with_job(54, "10", start=20), extra_shifts=(running,))
    state = _apply(
        _apply(state, _ask("more")), TakeJobAction(type="take_job", option="full_time_job")
    )
    work = _work(state)
    assert work.requests[-1].cancelled
    assert work.extra_shifts == (running.model_copy(update={"end_month": 54, "ended": True}),)


def test_quitting_the_full_time_job_before_it_starts_puts_the_wind_down_back() -> None:
    """Taking the full-time job in June (54) winds the part-time job's request, offer and
    extra shifts down; quitting it again in June is an undo: they come back with the job."""
    running = ExtraShifts(start_month=53, end_month=56, hours=Decimal(2), offered_month=52)
    state = _with_work(_with_job(54, "10", start=20), extra_shifts=(running,))
    state = _with_work(state, offers=(_offer(month=54),))
    asked = _work(state).model_copy(
        update={"requests": (HoursRequest(month=54, direction="more"),)}
    )
    state = with_section(state, asked)
    before = _work(state)
    taken = _apply(state, TakeJobAction(type="take_job", option="full_time_job"))
    assert _work(taken).extra_shifts[0].ended and _work(taken).offers[0].lapsed
    undone = _work(_apply(taken, QUIT))
    assert undone.jobs == before.jobs
    assert (undone.requests, undone.offers, undone.extra_shifts) == (
        before.requests,
        before.offers,
        before.extra_shifts,
    )
    assert undone.wound_down is None
    # A real quit still winds down.
    quit_ = _work(_apply(state, QUIT))
    assert quit_.requests[0].cancelled and quit_.extra_shifts[0].ended


# --- the effect -------------------------------------------------------------------------


def test_the_extra_shifts_effect_gives_them_from_next_month_when_possible() -> None:
    ctx = _ctx()
    params = ExtraShiftsParams()
    held = _with_job(33)
    assert extra_shifts_possible(held, params, ctx)
    given = apply_extra_shifts(held, params, "choice:3", ctx)
    assert _work(given).extra_shifts == (
        ExtraShifts(start_month=34, end_month=36, hours=Decimal(4), offered_month=33),
    )
    assert not extra_shifts_possible(given, params, ctx)
    assert not extra_shifts_possible(_started(33), params, ctx)
    assert not extra_shifts_possible(_with_job(60, "10", start=20), params, ctx)
    assert KERNEL.effects.handlers["extra_shifts"].owner == "work"


# --- the summer job and the previews ------------------------------------------------------


def test_an_hours_offer_that_would_cut_the_summer_job_warns() -> None:
    """June (30) with the summer job taken for July: 28 h → 30 h cuts it to 43 h."""
    summer = SummerJob(month=31, hours=Decimal(120), choice_seq=0)
    state = _with_work(_with_job(30, "28", start=20), summer_jobs=(summer,))
    state = _with_work(state, offers=(_offer(weekly_hours=Decimal(30)),))
    (card,) = _view(state).job.employer_offers
    # The fixture library's `summer.cut`, with July's hours under the offer.
    assert card.summer_warning == "Kortet ned til 43 t av 173 t."
    fewer = _offer(direction="fewer", weekly_hours=Decimal(26))
    (card,) = _view(_with_work(state, offers=(fewer,))).job.employer_offers
    assert card.summer_warning is None


def test_the_cap_full_warning_and_the_warning_on_an_extra_shift_card() -> None:
    """June (30) with the summer job taken: 38 h → 40 h leaves it no room; 28 h with 4 h
    extra cuts it."""
    summer = SummerJob(month=31, hours=Decimal(120), choice_seq=0)
    state = _with_work(_with_job(30, "38", start=20), summer_jobs=(summer,))
    state = _with_work(state, offers=(_offer(weekly_hours=Decimal(40)),))
    (card,) = _view(state).job.employer_offers
    assert card.summer_warning == "Fullt: 173 t."
    extra = _with_work(_with_job(30, "28", start=20), summer_jobs=(summer,))
    extra = _with_work(extra, offers=(_extra_offer(weekly_hours=Decimal(32)),))
    (card,) = _view(extra).job.employer_offers
    assert card.summer_warning is not None
    assert card.summer_warning.startswith("Kortet ned til ")


def test_an_employer_offer_warns_when_free_time_falls_under_50() -> None:
    """August (32): 37.5 h → 39.5 h in September's school month, 100 − 2 × 39.5 = 21."""
    state = _with_job(32, "37.5", start=20)
    state = _with_work(state, offers=(_offer(month=32, weekly_hours=Decimal("39.5")),))
    (card,) = _view(state).job.employer_offers
    assert card.preview.warning is not None
    assert card.preview.warning.startswith("Fritiden blir 21 i september.")


def test_the_view_previews_tax_the_wages_earlier_in_the_year() -> None:
    """At 18 (45) with 90 000 kr paid this year: the hours offer's preview and the extra
    shifts' end preview are taxed on top of it."""
    earlier = (WageRecord(month=44, amount=90_000, paid_twelfths=Decimal(0)),)
    running = ExtraShifts(start_month=45, end_month=47, hours=Decimal(2), offered_month=44)
    state = _with_job(45, "37.5", start=20)
    state = _with_work(
        state,
        wages=earlier,
        offers=(_offer(month=45, weekly_hours=Decimal("39.5")),),
        extra_shifts=(running,),
    )

    def left(weekly: Decimal) -> int:
        wage = monthly_pay(weekly, 46, CONFIG)
        net = wage - year_tax(90_000 + wage, 46, CONFIG)
        return net - round_half_up(Decimal("0.75") * net)

    job = _view(state).job
    (card,) = job.employer_offers
    # The yes: 39.5 h and the 2 h running, capped at the 40 h limit.
    assert card.preview.left == left(Decimal(40))
    assert job.extra_shifts.end_preview.left == left(Decimal("37.5"))
    assert left(Decimal("37.5")) < monthly_pay(Decimal("37.5"), 46, CONFIG) // 4
    # Without the job nothing is paid, so nothing is taxed.
    assert job.current.quit_preview.left == 0


def test_the_offer_preview_is_next_month_with_a_yes_after_tax_and_spending() -> None:
    state = _with_work(_with_job(30), offers=(_offer(),))
    (card,) = _view(state).job.employer_offers
    wage = monthly_pay(Decimal(12), 31, CONFIG)
    assert card.preview.left == wage - round_half_up(Decimal("0.75") * wage)
    count = evenings(free_time(school_hours(31), Decimal(12)), CONFIG)
    assert card.preview.evenings == count


def test_the_previews_charge_the_tax_rule_3_would_charge() -> None:
    """At 18 with 90 000 kr paid this year and no tax yet, a 31 694 kr month is taxed."""
    state = _with_work(
        _started(45),
        wages=(WageRecord(month=44, amount=90_000, paid_twelfths=Decimal(0)),),
    )
    wage = monthly_pay(Decimal("37.5"), 46, CONFIG)
    tax = year_tax(90_000 + wage, 46, CONFIG)
    assert tax > 0 and preview_tax(wage, 45, CONFIG, state) == tax
    net = wage - tax
    assert preview(Decimal("37.5"), 45, CONFIG, "normal", state).left == net - round_half_up(
        Decimal("0.75") * net
    )
    # December's preview is next year's January: its tax starts from 0.
    december = _at(state, 48)
    assert preview_tax(wage, 48, CONFIG, december) == year_tax(wage, 49, CONFIG) == 0


def test_the_sticker_and_the_job_card_count_the_extra_shifts() -> None:
    running = ExtraShifts(start_month=34, end_month=36, hours=Decimal(4), offered_month=33)
    state = _with_work(_with_job(35), extra_shifts=(running,))
    job = _view(state).job
    assert job.sticker == "Jobb 14 t i uka"
    assert job.current.weekly_text == "10 t i uka"
    assert job.current.pay == monthly_pay(Decimal(14), 35, CONFIG)


def test_facts_and_weekly_in_cap_at_the_limit() -> None:
    running = ExtraShifts(start_month=30, end_month=32, hours=Decimal(4), offered_month=29)
    work = _work(_with_work(_with_job(30, "38", start=20), extra_shifts=(running,)))
    assert weekly_in(work, work.jobs[0], 30, CONFIG) == Decimal(40)
    assert weekly_in(work, None, 30, CONFIG) == Decimal(0)
    assert merged_facts(_with_job(30), KERNEL)["has_job"] is True
