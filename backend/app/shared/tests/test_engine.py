"""The kernel's extension points, state helpers, `pending` and money text (AD-13, AD-21).

Test kernels are built here from stub slices; the real slices are tested in their own
folders and the real kernel in `backend/tests/test_kernel.py`.
"""

import functools
import uuid
from decimal import Decimal
from fractions import Fraction
from typing import Any, Literal

import pytest
from pydantic import BaseModel, ConfigDict

from app.shared.engine.actions import ActionModel, StartAction
from app.shared.engine.choices import ChoiceRecord, ChoicesSection, record_choice
from app.shared.engine.content_model import EffectParams, EffectRef
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws
from app.shared.engine.effects import apply_effects
from app.shared.engine.format import (
    format_age,
    format_kroner,
    format_month,
    format_percent,
    format_points,
    format_signed_kroner,
    render,
)
from app.shared.engine.kernel import Kernel, KernelBuilder, KernelError
from app.shared.engine.pipeline import apply
from app.shared.engine.results import ResultsSection
from app.shared.engine.rounding import round_half_up
from app.shared.engine.selection import SelectionSection, StoredItem, open_event, seen_events
from app.shared.engine.state import (
    STATE_SCHEMA,
    GameCore,
    age_in_months,
    new_state,
    section,
    upgrade,
    with_section,
)
from app.shared.engine.view import ChipView, HubChipView, calendar_for, pending_for, view
from app.shared.tests.engine_fixtures import content_set


class Notes(BaseModel):
    model_config = ConfigDict(frozen=True)
    note: str = ""


class Other(BaseModel):
    model_config = ConfigDict(frozen=True)
    count: int = 0


def _write_notes(state: Any, action: StartAction, ctx: KernelContext) -> Any:
    return with_section(state, Notes(note=action.life_goal))


def _write_other(state: Any, action: StartAction, ctx: KernelContext) -> Any:
    return with_section(state, Other(count=1))


def _write_core(state: Any, action: StartAction, ctx: KernelContext) -> Any:
    core = section(state, GameCore)
    return with_section(state, core.model_copy(update={"current_month": 2}))


def _kernel(hook: Any = _write_notes) -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("notes")
    builder.add_state_section("notes", Notes, 15)
    builder.add_start_hook(10, hook)
    builder.add_slice("other")
    builder.add_state_section("other", Other, 20)
    return builder.build()


def _state(kernel: Kernel) -> Any:
    return new_state(kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1")


START = StartAction(type="start", life_goal="debt_free", library_version="v1")

# --- registrations ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("register", "message"),
    [
        (
            lambda b: (b.add_start_hook(5, _write_notes), b.add_start_hook(5, _write_notes)),
            "two start hook registrations have order 5",
        ),
        (
            lambda b: (b.add_state_section("a", Notes, 7), b.add_state_section("b", Other, 7)),
            "two state section registrations have order 7",
        ),
        (lambda b: b.add_state_section("core", Notes, 9), "state section 'core' registered twice"),
        (
            lambda b: (
                b.add_fact("life_goal", 1, lambda s: None),
                b.add_fact("life_goal", 2, lambda s: None),
            ),
            "fact 'life_goal' has two providers",
        ),
        (lambda b: b.add_fact("owns_rocket", 1, lambda s: None), "isn't declared"),
        (
            lambda b: (
                b.add_view_part("notes", Notes, lambda v: None),
                b.add_view_part("notes", Other, lambda v: None),
            ),
            "view part 'notes' registered twice",
        ),
        (lambda b: b.add_view_part("status", Notes, lambda v: None), "registered twice"),
        (
            lambda b: b.add_action(StartAction, starts_next_month=False),
            "action type 'start' registered twice",
        ),
    ],
)
def test_build_refuses_duplicates(register: Any, message: str) -> None:
    builder = KernelBuilder()
    builder.add_slice("stub")
    with pytest.raises(KernelError, match=message):
        register(builder)
        builder.build()


