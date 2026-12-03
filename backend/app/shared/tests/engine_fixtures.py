"""Content built in code for engine unit tests (AD-7): no YAML, no content folder."""

from datetime import date
from typing import Any

from app.shared.engine.content_model import (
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

_VALUES: dict[str, Any] = {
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


def library(name: str = "v1", config_name: str = "v1", *, frozen: bool = False) -> LibraryVersion:
    texts = {}
    for index, (key, text) in enumerate(START_TEXTS.items(), start=1):
        item = TextItem(
            id=f"T-{index:03d}",
            version=1,
            kind="start",
            key=key,
            placeholders=["nickname"] if "{nickname}" in text else [],
            text=text,
        )
        texts[item.id] = item
    return LibraryVersion(
        name=name,
        manifest=LibraryManifest(config=config_name, frozen=frozen),
        lists=Lists(flags=[], mechanisms=[], senders=[], lk20_codes=[], placeholders=["nickname"]),
        events={},
        texts=texts,
        fingerprint="0" * 64,
    )


def content_set() -> ContentSet:
    return ContentSet(configs={"v1": config()}, libraries={"v1": library()})
