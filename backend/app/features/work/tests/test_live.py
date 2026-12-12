"""Living the month plan (Story 6.2, FR-45, FR-53, rule 1, rule 12, worked examples 25 and
26, NFR-7): the `planned_activities` step at continue, invitation activities, the plan's
warnings and «Ble ikke noe av» notes, «Aktivitetene koster» from the after-the-plan copy
and the month summary's «Kveldene i <måned>», row by row of the spec's I/O matrix, on a
test kernel.

The test kernel is `work` and a stub slice with the setup, the life goal, next month's
spending level and the content flags as facts (AD-16). Month 35 is November at 17y10m
(worked example 25's month), month 36 December. Balances are set on the ledger directly,
with parts, so the step can pay from them; work hours are prepared wage records. The
invitation activities and their messages are a library variant, as v1 has them (the
engine fixtures have none, so the seeded draws elsewhere don't move); an invitation's
arrival is prepared in the kernel's `messages` section.
"""

import uuid
from decimal import Decimal
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict

from app.features.work import contrib
from app.features.work.engine.live import apply_planned_activities
from app.features.work.engine.plan import (
    PlaceActivityAction,
    RepeatPlanAction,
    invitation_messages_in,
)
from app.features.work.engine.plan_view import PlanPart
from app.features.work.engine.section import (
    AppliedActivity,
    DroppedActivity,
    MonthInvitations,
    MonthPlan,
    PlannedActivity,
    WageRecord,
    WorkSection,
)
from app.shared.engine.actions import ContinueAction, StartAction
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import Activity, ContentSet, LibraryVersion, Message
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.pipeline import apply, apply_plan
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import ArrivedMessage, MessagesSection
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.view import HUB_SUMMARY, view
from app.shared.engine.wellbeing import WellbeingSection, stored_month
from app.shared.tests.engine_fixtures import (
    ACTIVITIES,
    activity,
    config,
    drawn,
    library,
)

SEED = 21
# The cinema's price as in config v1 (the engine fixtures' events cite the default).
CONFIG = config(price_cinema=143)
NBSP = "\u00a0"
MINUS = "−"
CAFE, GYM, REST = "A-005", "A-006", "A-003"
# v1's ids for the invitation activities the tests use, and their messages.
KINO, ARENA, PIZZA, GAMING = "A-008", "A-010", "A-014", "A-021"
INVITES = {KINO: "M-030", ARENA: "M-032", PIZZA: "M-036", GAMING: "M-053"}
NOVEMBER = 35


def _invitation(id: str, name: str, kind: str, price: str | None, stress: int, social: int):
    return activity(id, name, kind, price, stress, social, availability="invitation")


INVITATION_ACTIVITIES = {
    KINO: _invitation(KINO, "Kino", "culture", "price_cinema", -2, 4),
    ARENA: _invitation(ARENA, "Konsert i en stor arena", "concerts", "price_arena_concert", 0, 8),
    PIZZA: _invitation(PIZZA, "Pizzakveld med venner", "friends", "price_pizza_evening", 0, 5),
    GAMING: _invitation(GAMING, "Gamingkveld hos en venn", "friends", None, -2, 4),
}
SENDERS = {KINO: "ida", ARENA: "emma", PIZZA: "amir", GAMING: "jonas"}


def _invitations_library(**activities: dict[str, Any]) -> LibraryVersion:
    """The engine fixtures' library with the four invitation activities and an invitation
    message for each; `activities` replaces any of them (or a basic one)."""
    base = library(activities={**ACTIVITIES, **INVITATION_ACTIVITIES, **activities})
    messages = {
        message: Message.model_validate(
            {
                "id": message,
                "version": 1,
                "kind": "invitation",
                "sender": SENDERS[id],
                "text": "Bli med?",
                "arrival": drawn(once=False),
                "activity": id,
            }
        )
        for id, message in INVITES.items()
    }
    return base.model_copy(update={"messages": dict(sorted({**base.messages, **messages}.items()))})


def _content(lib: LibraryVersion | None = None) -> ContentSet:
    return ContentSet(configs={"v1": CONFIG}, libraries={"v1": lib or _invitations_library()})


CONTENT = _content()


