"""Story 8.8: library v1's events for in-game year 3 (age 17, months 25-36).

The story's own items are E-280-E-319 (#294's register; E-280-E-290 used). The content
check's gates count every event that covers the year; these tests pin what the story
itself adds, so a later edit that breaks its acceptance criteria is caught here.
"""

from app.shared.content.check import opener_months, option_flags, regular_take_months
from app.shared.content.check_runner import _drawable_in_year
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import Event, LibraryVersion, Option
from app.shared.engine.follow_ups import first_active_from, is_active
from app.shared.engine.state import LAST_MONTH, age_in_months
from tests.content_fixtures import EFFECTS

YEAR_3_AGE = 17
ADULT = 18 * 12
EVENTS = range(280, 320)


def _library() -> LibraryVersion:
    return load_content(CONTENT_ROOT, EFFECTS).libraries["v1"]


def _number(item_id: str) -> int:
    return int(item_id.split("-", 1)[1])


def _year_3_events() -> dict[str, Event]:
    return {e.id: e for e in _library().regular_events if _number(e.id) in EVENTS}


def _picked_by_reference(event: Event) -> Option:
    """The option the seeded reference runs take (`seeded_runs._event_option`): the first
    whose shown amount is 0, so no money in or out at the pick and none a month."""
    typed = [(o, o.typed_effects or []) for o in event.options]
    picked = next(
        (
            o
            for o, effects in typed
            if all(e.money() == 0 and e.monthly_cost() == 0 for e in effects)
        ),
        None,
    )
    assert picked is not None, f"{event.id}: no option the reference runs would take"
    return picked


def test_year_3_has_six_own_flag_free_events_that_cover_the_year() -> None:
    """AC 1: at least 6 of the story's events count in the check's `events at age 17`
    gate (regular, not follow-ups, no required flags, covering 17y0m-17y11m, and an opener
    only with a month at 17 it can be drawn in), and the year has at least 8."""
    content = load_content(CONTENT_ROOT, EFFECTS)
    library = content.libraries["v1"]
    figures = content.configs[library.manifest.config].figures
    drawable = [
        event.id
        for event in library.regular_events
        if _drawable_in_year(event, YEAR_3_AGE, figures)
    ]
    own = [id for id in drawable if _number(id) in EVENTS]
    assert len(own) >= 6, own
    assert len(drawable) >= 8, drawable


def test_every_year_3_event_has_two_free_options_and_lk20_codes() -> None:
    """AC 2 and FR-17: every event of the story has at least two options with no cost
    (#446: at least half the events before 18 need two), and each carries its LK20 codes."""
    events = _year_3_events()
    assert len(events) >= 11, sorted(events)
    for event in events.values():
        free = [option for option in event.options if option.is_free]
        assert len(free) >= 2, event.id
        assert event.lk20 and "none" not in event.lk20, event.id


def test_every_year_3_option_has_a_wellbeing_effect() -> None:
    """AC 2: every option moves stress or social life."""
    for event in _year_3_events().values():
        for index, option in enumerate(event.options):
            assert option.stress or option.social, f"{event.id} options[{index}]"


