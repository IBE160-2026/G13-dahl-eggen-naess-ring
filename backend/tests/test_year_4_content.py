"""Story 8.9: library v1's events for in-game year 4 (age 18, months 37-48).

The story's own items are E-320-E-359 and M-260-M-279 (#294's register). The content
check's gates count every event that covers the year; these tests pin what the story
itself adds, so a later edit that breaks its acceptance criteria is caught here.
"""

from app.shared.content.check import option_flags
from app.shared.content.check_runner import _drawable_in_year
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import DrawnArrival, Event, LibraryVersion, Option
from tests.content_fixtures import EFFECTS

YEAR_4_AGE = 18
ADULT = YEAR_4_AGE * 12
EVENTS = range(320, 360)
MESSAGES = range(260, 280)


def _library() -> LibraryVersion:
    return load_content(CONTENT_ROOT, EFFECTS).libraries["v1"]


def _number(item_id: str) -> int:
    return int(item_id.split("-", 1)[1])


def _year_4_events() -> dict[str, Event]:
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


def test_year_4_has_eight_flag_free_events_that_cover_the_year() -> None:
    """AC 1: at least 8 of the story's events count in the check's `events at age 18`
    gate: regular, not follow-ups, no required flags, covering 18y0m-18y11m, and an opener
    only with a month at 18 it can be drawn in."""
    content = load_content(CONTENT_ROOT, EFFECTS)
    library = content.libraries["v1"]
    figures = content.configs[library.manifest.config].figures
    drawable = [
        event.id
        for event in library.regular_events
        if _number(event.id) in EVENTS and _drawable_in_year(event, YEAR_4_AGE, figures)
    ]
    assert len(drawable) >= 8, drawable


def test_every_year_4_event_has_a_free_option_and_lk20_codes() -> None:
    """AC 1: every regular event has a free option, and each item carries its LK20 codes."""
    events = _year_4_events()
    assert events
    for event in events.values():
        assert any(option.is_free for option in event.options), event.id
        assert event.lk20 and "none" not in event.lk20, event.id


def test_year_4_pairs_are_met_by_the_reference_runs_and_have_a_free_way_out() -> None:
    """The story's three boomerang pairs: the option the reference runs take in each
    opener sets the flag its follow-up requires, so they meet the follow-up (FR-17,
    #386), and each follow-up has a free option that clears the flag."""
    events = _year_4_events()
    openers = [e for e in events.values() if e.boomerang and e.boomerang.role == "opener"]
    pairs = {e.boomerang.pair: e for e in openers if e.boomerang}
    assert len(pairs) == len(openers)
    # Fiks #488 made E-324 the opener of `loan_ads`, whose follow-up (E-395) is the fix's,
    # outside this story's range: it is pinned in test_content_for_freeze.py.
    assert set(pairs) == {"pay_later", "selling_speaker", "cabin_trip", "loan_ads"}
    for pair, opener in pairs.items():
        if pair == "loan_ads":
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


def test_every_mechanism_has_an_event_from_18() -> None:
    """FR-17: with year 4, every listed mechanism has a regular event reaching 18 or later
    (the before-18 sides are Stories 8.6-8.8's)."""
    library = _library()
    reaching = {m for e in library.regular_events if e.age.to_months >= ADULT for m in e.mechanisms}
    assert set(library.lists.mechanisms) <= reaching


def test_year_4_info_messages_arrive_at_18() -> None:
    """M-260-M-262: drawn info messages within age 18."""
    library = _library()
    messages = {id: m for id, m in library.messages.items() if _number(id) in MESSAGES}
    assert sorted(messages) == ["M-260", "M-261", "M-262"]
    for message in messages.values():
        assert message.kind == "info", message.id
        assert isinstance(message.arrival, DrawnArrival), message.id
        age = message.arrival.age
        assert ADULT <= age.from_months <= age.to_months <= ADULT + 11, message.id
