"""The month loop's kernel parts (AD-4, AD-8, AD-16, AD-21; Story 2.6) on stub kernels.

The `life` slice's guard and proposer, and the matrix over its real kernel, are tested
in `features/life/tests/test_month.py`; the real kernel's golden listing in
`backend/tests/test_kernel.py`.
"""

import dataclasses
import uuid
from typing import Any, Literal

import pytest
from pydantic import BaseModel, ConfigDict

from app.shared.engine.actions import ActionModel, ContinueAction, StartAction
from app.shared.engine.causes import cause_link_errors
from app.shared.engine.choices import record_choice
from app.shared.engine.content_model import Event
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws, DrawStore, selection_key, store_key
from app.shared.engine.facts import (
    DERIVED_FLAGS,
    FACTS,
    default_facts,
    event_flags_set,
    merged_facts,
)
from app.shared.engine.kernel import MONTH_SLOTS, Kernel, KernelBuilder, KernelError
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.pipeline import apply, apply_plan
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.selection import (
    SelectionError,
    SelectionSection,
    StoredItem,
    eligible_events,
    event_eligible,
    is_active_month,
    select_month,
)
from app.shared.engine.state import LAST_MONTH, GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.engine.wellbeing import MonthWellbeing, PartTotals, WellbeingSection
from app.shared.tests.engine_fixtures import REGULAR_EVENTS, content_set

SEED = 99
START = StartAction(type="start", life_goal="debt_free", library_version="v1")


class Steps(BaseModel):
    """A stub slice's section: the months each of its month steps ran in."""

    model_config = ConfigDict(frozen=True)
    ran: list[str] = []


class Other(BaseModel):
    model_config = ConfigDict(frozen=True)
    count: int = 0


def _record(name: str) -> Any:
    def run(state: Any, ctx: KernelContext, month: int) -> Any:
        steps = section(state, Steps)
        return with_section(state, Steps(ran=[*steps.ran, f"{name}:{month}"]))

    run.__qualname__ = f"record_{name}"
    return run


def _write_other(state: Any, ctx: KernelContext, month: int) -> Any:
    return with_section(state, Other(count=month))


def _kernel(register: Any = None) -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("steps")
    builder.add_state_section("steps", Steps, 15)
    if register is not None:
        register(builder)
    builder.add_slice("other")
    builder.add_state_section("other", Other, 20)
    return builder.build()


def _started(kernel: Kernel) -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    return apply(state, START, content_set(), SEED, kernel)


def _continue(kernel: Kernel, state: Any) -> Any:
    version = section(state, GameCore).plan_version
    return apply(
        state, ContinueAction(type="continue", plan_version=version), content_set(), SEED, kernel
    )


def _at_month(kernel: Kernel, state: Any, month: int) -> Any:
    while section(state, GameCore).current_month < month:
        state = _continue(kernel, state)
    return state


# --- facts (AD-16) -------------------------------------------------------------------------


def test_every_fact_has_its_declared_default() -> None:
    defaults = default_facts()
    assert defaults["owns_moped"] is False
    assert defaults["experience_bought"] is False
    assert defaults["steady_monthly_wage"] is None
    assert defaults["life_goal"] is None
    assert defaults["fixed_costs"] == 0
    for flag in DERIVED_FLAGS:
        assert FACTS[flag].type_name == "bool"
        assert defaults[flag] is False


def test_a_fact_with_no_provider_takes_its_default() -> None:
    kernel = _kernel()
    assert merged_facts(_started(kernel), kernel) == default_facts()


def test_a_stub_provider_in_a_test_kernel_replaces_the_default() -> None:
    kernel = _kernel(lambda b: b.add_fact("owns_moped", 10, lambda state: True))
    facts = merged_facts(_started(kernel), kernel)
    assert facts["owns_moped"] is True
    assert facts["has_car_licence"] is False


# --- registrations -------------------------------------------------------------------------


def _guard_refuses(state: Any, ctx: KernelContext) -> str | None:
    return "not yet"


def _guard_lets_go(state: Any, ctx: KernelContext) -> str | None:
    return None


