"""The content loader on temporary content trees (AD-6, AD-7, AD-16; Story 2.1 I/O matrix)."""

import logging
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app import main
from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from app.shared.api.errors import MESSAGES, ErrorCode
from app.shared.content.loader import ContentLoadError, collect_content, load_content
from app.shared.engine.content_model import ContentIdMissing, ContentSet
from tests.content_fixtures import Tree, option, text

DB = "postgresql://u:p@localhost:5432/lifemode"


@pytest.fixture
def tree(tmp_path: Path) -> Tree:
    return Tree(tmp_path / "content")


def errors_of(tree: Tree) -> list[str]:
    return collect_content(tree.write()).errors


# --- valid content ----------------------------------------------------------------------


def test_valid_tree_starts_the_app_with_every_version(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(main, "CONTENT_ROOT", tree.write())
    app = create_app(build_kernel(), Settings(app_env="ci", database_url=DB))  # type: ignore[call-arg]
    content: ContentSet = app.state.content
    assert list(content.configs) == ["v1", "test-v1"]
    assert list(content.libraries) == ["v1"]
    for version in [*content.configs.values(), *content.libraries.values()]:
        assert len(version.fingerprint) == 64
    library = content.libraries["v1"]
    assert list(library.events) == ["E-001", "E-002", "E-003"]
    assert library.event("E-002").boomerang is not None
    assert content.configs["v1"].figures.start_year.value == 2026
    assert list(library.texts) == [f"T-{n:03d}" for n in range(1, 9)]
    assert library.text("start", "heading").placeholders == ["nickname"]


def test_events_come_back_sorted_by_id(tree: Tree) -> None:
    items = tree.library["events"]
    tree.library["events"] = {k: items[k] for k in ("E-003", "E-001", "E-002")}
    library = load_content(tree.write()).libraries["v1"]
    assert list(library.events) == ["E-001", "E-002", "E-003"]


def test_versions_are_ordered_by_number_and_test_versions_are_never_candidates(
    tree: Tree,
) -> None:
    for name in ("v10", "v2"):
        tree.libraries[name] = tree.library | {"manifest": {"config": "v1", "frozen": False}}
    tree.libraries["test-v1"] = tree.libraries["v1"] | {
        "manifest": {"config": "test-v1", "frozen": False}
    }
    content = load_content(tree.write())
    assert list(content.libraries) == ["v1", "v2", "v10", "test-v1"]
    assert [lib.name for lib in content.candidate_libraries] == ["v1", "v2", "v10"]


# --- refusals -----------------------------------------------------------------------------


def test_float_figure_fails_naming_file_and_field(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree.configs["v1"]["figures"]["wellbeing_threshold"]["value"] = 0.4
    root = tree.write()
    errors = collect_content(root).errors
    assert len(errors) == 1
    assert errors[0].startswith("config/v1/figures.yaml: wellbeing_threshold.value: 0.4 is a float")

    monkeypatch.setattr(main, "CONTENT_ROOT", root)
    with pytest.raises(ContentLoadError, match="wellbeing_threshold.value"):
        create_app(build_kernel(), Settings(app_env="ci", database_url=DB))  # type: ignore[call-arg]


def test_float_rate_fails_and_a_quoted_rate_loads(tree: Tree) -> None:
    weights = tree.configs["v1"]["figures"]["wellbeing_weights"]["value"]["save_big"]
    weights["calm"] = 0.4
    errors = errors_of(tree)
    assert errors == [
        "config/v1/figures.yaml: wellbeing_weights.value.save_big.calm: 0.4 is a float; "
        'write an amount as a whole number and a rate as a quoted string, such as "0.40"'
    ]


YEAR = (
    "game text can't write a year (a number 1900-2099 counts as one); "
    "the engine writes years and amounts"
)


def test_year_and_month_name_in_game_text_fail(tree: Tree) -> None:
    tree.library["events"]["E-001"]["options"][1]["text"] = "I mars 2027 skjer det noe"
    errors = errors_of(tree)
    assert errors == [
        f"library/v1/events/E-001.yaml: options[1].text: {YEAR}",
        "library/v1/events/E-001.yaml: options[1].text: game text can't name a month ('mars'); "
        "use the month placeholder",
    ]


def test_an_amount_that_looks_like_a_year_fails_with_a_clear_message(tree: Tree) -> None:
    tree.library["events"]["E-001"]["text"] = "Det koster 2000 kr."
    assert errors_of(tree) == [f"library/v1/events/E-001.yaml: text: {YEAR}"]


@pytest.mark.parametrize("field", ["tip", "ending_text"])
def test_year_and_month_rule_covers_tip_and_ending_text(tree: Tree, field: str) -> None:
    tree.library["events"]["E-001"]["options"][0][field] = "Husk desember 2026"
    assert errors_of(tree) == [
        f"library/v1/events/E-001.yaml: options[0].{field}: {YEAR}",
        f"library/v1/events/E-001.yaml: options[0].{field}: game text can't name a month "
        "('desember'); use the month placeholder",
    ]


def test_year_and_month_rule_covers_lists_texts(tree: Tree) -> None:
    tree.library["lists"]["senders"][0]["name"] = "Mars 2026"
    assert errors_of(tree) == [
        f"library/v1/lists.yaml: senders[0].name: {YEAR}",
        "library/v1/lists.yaml: senders[0].name: game text can't name a month ('Mars'); "
        "use the month placeholder",
    ]


def test_listed_placeholders_are_allowed_and_unknown_ones_fail(tree: Tree) -> None:
    tree.library["events"]["E-001"]["text"] = "Hei {nickname}, det er {month:+2}."
    assert errors_of(tree) == []
    tree.library["events"]["E-001"]["text"] = "Hei {name}."
    assert errors_of(tree) == [
        "library/v1/events/E-001.yaml: text: the placeholder {name} isn't in lists.yaml"
    ]


def test_source_texts_are_exempt_from_the_year_rule(tree: Tree) -> None:
    tree.library["events"]["E-001"]["source"] = [
        {"citation": "SSB tabell 11018, august 2026", "seen": date(2026, 11, 29)}
    ]
    assert errors_of(tree) == []


def test_every_bad_reference_is_listed(tree: Tree) -> None:
    events = tree.library["events"]
    events["E-001"] |= {
        "requires_flags": ["no_such_flag"],
        "mechanisms": ["no_such_mechanism"],
        "sender": {"id": "nobody", "text": "Hei"},
        "lk20": ["MAT99-99"],
        "source": [{"param": "price_nothing"}],
    }
    # The follow-up requires a flag its opener never sets.
    events["E-003"]["requires_flags"] = ["other_flag"]
    # A lone opener, and a delay outside 2 <= min <= max <= 12.
    events["E-004"] = events["E-002"] | {
        "id": "E-004",
        "boomerang": {"pair": "alone", "role": "opener", "delay": {"min": 2, "max": 4}},
    }
    events["E-005"] = events["E-002"] | {
        "id": "E-005",
        "boomerang": {"pair": "late", "role": "opener", "delay": {"min": 3, "max": 13}},
    }
    errors = errors_of(tree)
    expected = [
        "library/v1/events/E-001.yaml: source[0].param: 'price_nothing' isn't a figure in the "
        "config",
        "library/v1/events/E-001.yaml: mechanisms: 'no_such_mechanism' isn't a mechanism in "
        "lists.yaml",
        "library/v1/events/E-001.yaml: requires_flags: 'no_such_flag' isn't a flag in lists.yaml",
        "library/v1/events/E-001.yaml: sender.id: 'nobody' isn't a sender in lists.yaml",
        "library/v1/events/E-001.yaml: lk20: 'MAT99-99' isn't an LK20 code in lists.yaml",
        "library/v1/events/E-003.yaml: requires_flags: a follow-up must require a flag that an "
        "option of its opener E-002 sets",
        "library/v1/events/E-004.yaml: boomerang.pair: 'alone' has no follow-up",
        "library/v1/events/E-005.yaml: boomerang.delay: a boomerang delay needs 2 <= min <= max "
        "<= 12",
    ]
    assert errors == expected


def test_amounts_must_equal_a_cited_param(tree: Tree) -> None:
    events = tree.library["events"]
    events["E-001"]["options"][0]["money"] = -150
    events["E-001"]["options"][0]["monthly_cost"] = 75
    assert errors_of(tree) == [
        "library/v1/events/E-001.yaml: options[0].money: 150 isn't the value of a cited param "
        "(price_cinema)",
        "library/v1/events/E-001.yaml: options[0].monthly_cost: 75 isn't the value of a cited "
        "param (price_cinema)",
    ]
    # A citation among the sources exempts the event.
    events["E-001"]["source"].append({"citation": "En kilde", "seen": date(2026, 11, 29)})
    assert errors_of(tree) == []


def test_lone_follow_up_fails(tree: Tree) -> None:
    del tree.library["events"]["E-002"]
    assert errors_of(tree) == [
        "library/v1/events/E-003.yaml: boomerang.pair: 'lending' has no opener"
    ]


def test_option_setting_a_derived_flag_fails(tree: Tree) -> None:
    tree.library["events"]["E-001"]["options"][0]["flags_set"] = [
        {"flag": "owns_moped", "text": "Du har moped."}
    ]
    assert errors_of(tree) == [
        "library/v1/events/E-001.yaml: options[0].flags_set: 'owns_moped' is a derived flag; "
        "content may require or block it, never set or clear it (AD-16)"
    ]


def test_regular_event_without_a_free_option_fails(tree: Tree) -> None:
    tree.library["events"]["E-001"]["options"] = [
        option("Betale", -100),
        option("Abonnere", 0, monthly_cost=100),
    ]
    assert errors_of(tree) == [
        "library/v1/events/E-001.yaml: (top): a regular event needs an option with no cost (FR-17)"
    ]


def test_frozen_version_with_a_stale_fingerprint_fails(tree: Tree) -> None:
    # The manifest's own fields count, so freeze first, then take the fingerprint.
    tree.library["manifest"]["frozen"] = True
    computed = collect_content(tree.write()).fingerprints["library/v1"]
    tree.library["manifest"]["fingerprint"] = computed
    assert errors_of(tree) == []

    tree.library["events"]["E-001"]["options"][0]["stress"] = 3
    errors = errors_of(tree)
    assert len(errors) == 1
    assert errors[0].startswith(
        "library/v1/manifest.yaml: fingerprint: the version is frozen and its fingerprint is"
    )


def test_frozen_config_with_a_stale_fingerprint_fails(tree: Tree) -> None:
    tree.configs["v1"]["manifest"]["frozen"] = True
    tree.configs["v1"]["manifest"]["fingerprint"] = collect_content(tree.write()).fingerprints[
        "config/v1"
    ]
    assert errors_of(tree) == []

    tree.configs["v1"]["figures"]["wellbeing_threshold"]["value"] = 55
    errors = errors_of(tree)
    assert len(errors) == 1
    assert errors[0].startswith(
        "config/v1/manifest.yaml: fingerprint: the version is frozen and its fingerprint is"
    )


def test_unknown_keys_duplicate_keys_and_a_wrong_file_name_fail(tree: Tree) -> None:
    tree.library["events"]["E-001"]["colour"] = "red"
    tree.library["events"]["E-009"] = tree.library["events"].pop("E-003")
    root = tree.write()
    manifest = root / "config" / "test-v1" / "manifest.yaml"
    manifest.write_text("frozen: false\nfrozen: true\n", encoding="utf-8")
    errors = collect_content(root).errors
    assert len(errors) == 3
    assert errors[0].startswith("config/test-v1/manifest.yaml: the key 'frozen' is written twice")
    assert errors[1:] == [
        "library/v1/events/E-001.yaml: colour: Extra inputs are not permitted",
        "library/v1/events/E-009.yaml: id: 'E-003' doesn't match the file name 'E-009'",
    ]


@pytest.mark.parametrize(
    ("plant", "expected"),
    [
        (lambda r: (r / "config" / "v2").write_text("x"), "config/v2: isn't a version folder"),
        (lambda r: (r / "config" / "old").mkdir(), "config/old: isn't a version folder"),
        (
            lambda r: (r / "config" / "v1" / "notes.txt").write_text("x"),
            "config/v1/notes.txt: isn't expected here",
        ),
        (
            lambda r: (r / "library" / "v1" / "events" / "E-001.yml").write_text("x"),
            "library/v1/events/E-001.yml: isn't an event file",
        ),
        (
            lambda r: (r / "library" / "v1" / "events" / "E-004.yaml").write_text(""),
            "library/v1/events/E-004.yaml: is empty",
        ),
        (
            lambda r: (r / "config" / "test-v1" / "figures.yaml").unlink(),
            "config/test-v1/figures.yaml: missing",
        ),
    ],
)
def test_each_loader_guard(tree: Tree, plant: Callable[[Path], object], expected: str) -> None:
    root = tree.write()
    plant(root)
    errors = collect_content(root).errors
    assert len(errors) == 1, errors
    assert errors[0].startswith(expected)


def test_library_naming_a_missing_config_fails(tree: Tree) -> None:
    tree.library["manifest"]["config"] = "v7"
    assert errors_of(tree) == ["library/v1/manifest.yaml: config: there is no config 'v7'"]


def test_hidden_and_os_files_are_skipped(tree: Tree) -> None:
    root = tree.write()
    for folder in (
        root,
        root / "config",
        root / "config" / "v1",
        root / "library" / "v1" / "events",
    ):
        for name in (".DS_Store", "Thumbs.db", "desktop.ini", ".gitkeep"):
            (folder / name).write_text("x")
    assert collect_content(root).errors == []


@pytest.mark.parametrize("kind", ["config", "library"])
def test_a_tree_without_a_play_version_fails(tree: Tree, kind: str) -> None:
    if kind == "config":
        tree.configs.pop("v1")
        tree.library["manifest"]["config"] = "test-v1"
        tree.libraries = {"test-v1": tree.libraries.pop("v1")}
    else:
        tree.libraries = {"test-v1": tree.libraries.pop("v1")}
    errors = errors_of(tree)
    assert f"{kind}: has no play version (a vN folder)" in errors


@pytest.mark.parametrize(
    ("value", "shown"),
    [("-0500", "'-0500'"), ("1:30", "'1:30'"), ("0x1F", "'0x1F'"), ("1_000", "'1_000'")],
)
def test_yaml_int_forms_other_than_plain_decimal_fail(tree: Tree, value: str, shown: str) -> None:
    root = tree.write()
    path = root / "library" / "v1" / "events" / "E-001.yaml"
    text = path.read_text(encoding="utf-8").replace("money: -100", f"money: {value}", 1)
    path.write_text(text, encoding="utf-8")
    errors = collect_content(root).errors
    assert len(errors) == 1
    assert errors[0].startswith(f"library/v1/events/E-001.yaml: {shown} isn't a plain whole number")


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("? [a, b]\n: c\n", "a key isn't a plain value"),
        ("a: &x [*x]\n", "an alias refers to itself"),
    ],
)
def test_complex_keys_and_recursive_aliases_are_error_lines(
    tree: Tree, text: str, message: str
) -> None:
    root = tree.write()
    (root / "config" / "test-v1" / "manifest.yaml").write_text(text, encoding="utf-8")
    errors = collect_content(root).errors
    assert len(errors) == 1
    assert errors[0].startswith(f"config/test-v1/manifest.yaml: {message}")