def test_a_slice_section_needs_a_default_for_every_field() -> None:
    class Bare(BaseModel):
        value: int

    builder = KernelBuilder()
    builder.add_slice("stub")
    with pytest.raises(KernelError, match="field 'value' has no default"):
        builder.add_state_section("bare", Bare, 15)


def test_the_kernel_owns_core_and_start_and_records_each_owner() -> None:
    kernel = _kernel()
    assert [(s.name, s.owner) for s in kernel.sections] == [
        ("core", "kernel"),
        ("draws", "kernel"),
        ("ledger", "kernel"),
        ("choices", "kernel"),
        ("results", "kernel"),
        ("selection", "kernel"),
        ("wellbeing", "kernel"),
        ("messages", "kernel"),
        ("goals", "kernel"),
        ("triggers", "kernel"),
        ("follow_ups", "kernel"),
        ("notes", "notes"),
        ("other", "other"),
    ]
    assert [(a.type, a.owner) for a in kernel.actions] == [
        ("continue", "kernel"),
        ("end_early", "kernel"),
        ("start", "kernel"),
    ]
    assert [(h.order, h.owner) for h in kernel.start_hooks] == [(10, "notes")]


# --- state and apply ---------------------------------------------------------------------


def test_new_state_is_month_one_active_and_version_zero() -> None:
    kernel = _kernel()
    core = section(_state(kernel), GameCore)
    assert (core.status, core.current_month, core.state_version) == ("active", 1, 0)
    assert (core.state_schema, core.plan_version) == (STATE_SCHEMA, 0)


def test_a_start_hook_writes_its_own_section() -> None:
    kernel = _kernel()
    before = _state(kernel)
    after = apply(before, START, content_set(), 7, kernel)
    assert section(after, Notes).note == "debt_free"
    assert section(after, Other) == section(before, Other)
    assert section(after, GameCore) == section(before, GameCore)


def test_a_start_hook_that_writes_another_slices_section_is_refused() -> None:
    kernel = _kernel(hook=_write_other)
    with pytest.raises(KernelError, match="changed the section 'other' owned by 'other'"):
        apply(_state(kernel), START, content_set(), 7, kernel)


def test_a_start_hook_that_writes_the_kernels_core_is_refused() -> None:
    kernel = _kernel(hook=_write_core)
    with pytest.raises(KernelError, match="changed the section 'core' owned by 'kernel'"):
        apply(_state(kernel), START, content_set(), 7, kernel)


def test_upgrade_refuses_a_newer_document_and_keeps_the_current_one() -> None:
    document = _state(_kernel()).model_dump(mode="json")
    assert upgrade(document) == document
    document["core"]["state_schema"] = STATE_SCHEMA + 1
    with pytest.raises(ValueError, match="newer"):
        upgrade(document)


# --- pending -------------------------------------------------------------------------------


def _core(status: str = "active") -> GameCore:
    return GameCore(
        playthrough_id=uuid.uuid4(),
        status=status,  # type: ignore[arg-type]
        current_month=1,
        state_version=1,
        config_version="v1",
        library_version="v1",
        state_schema=STATE_SCHEMA,
    )


@pytest.mark.parametrize(
    ("core", "goal", "avatar_done", "gift_done", "expected"),
    [
        (None, None, False, False, "none"),
        # Goal, then look, then gift (FR-9a).
        (_core(), "save_big", False, False, "setup_avatar"),
        (_core(), "save_big", True, False, "setup_gift"),
        (_core(), "save_big", True, True, "none"),
        # A playthrough from before Story 2.4, past the gift: never back to the look.
        (_core(), "save_big", False, True, "none"),
        (_core(), None, False, False, "none"),
        (_core("ended"), "save_big", False, False, "none"),
        (_core("ended"), "save_big", True, False, "none"),
        (_core("completed"), "experience", False, False, "none"),
    ],
)
def test_pending_precedence(
    core: GameCore | None, goal: str | None, avatar_done: bool, gift_done: bool, expected: str
) -> None:
    facts = {"life_goal": goal, "avatar_done": avatar_done, "gift_done": gift_done}
    assert pending_for(core, facts) == expected


