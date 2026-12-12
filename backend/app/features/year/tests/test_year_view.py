"""The `year` slice's view part and wellbeing row on a stub goal slice (Stories 4.1, 4.2
and 4.3). The matrices over the real kernel, played through the pipeline, are
`backend/tests/test_year_end.py` and `backend/tests/test_year_months.py`; a slice's tests
never import another slice (AD-21)."""

import uuid
from typing import Any

import pytest

from app.features.year import contrib
from app.features.year.engine.view import YearPart
from app.shared.engine.choices import record_choice
from app.shared.engine.content_model import ContentSet, EffectParams
from app.shared.engine.follow_ups import FollowUpsSection, ScheduledFollowUp
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, ClosedMonth, LedgerSection
from app.shared.engine.state import GameCore, new_state, section, with_section
from app.shared.engine.unlocks import is_open
from app.shared.engine.view import YEAR_END_MONEY, YearMoneyRow, view
from app.shared.engine.wellbeing import MonthWellbeing, WellbeingSection
from app.shared.tests.engine_fixtures import FOLLOW_UP_PAIR, config, content_set, library


def _money_row(vctx: Any) -> YearMoneyRow | None:
    return YearMoneyRow(id="goal.money", text="En linje om pengene.")


def _kernel(
    goal: str = "save_big",
    *,
    avatar_done: bool = True,
    gift_done: bool = True,
    money_row: bool = False,
) -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("goal")
    # Past the setup steps by default, so nothing is pending.
    builder.add_fact("life_goal", 10, lambda state: goal)
    builder.add_fact("avatar_done", 11, lambda state: avatar_done)
    builder.add_fact("gift_done", 12, lambda state: gift_done)
    if money_row:
        builder.add_row(YEAR_END_MONEY, 10, _money_row)
    builder.add_slice("year")
    contrib.contribute(builder)
    return builder.build()


def _state(kernel: Kernel, month: int, status: str = "active") -> Any:
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    core = section(state, GameCore).model_copy(update={"current_month": month, "status": status})
    parts = {"stress": 20, "free_time": 100, "social": 60}
    months = [MonthWellbeing(month=m, score=70, **parts) for m in range(1, month)]
    return with_section(with_section(state, core), WellbeingSection(months=months))


def _year(kernel: Kernel, state: Any) -> YearPart | None:
    shown = view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))
    return shown.year  # type: ignore[attr-defined, no-any-return]


def test_no_row_no_part() -> None:
    kernel = _kernel()
    shown = view(None, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))
    assert shown.year is None  # type: ignore[attr-defined]
    assert shown.year_end is False


def test_the_part_is_built_in_december_only() -> None:
    kernel = _kernel()
    for month in (1, 11, 13, 59):
        part = _year(kernel, _state(kernel, month))
        assert part is not None and part.end is None
    for month in (12, 24, 36, 48, 60):
        part = _year(kernel, _state(kernel, month))
        assert part is not None and part.end is not None, month
    part = _year(kernel, _state(kernel, 60, "completed"))
    assert part is not None and part.end is None


def test_the_wellbeing_row_is_the_slots_row_and_bands_the_average() -> None:
    kernel = _kernel()
    part = _year(kernel, _state(kernel, 12))
    assert part is not None and part.end is not None
    assert [row.model_dump() for row in part.end.changed] == [
        {"id": "year.wellbeing", "direction": "up", "text": "Snitt 70, mål 50.", "band": "good"}
    ]
    assert part.end.heading == "2026 er over"
    assert part.end.teaser is not None and part.end.teaser.option == "moped_licence"


def test_the_money_rows_are_the_slots_rows_in_order() -> None:
    """Story 3.2: the lines under the chips come from the `year_end.money` slot, so the
    `money` slice's expected BSU deduction shows without `year` importing it."""
    part = _year(_kernel(), _state(_kernel(), 12))
    assert part is not None and part.end is not None and part.end.money_rows == []
    kernel = _kernel(money_row=True)
    part = _year(kernel, _state(kernel, 12))
    assert part is not None and part.end is not None
    assert [row.model_dump() for row in part.end.money_rows] == [
        {"id": "goal.money", "text": "En linje om pengene."}
    ]


# --- /aaret (Story 4.2) ----------------------------------------------------------------------