def test_library_cant_name_a_test_config(tree: Tree) -> None:
    tree.library["manifest"]["config"] = "test-v1"
    assert errors_of(tree) == [
        "library/v1/manifest.yaml: config: a library can't name a test config ('test-v1')"
    ]


def test_load_content_lists_every_error(tree: Tree) -> None:
    tree.configs["v1"]["figures"]["start_year"]["value"] = 0.5
    tree.library["events"]["E-001"]["options"][0]["stress"] = 25
    with pytest.raises(ContentLoadError) as raised:
        load_content(tree.write())
    assert len(raised.value.errors) == 2


# --- fingerprint --------------------------------------------------------------------------


def test_fingerprint_ignores_text_and_changes_on_mechanics(tree: Tree) -> None:
    before = collect_content(tree.write()).fingerprints

    tree.library["events"]["E-001"]["title"] = "En annen tittel"
    tree.library["events"]["E-001"]["options"][1]["text"] = "Bare ny tekst"
    tree.library["events"]["E-001"]["options"][0]["tip"] = "Et nytt tips"
    tree.configs["v1"]["figures"]["start_year"]["source"] = "En bedre kilde"
    assert collect_content(tree.write()).fingerprints == before

    tree.library["events"]["E-001"]["options"][1]["social"] = 2
    tree.configs["v1"]["figures"]["start_year"]["value"] = 2027
    after = collect_content(tree.write()).fingerprints
    assert after["library/v1"] != before["library/v1"]
    assert after["config/v1"] != before["config/v1"]
    assert after["config/test-v1"] == before["config/test-v1"]


