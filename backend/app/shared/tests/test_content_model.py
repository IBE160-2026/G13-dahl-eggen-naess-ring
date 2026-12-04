"""The content model (AD-6, AD-7), with items built in code: no YAML, no content folder."""

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from app.shared.engine.content_model import (
    AgeRange,
    ConfigFigures,
    ContentIdMissing,
    Event,
    Figure,
    LibraryManifest,
    LibraryVersion,
    Lists,
    Option,
    TextItem,
    WellbeingWeights,
)
from app.shared.tests.engine_fixtures import LOOKS


def option(**extra: Any) -> dict[str, Any]:
    return {"text": "Et valg", "money": 0, "stress": 0, "social": 0} | extra


def event(**extra: Any) -> dict[str, Any]:
    return {
        "id": "E-001",
        "version": 1,
        "type": "regular",
        "title": "Tittel",
        "text": "Tekst",
        "mechanisms": ["everyday_spending"],
        "age": {"from": "15y0m", "to": "19y11m"},
        "teaching_point": "Poeng",
        "lk20": ["MAT01-06"],
        "source": [{"param": "price_cinema"}],
        "options": [option(money=-100), option()],
    } | extra


# --- exact numbers ------------------------------------------------------------------------


def test_weights_are_decimal_from_quoted_strings() -> None:
    weights = WellbeingWeights.model_validate(
        {"calm": "0.40", "free_time": "0.30", "social": "0.30"}
    )
    assert weights.calm == Decimal("0.40")
    assert isinstance(weights.calm, Decimal)


@pytest.mark.parametrize("value", [0.4, 1, None])
def test_a_rate_must_be_a_quoted_string(value: object) -> None:
    with pytest.raises(ValidationError, match="quoted string"):
        WellbeingWeights.model_validate({"calm": value, "free_time": "0.30", "social": "0.30"})


def test_weights_must_add_up_to_one() -> None:
    with pytest.raises(ValidationError, match="add up to 1"):
        WellbeingWeights.model_validate({"calm": "0.40", "free_time": "0.40", "social": "0.30"})


@pytest.mark.parametrize("value", [50.0, "50", True])
def test_an_amount_is_an_int_and_never_coerced(value: object) -> None:
    with pytest.raises(ValidationError):
        Figure[int].model_validate(
            {
                "value": value,
                "rule_set_row": "Row",
                "source": "Source",
                "seen": date(2026, 11, 29),
                "status": "tuning",
            }
        )


def test_float_money_in_an_option_is_refused() -> None:
    with pytest.raises(ValidationError, match="money"):
        Option.model_validate(option(money=-99.5))


# --- age range ------------------------------------------------------------------------------


def test_age_range_parses_and_covers_whole_years() -> None:
    age = AgeRange.model_validate({"from": "16y0m", "to": "17y11m"})
    assert (age.from_months, age.to_months) == (192, 215)
    assert age.covers_year(16) and age.covers_year(17)
    assert not age.covers_year(15) and not age.covers_year(18)
    assert not AgeRange.model_validate({"from": "16y1m", "to": "17y11m"}).covers_year(16)


