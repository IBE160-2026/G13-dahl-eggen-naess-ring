"""Story 8.10: library v1's events for in-game year 5 (age 19, months 49-60).

The story's own items are E-360-E-374: #294 reserved E-360-E-399 for it, and the
unused E-375-E-399 went to later work (Fiks #488 uses E-380-E-395). The content check's gates count
every event that covers the year; these tests pin what the story itself adds, so a later
edit that breaks its acceptance criteria is caught here.
"""

from app.shared.content.check import option_flags
from app.shared.content.check_runner import _drawable_in_year
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import CrisisEvent, Event, LibraryVersion, Option
from tests.content_fixtures import EFFECTS

YEAR_5_AGE = 19
EVENTS = range(360, 375)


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


def _card_payable(option: Option) -> bool:
    for effect in option.effects:
        params = effect.params
        payable = (
            params.get("card_payable")
            if isinstance(params, dict)
            else getattr(params, "card_payable", False)
        )
        if payable:
            return True
    return False


def test_a_share_paid_to_a_friend_is_not_card_payable() -> None:
    """E-360, E-363 and E-369 pay a friend (Amir, Jonas, Ida), not a shop, so the money
    can't go on the card, as E-006 and E-335 (/code-review of PR #460)."""
    events = _year_5_events()
    for event_id in ("E-360", "E-363", "E-369"):
        paying = [o for o in events[event_id].options if not o.is_free]
        assert paying, event_id
        assert not any(_card_payable(o) for o in paying), event_id


def test_the_tax_return_comes_from_spring_to_autumn() -> None:
    """E-370 is 19y3m-19y9m: from when the tax return comes until it can no longer be
    corrected, so it spans more than one month a regular event can fall in (/code-review
    of PR #460; E-289 at 17)."""
    event = _year_5_events()["E-370"]
    assert (event.age.from_months, event.age.to_months) == (19 * 12 + 3, 19 * 12 + 9)


def test_years_4_and_5_have_a_second_crisis_event_per_adult_trigger() -> None:
    """Story 8.10 writes one more crisis event for each rule 8 trigger at 18-19 (E-372 to
    E-374), beside Story 7.7's starters, each with «ask family» and «ignore»."""
    crises = [e for e in _library().crisis_events if _number(e.id) in EVENTS]
    assert sorted(e.trigger for e in crises) == ["below_zero", "debt", "missed_minimum"]
    for crisis in crises:
        assert isinstance(crisis, CrisisEvent)
        assert (crisis.age.from_months, crisis.age.to_months) == (18 * 12, 19 * 12 + 11)
        assert crisis.engine_options.ask_family and crisis.engine_options.ignore, crisis.id
        assert crisis.lk20 and "none" not in crisis.lk20, crisis.id