def test_fingerprint_ignores_a_citation_edit(tree: Tree) -> None:
    source = [{"citation": "Første kilde", "seen": date(2026, 11, 29)}]
    tree.library["events"]["E-001"]["source"] = source
    before = collect_content(tree.write()).fingerprints["library/v1"]
    source[0]["citation"] = "Rettet kilde"
    assert collect_content(tree.write()).fingerprints["library/v1"] == before


# --- texts ---------------------------------------------------------------------------------


def test_two_texts_with_one_kind_and_key_fail(tree: Tree) -> None:
    tree.library["texts"]["T-009"] = text("T-009", "question", "Hva nå?")
    assert errors_of(tree) == [
        "library/v1/texts/T-002.yaml: key: start 'question' is also the key of T-009",
        "library/v1/texts/T-009.yaml: key: start 'question' is also the key of T-002",
    ]


def test_a_missing_start_key_fails(tree: Tree) -> None:
    del tree.library["texts"]["T-008"]
    assert errors_of(tree) == [
        "library/v1/texts: kind 'start' has no text with the key 'goal_meaning.experience'"
    ]


def test_declared_placeholders_must_match_the_text(tree: Tree) -> None:
    tree.library["texts"]["T-001"]["placeholders"] = []
    tree.library["texts"]["T-002"]["placeholders"] = ["nickname"]
    assert errors_of(tree) == [
        "library/v1/texts/T-001.yaml: placeholders: declares [] but the text uses ['nickname']",
        "library/v1/texts/T-002.yaml: placeholders: declares ['nickname'] but the text uses []",
    ]