class Stub(BaseModel):
    """The stub slice's section: the facts other slices provide."""

    model_config = ConfigDict(frozen=True)
    gift_done: bool = True
    flags: frozenset[str] = frozenset()


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("work")
    contrib.contribute(builder)
    builder.add_slice("stub")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("gift_done", 90, lambda state: section(state, Stub).gift_done)
    builder.add_fact("life_goal", 91, lambda state: "save_big")
    builder.add_fact("next_spending_level", 92, lambda state: "normal")
    builder.add_fact("content_flags", 93, lambda state: section(state, Stub).flags)
    return builder.build()


KERNEL = _kernel()


def _started(month: int = NOVEMBER, current: int = 500, savings: int = 0, **stub: Any) -> Any:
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
    state = with_section(state, Stub(**stub))
    core = section(state, GameCore)
    state = with_section(state, core.model_copy(update={"current_month": month}))
    book = section(state, LedgerSection)
    state = with_section(state, book.model_copy(update={"month": month}))
    return _money(state, current, savings)


def _balance(amount: int) -> Balance:
    return Balance(amount=amount, parts={"system:wage": amount} if amount > 0 else {})


def _money(state: Any, current: int, savings: int = 0) -> Any:
    book = section(state, LedgerSection)
    update = {"current": _balance(current), "savings": _balance(savings)}
    return with_section(state, book.model_copy(update=update))


def _work(state: Any) -> WorkSection:
    return section(state, WorkSection)


def _planned(state: Any, *placed: tuple[str, int], month: int | None = None) -> Any:
    """The month's plan with `placed` (activity, cost) on evenings 1, 2, …"""
    month = month or section(state, GameCore).current_month
    plan = MonthPlan(
        month=month,
        placed=tuple(
            PlannedActivity(slot=slot, activity=id, version=1, cost=cost)
            for slot, (id, cost) in enumerate(placed, start=1)
        ),
    )
    plans = tuple(p for p in _work(state).plans if p.month != month)
    return with_section(state, _work(state).model_copy(update={"plans": (*plans, plan)}))


def _invited(state: Any, *activities: str, month: int | None = None) -> Any:
    """The invitations for `activities` arrived in `month` (the open month by default)."""
    month = month or section(state, GameCore).current_month
    stored = section(state, MessagesSection)
    arrived = [ArrivedMessage(id=INVITES[id], version=1, month=month) for id in activities]
    return with_section(state, stored.model_copy(update={"arrived": [*stored.arrived, *arrived]}))


def _hours(state: Any, weekly: str) -> Any:
    month = section(state, GameCore).current_month
    record = WageRecord(month=month, amount=1, paid_twelfths=Decimal(weekly) * 52)
    return with_section(state, _work(state).model_copy(update={"wages": (record,)}))


def _continue(state: Any, content: ContentSet = CONTENT) -> Any:
    version = section(state, GameCore).plan_version
    return apply(
        state, ContinueAction(type="continue", plan_version=version), content, SEED, KERNEL
    )


def _plan_of(state: Any, month: int) -> MonthPlan:
    return next(p for p in _work(state).plans if p.month == month)


def _records(state: Any) -> list[tuple[str, str, int, int, int]]:
    return [
        (r.kind, r.event_id, r.option, r.stress, r.social)
        for r in section(state, ChoicesSection).records
    ]


def _view(state: Any, content: ContentSet = CONTENT) -> Any:
    return view(state, content, KERNEL, nickname="Ola", start_versions=("v1", "v1"))


def _plan(state: Any, content: ContentSet = CONTENT) -> PlanPart:
    part = _view(state, content).plan
    assert part is not None
    return part


def _closed_activities(state: Any) -> int:
    closed = section(state, LedgerSection).closed[-1]
    return closed.totals["out"]["activities"]


def kr(text: str) -> str:
    """The engine's kroner: a no-break space before «kr» and U+2212 for the minus."""
    return text.replace(" kr", f"{NBSP}kr").replace("-", MINUS)


# --- applied (worked example 25) -----------------------------------------------------------------


