"""Content built in code for engine unit tests (AD-7): no YAML, no content folder.

The gift event mirrors v1's E-000 (same options, ranges and real prices), so the
option-list tests check the table the spec fixes; its texts are test wording.
`tests/content_fixtures.py` writes the same event and texts as YAML.
"""

import re
from copy import deepcopy
from datetime import date
from typing import Any

from pydantic import TypeAdapter

from app.shared.engine.content_model import (
    AnyEvent,
    ConfigFigures,
    ConfigManifest,
    ConfigVersion,
    ContentSet,
    LibraryManifest,
    LibraryVersion,
    Lists,
    TextItem,
)

START_TEXTS: dict[str, str] = {
    "heading": "Hei, {nickname}",
    "question": "Hva er målet?",
    "goal_name.save_big": "Spare stort",
    "goal_meaning.save_big": "Spart ved 20",
    "goal_name.debt_free": "Uten gjeld",
    "goal_meaning.debt_free": "Buffer og ingen gjeld",
    "goal_name.experience": "Opplevelse",
    "goal_meaning.experience": "En lang tur",
}

# The pengegave's purchase prices, as in config v1.
PRICES: dict[str, int] = {
    "price_phone_new": 9490,
    "price_phone_newest": 15990,
    "price_clothes_wardrobe": 4120,
    "price_language_trip": 12800,
    "price_gaming_pc": 18495,
}


def _gift_option(text: str, stress: int, social: int, result: str, marker: str, **kind: Any):
    return {
        "text": text,
        **kind,
        "stress": stress,
        "social": social,
        "result": result,
        "marker": marker,
    }


GIFT_EVENT: dict[str, Any] = {
    "id": "E-000",
    "version": 1,
    "type": "gift",
    "title": "Hva gjør du med pengegaven?",
    "text": "Du har fått {amount}",
    "mechanisms": ["everyday_spending"],
    "teaching_point": "Et poeng.",
    "lk20": ["SAF01-05"],
    "source": [{"param": name} for name in PRICES],
    "options": [
        _gift_option("Spar alt", -2, -2, "Du sparte alt.", "Spart", save_pct=100),
        _gift_option(
            "Spar halvparten",
            0,
            2,
            "Du sparte halvparten.",
            "Litt av begge",
            save_pct=50,
            spend_pct=50,
        ),
        _gift_option(
            "Ny mobil",
            0,
            3,
            "Ny mobil.",
            "Ny mobil",
            price=9490,
            shown_from=10000,
            shown_to=15000,
        ),
        _gift_option(
            "Nyeste mobil",
            0,
            5,
            "Nyeste mobil.",
            "Ny mobil!",
            price=15990,
            shown_from=16000,
            shown_to=19000,
        ),
        _gift_option(
            "Klær",
            0,
            4,
            "Nye klær.",
            "Nye klær",
            price=4120,
            shown_from=10000,
            shown_to=15000,
        ),
        _gift_option(
            "Språkreise",
            -2,
            6,
            "Språkreise.",
            "England!",
            price=12800,
            shown_from=16000,
            shown_to=30000,
        ),
        _gift_option(
            "Gaming-PC",
            0,
            4,
            "Gaming-PC.",
            "Ny PC",
            price=18495,
            shown_from=20000,
            shown_to=30000,
        ),
    ],
}

LOOKS: list[str] = ["look-1", "look-2", "look-3", "look-4", "look-5", "look-6"]

# (kind, key, text) of the texts the avatar picker reads (Story 2.4), test wording.
AVATAR_TEXTS: list[tuple[str, str, str]] = [
    ("avatar", "heading", "Hvordan ser du ut?"),
    ("avatar", "scene_alt", "Speil: {nickname} prøver"),
    *(("avatar", f"look_name.{look}", f"Genser {look[-1]}") for look in LOOKS),
]

# (kind, key, text) of the texts the gift and the result read, test wording.
GIFT_TEXTS: list[tuple[str, str, str]] = [
    ("gift", "option_saved", "{amount} spart"),
    ("gift", "scene_alt", "Speil: {nickname}"),
    ("result", "chip.saved", "{amount} spart"),
    ("result", "chip.spent", "{amount} brukt"),
    ("result", "outcome.current", "Bruk: {before} → {after}"),
    ("result", "outcome.savings", "Spar: {before} → {after}"),
    ("result", "outcome.room_same", "Rommet er likt."),
    ("result", "scene_alt", "Smil: {marker}"),
]


def expected_gift_options(amount: int) -> list[int]:
    """The option indexes a gift of `amount` shows: the Design Notes table of spec 2.3,
    for v1's E-000 and this fixture alike (save all, half, then two purchases)."""
    if amount <= 15000:
        return [0, 1, 2, 4]  # the new phone and clothes
    if amount <= 19000:
        return [0, 1, 3, 5]  # the newest phone and the language trip
    return [0, 1, 5, 6]  # the language trip and the gaming PC


def placeholders_in(text: str) -> list[str]:
    return sorted(set(re.findall(r"\{(\w+)\}", text)))


def gift_event(**extra: Any) -> dict[str, Any]:
    return deepcopy(GIFT_EVENT) | extra


_VALUES: dict[str, Any] = {
    **PRICES,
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
    "goal_target_save_big": 100000,
    "goal_buffer_debt_free": 30000,
    "experience_price": 60000,
}


def figures(**values: Any) -> ConfigFigures:
    merged = _VALUES | values
    return ConfigFigures.model_validate(
        {
            name: {
                "value": merged.get(name, 100),
                "rule_set_row": "Row",
                "source": "Source",
                "seen": date(2026, 12, 2),
                "status": "tuning",
            }
            for name in ConfigFigures.model_fields
        }
    )


def config(name: str = "v1", **values: Any) -> ConfigVersion:
    return ConfigVersion(
        name=name,
        manifest=ConfigManifest(frozen=False),
        figures=figures(**values),
        fingerprint="0" * 64,
    )


_EVENT = TypeAdapter(AnyEvent)


def library(
    name: str = "v1",
    config_name: str = "v1",
    *,
    frozen: bool = False,
    gift: dict[str, Any] | None = None,
    looks: list[str] | None = None,
) -> LibraryVersion:
    rows = [("start", key, text) for key, text in START_TEXTS.items()] + GIFT_TEXTS + AVATAR_TEXTS
    texts = {}
    for index, (kind, key, text) in enumerate(rows, start=1):
        item = TextItem(
            id=f"T-{index:03d}",
            version=1,
            kind=kind,
            key=key,
            placeholders=placeholders_in(text),
            text=text,
        )
        texts[item.id] = item
    event = _EVENT.validate_python(gift if gift is not None else gift_event())
    return LibraryVersion(
        name=name,
        manifest=LibraryManifest(config=config_name, frozen=frozen),
        lists=Lists(
            flags=[],
            mechanisms=["everyday_spending"],
            senders=[],
            lk20_codes=["SAF01-05"],
            placeholders=["nickname", "amount", "before", "after", "marker"],
            looks=looks if looks is not None else LOOKS,
        ),
        events={event.id: event},
        texts=texts,
        fingerprint="0" * 64,
    )


def content_set() -> ContentSet:
    return ContentSet(configs={"v1": config()}, libraries={"v1": library()})