def test_start_texts_may_use_only_the_nickname(tree: Tree) -> None:
    # `month` is in lists.yaml, but the start view has no month to fill in.
    tree.library["texts"]["T-002"] = text(
        "T-002", "question", "Hva skjer i {month}?", placeholders=["month"]
    )
    assert errors_of(tree) == [
        "library/v1/texts/T-002.yaml: placeholders: kind 'start' can't use {month} "
        "(allowed: nickname)"
    ]


def test_texts_fall_under_the_year_rule_and_the_fixed_lists(tree: Tree) -> None:
    tree.library["texts"]["T-002"]["text"] = "Hva vil du ha klart i 2030?"
    tree.library["lists"]["placeholders"] = ["month"]
    errors = errors_of(tree)
    assert "library/v1/texts/T-002.yaml: text: game text can't write a year" in errors[1]
    assert errors[0] == (
        "library/v1/texts/T-001.yaml: text: the placeholder {nickname} isn't in lists.yaml"
    )


def test_a_text_change_keeps_the_fingerprint_and_a_version_change_does_not(tree: Tree) -> None:
    before = load_content(tree.write()).libraries["v1"].fingerprint
    tree.library["texts"]["T-002"]["text"] = "Hva vil du egentlig?"
    assert load_content(tree.write()).libraries["v1"].fingerprint == before
    tree.library["texts"]["T-002"]["version"] = 2
    assert load_content(tree.write()).libraries["v1"].fingerprint != before