@pytest.mark.parametrize(
    ("status", "gift_done", "month", "stored", "chosen", "expected"),
    [
        # Past the gift, an event stored for this month and no choice for it yet.
        ("active", True, 1, "E-004", None, "event"),
        # A choice for another event, or for this one in another month, doesn't close it.
        ("active", True, 1, "E-004", ("E-001", 1), "event"),
        ("active", True, 1, "E-004", ("E-004", 0), "event"),
        # Chosen this month: nothing is pending.
        ("active", True, 1, "E-004", ("E-004", 1), "none"),
        # The setup steps win; an event stored for another month or none stored is closed.
        ("active", False, 1, "E-004", None, "setup_gift"),
        ("active", True, 2, "E-004", None, "none"),
        ("active", True, 1, None, None, "none"),
        ("ended", True, 1, "E-004", None, "none"),
    ],
)
def test_pending_event_row(
    status: str,
    gift_done: bool,
    month: int,
    stored: str | None,
    chosen: tuple[str, int] | None,
    expected: str,
) -> None:
    state = _state(_kernel())
    core = section(state, GameCore).model_copy(update={"status": status})
    state = with_section(state, core)
    item = StoredItem(id=stored, version=1) if stored is not None else None
    state = with_section(state, SelectionSection(month=month, event=item))
    if chosen is not None:
        event_id, chosen_month = chosen
        state, _ = record_choice(
            state,
            month=chosen_month,
            event_id=event_id,
            event_version=1,
            option=0,
            stress=0,
            social=0,
        )
    facts = {"life_goal": "save_big", "avatar_done": True, "gift_done": gift_done}
    assert pending_for(core, facts, state) == expected


def test_an_option_record_isnt_the_months_choice() -> None:
    """Story 5.4: an open option taken in the month leaves the month's event open; an
    event's record of the same id would close it."""
    state = _state(_kernel())
    core = section(state, GameCore).model_copy(update={"status": "active", "current_month": 4})
    state = with_section(state, core)
    state = with_section(state, SelectionSection(month=4, event=StoredItem(id="E-004", version=1)))
    choice = {"month": 4, "event_id": "E-004", "event_version": 1, "option": 0}
    taken, _ = record_choice(state, **choice, stress=0, social=0, kind="option")
    assert open_event(taken) is not None
    assert seen_events(taken) == frozenset()
    chosen, _ = record_choice(state, **choice, stress=0, social=0)
    assert open_event(chosen) is None
    assert seen_events(chosen) == {"E-004"}


def test_a_stored_record_without_a_kind_is_an_events() -> None:
    """Every document stored before Story 5.4 holds event records: the default, no bump."""
    record = {"seq": 1, "month": 1, "event_id": "E-000", "event_version": 1, "option": 0}
    loaded = ChoiceRecord.model_validate(record | {"stress": 0, "social": 0})
    assert loaded.kind == "event"


# --- upgrades ---------------------------------------------------------------------------------


def test_a_schema_1_document_upgrades_to_the_selection_and_the_generic_results() -> None:
    kernel = _kernel()
    document = _state(kernel).model_dump(mode="json")
    del document["selection"]
    document["core"]["state_schema"] = 1
    old_entry = {
        "id": "1-1",
        "choice": 1,
        "event_id": "E-000",
        "option": 1,
        "saved": 5000,
        "spent": 5000,
        "current_before": 10000,
        "current_after": 0,
        "savings_before": 0,
        "savings_after": 5000,
    }
    document["results"] = {"month": 1, "entries": [old_entry]}
    upgraded = upgrade(document)
    # Through schema 2 to the current schema (Story 8.6 added 2 → 3).
    assert upgraded["core"]["state_schema"] == STATE_SCHEMA == 3
    assert upgraded["selection"] == {"month": 0, "event": None}
    (entry,) = upgraded["results"]["entries"]
    assert "saved" not in entry and "spent" not in entry
    assert entry["lines"] == [
        {"kind": "saved", "amount": 5000, "cause": "choice:1", "effect": None},
        {"kind": "spent", "amount": -5000, "cause": "choice:1", "effect": None},
    ]
    assert entry["flags_before"] is None
    state = kernel.state_type.model_validate(upgraded)
    assert section(state, SelectionSection) == SelectionSection()
    # The upgrade never touches the document it was given (a read never writes back).
    assert "selection" not in document and document["core"]["state_schema"] == 1