def test_year_3_pairs_are_met_by_the_reference_runs_and_have_a_free_way_out() -> None:
    """The story's two boomerang pairs: the option the reference runs take in each opener
    sets the flag its follow-up requires, so they meet the follow-up (FR-17, #386), each
    follow-up has a free option that clears the flag, and every option of it clears it."""
    events = _year_3_events()
    openers = [e for e in events.values() if e.boomerang and e.boomerang.role == "opener"]
    pairs = {e.boomerang.pair: e for e in openers if e.boomerang}
    assert len(pairs) == len(openers)
    # Fiks #488 made E-286 the opener of `volunteer_shift`, whose follow-up (E-394) is the
    # fix's, outside this story's range: it is pinned in test_content_for_freeze.py.
    assert set(pairs) == {"amusement_park", "chores_deal", "volunteer_shift"}
    for pair, opener in pairs.items():
        if pair == "volunteer_shift":
            continue
        follow_up = next(
            (
                e
                for e in events.values()
                if e.is_follow_up and e.boomerang and e.boomerang.pair == pair
            ),
            None,
        )
        assert follow_up is not None, pair
        assert set(follow_up.requires_flags) <= option_flags(_picked_by_reference(opener)), pair
        cleared = {
            effect.typed.changed_flag()
            for option in follow_up.options
            if option.is_free
            for effect in option.effects
            if effect.typed is not None and not effect.typed.flags_set()
        }
        assert set(follow_up.requires_flags) <= cleared, pair
        for index, option in enumerate(follow_up.options):
            clears = {
                effect.typed.changed_flag()
                for effect in option.effects
                if effect.typed is not None and not effect.typed.flags_set()
            }
            assert set(follow_up.requires_flags) <= clears, f"{follow_up.id} options[{index}]"


def test_year_3_gives_four_mechanisms_an_event_before_18() -> None:
    """FR-17 (`mechanisms_around_18`): the story's events give saving, wages, tax and the
    moped an event before 18."""
    reaching = {
        mechanism
        for event in _year_3_events().values()
        if event.age.from_months < ADULT
        for mechanism in event.mechanisms
    }
    assert {"saving_and_bsu", "wages_and_hours", "tax", "moped_and_licences"} <= reaching


def test_the_matrix_rows_hold_in_the_library() -> None:
    """The spec's I/O matrix: E-280 is drawn in months 25 and 28 and makes E-281 taken in
    months 31 or 34 (July or October), all inside E-281's age; E-288's paid option brings
    `pay_chores_deal` and clears the flag; E-289 and E-290 need a job and a moped."""
    content = load_content(CONTENT_ROOT, EFFECTS)
    library = content.libraries["v1"]
    figures = content.configs[library.manifest.config].figures
    events = _year_3_events()
    takes = regular_take_months(events["E-280"], figures)
    assert takes == [31, 34]
    follow_up = events["E-281"].age
    assert all(
        follow_up.from_months <= age_in_months(month) <= follow_up.to_months for month in takes
    )
    paid = events["E-288"].options[0].typed_effects or []
    assert [e.money() for e in paid if e.money()] == [figures.pay_chores_deal.value]
    assert {e.changed_flag() for e in paid} >= {"chores_deal_running"}
    assert events["E-289"].requires_flags == ["has_job"]
    assert events["E-290"].requires_flags == ["owns_moped"]


def test_the_flagged_events_can_be_drawn_and_the_tax_return_outlasts_any_follow_up() -> None:
    """E-289 and E-290 each have an active month in their age range. E-289 (the tax return,
    the only event before 18 with `tax` and MAT05-04) never rests on one month being free:
    for every opener in the library, every month it can be drawn in and every delay, the
    month its follow-up is taken in leaves E-289 another active month in its window
    (/code-review on PR #456: E-240, E-242 and E-006 can make a follow-up due in month 28)."""
    content = load_content(CONTENT_ROOT, EFFECTS)
    library = content.libraries["v1"]
    figures = content.configs[library.manifest.config].figures
    events = _year_3_events()
    windows: dict[str, set[int]] = {}
    for id in ("E-289", "E-290"):
        age = events[id].age
        windows[id] = {
            m
            for m in range(1, LAST_MONTH + 1)
            if is_active(figures, m) and age.from_months <= age_in_months(m) <= age.to_months
        }
        assert windows[id], id
    tax_months = windows["E-289"]
    openers = [e for e in library.regular_events if e.boomerang and e.boomerang.role == "opener"]
    assert openers
    for opener in openers:
        delay = opener.boomerang.delay if opener.boomerang else None
        assert delay is not None, opener.id
        for month in opener_months(opener, figures):
            for months in range(delay.min, delay.max + 1):
                taken = first_active_from(figures, month + months)
                assert tax_months - {taken}, (opener.id, month, months)
