"""The content model (AD-6, AD-7), with items built in code: no YAML, no content folder."""

from copy import deepcopy
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from app.shared.engine.content_model import (
    OPTION_RULES,
    UNLOCK_OPTIONS,
    AgeRange,
    ConfigFigures,
    ContentIdMissing,
    EffectParams,
    EffectRef,
    EmployerArrival,
    Event,
    Figure,
    LibraryManifest,
    LibraryVersion,
    Lists,
    Message,
    OpenOption,
    Option,
    RoomState,
    TextItem,
    WellbeingWeights,
)
from app.shared.tests.engine_fixtures import (
    EFFECT_KINDS,
    LICENCE_PRICES,
    LOOKS,
    MOPED_VALUES,
    UNLOCK_TABLE,
    WORK_VALUES,
    drawn,
    drawn_offer,
    offer,
    open_option,
)


def option(**extra: Any) -> dict[str, Any]:
    base = {"text": "Et valg", "stress": 0, "social": 0, "result": "Du valgte.", "marker": "Valgt"}
    return base | extra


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
        "options": [option(effects=[{"kind": "money", "amount": -100}]), option()],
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


# --- option effects (Story 2.5) ---------------------------------------------------------------


class _Cost(EffectParams):
    """A test kind: the shared model can't import a slice's params."""

    amount: int
    monthly: bool = False

    def money(self) -> int:
        return 0 if self.monthly else self.amount

    def monthly_cost(self) -> int:
        return -self.amount if self.monthly else 0

    def amounts(self) -> list[tuple[str, int]]:
        return [("amount", abs(self.amount))]


def _typed(*params: _Cost) -> Option:
    raw = Option.model_validate(option(effects=[{"kind": "cost"} for _ in params]))
    effects = [
        ref.model_copy(update={"params": p}) for ref, p in zip(raw.effects, params, strict=True)
    ]
    return raw.model_copy(update={"effects": effects})


def test_an_effect_is_written_flat_and_keeps_its_params_as_written() -> None:
    ref = EffectRef.model_validate({"kind": "money", "amount": -2500, "card_payable": True})
    assert (ref.kind, ref.params) == ("money", {"amount": -2500, "card_payable": True})
    assert ref.typed is None
    assert EffectRef.model_validate({"kind": "flag_set"}).params == {}
    assert EffectRef.model_validate({"kind": "x", "params": {"a": 1}}).params == {"a": 1}


@pytest.mark.parametrize("raw", [{"amount": 5}, {"kind": "Money"}, {"kind": "money-1"}])
def test_an_effect_needs_a_kind_name(raw: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="kind"):
        EffectRef.model_validate(raw)


def test_the_effect_params_base_says_nothing_by_default() -> None:
    params = EffectParams()
    assert (params.money(), params.cost(), params.monthly_cost()) == (0, 0, 0)
    assert params.amounts() == [] and params.flags_set() == frozenset()
    assert params.changed_flag() is None and params.exclusive_key() is None
    assert params.result_line() is None and params.result_text() is None


def test_free_option() -> None:
    assert Option.model_validate(option()).is_free
    assert _typed(_Cost(amount=500)).is_free
    assert not _typed(_Cost(amount=-1)).is_free
    assert not _typed(_Cost(amount=-139, monthly=True)).is_free
    assert _typed(_Cost(amount=-1)).has_amount
    assert not Option.model_validate(option()).has_amount