def test_a_schema_2_document_upgrades_each_result_entry_to_flags_not_recorded() -> None:
    """Story 8.6 (AD-5): schema 2 → 3 gives every result entry `flags_before: null`, so the
    room treats an older choice as before; the given document is untouched, and a newer
    schema is still refused."""
    kernel = _kernel()
    document = _state(kernel).model_dump(mode="json")
    document["core"]["state_schema"] = 2
    entry = {
        "id": "1-1",
        "choice": 1,
        "event_id": "E-000",
        "option": 1,
        "current_before": 10000,
        "current_after": 0,
        "savings_before": 0,
        "savings_after": 5000,
        "lines": [{"kind": "saved", "amount": 5000, "cause": "choice:1", "effect": None}],
    }
    document["results"] = {"month": 1, "entries": [entry, {**entry, "id": "1-2", "choice": 2}]}
    upgraded = upgrade(document)
    assert upgraded["core"]["state_schema"] == STATE_SCHEMA == 3
    assert [e["flags_before"] for e in upgraded["results"]["entries"]] == [None, None]
    assert [e["id"] for e in upgraded["results"]["entries"]] == ["1-1", "1-2"]
    state = kernel.state_type.model_validate(upgraded)
    assert [e.flags_before for e in section(state, ResultsSection).entries] == [None, None]
    # The input dict is untouched (a read never writes back).
    assert document["core"]["state_schema"] == 2
    assert all("flags_before" not in e for e in document["results"]["entries"])
    document["core"]["state_schema"] = STATE_SCHEMA + 1
    with pytest.raises(ValueError, match="newer"):
        upgrade(document)


# --- view --------------------------------------------------------------------------------


def test_view_without_a_state_has_no_playthrough() -> None:
    result = view(None, content_set(), _kernel(), nickname="Mak", start_versions=("v1", "v1"))
    assert result.model_dump(mode="json") == {
        "status": "none",
        "playthrough_id": None,
        "state_version": 0,
        "plan_version": 0,
        "pending": "none",
        "nickname": "Mak",
        "calendar": None,
        "results": [],
        "hub": None,
        "no_effect_actions": [],
        "year_end": False,
        "last_action_at": None,
        "continue_warning": "none",
        "continue_warning_text": None,
    }


def test_view_never_holds_the_seed() -> None:
    kernel = _kernel()
    seed = 4_611_686_018_427_387_903  # 2**62 - 1: digits no other figure has
    state = apply(_state(kernel), START, content_set(), seed, kernel)
    dumped = view(
        state, content_set(), kernel, nickname="Mak", start_versions=("v1", "v1")
    ).model_dump_json()
    assert str(seed) not in dumped
    assert "seed" not in dumped


# --- money text --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("amount", "text"),
    [
        (0, "0 kr"),
        (100000, "100 000 kr"),
        (-1500, "−1 500 kr"),
        (999, "999 kr"),
        (1234567, "1 234 567 kr"),
    ],
)
def test_format_kroner(amount: int, text: str) -> None:
    assert format_kroner(amount) == text


@pytest.mark.parametrize("amount", [1.5, True, "100"])
def test_format_kroner_takes_only_whole_kroner(amount: Any) -> None:
    with pytest.raises(TypeError):
        format_kroner(amount)


def test_render_fills_named_placeholders() -> None:
    assert render("Hei, {nickname}!", {"nickname": "Mak"}) == "Hei, Mak!"
    with pytest.raises(KeyError):
        render("{month}", {})


# --- effect handlers (AD-21, Story 2.5) ------------------------------------------------------


class _Params(EffectParams):
    amount: int = 0


def _possible(state: Any, params: Any, ctx: Any) -> bool:
    return True


def _apply_notes(state: Any, params: Any, cause: str, ctx: Any) -> Any:
    return with_section(state, Notes(note=cause))


