"""The pengegave (FR-11, AG-25; Story 2.3): the draw, the options, the choice and the result.

The engine fixtures' gift event mirrors v1's E-000, so the option lists below are the
table the spec fixes. An amount is forced by pre-filling the draw store (AD-6). The
look step comes before the gift (Story 2.4), so `_started` picks a look first.
"""

import json
import uuid
from typing import Any

import pytest

from app.features.life import contrib
from app.features.life.engine.avatar import AvatarChoiceAction
from app.features.life.engine.gift import GiftChoiceAction, eligible_gift_options
from app.features.life.engine.section import LifeSection
from app.shared.engine.actions import StartAction
from app.shared.engine.choices import ChoicesSection
from app.shared.engine.content_model import ContentSet
from app.shared.engine.draws import DrawStore, draw_index, pengegave_key
from app.shared.engine.kernel import Kernel, KernelBuilder
from app.shared.engine.ledger import LedgerSection
from app.shared.engine.pipeline import apply
from app.shared.engine.refusals import ActionRefused
from app.shared.engine.state import new_state, section, with_section
from app.shared.engine.view import calendar_for, view
from app.shared.tests.engine_fixtures import (
    config,
    content_set,
    expected_gift_options,
    gift_event,
    library,
)

AMOUNTS = range(10000, 30001, 1000)
SAVE_ALL, HALF, PHONE, NEWEST, CLOTHES, TRIP, PC = range(7)


@pytest.fixture
def kernel() -> Kernel:
    builder = KernelBuilder()
    builder.add_slice("life")
    contrib.contribute(builder)
    return builder.build()


LOOK = AvatarChoiceAction(type="avatar_choice", look="look-2")


def _goal_set(
    kernel: Kernel,
    amount: int | None = None,
    seed: int = 12345,
    content: ContentSet | None = None,
) -> Any:
    """Started, on the look step."""
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    if amount is not None:
        state = with_section(state, DrawStore(values={f"1:{pengegave_key()}": amount}))
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    return apply(state, start, content or content_set(), seed, kernel)


def _started(kernel: Kernel, amount: int | None = None, seed: int = 12345) -> Any:
    """Started with a look picked, on the gift step."""
    return apply(_goal_set(kernel, amount, seed), LOOK, content_set(), seed, kernel)


def _choose(kernel: Kernel, state: Any, option: int) -> Any:
    action = GiftChoiceAction(type="gift_choice", option=option)
    return apply(state, action, content_set(), 12345, kernel)


def _plain(value: Any) -> Any:
    """`value` with format_kroner's no-break spaces as plain spaces, for readable tests."""
    return json.loads(json.dumps(value, ensure_ascii=False).replace("\u00a0", " "))


def _view(kernel: Kernel, state: Any) -> Any:
    return view(state, content_set(), kernel, nickname="Ola", start_versions=("v1", "v1"))


# --- the draw ------------------------------------------------------------------------------------


def test_the_start_draws_the_gift_and_receives_it_under_its_cause(kernel: Kernel) -> None:
    state = _started(kernel, seed=99)
    expected = 10000 + 1000 * draw_index(99, 1, pengegave_key(), 21)
    assert section(state, DrawStore).values == {"1:pengegave:start": expected}
    assert section(state, LifeSection).gift_amount == expected
    book = section(state, LedgerSection)
    assert book.current.amount == expected
    assert book.current.parts == {"system:pengegave": expected}
    assert book.totals == {"in": {"other": expected}}
    assert book.savings.amount == 0


def test_a_pre_filled_store_fixes_the_amount(kernel: Kernel) -> None:
    state = _started(kernel, 23000)
    assert section(state, LedgerSection).current.amount == 23000
    assert _view(kernel, state).gift.amount == 23000


# --- the options ---------------------------------------------------------------------------------


