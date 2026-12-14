"""Fiks #488 and #457: library v1's content for the freeze's run gates. H3 (#529) adds a
test that an event's one-off pay has its own ending tip.

The fix adds boomerang pairs so the seeded runs meet at least 3 follow-ups on average
(`follow_ups_per_run`, FR-17), invitations so no game year runs out of them
(`months_without_invitation`, FR-55), and car events for `borrows_car` (#457). The content
check measures the gates; these tests pin what the fix itself adds, so a later edit that
breaks it is caught here. They read v1, as the year tests do.
"""

from app.features.life.engine.effects import MoneyParams
from app.shared.content.check import option_flags
from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import Event, LibraryVersion, Option
from app.shared.engine.state import age_in_months
from tests.content_fixtures import EFFECTS

LAST_AGE = 19 * 12 + 11
ADULT = 18 * 12
# The fix's pairs: opener, follow-up, and whether the opener needs the borrowed car.
PAIRS = {
    "cat_sitting": ("E-380", "E-381"),
    "lent_bike": ("E-382", "E-383"),
    "concert_planned": ("E-384", "E-385"),
    "gift_pool": ("E-386", "E-387"),
    "club_trial": ("E-391", "E-392"),
    "skin_care_wait": ("E-246", "E-393"),
    "volunteer_shift": ("E-286", "E-394"),
    "loan_ads": ("E-324", "E-395"),
    "lift_promised": ("E-388", "E-389"),
}
CAR_EVENTS = ("E-388", "E-390")
# Follow-ups whose age ran out before month 60, so crises pushed them out of the game
# (#488; #502 added E-241, E-243 and E-288, and left E-281, whose drop is harmless).
WIDENED = ("E-201", "E-203", "E-205", "E-241", "E-243", "E-288")
# The openers' ages, pinned: spreading the pairs over a few game years each is what lifts
# `follow_ups_per_run` without two random runs sharing most pairs (`random_pair_overlap`).
OPENER_AGES = {
    "E-380": ("15y0m", "17y11m"),
    "E-382": ("15y0m", "17y11m"),
    "E-384": ("17y0m", "19y11m"),
    "E-386": ("15y0m", "18y11m"),
    "E-391": ("15y0m", "17y11m"),
    "E-246": ("16y0m", "16y11m"),
    "E-286": ("17y0m", "17y11m"),
    "E-324": ("18y0m", "18y11m"),
    "E-388": ("18y0m", "19y11m"),
}
# Existing events the fix made openers: a mechanics change, so version 2.
CONVERTED = ("E-246", "E-286", "E-324")
INVITATIONS = {
    "M-290": "A-030",
    "M-291": "A-031",
    "M-292": "A-032",
    "M-293": "A-033",
    "M-294": "A-034",
}


def _library() -> LibraryVersion:
    return load_content(CONTENT_ROOT, EFFECTS).libraries["v1"]


def _events() -> dict[str, Event]:
    return {e.id: e for e in _library().regular_events}


def _picked_by_reference(event: Event) -> Option:
    """The option the seeded reference runs take (`seeded_runs._event_option`): the first
    one with no money in or out that `event_choice` can pick (not answered by its own
    action). No new option is locked, since none needs a flag or money."""
    for option in event.options:
        effects = option.typed_effects or []
        if any(e.own_action() is not None for e in effects):
            continue
        if all(e.money() == 0 and e.monthly_cost() == 0 for e in effects):
            return option
    raise AssertionError(f"{event.id}: no option the reference runs would take")


def _clears(option: Option) -> set[str]:
    return {
        effect.typed.changed_flag()
        for effect in option.effects
        if effect.typed is not None and not effect.typed.flags_set()
    }


def test_each_pair_opens_on_the_reference_pick_and_every_follow_up_option_clears_it() -> None:
    """The option the reference runs take in each opener sets the flag its follow-up
    requires (FR-17, #386), a «no» (the last option) opens nothing, so the same-seed pairs
    differ (FR-43), and every option of the follow-up clears the flag."""
    events = _events()
    for pair, (opener_id, follow_up_id) in PAIRS.items():
        opener, follow_up = events[opener_id], events[follow_up_id]
        assert opener.boomerang and opener.boomerang.role == "opener", opener_id
        assert opener.boomerang.pair == pair, opener_id
        assert follow_up.boomerang and follow_up.boomerang.role == "follow_up", follow_up_id
        assert follow_up.boomerang.pair == pair, follow_up_id
        required = set(follow_up.requires_flags) - {"borrows_car"}
        assert required, follow_up_id
        if opener_id not in CAR_EVENTS:
            assert required <= option_flags(_picked_by_reference(opener)), pair
        assert not required & option_flags(opener.options[-1]), pair
        for index, option in enumerate(follow_up.options):
            assert required <= _clears(option), f"{follow_up_id} options[{index}]"
        assert any(option.is_free for option in follow_up.options), follow_up_id