def test_untyped_effects_are_not_read_as_free_or_typed() -> None:
    untyped = Option.model_validate(option(effects=[{"kind": "money", "amount": -1}]))
    assert untyped.typed_effects is None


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
        "wellbeing_changes": {
            "rise": 5,
            "rise_stop": 50,
            "crisis_rise": 10,
            "fall": 5,
            "fall_floor": 20,
            "spending_social": 2,
            "free_time_low": 50,
            "free_time_social": 5,
            "social_low": 20,
        },
        "wellbeing_activity_limits": {"each": 10, "total": 15},
        "savings_interest_rate": "0.0287",
        "bsu_interest_rate": "0.0561",
        "bsu_yearly_cap": 27500,
        "bsu_deduction_rate": "0.10",
        "own_bills_age": 18,
        "spending_shares": {"low": "0.60", "normal": "0.75", "high": "0.95"},
        "unlock_table": deepcopy(UNLOCK_TABLE),
        **deepcopy(WORK_VALUES),
        **LICENCE_PRICES,
        **deepcopy(MOPED_VALUES),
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
        ({"messages_per_month": 0}, "messages_per_month must be 1 or more"),
        (
            {"messages_per_month": 2, "info_messages_per_month": 3},
            "info_messages_per_month must be 0 up to messages_per_month",
        ),
        # Story 6.2: invitations fit inside the month's cap.
        (
            {"messages_per_month": 2, "invitations_per_month": 3},
            "invitations_per_month must be 0 up to messages_per_month",
        ),
        ({"invitations_per_month": -1}, "invitations_per_month must be 0 up to messages_per_month"),
        ({"interest_message_threshold": -1}, "interest_message_threshold can't be negative"),
        ({"active_months": [1, 7]}, "more than two quiet months"),
        # Without January, November to March are quiet over the turn of the year.
        ({"active_months": [4, 7, 10]}, "more than two quiet months"),
        ({"active_months": [7, 1]}, "in order"),
        ({"savings_interest_rate": "1"}, "savings_interest_rate must be a yearly rate"),
        ({"bsu_interest_rate": "-0.01"}, "bsu_interest_rate must be a yearly rate"),
        ({"bsu_yearly_cap": 0}, "bsu_yearly_cap must be 1 or more"),
        ({"bsu_deduction_rate": "1"}, "bsu_deduction_rate must be a share"),
        ({"bsu_deduction_rate": "-0.1"}, "bsu_deduction_rate must be a share"),
        ({"own_bills_age": 14}, "own_bills_age must be an age"),
        ({"cost_mobile": -1}, "cost_mobile can't be negative"),
        ({"cost_transport_ticket": -1}, "cost_transport_ticket can't be negative"),
        ({"spending_shares": {"low": "0.6", "normal": "0.75"}}, "one share per spending level"),
        (
            {"spending_shares": {"low": "0.6", "normal": "0.75", "high": "1.05"}},
            "each spending share must be from 0 to 1",
        ),
        (
            {"spending_shares": {"low": "-0.1", "normal": "0.75", "high": "0.95"}},
            "each spending share must be from 0 to 1",
        ),
        # Story 6.3: jobs, wages, limits and evenings.
        (
            {"job_weekly_hours": {"part_time_job": "10", "full_time_job": "37.5"}},
            "hours of every job option",
        ),
        (
            {
                "job_weekly_hours": {
                    "part_time_job": "0",
                    "part_time_job_after_school": "10",
                    "full_time_job": "37.5",
                }
            },
            "above 0",
        ),
        ({"job_weekly_hours": {"part_time_job": 10}}, "quoted string"),
        ({"hourly_wage_rates": []}, "start at age 15"),
        ({"hourly_wage_rates": [{"from_age": 16, "rate": "139.40"}]}, "start at age 15"),
        (
            {
                "hourly_wage_rates": [
                    {"from_age": 15, "rate": "136.41"},
                    {"from_age": 18, "rate": "195.04"},
                    {"from_age": 16, "rate": "139.40"},
                ]
            },
            "in order",
        ),
        ({"hourly_wage_rates": [{"from_age": 15, "rate": "0"}]}, "must be above 0"),
        ({"hourly_wage_rates": [{"from_age": 15, "rate": "136.415"}]}, "whole øre"),
        # Story 6.3 review: the part-time job opens in month 3 and starts in grunnskole, so
        # its hours must fit the school limit (12 h); the full-time job starts after it.
        (
            {
                "job_weekly_hours": {
                    "part_time_job": "12.5",
                    "part_time_job_after_school": "10",
                    "full_time_job": "37.5",
                }
            },
            "part_time_job is over the weekly limit",
        ),
        (
            {
                "job_weekly_hours": {
                    "part_time_job": "10",
                    "part_time_job_after_school": "10",
                    "full_time_job": "40.5",
                }
            },
            "full_time_job is over the weekly limit",
        ),
        ({"hourly_wage_rates": [{"from_age": 15, "rate": 136.41}]}, "quoted string"),
        ({"hourly_wage_rates": [{"from_age": 20, "rate": "1"}]}, "15-19"),
        ({"weekly_hours_limit_school": 0}, "weekly hour limits"),
        ({"weekly_hours_limit_school": 41}, "weekly hour limits"),
        ({"weekly_hours_limit": 169}, "weekly hour limits"),
        ({"evening_free_time_divisor": 0}, "evening_free_time_divisor must be 1 or more"),
        ({"evenings_max": 0}, "evenings_max must be 1 or more"),
        # Story 6.6: the employer's offers.
        ({"hours_offer_step": "0"}, "hours_offer_step must be above 0"),
        ({"hours_floor": "10.5"}, "hours_floor can't be above a job's weekly hours"),
        ({"extra_shift_months": 0}, "extra_shift_months must be 1 or more"),
        ({"extra_shift_chance": "1.5"}, "extra_shift_chance must be a share from 0 to 1"),
        # Story 7.1: the card's figures (FR-26, rule 5).
        ({"card_limit": 4999}, "card_limit must be 5000-10000"),
        ({"card_limit": 10001}, "card_limit must be 5000-10000"),
        ({"card_interest_rate": "1"}, "card_interest_rate must be a share"),
        ({"card_minimum_rate": "-0.01"}, "card_minimum_rate must be a share"),
        ({"card_minimum_floor": 0}, "card_minimum_floor must be 1 or more"),
        ({"card_minimum_floor": 10001}, "not above card_limit"),
        ({"card_minimum_rate": "0.018"}, "above a month's card interest"),
        ({"card_fixed_step": 0}, "card_fixed_step must be 100"),
        ({"card_fixed_step": 50}, "card_fixed_step must be 100"),
        ({"card_limit": 7550}, "whole number of card_fixed_step"),
        # Story 7.8: the payment plan's term (rule 15).
        ({"payment_plan_term": 0}, "payment_plan_term must be 1-36"),
        ({"payment_plan_term": 37}, "payment_plan_term must be 1-36"),
        # Story 7.4: family's figures (FR-27, rule 4).
        (
            {"family_help_odds": {"lend_all": 25, "lend_part": 15, "gift": 10, "advice": 25}},
            "one entry per family answer",
        ),
        (
            {
                "family_help_odds": {
                    "lend_all": 25,
                    "lend_part": 15,
                    "gift": 10,
                    "advice": 25,
                    "no": 15,
                }
            },
            "add up to 100",
        ),
        (
            {
                "family_help_odds": {
                    "lend_all": 50,
                    "lend_part": 15,
                    "gift": 10,
                    "advice": 50,
                    "no": -25,
                }
            },
            "0 or more",
        ),
        ({"family_help_part_share": "0"}, "family_help_part_share must be a share"),
        ({"family_help_part_share": "1"}, "family_help_part_share must be a share"),
        ({"family_loan_months": 1}, "family_loan_months must be 2-12"),
        ({"family_loan_months": 13}, "family_loan_months must be 2-12"),
        # Story 7.5: rule 8's crisis figures.
        ({"crisis_cooldown_months": -1}, "crisis_cooldown_months must be 0-12"),
        ({"crisis_cooldown_months": 13}, "crisis_cooldown_months must be 0-12"),
        ({"crisis_debt_floor": -1}, "crisis_debt_floor can't be negative"),
        ({"debt_and_loan_multiplier": 0}, "debt_and_loan_multiplier must be 1 or more"),
        # Story 7.3: the consumer loan's figures (rule 4, FR-25).
        ({"consumer_loan_rate": "1"}, "consumer_loan_rate must be a share"),
        ({"consumer_loan_rate": "-0.1"}, "consumer_loan_rate must be a share"),
        ({"consumer_loan_terms": []}, "consumer_loan_terms must be months"),
        ({"consumer_loan_terms": [24, 12]}, "consumer_loan_terms must be months"),
        ({"consumer_loan_terms": [12, 12]}, "consumer_loan_terms must be months"),
        ({"consumer_loan_terms": [0, 12]}, "consumer_loan_terms must be months"),
        ({"consumer_loan_min": 0}, "must be above 0"),
        ({"consumer_loan_step": 0}, "must be above 0"),
        ({"consumer_loan_min": 5500}, "whole number of consumer_loan_step"),
    ],
)
def test_figure_refusals(values: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        ConfigFigures.model_validate(_figures(**values))


def _unlock_rows(*changes: tuple[int, dict[str, Any]]) -> list[dict[str, Any]]:
    rows = deepcopy(UNLOCK_TABLE)
    for index, change in changes:
        rows[index] = rows[index] | change
    return rows


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        (_unlock_rows((0, {"month": 61})), "month must be 1-60"),
        (_unlock_rows((0, {"age": 14})), "age must be 15-20"),
        (_unlock_rows((2, {"month": 40})), "in order of month"),
        (_unlock_rows((3, {"option": "moped_licence"})), "listed twice"),
        (_unlock_rows((2, {"price": "price_nothing"})), "isn't a figure"),
        (_unlock_rows((2, {"price": "unlock_table"})), "isn't a figure"),
        (_unlock_rows((2, {"option": "hoverboard"})), "option"),
        (_unlock_rows((2, {"goal": "rich"})), "goal"),
        # Story 5.3: the offer months and the last month (rows 2 moped licence, month 13;
        # 9 experience, month 44).
        (_unlock_rows((2, {"offers": [61]})), "offer months must be 2-60"),
        (_unlock_rows((2, {"offers": [0]})), "offer months must be 2-60"),
        (_unlock_rows((0, {"offers": [1]})), "month 1 has no selection step"),
        (_unlock_rows((4, {"offers": [30, 18]})), "distinct and in order"),
        (_unlock_rows((4, {"offers": [18, 18]})), "distinct and in order"),
        (_unlock_rows((9, {"offers": [44, 57]})), "offer month can't be after its closes"),
        (_unlock_rows((9, {"closes": 43})), "closes must be from its month to 60"),
        (_unlock_rows((9, {"closes": 61})), "closes must be from its month to 60"),
    ],
)
def test_unlock_table_refusals(rows: list[dict[str, Any]], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        ConfigFigures.model_validate(_figures(unlock_table=rows))


@pytest.mark.parametrize(
    ("values", "message"),
    [
        # Review after merge (2026-12-10): a job's first start is the month after its row
        # opens (`unlocks.opens_at`, an earlier offer month included), not after its month.
        # Row 10, the full-time job (month 55), offered in month 17, starts in grunnskole.
        (
            {"unlock_table": _unlock_rows((10, {"offers": [17]}))},
            "full_time_job is over the weekly limit",
        ),
        # The summer job fits the monthly cap of each July: 173 h from month 19 (40 h a
        # week), 52 h in grunnskole (12 h a week), so an offer in month 17 is too early.
        ({"summer_job_hours": "174"}, "summer_job_hours is over the monthly cap"),
        (
            {"unlock_table": _unlock_rows((4, {"offers": [17, 30, 42]}))},
            "summer_job_hours is over the monthly cap",
        ),
    ],
)
def test_work_figures_fit_the_first_month_a_job_can_start(
    values: dict[str, Any], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        ConfigFigures.model_validate(_figures(**values))


def test_the_summer_job_may_fill_the_july_cap() -> None:
    assert ConfigFigures.model_validate(_figures(summer_job_hours="173")).summer_job_hours


def test_unlock_table_prices_read_the_figure_each_row_names() -> None:
    figures = ConfigFigures.model_validate(
        _figures(price_moped_licence=12000, experience_price=60000)
    )
    rows = {row.option: row for row in figures.unlock_table.value}
    assert len(rows) == 11
    assert figures.unlock_price(rows["moped_licence"]) == 12000
    assert figures.unlock_price(rows["experience"]) == 60000
    assert figures.unlock_price(rows["full_time_job"]) is None
    assert rows["experience"].goal == "experience"


@pytest.mark.parametrize(
    "values",
    [
        {"price_moped_licence_lessons": 5401},
        {"price_moped_licence_fees": 0},
        {"price_moped_licence": 11000},
    ],
)
def test_the_moped_licence_parts_must_add_up_to_its_price(values: dict[str, int]) -> None:
    """Story 8.2 (FR-28): the lessons, the mandatory course and the licence with its fees
    add up to the FR-18 row's price, or the config fails to load and names the figure."""
    with pytest.raises(ValidationError, match="price_moped_licence must be the sum of"):
        ConfigFigures.model_validate(_figures(**values))


def test_the_moped_licence_parts_load_with_their_sum() -> None:
    figures = ConfigFigures.model_validate(_figures())
    parts = (
        figures.price_moped_licence_lessons.value,
        figures.price_moped_licence_course.value,
        figures.price_moped_licence_fees.value,
    )
    assert parts == (5400, 5400, 1200)
    assert sum(parts) == figures.price_moped_licence.value == 12000


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ({"cost_moped_insurance_year": -1}, "cost_moped_insurance_year can't be negative"),
        ({"cost_moped_fuel": -1}, "cost_moped_fuel can't be negative"),
        ({"price_moped_used": -1}, "price_moped_used can't be negative"),
        ({"moped_fuel_months": [4, 4, 5]}, "moped_fuel_months must be distinct"),
        ({"moped_fuel_months": [10, 4]}, "moped_fuel_months must be distinct"),
        ({"moped_fuel_months": [0, 4]}, "moped_fuel_months must be distinct"),
        ({"moped_fuel_months": [4, 13]}, "moped_fuel_months must be distinct"),
        ({"moped_depreciation_rate": "1.01"}, "moped_depreciation_rate must be a share"),
        ({"moped_value_floor": "-0.01"}, "moped_value_floor must be a share"),
        ({"moped_parents_insurance_chance": "1.5"}, "moped_parents_insurance_chance must be"),
        ({"moped_parents_insurance_share": "2"}, "moped_parents_insurance_share must be"),
        # Story 8.4: the gift moped's chance per year.
        ({"gift_moped_chance": "1.25"}, "gift_moped_chance must be a share"),
        ({"gift_moped_chance": "-0.1"}, "gift_moped_chance must be a share"),
        # Story 8.5: the car's fuel and the car licence gift's chance.
        ({"cost_car_fuel": -1}, "cost_car_fuel can't be negative"),
        ({"car_licence_gift_chance": "1.01"}, "car_licence_gift_chance must be a share"),
        ({"car_licence_gift_chance": "-0.5"}, "car_licence_gift_chance must be a share"),
        # #423: the same-month loss's bounds, shares with min <= max.
        ({"moped_same_month_loss_max": "1.5"}, "moped_same_month_loss_max must be a share"),
        (
            {"moped_same_month_loss_min": "0.30"},
            "moped_same_month_loss_min can't be above moped_same_month_loss_max",
        ),
    ],
)
def test_the_moped_figures_are_checked(values: dict[str, Any], message: str) -> None:
    """Story 8.3 (rule 14): the running costs are 0 or more, the fuel months distinct
    calendar months in order, and the rates shares from 0 to 1."""
    with pytest.raises(ValidationError, match=message):
        ConfigFigures.model_validate(_figures(**values))