def _with_ledger(state: Any, month: int, closed: list[ClosedMonth], totals: Any) -> Any:
    return with_section(state, LedgerSection(month=month, closed=closed, totals=totals))


def test_the_months_mark_closed_open_unknown_and_later_and_so_far_counts_from_may() -> None:
    kernel = _kernel()
    closed = [ClosedMonth(month=5, totals={"in": {"wage": 1500}, "out": {"costs": 493}})]
    running = {"in": {"other": 10}, "interest": {"earned": 12, "charged": 3}, "tax": {"tax": 4}}
    part = _year(kernel, _with_ledger(_state(kernel, 7), 7, closed, running))
    assert part is not None and part.end is None
    kinds = [
        None
        if entry is None
        else ("open" if entry.open else "unknown" if entry.unknown else "closed")
        for entry in part.months
    ]
    assert kinds == [*["unknown"] * 4, "closed", "unknown", "open", *[None] * 5]
    may, july = part.months[4], part.months[6]
    assert may is not None and may.figures is not None
    assert (may.month, may.name, may.label) == (5, "Mai", "mai")
    assert may.figures.money_in.model_dump() == {"amount": 1500, "text": "+1 500 kr"}
    assert may.figures.money_out.model_dump() == {"amount": -493, "text": "−493 kr"}
    assert july is not None and july.figures is not None
    assert (july.figures.interest_earned.amount, july.figures.interest_charged.amount) == (12, -3)
    assert july.figures.tax.text == "−4 kr"
    # Out counts the tax with `out` (review after merge, 2026-12-10): in is the gross wage.
    assert july.figures.money_out.model_dump() == {"amount": -4, "text": "−4 kr"}
    unknown = part.months[0]
    assert unknown is not None and unknown.figures is None and unknown.name == "Januar"
    # The year so far: May and July, counted from May.
    assert part.so_far.from_month_name == "mai"
    assert part.so_far.figures.money_in.amount == 1510
    assert part.so_far.figures.money_out.amount == -497
    assert part.so_far.figures.tax.amount == -4
    assert part.so_far.figures.interest_earned.amount == 12


def test_a_year_with_every_month_known_names_no_first_month() -> None:
    kernel = _kernel()
    closed = [ClosedMonth(month=m, totals={"in": {"wage": 100}}) for m in range(13, 15)]
    part = _year(kernel, _with_ledger(_state(kernel, 15), 15, closed, {}))
    assert part is not None
    assert part.so_far.from_month_name is None
    assert part.so_far.figures.money_in.amount == 200
    open_month = part.months[2]
    assert open_month is not None and open_month.open
    # «0 kr», no «+0 kr» (D3 in the Epic 4 retro).
    assert open_month.figures is not None and open_month.figures.money_in.text == "0 kr"


def test_the_life_bar_counts_the_open_month() -> None:
    kernel = _kernel()
    part = _year(kernel, _state(kernel, 13))
    assert part is not None
    assert [(age.age, age.months, age.current) for age in part.life] == [
        (15, 12, False),
        (16, 1, True),
        (17, 0, False),
        (18, 0, False),
        (19, 0, False),
    ]
    assert (part.life[1].label, part.life[1].months_text) == ("16 år", "1 av 12 måneder")


def test_a_completed_life_is_game_year_5_with_a_full_life_bar() -> None:
    kernel = _kernel()
    closed = [ClosedMonth(month=m, totals={"in": {"wage": 1}}) for m in range(49, 61)]
    state = _with_ledger(_state(kernel, 60, "completed"), 60, closed, {})
    part = _year(kernel, state)
    assert part is not None and part.end is None
    assert all(entry is not None and not entry.open for entry in part.months)
    assert [entry.month for entry in part.months if entry is not None] == list(range(49, 61))
    assert part.so_far.figures.money_in.amount == 12
    assert [age.months for age in part.life] == [12] * 5
    assert all(row.open for row in part.unlocks)


def test_the_unlocks_follow_the_table_and_leave_out_another_goals_row() -> None:
    part = _year(_kernel("save_big"), _state(_kernel("save_big"), 13))
    assert part is not None
    assert "experience" not in [row.option for row in part.unlocks]
    moped = next(row for row in part.unlocks if row.option == "moped_licence")
    assert moped.model_dump() == {
        "option": "moped_licence",
        "name": "name moped_licence",
        "age": 16,
        "age_text": "fra 16 år",
        "price": 12000,
        "price_text": "12 000 kr",
        "open": True,
    }
    car = next(row for row in part.unlocks if row.option == "car_licence")
    assert (car.open, car.price) == (False, 32500)
    kernel = _kernel("experience")
    rows = _year(kernel, _state(kernel, 13)).unlocks  # type: ignore[union-attr]
    assert [row.option for row in rows].index("experience") == 9