def test_the_fix_s_follow_ups_last_the_game() -> None:
    """A pushed-out follow-up is dropped when its age has run out (FR-46c), so every
    follow-up the fix adds or widens runs to 19y11m."""
    events = _events()
    for _, follow_up_id in PAIRS.values():
        assert events[follow_up_id].age.to_months == LAST_AGE, follow_up_id
    for follow_up_id in WIDENED:
        event = events[follow_up_id]
        assert event.is_follow_up and event.age.to_months == LAST_AGE, follow_up_id
        assert event.version == 2, follow_up_id


def test_the_new_events_before_18_have_two_free_options() -> None:
    """FR-17: a player with NOK 0 has a real choice, so each new event that can come before
    18 has two options with no cost."""
    events = _events()
    new = {e for pair in PAIRS.values() for e in pair} | {"E-390"}
    for event_id in sorted(new):
        event = events[event_id]
        if event.age.from_months >= ADULT:
            continue
        free = [option for option in event.options if option.is_free]
        assert len(free) >= 2, event_id


def test_the_car_events_need_the_borrowed_car() -> None:
    """#457: the car events come only while the player borrows the parents' car, from 18."""
    events = _events()
    for event_id in CAR_EVENTS:
        event = events[event_id]
        assert "borrows_car" in event.requires_flags, event_id
        assert event.age.from_months >= ADULT, event_id
        assert "moped_and_licences" in event.mechanisms, event_id


def test_the_new_invitations_cover_every_age() -> None:
    """FR-55: the new invitations need no flag and cover 15-19, so every game year's pool
    grows by five and no year runs out (`months_without_invitation`)."""
    library = _library()
    for message_id, activity_id in INVITATIONS.items():
        message = library.messages[message_id]
        activity = library.activities[activity_id]
        assert message.kind == "invitation" and message.activity == activity_id, message_id
        arrival = message.arrival
        assert arrival.age.from_months == age_in_months(1), message_id
        assert arrival.age.to_months == LAST_AGE, message_id
        assert not arrival.requires_flags and not arrival.blocks_flags, message_id
        assert activity.availability == "invitation" and not activity.requires_flags
        assert activity.age.from_months == age_in_months(1)
        assert activity.age.to_months == LAST_AGE


def _months(age: str) -> int:
    years, months = age.removesuffix("m").split("y")
    return int(years) * 12 + int(months)


def test_the_openers_keep_their_ages_and_the_converted_ones_are_v2() -> None:
    """The seeded runs' follow-ups per run rest on where the openers sit (FR-17, #488); the
    content check only warns while v1 is unfrozen, so the ages are pinned here."""
    events = _events()
    for opener_id, (start, end) in OPENER_AGES.items():
        age = events[opener_id].age
        assert (age.from_months, age.to_months) == (_months(start), _months(end)), opener_id
    for opener_id in CONVERTED:
        assert events[opener_id].version == 2, opener_id


def _money(option: Option) -> int:
    """The option's money effects summed; each must be typed, so none counts as 0 unseen."""
    total = 0
    for effect in option.effects:
        if effect.kind == "money":
            assert isinstance(effect.typed, MoneyParams), effect
            total += effect.typed.amount
    return total


def test_an_events_one_off_pay_has_its_own_ending_tip() -> None:
    """H3 (#529): an event's own money effect is a one-off amount, never a wage, so an
    option that pays money under `wages_and_hours` (the first mechanism) has its own
    `ending_text`; else the ending's tip would be T-431, «Lønn som kommer hver måned …»."""
    paying = [
        (f"{event.id} option {index}", option)
        for event in _events().values()
        if event.mechanisms[0] == "wages_and_hours"
        for index, option in enumerate(event.options)
        if _money(option) > 0
    ]
    assert paying, "no option pays money under wages_and_hours: the guard checks nothing"
    assert [name for name, option in paying if option.ending_text is None] == []
