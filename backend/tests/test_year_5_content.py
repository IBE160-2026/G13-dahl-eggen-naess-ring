"""Story 8.10: library v1's events for in-game year 5 (age 19, months 49-60).

The story's own items are E-360-E-399 (#294's register). The content check's gates count
every event that covers the year; these tests pin what the story itself adds, so a later
edit that breaks its acceptance criteria is caught here.
"""

from app.shared.content.check import option_flags
from app.shared.content.check_runner import _drawable_in_year
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import Event, LibraryVersion, Option
from tests.content_fixtures import EFFECTS

YEAR_5_AGE = 19
EVENTS = range(360, 400)


def _library() -> LibraryVersion:
    return load_content(CONTENT_ROOT, EFFECTS).libraries["v1"]


def _number(item_id: str) -> int:
    return int(item_id.split("-", 1)[1])


def _year_5_events() -> dict[str, Event]:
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


def test_year_5_has_eight_flag_free_events_that_cover_the_year() -> None:
    """AC 1: at least 8 of the story's events count in the check's `events at age 19`
    gate: regular, not follow-ups, no required flags, covering 19y0m-19y11m, and an opener
    only with a month at 19 it can be drawn in."""
    content = load_content(CONTENT_ROOT, EFFECTS)
    library = content.libraries["v1"]
    figures = content.configs[library.manifest.config].figures
    drawable = [
        event.id
        for event in library.regular_events
        if _number(event.id) in EVENTS and _drawable_in_year(event, YEAR_5_AGE, figures)
    ]
    assert len(drawable) >= 8, drawable


def test_every_year_5_event_has_a_free_option_and_lk20_codes() -> None:
    """AC 1: every regular event has a free option, and each item carries its LK20 codes."""
    events = _year_5_events()
    assert len(events) == 12
    for event in events.values():
        assert any(option.is_free for option in event.options), event.id
        assert event.lk20 and "none" not in event.lk20, event.id


def test_year_5_events_stay_within_age_19() -> None:
    """Every event of the story is for the player aged 19: its age range lies in
    19y0m-19y11m."""
    first, last = YEAR_5_AGE * 12, YEAR_5_AGE * 12 + 11
    for event in _year_5_events().values():
        assert first <= event.age.from_months <= event.age.to_months <= last, event.id


def test_year_5_pair_is_met_by_the_reference_runs_and_has_a_free_way_out() -> None:
    """The story's boomerang pair: the option the reference runs take in the opener sets
    the flag the follow-up requires (FR-17, #386), and each of the follow-up's free
    options clears it."""
    events = _year_5_events()
    openers = [e for e in events.values() if e.boomerang and e.boomerang.role == "opener"]
    pairs = {e.boomerang.pair: e for e in openers if e.boomerang}
    assert len(pairs) == len(openers)
    assert set(pairs) == {"headphones_complaint"}
    for pair, opener in pairs.items():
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
        for option in follow_up.options:
            if not option.is_free:
                continue
            cleared = {
                effect.typed.changed_flag()
                for effect in option.effects
                if effect.typed is not None and not effect.typed.flags_set()
            }
            assert set(follow_up.requires_flags) <= cleared, (pair, option.text)