def test_the_full_time_jobs_post_it_opens_with_its_offer_in_54() -> None:
    """Story 5.3: offered in 54, starts in 55, so the post-it is open from 54."""
    kernel = _kernel()
    for month, expected in ((53, False), (54, True)):
        rows = _year(kernel, _state(kernel, month)).unlocks  # type: ignore[union-attr]
        job = next(row for row in rows if row.option == "full_time_job")
        assert job.open is expected, month


def test_the_experiences_post_it_leaves_the_list_after_its_last_month() -> None:
    """Story 5.4 (5.3's deferral): open through 56, gone from 57, as the offer is expired."""
    kernel = _kernel("experience")
    for month, shown in ((44, True), (56, True), (57, False), (60, False)):
        rows = _year(kernel, _state(kernel, month)).unlocks  # type: ignore[union-attr]
        experience = [row for row in rows if row.option == "experience"]
        assert bool(experience) is shown, month
        assert all(row.open for row in experience)


@pytest.mark.parametrize("goal", ["save_big", "debt_free", "experience"])
def test_an_open_option_has_an_open_post_it_and_no_teaser(goal: str) -> None:
    """Story 5.3's acceptance: in every month 1-60, an option `is_open` says is open (for
    the goal, before its last month) has an open post-it, and the teaser doesn't name it."""
    kernel = _kernel(goal)
    for month in range(1, 61):
        part = _year(kernel, _state(kernel, month))
        assert part is not None and part.recap is not None
        teaser = part.recap.teaser
        for row in part.unlocks:
            if is_open(config(), row.option, month, goal):  # type: ignore[arg-type]
                assert row.open, (month, row.option)
                assert teaser is None or teaser.option != row.option, (month, row.option)


# --- the recap (Story 4.3) -------------------------------------------------------------------


def test_an_active_life_has_the_recap_with_the_slots_facts_in_order() -> None:
    kernel = _kernel()
    state = with_section(
        _state(kernel, 23),
        LedgerSection(month=23, current=Balance(amount=1250), savings=Balance(amount=8000)),
    )
    part = _year(kernel, state)
    assert part is not None and part.recap is not None
    recap = part.recap
    assert recap.heading == "Hei, Ola"
    assert recap.lead == "Alt er likt."
    assert recap.scene.model_dump() == {"alt": "Speilet som før.", "marker": "Ola"}
    assert [row.model_dump() for row in recap.facts] == [
        {"id": "year.where", "label": "Her", "text": "November · 16 år · 2027"},
        {"id": "year.current", "label": "Bruk", "text": "1\u00a0250\u00a0kr"},
    ]
    assert recap.continue_label == "Videre i november"


def test_a_priced_teaser_shows_what_the_player_has() -> None:
    kernel = _kernel()
    state = with_section(
        _state(kernel, 12),
        LedgerSection(month=12, current=Balance(amount=250), savings=Balance(amount=9000)),
    )
    part = _year(kernel, state)
    assert part is not None and part.recap is not None
    teaser = part.recap.teaser
    assert teaser is not None and teaser.option == "moped_licence" and teaser.price == 12000
    assert part.recap.have is not None
    assert part.recap.have.model_dump() == {"amount": 9250, "text": "9\u00a0250\u00a0kr"}


def test_a_teaser_without_a_price_has_no_have() -> None:
    kernel = _kernel()
    part = _year(kernel, _state(kernel, 1))
    assert part is not None and part.recap is not None
    assert part.recap.teaser is not None and part.recap.teaser.price is None
    assert part.recap.have is None