def test_the_moped_figures_load_with_rule_14s_values() -> None:
    figures = ConfigFigures.model_validate(_figures())
    assert (figures.price_moped_new.value, figures.price_moped_used.value) == (29000, 11645)
    assert figures.moped_fuel_months.value == [4, 5, 6, 7, 8, 9, 10]
    assert str(figures.moped_depreciation_rate.value) == "0.15"
    # An empty fuel list (no fuel at all) and the rates' ends load.
    edge = _figures(moped_fuel_months=[], moped_value_floor="0", moped_depreciation_rate="1")
    assert ConfigFigures.model_validate(edge).moped_fuel_months.value == []


def test_unlock_table_rows_carry_offer_months_and_the_last_month() -> None:
    figures = ConfigFigures.model_validate(_figures())
    rows = {row.option: row for row in figures.unlock_table.value}
    assert rows["summer_job"].offers == [18, 30, 42]
    assert (rows["full_time_job"].month, rows["full_time_job"].offers) == (55, [54])
    assert (rows["experience"].offers, rows["experience"].closes) == ([44], 56)
    assert (rows["savings_bsu"].offers, rows["savings_bsu"].closes) == ([], None)


def _message(kind: str, arrival: dict[str, Any]) -> dict[str, Any]:
    return {"id": "M-001", "version": 1, "kind": kind, "sender": "bank", "text": "Hei."} | {
        "arrival": arrival
    }