def test_the_planned_activities_are_paid_and_recorded_in_evening_order() -> None:
    """Worked example 25: 2 364 kr, the arena concert (750), the pizza evening (169) and a
    rest night (0): 1 445 kr left, three `activity` records, 919 kr of activities."""
    state = _invited(_started(current=2364), ARENA, PIZZA)
    state = _planned(state, (ARENA, 750), (PIZZA, 169), (REST, 0))
    after = _continue(state)
    assert section(after, LedgerSection).current.amount == 1445
    assert _records(after) == [
        ("activity", ARENA, 1, 0, 8),
        ("activity", PIZZA, 2, 0, 5),
        ("activity", REST, 3, -5, 0),
    ]
    plan = _plan_of(after, NOVEMBER)
    assert plan.applied == (
        AppliedActivity(slot=1, activity=ARENA, version=1, cost=750, choice_seq=1),
        AppliedActivity(slot=2, activity=PIZZA, version=1, cost=169, choice_seq=2),
        AppliedActivity(slot=3, activity=REST, version=1, cost=0, choice_seq=3),
    )
    assert plan.dropped == ()
    assert _closed_activities(after) == 919
    assert section(after, GameCore).current_month == NOVEMBER + 1


def test_the_years_activity_spend_counts_the_applied_ones_by_kind_until_the_year_ends() -> None:
    """Story 9.5, worked example 25: the fact `activity_spend_this_year` is 750 kr of
    concerts and 169 kr with friends once November is lived (the rest night is free and
    not listed), nothing while it is only planned, and nothing in January of the next
    year."""
    state = _invited(_started(current=2364), ARENA, PIZZA)
    state = _planned(state, (ARENA, 750), (PIZZA, 169), (REST, 0))
    assert merged_facts(state, KERNEL)["activity_spend_this_year"] == ()
    december = _continue(state)
    spent = (("concerts", 750), ("friends", 169))
    assert merged_facts(december, KERNEL)["activity_spend_this_year"] == spent
    january = _continue(december)
    assert section(january, GameCore).current_month == NOVEMBER + 2
    assert merged_facts(january, KERNEL)["activity_spend_this_year"] == ()


def test_decembers_activity_spend_stays_in_decembers_year() -> None:
    """Story 9.5 (decided 2026-12-12): December's plan is booked as January opens, but it
    belongs to December's year, so the new year's figure starts empty; January's own
    activities count once January is lived."""
    december = 36
    state = _invited(_started(month=december, current=2000), ARENA)
    state = _planned(state, (ARENA, 750))
    january = _continue(state)
    assert section(january, GameCore).current_month == december + 1
    assert _plan_of(january, december).applied
    assert merged_facts(january, KERNEL)["activity_spend_this_year"] == ()
    january = _planned(_invited(january, PIZZA), (PIZZA, 169))
    february = _continue(january)
    assert merged_facts(february, KERNEL)["activity_spend_this_year"] == (("friends", 169),)


def test_the_last_decembers_activity_spend_counts_once_the_life_is_complete() -> None:
    """Story 9.5 (decided 2026-12-12): continuing from month 60 books its plan and completes
    the life on month 60, so the year's figure then includes December's activities."""
    state = _invited(_started(month=60, current=2000), ARENA)
    state = _planned(state, (ARENA, 750))
    assert merged_facts(state, KERNEL)["activity_spend_this_year"] == ()
    done = _continue(state)
    core = section(done, GameCore)
    assert (core.status, core.current_month) == ("completed", 60)
    assert merged_facts(done, KERNEL)["activity_spend_this_year"] == (("concerts", 750),)


def test_january_has_last_years_whole_activity_spend_with_december() -> None:
    """Story 9.5 (decided 2026-12-12): December never shows in its own year's figure, so
    January carries last year's whole spend, December's 750 kr and November's 169 kr; the
    next month has none."""
    november = _planned(_invited(_started(current=5000), PIZZA), (PIZZA, 169))
    assert merged_facts(november, KERNEL)["activity_spend_last_year"] is None
    december = _planned(_invited(_continue(november), ARENA), (ARENA, 750))
    assert merged_facts(december, KERNEL)["activity_spend_last_year"] is None
    january = _continue(december)
    assert section(january, GameCore).current_month == 37
    assert merged_facts(january, KERNEL)["activity_spend_last_year"] == 750 + 169
    february = _continue(january)
    assert merged_facts(february, KERNEL)["activity_spend_last_year"] is None