def test_an_effect_handler_is_owned_by_its_slice_and_listed_by_kind() -> None:
    builder = KernelBuilder()
    builder.add_slice("notes")
    builder.add_state_section("notes", Notes, 15)
    builder.add_effect_handler("note", _Params, _possible, _apply_notes)
    builder.add_effect_handler("another", _Params, _possible, _apply_notes)
    kernel = builder.build()
    assert [(h.kind, h.owner) for h in kernel.effect_handlers] == [
        ("another", "notes"),
        ("note", "notes"),
    ]
    assert kernel.effect_table["note"].param_model is _Params
    assert "effect_handler note owner=notes _Params" in kernel.order_lines()


@pytest.mark.parametrize(
    ("register", "message"),
    [
        (
            lambda b: (
                b.add_effect_handler("note", _Params, _possible, _apply_notes),
                b.add_effect_handler("note", _Params, _possible, _apply_notes),
            ),
            "effect kind 'note' has two handlers",
        ),
        (
            lambda b: b.add_effect_handler("Note", _Params, _possible, _apply_notes),
            "isn't a name",
        ),
        (
            lambda b: b.add_effect_handler("note", Notes, _possible, _apply_notes),
            "must subclass EffectParams",
        ),
    ],
)
def test_build_refuses_a_bad_effect_handler(register: Any, message: str) -> None:
    builder = KernelBuilder()
    builder.add_slice("stub")
    with pytest.raises(KernelError, match=message):
        register(builder)
        builder.build()


def _no_row(vctx: Any) -> HubChipView | None:
    return None


def _untyped_row(vctx):  # type: ignore[no-untyped-def]
    return None


def _wrong_row(vctx: Any) -> ChipView | None:
    return None


def _never_none_row(vctx: Any) -> HubChipView:
    return HubChipView(kind="interest", amount=0, text="")


@pytest.mark.parametrize(
    ("register", "message"),
    [
        (
            lambda b: b.add_row("year_end", 10, _no_row),
            "view-row slot 'year_end' isn't one the kernel defines",
        ),
        (
            lambda b: (b.add_row("hub_month", 10, _no_row), b.add_row("hub_month", 10, _no_row)),
            "view-row slot 'hub_month'",
        ),
        (
            lambda b: b.add_row("hub_month", 10, _wrong_row),
            "'hub_month' row of 'stub' must return HubChipView | None",
        ),
        (
            lambda b: b.add_row("hub_month", 10, _untyped_row),
            "'hub_month' row of 'stub' must return HubChipView | None",
        ),
        (
            lambda b: b.add_row("hub_month", 10, _never_none_row),
            "'hub_month' row of 'stub' must return HubChipView | None",
        ),
        (
            # A partial has no annotations of its own: refused, not a raw TypeError.
            lambda b: b.add_row("hub_month", 10, functools.partial(_no_row)),
            "'hub_month' row of 'stub' must return HubChipView | None",
        ),
    ],
)
def test_build_refuses_a_bad_view_row(register: Any, message: str) -> None:
    """Story 3.1: an unknown row slot, a repeated order in one slot and a row whose build
    doesn't declare its slot's model (`ROW_SLOTS`) are refused, once, at build."""
    builder = KernelBuilder()
    builder.add_slice("stub")
    with pytest.raises(KernelError, match=message):
        register(builder)
        builder.build()


def test_an_effect_handler_needs_a_slice() -> None:
    with pytest.raises(KernelError):
        KernelBuilder().add_effect_handler("note", _Params, _possible, _apply_notes)


def test_an_effect_that_writes_another_slices_section_is_refused() -> None:
    builder = KernelBuilder()
    builder.add_slice("notes")
    builder.add_state_section("notes", Notes, 15)
    builder.add_slice("other")
    builder.add_state_section("other", Other, 20)
    builder.add_effect_handler("poke", _Params, _possible, _write_other_effect)
    kernel = builder.build()
    ctx = KernelContext(
        content=content_set().libraries["v1"],
        config=content_set().configs["v1"],
        facts={},
        draws=Draws(seed=1),
        effects=kernel.effects,
    )
    ref = EffectRef.model_validate({"kind": "poke", "amount": 1})
    with pytest.raises(KernelError, match="changed the section 'notes' owned by 'notes'"):
        apply_effects(_state(kernel), [ref], "choice:1", ctx)


