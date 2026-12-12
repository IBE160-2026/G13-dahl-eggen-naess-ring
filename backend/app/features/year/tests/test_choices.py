"""The three choices that mattered most (Story 4.5): the ranking, a hollow win's place, the
«if you had chosen differently» lines, the tips and the view, row by row of the spec's I/O
matrix and worked example 28. The choice records, their money and wellbeing totals, the
rule totals and the gift are prepared on the state (activities come with Story 6.2, card
and loan interest with Epic 7), on a stub kernel whose effect handlers type the fixture
events' effects; a slice's tests never import another slice (AD-21). The texts are the
fixtures' test wording; the real kernel with v1's words is `backend/tests/test_ending.py`.
"""

import uuid
from decimal import Decimal
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict

from app.features.year import contrib
from app.features.year.engine.choices import EndingChoice, ending_choices, grown
from app.features.year.engine.view import YearPart
from app.shared.engine.choices import ChoiceKind, ChoiceRecord, ChoicesSection
from app.shared.engine.content_model import EffectParams, LibraryVersion, ListedActivityKind
from app.shared.engine.costs import EverydayCost
from app.shared.engine.draws import DrawStore, pengegave_key, store_key
from app.shared.engine.format import format_kroner
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import Balance, LedgerSection
from app.shared.engine.rounding import round_half_up
from app.shared.engine.state import LAST_MONTH, GameCore, new_state, section, with_section
from app.shared.engine.view import view
from app.shared.engine.wellbeing import MonthWellbeing, PartTotals, WellbeingSection
from app.shared.tests.engine_fixtures import OPEN_OPTIONS, content_set, gift_event, library

NBSP = " "
MINUS = "−"
RATE = Decimal("0.0287")


def kr(text: str) -> str:
    return text.replace(" ", NBSP) + f"{NBSP}kr"


class StubMoney(EffectParams):
    """The `life` slice's money effect as the dispatcher types it: money at the pick."""

    amount: int
    card_payable: bool = False

    def money(self) -> int:
        return self.amount


class StubMonthly(EffectParams):
    """A monthly cost: no money at the pick, `amount` a month from the next month."""

    amount: int
    card_payable: bool = False
    binding_months: int = 0

    def monthly_cost(self) -> int:
        return self.amount


class StubFlag(EffectParams):
    flag: str
    text: str


class Stub(BaseModel):
    model_config = ConfigDict(frozen=True)
    goal: str | None = "save_big"


def _unchanged[S: BaseModel](state: S, params: Any, cause: str, ctx: Any) -> S:
    return state


def _kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("goal")
    builder.add_state_section("stub", Stub, 90)
    builder.add_fact("life_goal", 10, lambda state: section(state, Stub).goal)
    builder.add_fact("avatar_done", 11, lambda state: True)
    builder.add_fact("gift_done", 12, lambda state: True)
    builder.add_fact("experience_bought", 13, lambda state: False)
    builder.add_effect_handler("money", StubMoney, lambda *_: True, _unchanged)
    builder.add_effect_handler("monthly_cost", StubMonthly, lambda *_: True, _unchanged)
    builder.add_effect_handler("flag_set", StubFlag, lambda *_: True, _unchanged)
    builder.add_effect_handler("flag_clear", StubFlag, lambda *_: True, _unchanged)
    builder.add_slice("year")
    contrib.contribute(builder)
    return builder.build()


KERNEL = _kernel()
CONFIG = content_set().configs["v1"]
LIBRARY = content_set().libraries["v1"]


def rec(
    seq: int,
    month: int,
    event_id: str = "E-004",
    option: int = 0,
    *,
    kind: ChoiceKind = "event",
    activity_kind: str | None = None,
    stress: int = 0,
    social: int = 0,
) -> ChoiceRecord:
    return ChoiceRecord(
        seq=seq,
        month=month,
        event_id=event_id,
        event_version=1,
        option=option,
        stress=stress,
        social=social,
        kind=kind,
        activity_kind=activity_kind,
    )