@pytest.mark.parametrize(
    ("low", "high", "message"),
    [
        ("14y11m", "16y0m", "within 15y0m-19y11m"),
        ("15y0m", "20y0m", "within 15y0m-19y11m"),
        ("17y0m", "16y0m", "from <= to"),
        ("15y12m", "16y0m", "more than 11 months"),
        ("15", "16y0m", "not an age"),
    ],
)
def test_age_range_refusals(low: str, high: str, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        AgeRange.model_validate({"from": low, "to": high})


def test_age_range_is_read_through_its_alias_only() -> None:
    with pytest.raises(ValidationError, match="from"):
        AgeRange.model_validate({"from_": "15y0m", "to": "16y0m"})


# --- config figures -------------------------------------------------------------------------


def _figures(**values: Any) -> dict[str, Any]:
    """Every config figure, with valid values, built in code."""
    base: dict[str, Any] = {
        "start_year": 2026,
        "active_months": [1, 4, 7, 10],
        "pengegave_min": 10000,
        "pengegave_max": 30000,
        "pengegave_step": 1000,
        "wellbeing_start_stress": 20,
        "wellbeing_start_social": 60,
        "wellbeing_weights": {
            goal: {"calm": "0.40", "free_time": "0.30", "social": "0.30"}
            for goal in ("save_big", "debt_free", "experience")
        },
        "wellbeing_threshold": 50,
        "wellbeing_band_offset": 10,
    } | values
    return {
        name: {
            "value": base.get(name, 1),
            "rule_set_row": "Row",
            "source": "Source",
            "seen": date(2026, 11, 29),
            "status": "tuning",
        }
        for name in ConfigFigures.model_fields
    }


def test_valid_figures_load() -> None:
    assert ConfigFigures.model_validate(_figures()).start_year.value == 2026


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ({"wellbeing_band_offset": 0}, "wellbeing_band_offset"),
        ({"wellbeing_threshold": 95, "wellbeing_band_offset": 10}, r"threshold \+ offset"),
        ({"start_year": 0}, "start_year"),
        ({"check_min_regular_events": 0}, "check_min_regular_events must be 1 or more"),
        ({"experience_price": 0}, "experience_price must be 1 or more"),
        ({"active_months": [1, 7]}, "more than two quiet months"),
        # Without January, November to March are quiet over the turn of the year.
        ({"active_months": [4, 7, 10]}, "more than two quiet months"),
        ({"active_months": [7, 1]}, "in order"),
    ],
)
def test_figure_refusals(values: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        ConfigFigures.model_validate(_figures(**values))


def test_active_months_may_leave_two_quiet_months_over_new_year() -> None:
    # December, then quiet January and February, then March: two quiet months, allowed.
    figures = ConfigFigures.model_validate(_figures(active_months=[3, 6, 9, 12]))
    assert figures.active_months.value == [3, 6, 9, 12]


# --- options and events ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "extra",
    [
        {"stress": 21},
        {"social": -21},
        {"monthly_cost": -1},
        {"binding_months": -1},
        {"binding_months": 12},  # a binding period without a monthly cost
        {"colour": "red"},
    ],
)
def test_option_limits(extra: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Option.model_validate(option(**extra))


def test_option_states_its_wellbeing_effect() -> None:
    without = option()
    del without["stress"]
    with pytest.raises(ValidationError, match="stress"):
        Option.model_validate(without)


def test_free_option() -> None:
    assert Option.model_validate(option(money=0)).is_free
    assert Option.model_validate(option(money=500)).is_free
    assert not Option.model_validate(option(money=-1)).is_free
    assert not Option.model_validate(option(monthly_cost=139)).is_free


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ({"options": [option()]}, "at least 2"),
        ({"options": [option()] * 5}, "at most 4"),
        ({"options": [option(money=-1), option(monthly_cost=5)]}, "option with no cost"),
        ({"source": []}, "needs a source"),
        ({"lk20": ["none", "MAT01-06"]}, "alone"),
        ({"requires_flags": ["x"], "blocks_flags": ["x"]}, "both required and blocking"),
        ({"type": "crisis"}, "type"),
        ({"id": "event-1"}, "id"),
    ],
)
def test_event_refusals(extra: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        Event.model_validate(event(**extra))


def test_boomerang_delay_and_roles() -> None:
    opener = {"pair": "p", "role": "opener", "delay": {"min": 2, "max": 12}}
    assert Event.model_validate(event(boomerang=opener)).boomerang is not None
    for bad in (
        {"pair": "p", "role": "opener"},
        {"pair": "p", "role": "opener", "delay": {"min": 1, "max": 4}},
        {"pair": "p", "role": "opener", "delay": {"min": 5, "max": 4}},
        {"pair": "p", "role": "follow_up", "delay": {"min": 2, "max": 4}},
    ):
        with pytest.raises(ValidationError):
            Event.model_validate(event(boomerang=bad))


def test_lists_refuse_duplicates() -> None:
    lists = {
        "flags": [{"name": "a", "derived": False}, {"name": "a", "derived": True}],
        "mechanisms": [],
        "senders": [],
        "lk20_codes": [],
        "placeholders": [],
        "looks": LOOKS,
    }
    with pytest.raises(ValidationError, match="listed twice"):
        Lists.model_validate(lists)


def test_lists_name_exactly_six_looks_in_order() -> None:
    base: dict[str, Any] = {
        "flags": [],
        "mechanisms": [],
        "senders": [],
        "lk20_codes": [],
        "placeholders": [],
    }
    assert [look.id for look in Lists.model_validate(base | {"looks": LOOKS}).looks] == [
        f"look-{n}" for n in range(1, 7)
    ]
    assert Lists.model_validate(base | {"looks": LOOKS}).looks[0].name == "Blå"
    for looks, message in (
        (LOOKS[:5], "exactly"),
        ([*LOOKS[:5], LOOKS[0]], "listed twice"),
        ([LOOKS[1], LOOKS[0], *LOOKS[2:]], "exactly"),
        ([*LOOKS[:5], {"id": "look-7", "name": "Hvit"}], "look-"),
        ([*LOOKS[:5], {"id": "look_6", "name": "Rød"}], "look-"),
    ):
        with pytest.raises(ValidationError, match=message):
            Lists.model_validate(base | {"looks": looks})


# --- lookup ---------------------------------------------------------------------------------


def _library() -> LibraryVersion:
    item = Event.model_validate(event())
    text = TextItem(id="T-001", version=1, kind="start", key="question", text="Hva vil du?")
    return LibraryVersion(
        name="v1",
        manifest=LibraryManifest(config="v1", frozen=False),
        lists=Lists(
            flags=[], mechanisms=[], senders=[], lk20_codes=[], placeholders=[], looks=LOOKS
        ),
        events={item.id: item},
        texts={text.id: text},
        fingerprint="0" * 64,
    )


def test_text_lookup_finds_the_text_by_kind_and_key() -> None:
    assert _library().text("start", "question").text == "Hva vil du?"


def test_missing_text_is_content_id_missing() -> None:
    with pytest.raises(ContentIdMissing) as raised:
        _library().text("start", "heading")
    assert (raised.value.kind, raised.value.id) == ("text", "start:heading")


@pytest.mark.parametrize("key", ["Heading", "goal_name.", "a.b.c", "goal-name"])
def test_text_key_pattern(key: str) -> None:
    with pytest.raises(ValidationError):
        TextItem.model_validate(
            {"id": "T-001", "version": 1, "kind": "start", "key": key, "text": "x"}
        )


def test_event_lookup_finds_the_event() -> None:
    assert _library().event("E-001").id == "E-001"


def test_missing_event_is_content_id_missing() -> None:
    with pytest.raises(ContentIdMissing) as raised:
        _library().event("E-999")
    error = raised.value
    assert (error.kind, error.id, error.version) == ("event", "E-999", "v1")
    assert "E-999" in str(error)
    assert "python -m app.cli clear-game-data" in str(error)
    assert not isinstance(error, KeyError)