def _write_other_effect(state: Any, params: Any, cause: str, ctx: Any) -> Any:
    """Owned by `other`, but writes `notes`."""
    return with_section(state, Notes(note="poked"))


def _count_effect(state: Any, params: Any, cause: str, ctx: Any) -> Any:
    """Owned by `other`; writes `other`."""
    return with_section(state, Other(count=section(state, Other).count + 1))


class _Touch(ActionModel):
    type: Literal["touch"]
    # Run `other`'s effect, or write `other`'s section directly.
    via_effect: bool


def _touch(state: Any, action: _Touch, ctx: KernelContext) -> Any:
    if action.via_effect:
        ref = EffectRef.model_validate({"kind": "count"})
        state, _ = apply_effects(state, [ref], "choice:1", ctx)
        return state
    return with_section(state, Other(count=9))


@pytest.mark.parametrize("via_effect", [True, False])
def test_an_action_may_change_another_slices_section_only_through_its_effect(
    via_effect: bool,
) -> None:
    builder = KernelBuilder()
    builder.add_slice("notes")
    builder.add_state_section("notes", Notes, 15)
    builder.add_action(_Touch, _touch, starts_next_month=False)
    builder.add_slice("other")
    builder.add_state_section("other", Other, 20)
    builder.add_effect_handler("count", _Params, _possible, _count_effect)
    kernel = builder.build()
    started = apply(_state(kernel), START, content_set(), 7, kernel)
    action = _Touch(type="touch", via_effect=via_effect)
    if via_effect:
        after = apply(started, action, content_set(), 7, kernel)
        assert section(after, Other).count == 1
    else:
        # `other` owns an effect handler, but none ran: the write is refused (AD-21).
        with pytest.raises(KernelError, match="changed the section 'other' owned by 'other'"):
            apply(started, action, content_set(), 7, kernel)


@pytest.mark.parametrize(("points", "text"), [(4, "+4"), (-2, "\u22122"), (0, "0"), (15, "+15")])
def test_format_points(points: int, text: str) -> None:
    assert format_points(points) == text


@pytest.mark.parametrize("points", [True, False, 2.0, "4", None])
def test_format_points_takes_only_whole_numbers(points: Any) -> None:
    with pytest.raises(TypeError):
        format_points(points)


@pytest.mark.parametrize(("years", "text"), [(15, "15 år"), (16, "16 år"), (19, "19 år")])
def test_format_age(years: int, text: str) -> None:
    """#348: the one «{age} år», the calendar's meta and a message row's age."""
    assert format_age(years) == text


@pytest.mark.parametrize("years", [True, 16.0, "16", None])
def test_format_age_takes_only_whole_numbers(years: Any) -> None:
    with pytest.raises(TypeError):
        format_age(years)


def test_the_calendars_age_is_a_message_rows_age_every_month() -> None:
    """#348: the calendar's age and a row's `age_in_months(month) // 12` never disagree."""
    config = content_set().configs["v1"]
    for month in range(1, 61):
        assert calendar_for(month, config).age == age_in_months(month) // 12, month


# --- Story 3.1: signed kroner, rates, and rule 2's one rounding function ------------------


@pytest.mark.parametrize(
    ("amount", "text"),
    [
        (12, "+12\u00a0kr"),
        (0, "+0\u00a0kr"),
        (-5, "\u22125\u00a0kr"),
        (1000, "+1\u00a0000\u00a0kr"),
    ],
)
def test_format_signed_kroner(amount: int, text: str) -> None:
    assert format_signed_kroner(amount) == text


@pytest.mark.parametrize(
    ("rate", "text"),
    [
        ("0.0287", "2,87\u00a0%"),
        ("0.0561", "5,61\u00a0%"),
        ("0.03", "3\u00a0%"),
        ("0.10", "10\u00a0%"),
    ],
)
def test_format_percent(rate: str, text: str) -> None:
    assert format_percent(Decimal(rate)) == text


