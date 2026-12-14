"""The content check (FR-58, AD-7): `python -m app.cli content check`.

The last test runs the check on the repo's own content, the one test allowed to
read `content/config/v1` and `content/library/v1` (AD-7): the starter set's size
is a property of library v1, so the content check, not a worked example, asserts it.
"""

from collections.abc import Iterable
from pathlib import Path
from types import MappingProxyType

import pytest

from app import cli, seeded_runs
from app.features.credit.engine.view import warning_info
from app.features.life.engine.gift import eligible_gift_options
from app.shared.content.check import EffectHandlers
from app.shared.content.check_runner import (
    CRISIS_GATE,
    CRISIS_TRIGGER_AGES,
    GAME_AGES,
    GATE_KINDS,
    OFFER_GATE,
    PLAYTEST_MINIMUM,
    WAIVABLE_GATES,
    GateResult,
    invitation_year_gate,
    run_content_check,
    year_gate,
)
from app.shared.content.loader import collect_content, load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import (
    ContentIdMissing,
    CrisisEvent,
    DrawnArrival,
    DrawnOfferArrival,
    EffectParams,
    FamilyGiftArrival,
    OfferArrival,
    OptionCondition,
    RoomState,
)
from app.shared.engine.kernel import EffectHandler
from app.shared.tests.engine_fixtures import (
    ROOM_LAYERS,
    UNLOCK_TABLE,
    WORK_VALUES,
    crisis_event,
    expected_gift_options,
    flag_clear,
    flag_set,
    money,
    room_states,
)
from tests.content_fixtures import (
    EFFECTS,
    FAMILY_HELP_KIND,
    Tree,
    crisis_events,
    event,
    family_event,
    message,
    open_options,
)


@pytest.fixture
def tree(tmp_path: Path) -> Tree:
    return Tree(tmp_path / "content")


