"""The content loader on temporary content trees (AD-6, AD-7, AD-16; Story 2.1 I/O matrix)."""

import logging
import shutil
from collections.abc import Callable
from copy import deepcopy
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app import cli, main
from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from app.shared.api.errors import MESSAGES, ErrorCode
from app.shared.content.fingerprint import canonical, placeholder_names
from app.shared.content.loader import ContentLoadError, collect_content, load_content
from app.shared.engine.content_model import (
    ContentIdMissing,
    ContentSet,
    EffectParams,
    Event,
    LibraryManifest,
    Text,
)
from app.shared.engine.ledger import SYSTEM_CAUSES
from app.shared.tests.engine_fixtures import (
    ACTIVITY_KINDS,
    BELONGINGS_TEXTS,
    CREDIT_TEXTS,
    CRISIS_TEXTS,
    DISCLOSURE_TEXTS,
    ENDING_TEXTS,
    EXPLAIN_TEXTS,
    MONEY_TEXTS,
    PHONE_TEXTS,
    WORK_TEXTS,
    crisis_event,
    flag_clear,
    flag_set,
    money,
    monthly_cost,
)
from tests.content_fixtures import (
    EFFECTS,
    Tree,
    crisis_events,
    expenses,
    message,
    open_options,
    option,
    room_state,
    text,
)

DB = "postgresql://u:p@localhost:5432/lifemode"


@pytest.fixture
def tree(tmp_path: Path) -> Tree:
    return Tree(tmp_path / "content")


def errors_of(tree: Tree) -> list[str]:
    return collect_content(tree.write(), EFFECTS).errors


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
    assert list(library.events) == ["E-000", "E-001", "E-002", "E-003"]
    assert library.event("E-002").boomerang is not None
    assert library.gift_event().id == "E-000"
    assert [e.id for e in library.regular_events] == ["E-001", "E-002", "E-003"]
    assert content.configs["v1"].figures.start_year.value == 2026
    # The fixture's texts: Epic 2's 54, the bank's (Story 3.1), then the year end's 7, the
    # teaser's 24 (Story 4.1; Story 5.5's boomerang hint), the recap's 8 (Stories 4.3, 5.2
    # and 6.1), the phone's (Story 5.1) and «Hvorfor?»'s (Story 9.1). Story 6.3 swaps the
    # hub's two quiet sentences for one and adds the job view's (`work`), Story 4.4 the
    # ending's (`ending`), and Story 4.5 the ending's three choices with their tips by
    # mechanism and sign. Story 7.1 adds the card's (`credit`), Story 8.3 the moped's in the
    # bank (`belongings`), Story 9.3 the disclosures' (`disclosure`), Story 7.5 the crisis
    # check's (`crisis`).
    texts = 54 + len(MONEY_TEXTS) + 39 + len(PHONE_TEXTS) + len(EXPLAIN_TEXTS)
    texts += len(WORK_TEXTS) + len(ENDING_TEXTS) + len(CREDIT_TEXTS) + len(BELONGINGS_TEXTS)
    texts += len(DISCLOSURE_TEXTS) + len(CRISIS_TEXTS)
    assert list(library.texts) == [f"T-{n:03d}" for n in range(1, texts)]
    # The bank's messages, then the savings target's four (Story 9.5).
    assert list(library.messages) == [f"M-00{n}" for n in range(1, 7)] + [
        f"M-17{n}" for n in range(4)
    ]
    assert list(library.activities) == [f"A-00{n}" for n in range(1, 8)]
    assert library.look_ids() == [f"look-{n}" for n in range(1, 7)]
    assert library.text("start", "heading").placeholders == ["nickname"]


def test_events_come_back_sorted_by_id(tree: Tree) -> None:
    items = tree.library["events"]
    tree.library["events"] = {k: items[k] for k in ("E-003", "E-001", "E-000", "E-002")}
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    assert list(library.events) == ["E-000", "E-001", "E-002", "E-003"]


def test_versions_are_ordered_by_number_and_test_versions_are_never_candidates(
    tree: Tree,
) -> None:
    for name in ("v10", "v2"):
        tree.libraries[name] = tree.library | {"manifest": {"config": "v1", "frozen": False}}
    tree.libraries["test-v1"] = tree.libraries["v1"] | {
        "manifest": {"config": "test-v1", "frozen": False}
    }
    content = load_content(tree.write(), EFFECTS)
    assert list(content.libraries) == ["v1", "v2", "v10", "test-v1"]
    assert [lib.name for lib in content.candidate_libraries] == ["v1", "v2", "v10"]


# --- refusals -----------------------------------------------------------------------------