def _propose_none(state: Any, ctx: KernelContext, month: int) -> list[StoredItem]:
    return []


@pytest.mark.parametrize(
    ("register", "message"),
    [
        (
            lambda b: b.add_month_step("payday", 10, _record("x")),
            "month-step slot 'payday' isn't one the kernel defines",
        ),
        (
            lambda b: b.add_month_step("selection", 10, _record("x")),
            "month-step slot 'selection' isn't one the kernel defines",
        ),
        (
            lambda b: (
                b.add_month_step("income", 10, _record("a")),
                b.add_month_step("income", 10, _record("b")),
            ),
            "two month-step slot 'income' registrations have order 10",
        ),
        (
            lambda b: (
                b.add_continue_guard(5, _guard_lets_go),
                b.add_continue_guard(5, _guard_lets_go),
            ),
            "two continue guard registrations have order 5",
        ),
        (
            lambda b: b.add_selection_proposer("offer", 10, _propose_none),
            "selection proposer kind 'offer' isn't known",
        ),
        (
            lambda b: (
                b.add_selection_proposer("event", 10, _propose_none),
                b.add_selection_proposer("event", 10, _propose_none),
            ),
            "two selection proposer 'event' registrations have order 10",
        ),
        (
            lambda b: (b.add_fact("gift_done", 1, bool), b.add_fact("gift_done", 2, bool)),
            "fact 'gift_done' has two providers",
        ),
        (lambda b: b.add_fact("owns_rocket", 1, bool), "isn't declared"),
    ],
)
def test_build_refuses_a_bad_month_loop_registration(register: Any, message: str) -> None:
    builder = KernelBuilder()
    builder.add_slice("stub")
    with pytest.raises(KernelError, match=message):
        register(builder)
        builder.build()


def test_month_loop_registrations_need_a_slice() -> None:
    for register in (
        lambda b: b.add_month_step("income", 1, _record("x")),
        lambda b: b.add_continue_guard(1, _guard_lets_go),
        lambda b: b.add_selection_proposer("event", 1, _propose_none),
    ):
        with pytest.raises(KernelError):
            register(KernelBuilder())


def test_the_same_order_in_two_slots_is_allowed_and_listed_per_slot() -> None:
    kernel = _kernel(
        lambda b: (
            b.add_month_step("tax", 10, _record("tax")),
            b.add_month_step("income", 10, _record("income")),
        )
    )
    assert [(s.slot, s.order) for s in kernel.month_steps] == [("income", 10), ("tax", 10)]
    lines = kernel.order_lines()
    income = lines.index("month open slot income")
    assert lines[income + 1].startswith("month_step income order=10 owner=steps ")
    assert set(MONTH_SLOTS) == {
        line.split()[-1] for line in lines if line.startswith("month ") and " slot " in line
    }


def test_the_kernel_members_start_continue_and_end_early_have_no_next_month_effect() -> None:
    kernel = _kernel()
    assert {(a.type, a.owner, a.starts_next_month) for a in kernel.actions} == {
        ("continue", "kernel", False),
        ("end_early", "kernel", False),
        ("start", "kernel", False),
    }


# --- the month loop -------------------------------------------------------------------------


def test_continue_runs_the_slots_in_spine_order_with_their_months() -> None:
    def register(b: KernelBuilder) -> None:
        for slot in MONTH_SLOTS:
            b.add_month_step(slot, 10, _record(slot))

    kernel = _kernel(register)
    state = _continue(kernel, _started(kernel))
    assert section(state, Steps).ran == [
        "planned_activities:1",
        "income:2",
        "tax:2",
        "fixed_costs:2",
        "everyday_costs:2",
        "unexpected_expense:2",
        "debt:2",
        "savings_interest:2",
        "crisis_recheck:2",
    ]


def test_the_december_slot_runs_in_december_only() -> None:
    kernel = _kernel(lambda b: b.add_month_step("december_bsu", 10, _record("bsu")))
    state = _at_month(kernel, _started(kernel), 25)
    assert section(state, Steps).ran == ["bsu:12", "bsu:24"]