def test_january_with_no_spend_last_year_and_the_first_month_have_no_line() -> None:
    assert merged_facts(_started(month=1), KERNEL)["activity_spend_last_year"] is None
    december = _planned(_started(month=36, current=1000), (REST, 0))
    january = _continue(december)
    assert section(january, GameCore).current_month == 37
    assert merged_facts(january, KERNEL)["activity_spend_last_year"] is None


def test_each_payment_is_booked_under_its_records_cause_on_the_choice_row() -> None:
    state = _invited(_started(current=200, savings=1000), ARENA)
    state = _planned(state, (ARENA, 750), (REST, 0))
    copy = apply_plan(state, CONTENT, KERNEL)
    entries = section(copy, LedgerSection).entries
    paid = [(e.flow_class, e.part, e.amount, e.cause) for e in entries if e.part == "activities"]
    assert paid == [("out", "activities", 750, "choice:1")]
    # Savings covered what the current account lacked (FR-45's choice row).
    book = section(copy, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (0, 450)
    # A free activity books nothing.
    assert [e for e in entries if e.cause == "choice:2"] == []


# --- dropped --------------------------------------------------------------------------------------


def test_one_that_cant_be_paid_is_dropped_with_what_was_missing_and_the_next_one_paid() -> None:
    """Worked example 25 b: 364 kr, the concert (750) then the pizza evening (169): the
    concert is dropped (386 kr missing), the evening paid, 195 kr left."""
    state = _invited(_started(current=364), ARENA, PIZZA)
    state = _planned(state, (ARENA, 750), (PIZZA, 169))
    after = _continue(state)
    assert section(after, LedgerSection).current.amount == 195
    plan = _plan_of(after, NOVEMBER)
    assert plan.dropped == (
        DroppedActivity(slot=1, activity=ARENA, version=1, reason="missing", missing=386),
    )
    assert [item.activity for item in plan.applied] == [PIZZA]
    assert _records(after) == [("activity", PIZZA, 2, 0, 5)]
    notes = _plan(after).dropped
    assert [(n.activity, n.title, n.label, n.text) for n in notes] == [
        (
            ARENA,
            "Konsert i en stor arena",
            "Ble ikke noe av",
            kr("Konsert i en stor arena ble ikke noe av. Du manglet 386 kr da november var over."),
        )
    ]


def test_one_whose_flag_was_cleared_is_dropped_as_not_available_with_no_money_or_record() -> None:
    needs_flag = {**ACTIVITIES[CAFE], "requires_flags": ["lent_money"]}
    content = _content(_invitations_library(**{CAFE: needs_flag}))
    state = _planned(_started(current=500, flags=frozenset({"lent_money"})), (CAFE, 129))
    assert _plan(state, content).evenings[0].warning is None
    cleared = with_section(state, Stub(flags=frozenset()))
    assert _plan(cleared, content).evenings[0].warning == "Blir ikke noe av: kan ikke gjøres nå."
    after = _continue(cleared, content)
    assert section(after, LedgerSection).current.amount == 500
    assert section(after, ChoicesSection).records == []
    assert _plan_of(after, NOVEMBER).dropped == (
        DroppedActivity(slot=1, activity=CAFE, version=1, reason="not_available"),
    )
    assert _plan(after, content).dropped[0].text == (
        "Kafé med en venn ble ikke noe av. Den kunne ikke gjøres da november var over."
    )


def test_an_invitation_activity_is_dropped_in_a_month_its_invitation_didnt_arrive() -> None:
    """The invitation arrived last month: the activity placed now isn't available."""
    state = _invited(_started(current=1000), KINO, month=NOVEMBER - 1)
    after = _continue(_planned(state, (KINO, 143)))
    assert _plan_of(after, NOVEMBER).dropped[0].reason == "not_available"
    assert section(after, LedgerSection).current.amount == 1000


def test_an_activity_placed_at_another_version_is_dropped() -> None:
    state = _started(current=1000)
    plan = MonthPlan(
        month=NOVEMBER, placed=(PlannedActivity(slot=1, activity=CAFE, version=2, cost=129),)
    )
    state = with_section(state, _work(state).model_copy(update={"plans": (plan,)}))
    after = _continue(state)
    assert _plan_of(after, NOVEMBER).dropped[0].reason == "not_available"


def test_a_month_with_nothing_planned_is_left_as_it_is() -> None:
    state = _started()
    ctx = KernelContext(
        content=CONTENT.libraries["v1"],
        config=CONFIG,
        facts=merged_facts(state, KERNEL),
        draws=Draws(SEED),
    )
    assert apply_planned_activities(state, ctx, NOVEMBER) is state


def test_a_dropped_activity_never_refuses_continue() -> None:
    """NFR-7: a drop is a note, not a refusal; continue goes on at 0 kr."""
    state = _planned(_started(current=0), (CAFE, 129), (GYM, 349))
    after = _continue(state)
    assert section(after, GameCore).current_month == NOVEMBER + 1
    assert [d.reason for d in _plan_of(after, NOVEMBER).dropped] == ["missing", "missing"]


# --- wellbeing (worked example 26) ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("third", "cost", "month_parts", "score", "arena_social"),
    [(REST, 0, (20, 68), 74, 8), (GAMING, 0, (23, 70), 73, 7)],
)
def test_the_activities_count_in_rule_12_for_their_month_only(
    third: str, cost: int, month_parts: tuple[int, int], score: int, arena_social: int
) -> None:
    """Worked example 26 a and b: stress 30 and social 55 at the start, 14 h a week (free
    time 72), weights 40/30/30. The month's stress and social include the capped
    activities; the usual values that carry over (25 and 55) don't."""
    state = _hours(_invited(_started(current=5000), ARENA, PIZZA, GAMING), "14")
    state = with_section(state, WellbeingSection(stress=30, social=55))
    after = _continue(_planned(state, (ARENA, 750), (PIZZA, 169), (third, cost)))
    stored = stored_month(after, NOVEMBER)
    assert stored is not None
    assert (stored.stress, stored.social, stored.free_time, stored.score) == (
        *month_parts,
        72,
        score,
    )
    own = section(after, WellbeingSection)
    assert (own.stress, own.social) == (25, 55)
    # Each activity's effect goes to its own cause's totals (FR-42): in b the social
    # effects (8, 5, 4 = 17) pass only the cap of 15, so each gets its share (7, 4, 4).
    assert own.choice_totals["choice:1"].social == arena_social
    assert own.choice_totals["choice:3"].stress == (-5 if third == REST else -2)