def test_float_figure_fails_naming_file_and_field(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree.configs["v1"]["figures"]["wellbeing_threshold"]["value"] = 0.4
    root = tree.write()
    errors = collect_content(root, EFFECTS).errors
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


def amount(written: str) -> str:
    return (
        f"game text can't write an amount ({written!r}); "
        "the engine writes amounts through a placeholder"
    )


def test_an_amount_that_looks_like_a_year_fails_once_as_an_amount(tree: Tree) -> None:
    tree.library["events"]["E-001"]["text"] = "Det koster 2000 kr."
    assert errors_of(tree) == [f"library/v1/events/E-001.yaml: text: {amount('2000 kr.')}"]


@pytest.mark.parametrize(
    ("written", "found"),
    [
        ("Spar 100 000 kr i år.", "100 000 kr"),
        ("Det koster NOK 500.", "NOK 500"),
        ("Du får 500 kroner.", "500 kroner"),
        ("Lånet er på 12.800.", "12.800"),
        ("Hun skylder deg kr 300.", "kr 300"),
        ("Prisen er 4\u00a0500.", "4\u00a0500"),
        ("Den kostet 500,- på salg.", "500,-"),
        ("Det koster NOK500.", "NOK500"),
        ("Det koster KR 400.", "KR 400"),
        ("Kr 200 er mye.", "Kr 200"),
        ("Hun vant 2 millioner kroner.", "2 millioner kroner"),
        ("Huset koster 1,5 mill. kr.", "1,5 mill. kr."),
        ("Du får 3 tusen kroner.", "3 tusen kroner"),
        ("Brusen koster 3,50 kr.", "3,50 kr."),
        ("Lønna er 250000 i året.", "250000"),
    ],
)
def test_an_amount_in_an_event_text_fails_naming_item_and_field(
    tree: Tree, written: str, found: str
) -> None:
    tree.library["events"]["E-001"]["options"][1]["text"] = written
    assert errors_of(tree) == [f"library/v1/events/E-001.yaml: options[1].text: {amount(found)}"]


@pytest.mark.parametrize(
    "written",
    [
        "Når du fyller 20, flytter du ut.",
        "Du får {amount} kr.",
        "Det er nok 3 ganger nå.",
        "Bussen går kl. 12.30.",
        "Hun har 300 kroneis i fryseren.",
        "Han er 17, og hun er 18.",
    ],
)
def test_bare_numbers_and_amount_placeholders_pass(tree: Tree, written: str) -> None:
    tree.library["events"]["E-001"]["text"] = written
    assert errors_of(tree) == []


def test_the_amount_rule_covers_start_texts(tree: Tree) -> None:
    tree.library["texts"]["T-002"]["text"] = "Kan du spare 50 000 kr?"
    assert errors_of(tree) == [f"library/v1/texts/T-002.yaml: text: {amount('50 000 kr')}"]


def test_the_amount_rule_covers_lists_texts(tree: Tree) -> None:
    tree.library["lists"]["senders"][0]["name"] = "Banken 500 kr"
    assert errors_of(tree) == [f"library/v1/lists.yaml: senders[0].name: {amount('500 kr')}"]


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
    events["E-001"]["options"][0]["effects"] = [money(-150), monthly_cost(75)]
    assert errors_of(tree) == [
        "library/v1/events/E-001.yaml: options[0].effects[0].amount: 150 isn't the value of a "
        "cited param (price_cinema)",
        "library/v1/events/E-001.yaml: options[0].effects[1].amount: 75 isn't the value of a "
        "cited param (price_cinema)",
    ]
    # A citation among the sources exempts the event.
    events["E-001"]["source"].append({"citation": "En kilde", "seen": date(2026, 11, 29)})
    assert errors_of(tree) == []


def test_lone_follow_up_fails(tree: Tree) -> None:
    del tree.library["events"]["E-002"]
    assert errors_of(tree) == [
        "library/v1/events/E-003.yaml: boomerang.pair: 'lending' has no opener"
    ]


@pytest.mark.parametrize("change", [flag_set, flag_clear])
def test_option_setting_a_derived_flag_fails(tree: Tree, change: Callable[..., Any]) -> None:
    tree.library["events"]["E-001"]["options"][0]["effects"].append(
        change("owns_moped", "Du har moped.")
    )
    assert errors_of(tree) == [
        "library/v1/events/E-001.yaml: options[0].effects[1].flag: 'owns_moped' is a derived "
        "flag; content may require or block it, never set or clear it (AD-16)"
    ]


def test_option_changing_an_unlisted_flag_fails(tree: Tree) -> None:
    tree.library["events"]["E-001"]["options"][1]["effects"] = [flag_set("nope", "Noe.")]
    assert errors_of(tree) == [
        "library/v1/events/E-001.yaml: options[1].effects[0].flag: 'nope' isn't a flag in "
        "lists.yaml"
    ]


def test_regular_event_without_a_free_option_fails(tree: Tree) -> None:
    tree.library["events"]["E-001"]["options"] = [
        option("Betale", money(-100)),
        option("Abonnere", monthly_cost(100)),
    ]
    assert errors_of(tree) == [
        "library/v1/events/E-001.yaml: (top): a regular event needs an option with no cost (FR-17)"
    ]


# --- option effects (AD-21, Story 2.5) -------------------------------------------------------


def test_loaded_effects_are_typed_by_the_kernels_param_models(tree: Tree) -> None:
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    opener = library.event("E-002")
    assert isinstance(opener, Event)
    kinds = [(ref.kind, type(ref.params).__name__) for ref in opener.options[0].effects]
    assert kinds == [("money", "MoneyParams"), ("flag_set", "FlagSetParams")]
    assert opener.flags_set == {"lent_money"}


def test_an_effect_kind_not_in_lists_fails(tree: Tree) -> None:
    tree.library["events"]["E-001"]["options"][0]["effects"] = [{"kind": "teleport", "to": "x"}]
    assert errors_of(tree) == [
        "library/v1/events/E-001.yaml: options[0].effects[0].kind: 'teleport' isn't an effect "
        "kind in lists.yaml"
    ]


def test_a_listed_kind_with_no_handler_fails(tree: Tree) -> None:
    tree.library["lists"]["effect_kinds"].append({"kind": "teleport", "owner": "life"})
    tree.library["events"]["E-001"]["options"][0]["effects"] = [{"kind": "teleport"}]
    assert errors_of(tree) == [
        "library/v1/lists.yaml: effect_kinds[4].kind: 'teleport' has no effect handler in the "
        "kernel",
        "library/v1/events/E-001.yaml: options[0].effects[0].kind: 'teleport' has no effect "
        "handler in the kernel",
    ]


def test_a_kind_whose_handler_is_another_slices_fails(tree: Tree) -> None:
    tree.library["lists"]["effect_kinds"][0]["owner"] = "account"
    assert errors_of(tree) == [
        "library/v1/lists.yaml: effect_kinds[0].owner: the handler of 'money' belongs to 'life', "
        "not 'account'"
    ]


def test_with_no_handlers_every_effect_fails(tree: Tree) -> None:
    errors = collect_content(tree.write(), {}).errors
    assert (
        "library/v1/lists.yaml: effect_kinds[0].kind: 'money' has no effect handler in the "
        "kernel" in errors
    )
    assert (
        "library/v1/events/E-001.yaml: options[0].effects[0].kind: 'money' has no effect "
        "handler in the kernel"
    ) in errors


@pytest.mark.parametrize(
    ("effect", "message"),
    [
        ({"kind": "money"}, "options[0].effects[0].amount: Field required"),
        (money(0), "options[0].effects[0]: a money effect needs an amount other than 0"),
        (money(100, card_payable=True), "options[0].effects[0]: card_payable needs a cost"),
        (money(-100, colour="red"), "options[0].effects[0].colour: Extra inputs are not permitted"),
        (monthly_cost(-100), "options[0].effects[0].amount: Input should be greater than 0"),
        (
            monthly_cost(100, binding_months=-1),
            "options[0].effects[0].binding_months: Input should be greater than or equal to 0",
        ),
        ({"kind": "flag_set", "flag": "lent_money"}, "options[0].effects[0].text: Field required"),
    ],
)
def test_effect_params_that_miss_the_param_model_fail(
    tree: Tree, effect: dict[str, Any], message: str
) -> None:
    tree.library["events"]["E-001"]["options"][0]["effects"] = [effect]
    errors = errors_of(tree)
    assert len(errors) == 1
    assert errors[0].startswith(f"library/v1/events/E-001.yaml: {message}")


@pytest.mark.parametrize(
    ("effects", "key"),
    [
        ([money(-100), money(-100)], "money"),
        ([monthly_cost(100), monthly_cost(100)], "monthly cost"),
        (
            [flag_set("lent_money", "Lånt."), flag_clear("lent_money", "Betalt.")],
            "the flag lent_money",
        ),
    ],
)
def test_an_option_has_one_effect_per_key(
    tree: Tree, effects: list[dict[str, Any]], key: str
) -> None:
    tree.library["events"]["E-001"]["options"][0]["effects"] = effects
    assert errors_of(tree) == [
        f"library/v1/events/E-001.yaml: options[0].effects[1]: a second effect on {key} "
        "(effects[0] has it); an option has one"
    ]


def test_a_regular_event_with_amounts_needs_a_source(tree: Tree) -> None:
    tree.library["events"]["E-001"]["source"] = []
    assert (
        "library/v1/events/E-001.yaml: (top): an event with amounts needs a source for them"
        in errors_of(tree)
    )


def test_a_flag_effects_text_follows_the_game_text_rules(tree: Tree) -> None:
    tree.library["events"]["E-002"]["options"][0]["effects"][1]["text"] = "Emma skylder 500 kr."
    errors = errors_of(tree)
    assert len(errors) == 1
    assert errors[0].startswith(
        "library/v1/events/E-002.yaml: options[0].effects[1].text: game text can't write an amount"
    )


def test_startup_and_the_content_check_fail_on_an_unhandled_kind(
    tree: Tree, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree.library["lists"]["effect_kinds"].append({"kind": "teleport", "owner": "life"})
    root = tree.write()
    assert cli.content_check(root) == 1
    monkeypatch.setattr(main, "CONTENT_ROOT", root)
    with pytest.raises(ContentLoadError, match="'teleport' has no effect handler"):
        create_app(build_kernel(), Settings(app_env="ci", database_url=DB))  # type: ignore[call-arg]


def test_frozen_version_with_a_stale_fingerprint_fails(tree: Tree) -> None:
    # The manifest's own fields count, so freeze first, then take the fingerprint; the
    # config is frozen too, since a frozen library needs a frozen config (Story 10.3).
    tree.freeze()
    assert errors_of(tree) == []

    tree.library["events"]["E-001"]["options"][0]["stress"] = 3
    errors = errors_of(tree)
    assert len(errors) == 1
    assert errors[0].startswith(
        "library/v1/manifest.yaml: fingerprint: the version is frozen and its fingerprint is"
    )


def test_frozen_config_with_a_stale_fingerprint_fails(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    tree.configs["v1"]["manifest"]["frozen"] = True
    tree.configs["v1"]["manifest"]["fingerprint"] = collect_content(
        tree.write(), EFFECTS
    ).fingerprints["config/v1"]
    assert errors_of(tree) == []

    tree.configs["v1"]["figures"]["wellbeing_threshold"]["value"] = 55
    result = collect_content(tree.write(), EFFECTS)
    assert len(result.errors) == 1
    assert result.errors[0].startswith(
        "config/v1/manifest.yaml: fingerprint: the version is frozen and its fingerprint is"
    )
    # Story 10.3: the clean library is checked against the config, but stays out of the
    # content set with it, and the check fails on the config's error alone.
    assert "library/v1" in result.fingerprints
    assert "v1" not in result.content.libraries
    assert cli.main(["content", "check", "--root", str(tree.root), "--no-runs"]) == 1
    assert (
        "ERROR config/v1/manifest.yaml: fingerprint: the version is frozen"
        in capsys.readouterr().out
    )


def test_unknown_keys_duplicate_keys_and_a_wrong_file_name_fail(tree: Tree) -> None:
    tree.library["events"]["E-001"]["colour"] = "red"
    tree.library["events"]["E-009"] = tree.library["events"].pop("E-003")
    root = tree.write()
    manifest = root / "config" / "test-v1" / "manifest.yaml"
    manifest.write_text("frozen: false\nfrozen: true\n", encoding="utf-8")
    errors = collect_content(root, EFFECTS).errors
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
    errors = collect_content(root, EFFECTS).errors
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
    assert collect_content(root, EFFECTS).errors == []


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
    text = path.read_text(encoding="utf-8").replace("amount: -100", f"amount: {value}", 1)
    path.write_text(text, encoding="utf-8")
    errors = collect_content(root, EFFECTS).errors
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
    errors = collect_content(root, EFFECTS).errors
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
        load_content(tree.write(), EFFECTS)
    assert len(raised.value.errors) == 2


# --- fingerprint --------------------------------------------------------------------------


def test_fingerprint_ignores_text_and_changes_on_mechanics(tree: Tree) -> None:
    before = collect_content(tree.write(), EFFECTS).fingerprints

    tree.library["events"]["E-001"]["title"] = "En annen tittel"
    tree.library["events"]["E-001"]["options"][1]["text"] = "Bare ny tekst"
    tree.library["events"]["E-001"]["options"][0]["tip"] = "Et nytt tips"
    tree.configs["v1"]["figures"]["start_year"]["source"] = "En bedre kilde"
    assert collect_content(tree.write(), EFFECTS).fingerprints == before

    tree.library["events"]["E-001"]["options"][1]["social"] = 2
    tree.configs["v1"]["figures"]["start_year"]["value"] = 2027
    after = collect_content(tree.write(), EFFECTS).fingerprints
    assert after["library/v1"] != before["library/v1"]
    assert after["config/v1"] != before["config/v1"]
    assert after["config/test-v1"] == before["config/test-v1"]


def test_a_defaulted_field_keeps_the_canonical_form() -> None:
    """#178: a field added with a default, to a content model, an effect's params or the
    manifest, leaves the canonical form of the content written before it as it was."""
    manifest = LibraryManifest(config="v1", frozen=True)

    class LaterManifest(LibraryManifest):
        notes: list[str] = []
        level: int = 0

    assert canonical(manifest) == {"config": "v1", "frozen": True}
    assert canonical(LaterManifest(config="v1", frozen=True)) == canonical(manifest)
    assert canonical(LaterManifest(config="v1", frozen=True, level=2)) != canonical(manifest)

    class Params(EffectParams):
        amount: int

    class LaterParams(Params):
        card_payable: bool = False
        note: Text | None = None

    assert canonical(LaterParams(amount=5)) == canonical(Params(amount=5)) == {"amount": 5}
    assert canonical(LaterParams(amount=5, card_payable=True)) != canonical(Params(amount=5))
    # A plain text is a text-only edit, a placeholder isn't.
    assert canonical(LaterParams(amount=5, note="Hei")) == canonical(Params(amount=5))
    assert canonical(LaterParams(amount=5, note="Hei {nickname}")) == {
        "amount": 5,
        "note": ["nickname"],
    }


def test_a_text_gives_its_placeholder_names() -> None:
    """AD-13, #123: `{name}` and `{name:arg}` are `name`, sorted, once each."""
    assert placeholder_names("I {month:+3}, {nickname}, og {month} igjen") == ["month", "nickname"]
    assert placeholder_names("Ingen her") == []


def test_a_crisis_events_steps_are_texts_in_the_fingerprint(tree: Tree) -> None:
    """The steps are a list of texts: rewording keeps the fingerprint, while a step that
    gains or loses `{owed}`, or one step fewer, changes it."""
    tree.library["events"] |= crisis_events()
    event = tree.library["events"]["E-130"]

    def fingerprint() -> str:
        return load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint

    before = fingerprint()
    event["steps"][0] = "Nå mangler {owed}. Hva gjør du?"
    assert fingerprint() == before
    event["steps"][1] = "Det mangler fortsatt noe."
    assert fingerprint() != before
    event["steps"][1] = "Steg 2 {owed}"
    assert fingerprint() == before
    # The same placeholders in every step left, one step fewer.
    event["steps"] = event["steps"][:2]
    assert fingerprint() != before


def test_fingerprint_command_prints_only_complete_versions(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    """Spec 2.1's deferred item: a version with a broken file gets no fingerprint; the
    others do, and every error goes to stderr with exit 1."""
    tree.library["events"]["E-001"]["colour"] = "red"
    assert cli.main(["content", "fingerprint", "--root", str(tree.write())]) == 1
    out, err = capsys.readouterr()
    assert [line.split()[0] for line in out.splitlines()] == ["config/v1", "config/test-v1"]
    assert err.splitlines() == [
        "ERROR library/v1/events/E-001.yaml: colour: Extra inputs are not permitted"
    ]
    # A broken config: neither it nor the library built for it gets a fingerprint.
    del tree.library["events"]["E-001"]["colour"]
    root = tree.write()
    (root / "config" / "v1" / "extra.yaml").write_text("a: 1\n", encoding="utf-8")
    assert cli.main(["content", "fingerprint", "--root", str(root)]) == 1
    out, err = capsys.readouterr()
    assert [line.split()[0] for line in out.splitlines()] == ["config/test-v1"]
    assert err.splitlines()[0].startswith("ERROR config/v1/extra.yaml: isn't expected here")


def test_fingerprint_command_in_the_freeze_workflow(
    tree: Tree, capsys: pytest.CaptureFixture[str]
) -> None:
    """AD-7: set `frozen: true` on the config and the library, run the command, write the
    values it prints into the manifests; the mismatch is the only error until then."""
    tree.configs["v1"]["manifest"]["frozen"] = True
    tree.library["manifest"]["frozen"] = True
    root = tree.write()
    assert cli.main(["content", "fingerprint", "--root", str(root)]) == 1
    out, err = capsys.readouterr()
    printed = dict(line.split() for line in out.splitlines())
    assert set(printed) == {"config/v1", "config/test-v1", "library/v1"}
    assert [line.split(": ")[0] for line in err.splitlines()] == [
        "ERROR config/v1/manifest.yaml",
        "ERROR library/v1/manifest.yaml",
    ]
    tree.configs["v1"]["manifest"]["fingerprint"] = printed["config/v1"]
    tree.library["manifest"]["fingerprint"] = printed["library/v1"]
    assert cli.main(["content", "fingerprint", "--root", str(tree.write())]) == 0
    assert capsys.readouterr().out == out


def test_fingerprint_ignores_a_citation_edit(tree: Tree) -> None:
    source = [{"citation": "Første kilde", "seen": date(2026, 11, 29)}]
    tree.library["events"]["E-001"]["source"] = source
    before = collect_content(tree.write(), EFFECTS).fingerprints["library/v1"]
    source[0]["citation"] = "Rettet kilde"
    assert collect_content(tree.write(), EFFECTS).fingerprints["library/v1"] == before


# --- texts ---------------------------------------------------------------------------------


def test_two_texts_with_one_kind_and_key_fail(tree: Tree) -> None:
    tree.library["texts"]["T-999"] = text("T-999", "question", "Hva nå?")
    assert errors_of(tree) == [
        "library/v1/texts/T-002.yaml: key: start 'question' is also the key of T-999",
        "library/v1/texts/T-999.yaml: key: start 'question' is also the key of T-002",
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
        "library/v1/texts/T-002.yaml: placeholders: kind 'start' can't use {month} in "
        "'question' (allowed: nickname)"
    ]


def test_texts_fall_under_the_year_rule_and_the_fixed_lists(tree: Tree) -> None:
    tree.library["texts"]["T-002"]["text"] = "Hva vil du ha klart i 2030?"
    tree.library["lists"]["placeholders"] = ["month"]
    errors = errors_of(tree)
    assert any(
        e.startswith("library/v1/texts/T-002.yaml: text: game text can't write a year")
        for e in errors
    )
    assert (
        "library/v1/texts/T-001.yaml: text: the placeholder {nickname} isn't in lists.yaml"
    ) in errors
    assert "library/v1/texts/T-009.yaml: text: the placeholder {amount} isn't in lists.yaml" in (
        errors
    )


def test_a_text_change_keeps_the_fingerprint_and_a_version_change_does_not(tree: Tree) -> None:
    before = load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint
    tree.library["texts"]["T-002"]["text"] = "Hva vil du egentlig?"
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint == before
    tree.library["texts"]["T-002"]["version"] = 2
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint != before


def test_a_text_key_change_changes_the_fingerprint(tree: Tree) -> None:
    before = load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint
    # Swap two goal names: every required key is still there, but each text moved.
    texts = tree.library["texts"]
    texts["T-003"]["key"], texts["T-005"]["key"] = texts["T-005"]["key"], texts["T-003"]["key"]
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint != before


def test_a_placeholder_change_changes_the_fingerprint(tree: Tree) -> None:
    tree.library["texts"]["T-001"]["text"] = "Hei"
    tree.library["texts"]["T-001"]["placeholders"] = []
    before = load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint
    tree.library["texts"]["T-001"]["text"] = "Hei, {nickname}"
    tree.library["texts"]["T-001"]["placeholders"] = ["nickname"]
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint != before


def test_a_missing_result_key_fails(tree: Tree) -> None:
    gone = next(k for k, t in tree.library["texts"].items() if t["key"] == "outcome.room_same")
    del tree.library["texts"][gone]
    assert errors_of(tree) == [
        "library/v1/texts: kind 'result' has no text with the key 'outcome.room_same'"
    ]


def test_a_text_key_may_use_only_its_own_placeholders(tree: Tree) -> None:
    # `before` is a result placeholder, but the spent chip has only an amount.
    key = next(k for k, t in tree.library["texts"].items() if t["key"] == "chip.spent")
    tree.library["texts"][key] = text(key, "chip.spent", "{before} brukt", "result")
    assert errors_of(tree) == [
        f"library/v1/texts/{key}.yaml: placeholders: kind 'result' can't use {{before}} in "
        "'chip.spent' (allowed: amount)"
    ]


LOOK_IDS = "['look-1', 'look-2', 'look-3', 'look-4', 'look-5', 'look-6']"


def test_five_looks_fail(tree: Tree) -> None:
    del tree.library["lists"]["looks"][5]
    assert errors_of(tree) == [
        f"library/v1/lists.yaml: (top): looks must be exactly {LOOK_IDS}, in that order"
    ]


def test_a_look_id_outside_look_1_to_6_fails(tree: Tree) -> None:
    tree.library["lists"]["looks"][5]["id"] = "look-7"
    assert errors_of(tree) == [
        "library/v1/lists.yaml: looks[5].id: String should match pattern '^look-[1-6]$'"
    ]


def test_a_duplicate_look_fails(tree: Tree) -> None:
    tree.library["lists"]["looks"][5] = dict(tree.library["lists"]["looks"][0])
    assert errors_of(tree) == ["library/v1/lists.yaml: (top): look 'look-1' is listed twice"]


def test_a_look_name_falls_under_the_year_and_month_rule(tree: Tree) -> None:
    tree.library["lists"]["looks"][2]["name"] = "Mars 2026"
    assert errors_of(tree) == [
        f"library/v1/lists.yaml: looks[2].name: {YEAR}",
        "library/v1/lists.yaml: looks[2].name: game text can't name a month ('Mars'); "
        "use the month placeholder",
    ]


def test_a_missing_avatar_key_fails(tree: Tree) -> None:
    gone = next(
        k
        for k, t in tree.library["texts"].items()
        if (t["kind"], t["key"]) == ("avatar", "scene_alt")
    )
    del tree.library["texts"][gone]
    assert errors_of(tree) == [
        "library/v1/texts: kind 'avatar' has no text with the key 'scene_alt'"
    ]


def test_the_avatar_heading_can_use_no_placeholder(tree: Tree) -> None:
    key = next(
        k
        for k, t in tree.library["texts"].items()
        if (t["kind"], t["key"]) == ("avatar", "heading")
    )
    tree.library["texts"][key] = text(key, "heading", "Hei, {nickname}", "avatar")
    assert errors_of(tree) == [
        f"library/v1/texts/{key}.yaml: placeholders: kind 'avatar' can't use {{nickname}} in "
        "'heading' (allowed: none)"
    ]


def _text_id(library: dict[str, Any], kind: str, key: str) -> str:
    return next(k for k, t in library["texts"].items() if (t["kind"], t["key"]) == (kind, key))


@pytest.mark.parametrize(
    ("kind", "key"),
    [
        ("year_end", "heading"),
        ("year_end", "wellbeing"),
        ("teaser", "name.moped_licence"),
        ("teaser", "sentence.full_time_job"),
        # Story 5.5: T-390 in the play libraries.
        ("teaser", "boomerang"),
        ("teaser", "ending"),
    ],
)
@pytest.mark.parametrize("library", ["v1", "test-v1"])
def test_a_missing_year_end_or_teaser_key_fails_in_either_library(
    tree: Tree, library: str, kind: str, key: str
) -> None:
    # Story 4.1: both libraries need every key; test-v1 is a copy of v1 here.
    tree.libraries["test-v1"] = deepcopy(tree.library) | {
        "manifest": {"config": "test-v1", "frozen": False}
    }
    texts = tree.libraries[library]["texts"]
    del texts[_text_id(tree.libraries[library], kind, key)]
    assert errors_of(tree) == [
        f"library/{library}/texts: kind {kind!r} has no text with the key {key!r}"
    ]


def test_a_teaser_text_can_use_no_placeholder(tree: Tree) -> None:
    # Its age and price are view fields beside the text, never placeholders (AD-13).
    key = _text_id(tree.library, "teaser", "sentence.car_licence")
    tree.library["texts"][key] = text(key, "sentence.car_licence", "Den koster {amount}.", "teaser")
    assert errors_of(tree) == [
        f"library/v1/texts/{key}.yaml: placeholders: kind 'teaser' can't use {{amount}} in "
        "'sentence.car_licence' (allowed: none)"
    ]


def test_the_year_end_heading_may_use_only_the_year(tree: Tree) -> None:
    key = _text_id(tree.library, "year_end", "heading")
    tree.library["texts"][key] = text(key, "heading", "{nickname} {year}", "year_end")
    assert errors_of(tree) == [
        f"library/v1/texts/{key}.yaml: placeholders: kind 'year_end' can't use {{nickname}} in "
        "'heading' (allowed: year)"
    ]


@pytest.mark.parametrize("name", sorted(SYSTEM_CAUSES))
def test_the_check_needs_an_explain_text_for_every_system_cause(tree: Tree, name: str) -> None:
    # Story 9.1: «Hvorfor?» explains a system cause from its rule text (F10).
    del tree.library["texts"][_text_id(tree.library, "explain", f"system.{name}")]
    assert errors_of(tree) == [
        f"library/v1/texts: kind 'explain' has no text with the key 'system.{name}'"
    ]


def test_an_explain_text_states_no_amount(tree: Tree) -> None:
    # Story 9.1: amounts and shares sit beside the text, never in it (AD-13).
    key = _text_id(tree.library, "explain", "rest")
    tree.library["texts"][key] = text(key, "rest", "Resten, {amount}", "explain")
    assert errors_of(tree) == [
        f"library/v1/texts/{key}.yaml: placeholders: kind 'explain' can't use {{amount}} in "
        "'rest' (allowed: none)"
    ]


def test_only_the_savings_interest_rule_may_name_the_rate(tree: Tree) -> None:
    # A transfer moves no interest, so it has no rate to show (Story 9.1).
    key = _text_id(tree.library, "explain", "system.transfer")
    tree.library["texts"][key] = text(key, "system.transfer", "Flyttet, {rate}.", "explain")
    assert errors_of(tree) == [
        f"library/v1/texts/{key}.yaml: placeholders: kind 'explain' can't use {{rate}} in "
        "'system.transfer' (allowed: none)"
    ]


def test_an_explain_choice_text_may_use_the_month_and_the_option(tree: Tree) -> None:
    key = _text_id(tree.library, "explain", "choice")
    tree.library["texts"][key] = text(key, "choice", "{month}: {option} til {rate}", "explain")
    assert errors_of(tree) == [
        f"library/v1/texts/{key}.yaml: placeholders: kind 'explain' can't use {{rate}} in "
        "'choice' (allowed: month, option)"
    ]


def test_a_library_without_texts_fails(tree: Tree) -> None:
    root = tree.write()
    for path in (root / "library" / "v1" / "texts").iterdir():
        path.unlink()
    (root / "library" / "v1" / "texts").rmdir()
    assert collect_content(root, EFFECTS).errors == ["library/v1/texts: missing"]


# --- missing id ---------------------------------------------------------------------------


def test_lookup_of_a_missing_id_is_content_id_missing(tree: Tree) -> None:
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    with pytest.raises(ContentIdMissing) as raised:
        library.event("E-999")
    assert (raised.value.kind, raised.value.id, raised.value.version) == ("event", "E-999", "v1")
    assert not isinstance(raised.value, KeyError)


@pytest.fixture
def content(tmp_path: Path) -> ContentSet:
    """Overrides conftest's empty content for the API test below."""
    return load_content(Tree(tmp_path / "api-content").write(), EFFECTS)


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


# --- the gift event (FR-11, Story 2.3) -------------------------------------------------------


def test_a_library_without_a_gift_event_fails(tree: Tree) -> None:
    del tree.library["events"]["E-000"]
    assert errors_of(tree) == [
        "library/v1/events: the library has no gift event (type: gift); it needs exactly one"
    ]


def test_a_library_with_two_gift_events_fails(tree: Tree) -> None:
    tree.library["events"]["E-004"] = tree.library["events"]["E-000"] | {"id": "E-004"}
    assert errors_of(tree) == [
        "library/v1/events: the library has 2 gift events (E-000, E-004); it needs exactly one"
    ]


def test_a_gift_share_out_of_range_fails(tree: Tree) -> None:
    tree.library["events"]["E-000"]["options"][1]["spend_pct"] = 60
    assert errors_of(tree) == [
        "library/v1/events/E-000.yaml: options[1]: a save option's save_pct + spend_pct must "
        "be 1-100"
    ]


def test_a_gift_option_cant_be_both_kinds(tree: Tree) -> None:
    tree.library["events"]["E-000"]["options"][2]["save_pct"] = 10
    assert errors_of(tree) == [
        "library/v1/events/E-000.yaml: options[2]: an option is a save option (shares) or a "
        "purchase (price), not both"
    ]


def test_a_gift_price_must_equal_a_cited_figure(tree: Tree) -> None:
    tree.library["events"]["E-000"]["options"][2]["price"] = 9000
    assert errors_of(tree) == [
        "library/v1/events/E-000.yaml: options[2].price: 9000 isn't the value of a cited param "
        "(price_phone_new, price_phone_newest, price_clothes_wardrobe, price_language_trip, "
        "price_gaming_pc)"
    ]


def test_a_citation_doesnt_exempt_a_gift_price(tree: Tree) -> None:
    gift = tree.library["events"]["E-000"]
    gift["source"].append({"citation": "A shop window", "seen": date(2026, 12, 3)})
    gift["options"][2]["price"] = 9000
    assert errors_of(tree) == [
        "library/v1/events/E-000.yaml: options[2].price: 9000 isn't the value of a cited param "
        "(price_phone_new, price_phone_newest, price_clothes_wardrobe, price_language_trip, "
        "price_gaming_pc)"
    ]


def test_every_gift_amount_must_show_two_to_four_options(tree: Tree) -> None:
    # Without the gaming PC, a gift of 20 000-30 000 shows three options: still fine.
    options = tree.library["events"]["E-000"]["options"]
    del options[6]
    assert errors_of(tree) == []
    # Without the trip and the half-and-half, 20 000-30 000 shows only «save all».
    del options[5]
    del options[1]
    assert errors_of(tree) == [
        f"library/v1/events/E-000.yaml: options: a gift of {amount} shows 1 options (needs 2-4)"
        for amount in range(20000, 30001, 1000)
    ]


def test_a_shown_purchase_must_be_affordable(tree: Tree) -> None:
    tree.library["events"]["E-000"]["options"][3]["shown_from"] = 15000
    errors = errors_of(tree)
    assert errors == [
        "library/v1/events/E-000.yaml: options: a gift of 15000 shows 5 options (needs 2-4)",
        "library/v1/events/E-000.yaml: options[3].price: 15990 is more than a gift of 15000 it "
        "is shown for",
    ]


def _gift(tree: Tree) -> dict[str, Any]:
    gift: dict[str, Any] = tree.library["events"]["E-000"]
    return gift


GIFT = "library/v1/events/E-000.yaml"


def test_a_gift_mechanism_must_be_in_the_lists(tree: Tree) -> None:
    _gift(tree)["mechanisms"] = ["no_such_mechanism"]
    assert errors_of(tree) == [
        f"{GIFT}: mechanisms: 'no_such_mechanism' isn't a mechanism in lists.yaml"
    ]


CRISIS = "library/v1/events/E-130.yaml"


def test_a_crisis_event_is_checked_for_names_sources_and_text_rules(tree: Tree) -> None:
    """Story 7.7 (review of PR #453): a crisis event's mechanisms, LK20 codes, sources and
    placeholders are checked as an event's."""
    tree.library["events"]["E-130"] = crisis_event(
        "E-130",
        "below_zero",
        mechanisms=["no_such_mechanism"],
        lk20=["XYZ01-01"],
        source=[{"param": "no_such_figure"}],
        text="Du har {ukjent}.",
    )
    errors = errors_of(tree)
    assert f"{CRISIS}: mechanisms: 'no_such_mechanism' isn't a mechanism in lists.yaml" in errors
    assert f"{CRISIS}: lk20: 'XYZ01-01' isn't an LK20 code in lists.yaml" in errors
    assert any(e.startswith(f"{CRISIS}: source[0].param: 'no_such_figure'") for e in errors)
    assert any(e.startswith(f"{CRISIS}: text:") and "ukjent" in e for e in errors)


def test_a_valid_crisis_event_passes_the_check(tree: Tree) -> None:
    tree.library["events"]["E-130"] = crisis_event("E-130", "below_zero")
    assert errors_of(tree) == []


def test_a_listed_mechanism_needs_the_endings_tips(tree: Tree) -> None:
    """Story 4.5: the ending's tips are written for the ten mechanisms (FR-42), so a
    mechanism outside them fails `lists.yaml`."""
    tree.library["lists"]["mechanisms"].append("lottery")
    assert errors_of(tree) == [
        "library/v1/lists.yaml: mechanisms[2]: 'lottery' isn't one of the ten mechanisms the "
        "ending's tips are written for"
    ]


def test_activity_kinds_load_with_their_names_and_are_unique(tree: Tree) -> None:
    """Story 6.1 lists the activity kinds and Story 4.5 names a group of them by its kind's
    name (FR-42)."""
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    kinds = [(k.id, k.name) for k in library.lists.activity_kinds]
    assert ("concerts", "Konserter og arrangementer") in kinds
    assert [kind for kind, _ in kinds] == [k["id"] for k in ACTIVITY_KINDS]
    tree.library["lists"]["activity_kinds"] *= 2
    assert any("activity kind" in error for error in errors_of(tree))


def test_a_year_in_a_gift_result_fails(tree: Tree) -> None:
    _gift(tree)["options"][0]["result"] = "Du sparte alt i 2027."
    errors = errors_of(tree)
    assert len(errors) == 1
    assert errors[0].startswith(f"{GIFT}: options[0].result: game text can't write a year")


def test_a_purchase_needs_its_whole_range(tree: Tree) -> None:
    del _gift(tree)["options"][2]["shown_to"]
    assert errors_of(tree) == [
        f"{GIFT}: options[2]: a purchase needs price, shown_from and shown_to"
    ]


def test_a_purchase_range_must_run_upward(tree: Tree) -> None:
    _gift(tree)["options"][2] |= {"shown_from": 15000, "shown_to": 10000}
    assert errors_of(tree) == [f"{GIFT}: options[2]: a purchase needs shown_from <= shown_to"]


def test_gift_purchases_need_a_source(tree: Tree) -> None:
    _gift(tree)["source"] = []
    assert errors_of(tree) == [
        f"{GIFT}: (top): a gift event with purchases needs a source for their prices"
    ]


def test_the_gift_title_can_use_no_placeholder(tree: Tree) -> None:
    _gift(tree)["title"] = "Hva gjør du, {nickname}?"
    assert errors_of(tree) == [
        f"{GIFT}: title: the gift event can't use {{nickname}} here (allowed: none)"
    ]


def test_a_gift_option_result_can_use_no_placeholder(tree: Tree) -> None:
    _gift(tree)["options"][1]["result"] = "Du sparte {amount}."
    assert errors_of(tree) == [
        f"{GIFT}: options[1].result: the gift event can't use {{amount}} here (allowed: none)"
    ]


@pytest.mark.parametrize(
    ("field", "written"),
    [
        ("result", "Du lånte bort penger, {nickname}."),
        ("marker", "{nickname}"),
    ],
)
def test_a_regular_option_result_and_marker_can_use_no_placeholder(
    tree: Tree, field: str, written: str
) -> None:
    tree.library["events"]["E-002"]["options"][0][field] = written
    assert errors_of(tree) == [
        f"library/v1/events/E-002.yaml: options[0].{field}: the result screen shows this "
        "text as written, so it can't use {nickname}"
    ]


def test_a_flag_text_can_use_no_placeholder(tree: Tree) -> None:
    tree.library["events"]["E-002"]["options"][0]["effects"][1]["text"] = (
        "Emma skylder deg penger fra {month}."
    )
    assert errors_of(tree) == [
        "library/v1/events/E-002.yaml: options[0].effects[1].text: the result screen shows "
        "this text as written, so it can't use {month}"
    ]


def test_a_regular_title_text_and_option_text_can_use_the_nickname(tree: Tree) -> None:
    item = tree.library["events"]["E-002"]
    item["title"] = "Hei, {nickname}"
    item["text"] = "{nickname}, Emma spør om noe."
    item["options"][1]["text"] = "Si nei, {nickname}"
    assert errors_of(tree) == []


def test_a_gift_marker_is_at_most_sixteen_characters(tree: Tree) -> None:
    _gift(tree)["options"][0]["marker"] = "A" * 17
    errors = errors_of(tree)
    assert len(errors) == 1
    assert errors[0].startswith(f"{GIFT}: options[0].marker: String should have at most 16")


def test_the_gift_event_never_counts_toward_the_size_gates(tree: Tree) -> None:
    from app.shared.content.check_runner import size_gates

    content = load_content(tree.write(), EFFECTS)
    gates = size_gates(content.libraries["v1"], content.configs["v1"].figures)
    assert gates[0].gate == "regular events"
    assert gates[0].actual == 3


# --- room states (Story 8.1; PRD addendum «Room state schema») ------------------------------


def _phone_layer(tree: Tree) -> None:
    """Add a `phone` layer as v1 has it: whole, cracked, used (used wins)."""
    flags = tree.library["lists"]["flags"]
    flags += [{"name": "phone_cracked", "derived": False}, {"name": "phone_used", "derived": False}]
    tree.library["lists"]["room_layers"].append("phone")
    tree.library["room"] |= {
        "R-003": room_state("R-003", "phone", "whole", blocks=["phone_cracked", "phone_used"]),
        "R-004": room_state(
            "R-004", "phone", "cracked", requires=["phone_cracked"], blocks=["phone_used"]
        ),
        "R-005": room_state("R-005", "phone", "used", requires=["phone_used"]),
    }


def test_the_room_loads_in_id_order_with_its_layers(tree: Tree) -> None:
    _phone_layer(tree)
    items = tree.library["room"]
    tree.library["room"] = {k: items[k] for k in ("R-005", "R-001", "R-004", "R-003", "R-002")}
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    assert library.lists.room_layers == ["moped", "phone"]
    assert list(library.room) == ["R-001", "R-002", "R-003", "R-004", "R-005"]
    assert [s.state for s in library.room_states("phone")] == ["whole", "cracked", "used"]


def test_a_library_with_no_room_layers_needs_no_room_folder(tree: Tree) -> None:
    tree.library["lists"]["room_layers"] = []
    tree.library["room"] = {}
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    assert (library.lists.room_layers, library.room) == ([], {})


def test_a_layer_with_no_states_fails_and_names_the_layer(tree: Tree) -> None:
    tree.library["room"] = {}
    assert errors_of(tree) == [
        "library/v1/room: room layer 'moped': with no flags set, none of its states match; "
        "exactly one must"
    ]


def test_two_states_matching_one_combination_fail_and_name_the_layer(tree: Tree) -> None:
    _phone_layer(tree)
    # «used» no longer wins: with both flags set, cracked and used both match.
    tree.library["room"]["R-004"]["blocks"] = []
    errors = errors_of(tree)
    assert errors == [
        "library/v1/room: room layer 'phone': with phone_cracked, phone_used set, "
        "2 (R-004, R-005) of its states match; exactly one must"
    ]
    with pytest.raises(ContentLoadError, match="room layer 'phone'"):
        load_content(tree.root, EFFECTS)


def test_a_combination_no_state_matches_fails(tree: Tree) -> None:
    _phone_layer(tree)
    del tree.library["room"]["R-005"]
    assert errors_of(tree) == [
        "library/v1/room: room layer 'phone': with phone_used set, none of its states match; "
        "exactly one must",
        "library/v1/room: room layer 'phone': with phone_cracked, phone_used set, none of its "
        "states match; exactly one must",
    ]


def test_a_state_used_twice_in_a_layer_fails(tree: Tree) -> None:
    tree.library["room"]["R-002"]["state"] = "none"
    assert errors_of(tree)[0] == (
        "library/v1/room: room layer 'moped': the state 'none' is used by R-001, R-002"
    )


def test_a_room_state_must_name_a_listed_layer_and_listed_flags(tree: Tree) -> None:
    tree.library["room"]["R-003"] = room_state("R-003", "bike", "none", requires=["owns_bike"])
    assert errors_of(tree) == [
        "library/v1/room/R-003.yaml: layer: 'bike' isn't a room layer in lists.yaml",
        "library/v1/room/R-003.yaml: requires: 'owns_bike' isn't a flag in lists.yaml",
    ]


def test_a_room_state_may_only_block_listed_flags(tree: Tree) -> None:
    tree.library["room"]["R-001"]["blocks"] = ["owns_moped", "owns_bike"]
    errors = errors_of(tree)
    assert "library/v1/room/R-001.yaml: blocks: 'owns_bike' isn't a flag in lists.yaml" in errors


def test_a_room_state_needs_both_texts_and_a_picture(tree: Tree) -> None:
    del tree.library["room"]["R-002"]["changed"]
    del tree.library["room"]["R-002"]["picture"]
    assert errors_of(tree) == [
        "library/v1/room/R-002.yaml: picture: Field required",
        "library/v1/room/R-002.yaml: changed: Field required",
    ]


def test_a_room_text_is_shown_as_written(tree: Tree) -> None:
    tree.library["room"]["R-002"]["text"] = "Mopeden til {nickname} står ute siden 2027."
    assert errors_of(tree) == [
        "library/v1/room/R-002.yaml: text: the room's texts are shown as written, "
        "so it can't use {nickname}",
        "library/v1/room/R-002.yaml: text: game text can't write a year (a number 1900-2099 "
        "counts as one); the engine writes years and amounts",
    ]


def test_a_room_changed_text_is_shown_as_written_too(tree: Tree) -> None:
    tree.library["room"]["R-002"]["changed"] = "Mopeden til {nickname} står nå ute."
    assert errors_of(tree) == [
        "library/v1/room/R-002.yaml: changed: the room's texts are shown as written, "
        "so it can't use {nickname}",
    ]


def test_a_room_state_id_must_match_its_file(tree: Tree) -> None:
    tree.library["room"]["R-002"]["id"] = "R-009"
    errors = errors_of(tree)
    assert "library/v1/room/R-002.yaml: id: 'R-009' doesn't match the file name 'R-002'" in errors


def test_at_most_six_room_layers(tree: Tree) -> None:
    tree.library["lists"]["room_layers"] = [f"layer_{n}" for n in range(7)]
    errors = errors_of(tree)
    assert errors[0] == (
        "library/v1/lists.yaml: room_layers: List should have at most 6 items after "
        "validation, not 7"
    )


def test_a_room_layer_listed_twice_fails(tree: Tree) -> None:
    tree.library["lists"]["room_layers"] = ["moped", "moped"]
    assert errors_of(tree) == ["library/v1/lists.yaml: (top): room layer 'moped' is listed twice"]


def test_a_room_state_change_changes_the_fingerprint_and_a_text_change_doesnt(
    tree: Tree,
) -> None:
    before = load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint
    tree.library["room"]["R-002"]["text"] = "Mopeden står ute."
    tree.library["room"]["R-002"]["changed"] = "Nå står mopeden ute."
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint == before
    tree.library["room"]["R-002"]["picture"] = "card"
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint != before


def test_a_typod_picture_is_one_error_naming_the_keys_the_scene_draws(tree: Tree) -> None:
    """#288: a picture the scene has no drawing for is refused, so the scene can't draw
    nothing while the alt names the belonging."""
    tree.library["room"]["R-002"]["picture"] = "moped_red"
    assert errors_of(tree) == [
        "library/v1/room/R-002.yaml: picture: Input should be 'none', 'moped', 'card', "
        "'phone', 'phone_cracked' or 'phone_used'"
    ]


def test_a_typod_flag_in_a_room_state_is_one_error_not_a_gap_in_every_combination(
    tree: Tree,
) -> None:
    """#289: a state that fails its own check doesn't feed the coverage rule, so the typo
    isn't also «none of its states match» for each combination it adds."""
    tree.library["room"]["R-002"]["requires"] = ["owns_mopde"]
    assert errors_of(tree) == [
        "library/v1/room/R-002.yaml: requires: 'owns_mopde' isn't a flag in lists.yaml"
    ]


def test_a_file_in_place_of_the_room_folder_fails(tree: Tree) -> None:
    """#289: `room/` may be left out, but a file named `room` isn't skipped silently, and
    it isn't also every layer with no states."""
    tree.library["room"] = {}
    (tree.write() / "library" / "v1" / "room").write_text("R-001: none\n", encoding="utf-8")
    errors = collect_content(tree.root, EFFECTS).errors
    assert errors == ["library/v1/room: is a file; it must be a folder of <id>.yaml files"]


@pytest.mark.parametrize("folder", ["events", "messages", "activities", "expenses", "options"])
def test_a_file_in_place_of_an_item_folder_is_named_as_a_file(tree: Tree, folder: str) -> None:
    """#289: a required folder (`events/`) or an optional one that is a file says so, not
    «missing», isn't skipped, and isn't also every item the folder's library rule wants."""
    tree.library["expenses"] = expenses()
    tree.library["options"] = open_options("experience")
    path = tree.write() / "library" / "v1" / folder
    shutil.rmtree(path)
    path.write_text("", encoding="utf-8")
    assert collect_content(tree.root, EFFECTS).errors == [
        f"library/v1/{folder}: is a file; it must be a folder of <id>.yaml files"
    ]


@pytest.mark.parametrize(
    ("kind", "id", "field", "message"),
    [
        ("room", "R-002", "text", "the room's texts are shown as written"),
        ("expenses", "U-001", "text", "an expense's name is shown as written"),
        ("activities", "A-001", "name", "an activity's texts are shown as written"),
        ("options", "experience", "description", "an open option's texts are shown as written"),
    ],
)
def test_an_unlisted_placeholder_in_a_text_shown_as_written_is_one_error(
    tree: Tree, kind: str, id: str, field: str, message: str
) -> None:
    """#289: the kind's own rule names every placeholder; «isn't in lists.yaml» would only
    say the same thing twice."""
    tree.library["expenses"] = expenses()
    tree.library["options"] = open_options("experience")
    tree.library[kind][id][field] = "Noe med {ukjent} i."
    assert errors_of(tree) == [
        f"library/v1/{kind}/{id}.yaml: {field}: {message}, so it can't use {{ukjent}}"
    ]


# --- messages (Story 5.1; PRD addendum «Message schema») ------------------------------------


def test_messages_load_in_id_order(tree: Tree) -> None:
    messages = tree.library["messages"]
    first = messages["M-001"]
    tree.library["messages"] = {"M-010": first | {"id": "M-010"}, **messages}
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    assert list(library.messages) == [
        *(f"M-00{n}" for n in range(1, 7)),
        "M-010",
        *(f"M-17{n}" for n in range(4)),
    ]
    assert library.message("M-010").sender == "emma"
    with pytest.raises(ContentIdMissing):
        library.message("M-404")


def test_a_message_change_changes_the_fingerprint_and_a_text_change_doesnt(
    tree: Tree,
) -> None:
    before = load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint
    tree.library["messages"]["M-001"]["text"] = "Hei {nickname}! Ses?"
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint == before
    tree.library["messages"]["M-001"]["version"] = 2
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint != before


def test_a_library_with_no_messages_lacks_the_bank_messages(tree: Tree) -> None:
    """Story 5.2: every library needs one message per goal 1 threshold and the
    savings-interest message, so even a library with no `messages/` fails. Story 9.5 adds
    one per savings target threshold."""
    tree.library["messages"] = {}
    assert errors_of(tree) == [
        f"library/v1/messages: {arrival} {t}: needs exactly one message, found 0 (none)"
        for arrival in ("goal_threshold", "savings_target")
        for t in (25, 50, 75, 100)
    ] + ["library/v1/messages: savings_interest: needs exactly one message, found 0 (none)"]


def test_two_messages_for_one_threshold_and_none_for_another_fail(tree: Tree) -> None:
    messages = tree.library["messages"]
    messages["M-003"]["arrival"] = {"type": "goal_threshold", "threshold": 25}
    messages["M-007"] = messages["M-006"] | {"id": "M-007"}
    assert errors_of(tree) == [
        "library/v1/messages: goal_threshold 25: needs exactly one message, found 2 (M-002, M-003)",
        "library/v1/messages: goal_threshold 50: needs exactly one message, found 0 (none)",
        "library/v1/messages: savings_interest: needs exactly one message, found 2 (M-006, M-007)",
    ]


def test_a_drawn_message_cant_use_amount(tree: Tree) -> None:
    """Only the bank's two arrivals store `{amount}`; the check names the file."""
    tree.library["messages"]["M-001"]["text"] = "Hei {nickname}, du har {amount}."
    assert errors_of(tree) == [
        "library/v1/messages/M-001.yaml: text: a drawn message can't use {amount} "
        "(allowed: month, nickname)"
    ]


def test_a_bank_message_may_use_amount_but_not_another_placeholder(tree: Tree) -> None:
    tree.library["messages"]["M-002"]["text"] = "{amount} til {nickname} i {month}, {rate}."
    assert errors_of(tree) == [
        "library/v1/messages/M-002.yaml: text: a goal_threshold message can't use {rate} "
        "(allowed: amount, month, nickname)"
    ]


def test_a_drawn_messages_flags_are_listed_and_its_arrival_is_typed(tree: Tree) -> None:
    messages = tree.library["messages"]
    messages["M-001"]["arrival"] = {
        "type": "drawn",
        "age": {"from": "15y0m", "to": "19y11m"},
        "requires_flags": ["nope"],
        "once": True,
    }
    messages["M-002"]["arrival"] = {"type": "goal_threshold", "threshold": 30}
    errors = errors_of(tree)
    assert errors[0] == (
        "library/v1/messages/M-001.yaml: arrival.requires_flags: 'nope' isn't a flag in lists.yaml"
    )
    assert errors[1].startswith("library/v1/messages/M-002.yaml: arrival.goal_threshold.threshold")
    assert len(errors) == 2


def test_a_message_names_a_listed_sender_and_a_known_kind(tree: Tree) -> None:
    first = tree.library["messages"]["M-001"]
    tree.library["messages"] |= {
        "M-012": first | {"id": "M-012", "sender": "nobody"},
        "M-013": first | {"id": "M-013", "kind": "gossip"},
        "M-014": first | {"id": "M-015"},
    }
    errors = errors_of(tree)
    assert errors[0] == (
        "library/v1/messages/M-012.yaml: sender: 'nobody' isn't a sender in lists.yaml"
    )
    assert errors[1].startswith("library/v1/messages/M-013.yaml: kind: ")
    assert errors[2] == (
        "library/v1/messages/M-014.yaml: id: 'M-015' doesn't match the file name 'M-014'"
    )
    assert len(errors) == 3


def test_a_message_falls_under_the_game_text_rules(tree: Tree) -> None:
    tree.library["messages"]["M-001"]["text"] = "Hei {nickname}, {unknown} i mars?"
    assert errors_of(tree) == [
        "library/v1/messages/M-001.yaml: text: the placeholder {unknown} isn't in lists.yaml",
        "library/v1/messages/M-001.yaml: text: game text can't name a month ('mars'); "
        "use the month placeholder",
    ]


def _offer(id: str, option: str, *blocks: str) -> dict[str, Any]:
    """An offer message (Story 5.3) for `option`, with the flags that block it. Its open
    option's item (Story 5.4) is the test's to add."""
    arrival = {"type": "offer", "option": option, "blocks_flags": list(blocks)}
    return message(id, "Tilbud til {nickname} i {month}.", arrival) | {"kind": "offer"}


def test_an_offer_message_for_a_row_with_offer_months_loads(tree: Tree) -> None:
    tree.library["messages"]["M-007"] = _offer("M-007", "credit_card", "lent_money")
    tree.library["options"] = open_options("credit_card")
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    assert library.message("M-007").kind == "offer"


def test_the_consumer_loans_offer_loads_without_an_open_option(tree: Tree) -> None:
    """#431: the consumer loan's offer is a plain message (`PLAIN_OFFER_OPTIONS`); the loan
    is taken in Penger, so the library has no item for it."""
    tree.library["messages"]["M-007"] = _offer("M-007", "consumer_loan", "lent_money")
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    assert library.message("M-007").kind == "offer"
    assert "consumer_loan" not in library.options


def test_an_offer_message_for_a_row_with_no_offer_months_fails(tree: Tree) -> None:
    """Savings/BSU has no offer month in the FR-18 table: the check names the file. It
    isn't an open option either (FR-48), so it has no item (Story 5.4)."""
    tree.library["messages"]["M-007"] = _offer("M-007", "savings_bsu")
    errors = errors_of(tree)
    assert (
        "library/v1/messages/M-007.yaml: arrival.option: 'savings_bsu' has no offer months "
        "in the config's unlock_table"
    ) in errors
    assert (
        "library/v1/messages/M-007.yaml: arrival.option: 'savings_bsu' has no open option "
        "in options/"
    ) in errors
    assert len(errors) == 2


def test_two_offer_messages_for_one_option_fail(tree: Tree) -> None:
    tree.library["messages"]["M-007"] = _offer("M-007", "summer_job")
    tree.library["messages"]["M-008"] = _offer("M-008", "summer_job")
    tree.library["options"] = open_options("summer_job")
    assert errors_of(tree) == [
        "library/v1/messages: offer summer_job: needs at most one message, found 2 (M-007, M-008)"
    ]


def test_an_offers_blocking_flags_are_listed_and_it_stores_no_amount(tree: Tree) -> None:
    offer = _offer("M-007", "credit_card", "nope")
    tree.library["messages"]["M-007"] = offer | {"text": "Kortet gir deg {amount}."}
    tree.library["options"] = open_options("credit_card")
    assert errors_of(tree) == [
        "library/v1/messages/M-007.yaml: arrival.blocks_flags: 'nope' isn't a flag in lists.yaml",
        "library/v1/messages/M-007.yaml: text: an offer message can't use {amount} "
        "(allowed: month, nickname)",
    ]


def test_an_offers_kind_and_arrival_go_together(tree: Tree) -> None:
    tree.library["messages"]["M-007"] = _offer("M-007", "credit_card") | {"kind": "info"}
    errors = errors_of(tree)
    assert len(errors) == 1
    assert errors[0].startswith("library/v1/messages/M-007.yaml: ")
    assert "kind offer and arrival offer go together" in errors[0]


def _drawn_offer(id: str, chance: str = "gift_moped_chance", **extra: Any) -> dict[str, Any]:
    """A drawn offer (Story 8.4), the gift moped's, blocked while a moped is owned."""
    arrival = {
        "type": "drawn_offer",
        "offer": "gift_moped",
        "chance": chance,
        "blocks_flags": ["owns_moped"],
    } | extra
    return message(id, "Hei {nickname}, du kan få en moped.", arrival) | {"kind": "offer"}


def test_a_drawn_offer_with_a_rate_chance_and_listed_flags_loads(tree: Tree) -> None:
    tree.library["options"] = open_options("moped")
    tree.library["messages"]["M-007"] = _drawn_offer("M-007")
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    message = library.message("M-007")
    assert (message.kind, message.arrival.type) == ("offer", "drawn_offer")


@pytest.mark.parametrize(
    ("chance", "error"),
    [
        ("nope", "'nope' isn't a figure in the config"),
        ("price_moped_used", "'price_moped_used' isn't a rate figure"),
    ],
)
def test_a_drawn_offers_chance_names_a_rate_figure(tree: Tree, chance: str, error: str) -> None:
    tree.library["options"] = open_options("moped")
    tree.library["messages"]["M-007"] = _drawn_offer("M-007", chance)
    assert errors_of(tree) == [f"library/v1/messages/M-007.yaml: arrival.chance: {error}"]


def test_a_drawn_offers_chance_is_from_0_to_1(tree: Tree) -> None:
    """`summer_job_hours` is a rate figure, but 120 (hours) is no chance: refused."""
    tree.library["options"] = open_options("moped")
    tree.library["messages"]["M-007"] = _drawn_offer("M-007", "summer_job_hours")
    errors = errors_of(tree)
    assert errors == [
        "library/v1/messages/M-007.yaml: arrival.chance: 'summer_job_hours' must be from 0 to 1"
    ]


def test_a_drawn_offers_flags_are_listed(tree: Tree) -> None:
    tree.library["options"] = open_options("moped")
    tree.library["messages"]["M-007"] = _drawn_offer("M-007", requires_flags=["nope"])
    assert errors_of(tree) == [
        "library/v1/messages/M-007.yaml: arrival.requires_flags: 'nope' isn't a flag in lists.yaml"
    ]


def test_two_drawn_offers_of_one_kind_fail(tree: Tree) -> None:
    tree.library["options"] = open_options("moped")
    tree.library["messages"]["M-007"] = _drawn_offer("M-007")
    tree.library["messages"]["M-008"] = _drawn_offer("M-008")
    assert errors_of(tree) == [
        "library/v1/messages: drawn_offer gift_moped: needs at most one message, found 2 "
        "(M-007, M-008)"
    ]


def test_a_drawn_offer_is_kind_offer(tree: Tree) -> None:
    tree.library["options"] = open_options("moped")
    tree.library["messages"]["M-007"] = _drawn_offer("M-007") | {"kind": "info"}
    errors = errors_of(tree)
    assert len(errors) == 1
    assert "kind offer and arrival drawn_offer do" in errors[0]


def _extra_shifts(id: str, **flags: list[str]) -> dict[str, Any]:
    """The employer's drawn extra shifts (Story 6.6) with FR-55's flags (#416)."""
    arrival = {"type": "employer", "answer": "extra_shifts"} | flags
    return message(id, "Hei {nickname}, vil du ta ekstravakter?", arrival) | {"kind": "offer"}


def test_the_extra_shifts_flags_load_when_listed(tree: Tree) -> None:
    tree.library["messages"]["M-007"] = _extra_shifts(
        "M-007", requires_flags=["other_flag"], blocks_flags=["owns_moped"]
    )
    assert errors_of(tree) == []


def test_the_extra_shifts_flags_are_listed(tree: Tree) -> None:
    """#416: the content check reads the extra shifts' flags like a drawn offer's."""
    tree.library["messages"]["M-007"] = _extra_shifts("M-007", blocks_flags=["nope"])
    assert errors_of(tree) == [
        "library/v1/messages/M-007.yaml: arrival.blocks_flags: 'nope' isn't a flag in lists.yaml"
    ]


def test_two_extra_shift_messages_fail(tree: Tree) -> None:
    """#416: `work` reads the flags of the lowest id only, so a second one is refused."""
    tree.library["messages"]["M-007"] = _extra_shifts("M-007")
    tree.library["messages"]["M-008"] = _extra_shifts("M-008", blocks_flags=["owns_moped"])
    assert errors_of(tree) == [
        "library/v1/messages: employer extra_shifts: needs at most one message, found 2 "
        "(M-007, M-008)"
    ]


def _family_gift(id: str) -> dict[str, Any]:
    """A family's gift (Story 8.5), the car licence's."""
    arrival = {"type": "family_gift", "gift": "car_licence"}
    return message(id, "Hei {nickname}, du får billappen.", arrival) | {"kind": "offer"}


def test_a_family_gift_loads_as_an_offer(tree: Tree) -> None:
    tree.library["messages"]["M-007"] = _family_gift("M-007")
    assert errors_of(tree) == []


def test_a_family_gift_is_kind_offer(tree: Tree) -> None:
    tree.library["messages"]["M-007"] = _family_gift("M-007") | {"kind": "info"}
    errors = errors_of(tree)
    assert len(errors) == 1
    assert "kind offer and arrival employer or family_gift" in errors[0]


def test_two_family_gifts_of_one_kind_fail(tree: Tree) -> None:
    """Story 8.5: at most one message per family-gift kind."""
    tree.library["messages"]["M-007"] = _family_gift("M-007")
    tree.library["messages"]["M-008"] = _family_gift("M-008")
    assert errors_of(tree) == [
        "library/v1/messages: family_gift car_licence: needs at most one message, found 2 "
        "(M-007, M-008)"
    ]


def test_a_car_licence_gift_the_config_can_give_needs_its_message(tree: Tree) -> None:
    """Story 8.5 (review): a `car_licence` row and a chance above 0 need the family's
    message, so a gift never comes without it (FR-55)."""
    tree.configs["v1"]["figures"]["car_licence_gift_chance"]["value"] = "0.50"
    assert errors_of(tree) == [
        "library/v1/messages: family_gift car_licence: the config gives it "
        "(car_licence_gift_chance 0.50) but no message has this arrival"
    ]
    tree.library["messages"]["M-007"] = _family_gift("M-007")
    assert errors_of(tree) == []


def test_a_car_licence_gift_needs_no_message_at_chance_0_or_with_no_row(tree: Tree) -> None:
    assert errors_of(tree) == []
    tree.configs["v1"]["figures"]["car_licence_gift_chance"]["value"] = "0.50"
    table = tree.configs["v1"]["figures"]["unlock_table"]
    table["value"] = [row for row in table["value"] if row["option"] != "car_licence"]
    assert errors_of(tree) == []


def test_a_gift_drawn_offer_needs_the_moped_item(tree: Tree) -> None:
    """Story 8.4 (review of #405): the gift card reads the item `moped`'s condition and
    texts, so a library with the gift's drawn offer and no `moped` item fails."""
    tree.library["messages"]["M-007"] = _drawn_offer("M-007")
    assert errors_of(tree) == [
        "library/v1/messages/M-007.yaml: arrival.offer: 'gift_moped' needs the open option "
        "'moped' in options/"
    ]


def test_an_events_sender_text_uses_only_the_nickname_and_the_month(tree: Tree) -> None:
    tree.library["events"]["E-002"]["sender"]["text"] = "Kan du låne meg {amount}, {nickname}?"
    assert errors_of(tree) == [
        "library/v1/events/E-002.yaml: sender.text: the phone's copy can't use {amount} "
        "(allowed: month, nickname)"
    ]


# --- unexpected expenses (Story 3.5; PRD addendum «Unexpected expense schema») ------------


def test_expenses_load_in_id_order_with_their_lookup(tree: Tree) -> None:
    tree.library["expenses"] = expenses()
    items = tree.library["expenses"]
    tree.library["expenses"] = {"U-009": items["U-005"] | {"id": "U-009"}, **items}
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    assert list(library.expenses) == ["U-001", "U-002", "U-003", "U-004", "U-005", "U-009"]
    assert library.expense("U-002").text == "Mopedservice"
    assert library.expense("U-001").is_general
    assert not library.expense("U-002").is_general
    with pytest.raises(ContentIdMissing, match="expense U-404"):
        library.expense("U-404")


def test_a_library_with_no_expenses_loads_with_none(tree: Tree) -> None:
    """test-v1 and the test fixtures have no `expenses/`: the engine then charges none."""
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    assert library.expenses == {}


def test_an_expense_change_changes_the_fingerprint_and_a_name_change_doesnt(tree: Tree) -> None:
    tree.library["expenses"] = expenses()
    before = load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint
    tree.library["expenses"]["U-001"]["text"] = "Skjermen knuste"
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint == before
    tree.library["expenses"]["U-001"]["amount"] = "price_cinema"
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint != before


def test_an_expense_names_a_listed_kind_and_flag_a_figure_and_a_system_cause(tree: Tree) -> None:
    tree.library["expenses"] = expenses()
    items = tree.library["expenses"]
    items["U-002"] |= {"kind": "car_repair", "requires_flags": ["owns_car"]}
    items["U-003"] |= {"amount": "price_nothing", "cause": "bad_luck"}
    items["U-004"] |= {"amount": "savings_interest_rate"}
    items["U-005"] |= {"text": "Ny drivreim til {nickname}"}
    assert errors_of(tree) == [
        "library/v1/expenses/U-002.yaml: kind: 'car_repair' isn't an expense kind in lists.yaml",
        "library/v1/expenses/U-002.yaml: requires_flags: 'owns_car' isn't a flag in lists.yaml",
        "library/v1/expenses/U-003.yaml: amount: 'price_nothing' isn't a figure in the config",
        "library/v1/expenses/U-003.yaml: cause: 'bad_luck' isn't an expense cause "
        "(unexpected_expense)",
        "library/v1/expenses/U-004.yaml: amount: 'savings_interest_rate' isn't a figure of "
        "whole kroner",
        "library/v1/expenses/U-005.yaml: text: an expense's name is shown as written, so it "
        "can't use {nickname}",
    ]


def test_an_expenses_schema_and_id_are_checked(tree: Tree) -> None:
    tree.library["expenses"] = expenses()
    items = tree.library["expenses"]
    items["U-002"]["id"] = "U-02"
    items["U-003"]["blocks_flags"] = ["owns_moped"]
    items["U-004"]["text"] = "Bremser til 800 kr"
    items["U-005"]["id"] = "U-006"
    errors = errors_of(tree)
    assert errors[0].startswith("library/v1/expenses/U-002.yaml: id: ")
    assert errors[1] == (
        "library/v1/expenses/U-003.yaml: (top): a flag can't be both required and blocking"
    )
    assert errors[2].startswith(
        "library/v1/expenses/U-004.yaml: text: game text can't write an amount ('800 kr')"
    )
    assert errors[3] == (
        "library/v1/expenses/U-005.yaml: id: 'U-006' doesn't match the file name 'U-005'"
    )
    assert len(errors) == 4


def test_a_library_with_expenses_needs_a_general_one(tree: Tree) -> None:
    """PRD addendum: at least one expense needs no flags and fits every age, so the draw
    and the fallback always find one."""
    tree.library["expenses"] = expenses()
    tree.library["expenses"]["U-001"]["age"] = {"from": "16y0m", "to": "19y11m"}
    assert errors_of(tree) == [
        "library/v1/expenses: the library has no general expense (no requires_flags or "
        "blocks_flags, age 15y0m-19y11m); a library with expenses needs one"
    ]
    tree.library["expenses"]["U-001"]["age"] = {"from": "15y0m", "to": "19y11m"}
    tree.library["expenses"]["U-001"]["blocks_flags"] = ["owns_moped"]
    assert len(errors_of(tree)) == 1


@pytest.mark.parametrize("per_year", [-1, 12])
def test_unexpected_expenses_per_year_is_0_to_11(tree: Tree, per_year: int) -> None:
    tree.configs["v1"]["figures"]["unexpected_expenses_per_year"]["value"] = per_year
    errors = errors_of(tree)
    assert errors[0] == "config/v1/figures.yaml: (top): unexpected_expenses_per_year must be 0-11"


def test_an_expenses_amount_is_above_0_kr(tree: Tree) -> None:
    """A price of 0 kr is a valid figure (a negative one fails the config itself), but an
    expense of 0 kr would charge nothing."""
    tree.library["expenses"] = expenses()
    tree.configs["v1"]["figures"]["price_moped_tyre"]["value"] = 0
    assert errors_of(tree)[-1] == (
        "library/v1/expenses/U-003.yaml: amount: 'price_moped_tyre' must be above 0 kr"
    )


@pytest.mark.parametrize("cause", ["pengegave", "savings_cover"])
def test_an_expense_books_only_under_an_expense_cause(tree: Tree, cause: str) -> None:
    """Another rule's system cause would book the expense as that rule."""
    tree.library["expenses"] = expenses()
    tree.library["expenses"]["U-002"]["cause"] = cause
    assert errors_of(tree) == [
        f"library/v1/expenses/U-002.yaml: cause: {cause!r} isn't an expense cause "
        "(unexpected_expense)"
    ]


def test_an_expense_kind_listed_twice_fails(tree: Tree) -> None:
    tree.library["lists"]["expense_kinds"].append("phone_screen")
    assert errors_of(tree)[0] == (
        "library/v1/lists.yaml: (top): expense kind 'phone_screen' is listed twice"
    )


# --- activities (Story 6.1; PRD addendum «Activity schema») -----------------------------


def test_activities_load_in_id_order_with_their_lookup(tree: Tree) -> None:
    items = tree.library["activities"]
    tree.library["activities"] = {"A-009": items["A-005"] | {"id": "A-009"}, **items}
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    assert list(library.activities) == [f"A-00{n}" for n in range(1, 8)] + ["A-009"]
    assert library.activity("A-005").price == "price_cafe"
    assert library.activity("A-001", 1).is_free
    assert library.activity("A-001").is_general
    assert not library.activity("A-004").is_general
    with pytest.raises(ContentIdMissing, match="activity A-404"):
        library.activity("A-404")
    with pytest.raises(ContentIdMissing, match="activity A-001 version 2"):
        library.activity("A-001", 2)


def test_a_library_with_no_activities_loads_with_none(tree: Tree) -> None:
    """The engine fixtures' older trees: `activities/` is optional."""
    del tree.library["activities"]
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    assert library.activities == {}


def test_an_activity_change_changes_the_fingerprint_and_a_name_change_doesnt(tree: Tree) -> None:
    before = load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint
    tree.library["activities"]["A-005"]["name"] = "Kafé"
    tree.library["activities"]["A-005"]["description"] = "En kaffe."
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint == before
    tree.library["activities"]["A-005"]["social"] = 5
    assert load_content(tree.write(), EFFECTS).libraries["v1"].fingerprint != before


def test_an_activity_names_listed_names_and_a_whole_kroner_figure(tree: Tree) -> None:
    items = tree.library["activities"]
    items["A-002"] |= {"kind": "gaming", "requires_flags": ["owns_car"]}
    items["A-003"] |= {"mechanism": "relaxing"}
    items["A-005"] |= {"price": "price_nothing"}
    items["A-006"] |= {"price": "savings_interest_rate"}
    items["A-007"] |= {"description": "Trening med {nickname}"}
    assert errors_of(tree) == [
        "library/v1/activities/A-002.yaml: kind: 'gaming' isn't an activity kind in lists.yaml",
        "library/v1/activities/A-002.yaml: requires_flags: 'owns_car' isn't a flag in lists.yaml",
        "library/v1/activities/A-003.yaml: mechanism: 'relaxing' isn't a mechanism in lists.yaml",
        "library/v1/activities/A-005.yaml: price: 'price_nothing' isn't a figure in the config",
        "library/v1/activities/A-006.yaml: price: 'savings_interest_rate' isn't a figure of "
        "whole kroner",
        "library/v1/activities/A-007.yaml: description: an activity's texts are shown as "
        "written, so it can't use {nickname}",
    ]


def test_an_activitys_price_is_above_0_kr(tree: Tree) -> None:
    tree.configs["v1"]["figures"]["price_cafe"]["value"] = 0
    assert errors_of(tree) == [
        "library/v1/activities/A-005.yaml: price: 'price_cafe' must be above 0 kr; a free "
        "activity has no price"
    ]


def test_an_activitys_schema_is_checked(tree: Tree) -> None:
    items = tree.library["activities"]
    items["A-002"]["id"] = "A-02"
    items["A-003"]["card_payable"] = True
    items["A-004"]["social"] = 11
    items["A-005"]["availability"] = "sometimes"
    items["A-006"]["blocks_flags"] = ["owns_moped"]
    items["A-006"]["requires_flags"] = ["owns_moped"]
    items["A-007"]["name"] = "Trening til 142 kr"
    errors = errors_of(tree)
    assert errors[0].startswith("library/v1/activities/A-002.yaml: id: ")
    assert errors[1] == (
        "library/v1/activities/A-003.yaml: (top): a free activity has nothing to pay, so it "
        "isn't card_payable"
    )
    assert errors[2].startswith("library/v1/activities/A-004.yaml: social: ")
    assert errors[3].startswith("library/v1/activities/A-005.yaml: availability: ")
    assert errors[4] == (
        "library/v1/activities/A-006.yaml: (top): a flag can't be both required and blocking"
    )
    assert errors[5].startswith(
        "library/v1/activities/A-007.yaml: name: game text can't write an amount ('142 kr')"
    )
    assert len(errors) == 6


def test_a_library_with_activities_needs_5_basic_with_2_free_and_general(tree: Tree) -> None:
    """FR-53: a player with 0 kr can always plan."""
    items = tree.library["activities"]
    items["A-001"]["age"] = {"from": "16y0m", "to": "19y11m"}
    items["A-002"]["requires_flags"] = ["owns_moped"]
    assert errors_of(tree) == [
        "library/v1/activities: the library has 1 free basic activities with no flags and age "
        "15y0m-19y11m; it needs at least 2"
    ]


def test_a_library_with_too_few_basic_activities_fails(tree: Tree) -> None:
    items = tree.library["activities"]
    tree.library["activities"] = {id: items[id] for id in ("A-003", "A-004", "A-005", "A-006")}
    assert errors_of(tree) == [
        "library/v1/activities: the library has 4 basic activities; it needs at least 5",
        "library/v1/activities: the library has 1 free basic activities with no flags and age "
        "15y0m-19y11m; it needs at least 2",
    ]


def test_an_activitys_price_must_be_a_price_figure(tree: Tree) -> None:
    """PR #379: a whole-kroner figure that isn't a price (`start_year`) isn't a price."""
    tree.library["activities"]["A-005"]["price"] = "start_year"
    assert errors_of(tree) == [
        "library/v1/activities/A-005.yaml: price: 'start_year' isn't a price figure (price_…)"
    ]


# --- invitations (Story 6.2) -----------------------------------------------------------------


def _invitation_activity(id: str, **extra: Any) -> dict[str, Any]:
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


def _invitation_message(id: str, activity: str, **arrival: Any) -> dict[str, Any]:
    return {
        "id": id,
        "version": 1,
        "kind": "invitation",
        "sender": "emma",
        "text": "Kino?",
        "activity": activity,
        "arrival": {"type": "drawn", "age": {"from": "15y0m", "to": "19y11m"}, "once": False}
        | arrival,
    }


def test_an_invitation_and_its_activity_load(tree: Tree) -> None:
    tree.library["activities"]["A-008"] = _invitation_activity("A-008")
    tree.library["messages"]["M-030"] = _invitation_message("M-030", "A-008")
    library = load_content(tree.write(), EFFECTS).libraries["v1"]
    assert library.activity("A-008").availability == "invitation"
    assert library.message("M-030").activity == "A-008"


def test_an_invitation_activity_needs_an_invitation_message(tree: Tree) -> None:
    tree.library["activities"]["A-008"] = _invitation_activity("A-008")
    assert errors_of(tree) == [
        "library/v1/messages: A-008: an invitation activity needs an invitation message"
    ]


def test_an_invitation_names_an_invitation_activity_that_exists(tree: Tree) -> None:
    tree.library["activities"]["A-008"] = _invitation_activity("A-008")
    tree.library["messages"]["M-030"] = _invitation_message("M-030", "A-008")
    tree.library["messages"]["M-031"] = _invitation_message("M-031", "A-404")
    tree.library["messages"]["M-032"] = _invitation_message("M-032", "A-005")
    assert errors_of(tree) == [
        "library/v1/messages: M-031: activity 'A-404' isn't an activity in the library",
        "library/v1/messages: M-032: activity 'A-005' isn't an invitation activity",
    ]


def test_an_invitations_ages_and_flags_fit_its_activity(tree: Tree) -> None:
    tree.library["activities"]["A-008"] = _invitation_activity(
        "A-008",
        age={"from": "18y0m", "to": "19y11m"},
        requires_flags=["lent_money"],
        blocks_flags=["owns_moped"],
    )
    tree.library["messages"]["M-030"] = _invitation_message("M-030", "A-008")
    assert errors_of(tree) == [
        "library/v1/messages: M-030: activity 'A-008': the message's age range "
        "15y0m-19y11m isn't inside the activity's 18y0m-19y11m",
        "library/v1/messages: M-030: activity 'A-008': arrival.requires_flags must include "
        "the activity's (lent_money)",
        "library/v1/messages: M-030: activity 'A-008': arrival.blocks_flags must include "
        "the activity's (owns_moped)",
    ]


def test_an_invitation_is_drawn_repeatable_and_names_its_activity(tree: Tree) -> None:
    tree.library["activities"]["A-008"] = _invitation_activity("A-008")
    tree.library["messages"]["M-030"] = _invitation_message("M-030", "A-008", once=True)
    once = errors_of(tree)
    assert once[0] == (
        "library/v1/messages/M-030.yaml: (top): an invitation is drawn and not one-off "
        "(once: false)"
    )
    tree.library["messages"]["M-030"] = _invitation_message("M-030", "A-008")
    tree.library["messages"]["M-030"].pop("activity")
    assert errors_of(tree)[0] == (
        "library/v1/messages/M-030.yaml: (top): an invitation names its activity, and only an "
        "invitation does"
    )


def test_an_activity_kind_listed_twice_fails(tree: Tree) -> None:
    tree.library["lists"]["activity_kinds"].append({"id": "sport", "name": "Sport"})
    assert errors_of(tree)[0] == (
        "library/v1/lists.yaml: (top): activity kind 'sport' is listed twice"
    )