def _state(
    records: list[ChoiceRecord],
    money: dict[int, int] | None = None,
    *,
    interest: dict[int, int] | None = None,
    wellbeing: dict[int, tuple[int, int]] | None = None,
    rules: dict[str, tuple[int, int]] | None = None,
    gift: int | None = 30000,
    goal: str | None = "save_big",
    status: str = "completed",
) -> Any:
    """A life after month 60 with `records`, their money (`money`, by seq), their share of
    the interest charged, their stress and social totals, the rule totals and the gift."""
    state = new_state(
        KERNEL, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    core = section(state, GameCore).model_copy(
        update={"current_month": LAST_MONTH, "status": status}
    )
    state = with_section(with_section(state, core), Stub(goal=goal))
    next_seq = max((r.seq for r in records), default=0) + 1
    state = with_section(state, ChoicesSection(next_seq=next_seq, records=records))
    book = section(state, LedgerSection).model_copy(
        update={
            "month": LAST_MONTH,
            "choice_money": {f"choice:{s}": v for s, v in (money or {}).items()},
            "choice_interest": {f"choice:{s}": v for s, v in (interest or {}).items()},
        }
    )
    state = with_section(state, book)
    months = [
        MonthWellbeing(month=m, stress=20, free_time=100, social=60, score=70)
        for m in range(19, LAST_MONTH + 1)
    ]
    state = with_section(
        state,
        WellbeingSection(
            months=months,
            choice_totals={
                f"choice:{s}": PartTotals(stress=st, social=so)
                for s, (st, so) in (wellbeing or {}).items()
            },
            rule_totals={
                row: PartTotals(stress=st, social=so) for row, (st, so) in (rules or {}).items()
            },
        ),
    )
    if gift is not None:
        state = with_section(state, DrawStore(values={store_key(1, pengegave_key()): gift}))
    return state


def _choices(
    state: Any,
    *,
    hollow: bool = False,
    lib: LibraryVersion = LIBRARY,
    goal: str | None = "save_big",
    costs: tuple[EverydayCost, ...] = (),
    bought: bool = True,
) -> list[EndingChoice]:
    # Goal 3 is reached when the experience is bought and available money is 0 or more.
    facts: dict[str, object] = {
        "life_goal": goal,
        "everyday_costs": costs,
        "experience_bought": bought,
    }
    return ending_choices(state, lib, CONFIG, facts, KERNEL.effects, "Ola", hollow=hollow)


def _ids(choices: list[EndingChoice]) -> list[str]:
    return [choice.id for choice in choices]


CONCERTS = [ListedActivityKind(id="concerts", name="Konserter og arrangementer")]


def _with_kinds(lib: LibraryVersion, kinds: list[ListedActivityKind] = CONCERTS) -> LibraryVersion:
    lists = lib.lists.model_copy(update={"activity_kinds": kinds})
    return lib.model_copy(update={"lists": lists})


# --- the growth (rule 2) ------------------------------------------------------------------


def test_growth_matches_worked_example_28_and_the_pengegave() -> None:
    assert grown(15000, 1, RATE) == 17270
    assert grown(-15000, 1, RATE) == -17270
    assert [grown(750, 35, RATE), *(grown(400, m, RATE) for m in (39, 43, 47, 51))] == [
        800,
        421,
        417,
        413,
        409,
    ]
    # A choice in month 60 has no month left to grow in.
    assert grown(1000, LAST_MONTH, RATE) == 1000


# --- the ranking ---------------------------------------------------------------------------


def test_ranking_by_size_with_no_zero() -> None:
    """−15 000 (m1), +800 (m5), −4 606 (m40), 0 (m7): three by size, the 0 not ranked."""
    records = [rec(1, 1, "E-000", 1), rec(2, 5, "E-007"), rec(3, 7), rec(4, 40)]
    state = _state(records, {1: -15000, 2: 800, 3: 0, 4: -4606})
    choices = _choices(state)
    assert _ids(choices) == ["choice:1", "choice:4", "choice:2"]
    assert [c.amount for c in choices] == [-15000, -4606, 800]
    assert [c.amount_text for c in choices] == [
        f"{MINUS}{kr('15 000')}",
        f"{MINUS}{kr('4 606')}",
        f"+{kr('800')}",
    ]
    # The gift is named by «Hvorfor?»'s label for the pengegave (test wording here).
    assert choices[0].title == "Andel share.pengegave."
    assert choices[1].title == "Skjermen sprakk"


def test_a_tie_goes_to_the_earlier_month_then_the_lower_sequence_number() -> None:
    records = [rec(1, 10), rec(2, 4), rec(3, 4)]
    state = _state(records, {1: -2000, 2: -2000, 3: -2000})
    assert _ids(_choices(state)) == ["choice:2", "choice:3", "choice:1"]
    # The fourth of four equal effects is the one left out.
    records = [rec(1, 10), rec(2, 4), rec(3, 4), rec(4, 2)]
    state = _state(records, {1: -2000, 2: -2000, 3: -2000, 4: -2000})
    assert _ids(_choices(state)) == ["choice:4", "choice:2", "choice:3"]


def test_fewer_choices_with_an_effect_give_fewer_entries() -> None:
    state = _state([rec(1, 4), rec(2, 6, "E-008", 2)], {1: -2500})
    assert _ids(_choices(state)) == ["choice:1"]


def test_no_choice_with_an_effect_gives_an_empty_list() -> None:
    assert _choices(_state([rec(1, 6, "E-008", 2)])) == []
    assert _choices(_state([])) == []


def test_worked_example_28_an_activity_group() -> None:
    """Five concerts, 750 kr in month 35 and 400 kr in months 39-51: one entry of −2 350
    kr counted from month 35, the cost grown to 2 460 kr, and the summed wellbeing."""
    months = (35, 39, 43, 47, 51)
    records = [
        rec(i, m, "concert", kind="activity", activity_kind="concerts", social=8)
        for i, m in enumerate(months, start=10)
    ]
    # Two event choices around it: −3 000 in month 40 and −1 000 in month 20.
    records += [rec(1, 20), rec(2, 40)]
    money = {10: -750, 11: -400, 12: -400, 13: -400, 14: -400, 1: -1000, 2: -3000}
    state = _state(records, money, wellbeing={i: (0, 8) for i in range(10, 15)})
    choices = _choices(state, lib=_with_kinds(LIBRARY))
    assert _ids(choices) == ["choice:2", "group:concerts", "choice:1"]
    group = choices[1]
    assert group.title == "Konserter og arrangementer"
    assert group.amount == -2350
    # 0.30 × 40 social = +12 on rule 12's scale: named as a direction (D3 in the Epic 4 retro).
    assert group.line == f"Uten konserter og arrangementer: {kr('2 460')} mer. Trivsel opp."
    assert group.tip == "Tips aktiviteter."
    # A tie with a group counts from the group's first month.
    state = _state(records, {**money, 1: -2350}, wellbeing={i: (0, 8) for i in range(10, 15)})
    assert _ids(_choices(state, lib=_with_kinds(LIBRARY)))[1:] == ["choice:1", "group:concerts"]


def test_a_groups_line_adds_the_interest_it_was_charged() -> None:
    records = [
        rec(10, 59, "concert", kind="activity", activity_kind="concerts"),
        rec(11, 60, "concert", kind="activity", activity_kind="concerts"),
    ]
    # 400 kr each, and the second was charged 30 kr of card interest.
    state = _state(records, {10: -400, 11: -430}, interest={11: 30})
    (group,) = _choices(state, lib=_with_kinds(LIBRARY))
    assert group.amount == -830
    # 400 grown one month (401) + 400 + 30 interest, and no wellbeing effect: no sentence.
    assert group.line == f"Uten konserter og arrangementer: {kr('831')} mer."
    # With no name listed for the kind, its id names it.
    assert _choices(state, lib=_with_kinds(LIBRARY, []))[0].title == "concerts"


def test_a_group_that_paid_reads_less() -> None:
    """#388: activities that brought money (+200 kr each): dropping them would have left
    less, «mindre» with a positive amount."""
    records = [
        rec(10, 59, "concert", kind="activity", activity_kind="concerts"),
        rec(11, 60, "concert", kind="activity", activity_kind="concerts"),
    ]
    state = _state(records, {10: 200, 11: 200})
    (group,) = _choices(state, lib=_with_kinds(LIBRARY))
    # −200 grown one month stays −200 (0.48 kr of interest rounds to 0).
    assert group.line == f"Uten konserter og arrangementer: {kr('400')} mindre."


def test_a_lone_activity_is_never_an_entry_or_the_hollow_place() -> None:
    records = [
        rec(10, 30, "concert", kind="activity", activity_kind="concerts", stress=10),
        rec(1, 20),
    ]
    state = _state(records, {10: -5000, 1: -100}, wellbeing={10: (10, 0)})
    assert _ids(_choices(state)) == ["choice:1"]
    assert _ids(_choices(state, hollow=True)) == ["choice:1"]


# --- the hollow win --------------------------------------------------------------------------


def _three() -> tuple[list[ChoiceRecord], dict[int, int]]:
    records = [rec(1, 1, "E-000", 1), rec(2, 10), rec(3, 20)]
    return records, {1: -15000, 2: -2500, 3: -2000}


def test_hollow_a_choice_that_lowered_wellbeing_takes_third_place() -> None:
    records, money = _three()
    # A choice with no kroner effect and stress +10: −4 on goal 1's scale (calm 0.40).
    records.append(rec(4, 30, "E-004", 1, stress=10))
    state = _state(records, money, wellbeing={4: (10, 0), 2: (3, 0)})
    plain = _choices(state)
    assert _ids(plain) == ["choice:1", "choice:2", "choice:3"]
    choices = _choices(state, hollow=True)
    assert _ids(choices) == ["choice:1", "choice:2", "choice:4"]
    hollow = choices[2]
    assert (hollow.amount, hollow.amount_text) == (0, f"Trivsel {MINUS}4")
    assert hollow.tip == "Tips trivsel."


def test_hollow_a_shown_choice_keeps_the_list() -> None:
    records, money = _three()
    state = _state(records, money, wellbeing={2: (10, 0)})
    assert _ids(_choices(state, hollow=True)) == ["choice:1", "choice:2", "choice:3"]


def test_hollow_with_fewer_than_three_the_place_is_added() -> None:
    state = _state([rec(1, 4), rec(2, 30, "E-004", 1)], {1: -2500}, wellbeing={2: (4, -2)})
    assert _ids(_choices(state, hollow=True)) == ["choice:1", "choice:2"]


def test_hollow_ties_go_to_the_earliest_choice() -> None:
    records, money = _three()
    records += [rec(4, 40, "E-004", 1), rec(5, 30, "E-004", 1)]
    state = _state(records, money, wellbeing={4: (10, 0), 5: (10, 0)})
    assert _ids(_choices(state, hollow=True))[2] == "choice:5"


def test_hollow_a_group_that_lowered_wellbeing_most_takes_third_place() -> None:
    records, money = _three()
    records += [
        rec(10, 35, "work", kind="activity", activity_kind="concerts", stress=6),
        rec(11, 36, "work", kind="activity", activity_kind="concerts", stress=6),
        rec(4, 30, "E-004", 1, stress=10),
    ]
    money |= {10: -100, 11: -100}
    state = _state(records, money, wellbeing={10: (6, 0), 11: (6, 0), 4: (10, 0)})
    choices = _choices(state, hollow=True, lib=_with_kinds(LIBRARY))
    assert _ids(choices) == ["choice:1", "choice:2", "group:concerts"]
    assert choices[2].amount_text == f"{MINUS}{kr('200')}"


def test_hollow_with_no_choice_that_lowered_wellbeing_the_largest_rule_row() -> None:
    records, money = _three()
    rules = {"free_time": (20, -20), "spending": (0, -10), "fall": (-80, 0), "crisis": (40, 0)}
    state = _state(records, money, wellbeing={1: (-2, 2)}, rules=rules)
    choices = _choices(state, hollow=True)
    assert _ids(choices) == ["choice:1", "choice:2", "rule:free_time"]
    rule = choices[2]
    # 0.30 × −20 − 0.40 × 20 = −14.
    assert (rule.title, rule.amount, rule.amount_text) == (
        "Regel free_time",
        0,
        f"Trivsel {MINUS}14",
    )
    assert (rule.line, rule.tip) == ("Linje free_time.", None)


def test_hollow_rule_rows_that_tie_keep_the_earlier_row() -> None:
    records, money = _three()
    # free_time and spending both weigh −3 (0.30 × −10); free_time is listed first.
    rules = {"free_time": (0, -10), "spending": (0, -10)}
    state = _state(records[:2], money, rules=rules)
    assert _ids(_choices(state, hollow=True)) == ["choice:1", "choice:2", "rule:free_time"]


def test_hollow_a_change_that_rounds_to_0_lowered_nothing() -> None:
    records, money = _three()
    # Social −1 weighs −0.3, which shows as «Trivsel 0»: no choice and no rule takes the place.
    records.append(rec(4, 30, "E-004", 1, social=-1))
    state = _state(records[:2] + records[3:], money, wellbeing={4: (0, -1)})
    state_rules = _state(records[:2], money, rules={"social_low": (0, -1)})
    assert _ids(_choices(state, hollow=True)) == ["choice:1", "choice:2"]
    assert _ids(_choices(state_rules, hollow=True)) == ["choice:1", "choice:2"]


def test_hollow_the_added_entry_with_a_kroner_effect_says_the_wellbeing_it_lowered() -> None:
    """#388: «Reparere» (−2 500 at the pick, −100 kr linked) with stress +10 isn't in the top
    three by kroner, takes third place, and its line ends with the wellbeing it lowered."""
    records, money = _three()
    records.append(rec(4, 30, "E-004", 0, stress=10))
    state = _state(records, {**money, 4: -100}, wellbeing={4: (10, 0)})
    choices = _choices(state, hollow=True)
    assert _ids(choices) == ["choice:1", "choice:2", "choice:4"]
    kept = format_kroner(grown(2500, 30, RATE))
    assert choices[2].line == f"Med «Leve med det»: {kept} mer. Hul {MINUS}4."
    # Not added by the hollow win (a real win): no wellbeing sentence.
    assert all("Hul" not in choice.line for choice in _choices(state))


def test_hollow_a_free_group_that_lowered_wellbeing_has_no_money_line() -> None:
    """#388: a group with 0 kr (free activities) never reads «0 kr mer»."""
    records, money = _three()
    records += [
        rec(10, 30, "walk", kind="activity", activity_kind="concerts", social=-5),
        rec(11, 31, "walk", kind="activity", activity_kind="concerts", social=-5),
    ]
    state = _state(records, money, wellbeing={10: (0, -5), 11: (0, -5)})
    choices = _choices(state, hollow=True, lib=_with_kinds(LIBRARY))
    assert _ids(choices) == ["choice:1", "choice:2", "group:concerts"]
    assert choices[2].line == "Ingen pengeforskjell. Trivsel ned."


def test_hollow_a_rule_row_that_lowered_wellbeing_more_than_any_choice_takes_the_place() -> None:
    """D1 in the Epic 4 retro: a choice at −4 no longer keeps the place from a row at −14."""
    records, money = _three()
    records.append(rec(4, 30, "E-004", 1, stress=10))
    state = _state(records, money, wellbeing={4: (10, 0)}, rules={"free_time": (20, -20)})
    choices = _choices(state, hollow=True)
    assert _ids(choices) == ["choice:1", "choice:2", "rule:free_time"]
    assert choices[2].amount_text == f"Trivsel {MINUS}14"


def test_hollow_a_choice_that_lowered_wellbeing_more_than_any_row_keeps_the_place() -> None:
    records, money = _three()
    # Stress +40: −16 on goal 1's scale, below the row's −14.
    records.append(rec(4, 30, "E-004", 1, stress=40))
    state = _state(records, money, wellbeing={4: (40, 0)}, rules={"free_time": (20, -20)})
    assert _ids(_choices(state, hollow=True)) == ["choice:1", "choice:2", "choice:4"]


def test_hollow_a_tie_between_a_choice_and_a_row_goes_to_the_choice() -> None:
    records, money = _three()
    # Social −10 weighs −3 (0.30 × −10) on the choice and on the row alike.
    records.append(rec(4, 30, "E-004", 1, social=-10))
    state = _state(records, money, wellbeing={4: (0, -10)}, rules={"spending": (0, -10)})
    assert _ids(_choices(state, hollow=True)) == ["choice:1", "choice:2", "choice:4"]


def test_hollow_a_shown_choice_that_lowered_wellbeing_less_than_a_row_gives_way_to_it() -> None:
    """The row takes third place even when a shown choice lowered wellbeing too: the row
    lowered it more, so it is what the hollow win names."""
    records, money = _three()
    state = _state(records, money, wellbeing={2: (10, 0)}, rules={"free_time": (20, -20)})
    assert _ids(_choices(state, hollow=True)) == ["choice:1", "choice:2", "rule:free_time"]


def test_hollow_with_no_rule_that_lowered_wellbeing_nothing_is_added() -> None:
    records, money = _three()
    state = _state(records[:2], money, rules={"fall": (-80, 0), "spending": (0, 4)})
    assert _ids(_choices(state, hollow=True)) == ["choice:1", "choice:2"]


# --- the lines (FR-39) ---------------------------------------------------------------------


def test_money_kept_more_the_pengegave_half_spent() -> None:
    """Gift 30 000, half spent (−15 000); saving all (0) differs most: 17 270 kr more."""
    state = _state([rec(1, 1, "E-000", 1)], {1: -15000})
    (choice,) = _choices(state)
    assert choice.title == "Andel share.pengegave."
    assert choice.line == f"Med «Spar alt»: {kr('17 270')} mer."
    assert choice.tip == "Tips tip.everyday_spending_cost."


def test_money_kept_less_the_pengegave_all_saved() -> None:
    """All saved (0); half spent (−15 000) differs most once the PC isn't shown."""
    gift = gift_event()
    gift["options"] = [o for o in gift["options"] if o["text"] != "Gaming-PC"]
    lib = library(gift=gift)
    state = _state([rec(1, 1, "E-000", 0)], {1: 500})
    (choice,) = _choices(state, lib=lib)
    assert choice.line == f"Med «Spar halvparten»: {kr('17 270')} mindre."
    assert choice.tip == "Tips tip.everyday_spending_gain."
    # With the PC shown, it differs most (−18 495).
    assert _choices(state)[0].line == f"Med «Gaming-PC»: {kr('21 295')} mindre."


def test_the_pengegaves_line_grows_the_direct_difference_not_the_earned_interest() -> None:
    """Gift 19 000, half spent (−9 500): the ledger's −9 072 counts the interest the saved
    half earned (AD-9), but the line grows the direct difference to «Spar alt» (9 500)
    from month 2 to 60, as if all else were equal (FR-39, D15, #391)."""
    state = _state([rec(1, 1, "E-000", 1)], {1: -9072}, gift=19000)
    (choice,) = _choices(state)
    assert (choice.amount, choice.amount_text) == (-9072, f"{MINUS}{kr('9 072')}")
    assert choice.line == f"Med «Spar alt»: {kr('10 938')} mer."
    assert grown(9500, 1, RATE) == 10938


def test_money_kept_ties_go_to_the_option_listed_first() -> None:
    """A gift of 30 000 with half spent: saving all (0) and a 30 000 purchase differ alike."""
    gift = gift_event()
    gift["options"][-1] |= {"price": 30000}
    state = _state([rec(1, 1, "E-000", 1)], {1: -15000})
    assert _choices(state, lib=library(gift=gift))[0].line.startswith("Med «Spar alt»")


def test_money_kept_for_a_regular_event_grows_from_the_month_after() -> None:
    """E-004 in month 59: «Leve med det» (0) instead of repairing (−2 500), one month."""
    state = _state([rec(1, 59)], {1: -2500})
    (choice,) = _choices(state)
    assert choice.line == f"Med «Leve med det»: {kr('2 506')} mer."
    assert choice.tip == "Tips tip.everyday_spending_cost."


def _premium(month: int = 10, stopped: int | None = None) -> EverydayCost:
    """E-001's «Ta Premium» (139 kr a month) chosen in `month` as choice 1: charged from
    the month after, up to its stop."""
    return EverydayCost(
        id="choice:1",
        amount=139,
        card_payable=True,
        binding_months=0,
        from_month=month + 1,
        stopped_month=stopped,
    )


def _run_grown(amount: int, months: range, start: int = 10) -> int:
    """`amount` kept in each of `months`, one running amount grown month by month."""
    total = 0
    for month in range(start + 1, LAST_MONTH + 1):
        total += round_half_up(Decimal(total) * RATE / 12)
        if month in months:
            total += amount
    return total


def test_a_monthly_cost_counts_over_the_months_it_ran() -> None:
    """#388, the canteen case: «Ta Premium» (139 kr a month from month 11 to 60, −6 950 kr)
    against «Beholde gratis» (0): each month's 139 kr grown from its month, «mer»."""
    state = _state([rec(1, 10, "E-001", 0)], {1: -6950})
    (choice,) = _choices(state, costs=(_premium(),))
    kept = _run_grown(139, range(11, LAST_MONTH + 1))
    assert kept > 6950
    assert choice.line == f"Med «Beholde gratis»: {format_kroner(kept)} mer."
    # Stopped in month 20: ten months charged, so ten months kept.
    state = _state([rec(1, 10, "E-001", 0)], {1: -1390})
    (choice,) = _choices(state, costs=(_premium(stopped=20),))
    assert (
        choice.line == f"Med «Beholde gratis»: {format_kroner(_run_grown(139, range(11, 21)))} mer."
    )


def test_a_choice_with_no_cost_compares_with_a_cost_over_the_rest_of_the_life() -> None:
    """«Beholde gratis» in month 10 against «Ta Premium», which would have run from month 11
    to 60: «mindre», the same amount as the other way round."""
    state = _state([rec(1, 10, "E-001", 1)], {}, wellbeing={1: (2, 0)}, gift=None)
    (choice,) = _choices(state, hollow=True, costs=(_premium(),))
    kept = _run_grown(139, range(11, LAST_MONTH + 1))
    # No kroner effect of its own: its wellbeing is its amount, and no sentence is added.
    assert choice.line == f"Med «Ta Premium»: {format_kroner(kept)} mindre."
    assert choice.amount_text == f"Trivsel {MINUS}1"


def test_zero_difference_gives_no_money_line_and_the_wellbeing_difference() -> None:
    """Both options cost 139 kr a month: no money line, and the wellbeing against
    «Beholde gratis»: (0.30 × 2 + 0.40 × 2) − (−0.40 × 2) = 2.2."""
    event = LIBRARY.event("E-001")
    options = [
        event.options[0],
        event.options[1].model_copy(update={"effects": event.options[0].effects}),
    ]
    lib = LIBRARY.model_copy(
        update={
            "events": {**LIBRARY.events, "E-001": event.model_copy(update={"options": options})}
        }
    )
    state = _state([rec(1, 10, "E-001", 0)], {1: -6950}, wellbeing={1: (-2, 2)})
    (choice,) = _choices(state, lib=lib, costs=(_premium(),))
    assert choice.line == "Ingen pengeforskjell. Med «Beholde gratis»: trivsel +2."
    # The same wellbeing: only the line.
    state = _state([rec(1, 10, "E-001", 0)], {1: -6950}, wellbeing={1: (2, 0)})
    assert _choices(state, lib=lib, costs=(_premium(),))[0].line == "Ingen pengeforskjell."


def test_debt_cost_comes_first() -> None:
    state = _state([rec(1, 1, "E-000", 1)], {1: -15406}, interest={1: 406})
    assert _choices(state)[0].line == f"Renter {kr('406')}."


def test_an_open_option_is_compared_with_not_taking_it() -> None:
    """Goal 3's experience (60 000 kr in month 50): 60 000 grown over 10 months."""
    records = [rec(1, 50, "experience", kind="option")]
    state = _state(records, {1: -60000}, goal="experience")
    (choice,) = _choices(state, goal="experience")
    assert choice.title == "Den store opplevelsen"
    # Goal 3: not taking it would have missed the goal (D1 in the Epic 4 retro).
    kept = format_kroner(grown(60000, 50, RATE))
    assert choice.line == f"Uten «Den store opplevelsen»: {kept} mer. Ikke målet."
    assert choice.tip == "Tenk deg om."


def test_an_open_option_that_paid_reads_less() -> None:
    """#388: an open option whose effects bring more than its price: not taking it would
    have left less, «mindre» (`line.skipped_less`)."""
    item = {**OPEN_OPTIONS["experience"], "effects": [{"kind": "money", "amount": 80000}]}
    lib = library(options={"experience": item})
    state = _state([rec(1, 50, "experience", kind="option")], {1: 20000}, goal="experience")
    (choice,) = _choices(state, lib=lib, goal="experience")
    kept = format_kroner(grown(20000, 50, RATE))
    assert choice.line == f"Uten «Den store opplevelsen»: {kept} mindre. Ikke målet."


def test_the_experience_names_the_goal_only_when_it_was_reached() -> None:
    """Review of #442: a goal 3 life that bought the experience and ended below 0 missed
    the goal, so its line never says that not taking it would have missed it."""
    state = _state([rec(1, 50, "experience", kind="option")], {1: -60000}, goal="experience")
    book = section(state, LedgerSection)
    below = with_section(state, book.model_copy(update={"current": Balance(amount=-2000)}))
    (choice,) = _choices(below, goal="experience")
    assert choice.line.endswith("mer.")
    assert "Ikke målet." not in choice.line


def test_the_experience_names_the_goal_only_when_it_is_the_goal() -> None:
    """A state where another goal took the experience (not reachable in play, FR-48) gets
    the plain line: the sentence is about goal 3."""
    state = _state([rec(1, 50, "experience", kind="option")], {1: -60000}, goal="save_big")
    (choice,) = _choices(state, goal="save_big")
    assert "Ikke målet." not in choice.line


def test_an_open_option_without_its_own_tip_takes_the_signed_tip() -> None:
    lib = library(options={"experience": {**OPEN_OPTIONS["experience"], "tip": None}})
    state = _state([rec(1, 50, "experience", kind="option")], {1: -60000}, goal="experience")
    assert _choices(state, lib=lib, goal="experience")[0].tip == "Tips kostnad."


def test_an_events_own_ending_text_is_its_tip() -> None:
    lib = LIBRARY
    event = lib.event("E-004")
    options = [
        event.options[0].model_copy(update={"ending_text": "Egen tekst."}),
        *event.options[1:],
    ]
    lib = lib.model_copy(
        update={"events": {**lib.events, "E-004": event.model_copy(update={"options": options})}}
    )
    state = _state([rec(1, 59)], {1: -2500})
    assert _choices(state, lib=lib)[0].tip == "Egen tekst."


# --- the view ------------------------------------------------------------------------------


def _ending(state: Any) -> Any:
    shown = view(state, content_set(), KERNEL, nickname="Ola", start_versions=("v1", "v1"))
    part = shown.year  # type: ignore[attr-defined]
    assert isinstance(part, YearPart)
    return part.ending


@pytest.mark.parametrize(("wellbeing", "expected"), [(70, "real_win"), (40, "hollow_win")])
def test_the_view_carries_the_heading_and_the_choices(wellbeing: int, expected: str) -> None:
    records, money = _three()
    records.append(rec(4, 30, "E-004", 1, stress=10))
    state = _state(records, money, wellbeing={4: (10, 0)})
    months = [
        MonthWellbeing(month=m, stress=20, free_time=100, social=60, score=wellbeing)
        for m in range(19, LAST_MONTH + 1)
    ]
    own = section(state, WellbeingSection)
    state = with_section(state, own.model_copy(update={"months": months}))
    # The goal is reached in both: 100 000 kr saved.
    book = section(state, LedgerSection)
    savings = Balance(amount=100000, parts={"system:pengegave": 100000})
    state = with_section(state, book.model_copy(update={"savings": savings}))
    ending = _ending(state)
    assert ending.kind == expected
    assert ending.choices_heading == "Valgene"
    last = "choice:4" if expected == "hollow_win" else "choice:3"
    assert [c.id for c in ending.choices] == ["choice:1", "choice:2", last]


def test_the_view_has_no_choices_with_none_and_no_ending_while_active() -> None:
    assert _ending(_state([rec(1, 6, "E-008", 2)])).choices == []
    assert _ending(_state([rec(1, 4)], {1: -2500}, status="active")) is None