def test_the_recap_hints_at_a_waiting_follow_up_once_nothing_is_left_to_unlock() -> None:
    """Story 5.5: a recap in month 56 (nothing left to unlock from 54) with a follow-up
    waiting shows the boomerang hint; with none waiting the ending; before 54 the unlock."""
    kernel = _kernel()
    item = ScheduledFollowUp(id="E-011", version=1, opener="E-010", opened=52, due=58)
    waiting = FollowUpsSection(items=[item])
    for month, kind in ((56, "boomerang"), (53, "unlock")):
        part = _year(kernel, with_section(_state(kernel, month), waiting))
        assert part is not None and part.recap is not None and part.recap.teaser is not None
        assert part.recap.teaser.kind == kind, month
    part = _year(kernel, _state(kernel, 56))
    assert part is not None and part.recap is not None and part.recap.teaser is not None
    assert part.recap.teaser.kind == "ending"
    # The view never carries a follow-up that hasn't arrived (AD-13): not its id, its
    # opener or its due month, anywhere.
    shown = view(
        with_section(_state(kernel, 56), waiting),
        content_set(),
        kernel,
        nickname="Ola",
        start_versions=("v1", "v1"),
    ).model_dump_json()
    assert "E-011" not in shown and "E-010" not in shown and "follow_up" not in shown
    # The year end passes the state too (built by hand: in play, month 60's opening
    # drops what still waits, so no December has one waiting with nothing to unlock).
    arrived = item.model_copy(update={"due": 60})
    part = _year(kernel, with_section(_state(kernel, 60), FollowUpsSection(items=[arrived])))
    assert part is not None and part.end is not None and part.end.teaser is not None
    assert part.end.teaser.kind == "boomerang"


def test_no_recap_during_a_setup_step_or_for_a_completed_life() -> None:
    steps = (
        (_kernel(avatar_done=False, gift_done=False), "setup_avatar"),
        (_kernel(gift_done=False), "setup_gift"),
    )
    for kernel, step in steps:
        state = _state(kernel, 1)
        shown = view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))
        # The setup step is what hides the recap, not something else pending.
        assert shown.pending == step
        part = _year(kernel, state)
        assert part is not None and part.recap is None
    kernel = _kernel()
    part = _year(kernel, _state(kernel, 60, "completed"))
    assert part is not None and part.recap is None


# --- the boomerang hint's flag check (#378) ---------------------------------------------------


class _Money(EffectParams):
    amount: int


class _Flag(EffectParams):
    flag: str
    text: str

    def flags_set(self) -> frozenset[str]:
        return frozenset({self.flag})


def _flag_kernel(flags: frozenset[str]) -> Kernel:
    """The year kernel with the content flags as a fact and stand-in handlers for the
    pair's effect kinds (only `flag_set` sets a flag)."""
    builder = KernelBuilder()
    builder.add_slice("goal")
    builder.add_fact("life_goal", 10, lambda state: "save_big")
    builder.add_fact("avatar_done", 11, lambda state: True)
    builder.add_fact("gift_done", 12, lambda state: True)
    builder.add_fact("content_flags", 13, lambda state: flags)
    for kind, params in (("money", _Money), ("flag_set", _Flag), ("flag_clear", _Flag)):
        builder.add_effect_handler(kind, params, lambda *_: True, lambda state, *_: state)
    builder.add_slice("year")
    contrib.contribute(builder)
    return builder.build()


@pytest.mark.parametrize(
    ("month", "flags", "kind"),
    [
        (56, frozenset({"lent_money"}), "boomerang"),
        (56, frozenset(), "ending"),
        (60, frozenset({"lent_money"}), "boomerang"),
        (60, frozenset(), "ending"),
    ],
)
def test_the_hint_is_left_out_once_the_openers_flag_is_cleared(
    month: int, flags: frozenset[str], kind: str
) -> None:
    """E-010's «Låne bort» set `lent_money` in 52; with it cleared the follow-up will be
    dropped `flag_cleared`, so the recap (56) and the year end (60) show no hint."""
    kernel = _flag_kernel(flags)
    item = ScheduledFollowUp(id="E-011", version=1, opener="E-010", opened=52, due=58)
    state = with_section(_state(kernel, month), FollowUpsSection(items=[item]))
    state, _ = record_choice(
        state, month=52, event_id="E-010", event_version=1, option=0, stress=0, social=0
    )
    content = ContentSet(
        configs={"v1": config()}, libraries={"v1": library(extra_events=FOLLOW_UP_PAIR)}
    )
    shown = view(state, content, kernel, nickname="Ola", start_versions=("v1", "v1"))
    part = shown.year  # type: ignore[attr-defined]
    assert part is not None
    teaser = part.end.teaser if month == 60 else part.recap.teaser
    assert teaser is not None and teaser.kind == kind