@pytest.mark.parametrize("amount", AMOUNTS)
def test_every_amount_shows_the_options_of_its_range(kernel: Kernel, amount: int) -> None:
    gift = _view(kernel, _started(kernel, amount)).gift
    assert [o.option for o in gift.options] == expected_gift_options(amount)
    event = content_set().libraries["v1"].gift_event()
    assert eligible_gift_options(event, amount) == expected_gift_options(amount)


def test_the_gift_part_has_engine_formatted_texts(kernel: Kernel) -> None:
    gift = _view(kernel, _started(kernel, 18500 // 1000 * 1000)).gift
    assert _plain(gift.heading) == "Du har fått 18 000 kr"
    assert gift.question == "Hva gjør du med pengegaven?"
    assert gift.scene.model_dump() == {"alt": "Speil: Ola", "marker": "Ola"}
    assert _plain([[o.text, o.amount, o.amount_text] for o in gift.options]) == [
        ["Spar alt", 18000, "18 000 kr spart"],
        ["Spar halvparten", -9000, "−9 000 kr"],
        ["Nyeste mobil", -15990, "−15 990 kr"],
        ["Språkreise", -12800, "−12 800 kr"],
    ]


def test_the_view_holds_no_draw_store_and_no_wellbeing_effect(kernel: Kernel) -> None:
    shown = _view(kernel, _started(kernel, 12000))
    dumped = shown.model_dump_json()
    for hidden in ("draws", "pengegave:start", "save_pct", "shown_from"):
        assert hidden not in dumped
    # The gift step's options carry no wellbeing effect before the pick (FR-13), and the
    # wellbeing tile is the month before any choice: the start values (Story 2.7).
    gift = shown.gift.model_dump_json()
    assert "stress" not in gift and "social" not in gift
    assert (shown.wellbeing.stress.value, shown.wellbeing.social.value) == (20, 60)
    # No other part names stress or social life: only the tile and the results do.
    rest = shown.model_dump_json(exclude={"wellbeing", "results"})
    assert "stress" not in rest and "social" not in rest


def test_the_calendar_comes_from_the_config(kernel: Kernel) -> None:
    calendar = _view(kernel, _started(kernel, 12000)).calendar
    assert calendar.heading == "Januar · 15 år · 2026"
    assert (calendar.month, calendar.year, calendar.age, calendar.meta) == (
        1,
        2026,
        15,
        "15 år · 2026",
    )
    assert calendar.month_labels[0] == "jan" and len(calendar.month_labels) == 12


@pytest.mark.parametrize(
    ("month", "heading"),
    [
        (12, "Desember · 15 år · 2026"),
        (13, "Januar · 16 år · 2027"),
        (60, "Desember · 19 år · 2030"),
    ],
)
def test_the_calendar_turns_the_year_after_december(month: int, heading: str) -> None:
    assert calendar_for(month, config()).heading == heading


# --- the choice ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("amount", "option", "current", "savings"),
    [
        (10000, SAVE_ALL, 0, 10000),
        (10000, HALF, 0, 5000),
        (10000, PHONE, 510, 0),
        (10000, CLOTHES, 5880, 0),
        (16000, NEWEST, 10, 0),
        (16000, TRIP, 3200, 0),
        (16000, HALF, 0, 8000),
        (20000, PC, 1505, 0),
        (20000, TRIP, 7200, 0),
        (30000, SAVE_ALL, 0, 30000),
        (30000, PC, 11505, 0),
        (30000, HALF, 0, 15000),
    ],
)
def test_a_choice_moves_the_money_through_the_ledger(
    kernel: Kernel, amount: int, option: int, current: int, savings: int
) -> None:
    state = _choose(kernel, _started(kernel, amount), option)
    book = section(state, LedgerSection)
    assert (book.current.amount, book.savings.amount) == (current, savings)
    assert sum(book.current.parts.values()) == current
    if savings:
        assert book.savings.parts == {"choice:1": savings}
    spent = amount - current - savings
    assert book.totals.get("out", {}) == ({"purchases": spent} if spent else {})
    assert book.choice_money == ({"choice:1": -spent} if spent else {})
    # in − out equals the change in both accounts (AD-9).
    flows = sum(book.totals["in"].values()) - sum(book.totals.get("out", {}).values())
    assert flows == current + savings
    record = section(state, ChoicesSection).records[0]
    assert (record.seq, record.event_id, record.option) == (1, "E-000", option)
    assert section(state, LifeSection).gift_done


def test_after_the_choice_nothing_is_pending_and_the_result_is_shown(kernel: Kernel) -> None:
    state = _choose(kernel, _started(kernel, 18000), HALF)
    result = _view(kernel, state)
    assert result.pending == "none"
    assert result.gift is None
    (entry,) = result.results
    assert _plain(entry.model_dump()) == {
        "id": "1-1",
        "heading": "Du sparte halvparten.",
        "scene": {"alt": "Smil: Litt av begge", "marker": "Litt av begge"},
        "chips": [
            {"kind": "saved", "amount": 9000, "text": "9 000 kr spart"},
            {"kind": "spent", "amount": -9000, "text": "−9 000 kr brukt"},
            # Half saved: stress 0 (no chip), social +2 (Story 2.7).
            {"kind": "social", "amount": 2, "text": "Sosialt +2"},
        ],
        "outcomes": [
            {"direction": "up", "text": "Spar: 0 kr → 9 000 kr"},
            {"direction": "down", "text": "Bruk: 18 000 kr → 0 kr"},
            {"direction": "same", "text": "Rommet er likt."},
        ],
    }


def test_a_purchase_result_has_one_chip_and_no_savings_line(kernel: Kernel) -> None:
    state = _choose(kernel, _started(kernel, 12000), CLOTHES)
    (entry,) = _view(kernel, state).results
    assert _plain([c.text for c in entry.chips]) == ["−4 120 kr brukt", "Sosialt +4"]
    assert _plain([o.text for o in entry.outcomes]) == [
        "Bruk: 12 000 kr → 7 880 kr",
        "Rommet er likt.",
    ]


def test_a_gift_choice_before_the_look_is_the_wrong_step(kernel: Kernel) -> None:
    state = _goal_set(kernel, 12000)
    with pytest.raises(ActionRefused) as refused:
        _choose(kernel, state, SAVE_ALL)
    assert refused.value.code == "wrong_step"
    assert _view(kernel, state).pending == "setup_avatar"


def test_a_second_choice_is_already_chosen(kernel: Kernel) -> None:
    state = _choose(kernel, _started(kernel, 12000), SAVE_ALL)
    with pytest.raises(ActionRefused) as refused:
        _choose(kernel, state, HALF)
    assert refused.value.code == "already_chosen"


@pytest.mark.parametrize(
    ("amount", "option"),
    [(12000, 7), (12000, -1), (12000, NEWEST), (16000, PHONE), (19000, PC), (25000, CLOTHES)],
)
def test_a_missing_or_ineligible_option_is_invalid(
    kernel: Kernel, amount: int, option: int
) -> None:
    with pytest.raises(ActionRefused) as refused:
        _choose(kernel, _started(kernel, amount), option)
    assert refused.value.code == "invalid_option"


def test_a_purchase_the_gift_cant_cover_is_left_out_and_refused(kernel: Kernel) -> None:
    # The newest phone (15 990 kr) is in range for a gift of 15 000 kr, but not affordable.
    gift = gift_event()
    gift["options"][NEWEST]["shown_from"] = 15000
    content = ContentSet(configs={"v1": config()}, libraries={"v1": library(gift=gift)})
    state = apply(_goal_set(kernel, 15000, content=content), LOOK, content, 12345, kernel)

    shown = view(state, content, kernel, nickname="Ola", start_versions=("v1", "v1")).gift
    assert [option.option for option in shown.options] == [SAVE_ALL, HALF, PHONE, CLOTHES]
    with pytest.raises(ActionRefused) as refused:
        apply(state, GiftChoiceAction(type="gift_choice", option=NEWEST), content, 12345, kernel)
    assert refused.value.code == "invalid_option"