def test_a_drawn_offer_names_its_kind_chance_and_flags() -> None:
    """Story 8.4: kind `offer` with arrival `drawn_offer`; it stores no placeholder."""
    message = Message.model_validate(_message("offer", drawn_offer()))
    assert message.kind == "offer"
    assert message.arrival.type == "drawn_offer"
    assert message.allowed_placeholders == {"nickname", "month"}


def test_an_offer_message_names_its_option_and_blocking_flags() -> None:
    message = Message.model_validate(_message("offer", offer("credit_card", "has_card")))
    assert message.kind == "offer"
    assert message.allowed_placeholders == {"nickname", "month"}


@pytest.mark.parametrize(
    ("kind", "arrival", "error"),
    [
        ("info", offer("credit_card"), "kind offer and arrival offer go together"),
        ("offer", drawn(once=True), "kind offer and arrival offer go together"),
        (
            "info",
            {"type": "employer", "answer": "hours_more"},
            "kind offer and arrival offer go together",
        ),
        # Story 8.4: a drawn offer is kind offer, with distinct flags and a known kind.
        ("info", drawn_offer(), "arrival drawn_offer do"),
        ("offer", drawn_offer("hoverboard"), "offer"),
        ("offer", drawn_offer(requires_flags=["a", "a"]), "listed twice"),
        ("offer", drawn_offer(requires_flags=["a"], blocks_flags=["a"]), "both required"),
        ("offer", drawn_offer(chance="Gift"), "chance"),
        ("offer", offer("hoverboard"), "option"),
        ("offer", offer("credit_card", "has_card", "has_card"), "listed twice"),
        ("offer", offer("credit_card") | {"requires_flags": ["x"]}, "requires_flags"),
        # #416: only the employer's extra shifts read FR-55's flags, each name once.
        (
            "offer",
            {"type": "employer", "answer": "hours_more", "requires_flags": ["a"]},
            "only extra shifts read flags",
        ),
        (
            "offer",
            {"type": "employer", "answer": "hours_at_limit", "blocks_flags": ["a"]},
            "only extra shifts read flags",
        ),
        (
            "offer",
            {"type": "employer", "answer": "extra_shifts", "blocks_flags": ["a", "a"]},
            "listed twice",
        ),
        (
            "offer",
            {
                "type": "employer",
                "answer": "extra_shifts",
                "requires_flags": ["a"],
                "blocks_flags": ["a"],
            },
            "both required",
        ),
    ],
)
def test_an_offer_message_is_refused(kind: str, arrival: dict[str, Any], error: str) -> None:
    with pytest.raises(ValidationError, match=error):
        Message.model_validate(_message(kind, arrival))