def test_valid_tree_passes_and_size_gates_only_warn(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    for figure in ("check_min_regular_events", "check_min_boomerang_pairs"):
        tree.configs["v1"]["figures"][figure]["value"] = 50
    root = tree.write()
    assert cli.main(["content", "check", "--root", str(root), "--no-runs"]) == 0
    out = capsys.readouterr().out
    assert "WARN  library/v1: regular events [regular_events]: 3 (minimum 50)" in out
    assert "WARN  library/v1: boomerang pairs [boomerang_pairs]: 1 (minimum 50)" in out
    # Story 5.3: the fixture table has 8 rows with offer months and no offer message.
    assert "WARN  library/v1: offer rows with a message [offer_messages]: 0 (minimum 8)" in out
    # Story 8.11: the tree has no invitation, and no event of `fixed_costs`.
    assert "WARN  library/v1: invitation activities [invitation_activities]: 0 (minimum 12)" in out
    assert "WARN  library/v1: invitations at age 15 [invitations_per_year]: 0 (minimum 1)" in out
    assert (
        "WARN  library/v1: mechanisms before and after 18 [mechanisms_around_18]: 1 (minimum 2); "
        "missing: fixed_costs (before 18 and from 18)"
    ) in out
    # Story 10.3: the tree has no crisis event.
    assert (
        "WARN  library/v1: crisis events per trigger and age [crisis_events]: 0 (minimum 9); "
        "missing: below_zero at 15, below_zero at 16"
    ) in out
    assert "content check passed: 0 schema errors, 0 failed gates, 11 warnings" in out
    assert "content check took " in out


def test_size_gates_fail_once_the_library_is_frozen(tree: Tree) -> None:
    tree.configs["v1"]["figures"]["check_min_regular_events"]["value"] = 50
    tree.freeze()
    report = run_content_check(tree.write(), EFFECTS)
    assert report.errors == []
    gate = report.gate("v1", "regular events")
    assert (gate.actual, gate.limit, gate.passed, gate.blocking) == (3, 50, False, True)
    assert (gate.id, gate.kind, gate.status) == ("regular_events", "size", "FAIL")
    assert not report.ok
    assert cli.main(["content", "check", "--root", str(tree.root), "--no-runs"]) == 1


def _offer(id: str, option: str) -> dict[str, object]:
    arrival = {"type": "offer", "option": option}
    return message(id, "Tilbud til {nickname}.", arrival) | {"kind": "offer"}


def test_the_offer_gate_counts_rows_with_an_offer_message(tree: Tree) -> None:
    """Story 5.3: every FR-18 row with offer months needs its offer message; the gate
    counts the rows that have one, and warns while the library is unfrozen."""
    tree.library["messages"]["M-007"] = _offer("M-007", "credit_card")
    tree.library["messages"]["M-008"] = _offer("M-008", "summer_job")
    tree.library["options"] = open_options("credit_card", "summer_job")
    report = run_content_check(tree.write(), EFFECTS)
    assert report.errors == []
    gate = report.gate("v1", OFFER_GATE)
    assert (gate.actual, gate.limit, gate.passed, gate.blocking) == (2, 8, False, False)
    assert report.ok


def test_the_offer_gate_fails_once_the_library_is_frozen(tree: Tree) -> None:
    for figure in ("check_min_regular_events", "check_min_events_per_year"):
        tree.configs["v1"]["figures"][figure]["value"] = 1
    tree.configs["v1"]["figures"]["check_min_boomerang_pairs"]["value"] = 1
    tree.freeze()
    report = run_content_check(tree.write(), EFFECTS)
    assert report.errors == []
    gate = report.gate("v1", OFFER_GATE)
    assert (gate.id, gate.kind, gate.failed) == ("offer_messages", "minimum", True)
    assert not report.ok


def test_the_offer_gate_passes_when_every_offer_row_has_its_message(tree: Tree) -> None:
    table = tree.configs["v1"]["figures"]["unlock_table"]["value"]
    offered = [row["option"] for row in table if row.get("offers")]
    for index, option in enumerate(offered, start=10):
        tree.library["messages"][f"M-0{index}"] = _offer(f"M-0{index}", option)
    tree.library["options"] = open_options(*offered)
    gate = run_content_check(tree.write(), EFFECTS).gate("v1", OFFER_GATE)
    assert (gate.actual, gate.limit, gate.passed) == (8, 8, True)


def test_schema_error_fails_the_check(tree: Tree, capsys: pytest.CaptureFixture[str]) -> None:
    tree.configs["v1"]["figures"]["wellbeing_threshold"]["value"] = 0.4
    assert cli.main(["content", "check", "--root", str(tree.write()), "--no-runs"]) == 1
    out = capsys.readouterr().out
    assert "ERROR config/v1/figures.yaml: wellbeing_threshold.value: 0.4 is a float" in out


def test_a_room_layer_with_two_matching_states_fails_the_check(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    tree.library["room"]["R-002"]["requires"] = []
    assert cli.main(["content", "check", "--root", str(tree.write()), "--no-runs"]) == 1
    out = capsys.readouterr().out
    assert (
        "ERROR library/v1/room: room layer 'moped': with no flags set, 2 (R-001, R-002) of "
        "its states match; exactly one must"
    ) in out


@pytest.mark.parametrize("ending", ["s", "'", "’"])
def test_a_nickname_with_a_genitive_ending_fails_the_check(
    tree: Tree, capsys: pytest.CaptureFixture[str], ending: str
) -> None:
    """FR-54: «{nickname}s», «{nickname}'» and «{nickname}’» fail, naming file and key."""
    tree.library["texts"]["T-001"]["text"] = f"Hei, {{nickname}}{ending} liv"
    tree.library["messages"]["M-001"]["text"] = f"Det er {{nickname}}{ending} tur."
    tree.library["events"]["E-001"]["options"][1]["text"] = f"{{nickname}}{ending} valg"
    assert cli.main(["content", "check", "--root", str(tree.write()), "--no-runs"]) == 1
    out = capsys.readouterr().out
    genitive = (
        f"the nickname can't take a genitive ending («{{nickname}}{ending}»); no ending "
        "reads right for every nickname, so write «du» or «din» instead"
    )
    assert f"ERROR library/v1/texts/T-001.yaml: text: {genitive}" in out
    assert f"ERROR library/v1/messages/M-001.yaml: text: {genitive}" in out
    assert f"ERROR library/v1/events/E-001.yaml: options[1].text: {genitive}" in out


def test_the_nickname_with_no_ending_passes(tree: Tree) -> None:
    tree.library["texts"]["T-001"]["text"] = "Hei, {nickname}! Sier du {nickname} - eller du?"
    assert run_content_check(tree.write(), EFFECTS).errors == []


def _disclosure_text(tree: Tree, key: str) -> dict[str, object]:
    """The tree's `disclosure` text with `key`."""
    texts = tree.library["texts"].values()
    return next(t for t in texts if (t["kind"], t["key"]) == ("disclosure", key))


def test_a_disclosure_may_name_a_year_and_a_month(tree: Tree) -> None:
    """Story 9.3 (AD-13): a disclosure names the real dates its figures come from."""
    _disclosure_text(tree, "d2")["text"] = "Satsen er fra 1. april 2026."
    assert run_content_check(tree.write(), EFFECTS).errors == []


def test_a_disclosure_still_follows_the_other_text_rules(tree: Tree) -> None:
    """Only the year and month rules skip a disclosure: an amount and a placeholder fail."""
    item = _disclosure_text(tree, "d2")
    item["text"] = "Det koster 500 kr i april 2026 for {nickname}."
    item["placeholders"] = ["nickname"]
    errors = run_content_check(tree.write(), EFFECTS).errors
    where = f"library/v1/texts/{item['id']}.yaml"
    assert errors == [
        f"{where}: placeholders: kind 'disclosure' can't use {{nickname}} in 'd2' (allowed: none)",
        f"{where}: text: game text can't write an amount ('500 kr'); "
        "the engine writes amounts through a placeholder",
    ]


def test_another_kind_still_cant_name_a_year(tree: Tree) -> None:
    tree.library["texts"]["T-001"]["text"] = "Hei, {nickname}, i 2026"
    errors = run_content_check(tree.write(), EFFECTS).errors
    assert [error.split(": ", 2)[1] for error in errors] == ["text"]


def test_every_disclosure_must_be_in_exactly_one_group(tree: Tree) -> None:
    """Story 9.3: «Om tallene» lists all 26, each once."""
    groups = tree.library["lists"]["disclosure_groups"]
    groups[0]["items"] = [item for item in groups[0]["items"] if item["id"] != "D3"]
    groups[1]["items"].append({"id": "D20", "title": "Igjen"})
    errors = run_content_check(tree.write(), EFFECTS).errors
    assert errors == [
        "library/v1/lists.yaml: disclosure_groups: 'D20' is listed 2 times",
        "library/v1/lists.yaml: disclosure_groups: 'D3' isn't in any group",
    ]


def test_a_library_with_no_disclosure_groups_fails(tree: Tree) -> None:
    del tree.library["lists"]["disclosure_groups"]
    errors = run_content_check(tree.write(), EFFECTS).errors
    assert len(errors) == 26
    assert errors[0] == "library/v1/lists.yaml: disclosure_groups: 'D1' isn't in any group"


def test_a_disclosure_id_outside_d1_d26_fails(tree: Tree) -> None:
    tree.library["lists"]["disclosure_groups"][1]["items"].append({"id": "D27", "title": "Ny"})
    errors = run_content_check(tree.write(), EFFECTS).errors
    assert len(errors) == 1
    assert errors[0].startswith("library/v1/lists.yaml: disclosure_groups[1].items[13].id: ")


def test_events_per_year_count_only_drawable_events(tree: Tree) -> None:
    events = tree.library["events"]
    events["E-001"]["age"] = {"from": "16y0m", "to": "17y11m"}
    report = run_content_check(tree.write(), EFFECTS)
    # E-002 (the opener) covers every year; E-001 covers 16 and 17; E-003 is a follow-up.
    counts = {age: report.gate("v1", year_gate(age)).actual for age in GAME_AGES}
    assert counts == {15: 1, 16: 2, 17: 2, 18: 1, 19: 1}


def test_events_per_year_leave_out_events_that_require_a_flag(tree: Tree) -> None:
    before = run_content_check(tree.write(), EFFECTS)
    # Not a follow-up, covers every year, but needs a flag: not drawable for everyone.
    tree.library["events"]["E-004"] = event("E-004", requires_flags=["other_flag"])
    after = run_content_check(tree.write(), EFFECTS)
    assert after.errors == []
    assert after.gate("v1", "regular events").actual == 4
    for age in GAME_AGES:
        gate = year_gate(age)
        assert after.gate("v1", gate).actual == before.gate("v1", gate).actual, age


# --- boomerang reach and the notes (Story 5.5, #179) ------------------------------------
# The tree's pair: E-002 opens (every age, delay 2-4), E-003 follows. Active months are 4,
# 7, 10, ... 58, so E-002 is drawable in 4-52 and E-003 arrives in 7-58 on the schedule.


def test_a_follow_up_whose_age_misses_a_month_its_opener_can_bring_it_fails(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    # From month 4 (delay 2-4) it arrives in 7 or 10, and from 7 in 10 or 13; 16y0m is 13.
    tree.library["events"]["E-003"]["age"] = {"from": "16y0m", "to": "19y11m"}
    report = run_content_check(tree.write(), EFFECTS)
    assert report.errors == [
        "library/v1/events/E-003.yaml: age: 16y0m-19y11m misses month(s) 7, 10, where it "
        "can arrive after its opener E-002"
    ]
    assert cli.main(["content", "check", "--root", str(tree.root), "--no-runs"]) == 1
    assert "ERROR library/v1/events/E-003.yaml: age: 16y0m-19y11m" in capsys.readouterr().out


def test_a_follow_up_that_ends_before_its_latest_month_fails(tree: Tree) -> None:
    # From 52 (delay 2-4) it arrives in 55 or 58; 19y5m is month 54.
    tree.library["events"]["E-003"]["age"] = {"from": "15y0m", "to": "19y5m"}
    assert run_content_check(tree.write(), EFFECTS).errors == [
        "library/v1/events/E-003.yaml: age: 15y0m-19y5m misses month(s) 55, 58, where it "
        "can arrive after its opener E-002"
    ]


def test_an_opener_that_is_never_drawable_fails(tree: Tree) -> None:
    # 19y8m-19y11m is months 57-60: only 58 is active, and 58 + 4 lands past 58.
    tree.library["events"]["E-002"]["age"] = {"from": "19y8m", "to": "19y11m"}
    assert run_content_check(tree.write(), EFFECTS).errors == [
        "library/v1/events/E-002.yaml: boomerang.delay: the opener is never drawable: no "
        "active month in its age range lets its longest delay (4 months) land by the last "
        "active month"
    ]


def test_the_check_notes_pushed_out_months_and_lk20_without_failing(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    report = run_content_check(tree.write(), EFFECTS)
    # A follow-up that fits every month it may be pushed to gets no note.
    assert report.notes == []
    # Story 8.11 (#378): the LK20 report counts the gift event too (E-000 has SAF01-05).
    assert report.reports == ["library/v1: LK20 aims covered: 2 of 2 (MAT01-06, SAF01-05)"]
    tree.library["events"]["E-000"]["lk20"] = ["MAT01-06"]
    assert run_content_check(tree.write(), EFFECTS).reports == [
        "library/v1: LK20 aims covered: 1 of 2 (MAT01-06); not covered: SAF01-05"
    ]
    # Ending at 19y9m (month 58) it fits every regular month, but not 59 or 60.
    tree.library["events"]["E-003"]["age"] = {"from": "15y0m", "to": "19y9m"}
    assert cli.main(["content", "check", "--root", str(tree.write()), "--no-runs"]) == 0
    out = capsys.readouterr().out
    assert "NOTE  library/v1: follow-up E-003: if pushed out, its age range drops it in 59, 60" in (
        out
    )
    assert "content check passed: 0 schema errors" in out


def test_fingerprint_command_prints_every_version(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["content", "fingerprint", "--root", str(tree.write())]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[0] for line in lines] == ["config/v1", "config/test-v1", "library/v1"]


def test_repo_content_passes_the_content_check() -> None:
    report = run_content_check(CONTENT_ROOT, EFFECTS)
    assert report.errors == []
    assert report.ok

    # The starter set (Story 2.1): at least 8 regular events, at least two drawable
    # events in every in-game year from 15 to 19, and one boomerang pair.
    assert report.gate("v1", "regular events").actual >= 8
    for age in GAME_AGES:
        assert report.gate("v1", year_gate(age)).actual >= 2, age
    assert report.gate("v1", "boomerang pairs").actual >= 1
    # Story 5.3: the offer gate warns while v1 is unfrozen. Story 5.4 adds the
    # experience's offer message (M-040) and its open option, and Story 6.3 the part-time
    # and full-time jobs' (M-020, M-021, with their items), Story 6.4 the summer job's
    # (M-022), Story 7.1 the card's (M-070), Story 8.2 the moped licence's (M-080),
    # Story 8.5 the car licence's (M-180) and #431 the consumer loan's (M-130, a plain
    # offer with no item): all 8 rows have one. test-v1 has none (its seeds stay).
    offers = report.gate("v1", OFFER_GATE)
    assert (offers.actual, offers.limit, offers.passed) == (8, 8, True)
    assert report.gate("test-v1", OFFER_GATE).actual == 0
    # Story 10.3 (#406): both libraries have a crisis event for each rule 8 trigger at
    # each age it can occur.
    for name in ("v1", "test-v1"):
        crisis = report.gate(name, CRISIS_GATE)
        assert (crisis.actual, crisis.limit) == (9, 9), name
    # Story 5.5: v1's one pair (E-006, E-007) is reachable as tuned and fits every month
    # it may be pushed to (no note), and the check reports the LK20 aims without failing.
    assert not any("follow-up E-007" in note for note in report.notes)
    assert any(line.startswith("library/v1: LK20 aims covered: ") for line in report.reports)
    # Story 8.11: v1's 15 invitation activities (Story 6.2) pass FR-17's 12, and every
    # in-game year has at least 6 invitations covering it; test-v1 has none and warns.
    assert report.gate("v1", "invitation activities").passed
    for age in GAME_AGES:
        assert report.gate("v1", invitation_year_gate(age)).passed, age
    assert not report.gate("test-v1", "invitation activities").passed
    # No run gate without the runs (`test_seeded_runs.py` plays them).
    assert not any(gate.id == "open_options" for gate in report.gates)

    content = load_content(CONTENT_ROOT, EFFECTS)
    assert {"v1", "test-v1"} <= set(content.configs)
    # The shipped FR-18 table is the one every engine test reads (Story 5.3): months,
    # offer months and the last month.
    for name in ("v1", "test-v1"):
        table = content.configs[name].figures.unlock_table.value
        assert [row.model_dump(exclude_defaults=True) for row in table] == UNLOCK_TABLE, name
    # A crisis event (Story 7.7) has steps and engine options, not authored options.
    assert all(
        event.options
        for event in content.libraries["v1"].events.values()
        if not isinstance(event, CrisisEvent)
    )

    # Config v1 carries every figure with its Rule Set row, source and date.
    figures = content.configs["v1"].figures
    for name, figure in figures:
        assert figure.rule_set_row and figure.source and figure.seen, name
    # Story 6.3: both configs carry the jobs, rates, limits and evenings the engine tests
    # read (Rule Set «Job hours», «Hourly wage», «Working-hour limits», «Activity slots»).
    for name in ("v1", "test-v1"):
        shipped = content.configs[name].figures
        for key, value in WORK_VALUES.items():
            dumped = getattr(shipped, key).model_dump(mode="json")["value"]
            assert dumped == value, (name, key)
    assert figures.start_year.value == 2026
    assert figures.wellbeing_threshold.value == 50
    assert figures.wellbeing_band_offset.value == 10
    assert figures.wellbeing_changes.value.model_dump() == {
        "rise": 5,
        "rise_stop": 50,
        "crisis_rise": 10,
        "fall": 5,
        "fall_floor": 20,
        "spending_social": 2,
        "free_time_low": 50,
        "free_time_social": 5,
        "social_low": 20,
    }
    assert figures.wellbeing_activity_limits.value.model_dump() == {"each": 10, "total": 15}
    assert figures.active_months.value == [1, 4, 7, 10]
    assert (
        figures.pengegave_min.value,
        figures.pengegave_max.value,
        figures.pengegave_step.value,
    ) == (10_000, 30_000, 1_000)


def test_repo_gift_event_shows_the_decided_options_for_every_amount() -> None:
    """v1's E-000 against spec 2.3's Design Notes table, for every amount config v1 draws."""
    content = load_content(CONTENT_ROOT, EFFECTS)
    gift = content.libraries["v1"].gift_event()
    figures = content.configs[content.libraries["v1"].manifest.config].figures
    amounts = range(
        figures.pengegave_min.value, figures.pengegave_max.value + 1, figures.pengegave_step.value
    )
    for amount in amounts:
        assert eligible_gift_options(gift, amount) == expected_gift_options(amount), amount


def test_repo_room_has_v1s_three_layers_with_their_states() -> None:
    """v1's `room/` against spec 8.1: moped, licence and phone, in that order."""
    library = load_content(CONTENT_ROOT, EFFECTS).libraries["v1"]
    assert library.lists.room_layers == ["moped", "licence", "phone"]
    states = {
        layer: [s.state for s in library.room_states(layer)]
        for layer in ("moped", "licence", "phone")
    }
    assert states == {
        "moped": ["none", "owned"],
        "licence": ["none", "moped", "car"],
        "phone": ["whole", "cracked", "used"],
    }
    assert {"phone_cracked", "phone_used"} <= library.lists.flag_names - library.lists.derived_flags


# What draws the room and decides its coverage; the texts are content (NFR-8) in v1 and
# may be test wording elsewhere.
_ROOM_FIELDS = ("id", "version", "layer", "state", "requires", "blocks", "picture")


def test_the_rooms_three_copies_agree_outside_their_texts() -> None:
    """#289: the room is kept by hand in v1, in test-v1 (which the seed users play, and
    Vitest's view fixtures are dumped from them) and in the engine fixtures (`ROOM_LAYERS`,
    `room_states()`, which the engine tests use), so a change to v1's room that misses a
    copy fails here, naming the copy."""
    content = load_content(CONTENT_ROOT, EFFECTS)

    def shape(layers: list[str], states: Iterable[RoomState]) -> object:
        rows = sorted(tuple(getattr(s, f) for f in _ROOM_FIELDS) for s in states)
        return (list(layers), rows)

    v1 = content.libraries["v1"]
    expected = shape(v1.lists.room_layers, v1.room.values())
    test_v1 = content.libraries["test-v1"]
    copies = {
        "test-v1": shape(test_v1.lists.room_layers, test_v1.room.values()),
        "engine_fixtures": shape(ROOM_LAYERS, room_states().values()),
    }
    assert {name: copy for name, copy in copies.items() if copy != expected} == {}


def test_repo_expenses_are_v1s_five_with_a_general_one_and_none_in_test_v1() -> None:
    """Spec 3.5: v1 has the phone screen for every age and the moped's four from 16 while
    the player owns one, each priced by a config figure; test-v1 has none, so the CI users
    replay the worked examples' figures."""
    content = load_content(CONTENT_ROOT, EFFECTS)
    library = content.libraries["v1"]
    figures = content.configs[library.manifest.config].figures
    named = {
        id: (e.kind, getattr(figures, e.amount).value, e.requires_flags, e.text)
        for id, e in library.expenses.items()
    }
    assert named == {
        "U-001": ("phone_screen", 2500, [], "Mobilskjermen knuste"),
        "U-002": ("moped_service", 2900, ["owns_moped"], "Mopedservice"),
        "U-003": ("moped_repair", 1700, ["owns_moped"], "Nytt dekk på mopeden"),
        "U-004": ("moped_repair", 800, ["owns_moped"], "Nye bremseklosser"),
        "U-005": ("moped_repair", 800, ["owns_moped"], "Ny drivreim"),
    }
    assert [id for id, e in library.expenses.items() if e.is_general] == ["U-001"]
    assert {e.cause for e in library.expenses.values()} == {"unexpected_expense"}
    assert figures.unexpected_expenses_per_year.value == 1
    assert content.libraries["test-v1"].expenses == {}


def test_repo_activities_are_catalogue_v1s_seven_basic_ones_in_both_libraries() -> None:
    """Spec 6.1 (#57): A-001-A-007 with the catalogue's kinds, ages, prices and effects,
    three free and general, in v1 and test-v1."""
    content = load_content(CONTENT_ROOT, EFFECTS)
    for name in ("v1", "test-v1"):
        library = content.libraries[name]
        figures = content.configs[library.manifest.config].figures
        named = {
            id: (
                a.kind,
                a.age.to,
                getattr(figures, a.price).value if a.price is not None else 0,
                a.card_payable,
                a.stress,
                a.social,
                a.name,
            )
            for id, a in library.activities.items()
            if a.availability == "basic"
        }
        assert named == {
            "A-001": ("friends", "19y11m", 0, False, 0, 4, "Kveld med venner hjemme"),
            "A-002": ("sport", "19y11m", 0, False, -3, 1, "Tur eller trening ute"),
            "A-003": ("rest", "19y11m", 0, False, -5, 0, "Slappe av hjemme"),
            "A-004": ("sport", "17y11m", 40, True, -3, 2, "Svømmehallen"),
            "A-005": ("friends", "19y11m", 129, True, -1, 4, "Kafé med en venn"),
            "A-006": ("sport", "19y11m", 349, True, -4, 1, "Treningssenter, én måned"),
            # v1's name was shortened in the text review (2026-12-14); test-v1 keeps its own.
            "A-007": (
                "sport",
                "19y11m",
                142,
                True,
                -3,
                3,
                "Fotballtrening" if name == "v1" else "Fotballtrening i idrettslaget",
            ),
        }
        basic_free = [
            id
            for id, a in library.activities.items()
            if a.availability == "basic" and a.is_general and a.is_free
        ]
        assert basic_free == [
            "A-001",
            "A-002",
            "A-003",
        ]
        assert library.text("recap", "fact.planned").text == "Planlagt"
    # Story 6.2: test-v1's one invitation activity, A-008, is for the e2e tests only (below).


def test_repo_v1_has_the_text_reviews_wording() -> None:
    """The text review (2026-12-14, spec-fiks-tekstgjennomgang): the card's (i) says
    «minstebeløpet», the BSU cap note names the cap first, and every crisis that used its
    three steps ends «Du har ikke flere valg denne måneden.». test-v1 keeps its wording."""
    library = load_content(CONTENT_ROOT, EFFECTS).libraries["v1"]
    info = warning_info(library)
    assert (info.label, info.title) == ("Hva er minstebeløpet?", "Minstebeløpet")
    assert library.text("money", "bsu.note").text == (
        "Årets BSU-tak er nådd. Bare {accepted} fikk plass, og {left} ble igjen på brukskontoen."
    )
    used_up = {event.id: event.endings.used_up for event in library.crisis_events}
    assert sorted(used_up) == ["E-130", "E-131", "E-132", "E-133", "E-372", "E-373", "E-374"]
    for id, text in used_up.items():
        assert text.startswith("Du har ikke flere valg denne måneden. "), id


def test_test_v1s_test_only_items_need_a_flag_nothing_sets() -> None:
    """#463, #392: test-v1's E-900 (family help in an ordinary event) and its invitation
    M-030 to A-008 are for the e2e tests only (`prepareEvent`, `prepareMessages`). Each
    requires `e2e_only`, and no event option or open option of test-v1 sets it, so the
    selection step never draws them and the CI seed users keep their events and messages."""
    content = load_content(CONTENT_ROOT, EFFECTS)
    test_v1 = content.libraries["test-v1"]
    invitation = [a.id for a in test_v1.activities.values() if a.availability == "invitation"]
    assert invitation == ["A-008"]
    invitations = [m for m in test_v1.messages.values() if m.kind == "invitation"]
    assert [m.id for m in invitations] == ["M-030"]
    assert isinstance(invitations[0].arrival, DrawnArrival)
    assert invitations[0].arrival.requires_flags == ["e2e_only"]
    assert test_v1.events["E-900"].requires_flags == ["e2e_only"]
    refs = [
        ref
        for event in test_v1.events.values()
        for option in getattr(event, "options", None) or ()
        # A gift option moves money only; a crisis event has engine options, no effects.
        for ref in getattr(option, "effects", None) or ()
    ]
    refs += [ref for item in test_v1.options.values() for ref in item.effects]
    assert all(ref.typed is not None for ref in refs)
    assert not any("e2e_only" in ref.typed.flags_set() for ref in refs if ref.typed is not None)


def test_repo_invitations_are_catalogue_v1s_fifteen_with_their_friends() -> None:
    """Spec 6.2 (#57, OQ-18): A-008-A-022 with the catalogue's prices and effects, each
    with one invitation from its friend (M-030-M-039, M-050-M-054). Fiks #488 adds
    A-030-A-034 (M-290-M-294), so no game year runs out of invitations (FR-55): 20, the
    top of FR-17's 12-20."""
    content = load_content(CONTENT_ROOT, EFFECTS)
    library = content.libraries["v1"]
    figures = content.configs["v1"].figures
    invitations = {
        id: (
            a.kind,
            a.age.from_,
            getattr(figures, a.price).value if a.price is not None else 0,
            a.stress,
            a.social,
            a.requires_flags,
            a.name,
        )
        for id, a in library.activities.items()
        if a.availability == "invitation"
    }
    assert invitations == {
        "A-008": ("culture", "15y0m", 143, -2, 4, [], "Kino"),
        "A-009": ("concerts", "18y0m", 400, 0, 8, [], "Klubbkonsert"),
        "A-010": ("concerts", "15y0m", 750, 0, 8, [], "Konsert i en stor arena"),
        "A-011": ("concerts", "15y0m", 1500, 0, 9, [], "Festival, dagspass"),
        "A-012": ("concerts", "15y0m", 3584, -2, 10, [], "Festivalpass, alle dagene"),
        "A-013": ("friends", "15y0m", 259, -1, 5, [], "Bowling"),
        "A-014": ("friends", "15y0m", 169, 0, 5, [], "Pizzakveld med venner"),
        "A-015": ("friends", "15y0m", 172, 0, 4, [], "Burger med venner"),
        "A-016": ("sport", "16y0m", 200, -1, 5, [], "Fotballkamp i Eliteserien"),
        "A-017": ("friends", "15y0m", 395, 0, 6, [], "Escape room"),
        "A-018": ("trips", "15y0m", 445, -5, 8, [], "Hyttetur med venner"),
        "A-019": ("shopping", "15y0m", 510, 0, 3, [], "Shoppingtur med venner"),
        "A-020": ("friends", "15y0m", 0, 0, 6, [], "Bursdag hos en venn"),
        "A-021": ("friends", "15y0m", 0, -2, 4, [], "Gamingkveld hos en venn"),
        "A-022": ("trips", "18y0m", 0, -2, 6, ["borrows_car"], "Biltur med venner"),
        "A-030": ("trips", "15y0m", 409, -2, 7, [], "Dag i fornøyelsesparken"),
        "A-031": ("sport", "15y0m", 450, -3, 5, [], "Skidag i bakken"),
        "A-032": ("friends", "15y0m", 0, -2, 5, [], "Brettspillkveld"),
        "A-033": ("culture", "15y0m", 0, -1, 4, [], "Quizkveld på biblioteket"),
        "A-034": ("sport", "15y0m", 0, -3, 4, [], "Åpen hall"),
    }
    senders = {
        m.activity: (m.id, m.sender) for m in library.messages.values() if m.kind == "invitation"
    }
    assert senders == {
        "A-008": ("M-030", "ida"),
        "A-009": ("M-031", "emma"),
        "A-010": ("M-032", "emma"),
        "A-011": ("M-033", "emma"),
        "A-012": ("M-034", "emma"),
        "A-013": ("M-035", "amir"),
        "A-014": ("M-036", "amir"),
        "A-015": ("M-037", "amir"),
        "A-016": ("M-038", "jonas"),
        "A-017": ("M-039", "jonas"),
        "A-018": ("M-050", "ida"),
        "A-019": ("M-051", "ida"),
        "A-020": ("M-052", "ida"),
        "A-021": ("M-053", "jonas"),
        "A-022": ("M-054", "emma"),
        "A-030": ("M-290", "amir"),
        "A-031": ("M-291", "emma"),
        "A-032": ("M-292", "jonas"),
        "A-033": ("M-293", "ida"),
        "A-034": ("M-294", "amir"),
    }
    assert figures.invitations_per_month.value == 2
    assert content.configs["test-v1"].figures.invitations_per_month.value == 2


# --- open options (Story 5.4; PRD addendum «Open option schema») ---------------------------


def _option_errors(tree: Tree) -> list[str]:
    return collect_content(tree.write(), EFFECTS).errors


def test_open_options_load_by_option_name_with_their_lookup(tree: Tree) -> None:
    tree.library["options"] = open_options("moped", "experience")
    tree.library["messages"]["M-040"] = _offer("M-040", "experience")
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    assert list(library.options) == ["experience", "moped"]
    assert library.option("moped").held_flag == "owns_moped"
    assert library.option("experience", 1).rule == "once"
    with pytest.raises(ContentIdMissing, match="option credit_card"):
        library.option("credit_card")
    with pytest.raises(ContentIdMissing, match="option experience version 2"):
        library.option("experience", 2)


def test_an_open_option_change_changes_the_fingerprint_and_a_text_change_doesnt(
    tree: Tree,
) -> None:
    tree.library["options"] = open_options("experience")
    before = load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint
    tree.library["options"]["experience"]["name"] = "Turen"
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint == before
    tree.library["options"]["experience"]["requires"] = [
        {"flag": "owns_moped", "missing": "Du trenger en moped."}
    ]
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint != before


def test_an_open_options_rule_is_fr_48s(tree: Tree) -> None:
    tree.library["options"] = open_options("experience")
    tree.library["options"]["experience"]["rule"] = "one_card"
    assert _option_errors(tree) == [
        "library/v1/options/experience.yaml: (top): experience's rule is 'once' (FR-48), "
        "not 'one_card'"
    ]


def test_a_one_at_a_time_option_needs_its_held_flag(tree: Tree) -> None:
    tree.library["options"] = open_options("moped")
    del tree.library["options"]["moped"]["held_flag"]
    assert _option_errors(tree) == [
        "library/v1/options/moped.yaml: (top): a one_at_a_time option needs the held_flag "
        "that marks it held"
    ]


@pytest.mark.parametrize("option", ["savings_bsu", "part_time_job_after_school"])
def test_an_option_fr_48_doesnt_list_has_no_item(tree: Tree, option: str) -> None:
    tree.library["options"] = {option: open_options("experience")["experience"] | {"id": option}}
    assert _option_errors(tree) == [
        f"library/v1/options/{option}.yaml: (top): {option!r} isn't an open option in FR-48, "
        "so it has no item"
    ]


def test_an_open_option_reads_only_listed_derived_flags(tree: Tree) -> None:
    tree.library["options"] = open_options("moped")
    tree.library["options"]["moped"] |= {
        "held_flag": "lent_money",
        "requires": [
            {"flag": "has_job", "missing": "Du trenger en jobb."},
            {"flag": "other_flag", "missing": "Du trenger noe annet."},
        ],
    }
    assert _option_errors(tree) == [
        "library/v1/options/moped.yaml: held_flag: 'lent_money' isn't a derived flag; an open "
        "option reads facts only (AD-16)",
        "library/v1/options/moped.yaml: requires[0].flag: 'has_job' isn't a flag in lists.yaml",
        "library/v1/options/moped.yaml: requires[1].flag: 'other_flag' isn't a derived flag; "
        "an open option reads facts only (AD-16)",
    ]


def test_an_open_options_effects_are_typed_and_change_only_content_flags(tree: Tree) -> None:
    tree.library["options"] = open_options("experience")
    tree.library["options"]["experience"]["effects"] = [
        {"kind": "flag_set", "flag": "owns_moped", "text": "Du har en moped."},
        {"kind": "flag_clear", "flag": "lent_money", "text": "Ferdig."},
        {"kind": "flag_clear", "flag": "lent_money", "text": "Igjen."},
    ]
    assert _option_errors(tree) == [
        "library/v1/options/experience.yaml: effects[0].flag: 'owns_moped' is a derived flag; "
        "content may require or block it, never set or clear it (AD-16)",
        "library/v1/options/experience.yaml: effects[2]: a second effect on the flag "
        "lent_money (effects[1] has it); an option has one",
    ]
    # #378: an unknown kind names the list it's missing from, not the kernel's handler.
    tree.library["options"]["experience"]["effects"] = [{"kind": "teleport"}]
    assert _option_errors(tree) == [
        "library/v1/options/experience.yaml: effects[0].kind: 'teleport' isn't an effect "
        "kind in lists.yaml"
    ]


class _DerivedParams(EffectParams):
    """A typed belonging effect as a slice writes one (Story 8.2): content names `x`; the
    derived flags its handler changes are code, named by `derived_flags_changed()`."""

    x: int = 0

    def derived_flags_changed(self) -> frozenset[str]:
        return frozenset({"has_moped_licence", "lent_money", "has_mopd_licence"})


def _with_derived_kind(tree: Tree) -> EffectHandlers:
    """The real handlers, and `derived` owned by `belongings`, listed in `lists.yaml` with
    the derived flag `has_moped_licence`."""
    tree.library["lists"]["flags"].append({"name": "has_moped_licence", "derived": True})
    tree.library["lists"]["effect_kinds"].append({"kind": "derived", "owner": "belongings"})
    handler = EffectHandler(
        "derived", "belongings", _DerivedParams, lambda *a: True, lambda *a: a[0]
    )
    return MappingProxyType({**EFFECTS, "derived": handler})


def test_derived_flags_changed_names_only_derived_flags(tree: Tree) -> None:
    """Story 8.2: each flag an effect's `derived_flags_changed()` names must be a derived flag
    in `lists.yaml`, in an event's options and an open option's effects alike, so a typo in
    code fails the check as a content typo does. The derived one passes."""
    effects = _with_derived_kind(tree)
    tree.library["events"]["E-001"]["options"][1]["effects"] = [{"kind": "derived"}]
    tree.library["options"] = open_options("moped_licence")
    tree.library["options"]["moped_licence"]["effects"] = [{"kind": "derived", "x": 1}]
    assert collect_content(tree.write(), effects).errors == [
        "library/v1/events/E-001.yaml: options[1].effects[0].derived_flags_changed: "
        "'has_mopd_licence' isn't a flag in lists.yaml",
        "library/v1/events/E-001.yaml: options[1].effects[0].derived_flags_changed: "
        "'lent_money' isn't a derived flag; derived_flags_changed() names only the derived "
        "flags its handler changes (AD-16)",
        "library/v1/options/moped_licence.yaml: effects[0].derived_flags_changed: "
        "'has_mopd_licence' isn't a flag in lists.yaml",
        "library/v1/options/moped_licence.yaml: effects[0].derived_flags_changed: "
        "'lent_money' isn't a derived flag; derived_flags_changed() names only the derived "
        "flags its handler changes (AD-16)",
    ]


def test_the_licence_effect_passes_the_check_but_content_still_cant_set_its_flag(
    tree: Tree,
) -> None:
    """Story 8.2: `{kind: licence, licence: moped}` changes `has_moped_licence` through its
    handler, which the check allows; `flag_set` on it is still refused (AD-16)."""
    tree.library["lists"]["flags"].append({"name": "has_moped_licence", "derived": True})
    tree.library["lists"]["effect_kinds"].append({"kind": "licence", "owner": "belongings"})
    tree.library["options"] = open_options("moped_licence")
    tree.library["options"]["moped_licence"]["effects"] = [{"kind": "licence", "licence": "moped"}]
    assert _option_errors(tree) == []
    tree.library["options"]["moped_licence"]["effects"] = [
        {"kind": "flag_set", "flag": "has_moped_licence", "text": "Du har lappen."}
    ]
    assert _option_errors(tree) == [
        "library/v1/options/moped_licence.yaml: effects[0].flag: 'has_moped_licence' is a "
        "derived flag; content may require or block it, never set or clear it (AD-16)",
    ]


def test_an_open_options_effects_cant_pay_or_cost_money(tree: Tree) -> None:
    """The price is the FR-18 row's: an effect that pays or costs at the pick is refused, so
    the view's status and the action's payment can't disagree."""
    tree.library["options"] = open_options("experience")
    for amount in (-100, 100):
        tree.library["options"]["experience"]["effects"] = [{"kind": "money", "amount": amount}]
        assert _option_errors(tree) == [
            "library/v1/options/experience.yaml: effects[0]: an open option's effect can't pay "
            "or cost money; its price is the FR-18 row's",
        ]


def test_an_open_options_effect_cant_be_answered_by_its_own_action(tree: Tree) -> None:
    """#419: `family_help` is answered by `ask_family`, which only a regular event's option
    has; `take_option` refuses such an item, so the check refuses it first. The same effect
    on a regular event's option (the fixtures' E-090) still passes."""
    tree.library["lists"]["effect_kinds"].append(FAMILY_HELP_KIND)
    tree.library["events"]["E-090"] = family_event()
    assert _option_errors(tree) == []
    tree.library["options"] = open_options("experience")
    tree.library["options"]["experience"]["effects"] = [
        {"kind": "family_help", "amount": 2500, "months": 6}
    ]
    assert _option_errors(tree) == [
        "library/v1/options/experience.yaml: effects[0]: 'family_help' is answered by its own "
        "action ('ask_family'), which only a regular event's option has; an open option is "
        "taken with take_option",
    ]


def test_an_open_options_texts_are_shown_as_written(tree: Tree) -> None:
    tree.library["options"] = open_options("experience")
    tree.library["options"]["experience"]["description"] = "En tur for {nickname}."
    tree.library["options"]["experience"]["tip"] = "Den koster 60 000 kr."
    errors = _option_errors(tree)
    assert errors[0] == (
        "library/v1/options/experience.yaml: description: an open option's texts are shown "
        "as written, so it can't use {nickname}"
    )
    assert errors[1].startswith(
        "library/v1/options/experience.yaml: tip: game text can't write an amount ('60"
    )
    assert len(errors) == 2


def test_an_open_option_needs_a_row_in_the_table(tree: Tree) -> None:
    table = tree.configs["v1"]["figures"]["unlock_table"]["value"]
    table[:] = [row for row in table if row["option"] != "moped"]
    tree.library["options"] = open_options("moped")
    assert _option_errors(tree) == [
        "library/v1/options/moped.yaml: id: 'moped' has no row in the config's unlock_table"
    ]


def test_an_offer_message_needs_its_open_option(tree: Tree) -> None:
    tree.library["messages"]["M-040"] = _offer("M-040", "experience")
    assert _option_errors(tree) == [
        "library/v1/messages/M-040.yaml: arrival.option: 'experience' has no open option in "
        "options/"
    ]
    tree.library["options"] = open_options("experience")
    assert _option_errors(tree) == []


def test_repo_gift_moped_offer_is_v1s_m_081_from_mamma() -> None:
    """Story 8.4: v1's M-081 is the gift moped's drawn offer, kind `offer`, from Mamma, with
    the chance `gift_moped_chance` (0.25 a year in both configs), needing the licence and
    blocked while a moped is owned. test-v1 has no M-081, only the gift texts."""
    content = load_content(CONTENT_ROOT, EFFECTS)
    v1, test_v1 = content.libraries["v1"], content.libraries["test-v1"]
    gift = v1.message("M-081")
    assert (gift.kind, gift.sender) == ("offer", "family")
    assert gift.arrival == DrawnOfferArrival(
        type="drawn_offer",
        offer="gift_moped",
        chance="gift_moped_chance",
        requires_flags=["has_moped_licence"],
        blocks_flags=["owns_moped"],
    )
    assert gift.text.startswith("{nickname}, du har flaks!")
    assert "M-081" not in test_v1.messages
    for name in ("v1", "test-v1"):
        assert str(content.configs[name].figures.gift_moped_chance.value) == "0.25"
        texts = {(t.kind, t.key): t.text for t in content.libraries[name].texts.values()}
        assert texts[("belongings", "gift.take")] == "Ta imot"
        assert texts[("belongings", "moped.gift")] == "Fikk den i gave."


def test_repo_options_are_v1s_experience_with_its_offer_message() -> None:
    """Story 5.4: v1 has the experience and M-040; test-v1, which the CI users play, has
    neither, only the option statuses' texts. Story 6.3 adds the part-time and full-time
    jobs' items, held by `has_job` and `has_full_time_job` with their own held line. Story
    6.4 adds the summer job's, held by `has_summer_job` until its July is paid, and its offer
    M-022 with no blocking flag, so it arrives even when the cap is full (FR-55). Story 8.2
    adds the moped licence, once, held by `has_moped_licence`, with the effect `licence`
    and its offer M-080 from Mamma, blocked once the licence is held. Story 8.3 adds the
    moped, one at a time, held by `owns_moped`, needing the licence, with no effect and no
    offer: `belongings`' `buy_moped` buys it, and the `belongings` texts are in both. Story
    8.5 adds the car licence, once, held by `has_car_licence`, with the effect `licence:
    car`, its offer M-180 from Mamma, blocked once the licence is held, and the family's gift
    M-181 (arrival `family_gift`)."""
    content = load_content(CONTENT_ROOT, EFFECTS)
    v1, test_v1 = content.libraries["v1"], content.libraries["test-v1"]
    assert sorted(v1.options) == [
        "car_licence",
        "credit_card",
        "experience",
        "full_time_job",
        "moped",
        "moped_licence",
        "part_time_job",
        "summer_job",
    ]
    moped = v1.option("moped")
    assert (moped.rule, moped.held_flag, moped.name, moped.effects) == (
        "one_at_a_time",
        "owns_moped",
        "Egen moped",
        [],
    )
    assert [c.flag for c in moped.requires] == ["has_moped_licence"]
    assert not any(getattr(m.arrival, "option", None) == "moped" for m in v1.messages.values())
    # Story 7.1: the card, one per playthrough and held by `has_card`; its offer M-070 from
    # the bank, blocked once a card is held.
    card = v1.option("credit_card")
    assert (card.rule, card.held_flag) == ("one_card", "has_card")
    card_offer = v1.message("M-070")
    assert (card_offer.kind, card_offer.sender) == ("offer", "bank")
    assert card_offer.arrival == OfferArrival(
        type="offer", option="credit_card", blocks_flags=["has_card"]
    )
    # #431: the consumer loan's offer M-130 from the bank, blocked while a loan runs, with
    # no item: the loan is taken in Penger.
    loan_offer = v1.message("M-130")
    assert (loan_offer.kind, loan_offer.sender) == ("offer", "bank")
    assert loan_offer.arrival == OfferArrival(
        type="offer", option="consumer_loan", blocks_flags=["has_consumer_loan"]
    )
    licence = v1.option("moped_licence")
    assert (licence.rule, licence.held_flag, licence.name) == (
        "once",
        "has_moped_licence",
        "Mopedlappen",
    )
    assert [
        (ref.kind, ref.typed and ref.typed.derived_flags_changed()) for ref in licence.effects
    ] == [("licence", frozenset({"has_moped_licence"}))]
    licence_offer = v1.message("M-080")
    assert (licence_offer.kind, licence_offer.sender) == ("offer", "family")
    assert licence_offer.arrival == OfferArrival(
        type="offer", option="moped_licence", blocks_flags=["has_moped_licence"]
    )
    car = v1.option("car_licence")
    assert (car.rule, car.held_flag, car.name, car.requires) == (
        "once",
        "has_car_licence",
        "Billappen",
        [
            OptionCondition(
                flag="car_licence_gift_missed",
                missing="Familien har ikke sagt ennå om de gir deg billappen.",
            )
        ],
    )
    assert [(ref.kind, ref.typed and ref.typed.derived_flags_changed()) for ref in car.effects] == [
        ("licence", frozenset({"has_car_licence"}))
    ]
    car_offer = v1.message("M-180")
    assert (car_offer.kind, car_offer.sender) == ("offer", "family")
    assert car_offer.arrival == OfferArrival(
        type="offer", option="car_licence", blocks_flags=["has_car_licence"]
    )
    car_gift = v1.message("M-181")
    assert (car_gift.kind, car_gift.sender) == ("offer", "family")
    assert car_gift.arrival == FamilyGiftArrival(type="family_gift", gift="car_licence")
    summer = v1.option("summer_job")
    assert (summer.rule, summer.held_flag, summer.held) == (
        "one_at_a_time",
        "has_summer_job",
        "Du har tatt sommerjobben.",
    )
    summer_offer = v1.message("M-022")
    assert (summer_offer.kind, summer_offer.sender) == ("offer", "boss")
    assert summer_offer.arrival == OfferArrival(type="offer", option="summer_job")
    for job, flag in (("part_time_job", "has_job"), ("full_time_job", "has_full_time_job")):
        item = v1.option(job)
        assert (item.rule, item.held_flag, item.held) == (
            "one_at_a_time",
            flag,
            "Du har en jobb.",
        )
    assert (v1.option("experience").rule, v1.option("experience").effects) == ("once", [])
    offer = v1.message("M-040")
    assert (offer.kind, offer.arrival.type) == ("offer", "offer")
    assert getattr(offer.arrival, "option") == "experience"  # noqa: B009
    assert test_v1.options == {}
    for library in (v1, test_v1):
        assert library.text("belongings", "moped.missing").placeholders == ["amount"]
        assert library.text("belongings", "sheet.changes").placeholders == []
        assert library.text("phone", "option.missing").placeholders == ["amount"]
        assert library.text("phone", "option.expired").placeholders == ["month"]


# --- Story 8.11: gate kinds, waivers and the new library gates --------------------------


def _small_minimums(tree: Tree) -> None:
    """Minimums the tree meets but for its offer messages, invitations and mechanisms; the
    crisis events added, so the crisis gate passes (Story 10.3)."""
    figures = tree.configs["v1"]["figures"]
    for name in ("check_min_regular_events", "check_min_events_per_year"):
        figures[name]["value"] = 1
    tree.library["events"] |= crisis_events()


def test_a_gate_has_an_id_and_a_kind_and_only_the_open_option_gate_blocks_unfrozen() -> None:
    assert WAIVABLE_GATES == {
        "regular_events",
        "events_per_year",
        "boomerang_pairs",
        "follow_ups_per_run",
        "mechanisms_around_18",
        "invitation_activities",
        "invitations_per_year",
        "months_without_invitation",
        "random_pair_overlap",
        "same_seed_follow_up",
    }
    assert set(GATE_KINDS) - WAIVABLE_GATES == {
        "offer_messages",
        "crisis_events",
        "open_options",
        "goal_reachability",
        "hollow_win",
        "months_without_event",
    }
    # Story 10.3: the playtest minimum's eight parts; two are schema errors, no gate line.
    assert PLAYTEST_MINIMUM == set(GATE_KINDS) - WAIVABLE_GATES | {"schema", "basic_activities"}
    assert not PLAYTEST_MINIMUM & WAIVABLE_GATES

    def gate(
        gate_id: str,
        actual: int,
        limit: int,
        *,
        frozen: bool = False,
        waived: bool = False,
        at_most: bool = False,
        skipped: str | None = None,
        stopped: str | None = None,
    ) -> GateResult:
        kind = GATE_KINDS[gate_id]
        return GateResult(
            "v1", gate_id, gate_id, actual, limit, kind, frozen, waived, at_most, skipped, stopped
        )

    assert gate("open_options", 1, 0, at_most=True).status == "FAIL"
    assert gate("goal_reachability", 1, 0, at_most=True).status == "WARN"
    assert gate("goal_reachability", 1, 0, at_most=True, frozen=True).status == "FAIL"
    assert gate("months_without_event", 1, 1, at_most=True).passed
    assert not gate("months_without_event", 2, 1, at_most=True).passed
    skipped = gate("hollow_win", 0, 49, at_most=True, skipped="needs 40 h")
    assert (skipped.passed, skipped.status) == (False, "SKIP")
    assert gate("hollow_win", 0, 49, at_most=True, skipped="x", frozen=True).status == "FAIL"
    assert skipped.line() == "SKIP  library/v1: hollow_win: skipped: needs 40 h"
    stopped = gate("follow_ups_per_run", 5, 3, stopped="reference (goal 1): month 4: X")
    assert (stopped.passed, stopped.status) == (False, "WARN")
    waived = gate("regular_events", 3, 40, frozen=True, waived=True)
    assert (waived.blocking, waived.status) == (False, "WARN")
    assert waived.line().endswith("(waived)")


def test_a_frozen_library_fails_every_failing_gate_but_a_waived_one(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    _small_minimums(tree)
    tree.freeze()
    report = run_content_check(tree.write(), EFFECTS)
    failed = {g.id for g in report.gates if g.failed}
    assert failed == {
        "offer_messages",
        "invitation_activities",
        "invitations_per_year",
        "mechanisms_around_18",
    }
    tree.freeze("invitation_activities", "invitations_per_year", "mechanisms_around_18")
    report = run_content_check(tree.write(), EFFECTS)
    assert report.errors == []
    assert {g.id for g in report.gates if g.failed} == {"offer_messages"}
    assert cli.main(["content", "check", "--root", str(tree.root), "--no-runs"]) == 1
    out = capsys.readouterr().out
    assert (
        "WARN  library/v1: invitation activities [invitation_activities]: 0 (minimum 12) (waived)"
    ) in out
    assert "FAIL  library/v1: offer rows with a message [offer_messages]: 0 (minimum 8)" in out


def test_a_waived_size_gate_lets_a_frozen_library_pass(tree: Tree) -> None:
    _small_minimums(tree)
    table = tree.configs["v1"]["figures"]["unlock_table"]["value"]
    offered = [row["option"] for row in table if row.get("offers")]
    for index, option in enumerate(offered, start=10):
        tree.library["messages"][f"M-0{index}"] = _offer(f"M-0{index}", option)
    tree.library["options"] = open_options(*offered)
    tree.freeze("invitation_activities", "invitations_per_year", "mechanisms_around_18")
    report = run_content_check(tree.write(), EFFECTS)
    assert report.errors == []
    assert report.ok
    assert cli.main(["content", "check", "--root", str(tree.root), "--no-runs"]) == 0


@pytest.mark.parametrize("part", sorted(PLAYTEST_MINIMUM))
def test_the_check_refuses_a_waiver_of_each_part_of_the_playtest_minimum(
    tree: Tree, capsys: pytest.CaptureFixture[str], part: str
) -> None:
    """AD-7, Story 10.3: none of the eight parts may be waived, `schema` and
    `basic_activities` (no gate line) refused by name too."""
    tree.freeze(part)
    report = run_content_check(tree.write(), EFFECTS)
    assert report.errors == [
        f"library/v1/manifest.yaml: waived_gates: {part!r} can't be waived; it is part of the "
        "playtest minimum"
    ]
    assert cli.main(["content", "check", "--root", str(tree.root), "--no-runs"]) == 1
    assert f"ERROR library/v1/manifest.yaml: waived_gates: {part!r} can't be waived" in (
        capsys.readouterr().out
    )


def test_the_check_refuses_an_unknown_waiver_naming_the_known_ones(tree: Tree) -> None:
    tree.freeze("nope")
    [error] = run_content_check(tree.write(), EFFECTS).errors
    assert error.startswith(
        "library/v1/manifest.yaml: waived_gates: 'nope' isn't a gate of the content check "
        "(it can waive: boomerang_pairs, events_per_year, follow_ups_per_run, "
    )
    assert "same_seed_follow_up" in error


def test_the_check_refuses_a_waiver_in_an_unfrozen_library(tree: Tree) -> None:
    """AD-7: only the freeze PR adds waivers."""
    tree.library["manifest"]["waived_gates"] = ["regular_events"]
    assert run_content_check(tree.write(), EFFECTS).errors == [
        "library/v1/manifest.yaml: waived_gates: only a frozen library may waive gates; the "
        "freeze PR adds them (AD-7)"
    ]
    tree.freeze("regular_events")
    assert run_content_check(tree.write(), EFFECTS).errors == []


def test_a_gate_listed_twice_in_waived_gates_is_a_schema_error(tree: Tree) -> None:
    tree.library["manifest"]["waived_gates"] = ["regular_events", "regular_events"]
    [error] = run_content_check(tree.write(), EFFECTS).errors
    assert "waived gate 'regular_events' is listed twice" in error


def test_waived_gates_are_in_the_fingerprint(tree: Tree) -> None:
    before = collect_content(tree.write(), EFFECTS).fingerprints["library/v1"]
    tree.library["manifest"]["waived_gates"] = ["regular_events"]
    assert collect_content(tree.write(), EFFECTS).fingerprints["library/v1"] != before


def test_events_per_year_count_an_opener_only_in_a_year_it_can_be_drawn_in(tree: Tree) -> None:
    """#378: with delay 2-12 the opener E-002 lands by 58 only from months up to 46, so
    it counts in 15-18 and not in 19, though its age range covers 19."""
    tree.library["events"]["E-002"]["boomerang"]["delay"] = {"min": 2, "max": 12}
    report = run_content_check(tree.write(), EFFECTS)
    assert report.errors == []
    counts = {age: report.gate("v1", year_gate(age)).actual for age in GAME_AGES}
    assert counts == {15: 2, 16: 2, 17: 2, 18: 2, 19: 1}


def _blocked_notes(tree: Tree) -> list[str]:
    return [n for n in run_content_check(tree.write(), EFFECTS).notes if "which it blocks" in n]


def test_a_follow_up_blocked_by_a_flag_its_opener_sets_is_a_note(tree: Tree) -> None:
    """#386: «Låne bort» sets `lent_money` and `other_flag`; a follow-up that requires
    `lent_money` and blocks `other_flag` would always be dropped after it. A note, never
    an error: the check must not fail valid content before the freeze."""
    tree.library["events"]["E-002"]["options"][0] = {
        **tree.library["events"]["E-002"]["options"][0],
        "effects": [
            money(-100),
            flag_set("lent_money", "Emma skylder deg penger."),
            flag_set("other_flag", "Noe annet."),
        ],
    }
    tree.library["events"]["E-003"]["blocks_flags"] = ["other_flag"]
    report = run_content_check(tree.write(), EFFECTS)
    assert report.errors == []
    assert _blocked_notes(tree) == [
        "library/v1: follow-up E-003: option 0 of its opener E-002 opens it and sets "
        "other_flag, which it blocks, so it would always be dropped after that option"
    ]
    # An item that clears the blocking flag can make the follow-up fit again: no note.
    tree.library["events"]["E-002"]["options"][1]["effects"] = [flag_clear("other_flag", "Nei.")]
    assert _blocked_notes(tree) == []


def test_a_blocking_flag_only_an_option_that_doesnt_open_the_pair_sets_gets_no_note(
    tree: Tree,
) -> None:
    """The engine opens a pair on an option that sets a flag the follow-up requires; a
    blocking flag set only by another option of the opener is fine."""
    tree.library["events"]["E-002"]["options"][0] = {
        **tree.library["events"]["E-002"]["options"][0],
        "effects": [money(-100), flag_set("lent_money", "Emma skylder deg penger.")],
    }
    tree.library["events"]["E-002"]["options"][1]["effects"] = [flag_set("other_flag", "Nei.")]
    tree.library["events"]["E-003"]["blocks_flags"] = ["other_flag"]
    assert run_content_check(tree.write(), EFFECTS).errors == []
    assert _blocked_notes(tree) == []


def _invitation_activity(id: str, **extra: object) -> dict[str, object]:
    return {
        "id": id,
        "version": 1,
        "availability": "invitation",
        "kind": "culture",
        "mechanism": "everyday_spending",
        "age": {"from": "15y0m", "to": "19y11m"},
        "price": "price_cinema",
        "card_payable": True,
        "stress": -2,
        "social": 4,
        "name": "Kino",
        "description": "En film.",
    } | extra


def _invitation(id: str, activity: str, age: dict[str, str]) -> dict[str, object]:
    return {
        "id": id,
        "version": 1,
        "kind": "invitation",
        "sender": "emma",
        "text": "Kino?",
        "activity": activity,
        "arrival": {"type": "drawn", "age": age, "once": False},
    }


def test_the_invitation_gates_count_activities_and_invitations_covering_each_year(
    tree: Tree,
) -> None:
    """#392: FR-17's 12 invitation activities, and per year the invitations whose age
    range covers it (config `check_min_invitations_per_year`, 2 here)."""
    tree.configs["v1"]["figures"]["check_min_invitations_per_year"]["value"] = 2
    every = {"from": "15y0m", "to": "19y11m"}
    tree.library["activities"]["A-008"] = _invitation_activity("A-008")
    tree.library["activities"]["A-009"] = _invitation_activity(
        "A-009", age={"from": "18y0m", "to": "19y11m"}
    )
    tree.library["messages"]["M-030"] = _invitation("M-030", "A-008", every)
    tree.library["messages"]["M-031"] = _invitation(
        "M-031", "A-009", {"from": "18y0m", "to": "19y11m"}
    )
    # Starts mid-year at 17: covers 18 and 19, not 17.
    tree.library["messages"]["M-032"] = _invitation(
        "M-032", "A-008", {"from": "17y6m", "to": "19y11m"}
    )
    report = run_content_check(tree.write(), EFFECTS)
    assert report.errors == []
    activities = report.gate("v1", "invitation activities")
    assert (activities.id, activities.actual, activities.limit) == ("invitation_activities", 2, 12)
    counts = {age: report.gate("v1", invitation_year_gate(age)).actual for age in GAME_AGES}
    assert counts == {15: 1, 16: 1, 17: 1, 18: 3, 19: 3}
    assert [age for age in GAME_AGES if report.gate("v1", invitation_year_gate(age)).passed] == [
        18,
        19,
    ]


@pytest.mark.parametrize("adult", ["credit_card", "consumer_loans"])
def test_the_mechanism_gate_wants_an_event_before_and_from_18(tree: Tree, adult: str) -> None:
    lists = tree.library["lists"]
    lists["mechanisms"] = ["everyday_spending", "fixed_costs", adult]
    events = tree.library["events"]
    events["E-004"] = event(
        "E-004", mechanisms=["fixed_costs"], age={"from": "18y0m", "to": "19y11m"}
    )
    events["E-005"] = event("E-005", mechanisms=[adult], age={"from": "18y0m", "to": "19y11m"})
    gate = run_content_check(tree.write(), EFFECTS).gate("v1", "mechanisms_around_18")
    # everyday_spending: E-001 covers both sides; fixed_costs: only from 18; the card and
    # the loan: their FR-18 rows open at 18, so from 18 is enough («where its rules allow
    # it»).
    assert (gate.actual, gate.limit, gate.passed) == (2, 3, False)
    assert gate.detail == "missing: fixed_costs (before 18)"
    events["E-004"]["age"] = {"from": "17y0m", "to": "18y5m"}
    assert run_content_check(tree.write(), EFFECTS).gate("v1", "mechanisms_around_18").passed


# --- Story 10.3: the freeze checks ---------------------------------------------------------


def _frozen_passing(tree: Tree) -> None:
    """A frozen tree whose every gate passes or is waived (Story 8.11's passing tree)."""
    _small_minimums(tree)
    table = tree.configs["v1"]["figures"]["unlock_table"]["value"]
    offered = [row["option"] for row in table if row.get("offers")]
    for index, option in enumerate(offered, start=10):
        tree.library["messages"][f"M-0{index}"] = _offer(f"M-0{index}", option)
    tree.library["options"] = open_options(*offered)
    tree.freeze("invitation_activities", "invitations_per_year", "mechanisms_around_18")


def test_the_crisis_gate_counts_each_trigger_at_each_age_it_can_occur(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    """#406, FR-32b: below zero 15-19, missed minimum and debt 18-19 (9 cells)."""
    tree.library["events"] |= crisis_events()
    gate = run_content_check(tree.write(), EFFECTS).gate("v1", CRISIS_GATE)
    assert (gate.id, gate.kind, gate.actual, gate.limit, gate.passed) == (
        "crisis_events",
        "minimum",
        9,
        9,
        True,
    )
    # No debt event at 18: the `general` one covers 18, but a fallback cell is missing.
    tree.library["events"]["E-132"]["age"] = {"from": "19y0m", "to": "19y11m"}
    assert cli.main(["content", "check", "--root", str(tree.write()), "--no-runs"]) == 0
    assert (
        "WARN  library/v1: crisis events per trigger and age [crisis_events]: 8 (minimum 9); "
        "missing: debt at 18"
    ) in capsys.readouterr().out


def test_a_crisis_gap_fails_a_frozen_library(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    _frozen_passing(tree)
    assert cli.main(["content", "check", "--root", str(tree.write()), "--no-runs"]) == 0
    # The missed-minimum event becomes a second `general` one: a fallback is no fit.
    tree.library["events"]["E-131"]["trigger"] = "general"
    tree.freeze("invitation_activities", "invitations_per_year", "mechanisms_around_18")
    assert cli.main(["content", "check", "--root", str(tree.write()), "--no-runs"]) == 1
    assert (
        "FAIL  library/v1: crisis events per trigger and age [crisis_events]: 7 (minimum 9); "
        "missing: missed_minimum at 18, missed_minimum at 19"
    ) in capsys.readouterr().out


def test_two_events_of_one_trigger_may_split_a_year(tree: Tree) -> None:
    """A cell is covered when every month of the year is in some event of the trigger."""
    tree.library["events"] |= crisis_events()
    tree.library["events"]["E-132"]["age"] = {"from": "18y0m", "to": "18y5m"}
    tree.library["events"]["E-134"] = crisis_event(
        "E-134", "debt", age={"from": "18y6m", "to": "19y11m"}
    )
    gate = run_content_check(tree.write(), EFFECTS).gate("v1", CRISIS_GATE)
    assert (gate.actual, gate.limit, gate.detail) == (9, 9, None)
    # A month left out of both is a gap.
    tree.library["events"]["E-134"]["age"] = {"from": "18y7m", "to": "19y11m"}
    gate = run_content_check(tree.write(), EFFECTS).gate("v1", CRISIS_GATE)
    assert (gate.actual, gate.detail) == (8, "missing: debt at 18")


def test_the_crisis_report_reads_the_gate_s_table_and_rule(tree: Tree) -> None:
    """#499: the report reads the gate's table and judges a cell by its rule, so a year two
    events of the trigger split `fits`; one the trigger's own and a `general` event split
    is `via fallback`; a month neither covers is a `gap`."""
    assert seeded_runs.CRISIS_TRIGGER_AGES is CRISIS_TRIGGER_AGES
    tree.library["events"] |= crisis_events()
    # below_zero at 18 is split by its own two events.
    tree.library["events"]["E-130"]["age"] = {"from": "15y0m", "to": "18y5m"}
    tree.library["events"]["E-134"] = crisis_event(
        "E-134", "below_zero", age={"from": "18y6m", "to": "19y11m"}
    )
    # debt at 18 is split by its own event and the general one; at 19 only general covers.
    tree.library["events"]["E-132"]["age"] = {"from": "18y0m", "to": "18y5m"}
    tree.library["events"]["E-133"]["age"] = {"from": "18y6m", "to": "19y11m"}
    # missed_minimum's first half of 18 is in no event.
    tree.library["events"]["E-131"]["age"] = {"from": "19y0m", "to": "19y11m"}
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    assert seeded_runs.crisis_coverage(library) == (
        "crisis events per trigger and age (rule 8): below_zero: 15 fits, 16 fits, 17 fits, "
        "18 fits, 19 fits; missed_minimum: 18 gap, 19 fits; debt: 18 via fallback, "
        "19 via fallback"
    )
    gate = run_content_check(tree.write(), EFFECTS).gate("v1", CRISIS_GATE)
    assert gate.detail == "missing: missed_minimum at 18, debt at 18, debt at 19"


def test_a_frozen_library_needs_a_frozen_config(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    """AD-7, NFR-4: a frozen library naming an unfrozen config is a schema error; the
    config isn't hashed into the library, so freezing it keeps the library's fingerprint."""
    tree.freeze()
    library = tree.library["manifest"]["fingerprint"]
    tree.configs["v1"]["manifest"]["frozen"] = False
    tree.configs["v1"]["manifest"].pop("fingerprint")
    assert collect_content(tree.write(), EFFECTS).fingerprints["library/v1"] == library
    assert cli.main(["content", "check", "--root", str(tree.root), "--no-runs"]) == 1
    assert (
        "ERROR library/v1/manifest.yaml: frozen: the library is frozen, but its config 'v1' "
        "isn't frozen"
    ) in capsys.readouterr().out
    tree.freeze()
    assert run_content_check(tree.write(), EFFECTS).errors == []


def test_a_frozen_template_that_gains_a_placeholder_fails_and_a_rewording_passes(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    """AD-13, #123: each text's placeholder names are in the fingerprint; its words aren't."""
    _frozen_passing(tree)
    tree.library["messages"]["M-001"]["text"] = "Hallo igjen, {nickname}!"
    assert cli.main(["content", "check", "--root", str(tree.write()), "--no-runs"]) == 0
    tree.library["messages"]["M-001"]["text"] = "Hallo igjen i {month}, {nickname}!"
    assert cli.main(["content", "check", "--root", str(tree.write()), "--no-runs"]) == 1
    assert (
        "ERROR library/v1/manifest.yaml: fingerprint: the version is frozen and its fingerprint"
    ) in capsys.readouterr().out