def test_a_text_key_change_changes_the_fingerprint(tree: Tree) -> None:
    before = load_content(tree.write()).libraries["v1"].fingerprint
    # Swap two goal names: every required key is still there, but each text moved.
    texts = tree.library["texts"]
    texts["T-003"]["key"], texts["T-005"]["key"] = texts["T-005"]["key"], texts["T-003"]["key"]
    assert load_content(tree.write()).libraries["v1"].fingerprint != before


def test_a_placeholder_change_changes_the_fingerprint(tree: Tree) -> None:
    tree.library["texts"]["T-001"]["text"] = "Hei"
    tree.library["texts"]["T-001"]["placeholders"] = []
    before = load_content(tree.write()).libraries["v1"].fingerprint
    tree.library["texts"]["T-001"]["text"] = "Hei, {nickname}"
    tree.library["texts"]["T-001"]["placeholders"] = ["nickname"]
    assert load_content(tree.write()).libraries["v1"].fingerprint != before


def test_a_library_without_texts_fails(tree: Tree) -> None:
    root = tree.write()
    for path in (root / "library" / "v1" / "texts").iterdir():
        path.unlink()
    (root / "library" / "v1" / "texts").rmdir()
    assert collect_content(root).errors == ["library/v1/texts: missing"]


# --- missing id ---------------------------------------------------------------------------


def test_lookup_of_a_missing_id_is_content_id_missing(tree: Tree) -> None:
    library = load_content(tree.write()).libraries["v1"]
    with pytest.raises(ContentIdMissing) as raised:
        library.event("E-999")
    assert (raised.value.kind, raised.value.id, raised.value.version) == ("event", "E-999", "v1")
    assert not isinstance(raised.value, KeyError)


@pytest.fixture
def content(tmp_path: Path) -> ContentSet:
    """Overrides conftest's empty content for the API test below."""
    return load_content(Tree(tmp_path / "api-content").write())


def test_missing_id_in_a_request_is_internal_error_with_one_log_line(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    async def lookup(request: Request) -> None:
        request.app.state.content.libraries["v1"].event("E-999")

    app.add_api_route("/api/test-missing-id", lookup)
    caplog.set_level(logging.INFO)
    with TestClient(app, raise_server_exceptions=False) as client:
        caplog.clear()
        response = client.get("/api/test-missing-id")

    assert response.status_code == 500
    body = response.json()
    assert body["code"] == ErrorCode.internal_error.value
    assert body["message"] == MESSAGES[ErrorCode.internal_error]
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1
    line = errors[0].getMessage()
    assert "E-999" in line
    assert "python -m app.cli clear-game-data" in line
    record = errors[0].__dict__
    assert record["code"] == "content_id_missing"
    assert (record["kind"], record["content_id"], record["version"]) == ("event", "E-999", "v1")