def test_format_percent_takes_only_a_decimal() -> None:
    with pytest.raises(TypeError):
        format_percent(0.0287)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("month", "open_month", "text"),
    [
        (3, None, "mars"),
        (15, None, "mars"),
        (1, 12, "januar"),
        (1, 13, "januar 2026"),
        (13, 60, "januar 2027"),
        (60, 60, "desember"),
    ],
)
def test_format_month(month: int, open_month: int | None, text: str) -> None:
    # The calendar year only when the month lies in another year than the open month.
    assert format_month(month, open_month=open_month, start_year=2026) == text


@pytest.mark.parametrize(
    ("value", "rounded"),
    [
        (Decimal("23.9167"), 24),
        (Decimal("0.5"), 1),
        (Decimal("0.4999"), 0),
        (Decimal("-0.5"), -1),
        (Fraction(1, 2), 1),
        (Fraction(5, 2), 3),
        (Fraction(-5, 2), -3),
        (Fraction(7, 3), 2),
    ],
)
def test_round_half_up_rounds_half_away_from_zero(value: Decimal | Fraction, rounded: int) -> None:
    assert round_half_up(value) == rounded


# --- Story 6.3: the hub's sentence beside chips, and open-option choices -------------------


def _hub(month: int, chips: list[HubChipView], status: str = "active") -> Any:
    from app.shared.engine.state import GameCore
    from app.shared.engine.view import calendar_for, hub_for

    content = content_set()
    core = GameCore(
        playthrough_id=uuid.uuid4(),
        status=status,  # type: ignore[arg-type]
        current_month=month,
        state_version=1,
        config_version="v1",
        library_version="v1",
        state_schema=STATE_SCHEMA,
    )
    calendar = calendar_for(month, content.configs["v1"])
    return hub_for(core, calendar, content.libraries["v1"], "Ola", chips, [])


@pytest.mark.parametrize(
    ("month", "with_chips", "status", "summary"),
    [
        # #276: a month with chips has no sentence; with none, «Ingen lønn denne måneden.».
        (4, True, "active", None),
        (4, False, "active", "Ingen lønn."),
        # Month 1 names the pengegave and month 60 the end, chips or not (T-078, T-033).
        (1, True, "active", "Første valg."),
        (1, False, "active", "Første valg."),
        (60, True, "active", "Siste måned."),
        (60, False, "active", "Siste måned."),
        # A completed life: chips decide, as in any month.
        (60, False, "completed", "Ingen lønn."),
        (60, True, "completed", None),
    ],
)
def test_the_hubs_sentence_stands_only_without_chips(
    month: int, with_chips: bool, status: str, summary: str | None
) -> None:
    chips = [HubChipView(kind="wage", amount=8452, text="+8 452 kr lønn", sheet=None)]
    assert _hub(month, chips if with_chips else [], status).summary == summary


def test_an_activity_record_keeps_its_kind_and_isnt_the_months_choice() -> None:
    """Story 4.5 prepares the `activity` record (Story 6.2 records them): it names its
    activity kind, which FR-42 groups by, and never closes the month's event."""
    state = _state(_kernel())
    core = section(state, GameCore).model_copy(update={"status": "active", "current_month": 4})
    state = with_section(state, core)
    state = with_section(state, SelectionSection(month=4, event=StoredItem(id="E-004", version=1)))
    choice = {"month": 4, "event_id": "concert", "event_version": 1, "option": 0}
    state, seq = record_choice(
        state, **choice, stress=0, social=8, kind="activity", activity_kind="concerts"
    )
    record = section(state, ChoicesSection).records[-1]
    assert (record.seq, record.kind, record.activity_kind) == (seq, "activity", "concerts")
    assert open_event(state) is not None
    # A record stored before Story 4.5 has no activity kind.
    stored = {"seq": 1, "month": 1, "event_id": "E-000", "event_version": 1, "option": 0}
    assert ChoiceRecord.model_validate(stored | {"stress": 0, "social": 0}).activity_kind is None