# --- open options (Story 5.4) -----------------------------------------------------------------


def test_fr_48s_rules_cover_every_open_option_and_leave_out_the_rest() -> None:
    assert set(OPTION_RULES) == set(UNLOCK_OPTIONS) - {"savings_bsu", "part_time_job_after_school"}
    assert [option for option, rule in OPTION_RULES.items() if rule == "once"] == [
        "moped_licence",
        "car_licence",
        "experience",
    ]
    assert [option for option, rule in OPTION_RULES.items() if rule == "one_card"] == [
        "credit_card"
    ]


def test_an_open_option_is_keyed_by_its_option_with_conditions_and_effects() -> None:
    item = OpenOption.model_validate(
        open_option(
            "credit_card",
            "one_card",
            requires=[{"flag": "has_job", "missing": "Du trenger en jobb."}],
            effects=[{"kind": "flag_set", "flag": "x", "text": "Ja."}],
        )
    )
    assert (item.id, item.rule, item.held_flag) == ("credit_card", "one_card", None)
    assert [c.flag for c in item.requires] == ["has_job"]
    assert item.effects[0].kind == "flag_set"


@pytest.mark.parametrize(
    ("raw", "error"),
    [
        (open_option("experience", "one_card"), "rule is 'once'"),
        (open_option("moped", "one_at_a_time"), "needs the held_flag"),
        (open_option("savings_bsu"), "isn't an open option in FR-48"),
        (open_option("hoverboard"), "id"),
        (open_option("experience") | {"opens": 44}, "opens"),
        (open_option("experience") | {"price": "experience_price"}, "price"),
        (
            open_option(
                "experience",
                requires=[
                    {"flag": "has_job", "missing": "A."},
                    {"flag": "has_job", "missing": "B."},
                ],
            ),
            "listed twice",
        ),
        (open_option("experience", name=""), "name"),
    ],
)
def test_an_open_option_is_refused(raw: dict[str, Any], error: str) -> None:
    with pytest.raises(ValidationError, match=error):
        OpenOption.model_validate(raw)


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
        {"marker": "Sytten tegn langt"},  # 17 characters: more than the mirror fits
        {"money": -100},  # the flat money fields became effects (Story 2.5)
        {"effects": [{"amount": 5}]},
        {"colour": "red"},
    ],
)
def test_option_limits(extra: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Option.model_validate(option(**extra))


@pytest.mark.parametrize("field", ["stress", "result", "marker"])
def test_option_states_its_wellbeing_effect_and_result(field: str) -> None:
    without = option()
    del without[field]
    with pytest.raises(ValidationError, match=field):
        Option.model_validate(without)


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ({"options": [option()]}, "at least 2"),
        ({"options": [option()] * 5}, "at most 4"),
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
        "effect_kinds": EFFECT_KINDS,
    }
    with pytest.raises(ValidationError, match="listed twice"):
        Lists.model_validate(lists)
    twice = [*EFFECT_KINDS, {"kind": "money", "owner": "other"}]
    lists["flags"] = []
    with pytest.raises(ValidationError, match="effect kind 'money' is listed twice"):
        Lists.model_validate(lists | {"effect_kinds": twice})