def test_a_month_step_that_writes_another_slices_section_is_refused() -> None:
    kernel = _kernel(lambda b: b.add_month_step("income", 10, _write_other))
    with pytest.raises(KernelError, match="changed the section 'other' owned by 'other'"):
        _continue(kernel, _started(kernel))


def test_a_month_step_that_refuses_is_a_kernel_error_not_a_turn_refusal() -> None:
    def refuse(state: Any, ctx: KernelContext, month: int) -> Any:
        raise ActionRefused("cannot_continue", reason="stub")

    kernel = _kernel(lambda b: b.add_month_step("income", 10, refuse))
    with pytest.raises(KernelError, match="the income step of 'steps' refused"):
        _continue(kernel, _started(kernel))


def test_each_month_step_reads_facts_of_the_state_the_steps_before_it_left() -> None:
    # AD-21: a fresh context per step. `income` writes the section that the fact reads;
    # `tax`, later in the same phase, must see the fact change in the same continue.
    def tax(state: Any, ctx: KernelContext, month: int) -> Any:
        steps = section(state, Steps)
        return with_section(state, Steps(ran=[*steps.ran, f"tax saw {ctx.facts['owns_moped']}"]))

    def register(b: KernelBuilder) -> None:
        b.add_month_step("income", 10, _record("income"))
        b.add_month_step("tax", 10, tax)
        b.add_fact("owns_moped", 10, lambda state: bool(section(state, Steps).ran))

    kernel = _kernel(register)
    state = _continue(kernel, _started(kernel))
    assert section(state, Steps).ran == ["income:2", "tax saw True"]


def test_after_month_60_the_after_last_slot_runs_with_month_60_and_the_life_completes() -> None:
    kernel = _kernel(lambda b: b.add_month_step("ending", 10, _record("ending")))
    state = _at_month(kernel, _started(kernel), LAST_MONTH)
    assert section(state, Steps).ran == []
    state = _continue(kernel, state)
    core = section(state, GameCore)
    assert (core.status, core.current_month) == ("completed", LAST_MONTH)
    assert section(state, Steps).ran == [f"ending:{LAST_MONTH}"]
    with pytest.raises(ActionRefused) as refused:
        _continue(kernel, state)
    assert refused.value.code == "game_ended"


# --- the wellbeing step (rule 12, Story 2.7) ---------------------------------------------------


def _goal(b: KernelBuilder) -> None:
    b.add_fact("life_goal", 10, lambda state: "save_big")


def test_the_wellbeing_step_runs_after_the_planned_activities_and_before_the_close() -> None:
    def activities(state: Any, ctx: KernelContext, month: int) -> Any:
        # Nothing of month 1 is stored yet when the planned activities run.
        assert section(state, WellbeingSection).months == []
        return _record("activities")(state, ctx, month)

    def register(b: KernelBuilder) -> None:
        _goal(b)
        b.add_month_step("planned_activities", 10, activities)

    kernel = _kernel(register)
    state = _continue(kernel, _started(kernel))
    assert [m.month for m in section(state, WellbeingSection).months] == [1]
    assert section(state, LedgerSection).closed[-1].month == 1


def test_continue_applies_the_months_choice_once_and_stores_the_month() -> None:
    # Month 4 from 20/60, an option of stress +3 and social −5: 23, then the fall (a choice
    # is no rise), so the usual stress is 20 and social life 55.
    kernel = _kernel(_goal)
    state = _at_month(kernel, _started(kernel), 4)
    state, seq = record_choice(
        state, month=4, event_id="E-001", event_version=1, option=0, stress=3, social=-5
    )
    state = _continue(kernel, state)
    own = section(state, WellbeingSection)
    assert (own.stress, own.social) == (20, 55)
    assert [m.month for m in own.months] == [1, 2, 3, 4]
    assert own.months[-1] == MonthWellbeing(month=4, stress=20, free_time=100, social=55, score=79)
    assert own.choice_totals == {f"choice:{seq}": PartTotals(stress=3, social=-5)}
    assert cause_link_errors(state) == []
    # Month 5 starts from the stored usual values, and the choice isn't applied again.
    state = _continue(kernel, state)
    assert section(state, WellbeingSection).months[-1].social == 55


