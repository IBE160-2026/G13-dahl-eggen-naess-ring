"""The content check (FR-58, AD-7): `python -m app.cli content check`.

The last test runs the check on the repo's own content, the one test allowed to
read `content/config/v1` and `content/library/v1` (AD-7): the starter set's size
is a property of library v1, so the content check, not a worked example, asserts it.
"""

from pathlib import Path

import pytest

from app import cli
from app.features.life.engine.gift import eligible_gift_options
from app.shared.content.check_runner import GAME_AGES, OFFER_GATE, run_content_check, year_gate
from app.shared.content.loader import collect_content, load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.tests.engine_fixtures import UNLOCK_TABLE, WORK_VALUES, expected_gift_options
from tests.content_fixtures import EFFECTS, Tree, event, message


@pytest.fixture
def tree(tmp_path: Path) -> Tree:
    return Tree(tmp_path / "content")


def test_valid_tree_passes_and_size_gates_only_warn(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    for figure in ("check_min_regular_events", "check_min_boomerang_pairs"):
        tree.configs["v1"]["figures"][figure]["value"] = 50
    root = tree.write()
    assert cli.main(["content", "check", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "WARN  library/v1: regular events: 3 (minimum 50)" in out
    assert "WARN  library/v1: boomerang pairs: 1 (minimum 50)" in out
    # Story 5.3: the fixture table has 8 rows with offer months and no offer message.
    assert "WARN  library/v1: offer rows with a message: 0 (minimum 8)" in out
    assert "content check passed: 0 schema errors, 0 failed gates, 3 warnings" in out


def test_size_gates_fail_once_the_library_is_frozen(tree: Tree) -> None:
    tree.configs["v1"]["figures"]["check_min_regular_events"]["value"] = 50
    tree.library["manifest"]["frozen"] = True
    tree.library["manifest"]["fingerprint"] = collect_content(tree.write(), EFFECTS).fingerprints[
        "library/v1"
    ]
    report = run_content_check(tree.write(), EFFECTS)
    assert report.errors == []
    gate = report.gate("v1", "regular events")
    assert (gate.actual, gate.minimum, gate.passed, gate.blocking) == (3, 50, False, True)
    assert not report.ok
    assert cli.main(["content", "check", "--root", str(tree.root)]) == 1


def _offer(id: str, option: str) -> dict[str, object]:
    arrival = {"type": "offer", "option": option}
    return message(id, "Tilbud til {nickname}.", arrival) | {"kind": "offer"}


def test_the_offer_gate_counts_rows_with_an_offer_message(tree: Tree) -> None:
    """Story 5.3: every FR-18 row with offer months needs its offer message; the gate
    counts the rows that have one, and warns while the library is unfrozen."""
    tree.library["messages"]["M-007"] = _offer("M-007", "credit_card")
    tree.library["messages"]["M-008"] = _offer("M-008", "summer_job")
    report = run_content_check(tree.write(), EFFECTS)
    assert report.errors == []
    gate = report.gate("v1", OFFER_GATE)
    assert (gate.actual, gate.minimum, gate.passed, gate.blocking) == (2, 8, False, False)
    assert report.ok


def test_the_offer_gate_fails_once_the_library_is_frozen(tree: Tree) -> None:
    tree.library["manifest"]["frozen"] = True
    tree.library["manifest"]["fingerprint"] = collect_content(tree.write(), EFFECTS).fingerprints[
        "library/v1"
    ]
    for figure in ("check_min_regular_events", "check_min_events_per_year"):
        tree.configs["v1"]["figures"][figure]["value"] = 1
    tree.configs["v1"]["figures"]["check_min_boomerang_pairs"]["value"] = 1
    report = run_content_check(tree.write(), EFFECTS)
    assert report.errors == []
    failed = [g.gate for g in report.gates if not g.passed]
    assert failed == [OFFER_GATE]
    assert not report.ok


def test_the_offer_gate_passes_when_every_offer_row_has_its_message(tree: Tree) -> None:
    table = tree.configs["v1"]["figures"]["unlock_table"]["value"]
    offered = [row["option"] for row in table if row.get("offers")]
    for index, option in enumerate(offered, start=10):
        tree.library["messages"][f"M-0{index}"] = _offer(f"M-0{index}", option)
    gate = run_content_check(tree.write(), EFFECTS).gate("v1", OFFER_GATE)
    assert (gate.actual, gate.minimum, gate.passed) == (8, 8, True)


def test_schema_error_fails_the_check(tree: Tree, capsys: pytest.CaptureFixture[str]) -> None:
    tree.configs["v1"]["figures"]["wellbeing_threshold"]["value"] = 0.4
    assert cli.main(["content", "check", "--root", str(tree.write())]) == 1
    out = capsys.readouterr().out
    assert "ERROR config/v1/figures.yaml: wellbeing_threshold.value: 0.4 is a float" in out


def test_a_room_layer_with_two_matching_states_fails_the_check(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    tree.library["room"]["R-002"]["requires"] = []
    assert cli.main(["content", "check", "--root", str(tree.write())]) == 1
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
    assert cli.main(["content", "check", "--root", str(tree.write())]) == 1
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
    # Story 5.3: the offer gate warns while v1 is unfrozen. Story 6.3 adds the part-time
    # and full-time jobs' offers (M-020, M-021): 2 of 8. test-v1 has none (its seeds stay).
    offers = report.gate("v1", OFFER_GATE)
    assert (offers.actual, offers.minimum, offers.blocking) == (2, 8, False)
    assert report.gate("test-v1", OFFER_GATE).actual == 0

    content = load_content(CONTENT_ROOT, EFFECTS)
    assert {"v1", "test-v1"} <= set(content.configs)
    # The shipped FR-18 table is the one every engine test reads (Story 5.3): months,
    # offer months and the last month.
    for name in ("v1", "test-v1"):
        table = content.configs[name].figures.unlock_table.value
        assert [row.model_dump(exclude_defaults=True) for row in table] == UNLOCK_TABLE, name
    assert all(event.options for event in content.libraries["v1"].events.values())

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