def test_lists_name_exactly_six_looks_in_order() -> None:
    base: dict[str, Any] = {
        "flags": [],
        "mechanisms": [],
        "senders": [],
        "lk20_codes": [],
        "placeholders": [],
        "effect_kinds": EFFECT_KINDS,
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
            flags=[],
            mechanisms=[],
            senders=[],
            lk20_codes=[],
            placeholders=[],
            looks=LOOKS,
            effect_kinds=EFFECT_KINDS,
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


# --- room states (Story 8.1) ------------------------------------------------------------


def room_state(**extra: Any) -> dict[str, Any]:
    base = {
        "id": "R-001",
        "version": 1,
        "layer": "phone",
        "state": "cracked",
        "requires": ["phone_cracked"],
        "blocks": ["phone_used"],
        "picture": "phone_cracked",
        "text": "Mobilen er sprukket.",
        "changed": "Mobilen er sprukket nå.",
    }
    return base | extra


def test_a_room_state_matches_when_its_required_flags_are_set_and_no_blocking_one_is() -> None:
    state = RoomState.model_validate(room_state())
    assert state.matches(frozenset({"phone_cracked"}))
    assert state.matches(frozenset({"phone_cracked", "lent_money"}))
    assert not state.matches(frozenset())
    assert not state.matches(frozenset({"phone_cracked", "phone_used"}))


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ({"blocks": ["phone_cracked"]}, "a flag can't be both required and blocking"),
        ({"requires": ["a", "a"]}, "required flag 'a' is listed twice"),
        ({"id": "T-001"}, "String should match pattern"),
        ({"text": ""}, "String should have at least 1 character"),
        ({"picture": "Phone"}, "Input should be 'none', 'moped', 'card', 'phone'"),
        ({"picture": "moped_red"}, "Input should be 'none', 'moped'"),
    ],
)
def test_a_room_state_is_refused(extra: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        RoomState.model_validate(room_state(**extra))


def test_room_layers_are_at_most_six_and_unique() -> None:
    base = {
        "flags": [],
        "mechanisms": [],
        "senders": [],
        "lk20_codes": [],
        "placeholders": [],
        "looks": LOOKS,
        "effect_kinds": EFFECT_KINDS,
    }
    assert Lists.model_validate(base).room_layers == []
    six = [f"layer_{n}" for n in range(6)]
    assert Lists.model_validate(base | {"room_layers": six}).room_layers == six
    with pytest.raises(ValidationError, match="at most 6 items"):
        Lists.model_validate(base | {"room_layers": [*six, "layer_6"]})
    with pytest.raises(ValidationError, match="room layer 'moped' is listed twice"):
        Lists.model_validate(base | {"room_layers": ["moped", "moped"]})


def test_the_employers_extra_shifts_read_fr55_flags() -> None:
    """#416: the extra shifts' arrival names required and blocking flags; they hold while
    every required flag is set and no blocking flag is. With none, they always hold."""
    arrival = {
        "type": "employer",
        "answer": "extra_shifts",
        "requires_flags": ["has_job"],
        "blocks_flags": ["has_summer_job"],
    }
    flagged = Message.model_validate(_message("offer", arrival)).arrival
    assert isinstance(flagged, EmployerArrival)
    assert flagged.flags_hold(frozenset({"has_job"}))
    assert not flagged.flags_hold(frozenset())
    assert not flagged.flags_hold(frozenset({"has_job", "has_summer_job"}))
    plain = Message.model_validate(
        _message("offer", {"type": "employer", "answer": "extra_shifts"})
    )
    assert isinstance(plain.arrival, EmployerArrival)
    assert plain.arrival.flags_hold(frozenset())