def test_after_month_60_its_figures_are_stored_once() -> None:
    kernel = _kernel(_goal)
    state = _continue(kernel, _at_month(kernel, _started(kernel), LAST_MONTH))
    months = section(state, WellbeingSection).months
    assert [m.month for m in months] == list(range(1, LAST_MONTH + 1))
    # Out of school from month 55 (rule 11): free time 100 with no work.
    assert months[-1] == MonthWellbeing(
        month=LAST_MONTH, stress=20, free_time=100, social=60, score=80
    )


def test_with_no_life_goal_the_wellbeing_step_stores_nothing() -> None:
    kernel = _kernel()
    state = _continue(kernel, _started(kernel))
    assert section(state, WellbeingSection) == WellbeingSection()


def _guard_refuses_second(state: Any, ctx: KernelContext) -> str | None:
    return "second"


def _guard_refuses_first(state: Any, ctx: KernelContext) -> str | None:
    return "first"


def test_the_first_guard_that_refuses_gives_cannot_continue_and_changes_nothing() -> None:
    # Registered out of order: the lower order runs first and its reason wins.
    kernel = _kernel(
        lambda b: (
            b.add_continue_guard(30, _guard_refuses_second),
            b.add_continue_guard(10, _guard_lets_go),
            b.add_continue_guard(20, _guard_refuses_first),
        )
    )
    state = _started(kernel)
    before = state.model_dump()
    with pytest.raises(ActionRefused) as refused:
        _continue(kernel, state)
    assert (refused.value.code, refused.value.reason) == ("cannot_continue", "first")
    assert state.model_dump() == before


def test_plan_changed_comes_before_the_guards() -> None:
    kernel = _kernel(lambda b: b.add_continue_guard(10, _guard_refuses))
    action = ContinueAction(type="continue", plan_version=2)
    with pytest.raises(ActionRefused) as refused:
        apply(_started(kernel), action, content_set(), SEED, kernel)
    assert refused.value.code == "plan_changed"


# --- month 60 and actions that start next month (FR-49) ---------------------------------------


class _Plan(ActionModel):
    type: Literal["plan_stub"]


def _plan(state: Any, action: _Plan, ctx: KernelContext) -> Any:
    return state


def test_in_month_60_the_view_lists_the_actions_that_start_next_month() -> None:
    def register(b: KernelBuilder) -> None:
        b.add_action(_Plan, _plan, starts_next_month=True)

    kernel = _kernel(register)
    assert kernel.next_month_actions == ("plan_stub",)
    assert "action plan_stub owner=steps starts_next_month " in " ".join(kernel.order_lines()) + " "
    state = _at_month(kernel, _started(kernel), LAST_MONTH - 1)
    shown = view(state, content_set(), kernel, nickname="Ola", start_versions=None)
    assert shown.no_effect_actions == []
    state = _continue(kernel, state)
    shown = view(state, content_set(), kernel, nickname="Ola", start_versions=None)
    assert shown.no_effect_actions == ["plan_stub"]
    state = _continue(kernel, state)
    shown = view(state, content_set(), kernel, nickname="Ola", start_versions=None)
    assert shown.no_effect_actions == []


class _Refused(ActionModel):
    type: Literal["refused_stub"]


def test_month_60_leaves_out_an_action_its_handler_refuses_there() -> None:
    """#505: an action that starts next month but is refused in month 60 isn't listed as
    having no effect, since the player can't send it at all."""

    def register(b: KernelBuilder) -> None:
        b.add_action(_Plan, _plan, starts_next_month=True)
        b.add_action(_Refused, _plan, starts_next_month=True, refused_in_last_month=True)

    kernel = _kernel(register)
    assert kernel.next_month_actions == ("plan_stub", "refused_stub")
    assert kernel.last_month_no_effect_actions == ("plan_stub",)
    lines = " ".join(kernel.order_lines()) + " "
    assert "action refused_stub owner=steps starts_next_month refused_in_last_month " in lines
    state = _at_month(kernel, _started(kernel), LAST_MONTH)
    shown = view(state, content_set(), kernel, nickname="Ola", start_versions=None)
    assert shown.no_effect_actions == ["plan_stub"]