def test_with_no_activities_the_month_is_the_usual_one() -> None:
    state = _hours(_started(current=5000), "14")
    after = _continue(with_section(state, WellbeingSection(stress=30, social=55)))
    stored = stored_month(after, NOVEMBER)
    assert stored is not None
    assert (stored.stress, stored.social, stored.score) == (25, 55, 68)


# --- invitations ----------------------------------------------------------------------------------


def _place(state: Any, activity: str) -> Any:
    action = PlaceActivityAction(
        type="place_activity",
        activity=activity,
        plan_version=section(state, GameCore).plan_version,
    )
    return apply(state, action, CONTENT, SEED, KERNEL)


def test_an_invited_activity_can_be_placed_in_its_month_only() -> None:
    state = _invited(_started(current=1000), KINO)
    placed = _place(state, KINO)
    assert [p.activity for p in _plan_of(placed, NOVEMBER).placed] == [KINO]
    shown = next(a for a in _plan(state).activities if a.id == KINO)
    assert (shown.invitation, shown.meta) == (
        "Invitasjon fra Ida",
        kr("-143 kr · Sosialt +4 · Stress -2"),
    )
    # The basic ones carry no invitation line.
    assert next(a for a in _plan(state).activities if a.id == CAFE).invitation is None
    # Next month the invitation is over: refused, and no longer listed.
    later = with_section(
        state, section(state, GameCore).model_copy(update={"current_month": NOVEMBER + 1})
    )
    with pytest.raises(ActionRefused) as refused:
        _place(later, KINO)
    assert refused.value.code == "invalid_option"
    assert KINO not in [a.id for a in _plan(later).activities]