# --- plan actions and `plan_version` (Story 6.1, AD-4, #123) ---------------------------------


class _Place(ActionModel):
    type: Literal["place_stub"]
    plan_version: int
    refuse: bool = False


class _NoVersion(ActionModel):
    type: Literal["no_version_stub"]


def _place_stub(state: Any, action: _Place, ctx: KernelContext) -> Any:
    if action.refuse:
        raise ActionRefused("invalid_option")
    steps = section(state, Steps)
    return with_section(state, Steps(ran=[*steps.ran, "placed"]))


def _plan_kernel() -> Kernel:
    return _kernel(
        lambda b: b.add_action(_Place, _place_stub, starts_next_month=False, plan_action=True)
    )


def test_a_plan_action_needs_a_plan_version_field() -> None:
    builder = KernelBuilder()
    builder.add_slice("steps")
    with pytest.raises(KernelError, match="plan_version"):
        builder.add_action(_NoVersion, _plan, starts_next_month=False, plan_action=True)


def test_a_plan_action_is_listed_as_one() -> None:
    lines = _plan_kernel().order_lines()
    assert any(line.startswith("action place_stub owner=steps plan_action ") for line in lines)


def test_a_plan_action_raises_plan_version_and_a_stale_one_is_plan_changed() -> None:
    kernel = _plan_kernel()
    state = _started(kernel)
    assert section(state, GameCore).plan_version == 0
    placed = apply(state, _Place(type="place_stub", plan_version=0), content_set(), SEED, kernel)
    assert section(placed, GameCore).plan_version == 1
    assert section(placed, Steps).ran == ["placed"]
    before = placed.model_dump()
    with pytest.raises(ActionRefused) as refused:
        apply(placed, _Place(type="place_stub", plan_version=0), content_set(), SEED, kernel)
    assert refused.value.code == "plan_changed"
    assert placed.model_dump() == before
    # A handler that refuses leaves the version where it was.
    with pytest.raises(ActionRefused) as refused:
        action = _Place(type="place_stub", plan_version=1, refuse=True)
        apply(placed, action, content_set(), SEED, kernel)
    assert refused.value.code == "invalid_option"
    # Continue resets it when the next month opens.
    after = _continue(kernel, placed)
    assert section(after, GameCore).plan_version == 0


def test_a_plan_action_on_a_life_that_is_over_is_game_ended_before_plan_changed() -> None:
    kernel = _plan_kernel()
    state = _started(kernel)
    core = section(state, GameCore)
    ended = with_section(state, core.model_copy(update={"status": "ended"}))
    with pytest.raises(ActionRefused) as refused:
        apply(ended, _Place(type="place_stub", plan_version=5), content_set(), SEED, kernel)
    assert refused.value.code == "game_ended"


@pytest.mark.parametrize(("status", "has_hub"), [("active", True), ("ended", False)])
def test_an_ended_life_gets_no_hub(status: str, has_hub: bool) -> None:
    kernel = _kernel()
    state = _started(kernel)
    state = with_section(state, section(state, GameCore).model_copy(update={"status": status}))
    shown = view(state, content_set(), kernel, nickname="Ola", start_versions=None)
    assert (shown.hub is not None) == has_hub


# --- the selection step (AD-8) ----------------------------------------------------------------


def _ctx(kernel: Kernel, state: Any) -> KernelContext:
    content = content_set()
    return KernelContext(
        content=content.libraries["v1"],
        config=content.configs["v1"],
        facts=merged_facts(state, kernel),
        draws=Draws(SEED),
        effects=kernel.effects,
    )


def _event(**extra: Any) -> Event:
    library = content_set().libraries["v1"]
    event = library.events["E-001"]
    assert isinstance(event, Event)
    return event.model_copy(update=extra)


def test_age_in_months_bounds_the_range() -> None:
    event = _event(age=_event().age.model_copy(update={"from_": "16y0m", "to": "16y2m"}))
    # Month 13 is January the year the player turns 16 (16y0m); month 15 is 16y2m.
    assert [m for m in range(1, 61) if event_eligible(event, m, frozenset(), frozenset())] == [
        13,
        14,
        15,
    ]


@pytest.mark.parametrize("value", [frozenset({"has_job"}), {"has_job"}, ["has_job"], ("has_job",)])
def test_content_flags_read_any_collection_of_names(value: object) -> None:
    assert "has_job" in event_flags_set({**default_facts(), "content_flags": value})


def test_content_flags_given_as_a_string_are_an_error_not_one_flag_per_letter() -> None:
    with pytest.raises(TypeError, match="collection of flag names"):
        event_flags_set({**default_facts(), "content_flags": "has_job"})


def test_required_and_blocking_flags_and_seen_events() -> None:
    plain = _event()
    needs = _event(requires_flags=["owns_moped"])
    blocked = _event(blocks_flags=["owns_moped"])
    none, moped = frozenset(), frozenset({"owns_moped"})
    assert event_eligible(plain, 4, none, none)
    assert not event_eligible(needs, 4, none, none)
    assert event_eligible(needs, 4, moped, none)
    assert event_eligible(blocked, 4, none, none)
    assert not event_eligible(blocked, 4, moped, none)
    assert not event_eligible(plain, 4, none, frozenset({"E-001"}))


def _moped_ctx(kernel: Kernel, state: Any) -> KernelContext:
    """The context with E-001 requiring and E-004 blocking the derived flag `owns_moped`."""
    ctx = _ctx(kernel, state)
    events = dict(ctx.content.events)
    events["E-001"] = events["E-001"].model_copy(update={"requires_flags": ["owns_moped"]})
    events["E-004"] = events["E-004"].model_copy(update={"blocks_flags": ["owns_moped"]})
    return dataclasses.replace(ctx, content=ctx.content.model_copy(update={"events": events}))


@pytest.mark.parametrize("owns_moped", [False, True])
def test_a_derived_flag_comes_from_its_fact(owns_moped: bool) -> None:
    register = (lambda b: b.add_fact("owns_moped", 10, lambda state: True)) if owns_moped else None
    kernel = _kernel(register)
    state = _started(kernel)
    ctx = _moped_ctx(kernel, state)
    candidates = [StoredItem(id="E-001", version=1), StoredItem(id="E-004", version=1)]
    eligible = [item.id for item in eligible_events(state, ctx, 4, candidates)]
    # Without the stub provider the fact is false: E-001 needs it, E-004 is open.
    assert eligible == (["E-001"] if owns_moped else ["E-004"])


def test_the_gift_a_wrong_version_or_an_unknown_id_is_never_eligible() -> None:
    kernel = _kernel()
    state = _started(kernel)
    candidates = [
        StoredItem(id="E-000", version=1),
        StoredItem(id="E-004", version=2),
        StoredItem(id="E-999", version=1),
        StoredItem(id="E-007", version=1),
        StoredItem(id="E-001", version=1),
        StoredItem(id="E-001", version=1),
    ]
    eligible = eligible_events(state, _ctx(kernel, state), 4, candidates)
    assert [item.id for item in eligible] == ["E-001", "E-007"]


def test_only_active_months_after_month_1_are_drawn() -> None:
    kernel = _kernel()
    ctx = _ctx(kernel, _started(kernel))
    active = [month for month in range(1, 25) if is_active_month(month, ctx)]
    assert active == [4, 7, 10, 13, 16, 19, 22]


def test_with_no_proposer_an_active_month_is_quiet() -> None:
    kernel = _kernel()
    state = _started(kernel)
    state = select_month(state, _ctx(kernel, state), 4, kernel.proposers("event"))
    assert section(state, SelectionSection) == SelectionSection(month=4, event=None)