@pytest.mark.parametrize(("again", "placed"), [(False, []), (True, [KINO])])
def test_a_repeat_places_an_invitation_activity_only_when_invited_again(
    again: bool, placed: list[str]
) -> None:
    """«Samme kvelder» from December (month 36, Kino by Ida's invitation) into January of the
    next game year: without a new invitation Kino is listed `not_available`; with the same
    invitation arrived again this month it is placed (the café beside it either way)."""
    december, january = 36, 37
    state = _invited(_started(january, current=1000), KINO, month=december)
    state = _planned(state, (KINO, 143), (CAFE, 129), month=december)
    if again:
        state = _invited(state, KINO)
    action = RepeatPlanAction(
        type="repeat_plan", plan_version=section(state, GameCore).plan_version
    )
    after = apply(state, action, CONTENT, SEED, KERNEL)
    plan = _plan_of(after, january)
    assert [p.activity for p in plan.placed] == [*placed, CAFE]
    assert [(n.activity, n.reason) for n in plan.not_placed] == (
        [] if again else [(KINO, "not_available")]
    )


def test_an_activity_with_no_invitation_is_refused_and_not_listed() -> None:
    state = _started(current=1000)
    with pytest.raises(ActionRefused) as refused:
        _place(state, KINO)
    assert refused.value.code == "invalid_option"
    assert {a.id for a in _plan(state).activities} == set(ACTIVITIES)


def test_an_invitation_keeps_its_age_rule() -> None:
    """A club-concert-like invitation from 18: at 17y10m it isn't available even invited."""
    adult = _invitation(KINO, "Klubbkonsert", "concerts", "price_cinema", 0, 8)
    adult["age"] = {"from": "18y0m", "to": "19y11m"}
    lib = _invitations_library(**{KINO: adult})
    # The message's age range must lie inside the activity's for the content check; the
    # engine reads only the activity's here.
    state = _invited(_started(current=1000), KINO)
    assert KINO not in [a.id for a in _plan(state, _content(lib)).activities]
    assert Activity.model_validate(adult).availability == "invitation"


# --- the view: warnings, the total and the month summary -----------------------------------------


def test_the_total_is_what_the_copy_pays_and_a_dropped_evening_warns() -> None:
    """PR #379 fix: the gym (349) on evening 1 no longer fits 200 kr; the café (129) does.
    «Aktivitetene koster» is the café alone and evening 1 says why it won't happen."""
    state = _planned(_started(current=200), (GYM, 349), (CAFE, 129))
    part = _plan(state)
    assert (part.total, part.total_text) == (129, kr("129 kr"))
    assert part.evenings[0].warning == kr("Blir ikke noe av: mangler 149 kr.")
    assert part.evenings[1].warning is None
    # The stored state isn't touched by the copy.
    assert section(state, LedgerSection).current.amount == 200
    assert section(state, ChoicesSection).records == []


def test_the_month_summary_lists_last_months_evenings() -> None:
    state = _invited(_started(current=2364), ARENA, PIZZA)
    after = _continue(_planned(state, (ARENA, 750), (PIZZA, 169), (REST, 0)))
    rows = [row for row in _view(after).hub.month_summary if row.id == "work.evenings"]
    assert [(r.title, r.amount, r.amount_text, r.meta, r.key) for r in rows] == [
        (
            "Kveldene i november",
            -919,
            kr("-919 kr"),
            kr("Konsert i en stor arena -750 kr · Pizzakveld med venner -169 kr · ")
            + "Slappe av hjemme gratis",
            "out",
        )
    ]


def test_the_month_summary_says_gratis_and_is_absent_with_nothing_applied() -> None:
    free = _continue(_planned(_started(current=0), (REST, 0)))
    row = next(r for r in _view(free).hub.month_summary if r.id == "work.evenings")
    assert (row.amount, row.amount_text, row.meta) == (0, "Gratis", "Slappe av hjemme gratis")
    nothing = _continue(_planned(_started(current=0), (CAFE, 129)))
    assert [r for r in _view(nothing).hub.month_summary if r.id == "work.evenings"] == []
    assert [
        r for r in _view(_continue(_started())).hub.month_summary if r.id == "work.evenings"
    ] == []


def test_the_month_summary_row_is_built_in_its_slot() -> None:
    state = _continue(_planned(_started(current=500), (CAFE, 129)))
    shown = _view(state)
    assert [r.id for r in shown.hub.month_summary] == ["work.evenings"]
    assert HUB_SUMMARY == "hub_summary"


# --- month 60 -----------------------------------------------------------------------------------


def test_a_drop_in_month_60_completes_the_life_and_is_listed() -> None:
    state = _planned(_started(60, current=100), (CAFE, 129), (REST, 0))
    after = _continue(state)
    assert section(after, GameCore).status == "completed"
    plan = _plan_of(after, 60)
    assert [(d.activity, d.reason, d.missing) for d in plan.dropped] == [(CAFE, "missing", 29)]
    part = _plan(after)
    assert [n.text for n in part.dropped] == [
        kr("Kafé med en venn ble ikke noe av. Du manglet 29 kr da desember var over.")
    ]
    # Month 60's evenings: what it applied, not a new plan, and no «Blir ikke noe av» in
    # the future tense for a month already lived (review of #389).
    assert part.total == 0
    assert [e.warning for e in part.evenings[:2]] == [None, None]
    row = next(r for r in _view(after).hub.month_summary if r.id == "work.evenings")
    assert (row.title, row.amount_text) == ("Kveldene i desember", "Gratis")


def test_month_1_has_no_notes_and_an_ended_life_keeps_last_months() -> None:
    """Review of #389: a life ended early looks back on the month before the one it ended
    in, as an active life does."""
    assert _plan(_started(1)).dropped == []
    state = _continue(_planned(_started(current=0), (CAFE, 129)))
    ended = with_section(state, section(state, GameCore).model_copy(update={"status": "ended"}))
    assert [n.activity for n in _plan(ended).dropped] == [CAFE]


# --- the invitation counts for the playtest record (#299, FR-50's CM-4) -------------------------


def test_a_lived_months_invitations_and_those_applied_are_stored_and_summed_as_facts() -> None:
    """The spec's row: Kino and the arena concert invited in November, Kino placed and
    lived (2 received, 1 applied); the pizza evening invited in December, with no plan
    (1 received, 0 applied): 3 and 1 once both months have ended."""
    state = _invited(_started(current=1000), KINO, ARENA)
    after = _continue(_planned(state, (KINO, 143)))
    assert _work(after).invitations == (MonthInvitations(month=NOVEMBER, received=2, applied=1),)
    facts = merged_facts(after, KERNEL)
    assert (facts["invitations_received"], facts["invitations_applied"]) == (2, 1)

    december = NOVEMBER + 1
    invited = _invited(after, PIZZA)
    # The seed draws no invitation of its own in December: the pizza evening is the one.
    assert [m.id for m in invitation_messages_in(invited, CONTENT.libraries["v1"], december)] == [
        INVITES[PIZZA]
    ]
    # Until December has ended, it isn't counted.
    assert merged_facts(invited, KERNEL)["invitations_received"] == 2
    lived = _continue(invited)
    assert _work(lived).invitations == (
        MonthInvitations(month=NOVEMBER, received=2, applied=1),
        MonthInvitations(month=december, received=1, applied=0),
    )
    facts = merged_facts(lived, KERNEL)
    assert (facts["invitations_received"], facts["invitations_applied"]) == (3, 1)


def test_a_dropped_invitation_activity_was_received_but_not_applied() -> None:
    """Worked example 25 b: the concert is dropped for want of money, the pizza evening lived."""
    state = _invited(_started(current=364), ARENA, PIZZA)
    after = _continue(_planned(state, (ARENA, 750), (PIZZA, 169)))
    assert _work(after).invitations == (MonthInvitations(month=NOVEMBER, received=2, applied=1),)


def test_a_month_with_invitations_and_no_plan_counts_and_one_with_none_stores_nothing() -> None:
    invited = _continue(_invited(_started(current=1000), PIZZA))
    assert _work(invited).invitations == (MonthInvitations(month=NOVEMBER, received=1, applied=0),)
    assert _work(_continue(_started(current=1000))).invitations == ()
    # A state from before #299 has none: both facts are 0.
    facts = merged_facts(_started(), KERNEL)
    assert (facts["invitations_received"], facts["invitations_applied"]) == (0, 0)