@pytest.mark.parametrize("index", [-1, 5])
def test_a_stored_draw_outside_the_eligible_list_is_a_selection_error(index: int) -> None:
    def propose(state: Any, ctx: KernelContext, month: int) -> list[StoredItem]:
        return [StoredItem(id=id, version=1) for id in sorted(REGULAR_EVENTS)]

    kernel = _kernel()
    state = _started(kernel)
    store = section(state, DrawStore)
    key = store_key(4, selection_key("event"))
    state = with_section(state, DrawStore(values={**store.values, key: index}))
    with pytest.raises(SelectionError, match="outside 0..4"):
        select_month(state, _ctx(kernel, state), 4, [propose])


def test_the_step_draws_among_the_sorted_eligible_candidates() -> None:
    def propose(state: Any, ctx: KernelContext, month: int) -> list[StoredItem]:
        # Out of id order on purpose: the step sorts before it indexes (AD-6).
        return [StoredItem(id=id, version=1) for id in sorted(REGULAR_EVENTS, reverse=True)]

    kernel = _kernel(lambda b: b.add_selection_proposer("event", 10, propose))
    state = _at_month(kernel, _started(kernel), 4)
    stored = section(state, SelectionSection)
    assert stored.month == 4
    assert stored.event is not None and stored.event.id in REGULAR_EVENTS
    # Without the life slice's guard, continue goes on; each event is drawn until chosen.
    assert section(_continue(kernel, state), SelectionSection).event is None


# --- apply_plan (Story 6.2, AD-4) ------------------------------------------------------------


class AfterPlanPart(BaseModel):
    """A stub view part: the months the view's after-the-plan copy ran its steps in."""

    ran: list[str] | None


def _after_plan_part(vctx: Any) -> AfterPlanPart:
    copy = vctx.after_plan
    return AfterPlanPart(ran=section(copy, Steps).ran if copy is not None else None)


def _copy_kernel(gift_done: bool = True) -> Kernel:
    def register(b: KernelBuilder) -> None:
        _goal(b)
        b.add_fact("gift_done", 11, lambda state: gift_done)
        for slot in MONTH_SLOTS:
            b.add_month_step(slot, 10, _record(slot))
        b.add_view_part("after_plan_probe", AfterPlanPart, _after_plan_part)

    return _kernel(register)


def test_apply_plan_runs_the_continue_phase_up_to_the_wellbeing_step_only() -> None:
    """In December: the planned activities and rule 12's step, but not the December step,
    rule 8 or the month close; the state passed in is never changed."""
    kernel = _copy_kernel()
    state = _at_month(kernel, _started(kernel), 12)
    before = state.model_dump()
    ran = list(section(state, Steps).ran)
    copy = apply_plan(state, content_set(), kernel)
    assert section(copy, Steps).ran == [*ran, "planned_activities:12"]
    assert [m.month for m in section(copy, WellbeingSection).months][-1] == 12
    assert section(copy, LedgerSection).closed == section(state, LedgerSection).closed
    assert section(copy, GameCore) == section(state, GameCore)
    assert state.model_dump() == before
    # Continue runs the same steps first, then the December step.
    after = _continue(kernel, state)
    assert section(after, Steps).ran[len(ran) : len(ran) + 2] == [
        "planned_activities:12",
        "december_bsu:12",
    ]


def test_the_view_passes_the_copy_on_while_the_life_is_active_and_set_up() -> None:
    kernel = _copy_kernel()
    state = _continue(kernel, _started(kernel))
    shown: Any = view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))
    assert shown.after_plan_probe.ran[-1] == "planned_activities:2"
    # The stored state never holds the copy's step.
    assert "planned_activities:2" not in section(state, Steps).ran
    setup = _copy_kernel(gift_done=False)
    state = _continue(setup, _started(setup))
    shown = view(state, content_set(), setup, nickname="Ola", start_versions=("v1", "v1"))
    assert shown.after_plan_probe.ran is None
    core = section(state, GameCore)
    ended = with_section(state, core.model_copy(update={"status": "ended"}))
    shown = view(ended, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))
    assert shown.after_plan_probe.ran is None
